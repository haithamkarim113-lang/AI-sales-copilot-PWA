"""Public customer interface. Tenant membership comes exclusively from the database."""
import hashlib, http.client, json, os, re, secrets, socket, sqlite3, threading,time
from collections import deque
from contextlib import closing
from pathlib import Path
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from flask import Flask, request, abort, jsonify, send_from_directory
from waitress import serve
import data, answers

app=Flask(__name__,static_folder=None)
app.config['MAX_CONTENT_LENGTH']=4096
host=os.environ['TRIAL_HOST']
cookie='__Host-lam3itrial'
ph=PasswordHasher(memory_cost=32768,parallelism=1)
dummy=ph.hash(secrets.token_urlsafe(30))
lock=threading.Lock()
sessions={}
events=deque()
slots=threading.BoundedSemaphore(2)

def allow(label,key,limit,global_limit):
    now=time.monotonic()
    with lock:
        while events and events[0][0]<now-60: events.popleft()
        group=[k for _,l,k in events if l==label]
        if len(group)>=global_limit or group.count(key)>=limit:abort(429)
        events.append((now,label,key))

def db():
    return sqlite3.connect('file:/db/trial.sqlite?mode=ro',uri=True,timeout=4)

def provider(prompt):
    allow('model','all',8,8)
    if not slots.acquire(False):return 503,{}
    try:
        conn=http.client.HTTPConnection('localhost',timeout=45)
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(45)
            sock.connect('/ipc/n8n.sock')
            conn.sock=sock
            conn.request('POST','/webhook/lam3i-private-restore-a',json.dumps({'message':prompt},ensure_ascii=False).encode(),
                         {'Content-Type':'application/json','X-Lam3i-Runner':Path('/header').read_text()})
            res=conn.getresponse()
            if res.status!=200 or res.headers.get_content_type()!='application/json':return 503,{}
            return 200,json.loads(res.read(16384))
    finally:slots.release()

@app.before_request
def guard():
    if request.host!=host or request.query_string:abort(404)
    if request.method=='POST' and (request.headers.get('Origin')!='https://'+host or request.mimetype!='application/json'):abort(403)

@app.after_request
def headers(r):
    r.headers.update({'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff',
      'Content-Security-Policy':"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'none'"})
    return r

@app.get('/healthz')
def health():
    with closing(db()) as con:con.execute('select uid from users limit 1')
    return {'ok':True}

@app.get('/')
@app.get('/<file>')
def asset(file='index.html'):
    if file=='template.xlsx':return send_from_directory('/code',file,as_attachment=True)
    if file not in ('index.html','client.js','manifest.json','sw.js','icon-192.png','icon-512.png','LAM3I_App_Logo.png','LAM3I_Mobile_Icon_1024.png'):abort(404)
    return send_from_directory('/ui',file)

def digest(token):return hashlib.sha256(token.encode()).digest()

def member(con,sid):
    with lock:entry=sessions.get(sid)
    if not entry or entry[2]<=time.time():abort(401)
    row=con.execute('SELECT tenant FROM users WHERE uid=? AND revision=? AND active=1',entry[:2]).fetchone()
    if not row:abort(401)
    return row[0]

@app.post('/api/<action>')
def api(action):
    b=request.get_json(silent=True)
    fields={'login':{'email','password'},'chat':{'message'},'logout':set()}
    if not isinstance(b,dict) or set(b)!=fields.get(action) or not all(isinstance(v,str) for v in b.values()):abort(401)
    sid=digest(request.cookies.get(cookie,''))
    if action=='logout':
        with lock:sessions.pop(sid,None)
        r=jsonify(revoked=True)
        r.delete_cookie(cookie,secure=True,httponly=True,samesite='Strict')
        return r
    with closing(db()) as con:
        if action=='login':
            allow('login',request.headers.get('X-Real-IP','local'),12,60)
            email=b['email'].strip().lower()
            row=con.execute('SELECT uid,revision,password FROM users WHERE email=? AND active=1',(email,)).fetchone()
            try:ph.verify(row[2] if row else dummy,b['password'])
            except VerifyMismatchError:abort(401)
            if not row:abort(401)
            token=secrets.token_urlsafe(32)
            with lock:
                for k,v in list(sessions.items()):
                    if v[2]<=time.time() or k==sid:sessions.pop(k,None)
                sessions[digest(token)]=(row[0],row[1],time.time()+900)
            r=jsonify(authorized=True)
            r.set_cookie(cookie,token,max_age=900,secure=True,httponly=True,samesite='Strict')
            return r
        tenant=member(con,sid)
        allow('chat',tenant,24,100)
        message=b['message'].strip()
        if not 0<len(message)<=500 or not message.isprintable():abort(400)
        rows=data.rows(con,tenant)
        out=answers.answer(rows,message,provider)
        if member(con,sid)!=tenant:abort(401)
        return jsonify(output=out)

if __name__=='__main__':
    serve(app,host='0.0.0.0',port=9450,threads=5,connection_limit=64,max_request_body_size=4096,max_request_header_size=12288)
