"""Run only with ephemeral /auth and /db mounts and no network."""
import os,hashlib,secrets,time,unittest,sys
from pathlib import Path
from cryptography.fernet import Fernet
if __name__!='__main__':raise unittest.SkipTest('Run in isolated fixture container only')
if os.getenv('TRIAL_OWNER_HOST')!='admin.example.test' or any(Path('/auth').iterdir()) or any(Path('/db').iterdir()):
    sys.exit('Requires empty test mounts and test hostname')
invite=secrets.token_urlsafe()
Path('/auth/key').write_bytes(Fernet.generate_key())
Path('/auth/invite.hash').write_text(hashlib.sha256(invite.encode()).hexdigest())
import admin,remote
import re
class MFA(unittest.TestCase):
    def test_owner(self):
        client=admin.app.test_client()
        origin=admin.origin
        def post(**fields):
            return client.post('/login',base_url=origin,headers={'Origin':origin,'X-Owner-Request':'1'},data=fields)
        def get():
            return client.get('/',base_url=origin).text
        def manage():
            return client.post('/manage',base_url=origin,headers={'Origin':origin,'X-Owner-Request':'1'},data={'action':'logout'})
        self.assertEqual(manage().status_code,401)
        self.assertEqual(client.post('/login',base_url=origin).status_code,403)
        self.assertEqual(post(action='setup',invite='bad').status_code,400)
        setup=post(action='setup',invite=invite).text
        nonce=re.search('name="nonce" value="([^"]+)',setup)[1]
        seed=re.search('>([A-Z2-7]{32})</code>',setup)[1]
        pw=secrets.token_urlsafe()
        login=dict(email='owner@example.test',password=pw)
        step=int(time.time())//30
        first=remote.otp(seed,step-1)
        result=post(action='enroll',**login,nonce=nonce,confirm=pw,otp=first)
        self.assertEqual(result.status_code,303)
        for flag in ('Secure','HttpOnly','SameSite=Strict'):self.assertIn(flag,result.headers['Set-Cookie'])
        self.assertIn('New customer',get())
        # A fresh app instance must load the same owner credentials from disk.
        import importlib
        importlib.reload(admin)
        client=admin.app.test_client()
        self.assertIn('Authenticator code',get())
        client.set_cookie(remote.cookie,result.headers['Set-Cookie'].split('=',1)[1].split(';')[0],domain=admin.host)
        self.assertEqual(manage().status_code,303)
        self.assertNotIn('New customer',get())
        self.assertEqual(post(action='login',**login,otp=first).status_code,400)
        self.assertEqual(post(action='login',**login,otp='bad').status_code,400)
        self.assertEqual(post(action='setup',invite=invite).status_code,400)
        self.assertEqual(post(action='login',**login,otp=remote.otp(seed,step)).status_code,303)
        self.assertIn('New customer',get())
        for _ in range(6):self.assertEqual(post(action='login').status_code,400)
        self.assertEqual(post(action='login').status_code,429)
unittest.main()
