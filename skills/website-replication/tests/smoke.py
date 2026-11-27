#!/usr/bin/env python3
"""Reproducible offline browser smoke. Never a live-site benchmark.
Use separate --phase values when the environment has short command deadlines.
"""
from pathlib import Path
import argparse,base64,json,mimetypes,subprocess,sys,os
from playwright.sync_api import sync_playwright
HERE=Path(__file__).resolve().parent;SKILL=HERE.parent;CLI=SKILL/'engine'/'forge.py';FIX=HERE/'fixtures';URL='https://fixture.invalid/'
sys.path.insert(0,str(SKILL/'engine'));from core import read,write
sys.path.insert(0,str(SKILL/'scripts'));from replication import visual_pair

def run(args,expected=0):
    p=subprocess.run([sys.executable,str(CLI),*map(str,args)],check=False)
    if p.returncode!=expected:raise RuntimeError(f'Expected exit {expected}, got {p.returncode}: {args}')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);p.add_argument('--chromium',default=os.getenv('CHROMIUM_PATH'));p.add_argument('--allow-unsandboxed',action='store_true');p.add_argument('--phase',choices=['all','source','replica','negative','import'],default='all');a=p.parse_args();r=Path(a.out).resolve();r.mkdir(parents=True,exist_ok=True)
    opts=['--authorized','--strategy','import','--spec',FIX/'spec.json'];opts+=['--chromium',a.chromium] if a.chromium else [];opts+=['--allow-unsandboxed'] if a.allow_unsandboxed else []
    def capture(side,file,out):run(['capture',URL,'--side',side,'--fixture',file,'--out',out,*opts])
    if a.phase in ('all','source'):
        capture('source',FIX/'site.html',r/'source');run(['build-check','--out',r/'build.json','--cwd',SKILL,'--',sys.executable,'-m','py_compile',*sorted((SKILL/'engine').glob('*.py'))]);print('SOURCE OK (fixture only)',flush=True)
    if a.phase in ('all','replica'):
        capture('replica',FIX/'site.html',r/'replica');run(['verify',r/'source',r/'replica','--build-report',r/'build.json','--out',r/'positive']);print('POSITIVE OK (fixture identity control)',flush=True)
        write(r/'route-plan.json',{'reviewed':True,'fixture':True,'routes':[{'url':URL,'report':'positive/report.json'}]});run(['aggregate',r/'route-plan.json','--out',r/'aggregate'])
    if a.phase in ('all','negative'):
        text=(FIX/'site.html').read_text().replace('Original words, exactly.','Paraphrased heading.').replace("if(e.key==='Escape')","if(e.key==='F9')").replace('transition:transform .9s','transition:transform .3s').replace('width:48px;height:48px','width:24px;height:24px');broken=r/'broken.html';broken.write_text(text);capture('replica',broken,r/'broken');run(['verify',r/'source',r/'broken','--build-report',r/'build.json','--out',r/'negative'],3)
        report=read(r/'negative'/'report.json');fail={x['check'] for x in report['checks'] if x['status']=='failed'}
        for v in ('desktop','mobile'):
            for k in ('initial/literal','cases/menu','cases/move/motion/250/tracks'):assert f'{v}/{k}' in fail,(v,k)
        print('NEGATIVE OK (content, menu, timing differences rejected)',flush=True)
    if a.phase in ('all','import'):
        base=r/'imported';run(['import',r/'source','--out',base,'--reuse-authorized']);rep=read(base/'import-report.json');assert rep['status']=='static-baseline-only' and len(rep['assets'])==4 and not rep['missing'],rep
        html=(base/'index.html').read_text();assert '<script' not in html and '#hero p' in html
        # Test-only transport: replace exported relative asset URLs with data URLs so Chromium
        # set_content can load them with network disabled. Production output is not modified.
        for rel in rep['assets']:
            f=base/rel;mime='font/ttf' if f.suffix=='.ttf' else mimetypes.guess_type(f.name)[0];uri='data:'+mime+';base64,'+base64.b64encode(f.read_bytes()).decode();html=html.replace('./'+rel,uri)
        out=r/'import-visual';out.mkdir();metrics={}
        with sync_playwright() as pw:
            b=pw.chromium.launch(headless=True,chromium_sandbox=not a.allow_unsandboxed,**({'executable_path':a.chromium} if a.chromium else {}))
            try:
                for v,sz in [('desktop',(1440,900)),('mobile',(390,844))]:
                    ctx=b.new_context(viewport={'width':sz[0],'height':sz[1]},device_scale_factor=1,locale='en-US',timezone_id='UTC');ctx.route('**/*',lambda rt:rt.abort());page=ctx.new_page();page.set_content(html,wait_until='domcontentloaded');page.evaluate('()=>document.fonts.ready');page.wait_for_timeout(120);png=out/f'{v}.png';page.screenshot(path=str(png));metrics[v]=visual_pair(r/'source'/v/'initial'/'screen.png',png,out/v,16);ctx.close()
            finally:b.close()
        write(out/'report.json',{'scope':'static initial viewport only; local resources inlined by test harness; not behavior proof','metrics':metrics})
        assert all(x['comparable'] and x['changed_pct']<=1 and x['mae']<=1.5 for x in metrics.values()),metrics
        print('IMPORT OK (static baseline rendering; scripts intentionally absent)',flush=True)
if __name__=='__main__':main()
