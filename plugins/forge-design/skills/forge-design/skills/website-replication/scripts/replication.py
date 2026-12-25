#!/usr/bin/env python3
"""Evidence-first website replication. Python 3.10+, Playwright and Pillow.
No automatic license grants; captured assets are reference evidence only.
"""
from __future__ import annotations
import argparse, base64, hashlib, json, os, re, shutil, sys, time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, unquote_to_bytes
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
DEFAULT_VIEWS = [('desktop',1440,900),('mobile',390,844),('tablet',768,1024)]
MAX_ASSET = 20*1024*1024
MAX_TOTAL = 180*1024*1024
MAX_FILES = 1500
MIME_EXT = {'image/jpeg':'.jpg','image/png':'.png','image/webp':'.webp','image/avif':'.avif','image/gif':'.gif','image/svg+xml':'.svg','image/x-icon':'.ico','image/vnd.microsoft.icon':'.ico','font/woff2':'.woff2','font/woff':'.woff','font/ttf':'.ttf','font/otf':'.otf','application/font-woff':'.woff','application/font-woff2':'.woff2','application/x-font-woff':'.woff','text/css':'.css.txt'}
EXTS={'.jpg','.jpeg','.png','.webp','.avif','.gif','.svg','.ico','.woff','.woff2','.ttf','.otf','.css'}

def digest(data): return hashlib.sha256(data).hexdigest()
def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
def load(path): return json.loads(path.read_text(encoding='utf-8'))
def now(): return datetime.now(timezone.utc).isoformat()
def safe_url(raw):
    if not raw: return None
    try:
        u=urlsplit(raw)
        if u.scheme in ('http','https'):
            # No userinfo, query or fragment in persisted URLs; opaque identity keeps variants distinct.
            return urlunsplit((u.scheme,u.netloc.rsplit('@',1)[-1],u.path,'',''))
        return f'[{u.scheme or "unknown"} reference]'
    except ValueError: return '[invalid URL]'
def key(raw):
    # Fragment identifies an SVG symbol, not the transferred resource.
    return digest((raw if raw.startswith(('data:','blob:')) else raw.split('#',1)[0]).encode()) if raw else None

def redact_style(s):
    return re.sub(r'url\(\s*(?:"([^"]*)"|\'([^\']*)\'|([^)]*))\s*\)',lambda m: 'url('+str(safe_url(next(x for x in m.groups() if x is not None).strip()))+')',s)
def scrub(value):
    if isinstance(value,dict): return {k:scrub(v) for k,v in value.items()}
    if isinstance(value,list): return [scrub(v) for v in value]
    if isinstance(value,str) and 'url(' in value: return redact_style(value)
    return value

def validate_url(url):
    u=urlsplit(url)
    if u.scheme not in ('http','https') or not u.hostname or u.username or u.password: raise ValueError('Use HTTP(S) URL without credentials')
    return url

def new_dir(path):
    path=Path(path).resolve()
    if path.exists() and any(path.iterdir()): raise ValueError(f'Output is not empty: {path}; use a new run directory')
    path.mkdir(parents=True,exist_ok=True)
    return path

class AssetStore:
    def __init__(self, root):
        self.root=root; self.records={}; self.urls={}; self.failures=[]; self.total=0
    def fail(self,url,reason): self.failures.append({'source':safe_url(url),'url_key':key(url),'reason':reason})
    def save(self,url,data,mime,view,kind=None):
        mime=mime.split(';')[0].strip().lower(); k=key(url)
        ext=MIME_EXT.get(mime)
        if not ext:
            try: ext=Path(urlsplit(url).path).suffix.lower()
            except ValueError: ext=''
            if ext not in EXTS: return None
            if ext=='.css': ext='.css.txt'
        if not data or len(data)>MAX_ASSET: self.fail(url,'empty or exceeds per-file cap'); return None
        # Reject HTML/JSON error bodies masquerading as image/font responses.
        head=data[:512].lstrip().lower()
        if head.startswith((b'<!doctype html',b'<html',b'{',b'[')) and ext!='.css.txt': self.fail(url,'unexpected body'); return None
        h=digest(data)
        if h not in self.records:
            if len(self.records)>=MAX_FILES or self.total+len(data)>MAX_TOTAL: self.fail(url,'capture budget reached'); return None
            # SVG and CSS are inert evidence; never automatically import into the app.
            if ext=='.svg': ext='.svg.txt'
            file='assets/'+h[:24]+ext
            (self.root/'assets').mkdir(exist_ok=True)
            (self.root/file).write_bytes(data)
            self.records[h]={'file':file,'sha256':h,'bytes':len(data),'mime':mime,'sources':[],'rights':'unverified; evidence only until reuse is authorized'}
            self.total+=len(data)
        record=self.records[h]; source={'url':safe_url(url),'url_key':k,'view':view,'kind':kind}
        if source not in record['sources']: record['sources'].append(source)
        # URL identity is scoped to capture view; same URL can vary with headers/device.
        self.urls[(view,k)]=h
        return h
    def response(self,response,view):
        url=response.url
        try:
            typ=response.request.resource_type; mime=response.headers.get('content-type','').split(';')[0].lower(); ext=Path(urlsplit(url).path).suffix.lower()
            if typ not in ('image','font','stylesheet') and mime not in MIME_EXT and ext not in EXTS: return
            if response.status not in range(200,300): self.fail(url,f'HTTP {response.status}'); return
            if int(response.headers.get('content-length','0') or '0')>MAX_ASSET: self.fail(url,'announced size exceeds cap'); return
            h=self.save(url,response.body(),mime,view,typ)
            # DOM often retains the pre-redirect URL. Keep the chain as an alias.
            request=response.request.redirected_from
            while h and request:
                alias=request.url; self.urls[(view,key(alias))]=h
                record={'url':safe_url(alias),'url_key':key(alias),'view':view,'kind':'redirect-alias'}
                if record not in self.records[h]['sources']: self.records[h]['sources'].append(record)
                request=request.redirected_from
        except Exception as e: self.fail(url,type(e).__name__)
    def embedded(self,url,view):
        try:
            meta, payload=url.split(',',1); mime=meta[5:].split(';')[0]
            if len(payload)>MAX_ASSET*2: raise ValueError('data URI exceeds cap')
            data=base64.b64decode(payload,validate=True) if ';base64' in meta else unquote_to_bytes(payload)
            return self.save(url,data,mime,view,'embedded')
        except Exception: self.fail(url,'embedded resource unavailable'); return None
    def write(self): dump(self.root/'asset-manifest.json',{'files':list(self.records.values()),'failures':self.failures,'bytes':self.total,'limits':{'files':MAX_FILES,'bytes':MAX_TOTAL,'per_file':MAX_ASSET}})

def settle(page,lazy=True):
    warnings=[]
    if lazy:
        result=page.evaluate('''async () => {const delay=ms=>new Promise(r=>setTimeout(r,ms));let reached=false;for(let i=0;i<100;i++){const bottom=Math.max(0,document.documentElement.scrollHeight-innerHeight);if(scrollY>=bottom){reached=true;break;}scrollTo(0,Math.min(bottom,scrollY+Math.max(250,Math.floor(innerHeight*.8))));await delay(65);}scrollTo(0,0);return reached}''')
        if not result: warnings.append('lazy-scroll limit reached; inspect remaining content')
    ready=page.evaluate('''async () => {const images=[...document.images]; const wait=Promise.all([document.fonts.ready,...images.map(i=>i.decode().catch(()=>{}))]);return await Promise.race([wait.then(()=>true),new Promise(r=>setTimeout(()=>r(false),6000))])}''')
    if not ready: warnings.append('font/image readiness timed out')
    page.wait_for_timeout(250)
    return warnings

def inventory(page,store,view,max_elements=20000):
    data=page.evaluate((HERE/'inspect_page.js').read_text(),{'maxElements':max_elements})
    for item in data['assets']:
        raw=item.pop('url',None)
        item['source']=safe_url(raw); item['url_key']=key(raw)
        if raw and '#' in raw and item['kind']=='svg-use': item['symbol']=raw.rsplit('#',1)[1]
        h=store.urls.get((view,key(raw))) if raw else None
        if not h and raw and raw.startswith('data:'): h=store.embedded(raw,view)
        # Do not bypass restrictions or silently re-fetch a failed/protected resource.
        item['sha256']=h; item['file']=store.records[h]['file'] if h else None
    for svg in data['inline_svgs']:
        markup=svg.pop('markup'); payload=markup.encode(); h=digest(payload)
        # Evidence only, bounded and inert. No live embedding.
        file=None
        if len(payload)<=MAX_ASSET and store.total+len(payload)<=MAX_TOTAL and len(store.records)<MAX_FILES:
            if h not in store.records:
                file='assets/'+h[:24]+'.svg.txt'; (store.root/'assets').mkdir(exist_ok=True); (store.root/file).write_bytes(payload)
                store.records[h]={'file':file,'sha256':h,'bytes':len(payload),'mime':'image/svg+xml','sources':[],'rights':'unverified; evidence only'}; store.total+=len(payload)
            file=store.records[h]['file']; store.records[h]['sources'].append({'view':view,'kind':'inline-svg','selector':svg['selector']})
        svg.update(sha256=h,file=file)
    for s in data['stylesheets']: s['url']=safe_url(s['url']); s['font_rules']=[redact_style(r) for r in s['font_rules']]
    data['source_links']=[safe_url(x) for x in data['source_links']]
    return scrub(data)

def capture_page(page,root,store,view,max_elements=20000,full=True):
    target=root/view; target.mkdir(exist_ok=True)
    warnings=settle(page)
    page.screenshot(path=str(target/'fold.png'),animations='disabled',timeout=45000)
    complete=True
    if full:
        try:
            height=page.evaluate('document.documentElement.scrollHeight')
            if height>30000 or height*page.viewport_size['width']*page.evaluate('devicePixelRatio')**2>45_000_000: raise ValueError('full-page capture exceeds pixel budget; use section/state captures')
            page.screenshot(path=str(target/'full.png'),full_page=True,animations='disabled',timeout=45000)
        except Exception as e: complete=False; warnings.append(f'full capture unavailable: {type(e).__name__}: {str(e)[:200]}')
    data=inventory(page,store,view,max_elements)
    dump(target/'inventory.json',data)
    if data['truncated']: warnings.append('inventory capped: '+', '.join(data['truncated']))
    return {'name':view,'url':safe_url(page.url),'title':data['title'],'page_size':data['page_size'],'full':complete if full else False,'warnings':warnings,'inventory':'%s/inventory.json'%view,'fold':'%s/fold.png'%view,'full_image':'%s/full.png'%view if full and complete else None}

def parse_views(raw):
    if not raw: return DEFAULT_VIEWS
    views=[]
    for v in raw:
        m=re.fullmatch(r'([a-zA-Z0-9_-]+):(\d+)x(\d+)',v)
        if not m: raise ValueError('Viewport format name:WIDTHxHEIGHT')
        name,w,h=m[1],int(m[2]),int(m[3]);
        if not (240<=w<=3840 and 200<=h<=2160) or name in ['replica','assets'] or name in [x[0] for x in views]: raise ValueError('Invalid or duplicate viewport')
        views.append((name,w,h))
    return views

def run_capture(url,root,settings,views,executable=None,max_elements=20000):
    store=AssetStore(root); run={'schema':2,'url':safe_url(url),'created':now(),'settings':settings,'expected_views':[{'name':name,'viewport':[w,h]} for name,w,h in views],'views':[],'status':'blocked'}
    dump(root/'run.json',run)
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True,**({'executable_path':executable} if executable else {}))
            run['browser_version']=browser.version
            for name,w,h in views:
                ctx=None; record={'name':name,'viewport':[w,h],'status':'blocked'}
                try:
                    ctx=browser.new_context(viewport={'width':w,'height':h},device_scale_factor=settings['scale'],locale=settings['locale'],timezone_id=settings['timezone'],color_scheme=settings['theme'],reduced_motion=settings['motion'])
                    page=ctx.new_page(); errors=[]
                    page.on('pageerror',lambda error: errors.append(str(error)[:300]))
                    page.on('response',lambda r:store.response(r,name))
                    page.on('requestfailed',lambda r:store.fail(r.url,str(r.failure)) if r.resource_type in ('image','font','stylesheet') else None)
                    response=page.goto(url,wait_until='domcontentloaded',timeout=30000)
                    if response is None or response.status>=400: raise RuntimeError(f'Original/replica navigation returned HTTP {response.status if response else "unknown"}')
                    record.update(capture_page(page,root,store,name,max_elements)); record['page_errors']=errors; record['status']='captured' if record['full'] and not record['warnings'] else 'partial'
                except Exception as e: record['error']=str(e).replace(url,safe_url(url) or '[URL]')[:700]
                finally:
                    if ctx: ctx.close()
                    run['views'].append(record); dump(root/'run.json',run); store.write()
                    print(name,record['status'],record.get('error',''),flush=True)
            browser.close()
    except Exception as e: run['error']=str(e)[:700]
    statuses=[v['status'] for v in run['views']]; run['status']='captured' if statuses and all(s=='captured' for s in statuses) and len(statuses)==len(views) else 'partial' if any(s in ('captured','partial') for s in statuses) else 'blocked'
    dump(root/'run.json',run); store.write(); return run

# Comparison functions deliberately do not equate pixel similarity with fidelity.
def literal(data):
    return [b['text'] for b in data.get('text_blocks',[]) if b['text']]+[o for c in data.get('controls',[]) for o in c.get('options',[]) or []]
def counter_delta(a,b): return [{'text':s,'count':n} for s,n in (Counter(a)-Counter(b)).items()]
def content_diff(a,b):
    x,y=literal(a),literal(b)
    controls=lambda d:[(c.get('role'),c.get('text'),tuple(c.get('options') or [])) for c in d.get('controls',[])]
    ca,cb=controls(a),controls(b)
    return {'reference_count':len(x),'replica_count':len(y),'missing':counter_delta(x,y),'extra':counter_delta(y,x),'same_order':x==y,'same_joined_text':' '.join(x)==' '.join(y),'controls_equal':ca==cb,'missing_controls':[{'role':v[0],'text':v[1],'options':list(v[2]),'count':n} for v,n in (Counter(ca)-Counter(cb)).items()], 'note':'Case and punctuation preserved; DOM segmentation can differ. Review actual visible copy, including canvas and generated text.'}
def asset_diff(a,b):
    orig=a.get('assets',[])+a.get('inline_svgs',[]); rep=b.get('assets',[])+b.get('inline_svgs',[])
    matches=defaultdict(list)
    for i in rep:
        if i.get('sha256'): matches[i['sha256']].append(i)
    missing=[]; review=[]; placement=[]
    for i in orig:
        h=i.get('sha256'); item={k:i.get(k) for k in ('selector','kind','source','bounds','sha256','fit','position','natural','loaded')}
        if h and matches[h]:
            def distance(j):
                return sum(abs(i.get('bounds',{}).get(k,0)-j.get('bounds',{}).get(k,0)) for k in ('x','y','w','h'))
            j=min(matches[h],key=distance); matches[h].remove(j)
            if distance(j)>2 or i.get('fit')!=j.get('fit') or i.get('position')!=j.get('position') or i.get('symbol')!=j.get('symbol'):
                placement.append({'reference':item,'replica':{k:j.get(k) for k in ('selector','kind','bounds','fit','position','symbol')}})
        elif h: missing.append(item)
        else: review.append(item)
    return {'reference_count':len(orig),'replica_count':len(rep),'unmatched_original_bytes':missing,'unresolved_or_manual':review,'placement_candidates':placement,'note':'Exact hashes/counts are candidates only; re-encoding or equivalent SVG may differ. Check placement, crop, style and rights separately.'}
def layout_diff(a,b):
    """Match unique text anchors, not selectors that assume the same HTML stack."""
    def anchors(d):
        items=defaultdict(list); elements={e['selector']:e for e in d.get('elements',[])}
        for block in d.get('text_blocks',[]):
            if len(block['text'])>=3 and block['selector'] in elements:
                items[block['text']].append((block,elements[block['selector']]))
        return items
    x,y=anchors(a),anchors(b); mismatches=[]; matched=0
    keys=('fontFamily','fontSize','fontWeight','lineHeight','letterSpacing','color','textAlign','textTransform')
    for label,items in x.items():
        if len(items)!=1 or len(y.get(label,[]))!=1: continue
        matched+=1; (t1,e1),(t2,e2)=items[0],y[label][0]; g1,g2=t1['bounds'],t2['bounds']
        delta={k:round(g2[k]-g1[k],2) for k in ('x','y','w','h')}; styles={k:[e1['style'].get(k),e2['style'].get(k)] for k in keys if e1['style'].get(k)!=e2['style'].get(k)}
        if styles or any(abs(v)>1 for v in delta.values()): mismatches.append({'text':label,'reference_selector':e1['selector'],'replica_selector':e2['selector'],'reference_bounds':g1,'delta_css_px':delta,'styles':styles})
    fonts=lambda d:sorted({(f['family'],f['weight'],f['style'],f['status']) for f in d.get('fonts',[])})
    return {'unique_text_anchors_matched':matched,'geometry_or_style_candidates':mismatches,'reference_fonts':fonts(a),'replica_fonts':fonts(b),'note':'Candidate differences only; font names and DOM structure can differ while rendering equivalently.'}

def within(root,relative):
    candidate=(root/relative).resolve()
    if not candidate.is_relative_to(root.resolve()): raise ValueError('Evidence path leaves run directory')
    return candidate

def visual_pair(a,b,out,threshold=24):
    out.mkdir(parents=True,exist_ok=True)
    with Image.open(a) as im, Image.open(b) as im2:
        x=im.convert('RGB'); y=im2.convert('RGB')
        # No rescaling: native-pixel evidence, even when heights differ.
        w=x.width+y.width+12; h=max(x.height,y.height)
        if w*h<=100_000_000:
            side=Image.new('RGB',(w,h),(80,80,80)); side.paste(x,(0,0)); side.paste(y,(x.width+12,0)); side.save(out/'side-by-side.png')
        result={'reference_size':list(x.size),'replica_size':list(y.size),'comparable':x.size==y.size}
        if x.size!=y.size: result['reason']='Different dimensions; no pixel score. Compare corresponding regions without scaling.'; return result
        if x.width*x.height>45_000_000: result.update(comparable=False,reason='Image exceeds metric memory budget; compare smaller sections.'); return result
        diff=ImageChops.difference(x,y); Image.blend(x,y,.5).save(out/'overlay.png')
        diff.point(lambda v:min(255,v*4)).save(out/'heatmap.png')
        channels=[c.point(lambda v:255 if v>threshold else 0) for c in diff.split()]; mask=ImageChops.lighter(ImageChops.lighter(*channels[:2]),channels[2]); n=x.width*x.height; hist=diff.histogram()
        pct=lambda m:round(100*(1-m.histogram()[0]/(m.width*m.height)),4)
        tiles=[]
        for yy in range(0,x.height,256):
            for xx in range(0,x.width,256):
                box=(xx,yy,min(xx+256,x.width),min(yy+256,x.height)); score=pct(mask.crop(box)); tiles.append({'bounds':box,'changed_pct':score})
        result.update(threshold=threshold,changed_pct=pct(mask),mae=round(sum(i*hist[c*256+i] for c in range(3) for i in range(256))/(n*3),4),worst_tiles=sorted(tiles,key=lambda t:t['changed_pct'],reverse=True)[:30]); return result

def region_pairs(a,b,ref_img,rep_img,out,threshold,scale=1):
    results=[]; out.mkdir(parents=True,exist_ok=True)
    def sections(d):
        groups=defaultdict(list)
        for item in d.get('sections',[]):
            if item['label'] and item['tag'] not in ('main',): groups[('section',item['label'])].append(item)
        # A reference may use divs instead of semantic sections; heading bands are an independent fallback.
        headings=sorted([t for t in d.get('text_blocks',[]) if t.get('tag') in ('h1','h2')],key=lambda t:t['bounds']['y'])
        for i,t in enumerate(headings):
            y=t['bounds']['y']; end=headings[i+1]['bounds']['y'] if i+1<len(headings) else d['page_size'][1]
            if end-y>20: groups[('heading-band',t['text'])].append({'bounds':{'x':0,'y':y,'w':d['page_size'][0],'h':end-y}})
        return groups
    aa,bb=sections(a),sections(b)
    with Image.open(ref_img) as r, Image.open(rep_img) as p:
        def crop(im,bounds):
            x,y,w,h=[bounds[k]*scale for k in ('x','y','w','h')]; rect=(max(0,round(x)),max(0,round(y)),min(im.width,round(x+w)),min(im.height,round(y+h)))
            return im.crop(rect) if rect[2]>rect[0] and rect[3]>rect[1] else None
        for k,items in aa.items():
            if len(results)>=40: break
            if len(items)!=1 or len(bb.get(k,[]))!=1: results.append({'label':k[1],'kind':k[0],'status':'unpaired/ambiguous'}); continue
            first,second=items[0],bb[k][0]; x=crop(r,first['bounds']); y=crop(p,second['bounds'])
            if not x or not y: continue
            d=out/f'{len(results):02d}'; d.mkdir(); x.save(d/'reference.png'); y.save(d/'replica.png')
            results.append({'label':k[1],'kind':k[0],'directory':d.name,'reference_bounds':first['bounds'],'replica_bounds':second['bounds'],**visual_pair(d/'reference.png',d/'replica.png',d,threshold)})
    return results

def triage(report,out):
    lines=['# Replication triage','',f"Status: **{report['status']}**. This is not a visual fidelity certificate.",'','Read the complete JSON and actual screenshots. Fix material discrepancies, recapture into a new iteration directory, and retain previous evidence.','']
    for v in report['views']:
        lines+=['## '+v['name']+' — '+v['status']]
        if v.get('reason'): lines.append('- Blocker: '+v['reason'])
        c=v.get('content',{}); a=v.get('assets',{}); l=v.get('layout',{})
        if c: lines.append(f"- Literal text: {len(c['missing'])} distinct missing fragments; {len(c['extra'])} extra; controls equal: {c['controls_equal']}.")
        if a: lines.append(f"- Assets: {len(a['unmatched_original_bytes'])} unmatched original occurrences; {len(a['unresolved_or_manual'])} unresolved/manual; {len(a['placement_candidates'])} placement/crop candidates.")
        if l: lines.append(f"- Typography/geometry: {len(l['geometry_or_style_candidates'])} differing matched text anchors.")
        if 'page_size_delta' in v: lines.append('- Page dimensions delta (CSS px): '+str(v['page_size_delta']))
        for pair in v['pairs']:
            lines.append(f"- {pair['kind']}: "+(f"{pair['changed_pct']}% pixels above diagnostic threshold; MAE {pair['mae']}." if pair.get('comparable') else pair.get('reason','not comparable')))
        for section in sorted([s for s in v.get('sections',[]) if s.get('directory')],key=lambda s:(not s.get('comparable'),s.get('changed_pct',0)),reverse=True)[:8]:
            lines.append(f"  - Inspect {section['label']} ({section['kind']}): {v['name']}/sections/{section['directory']}/")
        lines.append('')
    lines+=['## Manual completion review','- [ ] Confirm the original page and state, not an error or challenge page.','- [ ] Review permitted assets, literal copy, typography, geometry and sections; explain all material gaps.','- [ ] Compare important menus, overlays, interactive states and motion; run local frontend checks.','- [ ] Record observed mismatch → change → recheck. Do not claim completion while unreviewed material gaps remain.','- [ ] Include before/after screenshots, final comparison and rights/blocked-resource notes in the handoff.']
    (out/'triage.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')

def compare_runs(reference,replica,out,threshold=24):
    if reference.resolve()==replica.resolve(): raise ValueError('Reference and replica must be different capture runs')
    r=load(reference/'run.json'); p=load(replica/'run.json'); report={'schema':2,'reference':os.path.relpath(reference,out),'replica':os.path.relpath(replica,out),'settings_match':r['settings']==p['settings'],'browser_match':r.get('browser_version')==p.get('browser_version') and bool(r.get('browser_version')),'views':[],'status':'blocked'}
    report['reference_capture_status']=r.get('status'); report['replica_capture_status']=p.get('status')
    report['same_recorded_url']=bool(r.get('url')) and r.get('url')==p.get('url')
    expected=r.get('expected_views') or r['views']
    for expected_view in expected:
        a=next((v for v in r['views'] if v['name']==expected_view['name']),{**expected_view,'status':'blocked'})
        b=next((v for v in p['views'] if v['name']==a['name']),None); name=a['name']; row={'name':name,'status':'blocked','pairs':[]}; report['views'].append(row)
        if not re.fullmatch(r'[a-zA-Z0-9_-]+',name) or name in ('assets','replica'): row['reason']='Invalid viewport name'; continue
        if not b or a['status']=='blocked' or b['status']=='blocked' or a['viewport']!=b['viewport'] or not report['settings_match']: row['reason']='Missing/blocked or mismatched capture conditions'; continue
        try:
            vout=out/name; vout.mkdir(exist_ok=True); ai=load(within(reference,a['inventory'])); bi=load(within(replica,b['inventory'])); row['content']=content_diff(ai,bi); row['assets']=asset_diff(ai,bi); row['layout']=layout_diff(ai,bi); row['page_size_delta']=[y-x for x,y in zip(ai['page_size'],bi['page_size'])]; row['capture_warnings']=a.get('warnings',[])+b.get('warnings',[])
            for kind in ('fold','full_image'):
                if not a.get(kind) or not b.get(kind): row['pairs'].append({'kind':kind,'comparable':False,'reason':'Missing capture'}); continue
                result=visual_pair(within(reference,a[kind]),within(replica,b[kind]),vout/kind,threshold); row['pairs'].append({'kind':kind,**result})
            if a.get('full_image') and b.get('full_image'): row['sections']=region_pairs(ai,bi,within(reference,a['full_image']),within(replica,b['full_image']),vout/'sections',threshold,r['settings']['scale'])
            incomplete=any(not x['comparable'] for x in row['pairs']) or bool(row['capture_warnings']) or not report['browser_match'] or report['same_recorded_url'] or a['status']!='captured' or b['status']!='captured'
            mismatch=not row['content']['same_joined_text'] or not row['content']['controls_equal'] or bool(row['assets']['unmatched_original_bytes'] or row['assets']['unresolved_or_manual'] or row['assets']['placement_candidates']) or bool(row['layout']['geometry_or_style_candidates']) or row['layout']['reference_fonts']!=row['layout']['replica_fonts'] or any(x.get('mae',0)>0 for x in row['pairs'])
            row['status']='partial' if incomplete else 'review_required' if mismatch else 'compared_no_flagged_difference'
        except Exception as e: row['reason']=str(e)[:500]
    if report['views'] and all(v['status']=='compared_no_flagged_difference' for v in report['views']): report['status']='compared_no_flagged_difference'
    elif any(v['status']!='blocked' for v in report['views']): report['status']='partial' if any(v['status'] in ('blocked','partial') for v in report['views']) else 'review_required'
    report['note']='Automated diagnostics, not a fidelity certificate. Inspect original assets, full-page sections, states, motion and local interactions.'; dump(out/'comparison-summary.json',report); triage(report,out); return report

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    doctor=sub.add_parser('doctor'); doctor.add_argument('--chromium',default=os.getenv('CHROMIUM_PATH'))
    cap=sub.add_parser('capture'); cap.add_argument('url'); cap.add_argument('out'); cap.add_argument('--viewport',action='append'); cap.add_argument('--locale',default='en-US'); cap.add_argument('--timezone',default='UTC'); cap.add_argument('--theme',choices=['light','dark','no-preference'],default='light'); cap.add_argument('--motion',choices=['reduce','no-preference'],default='reduce'); cap.add_argument('--scale',type=float,default=1); cap.add_argument('--chromium',default=os.getenv('CHROMIUM_PATH')); cap.add_argument('--max-elements',type=int,default=20000)
    check=sub.add_parser('check'); check.add_argument('reference'); check.add_argument('url'); check.add_argument('out'); check.add_argument('--chromium',default=os.getenv('CHROMIUM_PATH')); check.add_argument('--threshold',type=int,default=24)
    cmp=sub.add_parser('compare'); cmp.add_argument('reference'); cmp.add_argument('replica'); cmp.add_argument('out'); cmp.add_argument('--threshold',type=int,default=24)
    args=p.parse_args()
    try:
        if args.cmd=='doctor':
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                b=pw.chromium.launch(headless=True,**({'executable_path':args.chromium} if args.chromium else {})); pg=b.new_page(); pg.set_content('<p>replication doctor</p>'); assert pg.locator('p').inner_text()=='replication doctor'; print('Browser launched:',b.version,'; synthetic rendering OK; network access not tested'); b.close()
            return 0
        if args.cmd=='capture':
            validate_url(args.url); views=parse_views(args.viewport)
            if not .5<=args.scale<=3 or not 100<=args.max_elements<=100000: raise ValueError('Invalid scale or element budget')
            run=run_capture(args.url,new_dir(args.out),{'locale':args.locale,'timezone':args.timezone,'theme':args.theme,'motion':args.motion,'scale':args.scale},views,args.chromium,args.max_elements); print(run['status']); return 0 if run['status']=='captured' else 2
        if not 0<=args.threshold<=255: raise ValueError('Threshold must be between 0 and 255')
        if args.cmd=='check':
            validate_url(args.url); ref=Path(args.reference).resolve(); baseline=load(ref/'run.json'); root=new_dir(args.out)
            views=parse_views([f"{v['name']}:{v['viewport'][0]}x{v['viewport'][1]}" for v in (baseline.get('expected_views') or baseline['views'])])
            if not baseline.get('views') or not any(v['status']!='blocked' for v in baseline['views']): raise ValueError('Reference has no captured viewports; do not compare guesses')
            rep=root/'replica'; rep.mkdir(); run_capture(args.url,rep,baseline['settings'],views,args.chromium)
            report=compare_runs(ref,rep,root,args.threshold)
        else: report=compare_runs(Path(args.reference).resolve(),Path(args.replica).resolve(),new_dir(args.out),args.threshold)
        print(report['status']); return 0 if report['status']=='compared_no_flagged_difference' else 3 if report['status']=='review_required' else 2
    except Exception as e: print(f'ERROR: {e}',file=sys.stderr); return 2
if __name__=='__main__': raise SystemExit(main())
