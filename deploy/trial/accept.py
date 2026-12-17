"""Private release exercise with ephemeral synthetic tenants. No credentials in output."""
import subprocess,sys,secrets,os,time
from pathlib import Path
from playwright.sync_api import sync_playwright
from test_data import workbook,row,encoded
from answers import QUESTIONS
BASE='https://trial-lam3i.172-238-105-230.sslip.io'
OWNER='http://lam3i-owner.localhost:9451'
home=Path.home()/'.local/share/lam3i-trial'
nonce=secrets.token_hex(4)
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    owner=browser.new_page()
    owner.set_default_timeout(12000)
    owner.goto(OWNER)
    p=subprocess.Popen([sys.executable,home/'owner.py'],stdout=subprocess.PIPE,text=True)
    try: code=p.stdout.readline().strip().split()[-1]
    finally:p.terminate();p.wait()
    owner.fill('[name=code]',code)
    owner.click('button')
    owner.wait_for_selector('[name=name]',timeout=2500)
    def post(action,fields,file=None,expect=200):
        if file:
            res=owner.request.post(OWNER+'/manage',headers={'Origin':OWNER,'X-Owner-Request':'1'},multipart={**fields,'action':action,'file':file})
        else:res=owner.request.post(OWNER+'/manage',headers={'Origin':OWNER,'X-Owner-Request':'1'},form={**fields,'action':action})
        if res.status!=expect:raise AssertionError((action,res.status))
        owner.goto(OWNER)
        if action in ('create','reset','add'):
            import re
            return re.search('<code>([^<]+)</code>',res.text()).group(1)
    def create(tag):
        name='Trial-'+nonce+tag
        email=name.lower()+'@example.test'
        owner.fill('[name=name]',name)
        owner.locator('[name=email]').first.fill(email)
        owner.click('[value=create]')
        owner.locator('aside').filter(has_text=email).wait_for()
        pw=owner.locator('aside code').inner_text()
        card=owner.locator('section').filter(has_text=name)
        tenant=card.locator('[name=tenant]').first.input_value()
        uid=card.locator('[name=uid]').first.input_value()
        return dict(tenant=tenant,uid=uid,confirm=name),dict(email=email,password=pw)
    def send(page,action,obj):
        return page.evaluate("""async ([action,obj])=>{let r=await fetch('/api/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(obj)});return r.status}""",[action,obj])
    def test(customer,amount,forbidden,other):
        ctx=browser.new_context(is_mobile=True,has_touch=True,viewport={'width':390,'height':844})
        page=ctx.new_page()
        page.set_default_timeout(10000)
        page.goto(BASE)
        assert page.title().startswith('لمعي')
        assert send(page,'chat',{'message':'test'})==401
        page.fill('#login-email',customer['email'])
        page.fill('#login-password',customer['password'])
        page.click('#login-submit')
        page.wait_for_selector('#app-container',state='visible')
        assert all(c['httpOnly'] and c['secure'] and c['sameSite']=='Strict' for c in ctx.cookies())
        assert send(page,'chat',{'message':'test','tenant':other})==401
        for i in range(6):
            with page.expect_response(lambda r:r.url==BASE+'/api/chat',timeout=55000) as event:
                if i<5:page.locator('.chip').nth(i).click()
                else:
                    page.fill('#user-input','اذكر القيمة الإجمالية لجميع الصفقات بالأرقام فقط بالجنيه')
                    page.click('#send-btn')
            assert event.value.status==200,(i,event.value.status)
            page.wait_for_selector('#send-btn:enabled')
            out=page.locator('#chat-box .msg.bot').last.evaluate('e=>e.firstChild.textContent')
            assert forbidden not in out and 'تعذر' not in out
            if i in (1,5):assert amount in out.replace(',','').replace('٬',''),(i,out[:80])
            if i==4:assert ('DEMO-019' if amount=='2100000' else 'UNIQUE-B') in out
            if i in (0,2):assert ('DEMO-' if amount=='2100000' else 'UNIQUE-B') in out
            if i==3:assert ('Demo Rep' if amount=='2100000' else 'مدير') in out
        print('PASS 5 chips + live Groq, mobile HTTPS, tenant guard',amount,flush=True)
        return page
    cleanup=[]
    try:
        a,alice=create('A');cleanup.append(a)
        b,bob=create('B');cleanup.append(b)
        sid=(home.parent/'lam3i-demo/accept/sheet-id').read_text().strip()
        card=owner.locator('section').filter(has_text=a['confirm'])
        card.locator('[name=sheet]').fill(sid)
        card.locator('[value=google]').click()
        owner.locator('aside').filter(has_text='google completed').wait_for(timeout=30000)
        assert '24 leads' in card.inner_text()
        post('google',dict(**b,sheet=sid,mode='replace'),expect=400)
        card=owner.locator('section').filter(has_text=b['confirm'])
        card.locator('[name=file]').set_input_files(dict(name='trial.csv',mimeType='text/csv',buffer=encoded(row('UNIQUE-B'))))
        card.locator('[name=mode]').first.select_option('replace')
        card.locator('[value=upload]').click()
        owner.locator('aside').filter(has_text='upload completed').wait_for()
        assert 'CSV' in card.inner_text()
        for i in range(2):
            post('upload',dict(**b,mode='update'),dict(name='trial.xlsx',mimeType='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',buffer=workbook([row('UNIQUE-B',75231)])))
        assert '1 leads' in owner.locator('section').filter(has_text=b['confirm']).inner_text()
        print('PASS private owner sign-in, Google mapping and duplicate denial, CSV and XLSX upsert',flush=True)
        pa=test(alice,'2100000','UNIQUE-B',b['tenant'])
        pb=test(bob,'75231','DEMO-',a['tenant'])
        post('deactivate',b)
        assert send(pb,'chat',{'message':'x'})==401 and send(pb,'login',bob)==401
        post('activate',b)
        assert send(pb,'login',bob)==200
        pw=post('reset',b)
        assert send(pb,'chat',{'message':'x'})==401 and send(pb,'login',bob)==401
        assert send(pb,'login',dict(bob,password=pw))==200
        assert send(pb,'logout',{})==200 and send(pb,'chat',{'message':'x'})==401
        assert send(pa,'chat',{'message':QUESTIONS[1]})==200
        post('clear',a)
        assert send(pa,'chat',{'message':'x'})==401
        print('PASS revocation, activation, reset, logout, independent tenant and data clearance',flush=True)
    finally:
        for record in cleanup:post('delete',record)
        print('Removed only temporary release test customers',flush=True)
        browser.close()
