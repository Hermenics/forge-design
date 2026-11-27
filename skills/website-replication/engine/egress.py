"""Local HTTP CONNECT/forward proxy with DNS pinning and bounded I/O.
Defense in depth only; run browser in a separately enforced network sandbox.
No TLS interception, no credentials, no request-body forwarding.
"""
from __future__ import annotations
import http.server, socket, socketserver, select, threading, time, ipaddress
from urllib.parse import urlsplit
from contextlib import contextmanager

MAX_CONNECTION_BYTES=64*1024**2; MAX_RUN_BYTES=256*1024**2

def endpoints(host,port,local=None,replica=False,resolver=socket.getaddrinfo):
    if not host or not 1<=port<=65535:raise ValueError('Invalid destination')
    local_match=local and (host,port)==(local[1],local[2]) and host in ('localhost','127.0.0.1','::1')
    if replica and not local_match:raise ValueError('Replica external egress forbidden')
    if not local_match and port not in (80,443):raise ValueError('Nonstandard external port blocked')
    if not local_match and (host.lower().rstrip('.') in ('localhost','localhost.localdomain') or host.endswith('.local')):raise ValueError('Local hostname blocked')
    rows=resolver(host,port,type=socket.SOCK_STREAM);ips=list(dict.fromkeys(x[4][0] for x in rows));
    if not ips:raise ValueError('No DNS answer')
    for raw in ips:
        ip=ipaddress.ip_address(raw.split('%')[0]);
        if local_match:
            if not ip.is_loopback:raise ValueError('Nonloopback answer for local preview')
        elif not ip.is_global or ip.is_multicast:raise ValueError('Nonpublic DNS answer')
    return sorted(ips,key=lambda x:':' in x)

class ProxyServer(socketserver.ThreadingMixIn,http.server.HTTPServer):
    daemon_threads=True;allow_reuse_address=False
    def __init__(self,local,replica):
        self.local=local;self.replica=replica;self.failures=[];self.total=0;self.lock=threading.Lock();self.active=threading.BoundedSemaphore(24)
        super().__init__(('127.0.0.1',0),Handler)
    def charge(self,n):
        with self.lock:
            self.total+=n
            if self.total>MAX_RUN_BYTES:raise ValueError('Proxy run byte budget')
    def record(self,msg):
        with self.lock:
            if len(self.failures)<3000:self.failures.append(str(msg)[:300])

class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*args):pass
    def setup(self):super().setup();self.connection.settimeout(10)
    def connect_upstream(self,host,port):
        errors=[]
        for ip in endpoints(host,port,self.server.local,self.server.replica):
            try:
                # A numeric IP is used, never resolve host again after policy validation.
                addr=ipaddress.ip_address(ip.split('%')[0]);s=socket.socket(socket.AF_INET6 if addr.version==6 else socket.AF_INET,socket.SOCK_STREAM);s.settimeout(10)
                try:s.connect((ip,port));return s
                except OSError:s.close();raise
            except OSError as e:errors.append(str(e))
        raise OSError('All approved endpoints failed: '+'; '.join(errors))
    def run_proxy(self,tunnel):
        self.close_connection=True
        if not self.server.active.acquire(blocking=False):self.send_error(503,'Proxy concurrency cap');return
        sent=False;up=None
        try:
            if tunnel:
                u=urlsplit('//'+self.path);host=u.hostname;port=u.port
                if u.username or u.password or u.path or not port:raise ValueError('Invalid CONNECT authority')
                up=self.connect_upstream(host,port);self.send_response(200,'Connection established');self.end_headers();sent=True
            else:
                u=urlsplit(self.path)
                if u.scheme!='http' or u.username or u.password or not u.hostname:raise ValueError('Expected absolute HTTP URL')
                if self.headers.get('Content-Length','0')!='0' or self.headers.get('Transfer-Encoding'):raise ValueError('Request bodies blocked')
                up=self.connect_upstream(u.hostname,u.port or 80);path=(u.path or '/')+('?' +u.query if u.query else '');host=u.netloc
                deny={'host','connection','proxy-connection','proxy-authorization','keep-alive','te','trailer','transfer-encoding','upgrade','authorization','cookie'}|{x.strip().lower() for x in self.headers.get('Connection','').split(',')}
                lines=[f'{self.command} {path} HTTP/1.1',f'Host: {host}','Connection: close']+[f'{k}: {v}' for k,v in self.headers.items() if k.lower() not in deny];up.sendall(('\r\n'.join(lines)+'\r\n\r\n').encode('latin-1'));sent=True
            count=0;last=time.monotonic();start=last;sockets=[up,self.connection] if tunnel else [up]
            while time.monotonic()-start<180 and time.monotonic()-last<20:
                ready,_,_=select.select(sockets,[],[],1)
                for src in ready:
                    data=src.recv(65536)
                    if not data:return
                    count+=len(data);self.server.charge(len(data))
                    if count>MAX_CONNECTION_BYTES:raise ValueError('Connection byte cap')
                    dest=self.connection if src is up else up;dest.sendall(data);last=time.monotonic()
        except Exception as e:
            self.server.record(f'{self.command} {self.path[:180]}: {e}')
            if not sent:
                try:self.send_error(403,'Egress rejected')
                except OSError:pass
        finally:
            if up:up.close()
            self.server.active.release()
    def do_CONNECT(self):self.run_proxy(True)
    def do_GET(self):self.run_proxy(False)
    def do_HEAD(self):self.run_proxy(False)
    def do_POST(self):self.send_error(405,'Writes blocked')
    do_PUT=do_POST;do_DELETE=do_POST;do_PATCH=do_POST;do_OPTIONS=do_POST

@contextmanager
def egress(local=None,replica=False):
    s=ProxyServer(local,replica);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
    try:yield s
    finally:s.shutdown();s.server_close();t.join(timeout=2)
