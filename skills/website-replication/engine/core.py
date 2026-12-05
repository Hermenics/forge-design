"""Forge Replication v5 capture/observe. Evidence is untrusted, local and private."""
from __future__ import annotations
import asyncio, base64, hashlib, ipaddress, json, os, re, socket, stat, time, platform, mimetypes
from pathlib import Path
from urllib.parse import urlsplit, urljoin, urldefrag, unquote_to_bytes
from collections import Counter
from contextlib import contextmanager, nullcontext
from forwarder import proxy_forwarder
from egress import public_ip, source_origin, source_scope
import tinycss2
HERE=Path(__file__).resolve().parent
VIEWS={'desktop':[1440,900],'mobile':[390,844],'tablet':[768,1024]}
MAX_BYTES=20*1024**2; TOTAL_BYTES=160*1024**2; MAX_FILES=1500
SAFE_TYPES={'image','font','stylesheet','media'}

def sha(b): return hashlib.sha256(b).hexdigest()
def finite(o):
    import math
    if isinstance(o,float) and not math.isfinite(o):return str(o)
    if isinstance(o,dict):return {k:finite(v) for k,v in o.items()}
    if isinstance(o,list):return [finite(v) for v in o]
    return o
def write(p,o):
    p.parent.mkdir(parents=True,exist_ok=True); tmp=p.with_suffix(p.suffix+'.tmp');tmp.write_text(json.dumps(finite(o),ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8');tmp.replace(p)
def filehash(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def seal(root):
    write(root/'integrity.json',{'files':{str(p.relative_to(root)):filehash(p) for p in sorted(root.rglob('*')) if p.is_file() and p.name!='integrity.json'}})
def integrity(root):
    record=read(root/'integrity.json')['files'];current={str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() and p.name!='integrity.json'}
    return set(record)==current and all(filehash(inside(root,p))==h for p,h in record.items())
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def fresh(p):
    p=Path(p).resolve();p.mkdir(parents=True,exist_ok=True)
    if any(p.iterdir()): raise ValueError(f'Use empty directory: {p}')
    return p
def inside(root,p):
    f=(root/p).resolve()
    if not f.is_relative_to(root.resolve()): raise ValueError('Unsafe evidence path')
    return f
def origin(u):
    x=urlsplit(u);port=x.port if x.port is not None else (443 if x.scheme=='https' else 80)
    if not 1<=port<=65535:raise ValueError('Invalid URL port')
    return (x.scheme,x.hostname,port)
def loopback_origin(u):
    try:
        x=urlsplit(u)
        if x.scheme not in ('http','https') or not x.hostname or x.username or x.password:return None
        host=x.hostname.rstrip('.').lower()
        if host=='localhost':return origin(u)
        if '%' in host:return None
        try:ip=ipaddress.ip_address(host)
        except ValueError:return None
        if not ip.is_loopback:return None
        return origin(u)
    except (ValueError,TypeError):return None

def safe_http(u,local=None,resolve=True,resolver=socket.getaddrinfo):
    try:
        x=urlsplit(u)
        if x.scheme not in ('http','https') or not x.hostname or x.username or x.password:return False
        actual=origin(u)
        if local is not None:return loopback_origin(u)==local and actual==local
        host=x.hostname.lower().rstrip('.')
        if '%' in host:return False
        if host in ('localhost','localhost.localdomain') or host.endswith('.local'):return False
        if not resolve:
            try:
                ip=ipaddress.ip_address(x.hostname)
                return public_ip(ip) and actual[2] in (80,443)
            except ValueError:
                return actual[2] in (80,443)
        rows=resolver(x.hostname,actual[2],type=socket.SOCK_STREAM)
        addresses=[row[4][0] for row in rows]
        if any('%' in raw for raw in addresses):return False
        ips={ipaddress.ip_address(raw) for raw in addresses}
        if not ips:return False
        return all(public_ip(ip) for ip in ips)
    except (OSError,ValueError,TypeError,IndexError):return False

def require_os_isolation(fixture=False):
    from sandbox import require_fixture_capture, require_live_capture
    return require_fixture_capture() if fixture else require_live_capture()

def fixture_path(path):
    if os.environ.get('FORGE_SANDBOX_WORKER') == '1' and str(path) == '/run/forge-input/fixture.html':
        info=Path(path).stat()
        if stat.S_ISREG(info.st_mode):return Path(path)
        raise ValueError('Mounted fixture is not a regular file')
    base=(HERE.parent/'tests'/'fixtures').resolve()
    candidate=Path(os.path.abspath(path))
    try:
        if not candidate.is_relative_to(base):raise ValueError('Fixture must be inside tests/fixtures')
        current=base
        for part in candidate.relative_to(base).parts:
            current=current/part
            if current.is_symlink():raise ValueError('Symlink fixture paths are not allowed')
        resolved=candidate.resolve(strict=True)
        info=resolved.stat()
        if not resolved.is_relative_to(base) or not stat.S_ISREG(info.st_mode) or info.st_nlink!=1:
            raise ValueError('Fixture must be a single-link regular file inside tests/fixtures')
        return resolved
    except (OSError,RuntimeError) as exc:raise ValueError('Invalid fixture path') from exc

def norm(s):return ' '.join(s.split())
def css_urls(text):
    def walk(tokens):
        for t in tokens or []:
            if t.type=='url':yield t.value
            elif t.type=='function':
                if t.lower_name=='url':yield ''.join(x.value if x.type in ('string','ident') else tinycss2.serialize([x]) for x in t.arguments).strip()
                else:
                    if t.lower_name in ('image-set','-webkit-image-set'):
                        for x in t.arguments:
                            if x.type=='string':yield x.value
                    yield from walk(t.arguments)
            elif hasattr(t,'content'):yield from walk(t.content)
    if isinstance(text,str) and ('url(' in text.lower() or 'image-set(' in text.lower()):yield from walk(tinycss2.parse_component_value_list(text))

def view_map(raw):
    v={k:VIEWS[k] for k in raw.split(',') if k}
    if not v:raise ValueError('At least one viewport')
    return v

def select_for(s,side):
    if isinstance(s,dict):s=s.get(side)
    if not isinstance(s,str) or not s.strip() or len(s)>1000:raise ValueError('Missing/invalid selector')
    return s

def spec_validate(spec):
    if not isinstance(spec,dict) or not isinstance(spec.get('cases'),list):raise ValueError('spec requires cases list')
    ids=set()
    for c in spec['cases']:
        if not re.fullmatch(r'[\w-]{1,70}',c.get('id',''),re.ASCII) or c['id'] in ids:raise ValueError('Invalid/duplicate case ID')
        ids.add(c['id']);views=c.get('views',[])
        if not views or any(v not in VIEWS for v in views):raise ValueError('Explicit case views required')
        steps=c.get('steps',[])
        if not steps or len(steps)>60 or not any(s.get('expect') for s in steps):raise ValueError('Each case needs actions/assertions')
        for s in steps:
            a=s.get('action','check')
            if a not in ('check','click','hover','focus','press','wheel','scroll','media-play','media-pause'):raise ValueError('Unsupported action')
            if a in ('click','media-play','media-pause') and s.get('read_only') is not True:raise ValueError('read_only:true required')
            if a in ('click','hover','focus','media-play','media-pause') or (a in ('wheel','scroll') and s.get('selector')):
                for side in ('source','replica'):select_for(s.get('selector'),side)
            if a=='press' and s.get('key') not in ('Escape','Tab','Shift+Tab','ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home','End','PageDown','PageUp'):raise ValueError('Unsafe key')
            if a in ('scroll','wheel') and (type(s.get('y')) is not int or abs(s['y'])>100000):raise ValueError('Invalid scroll amount')
            if s.get('expect'):
                e=s['expect'];kind=e.get('kind')
                if kind not in ('visible','hidden','text','attribute','destination','scroll','focus','media-playing','media-paused'):raise ValueError('Unsupported assertion')
                if kind!='destination':
                    for side in ('source','replica'):select_for(e.get('selector'),side)
                if kind in ('text','attribute','destination') and not isinstance(e.get('value'),str):raise ValueError('Assertion needs value')
                if kind=='attribute' and not isinstance(e.get('name'),str):raise ValueError('Attribute name required')
                if kind=='scroll' and not isinstance(e.get('min'),(int,float)):raise ValueError('Scroll assertion needs min')
        if c.get('motion'):
            m=c['motion']; times=m.get('samples_ms',[])
            if not times or len(times)>30 or any(type(x) is not int or not 0<=x<=15000 for x in times) or times!=sorted(set(times)):raise ValueError('Invalid absolute motion samples')
            if type(m.get('after_step')) is not int or not 0<=m['after_step']<len(steps):raise ValueError('Invalid motion trigger step')
            if not m.get('tracks'):raise ValueError('Motion must track meaningful elements')
            for sel in m['tracks'].values():
                for side in ('source','replica'):select_for(sel,side)
    coverage=spec.get('coverage',{})
    if not isinstance(coverage,dict):raise ValueError('coverage must be an object')
    for v in VIEWS:
        if v not in coverage:continue
        cv=coverage[v]
        if not isinstance(cv,dict) or not isinstance(cv.get('sections',[]),list) or not isinstance(cv.get('primary_cases',[]),list) or not isinstance(cv.get('control_map',{}),dict):raise ValueError('Invalid coverage format')
        for sect in cv.get('sections',[]):
            for side in ('source','replica'):select_for(sect,side)
    return spec

class Assets:
    def __init__(self,root):self.root=root;self.records={};self.urls={};self.total=0;self.fail=[];self.evidence_bytes=0
    def add(self,u,b,mime,view):
        u=urldefrag(u)[0];mime=mime.split(';')[0].lower();h=sha(b)
        if not b or len(b)>MAX_BYTES or (h not in self.records and (len(self.records)>=MAX_FILES or self.total+len(b)>TOTAL_BYTES)):
            self.fail.append({'url':u[:300],'reason':'asset size/count limit'});return
        if not (mime.startswith(('image/','font/','audio/','video/')) or mime in ('text/css','application/font-woff','application/font-woff2','application/x-font-woff','application/vnd.ms-fontobject','application/octet-stream')):return
        if h not in self.records:
            path=f'assets/{h}.bin';f=self.root/path;f.parent.mkdir(exist_ok=True);f.write_bytes(b);self.total+=len(b)
            self.records[h]={'file':path,'sha256':h,'mime':mime,'bytes':len(b),'rights':'unverified','sources':[]}
        if u not in self.records[h]['sources']:self.records[h]['sources'].append(u)
        self.urls.setdefault(view,{})[u]=h
    def data(self,u,view):
        if not u.startswith('data:'):return
        if len(u)>MAX_BYTES*2:self.fail.append({'url':'data:','reason':'encoded data cap'});return
        try:
            head,body=u.split(',',1);mime=head[5:].split(';')[0];b=base64.b64decode(body,validate=True) if ';base64' in head else unquote_to_bytes(body);self.add(u,b,mime,view)
        except Exception:self.fail.append({'url':'data:','reason':'data decode failed'})
    def save(self):write(self.root/'assets.json',{'records':self.records,'by_view':self.urls,'failures':self.fail,'bytes':self.total})

def _blocked_origin(url):
    try:
        parsed = urlsplit(url)
        if parsed.scheme not in ('http', 'https', 'ws', 'wss') or not parsed.hostname:
            return '<invalid-target>'
        host = f'[{parsed.hostname}]' if ':' in parsed.hostname else parsed.hostname
        port = f':{parsed.port}' if parsed.port is not None else ''
        return f'{parsed.scheme}://{host}{port}'[:300]
    except ValueError:
        return '<invalid-target>'


@contextmanager
def browser_session(url,fixture,viewport,chromium,isolated,allow_local,allow_unsandboxed,side,assets,view,theme='light',reduced='no-preference',allowed_origins=(),reference_preview=False):
    """The browser has no network interface; only its fixed local-to-Unix proxy bridge is reachable."""
    require_os_isolation(fixture=bool(fixture))
    from playwright.sync_api import sync_playwright
    local=loopback_origin(url) if (side=='replica' or reference_preview) and not fixture else None
    if allow_local and not local:raise ValueError('Local preview must use an explicit loopback origin')
    if not fixture and not safe_http(url,local,resolve=False):raise ValueError('URL not permitted')
    if (side=='replica' or reference_preview) and not fixture and not local:raise ValueError('Preview must use an explicit loopback origin')
    if os.name!='nt' and os.geteuid()==0:raise ValueError('Run non-root with the Chromium Sandbox enabled')
    if allow_unsandboxed and not fixture:raise ValueError('Unsandboxed mode only permitted for offline fixtures')
    if not fixture and not os.environ.get('FORGE_PROXY_SOCKET'):raise ValueError('Controlled proxy socket is missing')
    with (nullcontext(None) if fixture else proxy_forwarder(os.environ['FORGE_PROXY_SOCKET'])) as proxy_port, sync_playwright() as pw:
        proxy = {'server': f'http://127.0.0.1:{proxy_port}', 'bypass': '<-loopback>'} if proxy_port else None
        browser_env = {**os.environ, 'FORGE_CHROMIUM_EXECUTABLE': chromium or pw.chromium.executable_path}
        b=pw.chromium.launch(headless=True,chromium_sandbox=True,channel='chromium',
                            executable_path=HERE/'chromium_capture.py',env=browser_env,
                            args=['--disable-quic','--disable-background-networking','--disable-sync','--no-first-run','--force-webrtc-ip-handling-policy=disable_non_proxied_udp'])
        try:
            # Keep browser services outside the page proxy to avoid mixing their traffic with capture evidence.
            ctx=b.new_context(viewport={'width':viewport[0],'height':viewport[1]},device_scale_factor=1,locale='en-US',timezone_id='UTC',color_scheme=theme,reduced_motion=reduced,service_workers='block',accept_downloads=False,permissions=[],proxy=proxy)
            blocked=[]; errors=[]; network=[]; request_count=0; started=time.monotonic()
            def record_blocked(u, kind, **detail):
                if len(blocked) < 3000:
                    blocked.append({'url': _blocked_origin(u), 'type': kind, **detail})

            def route(r):
                nonlocal request_count
                request_count+=1;u=r.request.url
                try:
                    headers=r.request.all_headers()
                    credentialed=any(k.lower() in ('authorization','cookie','proxy-authorization') for k in headers)
                    ok=not fixture and request_count<=3000 and time.monotonic()-started<180 and r.request.method in ('GET','HEAD') and not credentialed and safe_http(u,local,resolve=False)
                    if ok and side == 'source' and not reference_preview:
                        ok = source_origin(u) in allowed_origins
                except Exception:ok=False
                if ok:r.continue_()
                else:
                    record_blocked(u, r.request.resource_type, method=r.request.method)
                    r.abort()
            ctx.route('**/*',route)
            def block_socket(ws):
                # The sync close() call deadlocks inside a WebSocket route handler because the
                # handler runs on the event loop; the route never connects to a server either way.
                record_blocked(ws.url, 'websocket')
                def close_done(task):
                    if len(errors) < 3000 and (task.cancelled() or task.exception() is not None):
                        errors.append('Blocked WebSocket could not be closed by Playwright')
                try:
                    loop = asyncio.get_running_loop()
                    task = loop.create_task(ws._impl_obj.close(1008, 'WebSockets are disabled'))
                    task.add_done_callback(close_done)
                except (AttributeError, RuntimeError, TypeError):
                    if len(errors) < 3000:
                        errors.append('Blocked WebSocket has no compatible Playwright close handler')
            ctx.route_web_socket('**/*',block_socket)
            page=ctx.new_page();page.set_default_timeout(4000);page.set_default_navigation_timeout(15000)
            ctx.on('page',lambda p:p.close() if p!=page else None)
            page.on('pageerror',lambda e:errors.append(str(e)[:500]))
            def response(res):
                try:
                    u=urlsplit(res.url);network.append({'url':u._replace(query='',fragment='',netloc=u.netloc.rsplit('@',1)[-1]).geturl(),'url_key':sha(res.url.encode()),'method':res.request.method,'type':res.request.resource_type,'status':res.status,'content_type':res.headers.get('content-type','')[:120]})
                    if res.request.resource_type not in SAFE_TYPES:return
                    if not res.ok:assets.fail.append({'url':res.url,'reason':f'HTTP {res.status}'});return
                    if int(res.headers.get('content-length','0') or 0)>MAX_BYTES:assets.fail.append({'url':res.url,'reason':'announced size cap'});return
                    # Skip unbounded video and audio downloads; retain URL evidence.
                    if res.request.resource_type=='media' and not res.headers.get('content-length'):assets.fail.append({'url':res.url,'reason':'media length unknown'});return
                    data=res.body();mime=res.headers.get('content-type','application/octet-stream');assets.add(res.url,data,mime,view)
                    q=res.request.redirected_from
                    while q:assets.add(q.url,data,mime,view);q=q.redirected_from
                except Exception as e:assets.fail.append({'url':res.url[:300],'reason':str(e)[:200]})
            def finished(req):
                res=req.response()
                if res:response(res)
            page.on('requestfinished',finished)
            cdp=ctx.new_cdp_session(page);cdp.send('DOM.enable');cdp.send('CSS.enable');headers={}
            cdp.on('CSS.styleSheetAdded',lambda e:headers.update({e['header']['styleSheetId']:e['header']}))
            def reset():
                # Fragment-only navigation keeps the previous DOM and gives goto no response.
                if fixture or page.url != 'about:blank':
                    page.goto('about:blank')
                if fixture:
                    page.set_content(Path(fixture).read_text(encoding='utf-8'),wait_until='domcontentloaded',timeout=10000)
                else:
                    res=page.goto(url,wait_until='domcontentloaded');
                    if not res or not res.ok:raise RuntimeError(f'Navigation failed: {res.status if res else "no response"}')
                page.evaluate('()=>Promise.race([document.fonts.ready,new Promise(r=>setTimeout(r,2500))])');page.wait_for_timeout(120)
            reset()
            yield page,cdp,headers,blocked,errors,reset,None,network,{'browser':b.version,'platform':platform.platform(),'dpr':1,'locale':'en-US','timezone':'UTC','theme':theme,'reduced_motion':reduced,'transport':'offline-fixture' if fixture else 'unix-egress-proxy'}
        finally:b.close()

def probe(page,compact=False):return page.evaluate((HERE/'probe.js').read_text(),{'limit':15000,'compact':compact})
def snap(page,root,name,assets,view,compact=False):
    if assets.evidence_bytes>400*1024**2:raise RuntimeError("Evidence byte budget reached")
    p=probe(page,compact);folder=root/name;folder.mkdir(parents=True,exist_ok=True)
    p['observedURL']=page.url
    css_refs=[]
    for el in p['elements']:
        for pseudo,style in [('element',el['style']),*el['pseudo'].items()]:
            for prop,value in style.items():
                for u in css_urls(value):css_refs.append({'selector':el['selector'],'property':prop,'pseudo':pseudo,'url':u,'visible':el['visible']})
    p['css_resources']=css_refs
    for r in css_refs:
        if r['url'].startswith('data:'):assets.data(r['url'],view)
    if not compact:
        for s in p['sheets']:
            for u in css_urls(s['rules'] or ''):
                if u.startswith('data:'):assets.data(u,view)
        for s in p['adopted']:
            for u in css_urls(s):
                if u.startswith('data:'):assets.data(u,view)
    for r in p['resources']:
        for u in (r['value'],r['currentSrc']):
            if u and u.startswith('data:') and r['attribute']!='srcset':assets.data(u,view)
    doctype=p.pop('doctype');html=p.pop('html')
    if not compact:(folder/'dom.html').write_text('<!DOCTYPE '+doctype+'>\n'+html,encoding='utf-8')
    write(folder/'state.json',p)
    page.screenshot(path=str(folder/'screen.png'),animations='allow',timeout=10000)
    assets.evidence_bytes+=sum(f.stat().st_size for f in folder.iterdir() if f.is_file())
    return p

def cdp_capture(page,cdp,headers,root,assets,view):
    warnings=[];styles=[]
    try:write(root/'cdp-dom.json',cdp.send('DOMSnapshot.captureSnapshot',{'computedStyles':['display','position','font-family','color','background-color','transform'],'includeDOMRects':True,'includePaintOrder':True}))
    except Exception as e:warnings.append('DOMSnapshot: '+str(e)[:300])
    for sid,h in list(headers.items())[:1500]:
        try:
            t=cdp.send('CSS.getStyleSheetText',{'styleSheetId':sid})['text'];styles.append({'header':h,'text':t})
            if h.get('sourceURL','').startswith(('http://','https://')) and not h.get('isInline') and not h.get('isConstructed'):assets.add(h['sourceURL'],t.encode(),'text/css',view)
        except Exception as e:warnings.append('Stylesheet: '+str(e)[:200])
    write(root/'cdp-css.json',styles)
    try:
        node=cdp.send('DOM.getDocument',{'depth':0})['root']['nodeId'];ids=cdp.send('DOM.querySelectorAll',{'nodeId':node,'selector':'h1,h2,h3,p,button,a,label,li'})['nodeIds'][:120];fonts=[]
        for nid in ids:
            try:fonts.append({'nodeId':nid,'fonts':cdp.send('CSS.getPlatformFontsForNode',{'nodeId':nid})['fonts']})
            except Exception:continue
        write(root/'platform-fonts.json',fonts)
    except Exception as e:warnings.append('Platform fonts: '+str(e)[:200])
    try:write(root/'aria.json',{'snapshot':page.locator('body').aria_snapshot(timeout=3000)})
    except Exception as e:warnings.append('ARIA: '+str(e)[:200])
    try:
        m=cdp.send('Page.captureSnapshot',{'format':'mhtml'})['data'];
        if len(m.encode())<=TOTAL_BYTES:(root/'original.mhtml').write_text(m,encoding='utf-8')
        else:warnings.append('MHTML size cap')
    except Exception as e:warnings.append('MHTML: '+str(e)[:200])
    return warnings

def assert_state(page,e,side,fixture,base_url):
    from playwright.sync_api import expect
    k=e['kind'];loc=None if k=='destination' else page.locator(select_for(e['selector'],side));value=e.get('value')
    if k=='visible':expect(loc).to_be_visible(timeout=4000);return {'visible':True,'text':norm(loc.inner_text())}
    if k=='hidden':expect(loc).to_be_hidden(timeout=4000);return {'visible':False}
    if k=='text':expect(loc).to_be_visible(timeout=4000);expect(loc).to_have_text(value,timeout=4000);return {'text':norm(loc.inner_text())}
    if k=='attribute':expect(loc).to_have_attribute(e['name'],value,timeout=4000);return {'value':loc.get_attribute(e['name'])}
    if k=='focus':expect(loc).to_be_focused(timeout=4000);return {'focus':True}
    if k=='destination':
        if fixture:raise RuntimeError('Destination checks require live navigation')
        expected=urljoin(base_url,value);x=urlsplit(expected);page.wait_for_url(lambda u: urlsplit(u).path==x.path and urlsplit(u).query==x.query and urlsplit(u).fragment==x.fragment and origin(u)==origin(expected),timeout=4000);return {'path':x.path,'query':x.query,'fragment':x.fragment}
    if k=='scroll':
        loc.wait_for(state='visible');page.wait_for_timeout(250);n=loc.evaluate('e=>e===document.documentElement||e===document.body?scrollY:e.scrollTop');assert n>=e['min'],f'Scroll {n} below {e["min"]}';return {'scroll':n}
    if k.startswith('media-'):
        a=loc.evaluate('e=>({time:e.currentTime,paused:e.paused,ready:e.readyState})');page.wait_for_timeout(450);b=loc.evaluate('e=>({time:e.currentTime,paused:e.paused,ready:e.readyState})');
        assert a['ready']>=2 and b['ready']>=2,'Media not ready'
        if k=='media-playing':assert not b['paused'] and b['time']-a['time']>.1,'Media not progressing'
        else:assert b['paused'] and abs(b['time']-a['time'])<.1,'Media not paused'
        return {'media':k,'a':a,'b':b}

def act(page,s,side):
    a=s.get('action','check');loc=page.locator(select_for(s['selector'],side)) if s.get('selector') else None
    if a=='check':return
    if a=='click':
        # A human-reviewed reversible control is necessary, but not sufficient: reject submit/delete etc.
        meta=loc.evaluate('e=>({tag:e.tagName,type:e.type||"",label:(e.innerText||e.getAttribute("aria-label")||"").trim(),href:e.getAttribute("href")||"",download:e.hasAttribute("download")})')
        if meta['download'] or meta['type'] in ('submit','reset','file') or re.search(r'\b(delete|purchase|checkout|pay now|log out|sign out|submit|unsubscribe|remove account|comprar|excluir|pagar)\b',meta['label']+' '+meta['href'],re.I):raise ValueError('Potentially irreversible control refused')
        loc.click(timeout=4000)
    elif a in ('hover','focus'):getattr(loc,a)(timeout=4000)
    elif a=='press':page.keyboard.press(s['key'])
    elif a=='wheel':
        if loc:loc.hover(timeout=4000)
        page.mouse.wheel(0,s['y'])
    elif a=='scroll':
        if loc:loc.evaluate('(e,y)=>e.scrollTo({top:y,behavior:"instant"})',s['y'])
        else:page.evaluate('y=>scrollTo({top:y,behavior:"instant"})',s['y'])
    elif a in ('media-play','media-pause'):
        loc.evaluate('(e,play)=>play?e.play():e.pause()',a=='media-play',timeout=4000)

def track(page,tracks,side):
    return {k:page.locator(select_for(v,side)).evaluate('e=>{let r=e.getBoundingClientRect(),s=getComputedStyle(e);return {rect:[r.x,r.y,r.width,r.height],opacity:Number(s.opacity),transform:s.transform}}',timeout=1500) for k,v in tracks.items()}
def motion_capture(page,m,root,side,t0):
    root.mkdir(parents=True,exist_ok=True);frames=[]
    for ms in m['samples_ms']:
        remaining=ms-(time.perf_counter()-t0)*1000
        if remaining>0:page.wait_for_timeout(remaining)
        before=round((time.perf_counter()-t0)*1000,2);tracks=track(page,m['tracks'],side)
        page.screenshot(path=str(root/f'{ms}.png'),animations='allow',timeout=5000)
        after=round((time.perf_counter()-t0)*1000,2);frames.append({'ms':ms,'window':[before,after],'tracks':tracks,'file':f'{ms}.png'})
    return frames

def run_case(page,reset,c,folder,assets,view,side,fixture,base_url):
    folder.mkdir(parents=True,exist_ok=True);res={'id':c['id'],'status':'failed','steps':[],'motion':None}
    try:
        reset();
        for i,s in enumerate(c['steps']):
            row={'index':i,'status':'failed','action':s.get('action','check'),'expect':s.get('expect')}
            res['steps'].append(row)
            try:
                # Record pre-state for opened/closed visibility transitions, not just a click.
                e=s.get('expect');pre=None
                if e and e['kind'] in ('visible','hidden'):
                    pre=page.locator(select_for(e['selector'],side)).is_visible()
                act(page,s,side);t0=time.perf_counter()
                if c.get('motion') and c['motion']['after_step']==i:res['motion']=motion_capture(page,c['motion'],folder/'motion',side,t0)
                if e:
                    row['observed']=assert_state(page,e,side,fixture,base_url)
                    if e['kind'] in ('visible', 'hidden'):
                        # A zero-size transition can satisfy visibility before the page commits its final DOM.
                        page.wait_for_function("""() => new Promise(resolve =>
                            requestAnimationFrame(() => requestAnimationFrame(() => resolve(
                                !document.getAnimations().some(animation =>
                                    animation instanceof CSSTransition && animation.playState === 'running')
                            )))
                        )""", timeout=2500)
                        row['observed']=assert_state(page,e,side,fixture,base_url)
                    if e.get('changed') and pre is not None and pre==row['observed']['visible']:raise AssertionError('Expected visibility transition did not occur')
                snap(page,folder,f'step-{i:02}',assets,view);row['status']='passed'
            except Exception as exc:row['error']=str(exc)[:600];break
        if len(res['steps'])==len(c['steps']) and all(s['status']=='passed' for s in res['steps']):res['status']='passed'
    except Exception as e:res['status']='blocked';res['error']=str(e)[:600]
    write(folder/'case.json',res);return res

def landmarks(page,root,assets,view,initial):
    rows=[];max_steps=35;limit=False
    # Scroll the actual window and each visible internal scroll root; capture positions and contents.
    targets=[{'selector':None,'max':max(0,initial['document'][1]-initial['viewport'][1]),'height':initial['viewport'][1]}]+initial['scrolls']
    for index,t in enumerate(targets):
        if index>12:limit=True;break
        sel=t['selector'];maxy=int(t['max']);h=int(t['height']);loc=page.locator(sel) if sel else None
        positions=list(range(0,maxy,max(1,int(h*.8))))+[maxy] if maxy else []
        wheel_test=None
        if maxy:
            try:
                if loc:loc.hover(timeout=3000)
                else:page.mouse.move(5,min(h-5,max(5,h//2)))
                start=loc.evaluate('e=>e.scrollTop') if loc else page.evaluate('scrollY')
                direction = 1 if maxy - start >= start else -1
                page.mouse.wheel(0,direction*min(maxy, max(80,h//2)));page.wait_for_timeout(350)
                end=loc.evaluate('e=>e.scrollTop') if loc else page.evaluate('scrollY')
                wheel_test={'before':start,'after':end,'progress':direction*(end-start)>0}
                if not wheel_test['progress']:limit=True
            except Exception as e:wheel_test={'progress':False,'error':str(e)[:200]};limit=True
        if len(positions)>max_steps:positions=positions[:max_steps-1]+[maxy];limit=True
        for j,y in enumerate(positions):
            if len(rows)>=100:limit=True;break
            try:
                if loc:loc.evaluate('(e,y)=>e.scrollTo({top:y,behavior:"instant"})',y)
                else:page.evaluate('y=>scrollTo({top:y,behavior:"instant"})',y)
                page.wait_for_timeout(110)
                name=f'landmarks/root-{index:02}-{j:03}';p=snap(page,root,name,assets,view,compact=True);actual=loc.evaluate('e=>e.scrollTop') if loc else p['windowScroll'][1]
                rows.append({'path':name,'root':sel,'requested':y,'actual':actual,'status':'captured','wheel_test':wheel_test if j==0 else None,'max_after':loc.evaluate('e=>e.scrollHeight-e.clientHeight') if loc else p['document'][1]-p['viewport'][1]})
                if j==len(positions)-1 and rows[-1]['max_after']>actual+2:limit=True
            except Exception as e:rows.append({'root':sel,'requested':y,'status':'blocked','error':str(e)[:200]});break
        if loc:
            try:loc.evaluate('(e,y)=>e.scrollTo({top:y,behavior:"instant"})',t['top'])
            except Exception:limit=True
    try:
        page.evaluate('([x,y])=>scrollTo({left:x,top:y,behavior:"instant"})',initial['windowScroll'])
    except Exception:limit=True
    return rows,limit

def capture(args):
    require_os_isolation(fixture=bool(args.fixture))
    fixture=fixture_path(args.fixture) if args.fixture else None
    reference_preview = getattr(args, 'reference_preview', False)
    local=loopback_origin(args.url) if (args.side=='replica' or reference_preview) and not fixture else None
    if reference_preview and (fixture or args.side != 'source' or not local or local[0] != 'http'):
        raise ValueError('--reference-preview requires --side source and a loopback HTTP URL')
    if args.allow_local and not local:raise ValueError('Local preview must use an explicit loopback origin')
    if not args.authorized or not safe_http(args.url,local,resolve=False):raise ValueError('Authorized HTTP(S) URL required')
    if args.allow_origin and (fixture or args.side != 'source' or reference_preview):
        raise ValueError('--allow-origin applies only to live source capture')
    allowed_origins = source_scope(args.url, args.allow_origin) if not fixture and args.side == 'source' and not reference_preview else ()
    spec=spec_validate(read(Path(args.spec))) if args.spec else {'cases':[]};views=view_map(args.views);root=fresh(args.out);assets=Assets(root)
    manifest={'schema':5,'side':args.side,'url':args.url,'fixture':bool(args.fixture),'strategy':args.strategy,'spec':spec,'spec_hash':sha(json.dumps(spec,sort_keys=True).encode()),'views':{},'status':'partial','authorization':args.authorized,'created':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
    if allowed_origins:
        manifest['source_origins'] = list(allowed_origins)
    if reference_preview:
        manifest['reference_preview'] = True
    write(root/'manifest.json',manifest);assets.save()
    for view,vp in views.items():
        folder=root/view;folder.mkdir();row={'status':'blocked','viewport':vp};manifest['views'][view]=row
        try:
            with browser_session(args.url,fixture,vp,args.chromium,args.isolated_network,args.allow_local,args.allow_unsandboxed,args.side,assets,view,args.theme,args.reduced_motion,allowed_origins,reference_preview) as (page,cdp,headers,blocked,errors,reset,proxy,network,env):
                row['environment']=env;initial=snap(page,folder,'initial',assets,view);row['warnings']=cdp_capture(page,cdp,headers,folder,assets,view)
                row['observed_url']=initial['observedURL'];row['title']=initial['title']
                if not args.fixture and re.search(r'^(access denied|just a moment|attention required|captcha|403 forbidden|429 too many requests|404 not found)',initial['title'],re.I):row['warnings'].append('Possible challenge/error page; verify source identity')
                row['landmarks'],row['coverage_limited']=landmarks(page,folder,assets,view,initial)
                snap(page,folder,'returned',assets,view)
                row['cases']=[run_case(page,reset,c,folder/'cases'/c['id'],assets,view,args.side,bool(args.fixture),args.url) for c in spec['cases'] if view in c['views']]
                write(folder/'network.json',{'responses':network,'blocked':blocked,'note':'Metadata only; no authenticated headers, response bodies or HAR replay.'})
                row.update(status='captured',blocked_requests=blocked,proxy_failures=proxy.failures if proxy else [],errors=errors,unsupported=initial['unsupported'],animations=initial['animations'],truncated=initial['truncated'])
        except Exception as e:row['error']=str(e)[:800]
        assets.save();write(root/'manifest.json',manifest)
    manifest['status']='captured' if all(v['status']=='captured' for v in manifest['views'].values()) else 'partial';write(root/'manifest.json',manifest)
    seal(root)
    return manifest
