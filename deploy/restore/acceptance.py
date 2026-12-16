"""Private acceptance workflow. Only the approved synthetic fixture may reach inference."""
import re, datetime, json, os, secrets, subprocess, sys, uuid
from pathlib import Path
from providers import approved_sheet, credentials, recover
from workflow import make

def summary(rows):
    today=datetime.date.today()
    stage={}
    reps={}
    leads=[]
    for row in rows[1:]:
        ident,contact,company,_,_,_,state,value,rep,date,action,note=row
        value=int(value.replace(',',''))
        age=(today-datetime.date.fromisoformat(date)).days
        stage.setdefault(state,[]).append(value)
        reps.setdefault(rep,[]).append((state,value))
        leads.append([ident,contact,company,state,value,rep,date,age,action,note])
    opened=[r for r in leads if not r[3].startswith('Closed')]
    totals=lambda vals:[len(vals),sum(vals)]
    return dict(as_of=str(today),all=totals([r[4] for r in leads]),open_pipeline=totals([r[4] for r in opened]),
        by_stage={k:totals(v) for k,v in stage.items()},
        reps={k:{'all':totals([n for _,n in v]),'open':totals([n for s,n in v if not s.startswith('Closed')]),
        'won':totals([n for s,n in v if s=='Closed Won'])} for k,v in reps.items()},
        top_open=max(opened,key=lambda r:r[4])[0],
        open_over_24h=[r[0] for r in opened if r[7]>=2],
        uncertain_24h=[r[0] for r in opened if r[7]==1],
        columns='id contact company stage EGP rep date calendar_days next notes',leads=leads)

def create(db,key,root):
    rows=json.loads((root/'approved.json').read_text())
    assert len(rows)==25 and all(len(r)==12 for r in rows)
    assert all(r[0]==f'DEMO-{i:03d}' and r[4]==f'lead{i:02d}@example.test' for i,r in enumerate(rows[1:],1))
    w=make(db,approved_sheet(root),'qaRunnerHeader01')
    w.update(id='lam3iTestOnly001',name='LAM3I private synthetic acceptance')
    hook,sheet,aggregate,agent,response,model=w['nodes']
    hook['credentials']['httpHeaderAuth']['name']='LAM3I private runner'
    data=summary(rows)
    # Compare every returned field before sending the approved, minimized representation.
    expected=[dict(zip(rows[0],r)) for r in rows[1:]]
    for r in expected: r['Deal Value (EGP)']=r['Deal Value (EGP)'].replace(',','')
    check="""={{ $json.leads.length === 24 && """ + json.dumps(expected) + """.every((r,i) => Object.keys(r).every(k => (k === 'Deal Value (EGP)' ? String($json.leads[i][k]).replace(/,/g,'') : String($json.leads[i][k])) === r[k])) }}"""
    gate=dict(name='Approved snapshot only',id=str(uuid.uuid4()),type='n8n-nodes-base.if',typeVersion=2.2,position=[0,0],
        parameters={'conditions':{'options':{'version':2,'typeValidation':'strict','caseSensitive':True},
        'conditions':[dict(id=str(uuid.uuid4()),leftValue=check,rightValue='',operator={'type':'boolean','operation':'true','singleValue':True})],'combinator':'and'},'options':{}})
    w['nodes'].append(gate)
    w['connections'][gate['name']]=w['connections'][aggregate['name']]
    w['connections'][aggregate['name']]={'main':[[{'node':gate['name'],'type':'main','index':0}]]}
    original=(Path(__file__).resolve().parents[2]/'index.html').read_text()
    prompts=re.findall(r"""sendQuick\('([^']+)'\)""",original)
    assert len(prompts)==5
    def subset(*keys):
        return {k:data[k] for k in ('as_of',*keys)}
    delay=subset('open_over_24h','uncertain_24h')
    delay['count']=len(delay['open_over_24h'])
    top=subset('columns','top_open')
    top['leads']=[r for r in data['leads'] if r[0]==data['top_open']]
    focused=[delay,subset('all','open_pipeline','by_stage'),delay,subset('reps'),top]
    def literal(obj):
        return json.dumps(json.dumps(obj,ensure_ascii=False,separators=(',',':')),ensure_ascii=False).replace('}',r'\u007d')
    msg='$("Webhook").first().json.body.message'
    cases=''.join(msg+' === '+json.dumps(q,ensure_ascii=False)+' ? '+literal(value)+' : ' for q,value in zip(prompts,focused))
    agent['parameters']['text']='={{ "السؤال: " + '+msg+' + "\\nبيانات تجريبية: " + ('+cases+literal(data)+') }}'
    agent['parameters']['options']['systemMessage']+="""
الأرقام المجمعة مرتبة [العدد، القيمة]. استخدمها حرفيا. البايبلاين هو المفتوح فقط. للمقارنة اذكر العدد والقيمة لكل مندوب وقيمة الفوز له.
لا توجد تواريخ استحقاق. عند السؤال عن التأخير وضح ذلك واستخدم مرور أكثر من 24 ساعة دون متابعة كمؤشر فقط للصفقات المفتوحة. اعتمد قائمة open_over_24h حصرا مع العدد وكل المعرفات. لا تعتبر اتصال الأمس مؤكداً لغياب الساعة. استخدم أرقاماً غربية. لأهم صفقة استخدم top_open ولا ترسل أي شيء. اجعل الرد موجزا."""
    model['parameters']['options']['temperature']=0.1
    fields=dict(credentials(db,key))
    creds=[]
    for node in [sheet,model]:
        for kind,ref in node['credentials'].items():
            creds.append(dict(id=ref['id'],name=ref['name'],type=kind,data=fields[kind]))
    secret=(root/'header').read_text() if (root/'header').exists() else secrets.token_hex(32)
    (root/'header').write_text(secret)
    creds.append(dict(id='qaRunnerHeader01',name='LAM3I private runner',type='httpHeaderAuth',data=dict(name='X-Lam3i-Runner',value=secret)))
    return dict(workflow=w,credentials=creds)

if __name__=='__main__':
    os.umask(0o077)
    root=Path(sys.argv[1]).resolve()
    ipc=root/'ipc'
    ipc.mkdir(mode=0o700,exist_ok=True)
    name='lam3i-accept-n8n'
    cmd=['docker','run','--name',name,'-di','--cap-drop=ALL','--security-opt=no-new-privileges','--memory=1152m',
         '--tmpfs','/home/node/.n8n:uid=1000,gid=1000,mode=700','--tmpfs','/tmp:mode=1777',
         '-v',str(ipc)+':/ipc','--entrypoint','sh']
    for env in ['N8N_LISTEN_ADDRESS=127.0.0.1','N8N_DIAGNOSTICS_ENABLED=false','N8N_VERSION_NOTIFICATIONS_ENABLED=false',
                'N8N_TEMPLATES_ENABLED=false','N8N_PERSONALIZATION_ENABLED=false','N8N_PUBLIC_API_DISABLED=true',
                'N8N_DISABLE_UI=true','N8N_COMMUNITY_PACKAGES_ENABLED=false','N8N_LOG_LEVEL=error','N8N_RUNNERS_ENABLED=false',
                'N8N_ENFORCE_SETTINGS_FILE_PERMISSIONS=true','N8N_BLOCK_ENV_ACCESS_IN_NODE=true']:
        cmd+=['-e',env]
    cmd+=['n8nio/n8n:2.49.9','-c','exec sleep 86400']
    if '--refresh' in sys.argv:
        mounts=json.loads(subprocess.check_output(['docker','inspect',name]))[0]['Mounts']
        assert any(m['Source']==str(ipc) and m['Destination']=='/ipc' for m in mounts)
        subprocess.run(['docker','restart','-t','2',name],check=True)
    else:
        subprocess.run(cmd,check=True)
    bundle=create(*recover(Path(sys.argv[2])),root)
    # Only the webhook path is accessible on the owner-only Unix socket.
    js="""const http=require('http'),fs=require('fs');
    const socket='/ipc/n8n.sock'; if(fs.existsSync(socket))fs.unlinkSync(socket);
    http.createServer((req,res)=>{
      if(req.method!=='POST'||req.url!=='/webhook/lam3i-private-restore-a'){res.writeHead(403);return res.end();}
      const relay=http.request({host:'127.0.0.1',port:5678,path:req.url,method:'POST',
        headers:{'content-type':'application/json','x-lam3i-runner':req.headers['x-lam3i-runner']||''}},r=>{
        res.writeHead(r.statusCode,{'content-type':r.headers['content-type']||'text/plain'});r.pipe(res);});
      relay.on('error',()=>{res.writeHead(503);res.end()});req.pipe(relay)
    }).listen(socket,()=>fs.chmodSync(socket,0o600));"""
    bundle['proxy']=js
    subprocess.run(['docker','exec','-i',name,'node','-e',"""const fs=require('fs'),d=JSON.parse(fs.readFileSync(0,'utf8'));
    for (const [k,v] of Object.entries(d)) fs.writeFileSync('/tmp/'+k,k==='proxy'?v:JSON.stringify(v),{mode:0o600})"""],input=json.dumps(bundle).encode(),check=True)
    subprocess.run(['docker','exec','-d',name,'sh','-c','''set -e
    umask 077
    exec >/tmp/qa.log 2>&1
    n8n import:credentials --input=/tmp/credentials
    rm /tmp/credentials
    n8n import:workflow --input=/tmp/workflow
    n8n publish:workflow --id=lam3iTestOnly001
    node /tmp/proxy &
    exec n8n start'''],check=True)
