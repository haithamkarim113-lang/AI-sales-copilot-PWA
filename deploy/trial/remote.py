"""One owner, enrolled through a single-use private setup code. Separate from customer identities."""
import base64,hashlib,hmac,os,re,secrets,sqlite3,time
from pathlib import Path
from argon2 import PasswordHasher,Type
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet
from flask import abort,request,redirect,render_template

ph=PasswordHasher(memory_cost=65536,time_cost=3,parallelism=1,type=Type.ID)
cookie='__Host-lam3i-owner'
state=Path('/auth')
def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()

def otp(seed,step):
    mac=hmac.digest(base64.b32decode(seed),step.to_bytes(8,'big'),'sha1')
    start=mac[-1]&15
    return '%06d'%((int.from_bytes(mac[start:start+4],'big')&0x7fffffff)%1000000)

def counter(seed,code,last):
    now=int(time.time())//30
    return next((t for t in (now,now-1,now+1) if t>last and hmac.compare_digest(otp(seed,t).encode(),code.encode())),None)

def install(app):
    # The private account store is not mounted in the customer or SSH console.
    box=Fernet((state/'key').read_bytes())
    conn=sqlite3.connect(state/'auth.sqlite',check_same_thread=False,isolation_level=None)
    conn.executescript('''PRAGMA secure_delete=ON;
      CREATE TABLE IF NOT EXISTS owner(id INTEGER PRIMARY KEY CHECK(id=1),email TEXT,password TEXT,seed BLOB,last INTEGER);
      CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,expires INTEGER,idle INTEGER);
      CREATE TABLE IF NOT EXISTS attempts(ip TEXT,at INTEGER);
    ''')
    # One Waitress worker serializes all requests and one-time code consumption.
    sql=conn.execute
    def account():
        return sql('SELECT email,password,seed,last FROM owner WHERE id=1').fetchone()
    def session():
        sid=digest(request.cookies.get(cookie,''))
        now=int(time.time())
        sql('DELETE FROM sessions WHERE expires<=? OR idle<=?',(now,now))
        return sql('UPDATE sessions SET idle=? WHERE token=?',(now+900,sid)).rowcount==1
    def signout():
        sql('DELETE FROM sessions WHERE token=?',(digest(request.cookies.get(cookie,'')),))
        r=redirect('/',303)
        r.delete_cookie(cookie,secure=True,httponly=True,samesite='Strict')
        return r
    def failed(message='Sign-in failed. Check your details and use a fresh authenticator code.'):
        return render_template('owner.html',owner=False,remote=True,error_text=message),400
    @app.post('/login')
    def login():
        now=int(time.time())
        ip=digest(request.headers.get('X-Real-IP','local'))
        sql('DELETE FROM attempts WHERE at<=?',(now-300,))
        if sql('SELECT count(*) FROM attempts WHERE ip=?',(ip,)).fetchone()[0]>=6 or sql('SELECT count(*) FROM attempts').fetchone()[0]>=40:
            return render_template('owner.html',owner=False,remote=True,error_text='Too many attempts. Wait five minutes before retrying.'),429
        sql('INSERT INTO attempts VALUES(?,?)',(ip,now))
        f=request.form
        email=f.get('email','').strip().lower()
        password=f.get('password','')
        code=f.get('otp','').strip()
        op=f.get('action')
        record=account()
        if op=='setup' and not record:
            file=state/'invite.hash'
            if not file.exists() or not hmac.compare_digest(file.read_text().strip(),digest(f.get('invite','').strip())):
                return failed('Invalid or already used setup code.')
            seed=base64.b32encode(secrets.token_bytes(20)).decode()
            nonce=secrets.token_urlsafe(32)
            sql('CREATE TABLE IF NOT EXISTS pending(token TEXT,seed BLOB,expires INTEGER)')
            sql('DELETE FROM pending')
            sql('INSERT INTO pending VALUES(?,?,?)',(digest(nonce),box.encrypt(seed.encode()),now+600))
            return render_template('owner.html',owner=False,remote=True,seed=seed,nonce=nonce)
        if op=='enroll' and not record:
            pending=sql("SELECT name FROM sqlite_master WHERE name='pending'").fetchone()
            match=pending and sql('SELECT seed FROM pending WHERE token=? AND expires>?',(digest(f.get('nonce','')),now)).fetchone()
            if not match:return failed('Start setup again with your private code.')
            step=counter(box.decrypt(match[0]).decode(),code,-1)
            if (not re.fullmatch(r'[^@\s]{1,64}@[^@\s]+\.[^@\s]+',email) or len(email)>254 or
                not 15<=len(password)<=256 or password!=f.get('confirm') or step is None):
                return render_template('owner.html',owner=False,remote=True,seed=box.decrypt(match[0]).decode(),
                    nonce=f['nonce'],error_text='Check email, matching passwords (15–256 characters) and the current authenticator code.'),400
            sql('INSERT INTO owner VALUES(1,?,?,?,?)',(email,ph.hash(password),match[0],step))
            sql('DELETE FROM pending')
            for name in ('invite.hash','SETUP.txt'):
                (state/name).unlink(missing_ok=True)
        elif op=='login' and record:
            try:ph.verify(record[1],password)
            except VerifyMismatchError:return failed()
            if not hmac.compare_digest(record[0].encode(),email.encode()):return failed()
            step=counter(box.decrypt(record[2]).decode(),code,record[3])
            if step is None:return failed()
            sql('UPDATE owner SET last=? WHERE id=1',(step,))
        else:return failed()
        sql('DELETE FROM attempts WHERE ip=?',(ip,))
        sql('DELETE FROM sessions WHERE expires<=? OR idle<=?',(now,now))
        token=secrets.token_urlsafe(32)
        sql('INSERT INTO sessions VALUES(?,?,?)',(digest(token),now+3600,now+900))
        r=redirect('/',303)
        r.set_cookie(cookie,token,max_age=3600,secure=True,httponly=True,samesite='Strict')
        return r
    return session,signout
