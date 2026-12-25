#!/usr/bin/env python3
"""Run explicit frontend behavior checks against a local replica only.
JSON spec format: {"viewport":[390,844],"steps":[{"action":"click","selector":"#menu"}, ...]}.
No remote writes or credentials; external network requests are blocked during this local test.
"""
import argparse, json, os, re, sys
from pathlib import Path
from urllib.parse import urlsplit
from replication import dump, new_dir

ACTIONS={'click','hover','focus','press','fill','select','check','uncheck','scroll','reload','expect_visible','expect_hidden','expect_text','expect_count','expect_attribute','expect_value','expect_no_overflow','screenshot'}

def run_steps(page,steps,output):
    from playwright.sync_api import expect
    results=[]
    for i,s in enumerate(steps):
        action=s.get('action'); result={'index':i,'action':action,'selector':s.get('selector'),'status':'failed'}
        try:
            if action not in ACTIONS: raise ValueError('Unsupported action')
            loc=page.locator(s['selector']) if 'selector' in s else None
            if action in ('click','hover','focus','check','uncheck'): getattr(loc,action)(timeout=4000)
            elif action=='press': (loc.press(s['key'],timeout=4000) if loc else page.keyboard.press(s['key']))
            elif action=='fill': loc.fill(str(s['value']),timeout=4000)
            elif action=='select': loc.select_option(value=str(s['value']),timeout=4000)
            elif action=='scroll': page.evaluate('([x,y]) => scrollTo(x,y)',[s.get('x',0),s['y']])
            elif action=='reload': page.reload(wait_until='domcontentloaded',timeout=10000)
            elif action=='expect_visible': expect(loc).to_be_visible(timeout=4000)
            elif action=='expect_hidden': expect(loc).to_be_hidden(timeout=4000)
            elif action=='expect_text': expect(loc).to_have_text(str(s['value']),timeout=4000)
            elif action=='expect_count': expect(loc).to_have_count(int(s['value']),timeout=4000)
            elif action=='expect_attribute': expect(loc).to_have_attribute(s['name'],str(s['value']),timeout=4000)
            elif action=='expect_value': expect(loc).to_have_value(str(s['value']),timeout=4000)
            elif action=='expect_no_overflow':
                if not page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'): raise AssertionError('Horizontal overflow')
            elif action=='screenshot':
                name=s.get('name',f'step-{i}')
                if not re.fullmatch(r'[a-zA-Z0-9_-]+',name): raise ValueError('Invalid screenshot filename')
                page.screenshot(path=str(output/(name+'.png')),animations='disabled');result['file']=name+'.png'
            result['status']='passed'
        except Exception as e: result['error']=str(e)[:700]
        results.append(result)
        if result['status']=='failed': break  # later steps may depend on the failed action
    return results

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('url');p.add_argument('spec');p.add_argument('out');p.add_argument('--chromium',default=os.getenv('CHROMIUM_PATH'));args=p.parse_args()
    u=urlsplit(args.url)
    if u.scheme not in ('http','https') or u.hostname not in ('localhost','127.0.0.1','::1') or u.username or u.password:p.error('Use a local replica URL (localhost, 127.0.0.1 or ::1)')
    out=new_dir(args.out);spec=json.loads(Path(args.spec).read_text()); steps=spec['steps'];w,h=spec.get('viewport',[390,844]); report={'status':'blocked','steps':[],'page_errors':[],'blocked_external_requests':0}
    try:
        if not isinstance(steps,list) or not steps or len(steps)>100: raise ValueError('Expected 1–100 explicit steps')
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            b=pw.chromium.launch(headless=True,**({'executable_path':args.chromium} if args.chromium else {}));ctx=b.new_context(viewport={'width':w,'height':h},service_workers='block'); page=ctx.new_page()
            def route(r):
                t=urlsplit(r.request.url)
                if (t.scheme,t.netloc)==(u.scheme,u.netloc) or t.scheme in ('data','blob'): r.continue_()
                else: report['blocked_external_requests']+=1;r.abort()
            ctx.route('**/*',route);page.on('pageerror',lambda e:report['page_errors'].append(str(e)[:300]))
            response=page.goto(args.url,wait_until='domcontentloaded',timeout=15000)
            if not response or response.status>=400:raise RuntimeError('Local page unavailable')
            report['steps']=run_steps(page,steps,out); report['status']='passed' if len(report['steps'])==len(steps) and all(s['status']=='passed' for s in report['steps']) and not report['page_errors'] else 'failed';b.close()
    except Exception as e:report['error']=str(e)[:500]
    dump(out/'interaction-report.json',report);print(report['status']);return 0 if report['status']=='passed' else 2 if report['status']=='blocked' else 3
if __name__=='__main__':raise SystemExit(main())
