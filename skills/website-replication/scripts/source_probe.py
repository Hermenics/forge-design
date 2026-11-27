#!/usr/bin/env python3
"""Static public HTML/CSS fallback. No browser, no JavaScript execution, no visual claim.
Use --collect only for permitted reference evidence; inspect permissions before reuse.
"""
import argparse, hashlib, json, re, sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

CAP=20*1024*1024

def safe(u):
    p=urlsplit(u); return urlunsplit((p.scheme,p.netloc.rsplit('@',1)[-1],p.path,'',''))
def origin(u):
    p=urlsplit(u); return (p.scheme,p.hostname,p.port or (443 if p.scheme=='https' else 80))
def allowed(u):
    p=urlsplit(u); return p.scheme in ('http','https') and p.hostname and not p.username and not p.password
class Parser(HTMLParser):
    def __init__(self,base): super().__init__(convert_charrefs=True); self.base=base; self.assets=[]; self.links=[]; self.text=[]; self.hidden=0; self.styles=[]; self.instyle=False
    def add(self,kind,u):
        if u:
            v=urljoin(self.base,u)
            if allowed(v) and (kind,v) not in self.assets: self.assets.append((kind,v))
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ('script','style','template','noscript'): self.hidden+=1
        if tag=='style': self.instyle=True
        if tag=='base' and a.get('href'): self.base=urljoin(self.base,a['href'])
        if tag in ('img','source','video'):
            self.add(tag,a.get('src')); self.add('poster',a.get('poster'))
            # Simple candidates only; data-URI srcsets need browser inspection.
            if a.get('srcset') and not a['srcset'].startswith('data:'):
                for s in a['srcset'].split(','): self.add('srcset',s.strip().split()[0] if s.strip() else '')
        if tag=='link':
            rel=a.get('rel','').lower().split()
            if 'stylesheet' in rel: self.add('stylesheet',a.get('href'))
            elif any(x in rel for x in ('icon','apple-touch-icon')) or a.get('as') in ('image','font'): self.add('link-asset',a.get('href'))
        if tag in ('a','link') and a.get('href'):
            u=urljoin(self.base,a['href']);
            if allowed(u): self.links.append(u)
        if a.get('style'): self.styles.append(a['style'])
    def handle_endtag(self,tag):
        if tag in ('script','style','template','noscript'): self.hidden=max(0,self.hidden-1)
        if tag=='style': self.instyle=False
    def handle_data(self,data):
        if self.instyle: self.styles.append(data)
        elif not self.hidden and data.strip(): self.text.append(' '.join(data.split()))

def css_urls(text):
    for m in re.finditer(r'url\(\s*(?:"([^"]*)"|\'([^\']*)\'|([^)]*))\s*\)',text,re.I):
        yield next(x for x in m.groups() if x is not None).strip()
class Redirect(HTTPRedirectHandler):
    def __init__(self,origins=None): self.origins=origins
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not allowed(newurl) or (self.origins is not None and origin(newurl) not in self.origins): raise ValueError('Redirect outside permitted origins')
        return super().redirect_request(req,fp,code,msg,headers,newurl)
def fetch(url,origins=None):
    if not allowed(url): raise ValueError('Only HTTP(S) without credentials')
    with build_opener(Redirect(origins)).open(Request(url,headers={'User-Agent':'ForgeDesign-ReferenceProbe/1.0'}),timeout=15) as r:
        data=r.read(CAP+1)
        if len(data)>CAP: raise ValueError('Resource exceeds size limit')
        return data,r.headers.get_content_type(),r.geturl(),r.headers.get_content_charset() or 'utf-8'
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('url');p.add_argument('out');p.add_argument('--collect',action='store_true',help='Collect permitted static image/font/CSS evidence from allowed origins');p.add_argument('--allow-origin',action='append',default=[]);args=p.parse_args()
    root=Path(args.out).resolve()
    if root.exists() and any(root.iterdir()): p.error('Use a fresh output directory')
    root.mkdir(parents=True,exist_ok=True);report={'status':'blocked','visual_verified':False,'source':safe(args.url),'files':[],'warnings':[]}
    try:
        data,mime,url,encoding=fetch(args.url)
        if mime not in ('text/html','application/xhtml+xml'): raise ValueError('Not an HTML document')
        parser=Parser(url);parser.feed(data.decode(encoding,errors='replace'))
        for style in parser.styles:
            for u in css_urls(style): parser.add('inline-css',u)
        report.update(status='source_only',final_url=safe(url),text_fragments=parser.text,repository_candidates=list(dict.fromkeys(safe(u) for u in parser.links if re.search(r'github\.com|gitlab\.com|codeberg\.org|bitbucket\.org',u))),assets=[{'kind':kind,'url':safe(u),'url_key':hashlib.sha256(u.encode()).hexdigest()} for kind,u in parser.assets])
        if args.collect:
            (root/'reference.html.txt').write_bytes(data); (root/'assets').mkdir(); origins={origin(url)}|{origin(u) for u in args.allow_origin if allowed(u)}; queue=list(parser.assets); seen=set(); total=0
            while queue and len(seen)<300 and total<100*1024*1024:
                kind,u=queue.pop(0)
                if u in seen: continue
                seen.add(u)
                if origin(u) not in origins: report['warnings'].append({'url':safe(u),'reason':'origin not allowed for collection'}); continue
                try:
                    blob,mime,final,enc=fetch(u,origins)
                    if not (mime.startswith(('image/','font/')) or mime in ('text/css','application/font-woff','application/font-woff2','application/x-font-woff')): raise ValueError('Unsupported MIME; not saved')
                    if total+len(blob)>100*1024*1024: raise ValueError('Collection byte cap')
                    h=hashlib.sha256(blob).hexdigest();name=h[:24]+('.css.txt' if mime=='text/css' else '.svg.txt' if mime=='image/svg+xml' else '.asset')
                    (root/'assets'/name).write_bytes(blob);total+=len(blob);report['files'].append({'url':safe(u),'url_key':hashlib.sha256(u.encode()).hexdigest(),'file':'assets/'+name,'sha256':h,'mime':mime,'rights':'unverified; reference evidence only'})
                    if mime=='text/css':
                        for raw in css_urls(blob.decode(enc,errors='replace')):
                            v=urljoin(final,raw)
                            if allowed(v): queue.append(('stylesheet-url',v))
                except Exception as e: report['warnings'].append({'url':safe(u),'reason':type(e).__name__+': '+str(e)[:150]})
            if queue: report['warnings'].append({'reason':'Collection cap reached; further resources not checked'})
    except Exception as e: report['error']=str(e)[:500]
    report['note']='Source-only evidence. Does not establish visibility, layout, JS-generated content, responsive state or visual match. Do not bypass blocked requests.'
    (root/'source-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print(report['status']);return 0 if report['status']=='source_only' else 2
if __name__=='__main__': raise SystemExit(main())
