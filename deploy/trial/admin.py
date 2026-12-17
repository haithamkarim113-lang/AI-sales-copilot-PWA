"""Independent SSH and HTTPS owner services. No customer-facing routes."""
import base64,hashlib,os,re,secrets,sqlite3,time
from contextlib import closing
from pathlib import Path
from argon2 import PasswordHasher
from flask import Flask,request,render_template,abort,redirect,make_response,send_from_directory
from waitress import serve
import data

os.umask(0o077)
app=Flask(__name__,static_folder=None,template_folder='/code')
app.config.update(MAX_CONTENT_LENGTH=data.MAX_BYTES+16384,MAX_FORM_PARTS=12)
submit_js=Path('/code/submit.js').read_text()
app.jinja_env.globals['submit_js']=submit_js
script_hash=base64.b64encode(hashlib.sha256(submit_js.encode()).digest()).decode()
remote=os.getenv('TRIAL_OWNER_HOST')
host=remote or 'lam3i-owner.localhost:9451'
origin=('https://' if remote else 'http://')+host
ph=PasswordHasher(memory_cost=32768,parallelism=1)
cookie='trial_owner'
session=None
def db():
    con=sqlite3.connect('/db/trial.sqlite',timeout=6)
    con.execute('PRAGMA secure_delete=ON')
    return con

with closing(db()) as con, con:
    con.execute('CREATE TABLE IF NOT EXISTS customers(tenant TEXT PRIMARY KEY, name TEXT UNIQUE NOT NULL)')
    con.execute('''CREATE TABLE IF NOT EXISTS users(uid TEXT PRIMARY KEY,tenant TEXT NOT NULL,
             email TEXT UNIQUE NOT NULL,password TEXT NOT NULL,revision INTEGER DEFAULT 1,active INTEGER DEFAULT 1)''')
    data.init(con)

@app.before_request
def guard():
    if request.host!=host or request.query_string:abort(404)
    if request.path=='/login' and (request.content_length or 0)>8192:abort(413)
    if request.method=='POST' and (request.headers.get('Origin')!=origin or request.headers.get('X-Owner-Request')!='1'):abort(403)

@app.after_request
def protect(r):
    r.headers.update({'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff',
      'Content-Security-Policy':f"default-src 'none'; script-src 'sha256-{script_hash}'; connect-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
    return r

def access():
    if remote:return remote_access()
    return session and session[1]>time.time() and secrets.compare_digest(session[0],request.cookies.get(cookie,'').encode())

def login():
    global session
    p=Path('/private/login')
    if not p.exists() or abs(p.stat().st_mtime-time.time())>300:abort(401)
    if not secrets.compare_digest(p.read_text(),hashlib.sha256(request.form.get('code','').strip().encode()).hexdigest()):abort(401)
    p.unlink()
    token=secrets.token_urlsafe(32)
    session=(token.encode(),time.time()+3600)
    r=redirect('/',303)
    r.set_cookie(cookie,token,max_age=3600,httponly=True,samesite='Strict')
    return r

if remote:
    from remote import install
    remote_access,signout=install(app)
else:
    app.add_url_rule('/login',view_func=login,methods=['POST'])

@app.get('/template.xlsx')
def template():
    if not access():abort(401)
    return send_from_directory('/code','template.xlsx',as_attachment=True)

def dashboard(msg='',secret='',email='',error=False):
    with closing(db()) as con:
        customers=[(tid,n,data.status(con,tid),con.execute('SELECT uid,email,active FROM users WHERE tenant=? ORDER BY email',(tid,)).fetchall())
                   for tid,n in con.execute('SELECT tenant,name FROM customers ORDER BY name')]
    return render_template('owner.html',owner=True,customers=customers,msg=msg,secret=secret,email=email,error=error)

@app.get('/')
def home():
    return dashboard() if access() else render_template('owner.html',owner=False,remote=remote)

@app.post('/manage')
def manage():
    global session
    if not access():abort(401)
    f=request.form
    action=f.get('action')
    if action=='logout':
        if remote:return signout()
        session=None
        return redirect('/',303)
    tenant=f.get('tenant','')
    uid=f.get('uid','')
    email=f.get('email','').strip().lower()
    password=''
    try:
        with closing(db()) as con,con:
            if action=='create':
                name=f.get('name','').strip()
                if not 1<=len(name)<=80 or not name.isprintable():raise ValueError('Enter a customer name.')
                tenant=secrets.token_hex(16)
                con.execute('INSERT INTO customers VALUES(?,?)',(tenant,name))
            row=con.execute('SELECT name FROM customers WHERE tenant=?',(tenant,)).fetchone()
            if not row:abort(404)
            name=row[0]
            if action in ('create','add'):
                if not re.fullmatch(r"[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}",email) or len(email)>254:raise ValueError('Enter a valid user email.')
                password=secrets.token_urlsafe(18)
                con.execute('INSERT INTO users(uid,tenant,email,password) VALUES(?,?,?,?)',(secrets.token_hex(16),tenant,email,ph.hash(password)))
            elif action in ('activate','deactivate','reset'):
                user=con.execute('SELECT email FROM users WHERE uid=? AND tenant=?',(uid,tenant)).fetchone()
                if not user:abort(404)
                email=user[0]
                if action=='reset':
                    password=secrets.token_urlsafe(18)
                    con.execute('UPDATE users SET revision=revision+1,password=? WHERE uid=?',(ph.hash(password),uid))
                else:con.execute('UPDATE users SET revision=revision+1,active=? WHERE uid=?',(action=='activate',uid))
            elif action=='google':
                data.google(con,tenant,f['sheet'],f['mode'])
            elif action=='upload':
                file=request.files['file']
                data.upload(con,tenant,file.filename,file.read(data.MAX_BYTES+1),f['mode'])
            elif action in ('clear','delete'):
                if f.get('confirm')!=name:raise ValueError('Type the exact customer name to confirm deletion.')
                data.delete(con,tenant)
                if action=='delete':
                    con.execute('DELETE FROM users WHERE tenant=?',(tenant,))
                    con.execute('DELETE FROM customers WHERE tenant=?',(tenant,))
            else:abort(400)
            if action in ('clear','upload','google'):
                con.execute('UPDATE users SET revision=revision+1 WHERE tenant=?',(tenant,))
    except ValueError as exc:return dashboard(str(exc),error=True),400
    except sqlite3.IntegrityError:return dashboard('Customer or email already exists.',error=True),409
    return dashboard(f'{name} · {action} completed',password,email)

if __name__=='__main__':
    serve(app,host='0.0.0.0',port=9451,threads=1,connection_limit=16,max_request_body_size=data.MAX_BYTES+16384)
