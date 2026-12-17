"""Reconcile missing trial hosts. Upgrade only a verified exact previous customer route."""
import http.client,json,subprocess
from pathlib import Path
import sys
url='/config/apps/http/servers/srv0/routes'
conn=http.client.HTTPConnection('127.0.0.1',2019,timeout=12)
def read(path=url):
    conn.request('GET',path)
    res=conn.getresponse()
    if res.status!=200 or not res.getheader('Etag'): raise RuntimeError('Missing route revision')
    return json.loads(res.read()),res.getheader('Etag')
def load(p):
    cfg=json.loads(subprocess.check_output(['/usr/bin/caddy','adapt','--adapter','caddyfile','--config',str(p)]))
    return cfg['apps']['http']['servers']['srv0']['routes']
hosts={'trial-lam3i.172-238-105-230.sslip.io','admin-lam3i.172-238-105-230.sslip.io'}
routes,tag=read()
def names(r):return {h for m in r.get('match',[]) for h in m.get('host',[])}
if len(sys.argv)==1 and hosts<=set().union(*(names(r) for r in routes)):sys.exit()
desired=load(Path(__file__).with_name('Trial.caddy'))
if {r['match'][0]['host'][0] for r in desired}!=hosts:raise ValueError('Unexpected trial hosts')
for r in desired:
    host=r['match'][0]['host'][0]
    if r['match']!=[{'host':[host]}]:raise ValueError('Unexpected route matcher')
    routes,tag=read()
    matches=[i for i,item in enumerate(routes) if host in names(item)]
    if not matches:
        path=url
        method='POST'
        routes.append(r)
    elif len(matches)==1 and routes[matches[0]]==r:continue
    elif len(matches)==1 and len(sys.argv)==2:
        i=matches[0]
        path=url+'/'+str(i)
        current,tag=read(path)
        if current!=routes[i] or current not in load(sys.argv[1]):raise RuntimeError('Unexpected current route')
        method='PATCH'
        routes[i]=r
    else:continue
    conn.request(method,path,json.dumps(r),{'Content-Type':'application/json','If-Match':tag})
    res=conn.getresponse()
    body=res.read()
    if res.status!=200:raise RuntimeError((res.status,body[:200]))
    after,_=read()
    if after!=routes:raise RuntimeError('Unexpected routing difference')
    print('Verified trial route',host)
