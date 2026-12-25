import os,sys,tempfile,unittest,hashlib,json,threading,http.server,urllib.request,socket
from pathlib import Path
from unittest.mock import patch
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'engine'))
import core
from core import safe_http,origin,spec_validate,Assets,css_urls,write,read,seal,integrity,fresh,inside,sha,fixture_path,loopback_origin,require_os_isolation,browser_session,capture
from egress import endpoints,egress,connect_authority
from importer import clean_svg,Importer,import_run
from chromium_capture import capture_flags
from verify import Check,compare_motion,DEFAULT,transform_delta,verify

class SecurityTests(unittest.TestCase):
    def test_capture_browser_combines_feature_disables_with_existing_flags(self):
        active = capture_flags(['--headless', '--disable-features=One,Two', '--disable-features=Two,Three'])
        self.assertEqual(active, ['--headless',
                                 '--disable-features=One,Two,Three,AimEnabled,AutofillServerCommunication'])

    def test_blocked_browser_evidence_keeps_only_the_origin(self):
        self.assertEqual(core._blocked_origin('wss://example.test:443/a/private?key=fixture#fragment'),
                         'wss://example.test:443')
        self.assertEqual(core._blocked_origin('http://person:fixture@[::1]:4173/local'),
                         'http://[::1]:4173')
        self.assertEqual(core._blocked_origin('http://example.test:bogus/a'), '<invalid-target>')

    def test_local_private_and_credentials(self):
        for u in ('http://127.0.0.1:9/','http://169.254.169.254/','http://192.168.1.1/','http://[::1]/','http://user:pass@example.com/','file:///etc/passwd','http://2130706433/'):
            self.assertFalse(safe_http(u),u)
        local=('http','127.0.0.1',9000)
        self.assertTrue(safe_http('http://127.0.0.1:9000',local))
        self.assertFalse(safe_http('http://127.0.0.1:9001',local))
        self.assertTrue(safe_http('http://8.8.8.8/',resolve=False))
        self.assertFalse(safe_http('http://8.8.8.8/',('http','8.8.8.8',80),resolve=False))
    def test_proxy_all_dns_answers_and_ports(self):
        def fake(*args,**kw):return [(2,1,6,'',('8.8.8.8',443)),(2,1,6,'',('127.0.0.1',443))]
        with self.assertRaises(ValueError):endpoints('mixed.example',443,resolver=fake)
        with self.assertRaises(ValueError):endpoints('example.com',22,resolver=fake)
        with self.assertRaises(ValueError):endpoints('example.com',443,replica=True,resolver=fake)
    def test_ipv4_mapped_ipv6_is_not_a_public_address(self):
        def mapped(*args,**kwargs):return [(socket.AF_INET6,socket.SOCK_STREAM,6,'',('::ffff:127.0.0.1',443,0,0))]
        with self.assertRaises(ValueError):endpoints('mapped.example',443,resolver=mapped)
        self.assertFalse(safe_http('http://mapped.example/',resolve=True,resolver=mapped))
    def test_allow_local_only_accepts_loopback_origin(self):
        for u in ('http://127.0.0.1:9000/','https://[::1]:9443/','http://localhost:9/'):
            self.assertEqual(loopback_origin(u),origin(u))
        for u in ('http://8.8.8.8/','http://example.com/','http://user@127.0.0.1/'):
            self.assertIsNone(loopback_origin(u),u)
        self.assertFalse(safe_http('http://8.8.8.8/',('http','8.8.8.8',80),resolve=False))
    def test_zero_port_is_not_normalized_to_the_default_port(self):
        for u in ('http://example.com:0/', 'http://127.0.0.1:0/'):
            self.assertFalse(safe_http(u,resolve=False),u)
            self.assertIsNone(loopback_origin(u),u)
    def test_connect_authority_is_strict_and_https_only(self):
        for value in ('example.com:443','[2606:4700:4700::1111]:443'):
            host,port=connect_authority(value);self.assertEqual(port,443);self.assertTrue(host)
        for value in ('example.com:80','example.com:444','example.com','user@example.com:443','example.com:443/path','example.com:443?x','[::1]:443','example.com:443\\r\\nHost: evil'):
            with self.subTest(value=value),self.assertRaises(ValueError):connect_authority(value)
    def test_fixture_paths_are_repository_confined(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve();engine=root/'engine';engine.mkdir();fixtures=root/'tests'/'fixtures';fixtures.mkdir(parents=True)
            good=fixtures/'site.html';good.write_text('<!doctype html><title>fixture</title>')
            outside=root/'outside.html';outside.write_text('<html>no</html>')
            with patch.object(core,'HERE',engine):
                self.assertEqual(fixture_path(good),good.resolve())
                with self.assertRaises(ValueError):fixture_path(outside)
                link=fixtures/'.escape.html'
                try:
                    link.symlink_to(outside)
                    with self.assertRaises(ValueError):fixture_path(link)
                finally:link.unlink(missing_ok=True)
    def test_smoke_fixture_is_confined_and_removed_after_failure(self):
        from smoke import temporary_fixture
        with self.assertRaisesRegex(RuntimeError, 'simulated capture failure'):
            with temporary_fixture('<!doctype html><title>fixture</title>') as fixture:
                self.assertEqual(fixture_path(fixture), fixture)
                raise RuntimeError('simulated capture failure')
        self.assertFalse(fixture.exists())
    def test_capture_cli_gates_apply_to_direct_core_calls(self):
        with self.assertRaisesRegex(ValueError,'BLOCKED: live capture must be started by the verified Forge sandbox supervisor'):
            require_os_isolation()
        with self.assertRaisesRegex(ValueError,'BLOCKED: fixture capture must be started by the verified Forge no-egress supervisor'):
            require_os_isolation(fixture=True)
        args=type('Args',(),{'authorized':True,'url':'https://fixture.invalid/','fixture':str(Path(__file__).parent/'fixtures'/'site.html'),'allow_local':False})()
        with self.assertRaisesRegex(ValueError,'BLOCKED: fixture capture must be started by the verified Forge no-egress supervisor'):
            capture(args)
        with self.assertRaisesRegex(ValueError,'BLOCKED: fixture capture must be started by the verified Forge no-egress supervisor'):
            with browser_session(args.url,args.fixture,[1,1],None,True,False,True,'source',None,'desktop'):
                self.fail('Capture must not launch without OS-level isolation')
    def test_proxy_rejects_framing_ambiguity_bodies_and_methods(self):
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):self.send_response(200);self.end_headers();self.wfile.write(b'fixture')
            def log_message(self,*a):pass
        s=http.server.ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=s.serve_forever,daemon=True).start()
        try:
            with egress(('http','127.0.0.1',s.server_port),True) as p:
                def request(method='GET',extra='',body=b''):
                    raw=f'{method} http://127.0.0.1:{s.server_port}/ HTTP/1.1\r\nHost: 127.0.0.1:{s.server_port}\r\n{extra}Connection: close\r\n\r\n'.encode()+body
                    with socket.create_connection(('127.0.0.1',p.server_port),timeout=3) as q:
                        q.sendall(raw);q.settimeout(3);out=bytearray()
                        while True:
                            block=q.recv(4096)
                            if not block:return bytes(out)
                            out.extend(block)
                self.assertIn(b'fixture',request())
                for extra,body in (('Content-Length: 1\r\n',b'x'),('Content-Length: 0\r\nContent-Length: 0\r\n',b''),('Transfer-Encoding: chunked\r\n',b'0\r\n\r\n'),('Host: evil\r\n',b'')):
                    response=request(extra=extra,body=body)
                    self.assertTrue(response.startswith((b'HTTP/1.0 400',b'HTTP/1.1 400')) or b'403' in response)
                self.assertIn(b'405',request('TRACE'))
        finally:s.shutdown();s.server_close()
    def test_proxy_local_forward_and_reject(self):
        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):self.send_response(200);self.end_headers();self.wfile.write(b'fixture')
            def log_message(self,*a):pass
        s=http.server.ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=s.serve_forever,daemon=True).start()
        try:
            with egress(('http','127.0.0.1',s.server_port),True) as p:
                def get(path):
                    with socket.create_connection(('127.0.0.1',p.server_port),timeout=3) as q:
                        q.sendall(f'GET {path} HTTP/1.1\r\nHost: 127.0.0.1:{s.server_port}\r\nConnection: close\r\n\r\n'.encode());out=b''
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
    def test_original_empty_data_placeholder_is_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            Assets(root).save()
            importer = Importer(root, root, 'desktop', True)
            self.assertEqual(importer.asset('data:,', 'https://example.test/'), 'data:,')
            self.assertEqual(importer.missing, [])
            self.assertEqual(importer.exported, {})
            self.assertIsNone(importer.asset('data:text/html,invalid', 'https://example.test/'))
            self.assertEqual(len(importer.missing), 1)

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
    def test_motion_uses_transform_even_when_rectangles_and_pixels_match(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for time_ms in (0, 250):
                Image.new('RGB', (100, 100), 'white').save(root / f'{time_ms}.png')

            def frames(rotation):
                return [
                    {'ms': time_ms, 'window': [time_ms, time_ms + 5], 'file': f'{time_ms}.png',
                     'tracks': {'dot': {'rect': [20, 0, 10, 10], 'opacity': 1, 'transform': transform}}}
                    for time_ms, transform in [(0, 'none'), (250, rotation)]
                ]

            clockwise = 'matrix(0.866025, 0.5, -0.5, 0.866025, 0, 0)'
            counterclockwise = 'matrix(0.866025, -0.5, 0.5, 0.866025, 0, 0)'
            checks = Check()
            compare_motion(checks, 'motion', frames(clockwise), frames(counterclockwise),
                           root, root, root / 'diff', DEFAULT)
            statuses = {row['check']: row['status'] for row in checks.rows}
            self.assertEqual(statuses['motion/250/pixels'], 'passed')
            self.assertEqual(statuses['motion/250/tracks'], 'failed')
            self.assertEqual(statuses['motion/movement'], 'passed')

            identity = 'matrix(1, 0, 0, 1, 0, 0)'
            checks = Check()
            compare_motion(checks, 'static', frames(identity), frames(identity),
                           root, root, root / 'static', DEFAULT)
            statuses = {row['check']: row['status'] for row in checks.rows}
            self.assertEqual(statuses['static/250/tracks'], 'passed')
            self.assertEqual(statuses['static/movement'], 'failed')

    def test_equivalent_transform_representations_have_zero_delta(self):
        matrix = 'matrix(1, 0, 0, 1, 0, 0)'
        matrix3d = 'matrix3d(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)'
        self.assertEqual(transform_delta('none', matrix), (0, 0, 0))
        self.assertEqual(transform_delta(matrix, matrix3d), (0, 0, 0))
        with self.assertRaisesRegex(ValueError, 'Non-finite'):
            transform_delta('none', 'matrix(nan, 0, 0, 1, 0, 0)')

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
