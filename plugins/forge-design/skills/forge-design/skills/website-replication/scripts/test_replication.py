"""Offline regression tests; browser tests use synthetic HTML via set_content, no network."""
import os, sys, tempfile, unittest
from pathlib import Path
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parent))
from replication import (AssetStore, key, safe_url, new_dir, capture_page, compare_runs, dump, load, content_diff, asset_diff, visual_pair, layout_diff, parse_views)
from source_probe import Parser, css_urls

class Regression(unittest.TestCase):
    def test_variant_identity_and_view(self):
        with tempfile.TemporaryDirectory() as tmp:
            s=AssetStore(Path(tmp)); a='https://example.test/img.png?w=100&token=SECRET'; b='https://example.test/img.png?w=400&token=SECRET'
            ha=s.save(a,b'first','image/png','desktop'); hb=s.save(b,b'second','image/png','desktop'); hc=s.save(a,b'third','image/png','mobile')
            self.assertNotEqual(ha,hb); self.assertNotEqual(ha,hc)
            self.assertEqual(s.urls[('desktop',key(a))],ha); self.assertEqual(s.urls[('desktop',key(b))],hb); self.assertEqual(s.urls[('mobile',key(a))],hc)
            s.write(); self.assertNotIn('SECRET',(Path(tmp)/'asset-manifest.json').read_text()); self.assertEqual(safe_url(a),'https://example.test/img.png')
    def test_asset_order_and_placement(self):
        a={'assets':[{'sha256':'abc','bounds':{'x':0,'y':0,'w':20,'h':20},'fit':'cover'},{'sha256':'abc','bounds':{'x':20,'y':0,'w':20,'h':20}}]}
        b={'assets':[{'sha256':'abc','bounds':{'x':0,'y':0,'w':20,'h':20},'fit':'contain'}]}
        result=asset_diff(a,b); self.assertEqual(len(result['unmatched_original_bytes']),1); self.assertEqual(len(result['placement_candidates']),1)
    def test_literal_copy_and_repeated_counts(self):
        a={'text_blocks':[{'text':x} for x in ['Welcome!','Language','Language','Exact text.']]}; b={'text_blocks':[{'text':x} for x in ['Welcome','Language','Paraphrase.']]}
        d=content_diff(a,b); self.assertFalse(d['same_joined_text']); self.assertIn({'text':'Language','count':1},d['missing']); self.assertIn({'text':'Exact text.','count':1},d['missing'])
    def test_pixel_dimensions_and_local_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); Image.new('RGB',(512,512),'white').save(p/'a.png'); b=Image.new('RGB',(512,512),'white'); b.paste('black',(256,0,512,256)); b.save(p/'b.png'); Image.new('RGB',(512,600),'white').save(p/'c.png')
            d=visual_pair(p/'a.png',p/'b.png',p/'diff'); self.assertEqual(d['changed_pct'],25); self.assertEqual(d['worst_tiles'][0]['changed_pct'],100)
            d=visual_pair(p/'a.png',p/'c.png',p/'diff2'); self.assertFalse(d['comparable']); self.assertTrue((p/'diff2'/'side-by-side.png').exists()); self.assertNotIn('mae',d)
    def test_output_does_not_reuse_stale_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/'old.png').touch()
            with self.assertRaises(ValueError): new_dir(p)
    def test_missing_view_is_not_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); r=p/'r'; c=p/'c'; o=p/'o'; o.mkdir()
            base={'schema':2,'url':'https://source.test/','settings':{},'browser_version':'x','expected_views':[{'name':'desktop','viewport':[1000,800]}],'views':[],'status':'blocked'}
            dump(r/'run.json',base); dump(c/'run.json',{**base,'url':'https://replica.test/'})
            self.assertEqual(compare_runs(r,c,o)['status'],'blocked')
    def test_parser_fallback(self):
        p=Parser('https://example.test/page'); p.feed('<h1>Exact!</h1><script>ignore</script><img src="/a.png" srcset="/b.png 2x, /c.png 3x"><link rel="stylesheet" href="/theme.css"><a href="https://github.com/example/repo">Source</a><style>p{background:url(/bg.png)}</style>')
        self.assertIn(('srcset','https://example.test/b.png'),p.assets); self.assertIn('Exact!',p.text); self.assertNotIn('ignore',p.text); self.assertIn('/bg.png',list(css_urls(' '.join(p.styles))))
    def test_source_probe_local_http(self):
        import subprocess, threading, json
        from http.server import HTTPServer, BaseHTTPRequestHandler
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                files={'/':('text/html',b'<h1>Exact headline</h1><link rel="stylesheet" href="/site.css"><img src="/icon.svg">'),'/site.css':('text/css',b'body{background-image:url(/icon.svg)}'),'/icon.svg':('image/svg+xml',b'<svg xmlns="http://www.w3.org/2000/svg"/>')}
                if self.path not in files: self.send_error(404); return
                mime,data=files[self.path]; self.send_response(200); self.send_header('Content-Type',mime); self.end_headers(); self.wfile.write(data)
            def log_message(self,*args): pass
        try: server=HTTPServer(('127.0.0.1',0),Handler)
        except OSError as e: self.skipTest(str(e))
        thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                cmd=[sys.executable,str(Path(__file__).with_name('source_probe.py')),f'http://127.0.0.1:{server.server_port}/',tmp,'--collect']
                result=subprocess.run(cmd,capture_output=True,text=True,timeout=20); self.assertEqual(result.returncode,0,result.stderr)
                report=json.loads((Path(tmp)/'source-report.json').read_text()); self.assertEqual(report['status'],'source_only'); self.assertFalse(report['visual_verified']); self.assertEqual(len(report['files']),2)
        finally: server.shutdown();server.server_close();thread.join(timeout=3)

    def test_viewport_validation(self):
        self.assertEqual(parse_views(['wide:1440x900']),[('wide',1440,900)])
        for invalid in ['../bad:800x600','replica:800x600','wide:10x20']:
            with self.assertRaises(ValueError): parse_views([invalid])

@unittest.skipUnless(os.environ.get('RUN_BROWSER_TESTS')=='1','set RUN_BROWSER_TESTS=1 for real Chromium rendering of synthetic fixtures')
class BrowserRegression(unittest.TestCase):
    def test_keyboard_interaction_detects_missing_escape(self):
        from playwright.sync_api import sync_playwright
        from exercise import run_steps
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            b=pw.chromium.launch(headless=True,**({'executable_path':os.environ['CHROMIUM_PATH']} if os.environ.get('CHROMIUM_PATH') else {}));p=b.new_page();root=Path(tmp)
            p.set_content("""<button id="menu" aria-expanded="false" onclick="this.setAttribute('aria-expanded','true');document.querySelector('#panel').hidden=false">Menu</button><div id="panel" hidden>Links</div>""")
            steps=[{'action':'click','selector':'#menu'},{'action':'expect_visible','selector':'#panel'},{'action':'press','key':'Escape'},{'action':'expect_hidden','selector':'#panel'}]
            self.assertEqual(run_steps(p,steps,root)[-1]['status'],'failed')
            p.evaluate("document.addEventListener('keydown',e=>{if(e.key==='Escape'){document.querySelector('#panel').hidden=true;document.querySelector('#menu').setAttribute('aria-expanded','false')}})")
            self.assertTrue(all(x['status']=='passed' for x in run_steps(p,steps,root)));b.close()

    def test_capture_compare_and_section_diffs(self):
        from playwright.sync_api import sync_playwright
        import base64, io
        def uri(color):
            b=io.BytesIO();Image.new('RGB',(60,40),color).save(b,format='PNG');return 'data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()
        def markup(modified=False):
            src=uri('blue' if modified else 'red'); text='Similar words' if modified else 'Exact words!'
            return f'''<!doctype html><style>body{{margin:0;font-family:sans-serif}}section{{height:460px;padding:20px;box-sizing:border-box}}.logo::before{{content:"";display:inline-block;width:60px;height:40px;background-image:url("{src}")}}p{{font-size:{'20' if modified else '16'}px}} </style><section><h1>Hero</h1><p>{text}</p><img src="{src}" width="60" height="40"><span class="logo"></span><svg width="40" height="40"><circle cx="20" cy="20" r="12" fill="green"/></svg><select><option>English</option><option>Português</option></select></section><section><h2>Features</h2><p>Details</p></section>'''
        with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
            base=Path(tmp); browser=pw.chromium.launch(headless=True,**({'executable_path':os.environ['CHROMIUM_PATH']} if os.environ.get('CHROMIUM_PATH') else {})); settings={'scale':1,'locale':'en-US'}
            for name,changed in [('original',False),('copy',True),('identical',False)]:
                root=base/name;root.mkdir();store=AssetStore(root);page=browser.new_page(viewport={'width':800,'height':600},device_scale_factor=1);page.set_content(markup(changed)); row=capture_page(page,root,store,'desktop');row.update(status='captured',viewport=[800,600]);store.write();dump(root/'run.json',{'schema':2,'url':'https://'+name+'.test/','settings':settings,'browser_version':browser.version,'status':'captured','views':[row]});page.close()
            browser.close()
            inv=load(base/'original/desktop/inventory.json');self.assertTrue(any(a['sha256'] and a['kind']=='img' for a in inv['assets']));self.assertTrue(any(a['sha256'] and a['kind']=='backgroundImage::before' for a in inv['assets']));self.assertEqual(len(inv['inline_svgs']),1)
            self.assertIn('Exact words!',[b['text'] for b in inv['text_blocks']]);self.assertTrue(any('Português' in c.get('options',[]) for c in inv['controls']))
            out=base/'diff';out.mkdir(); report=compare_runs(base/'original',base/'copy',out); self.assertEqual(report['status'],'review_required'); view=report['views'][0]; self.assertIn({'text':'Exact words!','count':1},view['content']['missing']); self.assertGreater(len(view['assets']['unmatched_original_bytes']),0); self.assertTrue(view['sections']);self.assertTrue((out/'desktop/fold/heatmap.png').exists())
            out=base/'same';out.mkdir(); report=compare_runs(base/'original',base/'identical',out);self.assertEqual(report['status'],'compared_no_flagged_difference',report)

if __name__=='__main__': unittest.main(verbosity=2)
