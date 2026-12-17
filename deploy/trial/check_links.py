"""Non-mutating HTTPS smoke test. Never log owner identities, passwords or invite values."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from openpyxl import load_workbook
import tempfile
from data import HEADER
customer='https://trial-lam3i.172-238-105-230.sslip.io'
admin='https://admin-lam3i.172-238-105-230.sslip.io'
with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
    browser=pw.chromium.launch()
    for mobile in (False,True):
        context=browser.new_context(**(pw.devices['Pixel 7'] if mobile else pw.devices['Desktop Chrome']))
        page=context.new_page()
        page.set_default_timeout(10000)
        for query in ('','?utm_source=chatgpt.com&utm_medium=social&fbclid=example'):
            for url,selector in [(customer,'#login-form'),(admin,'#mail')]:
                assert page.goto(url+'/'+query).status==200
                page.wait_for_selector(selector)
                if url==admin:
                    page.click('summary')
                    page.wait_for_selector('[name=invite]')
                    assert not page.locator('[name=tenant]').count()
                else:
                    page.wait_for_selector('#login-submit')
                    assert page.evaluate('typeof document.querySelector("#login-form").onsubmit')=='function'
            page.goto(customer+'/')
            page.evaluate("""url=>{let a=document.createElement('a');a.id='download';a.href=url;a.textContent='Excel';document.body.prepend(a)}""",customer+'/template.xlsx'+query)
            with page.expect_download() as info:
                page.evaluate('document.querySelector("#download").click()')
            download=info.value
            assert download.suggested_filename=='template.xlsx'
            path=Path(tmp)/'download.xlsx'
            download.save_as(path)
            assert path.read_bytes()==Path(__file__).with_name('template.xlsx').read_bytes()
            book=load_workbook(path,read_only=True)
            assert list(next(book['Leads'].values))==HEADER
            book.close()
            assert context.request.get(admin+'/template.xlsx'+query).status==401
            print('PASS', 'mobile' if mobile else 'desktop','tracked' if query else 'clean','customer, admin, private download rejection, actual XLSX')
        assert context.request.post(admin+'/manage',headers={'Origin':admin,'X-Owner-Request':'1'},form={'action':'logout'}).status==401
        assert context.request.post(admin+'/manage',headers={'Origin':customer,'X-Owner-Request':'1'}).status==403
        assert context.request.get(customer+'/template.xlsx?tenant=test&utm_source=test').status==404
        assert context.request.get(customer+'/healthz?utm_source=example').status==404
        context.close()
    browser.close()
