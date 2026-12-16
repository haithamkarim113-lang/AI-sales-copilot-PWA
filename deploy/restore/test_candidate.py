"""Isolated QA using real auth code, ephemeral accounts and synthetic provider replies."""
import json, secrets, sys, tempfile, time, threading, re, logging
from pathlib import Path
from unittest.mock import patch
from email.message import Message
from werkzeug.serving import make_server
import adapter

root = Path(sys.argv[1]).resolve()
sys.path.insert(0,str(root/'candidate'))
import auth, gateway as g, serve
serve.UI = str(root/'ui')
tmp = tempfile.TemporaryDirectory()
db = Path(tmp.name)/'test.sqlite'
with auth.database(db, initialize=True):
    pass
password = secrets.token_hex(18)
for user in 'ab':
    auth.provision(db,user+'@example.test',password,'demo-'+user)
with auth.database(db) as con:
    subject = con.execute("select id from users where tenant='demo-a'").fetchone()[0]
signing,service,caller,bridge=[secrets.token_hex(32).encode() for _ in range(4)]
g.keys=lambda name:[caller]
offset = 0
auth_app=auth.create_app(db,signing,service,clock=lambda:time.time()+offset)
calls=[]
def fake(uid,message):
    assert uid==subject
    calls.append(message)
    return 'نتيجة تجريبية Amber\n<script>alert(1)</script>'
runner=g.runner(bridge,approved_query=fake)
last=[]
def dispatch(app,path,raw,headers):
    res=app.test_client().post(path,data=raw,headers=headers,content_type='application/json')
    return res.status_code,res.get_json()
def transport(path,raw,headers):
    if path == g.HOOK:
        last[:] = [path,raw,headers]
        status,data=dispatch(runner,path,raw,headers)
    else:
        status,data=dispatch(auth_app,path,raw,headers)
    return data if status==200 else {}
gateway=g.gateway(service,bridge,[caller],transport=transport)
serve.exchange=lambda peer,*args:dispatch(gateway,*args)
app=serve.browser()
url='https://'+serve.HOST
web=app.test_client()
def post(action,body,origin=url):
    return web.post('/api/'+action,json=body,headers={'Origin':origin},base_url=url)
def login(user):
    return post('login',dict(email=user+'@example.test',password=password))
def chat(message='تقييم المبيعات'):
    return post('chat',dict(message=message))

def checks():
    global offset
    assert chat().status_code==401
    assert post('chat',{'message':'test'},'https://invalid.test').status_code==401
    assert post('login',dict(email='absent@example.test',password=password)).status_code==401
    assert login('a').status_code==200
    assert post('chat',dict(message='test',tenant='demo-b')).status_code==401
    assert chat('a'*501).status_code==401
    assert chat().status_code==200 and len(calls)==1
    assert dispatch(runner,*last)[0]==401
    assert dispatch(runner,g.HOOK,b'{}',{})[0]==401
    assert post('logout',{}).status_code==200 and chat().status_code==401
    assert login('b').status_code==200
    assert 'Blue' in chat().json['output'] and len(calls)==1
    offset=901
    assert chat().status_code==401
    offset=0
    assert web.get('/auth.py',base_url=url).status_code==401
    assert web.get('/',base_url='https://wrong.test').status_code==401
    assert not g.valid_answer('a'*4097)
    assert not g.Admission().events
    quota=g.Admission(clock=lambda:1)
    assert [quota.allow(0) for _ in range(4)]==[True,True,True,False]
    w=json.loads((root/'unbound.json').read_text())
    assert not w['active'] and len(w['nodes'])==6
    assert 'gmail' not in json.dumps(w).lower() and 'n8n.cloud' not in json.dumps(w)
    assert w['nodes'][1]['parameters']['documentId']['value']=='UNBOUND'
    with patch('adapter.http.client.HTTPSConnection') as conn:
        call=adapter.query_for(subject,'https://private.test/webhook/lam3i-private-restore-a','x'*64)
        try:
            call('wrong','question')
            raise AssertionError
        except PermissionError:
            assert not conn.called
        res=conn.return_value.getresponse.return_value
        res.headers=Message()
        res.headers['Content-Type']='application/json'
        res.status=200
        res.read.return_value=b'{"output":"safe"}'
        assert call(subject,'question')=='safe'
        assert json.loads(conn.return_value.request.call_args.args[2])=={'message':'question'}
    print('PASS auth, tenant isolation, expiry, logout, replay, quota, origin, workflow and adapter')

def mobile():
    from playwright.sync_api import sync_playwright
    logging.disable(logging.CRITICAL)
    server=make_server('127.0.0.1',0,app,ssl_context='adhoc',threaded=True)
    serve.HOST='127.0.0.1:'+str(server.server_port)
    origin='https://'+serve.HOST
    threading.Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(args=['--ignore-certificate-errors'])
        ctx=browser.new_context(ignore_https_errors=True,is_mobile=True,has_touch=True,
                                viewport={'width':390,'height':844})
        page=ctx.new_page()
        page.set_default_timeout(6000)
        errors=[]
        page.on('pageerror',lambda e: errors.append(type(e).__name__))
        page.on('requestfailed',lambda req: print(req.url.split('/')[-1],req.failure,flush=True))
        page.on('console',lambda msg: print(msg.text[:170],flush=True) if msg.type=='error' else None)
        page.on('response',lambda r: print(r.status,r.url.split('/')[-1]) if r.status>=400 else None)
        page.goto(origin)
        print('loaded',page.title(),errors,flush=True)
        for _ in range(60):
            if page.evaluate('!!navigator.serviceWorker.controller'): break
            page.wait_for_timeout(150)
        else: raise RuntimeError('No worker controller')
        assert page.evaluate('document.images[0].naturalWidth')==1024
        assert page.evaluate('document.documentElement.dir')=='rtl'
        page.fill('#login-email','a@example.test')
        page.fill('#login-password',password)
        page.click('#login-submit')
        page.wait_for_selector('#app-container',state='visible')
        cookie=ctx.cookies()[0]
        assert cookie['secure'] and cookie['httpOnly'] and cookie['sameSite']=='Strict'
        assert not page.evaluate('localStorage.length + sessionStorage.length')
        questions=re.findall(r"""sendQuick\('([^']+)'\)""",(Path(__file__).resolve().parents[2]/'index.html').read_text())
        assert len(questions)==page.locator('.chip').count()==5
        for i,q in enumerate(questions):
            page.locator('.chip').nth(i).click()
            page.wait_for_selector('#send-btn:enabled')
            assert calls[-1]==q
        page.fill('#user-input','هل هناك فرص جديدة؟')
        page.press('#user-input','Enter')
        page.wait_for_selector('#send-btn:enabled')
        assert calls[-1]=='هل هناك فرص جديدة؟'
        assert page.locator('#chat-box script').count()==0
        assert page.locator('#chat-box').inner_text().count('Amber')==6
        page.click('#resetChat')
        assert 'Amber' not in page.locator('#chat-box').inner_text()
        page.click('#logout')
        page.wait_for_selector('#login-submit:enabled')
        assert not ctx.cookies()
        urls=page.evaluate("caches.open('lam3i-private-v1').then(c=>c.keys()).then(a=>a.map(r=>r.url))")
        assert len(urls)==7 and all('/api' not in u for u in urls)
        ctx.set_offline(True)
        page.reload()
        page.wait_for_selector('#login-form')
        assert not errors
        print('PASS mobile Chromium',browser.version,'five prompts, free text, safe rendering, reset, secure cookie, logout, offline shell')
        browser.close()
    server.shutdown()

if __name__=='__main__':
    if '--mobile' in sys.argv: mobile()
    else: checks()
