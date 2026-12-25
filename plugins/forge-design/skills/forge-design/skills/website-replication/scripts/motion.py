#!/usr/bin/env python3
"""Temporal reproduction evidence. Requires Python Playwright + Pillow for capture.
Seek mode normalizes active document-timeline animations to local time zero;
realtime mode records measured capture windows, never claims exact synchronization.
"""
from __future__ import annotations
import argparse, hashlib, json, math, os, re, sys, time
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image, ImageChops
from replication import dump, load, new_dir, now, safe_url, scrub, validate_url, visual_pair, within

HERE=Path(__file__).resolve().parent
MAX_FRAMES=60
MODES={'seek','realtime','states'}
ACTIONS={'scroll','wheel','move','drag','hover','click','press','wait'}

def number(v,lo,hi):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi: raise ValueError(f'Expected number in [{lo}, {hi}]')
    return v

def selector_for(value,side):
    if isinstance(value,dict): value=value.get(side)
    if not isinstance(value,str) or not value.strip(): raise ValueError('A selector must be provided for each side')
    return value

def validate_spec(raw):
    if not isinstance(raw,dict): raise ValueError('Spec must be an object')
    mode=raw.get('mode','realtime')
    if mode not in MODES: raise ValueError('mode: seek, realtime or states')
    viewport=raw.get('viewport',[1280,800]);
    if not isinstance(viewport,list) or len(viewport)!=2 or any(type(v) is not int for v in viewport): raise ValueError('viewport must be [width,height]')
    number(viewport[0],240,3840);number(viewport[1],200,2160)
    settings={'viewport':viewport,'scale':raw.get('scale',1),'locale':raw.get('locale','en-US'),'timezone':raw.get('timezone','UTC'),'theme':raw.get('theme','light'),'motion':raw.get('motion','no-preference')}
    number(settings['scale'],1,2)
    if settings['theme'] not in ('light','dark') or settings['motion'] not in ('reduce','no-preference'): raise ValueError('Invalid theme or motion')
    samples=raw.get('samples_ms',[0,100,250,500,750,1000]) if mode!='states' else None
    if mode!='states':
        if not isinstance(samples,list) or not samples or len(samples)>MAX_FRAMES: raise ValueError('Invalid sample count')
        for v in samples: number(v,0,30000)
        if samples!=sorted(set(samples)): raise ValueError('samples_ms must be increasing and unique')
    tracks=raw.get('tracks',{});
    if not isinstance(tracks,dict) or len(tracks)>100: raise ValueError('tracks must be an object with at most 100 names')
    for v in tracks.values():
        for side in ('reference','replica'): selector_for(v,side)
    def actions(items):
        if not isinstance(items,list) or len(items)>60: raise ValueError('Expected bounded action list')
        for a in items:
            if not isinstance(a,dict) or a.get('action') not in ACTIONS: raise ValueError('Unknown action')
            k=a['action']
            if k in ('hover','click'):
                for side in ('reference','replica'): selector_for(a.get('selector'),side)
                if k=='click' and a.get('read_only') is not True: raise ValueError('Click requires read_only:true (non-mutating UI only)')
            if k=='press' and a.get('key') not in ('Escape','Tab','ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home','End','PageUp','PageDown'): raise ValueError('Only non-submitting navigation keys allowed')
            if k in ('scroll','move','wheel'):
                number(a.get('x',0),-100000,100000);number(a.get('y',0),-100000,100000)
            if k=='drag':
                for point in ('from','to'):
                    coords=a.get(point)
                    if not isinstance(coords,list) or len(coords)!=2: raise ValueError('drag requires from/to [x,y]')
                    for v in coords: number(v,0,3840)
                if type(a.get('steps',12)) is not int: raise ValueError('drag steps must be an integer')
                number(a.get('steps',12),1,120)
                if a.get('read_only') is not True: raise ValueError('Drag requires read_only:true (non-mutating UI only)')
            if k=='wait': number(a.get('ms',0),0,5000)
        return items
    setup=actions(raw.get('setup',[]));trigger=actions(raw.get('trigger',[])); checkpoints=raw.get('checkpoints',[])
    if mode=='states':
        if trigger: raise ValueError('states mode uses checkpoints, not trigger')
        if not isinstance(checkpoints,list) or not checkpoints or len(checkpoints)>MAX_FRAMES: raise ValueError('Invalid checkpoints')
        names=[]
        for c in checkpoints:
            if not isinstance(c,dict) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,60}',str(c.get('name',''))): raise ValueError('Invalid checkpoint name')
            names.append(c['name']);actions(c.get('actions',[]));number(c.get('settle_ms',100),0,5000)
        if len(set(names))!=len(names): raise ValueError('Duplicate checkpoints')
    elif checkpoints: raise ValueError('checkpoints require states mode')
    count=len(checkpoints) if mode=='states' else len(samples)
    if viewport[0]*viewport[1]*settings['scale']**2*count>125_000_000: raise ValueError('Frame pixel budget exceeded; split the run or reduce viewport/samples')
    expect_motion=raw.get('expect_motion',mode!='states')
    if type(expect_motion) is not bool: raise ValueError('expect_motion must be boolean')
    return {'schema':1,'mode':mode,'expect_motion':expect_motion,'settings':settings,'samples_ms':samples,'setup':setup,'trigger':trigger,'checkpoints':checkpoints,'tracks':tracks,'max_skew_ms':number(raw.get('max_skew_ms',60),0,1000),'max_lateness_ms':number(raw.get('max_lateness_ms',100),0,1000)}

def spec_hash(spec): return hashlib.sha256(json.dumps(spec,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def act(page,actions,side):
    for a in actions:
        k=a['action']
        if k=='scroll': page.evaluate('([x,y])=>window.scrollTo({left:x,top:y,behavior:"instant"})',[a.get('x',0),a.get('y',0)])
        elif k=='move': page.mouse.move(a.get('x',0),a.get('y',0))
        elif k=='wheel': page.mouse.wheel(a.get('x',0),a.get('y',0))
        elif k=='drag':
            page.mouse.move(*a['from']);page.mouse.down()
            try: page.mouse.move(*a['to'],steps=a.get('steps',12))
            finally: page.mouse.up()
        elif k in ('hover','click'): getattr(page.locator(selector_for(a['selector'],side)),k)(timeout=5000)
        elif k=='press': page.keyboard.press(a['key'])
        elif k=='wait': page.wait_for_timeout(a.get('ms',0))

def capture_page(page,root,spec,side):
    """Capture an already loaded page. Tests use this with synthetic fixtures."""
    mode=spec['mode']; tracks={k:selector_for(v,side) for k,v in spec['tracks'].items()}
    result={'frames':[],'warnings':[],'mode':mode,'status':'partial'}
    page.evaluate((HERE/'motion_probe.js').read_text(encoding='utf-8'))
    try: page.evaluate('()=>Promise.race([document.fonts.ready,new Promise(r=>setTimeout(r,3000))])')
    except Exception: result['warnings'].append('Font readiness unavailable')
    act(page,spec['setup'],side)
    # Trigger once, without disabling CSS animations. Time zero is immediately after action returns.
    act(page,spec['trigger'],side)
    origin=time.perf_counter()
    if mode=='seek':
        page.evaluate('()=>Promise.race([new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))),new Promise((_,reject)=>setTimeout(()=>reject(new Error("Animation startup timed out")),3000))])')
        prepared=page.evaluate('()=>window.__wrMotion.prepare()'); result['prepared']=scrub(prepared)
        if not prepared['animations']: result['warnings'].append('No active document-timeline animations to seek; use realtime or states')
        if prepared['unsupported']: result['warnings'].append('Unsupported animation timeline; seek is incomplete')
        if any(a['originalStart'] is None for a in prepared['animations']): result['warnings'].append('Some animation start offsets were unavailable; seek normalizes them to zero')
        if any(a['originalState'] not in ('running','finished') for a in prepared['animations']): result['warnings'].append('Original pause/other state differs from normalized seek; review realtime playback')
        if any(a['rate']!=1 for a in prepared['animations']): result['warnings'].append('Non-unit/reversed playback rate: review manually or use realtime')
    frames=root/'frames'; frames.mkdir(exist_ok=True)
    plan=spec['checkpoints'] if mode=='states' else [{'name':f'{i:03d}','ms':ms} for i,ms in enumerate(spec['samples_ms'])]
    for i,c in enumerate(plan):
        name=c['name']; ms=c.get('ms'); file=f'frames/{name}.png'
        if mode=='states':
            act(page,c.get('actions',[]),side); page.wait_for_timeout(c.get('settle_ms',100))
        elif mode=='seek':
            seek=page.evaluate('ms=>window.__wrMotion.seek(ms)',ms)
            if seek['newAnimations']: result['warnings'].append(f'{name}: additional animation not synchronized')
        else:
            remain=ms-(time.perf_counter()-origin)*1000
            if remain>0: page.wait_for_timeout(remain)
        before=page.evaluate('tracks=>window.__wrMotion.sample(tracks)',tracks)
        start=(time.perf_counter()-origin)*1000
        # Never use animations='disabled' here: it fast-forwards/cancels real motion.
        page.screenshot(path=str(root/file),animations='allow',timeout=10000)
        end=(time.perf_counter()-origin)*1000
        after=page.evaluate('tracks=>window.__wrMotion.sample(tracks)',tracks)
        if mode=='seek' and (before['tracks']!=after['tracks'] or [a['time'] for a in before['animations']]!=[a['time'] for a in after['animations']]): result['warnings'].append(f'{name}: measured state changed during seek screenshot; use realtime/state evidence')
        if mode=='seek' and (before['surfaces']['canvas'] or before['surfaces']['video']): result['warnings'].append(f'{name}: canvas/video not synchronized by WAAPI seek; use realtime/state evidence')
        if mode=='realtime' and max(abs(start-ms),abs(end-ms))>spec['max_lateness_ms']: result['warnings'].append(f'{name}: capture window exceeds requested timing tolerance')
        if any(t.get('count')!=1 for t in before['tracks'].values()): result['warnings'].append(f'{name}: tracked selector missing or ambiguous')
        row={'name':name,'requested_ms':ms,'capture_window_ms':[round(start,2),round(end,2)],'file':file,'before':scrub(before),'after':scrub(after)}
        result['frames'].append(row)
    result['warnings']=list(dict.fromkeys(result['warnings']))
    result['status']='partial' if result['warnings'] else 'captured'
    return result

def local_url(url):
    return urlsplit(url).hostname in ('localhost','127.0.0.1','::1')

def run_capture(url,root,spec,side,chromium=None):
    validate_url(url)
    if side=='replica' and not local_url(url): raise ValueError('Replica must be a local frontend URL')
    result={'schema':1,'side':side,'url':safe_url(url),'created':now(),'spec':spec,'spec_hash':spec_hash(spec),'status':'blocked','frames':[]}
    dump(root/'motion-run.json',result)
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True,**({'executable_path':chromium} if chromium else {}));result['browser_version']=browser.version
            s=spec['settings'];ctx=browser.new_context(viewport=dict(zip(('width','height'),s['viewport'])),device_scale_factor=s['scale'],locale=s['locale'],timezone_id=s['timezone'],color_scheme=s['theme'],reduced_motion=s['motion'],service_workers='block',accept_downloads=False)
            # No non-read HTTP methods, and no external requests from the replica. This is not a network sandbox.
            ctx.route('**/*',lambda route: route.continue_() if route.request.method in ('GET','HEAD','OPTIONS') and (side=='reference' or local_url(route.request.url) or route.request.url.startswith(('data:','blob:'))) else route.abort())
            if side=='replica' and hasattr(ctx,'route_web_socket'): ctx.route_web_socket('**/*',lambda ws:ws.close())
            page=ctx.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)[:300]));response=page.goto(url,wait_until='domcontentloaded',timeout=30000)
            if not response or response.status>=400: raise RuntimeError('Navigation did not return a successful document')
            result.update(capture_page(page,root,spec,side));result['page_errors']=errors
            if errors: result['warnings'].append('Page errors occurred; inspect before concluding');result['status']='partial'
            ctx.close();browser.close()
    except Exception as e: result['error']=str(e).replace(url,safe_url(url))[:700]
    dump(root/'motion-run.json',result);return result

def pixel_movement(a,b):
    with Image.open(a) as x,Image.open(b) as y:
        if x.size!=y.size: return None
        return ImageChops.difference(x.convert('RGB'),y.convert('RGB'))

def motion_delta(a,b,c,d,threshold):
    x=pixel_movement(a,b);y=pixel_movement(c,d)
    if x is None or y is None or x.size!=y.size: return None
    diff=ImageChops.difference(x,y);h=diff.histogram(); n=x.width*x.height
    mask=ImageChops.lighter(ImageChops.lighter(*[v.point(lambda k:255 if k>threshold else 0) for v in diff.split()[:2]]),diff.split()[2].point(lambda k:255 if k>threshold else 0))
    def changed(im):
        channels=[v.point(lambda k:255 if k>threshold else 0) for v in im.split()]
        m=ImageChops.lighter(ImageChops.lighter(*channels[:2]),channels[2]);return round(100*(1-m.histogram()[0]/n),4)
    return {'change_map_mae':round(sum(i*h[c*256+i] for c in range(3) for i in range(256))/(n*3),4),'change_map_changed_pct':round(100*(1-mask.histogram()[0]/n),4),'reference_motion_pct':changed(x),'replica_motion_pct':changed(y)}

def compare_tracks(a,b):
    out=[]
    for key in sorted(set(a)|set(b)):
        x,y=a.get(key,{}),b.get(key,{})
        if x.get('count')!=1 or y.get('count')!=1: out.append({'track':key,'unmatched':True});continue
        delta={k:round(y['bounds'][k]-x['bounds'][k],3) for k in ('x','y','w','h')}
        props={k:[x[k],y[k]] for k in ('opacity','transform','transformOrigin','visibility','clipPath','filter') if x[k]!=y[k]}
        if any(abs(v)>1 for v in delta.values()) or props: out.append({'track':key,'bounds_delta_css_px':delta,'style_candidates':props})
    return out

def compare_runs(reference,replica,out,threshold=24):
    if reference.resolve()==replica.resolve(): raise ValueError('Use distinct captures')
    a=load(reference/'motion-run.json');b=load(replica/'motion-run.json');spec=a['spec']
    report={'schema':1,'status':'blocked','mode':spec['mode'],'frames':[],'warnings':[],'note':'Sampled evidence only; not a fidelity score. Review source, actual playback and all material differences.'}
    warnings=report['warnings']; flags=False
    if a['side']!='reference' or b['side']!='replica' or a['spec_hash']!=b['spec_hash'] or spec_hash(spec)!=a['spec_hash'] or spec_hash(b['spec'])!=b['spec_hash']: warnings.append('Capture roles/specifications differ')
    elif a.get('browser_version')!=b.get('browser_version'): warnings.append('Browser versions differ')
    else:
        warnings.extend('reference: '+w for w in a.get('warnings',[]));warnings.extend('replica: '+w for w in b.get('warnings',[]))
        if a['status']!='captured' or b['status']!='captured': warnings.append('At least one capture is incomplete')
        aa={f['name']:f for f in a['frames']};bb={f['name']:f for f in b['frames']}
        expected=[c['name'] for c in spec['checkpoints']] if spec['mode']=='states' else [f'{i:03d}' for i in range(len(spec['samples_ms']))]
        if set(aa)!=set(expected) or set(bb)!=set(expected) or len(aa)!=len(a['frames']) or len(bb)!=len(b['frames']): warnings.append('Missing, duplicate or unexpected frames')
        previous=None
        for name in expected:
            if name not in aa or name not in bb: previous=None;continue
            x,y=aa[name],bb[name]; xp=within(reference,x['file']);yp=within(replica,y['file'])
            if not xp.is_file() or not yp.is_file(): warnings.append(f'{name}: image missing');previous=None;continue
            row={'name':name,'requested_ms':x['requested_ms'],'reference_window_ms':x['capture_window_ms'],'replica_window_ms':y['capture_window_ms'],'directory':f'frames/{name}'}
            if x['requested_ms']!=y['requested_ms']: warnings.append(f'{name}: requested time differs')
            if spec['mode']=='realtime':
                skew=max(abs(i-j) for i,j in zip(x['capture_window_ms'],y['capture_window_ms']));row['window_skew_ms']=round(skew,2)
                if skew>spec['max_skew_ms']: warnings.append(f'{name}: timing skew exceeds tolerance; pixels are diagnostic only')
            row['visual']=visual_pair(xp,yp,out/'frames'/name,threshold)
            row['tracks']=compare_tracks(x['before']['tracks'],y['before']['tracks']);row['scroll']=[x['before']['scroll'],y['before']['scroll']]
            row['animation_counts']=[len(x['before']['animations']),len(y['before']['animations'])]
            # Raw metadata may differ for visually equivalent implementation; expose as candidate.
            def timing(f): return [{k:a[k] for k in ('kind','name','timeline','rate','timing','keyframes')} for a in f['before']['animations']]
            row['animation_metadata_equal']=timing(x)==timing(y)
            if spec['mode']=='seek':
                def offsets(run): return [round(v.get('offset',0),2) for v in run.get('prepared',{}).get('animations',[])]
                row['relative_start_offsets_ms']=[offsets(a),offsets(b)]
                if len(offsets(a))!=len(offsets(b)) or any(abs(i-j)>2 for i,j in zip(offsets(a),offsets(b))): row['animation_metadata_equal']=False
            if previous: row['movement_from_previous']=motion_delta(previous[0],xp,previous[1],yp,threshold)
            previous=(xp,yp)
            if not row['visual']['comparable'] or row['visual'].get('changed_pct',0)>0 or row['tracks'] or row['scroll'][0]!=row['scroll'][1] or not row['animation_metadata_equal'] or (row.get('movement_from_previous') or {}).get('change_map_changed_pct',0)>0: flags=True
            report['frames'].append(row)
    if spec.get('expect_motion') and not any((f.get('movement_from_previous') or {}).get('reference_motion_pct',0)>0 for f in report['frames']): warnings.append('Expected reference motion was not observed at sampled times; adjust trigger, region or sample times')
    report['status']='blocked' if not report['frames'] else 'partial' if warnings else 'review_required' if flags else 'compared_no_flagged_difference'
    dump(out/'motion-comparison.json',report)
    lines=['# Motion triage','',f"Status: **{report['status']}**",report['note'],'','## Timing/coverage warnings']+['- '+w for w in warnings]+['','## Frames']
    for f in report['frames']:
        v=f['visual']; lines.append(f"- {f['name']} ({f['requested_ms']} ms): {v.get('changed_pct','not comparable')}% changed pixels; {len(f['tracks'])} tracked candidates; metadata equal: {f['animation_metadata_equal']}; {f['directory']}/")
    lines+=['','Inspect frames, motion metadata and actual playback. A seek run does not cover JS rAF, video, GIF, Canvas/WebGL or scroll timelines; real-time samples are approximate. Compare matching camera/seed/scroll state manually when needed.']
    (out/'motion-triage.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');return report

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='command',required=True)
    c=sub.add_parser('capture');c.add_argument('url');c.add_argument('spec',type=Path);c.add_argument('out',type=Path);c.add_argument('--side',choices=['reference','replica'],default='reference');c.add_argument('--chromium',default=os.getenv('CHROMIUM_PATH'))
    c=sub.add_parser('compare');c.add_argument('reference',type=Path);c.add_argument('replica',type=Path);c.add_argument('out',type=Path);c.add_argument('--threshold',type=int,default=24)
    c=sub.add_parser('check');c.add_argument('reference',type=Path);c.add_argument('url');c.add_argument('out',type=Path);c.add_argument('--chromium',default=os.getenv('CHROMIUM_PATH'));c.add_argument('--threshold',type=int,default=24)
    args=p.parse_args()
    try:
        if args.command=='capture':
            spec=validate_spec(load(args.spec));r=run_capture(args.url,new_dir(args.out),spec,args.side,args.chromium);print(r['status']);return 0 if r['status']=='captured' else 2
        threshold=number(args.threshold,0,255);out=new_dir(args.out)
        if args.command=='check':
            original=load(args.reference/'motion-run.json');replica=out/'replica';replica.mkdir();run_capture(args.url,replica,original['spec'],'replica',args.chromium)
        else: replica=args.replica
        r=compare_runs(args.reference,replica,out,threshold);print(r['status']);return {'compared_no_flagged_difference':0,'review_required':3}.get(r['status'],2)
    except Exception as e: print(f'motion: {e}',file=sys.stderr);return 2

if __name__=='__main__': sys.exit(main())
