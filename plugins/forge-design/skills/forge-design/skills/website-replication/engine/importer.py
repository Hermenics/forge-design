"""Editable, inert HTML/CSS baseline. Never execute downloaded scripts."""
from pathlib import Path
from urllib.parse import urljoin, urldefrag, urlsplit
import re, mimetypes, base64
import tinycss2 as css
from bs4 import BeautifulSoup
from lxml import etree
from core import read,write,fresh,inside,sha,integrity

MIME_EXT={'image/png':'.png','image/jpeg':'.jpg','image/webp':'.webp','image/gif':'.gif','image/avif':'.avif','image/x-icon':'.ico','image/vnd.microsoft.icon':'.ico','image/svg+xml':'.svg','font/woff2':'.woff2','font/woff':'.woff','font/ttf':'.ttf','font/otf':'.otf','application/font-woff':'.woff','application/font-woff2':'.woff2','application/x-font-woff':'.woff','video/mp4':'.mp4','video/webm':'.webm','audio/mpeg':'.mp3','audio/ogg':'.ogg','audio/wav':'.wav'}

def _svg_css_safe(text):
    # Treat any non-local URL, @import, or unknown resource-bearing function as unsafe.
    def safe_tokens(tokens):
        for t in tokens or []:
            if t.type=='url' and not t.value.startswith('#'):return False
            if t.type=='function':
                if t.lower_name=='url':
                    v=''.join(x.value if x.type in ('string','ident') else css.serialize([x]) for x in t.arguments).strip()
                    if not v.startswith('#'):return False
                elif t.lower_name in ('image-set','-webkit-image-set','src','image','paint'):return False
                elif not safe_tokens(t.arguments):return False
            if hasattr(t,'content') and not safe_tokens(t.content):return False
        return True
    if re.search(r'@\s*import|expression\s*\(|javascript\s*:',text,re.I):return False
    for r in css.parse_stylesheet(text,skip_comments=True,skip_whitespace=True):
        if r.type=='at-rule' and r.lower_at_keyword in ('import','namespace'):return False
    return safe_tokens(css.parse_component_value_list(text))

def clean_svg(b):
    parser=etree.XMLParser(resolve_entities=False,no_network=True,load_dtd=False,huge_tree=False)
    root=etree.fromstring(b,parser=parser)
    if etree.QName(root).localname!='svg':raise ValueError('Not SVG')
    tree=root.getroottree();changed=bool(tree.docinfo.doctype or tree.xpath('//processing-instruction()'))
    for node in list(root.iter()):
        if not isinstance(node.tag,str):
            if isinstance(node,etree._Comment):continue
            if node.getparent() is not None:node.getparent().remove(node);changed=True
            continue
        if node is not root and node.getparent() is None:continue
        tag=etree.QName(node).localname.lower()
        if tag in ('script','foreignobject','iframe','object','embed','animate','set','animatemotion','animatetransform') or (tag=='style' and not _svg_css_safe(''.join(node.itertext()))):
            if node.getparent() is not None:node.getparent().remove(node);changed=True
            continue
        for a,v in list(node.attrib.items()):
            key=etree.QName(a).localname.lower()
            if key.startswith('on') or (key=='style' and not _svg_css_safe(v)) or (key in ('href','src') and not v.startswith('#')) or ('url(' in v.lower() and not _svg_css_safe(v)) or (key=='base' and a.startswith('{http://www.w3.org/XML/1998/namespace}')):
                del node.attrib[a];changed=True
    # Preserve exact original bytes for safe SVGs, including artwork and CSS.
    return etree.tostring(root,encoding='utf-8') if changed else b

def quote(s):return '"'+s.replace('\\','\\\\').replace('"','\\"').replace('\n','\\a ')+'"'

class Importer:
    def __init__(self,root,out,view,authorized):
        self.root=root;self.out=out;self.view=view;self.assets=read(root/'assets.json');self.urls=self.assets['by_view'].get(view,{});self.authorized=authorized;self.missing=[];self.exported={};self.warnings=[]
    def lookup(self,u):
        h=self.urls.get(u)
        if h:return h
        # Only use a cross-viewport asset if every observed variant agrees.
        vals={m[u] for m in self.assets['by_view'].values() if u in m}
        return next(iter(vals)) if len(vals)==1 else None
    def bytes(self,h):
        r=self.assets['records'][h];b=inside(self.root,r['file']).read_bytes()
        if sha(b)!=h:raise ValueError('Asset hash mismatch')
        return r,b
    def asset(self,raw,base):
        if not raw or raw == 'data:,' or raw.startswith('#'):return raw
        u,fragment=urldefrag(urljoin(base,raw));h=self.lookup(u)
        if not h:
            # data URLs in CSS/HTML are already bytes supplied by the authorized page.
            if u.startswith('data:'):
                try:
                    from urllib.parse import unquote_to_bytes
                    header,body=u.split(',',1);mime=header[5:].split(';')[0];b=base64.b64decode(body,validate=True) if ';base64' in header else unquote_to_bytes(body)
                    if len(b)>20*1024**2:raise ValueError('data size')
                    return self.emit(sha(b),mime,b,u,fragment)
                except Exception:pass
            self.missing.append({'url':u[:500],'reason':'not captured'});return None
        r,b=self.bytes(h);return self.emit(h,r['mime'],b,u,fragment)
    def emit(self,h,mime,b,u,fragment):
        if not self.authorized or mime not in MIME_EXT:self.missing.append({'url':u[:500],'reason':'not approved or unsupported MIME'});return None
        try:
            if mime=='image/svg+xml':
                original=b;b=clean_svg(b)
                if b!=original:self.warnings.append('SVG serialized/sanitized; verify: '+u[:200])
            # Raster images must decode, avoiding HTML served as an image.
            elif mime.startswith('image/'):
                from PIL import Image
                import io
                with Image.open(io.BytesIO(b)) as im:im.verify()
            p='assets/'+h+MIME_EXT[mime];f=self.out/p;f.parent.mkdir(exist_ok=True);f.write_bytes(b);self.exported[p]={'source':u[:1000],'original_sha256':h,'export_sha256':sha(b),'authorization':'operator confirmed reuse for capture scope'}
            return './'+p+('#'+fragment if fragment else '')
        except Exception as e:self.missing.append({'url':u[:500],'reason':str(e)[:200]});return None
    def css(self,text,base,seen=()):
        def rewrite(tokens):
            if tokens is None:return
            for i,t in enumerate(tokens):
                if t.type=='url':
                    p=self.asset(t.value,base);tokens[i]=css.parse_component_value_list('url('+quote(p or 'data:,')+')')[0]
                elif t.type=='function':
                    if t.lower_name=='url':
                        raw=''.join(x.value if x.type in ('string','ident') else css.serialize([x]) for x in t.arguments).strip();p=self.asset(raw,base);tokens[i]=css.parse_component_value_list('url('+quote(p or 'data:,')+')')[0]
                    elif t.lower_name in ('image-set','-webkit-image-set'):
                        for j,a in enumerate(t.arguments):
                            if a.type=='string':t.arguments[j]=css.parse_component_value_list(quote(self.asset(a.value,base) or 'data:,'))[0]
                        rewrite(t.arguments)
                    else:rewrite(t.arguments)
                elif hasattr(t,'content'):rewrite(t.content)
        out=[]
        for r in css.parse_stylesheet(text,skip_comments=False,skip_whitespace=False):
            if r.type=='error':self.warnings.append('CSS parse error');continue
            if r.type=='at-rule' and r.lower_at_keyword=='import':
                # Preserve media/layer/supports qualifiers in a rewritten local import.
                ts=r.prelude;first=next((i for i,t in enumerate(ts) if t.type not in ('whitespace','comment')),None)
                if first is None:continue
                t=ts[first];raw=t.value if t.type in ('string','url') else ''.join(x.value if x.type in ('string','ident') else css.serialize([x]) for x in t.arguments).strip() if t.type=='function' and t.lower_name=='url' else None
                if not raw: self.warnings.append('Unsupported CSS import');continue
                u=urljoin(base,raw);h=self.lookup(urldefrag(u)[0]);
                if not h or u in seen or len(seen)>12:self.missing.append({'url':u,'reason':'CSS import missing/cycle'});continue
                rr,b=self.bytes(h);name='css-'+sha((u+'|'+h).encode())[:24]+'.css';(self.out/name).write_text(self.css(b.decode('utf-8','replace'),u,(*seen,u)),encoding='utf-8');ts[first]=css.parse_component_value_list('url('+quote('./'+name)+')')[0]
            elif not (r.type=='at-rule' and r.lower_at_keyword in ('namespace','charset')):
                rewrite(getattr(r,'prelude',None));rewrite(getattr(r,'content',None))
            out.append(r)
        return css.serialize(out)
    def srcset(self,s,base):
        # HTML srcset algorithm: URL is a non-whitespace token; trailing commas delimit candidates.
        out=[];i=0
        while i<len(s):
            while i<len(s) and (s[i].isspace() or s[i]==','):i+=1
            start=i
            while i<len(s) and not s[i].isspace():i+=1
            u=s[start:i];descriptor=''
            if u.endswith(','):u=u.rstrip(',')
            else:
                start=i
                while i<len(s) and s[i]!=',':i+=1
                descriptor=s[start:i].strip()
            if u:
                p=self.asset(u,base)
                if p:out.append(p+(' '+descriptor if descriptor else ''))
        return ', '.join(out)
    def run(self):
        p=self.root/self.view/'initial';state=read(p/'state.json');base=state['base'];soup=BeautifulSoup((p/'dom.html').read_text(),'html.parser');
        if not soup.head or not soup.body:raise ValueError('Missing document structure')
        for node in soup.find_all(['script','iframe','object','embed','applet','base','noscript']):node.decompose();self.warnings.append('Active/embedded content omitted')
        for node in soup.find_all('meta'):
            if node.get('http-equiv'):node.decompose()
        for link in list(soup.find_all('link')):
            rel=[x.lower() for x in link.get('rel',[])];raw=link.get('href','')
            if 'stylesheet' in rel:
                u=urljoin(base,raw);h=self.lookup(urldefrag(u)[0]);sheet=next((s for s in state['sheets'] if s['href']==u),None)
                if sheet and sheet['disabled']:link.decompose();continue
                if h:_,b=self.bytes(h);text=b.decode('utf-8','replace')
                elif sheet and sheet['rules'] is not None:text=sheet['rules']
                else:self.missing.append({'url':u,'reason':'stylesheet unavailable'});link.decompose();continue
                name='css-'+sha((u+'|'+text).encode())[:24]+'.css';(self.out/name).write_text(self.css(text,u),encoding='utf-8');link['href']='./'+name
                for k in ('integrity','crossorigin','nonce'):link.attrs.pop(k,None)
            elif 'icon' in rel:
                a=self.asset(raw,base)
                if a:link['href']=a
                else:link.decompose()
            else:link.decompose()
        inline_sheets=[x for x in state['sheets'] if x['href'] is None]
        for index,style in enumerate(soup.find_all('style')):
            sheet=inline_sheets[index] if index<len(inline_sheets) else None
            if sheet and sheet['disabled']:style.decompose();continue
            style.string=self.css(sheet['rules'] if sheet and sheet['rules'] is not None else style.get_text(),base)
        # Document-adopted sheets are after normal stylesheets.
        for text in state.get('adopted',[]):
            node=soup.new_tag('style');node.string=self.css(text,base);soup.head.append(node)
        for e in soup.find_all(True):
            if e.name is None or e.attrs is None:continue
            for k in list(e.attrs):
                if k.lower().startswith('on') or k in ('srcdoc','ping','integrity','nonce','crossorigin','formaction','action','target','download'):e.attrs.pop(k,None)
            if e.has_attr('style'):
                # Parse declarations using a dummy rule to reuse recursive URL rewriting.
                x=self.css('x{'+e['style']+'}',base);e['style']=x[x.find('{')+1:x.rfind('}')] if '{' in x else ''
            for k in ('src','poster','background','xlink:href'):
                if e.has_attr(k):
                    p=self.asset(e[k],base)
                    if p:e[k]=p
                    else:e.attrs.pop(k,None)
            if e.has_attr('srcset'):
                x=self.srcset(e['srcset'],base)
                if x:e['srcset']=x
                else:e.attrs.pop('srcset',None)
            if e.name in ('image','use') and e.has_attr('href'):
                x=self.asset(e['href'],base)
                if x:e['href']=x
                else:e.attrs.pop('href',None)
            if e.name=='a' and e.has_attr('href'):
                raw=e['href'];u=urlsplit(urljoin(base,raw));b=urlsplit(base)
                if raw.startswith('#'):pass
                elif u.scheme in ('http','https') and (u.scheme,u.netloc)==(b.scheme,b.netloc):e['href']=(u.path or '/')+('?' +u.query if u.query else '')+('#'+u.fragment if u.fragment else '')
                elif u.scheme in ('http','https','mailto','tel'):e['href']=urljoin(base,raw)
                else:e.attrs.pop('href',None)
            if e.name in ('form','button','input','select','textarea'):
                if e.name=='form':e['action']='#'
                if e.name in ('button','input') and e.get('type','submit' if e.name=='button' else '') in ('submit','reset'):e['type']='button'
            if e.name in ('animate','set','animatemotion','animatetransform','foreignobject'):self.warnings.append('Inline SVG active element omitted');e.decompose()
        csp=soup.new_tag('meta');csp['http-equiv']='Content-Security-Policy';csp['content']="default-src 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; media-src 'self' data:; script-src 'none'; connect-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'";soup.head.insert(0,csp)
        (self.out/'index.html').write_text(str(soup),encoding='utf-8');report={'status':'static-baseline-only','view':self.view,'assets':self.exported,'missing':self.missing,'warnings':list(dict.fromkeys(self.warnings)),'unsupported':state['unsupported'],'note':'No original JS is executed or exported; rebuild and verify behavior, responsive states, motion, dynamic styles and omitted content.'};write(self.out/'import-report.json',report);return report

def import_run(root,out,view,authorized):
    if not authorized:raise ValueError('Explicit --reuse-authorized required for all copied markup/CSS/assets')
    root=Path(root).resolve();m=read(root/'manifest.json');
    if not integrity(root):raise ValueError('Evidence integrity failed')
    if m.get('strategy')=='independent':raise ValueError('Independent rebuild cannot use imported source markup/CSS; use an explicitly classified import/source-assisted capture')
    if m['side']!='source' or not m['authorization'] or m['views'].get(view,{}).get('status')!='captured':raise ValueError('Source capture not available/authorized')
    return Importer(root,fresh(out),view,authorized).run()
