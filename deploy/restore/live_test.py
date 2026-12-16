"""Private acceptance browser QA. Only use the generated synthetic accounts."""
import json, os, sys, re, time, base64, hashlib, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
os.umask(0o077)
qa=Path(sys.argv[1])/'accept'
origin='https://lam3i-qa.localhost:9444'
pem=subprocess.check_output(['openssl','x509','-in',qa/'cert.pem','-pubkey','-noout'])
key=subprocess.check_output(['openssl','pkey','-pubin','-outform','DER'],input=pem)
pin=base64.b64encode(hashlib.sha256(key).digest()).decode()
with sync_playwright() as pw:
    browser=pw.chromium.launch(args=['--ignore-certificate-errors-spki-list='+pin])
    ctx=browser.new_context(is_mobile=True,has_touch=True,viewport={'width':390,'height':844})
    page=ctx.new_page()
    page.set_default_timeout(10000)
    page.goto(origin)
    assert page.title().startswith('لمعي')
    def send(action,obj):
        return page.evaluate("""async ([action,data]) => (await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})).status""",[action,obj])
    assert send('chat',{'message':'test'})==401
    def login(label):
        page.fill('#login-email',label+'@example.test')
        page.fill('#login-password',(qa/('login-'+label)).read_text().strip())
        page.click('#login-submit')
        page.wait_for_selector('#app-container',state='visible')
        cookie=ctx.cookies()[0]
        assert cookie['secure'] and cookie['httpOnly'] and cookie['sameSite']=='Strict'
        assert send('chat',{'message':'test','tenant':'demo-a'})==401
    def logout():
        page.click('#logout')
        page.wait_for_selector('#login-submit:enabled')
        assert not ctx.cookies() and send('chat',{'message':'test'})==401
    login('b')
    page.locator('.chip').nth(1).click()
    page.wait_for_selector('#send-btn:enabled')
    assert 'Blue, Bronze' in page.locator('#chat-box').inner_text()
    logout()
    print('PASS demo-b, logout, unauthenticated, forged tenant, secure cookie',flush=True)
    login('a')
    questions=page.locator('.chip').evaluate_all('(a)=>a.map(b=>b.dataset.question)')
    assert len(questions)==5
    questions.append('كم عدد كل الصفقات بما فيها المغلقة وما قيمتها الإجمالية بالجنيه؟')
    for i,q in enumerate(questions):
        if len(sys.argv)>2 and str(i) not in sys.argv[2:]:continue
        print('Sending question',i,flush=True)
        start=time.monotonic()
        with page.expect_response(lambda r:r.url==origin+'/api/chat',timeout=58000) as response:
            if i<5:page.locator('.chip').nth(i).click()
            else:
                page.fill('#user-input',q)
                page.press('#user-input','Enter')
        r=response.value
        page.wait_for_selector('#send-btn:enabled')
        out=r.json().get('output','')
        print(i,r.status,round(time.monotonic()-start,1),out[:900],flush=True)
        if r.status==200:
            assert out[:15].strip() in page.locator('#chat-box').text_content()
            clean=out.replace(',','')
            if i in (0,2):
                assert set(re.findall(r'DEMO-\d{3}',out))=={f'DEMO-{k:03}' for k in range(1,20) if k!=5}
                assert '17' in clean and 'غير محسوم' in out
            if i==1: assert '1425000' in clean and '2100000' in clean
            if i==3: assert 'إجمالي الصفقات: Demo Rep 1' in out and 'الصفقات الرابحة: Demo Rep 2' in out
            if i==4: assert '19' in out
            if i==5: assert '24' in clean and '2100000' in clean
            (qa/f'reply-{i}.txt').write_text(out)
        else: raise AssertionError(r.status)
        time.sleep(6)
    logout()
    browser.close()
