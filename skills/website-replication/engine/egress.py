"""Local HTTP CONNECT/forward proxy with DNS pinning and bounded I/O.
Defense in depth only; run browser in a separately enforced network sandbox.
No TLS interception, no credentials, no request-body forwarding.
"""
from __future__ import annotations
import http.server, json, os, socket, socketserver, select, stat, threading, time, ipaddress
from urllib.parse import urlsplit
from contextlib import contextmanager
import re

MAX_CONNECTION_BYTES=64*1024**2; MAX_RUN_BYTES=256*1024**2
SPECIAL_USE = tuple(ipaddress.ip_network(value) for value in ('192.0.0.0/24','192.88.99.0/24'))
DEFAULT_PORTS = {'http': 80, 'https': 443}
MAX_SOURCE_ORIGINS = 64
BROKER_ALLOWED = b'\x00'
BROKER_DENIED = b'\x01'

def _checked_ip(raw):
    if not isinstance(raw,str) or '%' in raw:raise ValueError('IPv6 zone identifiers are blocked')
    ip=ipaddress.ip_address(raw)
    if isinstance(ip,ipaddress.IPv6Address) and ip.ipv4_mapped:ip=ip.ipv4_mapped
    return ip

def public_ip(ip):
    if isinstance(ip,ipaddress.IPv6Address):
        if ip.scope_id:return False
        if ip.ipv4_mapped:ip=ip.ipv4_mapped
    return (ip.is_global and not (ip.is_private or ip.is_reserved or ip.is_loopback or ip.is_link_local
            or ip.is_multicast or ip.is_unspecified) and not any(ip in network for network in SPECIAL_USE))

def source_origin(url, *, origin_only=False):
    """Normalize an exact HTTP(S) origin, without DNS or suffix matching."""
    if any(ord(char) <= 32 or ord(char) == 127 for char in url) or '\\' in url:
        raise ValueError('Invalid character in source URL')
    parsed = urlsplit(url)
    scheme, host = parsed.scheme, parsed.hostname
    if scheme not in DEFAULT_PORTS or not host or '@' in parsed.netloc or '%' in host:
        raise ValueError('Expected an HTTP(S) source URL without credentials or IPv6 zones')
    if origin_only and (parsed.path not in ('', '/') or '?' in url or '#' in url):
        raise ValueError('Additional origins cannot contain paths, queries or fragments')
    if parsed.netloc.endswith(':'):
        raise ValueError('Empty source port')
    port = parsed.port if parsed.port is not None else DEFAULT_PORTS[scheme]
    if port != DEFAULT_PORTS[scheme]:
        raise ValueError('Source origins require the default HTTP or HTTPS port')
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        labels = host.split('.')
        if (len(host) > 253 or len(labels) < 2 or labels[-1].isdigit()
                or any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label) for label in labels)
                or host == 'localhost.localdomain' or host.endswith('.local')):
            raise ValueError('Source host must be a public IP or a fully qualified ASCII hostname')
    else:
        if not public_ip(ip):
            raise ValueError('Nonpublic source origin')
        host = ip.compressed
    authority = f'[{host}]' if ':' in host else host
    return f'{scheme}://{authority}'

def source_scope(url, additional=()):
    if len(additional) >= MAX_SOURCE_ORIGINS:
        raise ValueError(f'At most {MAX_SOURCE_ORIGINS} source origins are supported')
    return tuple(dict.fromkeys((source_origin(url), *(source_origin(item, origin_only=True) for item in additional))))

def endpoints(host,port,local=None,replica=False,resolver=socket.getaddrinfo):
    if not host or not 1<=port<=65535:raise ValueError('Invalid destination')
    if '%' in host:raise ValueError('IPv6 zone identifiers are blocked')
    try:host_ip=_checked_ip(host) if '%' not in host else None
    except ValueError:host_ip=None
    local_host=host.lower().rstrip('.')=='localhost' or bool(host_ip and host_ip.is_loopback)
    local_match=bool(local and (host,port)==(local[1],local[2]) and local_host)
    if replica and not local_match:raise ValueError('Replica external egress forbidden')
    if not local_match and port not in (80,443):raise ValueError('Nonstandard external port blocked')
    normalized=host.lower().rstrip('.')
    if not local_match and (normalized in ('localhost','localhost.localdomain') or normalized.endswith('.local')):raise ValueError('Local hostname blocked')
    rows=resolver(host,port,type=socket.SOCK_STREAM);ips=set()
    for row in rows:
        ip=_checked_ip(row[4][0])
        if local_match:
            if not ip.is_loopback:raise ValueError('Nonloopback answer for local preview')
        elif not public_ip(ip):raise ValueError('Nonpublic DNS answer')
        ips.add(ip.compressed)
    if not ips:raise ValueError('No DNS answer')
    return sorted(ips,key=lambda x:':' in x)

def connect_numeric(addresses, port):
    for address in addresses:
        ip = ipaddress.ip_address(address)
        try:
            stream = socket.socket(socket.AF_INET6 if ip.version == 6 else socket.AF_INET, socket.SOCK_STREAM)
        except OSError:
            continue
        try:
            stream.settimeout(10)
            stream.connect((ip.compressed, port))
            return stream
        except OSError:
            stream.close()
    raise OSError('All approved endpoints failed')

def broker_connect(path, origin):
    stream = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        stream.settimeout(10)
        stream.connect(path)
        stream.sendall(origin.encode('ascii') + b'\n')
        if stream.recv(1) != BROKER_ALLOWED:
            raise OSError('Source egress broker denied the connection')
        return stream
    except BaseException:
        stream.close()
        raise

def connect_authority(value):
    if not isinstance(value,str) or not value or any(ord(ch)<33 or ord(ch)>126 for ch in value):raise ValueError('Invalid CONNECT authority')
    if value.startswith('['):
        match=re.fullmatch(r'\[([0-9A-Fa-f:.]+)\]:(\d{1,5})',value)
        if not match:raise ValueError('Invalid CONNECT authority')
        host,port_text=match.groups()
        ip=_checked_ip(host)
        if ip.version!=6 or not public_ip(ip):raise ValueError('Nonpublic CONNECT target')
    else:
        match=re.fullmatch(r'([A-Za-z0-9.-]+):(\d{1,5})',value)
        if not match:raise ValueError('Invalid CONNECT authority')
        host,port_text=match.groups()
        if not host or host.startswith('.') or host.endswith('.') or '..' in host:raise ValueError('Invalid CONNECT hostname')
        if len(host)>253 or any(not label or len(label)>63 or label.startswith('-') or label.endswith('-') for label in host.split('.')):raise ValueError('Invalid CONNECT hostname')
    port=int(port_text)
    if port!=443:raise ValueError('CONNECT is restricted to HTTPS port 443')
    return host,port

class _StrictHTTPServer(http.server.HTTPServer):
    def handle_error(self, request, client_address):pass

class _StrictHandler(http.server.BaseHTTPRequestHandler):
    def parse_request(self):
        if not super().parse_request():return False
        if self.command=='CONNECT':
            if len(self.headers.get_all('Host',[]))>1:
                self.send_error(400,'Ambiguous Host header')
                return False
            lengths=self.headers.get_all('Content-Length',[])
            if len(lengths)>1 or (lengths and (not re.fullmatch(r'\d+',lengths[0]) or int(lengths[0])!=0)):
                self.send_error(400,'CONNECT request bodies are blocked')
                return False
            if self.headers.get_all('Transfer-Encoding') or self.headers.get('Expect') is not None:
                self.send_error(400,'CONNECT request framing is blocked')
                return False
            return True
        if len(self.headers.get_all('Host',[]))!=1: self.send_error(400,'Exactly one Host header required');return False
        if len(self.headers.get_all('Content-Length',[]))>1:self.send_error(400,'Ambiguous Content-Length');return False
        transfer=self.headers.get_all('Transfer-Encoding',[])
        if transfer:self.send_error(400,'Transfer-Encoding blocked');return False
        content_length=self.headers.get('Content-Length','0')
        if not re.fullmatch(r'\d+',content_length):self.send_error(400,'Invalid Content-Length');return False
        self._content_length=int(content_length)
        if self._content_length!=0:self.send_error(403,'Request bodies blocked');return False
        return True
    def handle_expect_100(self):
        self.send_error(417,'Expect is not supported')
        return False
    def do_TRACE(self):self.send_error(405,'Method blocked')
    def do_OPTIONS(self):self.send_error(405,'Method blocked')
    def do_POST(self):self.send_error(405,'Writes blocked')
    do_PUT=do_POST;do_DELETE=do_POST;do_PATCH=do_POST
    do_PROPFIND=do_POST;do_PROPPATCH=do_POST;do_MKCOL=do_POST;do_COPY=do_POST;do_MOVE=do_POST;do_LOCK=do_POST;do_UNLOCK=do_POST

class ProxyServer(socketserver.ThreadingMixIn,_StrictHTTPServer):
    daemon_threads=True;allow_reuse_address=False;request_queue_size=32
    def __init__(self,local,replica,unix_path=None,preview_socket=None,audit_path=None,*,allowed_origins=None,
                 broker_socket=None):
        if unix_path and not replica and not allowed_origins:
            raise ValueError('Source proxy requires an explicit origin scope')
        if unix_path and not replica and not broker_socket:
            raise ValueError('Source proxy requires an independent egress broker')
        self.allowed_origins = frozenset(allowed_origins) if allowed_origins is not None else None
        self.broker_socket = broker_socket
        self.local=local;self.replica=replica;self.preview_socket=preview_socket;self.audit_path=audit_path
        self.failures=[];self.total=0;self.lock=threading.Lock();self.active=threading.BoundedSemaphore(24)
        self.unix_path=bool(unix_path)
        if unix_path:
            if os.path.lexists(unix_path):raise FileExistsError(unix_path)
            self.address_family=socket.AF_UNIX;address=unix_path;old=os.umask(0o177)
            try:super().__init__(address,Handler)
            finally:os.umask(old)
            os.chmod(unix_path,0o600)
        else:super().__init__(('127.0.0.1',0),Handler)
    def charge(self,n):
        with self.lock:
            self.total+=n
            if self.total>MAX_RUN_BYTES:raise ValueError('Proxy run byte budget')
    def record(self,msg):
        with self.lock:
            if len(self.failures)<3000:
                row=str(msg)[:300];self.failures.append(row)
                if self.audit_path:
                    try:
                        flags=os.O_WRONLY|os.O_CREAT|os.O_APPEND|getattr(os,'O_NOFOLLOW',0)
                        fd=os.open(self.audit_path,flags,0o600)
                        info=os.fstat(fd)
                        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size>1024**2:
                            os.close(fd);return
                        with os.fdopen(fd,'a',encoding='utf-8') as stream:stream.write(json.dumps({'blocked':row})+'\n')
                    except OSError:pass

class Handler(_StrictHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*args):pass
    def setup(self):super().setup();self.connection.settimeout(10)
    def check_source_scope(self, url):
        allowed = self.server.allowed_origins
        if allowed is not None:
            origin = source_origin(url)
            if origin not in allowed:
                raise ValueError('Destination is outside the reviewed source origin scope')
            return origin
        return None
    def connect_upstream(self,host,port,*,origin=None):
        local = self.server.local
        local_match = bool(local and (host.lower().rstrip('.'),port)==(local[1].lower().rstrip('.'),local[2]))
        if self.server.replica and self.server.unix_path:
            if not local_match or not self.server.preview_socket:
                raise ValueError('Replica request is outside the exact preview relay origin')
            up=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM);up.settimeout(10)
            try:up.connect(self.server.preview_socket);return up
            except OSError:up.close();raise
        if self.server.unix_path:
            return broker_connect(self.server.broker_socket, origin)
        return connect_numeric(endpoints(host,port,local,self.server.replica),port)
    def audit_target(self):
        if self.command=='CONNECT':
            match=re.fullmatch(r'(?:\[([0-9A-Fa-f:.]+)\]|([A-Za-z0-9.-]+)):(\d{1,5})',self.path)
            if not match:return '<invalid-target>'
            ipv6,hostname,port=match.groups()
            return (f'[{ipv6}]' if ipv6 else hostname.lower())+':'+port
        try:
            parsed=urlsplit(self.path)
            if not parsed.scheme or not parsed.hostname:return '<invalid-target>'
            host=f'[{parsed.hostname}]' if ':' in parsed.hostname else parsed.hostname
            port=parsed.port
            authority=host+(f':{port}' if port is not None else '')
            return parsed._replace(netloc=authority,path='',query='',fragment='').geturl()[:180]
        except ValueError:
            return '<invalid-target>'
    def run_proxy(self,tunnel):
        self.close_connection=True
        if not self.server.active.acquire(blocking=False):self.send_error(503,'Proxy concurrency cap');return
        sent=False;up=None
        try:
            if tunnel:
                if self.server.replica:raise ValueError('HTTPS CONNECT is not available for local preview capture')
                if any(self.headers.get(name) is not None for name in ('Authorization','Cookie','Proxy-Authorization')):raise ValueError('Credentials are forbidden')
                host,port=connect_authority(self.path)
                expected=f'[{host}]:{port}' if ':' in host else f'{host}:{port}'
                supplied=self.headers.get('Host')
                if supplied is not None and supplied.casefold()!=expected.casefold():raise ValueError('CONNECT Host does not match authority')
                origin=self.check_source_scope(f'https://{expected}')
                up=self.connect_upstream(host,port,origin=origin);self.send_response(200,'Connection established');self.end_headers();sent=True
            else:
                if self.command not in ('GET','HEAD'):raise ValueError('Method blocked')
                u=urlsplit(self.path)
                if u.scheme!='http' or u.username or u.password or not u.hostname or u.fragment:raise ValueError('Expected absolute HTTP URL')
                port=u.port if u.port is not None else 80
                if not 1<=port<=65535:raise ValueError('Invalid destination port')
                if self.headers.get('Content-Length','0')!='0' or self.headers.get('Transfer-Encoding'):raise ValueError('Request bodies blocked')
                if any(self.headers.get(name) is not None for name in ('Authorization','Cookie','Proxy-Authorization')):raise ValueError('Credentials are forbidden')
                if self.headers.get('Host','').casefold()!=u.netloc.casefold():raise ValueError('Host does not match absolute request target')
                try:
                    local_host=u.hostname.lower().rstrip('.')=='localhost' or _checked_ip(u.hostname).is_loopback
                except ValueError:
                    local_host=u.hostname.lower().rstrip('.') in ('localhost.localdomain',) or u.hostname.lower().endswith('.local')
                target_local=bool(self.server.local and (u.scheme,u.hostname.lower().rstrip('.'),port)==(self.server.local[0],self.server.local[1].lower().rstrip('.'),self.server.local[2]) and local_host)
                if local_host and not target_local:raise ValueError('Local hostname blocked')
                origin=self.check_source_scope(self.path)
                up=self.connect_upstream(u.hostname,port,origin=origin);path=(u.path or '/')+('?' +u.query if u.query else '');host=u.netloc
                deny={'host','connection','proxy-connection','proxy-authorization','keep-alive','te','trailer','transfer-encoding','upgrade','authorization','cookie','referer'}|{x.strip().lower() for x in self.headers.get('Connection','').split(',')}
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
            target=self.audit_target()
            self.server.record(f'{self.command} {target}: {e}')
            if not sent:
                try:self.send_error(403,'Egress rejected')
                except OSError:pass
        finally:
            if up:up.close()
            self.server.active.release()
    def do_CONNECT(self):self.run_proxy(True)
    def do_GET(self):self.run_proxy(False)
    def do_HEAD(self):self.run_proxy(False)

@contextmanager
def egress(local=None,replica=False,unix_path=None,preview_socket=None,audit_path=None,*,allowed_origins=None):
    s=ProxyServer(local,replica,unix_path,preview_socket,audit_path,allowed_origins=allowed_origins);t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
    try:yield s
    finally:s.shutdown();s.server_close();t.join(timeout=2)
