import os,sys,tempfile,unittest,hashlib,json,threading,http.server,urllib.request,socket
from pathlib import Path
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
from core import safe_http,origin,spec_validate,Assets,css_urls,write,read,seal,integrity,fresh,inside,sha
from egress import endpoints,egress
from importer import clean_svg,Importer,import_run
from verify import Check,compare_motion,DEFAULT,verify

class SecurityTests(unittest.TestCase):
    def test_local_private_and_credentials(self):
        for u in ('http://127.0.0.1:9/','http://169.254.169.254/','http://192.168.1.1/','http://[::1]/','http://user:pass@example.com/','file:///etc/passwd','http://2130706433/'):
            self.assertFalse(safe_http(u),u)
        self.assertTrue(safe_http('http://127.0.0.1:9000',('http','127.0.0.1',9000)))
        self.assertFalse(safe_http('http://127.0.0.1:9001',('http','127.0.0.1',9000)))
    def test_proxy_all_dns_answers_and_ports(self):
        def fake(*args,**kw):return [(2,1,6,'',('8.8.8.8',443)),(2,1,6,'',('127.0.0.1',443))]
        with self.assertRaises(ValueError):endpoints('mixed.example',443,resolver=fake)
        with self.assertRaises(ValueError):endpoints('example.com',22,resolver=fake)
        with self.assertRaises(ValueError):endpoints('example.com',443,replica=True,resolver=fake)
    def test_proxy_local_forward_and_reject(self):
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):self.send_response(200);self.end_headers();self.wfile.write(b'fixture')
            def log_message(self,*a):pass
        s=http.server.ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=s.serve_forever,daemon=True).start()
        try:
            with egress(('http','127.0.0.1',s.server_port),True) as p:
                def get(path):
                    with socket.create_connection(('127.0.0.1',p.server_port),timeout=3) as q:
                        q.sendall(f'GET {path} HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n'.encode());out=b''
                        while True:
                            d=q.recv(4096)
                            if not d:return out
                            out+=d
                self.assertIn(b'fixture',get(f'http://127.0.0.1:{s.server_port}/'))
                self.assertIn(b'403',get('http://127.0.0.1:1/'))
                self.assertTrue(p.failures)
        finally:s.shutdown();s.server_close()
    def test_svg_original_bytes_and_active_removal(self):
        good=b'<svg xmlns="http://www.w3.org/2000/svg"><style>.a {fill:red}</style><rect class="a" width="2" height="2"/></svg>'
        self.assertEqual(good,clean_svg(good));bad=b'<svg xmlns="http://www.w3.org/2000/svg" onload="x()"><script>alert(1)</script><image href="https://external.invalid/a"/><style>@import "https://external.invalid/a";</style><rect fill="red"/></svg>'
        clean=clean_svg(bad);self.assertNotIn(b'onload',clean);self.assertNotIn(b'<script',clean);self.assertNotIn(b'external.invalid',clean);self.assertIn(b'rect',clean)
    def test_integrity_and_path_traversal(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d);(r/'a').write_text('x');seal(r);self.assertTrue(integrity(r));(r/'a').write_text('y');self.assertFalse(integrity(r));
            with self.assertRaises(ValueError):inside(r,'../a')
            with self.assertRaises(ValueError):fresh(r)
    def test_invalid_interaction_specs(self):
        def spec(step):return {'cases':[{'id':'a','views':['desktop'],'steps':[step]}]}
        for step in ({'action':'click','selector':'#x','expect':{'kind':'visible','selector':'#x'}},{'action':'press','key':'Enter','expect':{'kind':'visible','selector':'#x'}},{'action':'fill','selector':'#x','expect':{'kind':'visible','selector':'#x'}}):
            with self.assertRaises(ValueError):spec_validate(spec(step))

class ImportTests(unittest.TestCase):
    def test_css_urls(self):
        self.assertEqual(list(css_urls('background: image-set("a.png" 1x,url(b.png) 2x); mask:url("#local");')),['a.png','b.png','#local'])
    def test_css_import_and_variants(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'cap';root.mkdir();assets=Assets(root);img=b'<svg xmlns="http://www.w3.org/2000/svg"><rect width="1" height="1"/></svg>';assets.add('https://example.test/img.svg',img,'image/svg+xml','mobile');assets.add('https://example.test/sub/a.css',b'.x{background:url(../img.svg)}','text/css','desktop');assets.save();out=Path(d)/'out';out.mkdir();i=Importer(root,out,'desktop',True);text=i.css('@import "sub/a.css" screen; .y{background: image-set("img.svg" 1x, url(img.svg) 2x)}','https://example.test/');self.assertIn('screen',text);self.assertIn('assets/',text);self.assertEqual(len(i.exported),1);self.assertTrue(any('background' in p.read_text() for p in out.glob('*.css')));self.assertFalse(i.missing)
    def test_asset_hash_checked(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'cap';root.mkdir();a=Assets(root);a.add('https://a.test/a.svg',b'<svg/>','image/svg+xml','desktop');a.save();r=read(root/'assets.json');h=next(iter(r['records']));(root/r['records'][h]['file']).write_bytes(b'wrong');out=Path(d)/'out';out.mkdir();i=Importer(root,out,'desktop',True)
            with self.assertRaises(ValueError):i.asset('https://a.test/a.svg','https://a.test')
    def test_import_requires_permission(self):
        with self.assertRaises(ValueError):import_run('/nonexistent','/nonexistent', 'desktop',False)

class VerifyTests(unittest.TestCase):
    def test_motion_duration_absolute(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d);a=r/'a';b=r/'b';a.mkdir();b.mkdir();frames=[];other=[]
            for ms,pos,wrong in [(0,0,0),(250,25,100),(500,50,100),(1000,100,100)]:
                for f,x in ((a,pos),(b,wrong)):
                    im=Image.new('RGB',(120,20),'white');im.paste((255,0,0),(x,0,x+10,10));im.save(f/f'{ms}.png')
                def frame(x):return {'ms':ms,'window':[ms,ms+5],'tracks':{'dot':{'rect':[x,0,10,10],'opacity':1,'transform':'none'}},'file':f'{ms}.png'}
                frames.append(frame(pos));other.append(frame(wrong))
            c=Check();compare_motion(c,'motion',frames,other,a,b,r/'diff',DEFAULT);self.assertTrue(any(x['status']=='failed' and '/250/tracks' in x['check'] for x in c.rows));self.assertTrue(any(x['status']=='failed' and '/500/pixels' in x['check'] for x in c.rows))
    def test_missing_capture_never_passes(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d);a=r/'source';b=r/'replica';a.mkdir();b.mkdir()
            for folder,side in ((a,'source'),(b,'replica')):
                m={'schema':5,'side':side,'authorization':True,'fixture':True,'strategy':'independent','spec':{'cases':[]},'spec_hash':'x','views':{'desktop':{'status':'blocked'},'mobile':{'status':'blocked'}}};write(folder/'manifest.json',m);write(folder/'assets.json',{'failures':[]});seal(folder)
            report=verify(a,b,r/'report');self.assertEqual(report['status'],'BLOCKED')

if __name__=='__main__':unittest.main()
