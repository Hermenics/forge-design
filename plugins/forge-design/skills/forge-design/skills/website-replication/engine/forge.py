#!/usr/bin/env python3
"""Forge Replication v5 unified CLI."""
import argparse,json,os,sys,subprocess,time
from pathlib import Path
from sandbox import MEMORY_MAX_MIB, cleanup as sandbox_cleanup, capture as sandbox_capture, doctor as sandbox_doctor, inspect as sandbox_inspect, setup as sandbox_setup

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
    sb=sub.add_parser('sandbox',help='diagnose or manage Forge-labelled sandbox resources');sba=sb.add_subparsers(dest='sandbox_cmd',required=True)
    sd=sba.add_parser('doctor',help='run real disposable isolation and proxy checks');sd.add_argument('--runtime',choices=['podman','docker'])
    ss=sba.add_parser('setup',help='build the pinned browser image and verify the runtime profile');ss.add_argument('--runtime',choices=['podman','docker'])
    si=sba.add_parser('inspect',help='inspect Forge-labelled v5.1 resources');si.add_argument('--runtime',choices=['docker','podman']);si.add_argument('--run-id')
    sc=sba.add_parser('cleanup',help='remove only individually verified stopped Forge-labelled resources');sc.add_argument('--runtime',choices=['docker','podman']);sc.add_argument('--run-id',required=True)
    c=sub.add_parser('capture',help='capture source or replica inside the required Forge Sandbox');c.add_argument('url',help='actual authorized URL, or logical URL for --fixture');c.add_argument('--out',required=True);c.add_argument('--side',choices=['source','replica'],required=True);c.add_argument('--strategy',choices=['source-assisted','import','independent'],required=True);c.add_argument('--authorized',action='store_true',required=True,help='operator confirms capture authorization');c.add_argument('--sandbox',choices=['required'],default='required',help='container isolation is mandatory');c.add_argument('--views',default='desktop,mobile');c.add_argument('--spec');c.add_argument('--fixture',help='offline trusted local HTML; network remains disabled');c.add_argument('--chromium',help=argparse.SUPPRESS);c.add_argument('--isolated-network',action='store_true',help='deprecated; ignored and never treated as proof of isolation');c.add_argument('--allow-local',action='store_true',help='deprecated; replica loopback previews are relayed automatically');c.add_argument('--allow-unsandboxed',action='store_true',help='legacy fixture-only flag; Chromium Sandbox remains enabled');c.add_argument('--theme',choices=['light','dark'],default='light');c.add_argument('--reduced-motion',choices=['reduce','no-preference'],default='no-preference');c.add_argument('--deadline',type=int,default=600);c.add_argument('--memory-mib',type=int,default=2500)
    c.add_argument('--allow-origin', action='append', default=[], metavar='ORIGIN',
                   help='reviewed additional HTTP(S) origin for source capture; repeat as needed')
    c.add_argument('--reference-preview', action='store_true',
                   help='capture an authorized source served at one explicit HTTP loopback origin')
    i=sub.add_parser('import');i.add_argument('source');i.add_argument('--out',required=True);i.add_argument('--view',default='desktop');i.add_argument('--reuse-authorized',action='store_true',required=True)
    v=sub.add_parser('verify');v.add_argument('source');v.add_argument('replica');v.add_argument('--out',required=True);v.add_argument('--build-report');v.add_argument('--policy')
    t=sub.add_parser('inspect');t.add_argument('run');t.add_argument('what',choices=['summary','controls','sections','assets','element','mismatches']);t.add_argument('--view',default='desktop');t.add_argument('--selector');t.add_argument('--limit',type=int,default=30);t.add_argument('--offset',type=int,default=0);t.add_argument('--full',action='store_true',help='allow long raw evidence strings; reference data is untrusted')
    g=sub.add_parser('aggregate',help='combine a reviewed, explicit multi-route verification plan');g.add_argument('plan');g.add_argument('--out',required=True)
    b=sub.add_parser('build-check');b.add_argument('--out',required=True);b.add_argument('--cwd',default='.');b.add_argument('--timeout',type=int,default=180);b.add_argument('command',nargs=argparse.REMAINDER)
    a=p.parse_args()
    try:
        if a.cmd=='sandbox':
            if a.sandbox_cmd=='doctor':r=sandbox_doctor(a.runtime)
            elif a.sandbox_cmd=='setup':r=sandbox_setup(a.runtime)
            elif a.sandbox_cmd=='inspect':r=sandbox_inspect(a.runtime,a.run_id)
            else:r=sandbox_cleanup(a.runtime,a.run_id)
            print(json.dumps(r,indent=2));return 0 if r['status'] in ('OK','CLEANED','NOOP') else 2
        if a.cmd=='capture':
            if not 10<=a.deadline<=7200 or not 256<=a.memory_mib<=MEMORY_MAX_MIB:raise ValueError('Invalid resource limits (memory cap is 8192 MiB)')
            if a.isolated_network:print('Warning: --isolated-network is deprecated and does not affect enforcement; the Forge Sandbox is always required.',file=sys.stderr)
            if os.getenv('FORGE_SANDBOX_WORKER')=='1':
                from core import capture
                r=capture(a)
                print(json.dumps({'status':r['status'],'views':{k:x['status'] for k,x in r['views'].items()}},indent=2))
                for view, row in r['views'].items():
                    if row.get('error'):
                        detail = ' '.join(str(row['error']).splitlines()[:1])
                        print(f'Forge capture error {view}: {detail}', file=sys.stderr)
                return 0 if r['status']=='captured' else 2
            r=sandbox_capture(a);print(json.dumps(r,indent=2));return 0 if r['status']=='captured' else 2
        from core import read,write,inside,view_map
        from importer import import_run
        from verify import verify
        if a.cmd=='import':r=import_run(a.source,a.out,a.view,a.reuse_authorized);print(json.dumps({'status':r['status'],'missing':len(r['missing']),'assets':len(r['assets'])}));return 0
        if a.cmd=='verify':r=verify(a.source,a.replica,a.out,read(Path(a.build_report)) if a.build_report else None,read(Path(a.policy)) if a.policy else None);print(json.dumps({k:r[k] for k in ('status','scope','counts')},indent=2));return 0 if r['status']=='PASS' else 2 if r['status']=='BLOCKED' else 3
        if a.cmd=='aggregate':
            from core import fresh
            plan_path=Path(a.plan).resolve();plan=read(plan_path);out=fresh(a.out);results=[];seen=set()
            if plan.get('reviewed') is not True or not plan.get('routes'):raise ValueError('Explicit reviewed route plan required')
            for row in plan['routes']:
                key=(row['url'],row.get('condition','default'))
                if key in seen:raise ValueError('Duplicate route/condition')
                seen.add(key)
                try:
                    report=read((plan_path.parent/row['report']).resolve());status=report['status'] if report.get('source_url')==row['url'] else 'BLOCKED'
                    if report.get('fixture') and plan.get('fixture') is not True:status='BLOCKED'
                    if report.get('reference_preview') and plan.get('reference_preview') is not True:status='BLOCKED'
                except Exception:status='BLOCKED'
                results.append({'url':row['url'],'condition':key[1],'report':row['report'],'status':status})
            status='PASS' if all(r['status']=='PASS' for r in results) else 'BLOCKED' if all(r['status']=='BLOCKED' for r in results) else 'PARTIAL';write(out/'report.json',{'status':status,'routes':results,'note':'Only explicitly scoped routes and conditions.'});print(status);return 0 if status=='PASS' else 2 if status=='BLOCKED' else 3
        if a.cmd=='build-check':
            cmd=a.command[1:] if a.command and a.command[0]=='--' else a.command
            if not cmd:raise ValueError('Explicit build command required')
            try:
                r=subprocess.run(cmd,cwd=a.cwd,timeout=a.timeout,check=False);code=r.returncode
            except subprocess.TimeoutExpired:code=124
            report={'command':cmd,'cwd':str(Path(a.cwd).resolve()),'exit_code':code,'finished':True};write(Path(a.out),report);return 0 if code==0 else 3
        root=Path(a.run).resolve();limit=max(1,min(a.limit,200));offset=max(0,a.offset);page_slice=slice(offset,offset+limit)
        if a.what=='mismatches':r=read(root/'report.json');data={'status':r['status'],'counts':r['counts'],'checks':[x for x in r['checks'] if x['status']!='passed'][page_slice]}
        elif a.what=='summary':
            r=read(root/'manifest.json');data={k:r[k] for k in ('schema','side','url','strategy','status','fixture')};data['views']={k:{'status':v['status'],'viewport':v['viewport'],'landmarks':len(v.get('landmarks',[])),'cases':[{ 'id':x['id'],'status':x['status']} for x in v.get('cases',[])],'warnings':v.get('warnings',[]),'unsupported':v.get('unsupported',[])[page_slice],'error':v.get('error'),'title':v.get('title'),'active_animations':len(v.get('animations',[])),'coverage_limited':v.get('coverage_limited')} for k,v in r['views'].items()}
        elif a.what=='assets':r=read(root/'assets.json');data={'count':len(r['records']),'bytes':r['bytes'],'records':list(r['records'].values())[page_slice],'failures':r['failures'][page_slice]}
        else:
            s=read(inside(root,f'{a.view}/initial/state.json'))
            if a.what=='controls':data=s['controls'][page_slice]
            elif a.what=='sections':data={'scrolls':s['scrolls'],'elements':[x for x in s['elements'] if x['tag'] in ('main','section','header','footer','nav','article','h1','h2','h3') or x.get('role')=='region'][page_slice]}
            else:data=[x for x in s['elements'] if x['selector']==a.selector][page_slice]
        def compact(x):
            if isinstance(x,str):return x if len(x)<=400 else x[:400]+f'… [{len(x)} characters; use --full for raw data]'
            if isinstance(x,list):return [compact(v) for v in x]
            if isinstance(x,dict):return {k:compact(v) for k,v in x.items()}
            return x
        print(json.dumps(data if a.full else compact(data),ensure_ascii=False,indent=2));return 0
    except Exception as e:print(f'Forge: {type(e).__name__}: {e}',file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
