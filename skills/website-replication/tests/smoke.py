#!/usr/bin/env python3
"""Reproducible offline browser smoke. Never a live-site benchmark.
Use separate --phase values when the environment has short command deadlines.
"""
from pathlib import Path
from contextlib import contextmanager
import argparse,base64,mimetypes,subprocess,sys,tempfile
HERE=Path(__file__).resolve().parent;SKILL=HERE.parent;CLI=SKILL/'engine'/'forge.py';FIX=HERE/'fixtures';URL='https://fixture.invalid/'
sys.path.insert(0,str(SKILL/'engine'));from core import read,write
sys.path.insert(0,str(SKILL/'scripts'));from replication import visual_pair

def run(args,expected=0):
    p=subprocess.run([sys.executable,str(CLI),*map(str,args)],check=False)
    if p.returncode!=expected:raise RuntimeError(f'Expected exit {expected}, got {p.returncode}: {args}')

@contextmanager
def temporary_fixture(html):
    stream = tempfile.NamedTemporaryFile(
        mode='w', encoding='utf-8', prefix='.forge-smoke-', suffix='.html', dir=FIX, delete=False,
    )
    path = Path(stream.name)
    try:
        with stream:
            stream.write(html)
        yield path
    finally:
        path.unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True);p.add_argument('--phase',choices=['all','source','replica','negative','import','dynamic-surface'],default='all');a=p.parse_args();r=Path(a.out).resolve();r.mkdir(parents=True,exist_ok=True)
    def capture(side, file, out, *, behavior=True):
        args = ['capture', URL, '--side', side, '--fixture', file, '--out', out,
                '--authorized', '--strategy', 'import', '--sandbox', 'required']
        if behavior:
            args.extend(['--spec', FIX/'spec.json'])
        run(args)
    if a.phase in ('all','source'):
        capture('source',FIX/'site.html',r/'source');run(['build-check','--out',r/'build.json','--cwd',SKILL,'--',sys.executable,'-m','py_compile',*sorted((SKILL/'engine').glob('*.py'))]);print('SOURCE OK (fixture only)',flush=True)
    if a.phase in ('all','replica'):
        capture('replica',FIX/'site.html',r/'replica');run(['verify',r/'source',r/'replica','--build-report',r/'build.json','--out',r/'positive']);print('POSITIVE OK (fixture identity control)',flush=True)
        write(r/'route-plan.json',{'reviewed':True,'fixture':True,'routes':[{'url':URL,'report':'positive/report.json'}]});run(['aggregate',r/'route-plan.json','--out',r/'aggregate'])
    if a.phase in ('all','negative'):
        text=(FIX/'site.html').read_text().replace('Original words, exactly.','Paraphrased heading.').replace("if(e.key==='Escape')","if(e.key==='F9')").replace('transition:transform .9s','transition:transform .3s').replace('width:48px;height:48px','width:24px;height:24px')
        with temporary_fixture(text) as broken:
            capture('replica', broken, r/'broken')
        run(['verify',r/'source',r/'broken','--build-report',r/'build.json','--out',r/'negative'],3)
        report=read(r/'negative'/'report.json');fail={x['check'] for x in report['checks'] if x['status']=='failed'}
        for v in ('desktop','mobile'):
            for k in ('initial/literal','cases/menu','cases/move/motion/250/tracks'):assert f'{v}/{k}' in fail,(v,k)
        print('NEGATIVE OK (content, menu, timing differences rejected)',flush=True)
    if a.phase in ('all', 'dynamic-surface'):
        canvas_on_interaction = """
        document.getElementById('open').addEventListener('click', () => {
            if (document.getElementById('menu-canvas')) return;
            const canvas = document.createElement('canvas');
            canvas.id = 'menu-canvas';
            canvas.width = canvas.height = 24;
            canvas.getContext('2d').fillRect(0, 0, 12, 12);
            document.getElementById('panel').append(canvas);
        });
        """
        text = (FIX/'site.html').read_text().replace('</script>', canvas_on_interaction + '</script>')
        with temporary_fixture(text) as fixture:
            capture('source', fixture, r/'dynamic-source')
            capture('replica', fixture, r/'dynamic-replica')
        if not (r/'build.json').exists():
            run(['build-check','--out',r/'build.json','--cwd',SKILL,'--',sys.executable,'-m','py_compile',str(CLI)])
        run(['verify',r/'dynamic-source',r/'dynamic-replica','--build-report',r/'build.json',
             '--out',r/'dynamic-report'], 3)
        rows = read(r/'dynamic-report'/'report.json')['checks']
        for view in ('desktop', 'mobile'):
            blocked = next(x for x in rows if x['check'] == f'{view}/special-surfaces')
            assert blocked['status'] == 'blocked' and '/cases/menu/' in blocked['detail']['source']['state'], blocked
        print('DYNAMIC SURFACE OK (interaction-inserted canvas requires specialized evidence)', flush=True)
    if a.phase in ('all','import'):
        base=r/'imported';run(['import',r/'source','--out',base,'--reuse-authorized']);rep=read(base/'import-report.json');assert rep['status']=='static-baseline-only' and len(rep['assets'])==4 and not rep['missing'],rep
        html=(base/'index.html').read_text();assert '<script' not in html and '#hero p' in html
        # Test-only transport: replace exported relative asset URLs with data URLs so Chromium
        # set_content can load them with network disabled. Production output is not modified.
        for rel in rep['assets']:
            f=base/rel;mime='font/ttf' if f.suffix=='.ttf' else mimetypes.guess_type(f.name)[0];uri='data:'+mime+';base64,'+base64.b64encode(f.read_bytes()).decode();html=html.replace('./'+rel,uri)
        imported_capture = r/'import-capture'
        with temporary_fixture(html) as fixture:
            capture('replica', fixture, imported_capture, behavior=False)
        out=r/'import-visual';out.mkdir();metrics={}
        for v in ('desktop', 'mobile'):
            png = imported_capture/v/'initial'/'screen.png'
            metrics[v] = visual_pair(r/'source'/v/'initial'/'screen.png', png, out/v, 16)
        write(out/'report.json',{'scope':'static initial viewport only; local resources inlined by test harness; not behavior proof','metrics':metrics})
        assert all(x['comparable'] and x['changed_pct']<=1 and x['mae']<=1.5 for x in metrics.values()),metrics
        print('IMPORT OK (static baseline rendering; scripts intentionally absent)',flush=True)
if __name__=='__main__':main()
