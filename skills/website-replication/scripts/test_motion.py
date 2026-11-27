#!/usr/bin/env python3
"""Regression fixtures: not live website benchmarks."""
import os,tempfile,unittest
from pathlib import Path
from PIL import Image
from motion import validate_spec,spec_hash,compare_runs,capture_page,motion_delta
from replication import dump

class SpecTests(unittest.TestCase):
    def test_invalid_samples_and_click(self):
        for raw in [{'samples_ms':[100,0]},{'samples_ms':[0,0]},{'mode':'bad'},{'viewport':[9999,300]},{'trigger':[{'action':'click','selector':'#buy'}]},{'mode':'states','checkpoints':[{'name':'../bad'}]},{'mode':'seek','checkpoints':[{'name':'x'}]}]:
            with self.subTest(raw=raw),self.assertRaises(ValueError):validate_spec(raw)
    def test_movement_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); a=Image.new('RGB',(80,80),'white');b=a.copy();b.paste('black',(0,0,40,40));a.save(p/'a.png');b.save(p/'b.png')
            self.assertEqual(motion_delta(p/'a.png',p/'b.png',p/'a.png',p/'a.png',24)['change_map_changed_pct'],25)
            self.assertEqual(motion_delta(p/'a.png',p/'b.png',p/'a.png',p/'b.png',24)['change_map_mae'],0)
    def test_missing_and_skew_not_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); spec=validate_spec({'mode':'realtime','samples_ms':[0,500],'viewport':[320,240]});a=root/'a';b=root/'b';a.mkdir();b.mkdir()
            for side,p,offset in [('reference',a,0),('replica',b,200)]:
                Image.new('RGB',(320,240),'white').save(p/'one.png'); frame={'name':'000','requested_ms':0,'capture_window_ms':[offset,offset+10],'file':'one.png','before':{'tracks':{},'animations':[],'scroll':[0,0]}}
                dump(p/'motion-run.json',{'schema':1,'side':side,'spec':spec,'spec_hash':spec_hash(spec),'status':'captured','browser_version':'same','frames':[frame]})
            out=root/'out';out.mkdir();r=compare_runs(a,b,out);self.assertEqual(r['status'],'partial');self.assertTrue(any('skew' in w for w in r['warnings']));self.assertTrue(any('Missing' in w for w in r['warnings']))

class VideoTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('RUN_VIDEO_TESTS')=='1','Enable optional FFmpeg fixture')
    def test_recorded_intermediate_frame_and_missing_timestamp(self):
        import subprocess
        from motion_video import compare_videos
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name,changed in [('original',False),('copy',True)]:
                d=root/name;d.mkdir()
                for i,x in enumerate([0,20,40,60,80]):
                    im=Image.new('RGB',(160,96),'white');x=0 if changed and i==2 else x;im.paste('black',(x,8,x+20,28));im.save(d/f'{i:03d}.png')
                subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-framerate','4','-i',str(d/'%03d.png'),'-c:v','ffv1','-threads','1',str(root/f'{name}.mkv')],check=True,timeout=20)
            out=root/'out';out.mkdir();r=compare_videos(root/'original.mkv',root/'copy.mkv',out,[0,500,1000]);self.assertEqual(r['status'],'review_required',r);self.assertEqual(r['frames'][0]['visual']['changed_pct'],0);self.assertGreater(r['frames'][1]['visual']['changed_pct'],0);self.assertEqual(r['frames'][-1]['visual']['changed_pct'],0)
            out=root/'missing';out.mkdir();r=compare_videos(root/'original.mkv',root/'copy.mkv',out,[0,2000]);self.assertEqual(r['status'],'partial')

@unittest.skipUnless(os.environ.get('RUN_BROWSER_TESTS')=='1','Enable Chromium fixtures')
class BrowserTests(unittest.TestCase):
    def setUp(self):
        from playwright.sync_api import sync_playwright
        self.pw=sync_playwright().start();self.addCleanup(self.pw.stop)
        self.b=self.pw.chromium.launch(headless=True,**({'executable_path':os.environ['CHROMIUM_PATH']} if os.environ.get('CHROMIUM_PATH') else {}));self.addCleanup(self.b.close)
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.root=Path(tmp.name)
    def capture(self,name,side,html,spec):
        root=self.root/name;root.mkdir();s=spec['settings'];page=self.b.new_page(viewport=dict(zip(('width','height'),s['viewport'])),device_scale_factor=s['scale'],reduced_motion=s['motion']);page.set_content(html)
        result=capture_page(page,root,spec,side);page.close();result.update(schema=1,side=side,spec=spec,spec_hash=spec_hash(spec),browser_version=self.b.version);dump(root/'motion-run.json',result);return root,result
    def compare(self,a,b,name):
        out=self.root/name;out.mkdir();return compare_runs(a,b,out)
    def test_seek_same_endpoints_different_easing_and_duration(self):
        spec=validate_spec({'mode':'seek','viewport':[480,320],'samples_ms':[0,250,500,1000],'tracks':{'object':'#box'}})
        def html(easing='linear',duration=1000):return f'<style>body{{margin:0}}#box{{width:48px;height:48px;background:#080;animation:go {duration}ms {easing} both}}@keyframes go{{from{{transform:translateX(0)}}to{{transform:translateX(300px)}}}}</style><div id="box"></div>'
        a,ar=self.capture('a','reference',html(),spec);b,br=self.capture('b','replica',html(),spec);c,cr=self.capture('c','replica',html('ease-in'),spec);d,dr=self.capture('d','replica',html(duration=600),spec)
        self.assertEqual(ar['status'],'captured',ar.get('warnings'));self.assertEqual(self.compare(a,b,'same')['status'],'compared_no_flagged_difference')
        r=self.compare(a,c,'different');self.assertEqual(r['status'],'review_required');self.assertEqual(r['frames'][0]['visual']['changed_pct'],0);self.assertGreater(r['frames'][2]['visual']['changed_pct'],0);self.assertEqual(r['frames'][-1]['visual']['changed_pct'],0);self.assertFalse(r['frames'][2]['animation_metadata_equal']);self.assertTrue(r['frames'][2]['tracks'])
        r=self.compare(a,d,'duration');self.assertEqual(r['status'],'review_required');self.assertGreater(r['frames'][2]['visual']['changed_pct'],0)
    def test_states_scroll_and_hover_with_different_selectors(self):
        spec=validate_spec({'mode':'states','viewport':[480,320],'tracks':{'target':{'reference':'#original','replica':'#copy'}},'checkpoints':[{'name':'top'},{'name':'scroll','actions':[{'action':'scroll','y':400}]},{'name':'hover','actions':[{'action':'hover','selector':{'reference':'#original','replica':'#copy'}}]}]})
        def html(id,color): return f'<style>body{{margin:0;height:1400px}}#{id}{{margin-top:450px;width:100px;height:100px;background:green}}#{id}:hover{{background:{color}}}</style><div id="{id}"></div>'
        a,ar=self.capture('a','reference',html('original','red'),spec);b,br=self.capture('b','replica',html('copy','blue'),spec);r=self.compare(a,b,'diff');self.assertEqual(r['status'],'review_required');self.assertEqual(r['frames'][0]['visual']['changed_pct'],0);self.assertEqual(r['frames'][1]['visual']['changed_pct'],0);self.assertGreater(r['frames'][2]['visual']['changed_pct'],0);self.assertEqual(ar['frames'][1]['before']['scroll'],[0,400])
    def test_seek_no_animation_is_partial_and_canvas_warns(self):
        spec=validate_spec({'mode':'seek','viewport':[320,240],'samples_ms':[0,500]});_,r=self.capture('a','reference','<canvas></canvas>',spec);self.assertEqual(r['status'],'partial');self.assertTrue(any('canvas' in w for w in r['warnings']));self.assertTrue(any('No active' in w for w in r['warnings']))
    def test_realtime_raf_movement(self):
        spec=validate_spec({'mode':'realtime','viewport':[480,320],'samples_ms':[0,250,500,750],'max_lateness_ms':250,'max_skew_ms':200,'tracks':{'object':'#box'},'trigger':[{'action':'click','read_only':True,'selector':'#start'}]})
        html='''<button id="start">start</button><div id="box" style="width:40px;height:40px;background:red"></div><script>start.onclick=()=>{let t=performance.now();function f(now){box.style.transform=`translateX(${Math.min(250,(now-t)*.3)}px)`;requestAnimationFrame(f)}requestAnimationFrame(f)}</script>'''
        _,r=self.capture('r','reference',html,spec);self.assertEqual(len(r['frames']),4);self.assertGreater(r['frames'][-1]['before']['tracks']['object']['bounds']['x']-r['frames'][0]['before']['tracks']['object']['bounds']['x'],100);self.assertTrue(all(f['capture_window_ms'][1]>=f['capture_window_ms'][0] for f in r['frames']))

if __name__=='__main__':unittest.main(verbosity=2)
