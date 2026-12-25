"""Evidence-gated verification. No missing, blocked, or unmeasured primary check passes."""
from pathlib import Path
from collections import Counter
from urllib.parse import urljoin,urldefrag
import sys, json, math, re
from core import read,write,fresh,inside,norm,select_for,integrity,sha,loopback_origin
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'scripts'))
from replication import visual_pair # reviewed v4 comparator; no network operations

class Check:
    def __init__(self):self.rows=[]
    def add(self,name,ok,detail=None,status=None):self.rows.append({'check':name,'status':status or ('passed' if ok else 'failed'),'detail':detail})
    def blocked(self,name,why):self.add(name,False,why,'blocked')
    def guard(self,name,fn):
        try:fn()
        except Exception as e:self.blocked(name,str(e)[:500])

def visual(c,tag,source,replica,out,threshold,max_changed,max_mae):
    p=visual_pair(source,replica,out,threshold);c.add(tag,p.get('comparable') and p.get('changed_pct',100)<=max_changed and p.get('mae',255)<=max_mae,p)

def lookup_asset(state,mapping,r):
    raw=(r.get('currentSrc') if r['attribute']=='src' else None) or r['value'];u=urldefrag(urljoin(state['base'],raw))[0];return mapping.get(u)
def inspect_state(c,tag,a,b,am,bm):
    aa=Counter(a['texts']);bb=Counter(b['texts']);c.add(tag+'/literal',norm(a['bodyText'])==norm(b['bodyText']),{'missing_nodes':list((aa-bb).items())[:30],'extra_nodes':list((bb-aa).items())[:30],'source_excerpt':norm(a['bodyText'])[:500],'replica_excerpt':norm(b['bodyText'])[:500]})
    c.add(tag+'/overflow',b['document'][0]<=max(b['viewport'][0],a['document'][0])+1,{'source':a['document'],'replica':b['document']})
    c.add(tag+'/document-height',abs(a['document'][1]-b['document'][1])<=3,{'source':a['document'][1],'replica':b['document'][1]})
    src=Counter(h for r in a['resources'] if r['attribute'] in ('src','poster') and r['currentSrc'] is not None or r['attribute']=='src' and r['selector'] for h in [lookup_asset(a,am,r)] if h)
    rep=Counter(h for r in b['resources'] if r['attribute'] in ('src','poster') and r['currentSrc'] is not None or r['attribute']=='src' and r['selector'] for h in [lookup_asset(b,bm,r)] if h)
    missing=src-rep
    # Hash differences are a diagnostic: authorized source-assisted transformations can differ
    # while visuals match. Keep failures explicit; never silently waive them.
    c.add(tag+'/captured-asset-identity',not missing,{'missing_hashes':dict(missing),'source_count':sum(src.values()),'replica_count':sum(rep.values())})
    broken=[r['selector'] for r in a['resources']+b['resources'] if r.get('visible') and r.get('loaded') is False and r['attribute']=='src'];c.add(tag+'/image-readiness',not broken,broken[:30])
    def css_hashes(state,mapping):
        return Counter(h for r in state.get('css_resources',[]) if r['visible'] for h in [mapping.get(urldefrag(urljoin(state['base'],r['url']))[0])] if h)
    css_missing=css_hashes(a,am)-css_hashes(b,bm);c.add(tag+'/css-asset-identity',not css_missing,dict(css_missing))
    c.add(tag+'/font-readiness',all(f['status']!='loaded' or any(norm(f['family']).strip('"\'')==norm(g['family']).strip('"\'') and f['weight']==g['weight'] and f['style']==g['style'] and g['status']=='loaded' for g in b['fonts']) for f in a['fonts']),{'source':a['fonts'],'replica':b['fonts']})

def transform_matrix(value):
    """Normalize computed CSS transforms to a common column-major representation."""
    if value == 'none':
        return (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)
    match = re.fullmatch(r'(matrix|matrix3d)\(([^()]*)\)', value)
    if not match:
        raise ValueError('Unrecognized computed transform')
    coefficients = tuple(float(part) for part in match[2].split(','))
    if not all(math.isfinite(part) for part in coefficients):
        raise ValueError('Non-finite computed transform')
    if match[1] == 'matrix' and len(coefficients) == 6:
        a, b, c, d, x, y = coefficients
        return (a, b, 0, 0, c, d, 0, 0, 0, 0, 1, 0, x, y, 0, 1)
    if match[1] == 'matrix3d' and len(coefficients) == 16:
        return coefficients
    raise ValueError('Invalid computed transform arity')

def transform_delta(source, replica):
    deltas = tuple(abs(a - b) for a, b in zip(transform_matrix(source), transform_matrix(replica)))
    translation = max(deltas[12:15])
    perspective = max(deltas[index] for index in (3, 7, 11))
    basis = max(deltas[index] for index in (0, 1, 2, 4, 5, 6, 8, 9, 10, 15))
    return basis, translation, perspective

def compare_motion(c,tag,a,b,af,bf,out,policy):
    if not a or not b:c.blocked(tag,'Motion capture missing');return
    if [r['ms'] for r in a]!=[r['ms'] for r in b]:c.add(tag,False,'Different absolute timestamps');return
    moves=[]
    for x,y in zip(a,b):
        ms=x['ms'];skew=max(abs(x['window'][0]-y['window'][0]),abs(x['window'][1]-y['window'][1]));late=max(abs(v-ms) for v in x['window']+y['window']);c.add(f'{tag}/{ms}/timing',skew<=policy['motion_skew_ms'] and late<=policy['motion_lateness_ms'],{'skew_ms':skew,'max_error_ms':late,'source':x['window'],'replica':y['window']})
        errors=[]
        if set(x['tracks'])!=set(y['tracks']):c.add(f'{tag}/{ms}/tracks',False,'Track identity differs')
        else:
            for k,v in x['tracks'].items():
                w = y['tracks'][k]
                basis, translation, perspective = transform_delta(v['transform'], w['transform'])
                errors.append({
                    'track': k,
                    'rect_delta': max(abs(i-j) for i,j in zip(v['rect'],w['rect'])),
                    'opacity_delta': abs(v['opacity']-w['opacity']),
                    'transform_source': v['transform'],
                    'transform_replica': w['transform'],
                    'transform_basis_delta': basis,
                    'transform_translation_delta_px': translation,
                    'transform_perspective_delta': perspective,
                })
            c.add(f'{tag}/{ms}/tracks', all(
                max(e['rect_delta'], e['transform_translation_delta_px']) <= policy['motion_geometry_px']
                and e['opacity_delta'] <= .08
                and e['transform_basis_delta'] <= policy['motion_transform_basis']
                and e['transform_perspective_delta'] <= policy['motion_transform_perspective']
                for e in errors
            ), errors)
        visual(c,f'{tag}/{ms}/pixels',inside(af,x['file']),inside(bf,y['file']),out/str(ms),policy['channel_threshold'],policy['motion_changed_pct'],policy['motion_mae'])
        moves.append(tuple(
            {k: (v['rect'], v['opacity'], transform_matrix(v['transform'])) for k, v in row['tracks'].items()}
            for row in (x, y)
        ))
    c.add(tag+'/movement',len(moves)>1 and any(t[0]!=moves[0][0] for t in moves[1:]) and any(t[1]!=moves[0][1] for t in moves[1:]),'Both tracked states must move; a static fallback cannot pass.')

DEFAULT={'channel_threshold':16,'max_changed_pct':1.0,'max_mae':1.5,'motion_changed_pct':5.0,'motion_mae':5.0,'motion_skew_ms':120,'motion_lateness_ms':220,'motion_geometry_px':20,'motion_transform_basis':.08,'motion_transform_perspective':.0002}

def verify(source,replica,out,build=None,policy=None):
    source=Path(source).resolve();replica=Path(replica).resolve();out=fresh(out);c=Check();policy={**DEFAULT,**(policy or {})}
    for k,v in policy.items():
        if k not in DEFAULT or isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v<0:raise ValueError('Invalid verification policy')
    # Threshold overrides must not convert arbitrary mismatches into PASS.
    c.add('policy/strict-defaults',all(policy[k]<=DEFAULT[k] for k in DEFAULT),{'policy':policy,'note':'Relaxed policy remains PARTIAL; document tolerance changes.'})
    try:
        a=read(source/'manifest.json');b=read(replica/'manifest.json');am=read(source/'assets.json');bm=read(replica/'assets.json');spec=a['spec'];coverage=spec.get('coverage',{})
    except Exception as e:
        r={'schema':5,'status':'BLOCKED','scope':'capture unavailable','checks':[{'check':'capture/read','status':'blocked','detail':str(e)[:500]}],'counts':{'blocked':1},'policy':policy};write(out/'report.json',r);return r
    c.guard('source/integrity',lambda:c.add('source/integrity',integrity(source)))
    c.guard('replica/integrity',lambda:c.add('replica/integrity',integrity(replica)))
    c.add('schema',a['schema']==b['schema']==5 and a['side']=='source' and b['side']=='replica' and a['authorization'] and b['authorization'])
    reference_preview = a.get('reference_preview') is True
    if reference_preview:
        local = loopback_origin(a['url'])
        c.add('scope/local-reference', not a['fixture'] and local is not None and local[0] == 'http')
    c.add('scope',a['fixture']==b['fixture'] and a['strategy']==b['strategy'] and a['spec_hash']==b['spec_hash'] and all(sha(json.dumps(x['spec'],sort_keys=True).encode())==x['spec_hash'] for x in (a,b)))
    c.add('viewport/coverage',set(a['views'])==set(b['views']) and {'desktop','mobile'}.issubset(a['views']))
    c.add('build',bool(build and build.get('exit_code')==0 and build.get('command') and build.get('finished')),build or 'Missing build/serve evidence')
    c.add('coverage/review',coverage.get('reviewed') is True and bool(coverage.get('notes')),'Agent/human must review source inventories and name primary cases and sections; automation cannot infer semantic completeness.')
    c.add('asset/capture',not am['failures'] and not bm['failures'],{'source':am['failures'][:30],'replica':bm['failures'][:30]})
    for v,av in a['views'].items():
        bv=b['views'].get(v,{});tag=v
        if av.get('status')!='captured' or bv.get('status')!='captured':c.blocked(tag,'One side not captured');continue
        c.add(tag+'/environment',av['viewport']==bv['viewport'] and av['environment']==bv['environment'])
        c.add(tag+'/capture-complete',not any(x.get('truncated') or x.get('coverage_limited') or x.get('warnings') or x.get('errors') or x.get('blocked_requests') or x.get('proxy_failures') for x in (av,bv)),{'source':{k:av.get(k) for k in ('warnings','errors','blocked_requests','proxy_failures','coverage_limited','truncated')},'replica':{k:bv.get(k) for k in ('warnings','errors','blocked_requests','proxy_failures','coverage_limited','truncated')}})
        aa=source/v;bb=replica/v;maps=(am['by_view'].get(v,{}),bm['by_view'].get(v,{}))
        special_surfaces = {}
        def state_pair(p,q,label):
            x = read(p/'state.json')
            y = read(q/'state.json')
            for side, state in (('source', x), ('replica', y)):
                if state.get('unsupported'):
                    special_surfaces.setdefault(side, {'state': label, 'elements': state['unsupported'][:30]})
            inspect_state(c,label,x,y,*maps)
            visual(c,label+'/pixels',p/'screen.png',q/'screen.png',out/label,policy['channel_threshold'],policy['max_changed_pct'],policy['max_mae'])
        c.guard(tag+'/initial',lambda:state_pair(aa/'initial',bb/'initial',tag+'/initial'))
        c.guard(tag+'/returned',lambda:state_pair(aa/'returned',bb/'returned',tag+'/returned'))
        def fonts():
            def families(path):return {(f['familyName'],f['isCustomFont']) for row in read(path/'platform-fonts.json') for f in row['fonts'] if f['glyphCount']>0}
            x=families(aa);y=families(bb);c.add(tag+'/actual-fonts',x.issubset(y),{'source':sorted(x),'replica':sorted(y)})
        c.guard(tag+'/actual-fonts',fonts)
        la=av['landmarks'];lb=bv['landmarks'];c.add(tag+'/landmark-count',len(la)==len(lb),{'source':len(la),'replica':len(lb)})
        for i,(x,y) in enumerate(zip(la,lb)):
            label=f'{tag}/landmarks/{i:03}'
            if x['status']!='captured' or y['status']!='captured':c.blocked(label,'Landmark unavailable');continue
            c.add(label+'/wheel',all(r.get('wheel_test') is None or r['wheel_test'].get('progress') is True for r in (x,y)),{'source':x.get('wheel_test'),'replica':y.get('wheel_test')})
            c.add(label+'/scroll',abs(x['actual']-y['actual'])<=3 and abs(x['requested']-x['actual'])<=3 and abs(y['requested']-y['actual'])<=3,{'source':x,'replica':y})
            c.guard(label,lambda:state_pair(inside(aa,x['path']),inside(bb,y['path']),label))
        # Semantic scope: explicit sections must be present, visible in a captured viewport,
        # and geometrically comparable. Selector mapping allows different final stacks.
        cv=coverage.get(v,{});sections=cv.get('sections',[]);primary=cv.get('primary_cases',[])
        c.add(tag+'/section-scope',bool(sections),'Name main sections even if a single simple app.')
        def states(root,rows):return [read(root/'initial'/'state.json')]+[read(inside(root,r['path'])/'state.json') for r in rows if r['status']=='captured']
        def find_section(states,sel):
            for s in states:
                for el in s['elements']:
                    if el['selector']==sel and el['visible'] and el['rect'][2]>0 and el['rect'][3]>0 and el['rect'][1]<s['viewport'][1] and el['rect'][1]+el['rect'][3]>0 and el.get('uncovered') is not False:return el
            return None
        for i,sect in enumerate(sections):
            def section():
                x=find_section(states(aa,la),select_for(sect,'source'));y=find_section(states(bb,lb),select_for(sect,'replica'));c.add(f'{tag}/section/{i}',bool(x and y and abs(x['rect'][2]-y['rect'][2])<=3 and abs(x['rect'][3]-y['rect'][3])<=3),{'source':x,'replica':y})
            c.guard(f'{tag}/section/{i}',section)
        cases_a={x['id']:x for x in av['cases']};cases_b={x['id']:x for x in bv['cases']};required={x['id'] for x in spec['cases'] if v in x['views']};c.add(tag+'/case-coverage',set(cases_a)==set(cases_b)==required and set(primary).issubset(required) and (bool(primary) or cv.get('no_primary_controls') is True))
        def control_coverage():
            all_controls={r['selector'] for r in read(aa/'initial'/'state.json')['controls'] if r['visible']}
            for cid in required:
                for p in (aa/'cases'/cid).glob('step-*/state.json'):
                    all_controls.update(r['selector'] for r in read(p)['controls'] if r['visible'])
            mapping=cv.get('control_map',{});missing=sorted(all_controls-set(mapping));invalid=[]
            for sel,value in mapping.items():
                if isinstance(value,dict) and isinstance(value.get('omit'),str) and value['omit'].strip():continue
                match=next((x for x in spec['cases'] if x['id']==value and v in x['views']),None)
                if not match or not any(s.get('selector') and select_for(s['selector'],'source')==sel for s in match['steps']):invalid.append(sel)
            c.add(tag+'/control-map',not missing and not invalid,{'unreviewed':missing[:80],'invalid':invalid[:80],'visible_candidates':len(all_controls)})
        c.guard(tag+'/control-map',control_coverage)
        for cid in sorted(required):
            x=cases_a.get(cid);y=cases_b.get(cid);label=f'{tag}/cases/{cid}'
            if not x or not y or x['status']!='passed' or y['status']=='blocked':c.blocked(label,{'source':x,'replica':y});continue
            if y['status']!='passed':c.add(label,False,{'source':x,'replica':y});continue
            c.add(label+'/steps',len(x['steps'])==len(y['steps']) and all(i['status']==j['status']=='passed' for i,j in zip(x['steps'],y['steps'])))
            for i,(sx,sy) in enumerate(zip(x['steps'],y['steps'])):
                ax=sx.get('observed',{});by=sy.get('observed',{});exact={k:val for k,val in ax.items() if k not in ('a','b','scroll')};c.add(f'{label}/step-{i:02}/observed',exact=={k:val for k,val in by.items() if k not in ('a','b','scroll')},{'source':ax,'replica':by})
                c.guard(f'{label}/step-{i:02}',lambda:state_pair(aa/'cases'/cid/f'step-{i:02}',bb/'cases'/cid/f'step-{i:02}',f'{label}/step-{i:02}'))
            if next(z for z in spec['cases'] if z['id']==cid).get('motion'):
                c.guard(label+'/motion',lambda:compare_motion(c,label+'/motion',x['motion'],y['motion'],aa/'cases'/cid/'motion',bb/'cases'/cid/'motion',out/label/'motion',policy))
        if av['animations'] or bv['animations'] or cv.get('motion_required'):
            motion_ids={x['id'] for x in spec['cases'] if v in x['views'] and x.get('motion')};c.add(tag+'/motion-scope',bool(motion_ids) and set(cv.get('motion_cases',[]))==motion_ids,'Motion requires absolute-time capture and explicit scope.')
        if special_surfaces:
            c.blocked(tag+'/special-surfaces', {**special_surfaces,
                'note': 'Canvas/WebGL, iframes, shadow roots and media need specialized independent verification.'})
    status='PASS' if c.rows and all(r['status']=='passed' for r in c.rows) else 'BLOCKED' if not any(x.get('status')=='captured' for x in a['views'].values()) or not any(x.get('status')=='captured' for x in b['views'].values()) else 'PARTIAL'
    report={'schema':5,'status':status,'source_url':a['url'] if 'url' in a else None,'replica_url':b['url'] if 'url' in b else None,'strategy':a['strategy'],'fixture':a['fixture'],'scope':'offline-fixture only' if a['fixture'] else 'observed live routes/viewports only','checks':c.rows,'counts':dict(Counter(x['status'] for x in c.rows)),'policy':policy,'note':'PASS is limited to the explicit observed scope; not universal equivalence or legal certification.'}
    if reference_preview:
        report.update(reference_preview=True,scope='observed loopback reference routes/viewports only')
    write(out/'report.json',report)
    return report
