"""Loopback-only acceptance server and owner-only Unix transport."""
import http.client, json, os, secrets, socket, ssl, sys, threading
from pathlib import Path
from waitress import serve as listen
from werkzeug.serving import ThreadedWSGIServer

os.umask(0o077)
qa=Path(sys.argv[1]).resolve()
root=qa/'accept'
sys.path.insert(0,str(qa/'candidate'))
import auth, gateway as g, serve

class PrivateTLSServer(ThreadedWSGIServer):
    """Keep the loopback accept thread independent of TLS client progress."""

    def __init__(self, app, tls):
        self.handshakes = threading.BoundedSemaphore(8)
        # Leave the listening socket plain. Only negotiated sockets reach WSGI.
        super().__init__('127.0.0.1', 9444, app)
        self.ssl_context = tls

    def process_request(self, request, client_address):
        if not self.handshakes.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.handshakes.release()
            request.close()
            raise

    def process_request_thread(self, request, client_address):
        with request:
            try:
                request.settimeout(5)
                secure = self.ssl_context.wrap_socket(request, server_side=True)
            except OSError:
                # wrap_socket closes its SSL socket on timeout or TLS failure.
                return
            finally:
                self.handshakes.release()
            with secure:
                secure.settimeout(None)
                super().process_request_thread(secure, client_address)

def request(path,route,body,headers):
    c=http.client.HTTPConnection('localhost',timeout=48)
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(48)
        sock.connect(str(path))
        c.sock=sock
        c.request('POST',route,body,{'Content-Type':'application/json',**headers})
        res=c.getresponse()
        raw=res.read(16385)
        if res.status!=200:
            return res.status,{}
        if len(raw)>16384 or res.headers.get_content_type()!='application/json':
            raise ValueError('invalid response')
        return res.status,g.decode(raw)

def provider(message,valid=True):
    return request(root/'ipc/n8n.sock','/webhook/lam3i-private-restore-a',g.encode({'message':message}),
                   {'X-Lam3i-Runner':(root/'header').read_text() if valid else 'invalid'})

def main():
    db=root/'qa.sqlite'
    if not db.exists():
        with auth.database(db,initialize=True):
            pass
        for label in ('a','b'):
            password=secrets.token_urlsafe(24)
            auth.provision(db,label+'@example.test',password,'demo-'+label)
            (root/('login-'+label)).write_text(password+'\n')
    with auth.database(db) as con:
        expected=con.execute("SELECT id FROM users WHERE email='a@example.test' AND tenant='demo-a'").fetchone()[0]
    from accuracy import tables
    def query(subject,message):
        if subject!=expected: raise PermissionError
        status,result=provider(message)
        if status!=200 or set(result)!={'output'}: raise ValueError
        answer=result['output'].strip()
        if not answer: raise ValueError
        return tables(root).get(message,answer)
    def exchange(peer,path,body,headers):
        if peer not in ('gateway','runner','auth'): raise ValueError
        return request(root/(peer+'.sock'),path,body,headers)
    signing,service,caller,bridge=[secrets.token_hex(32).encode() for _ in range(4)]
    g.keys=lambda name:[caller] if name=='caller_a' else []
    serve.exchange=exchange
    serve.HOST='lam3i-qa.localhost:9444'
    serve.UI=str(qa/'ui')
    for peer,app in [('auth',auth.create_app(db,signing,service)),('runner',g.runner(bridge,approved_query=query)),
                     ('gateway',g.gateway(service,bridge,[caller],transport=serve.transport))]:
        sock=root/(peer+'.sock')
        sock.unlink(missing_ok=True)
        threading.Thread(target=listen,args=(app,),kwargs=dict(unix_socket=str(sock),unix_socket_perms='600',
            max_request_body_size=4096,channel_timeout=55,threads=4),daemon=True).start()
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version=ssl.TLSVersion.TLSv1_2
    tls.load_cert_chain(root/'cert.pem',root/'key.pem')
    PrivateTLSServer(serve.browser(), tls).serve_forever()

if __name__=='__main__':
    if '--probe' in sys.argv:
        print('bad key',provider('test',False)[0],flush=True)
        print('response',str(provider('كم عدد الصفقات المفتوحة وما قيمتها؟'))[:450])
    else: main()
