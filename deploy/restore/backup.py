"""Online snapshot of LAM3I only. Run as the deployment owner from repo root."""
import hashlib, json, os, secrets, sqlite3, subprocess, tempfile
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

os.umask(0o077)
dest = Path.home() / "backups/lam3i-n8n"
keys = Path.home() / ".config/lam3i-recovery"
for directory in (dest, keys):
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
tag = secrets.token_hex(8)
key = keys / (tag + ".key")
archive = dest / (tag + ".aes")
node = """
const fs=require('fs'), sql=require('node:sqlite'), dir='/home/node/.n8n/';
const db=new sql.DatabaseSync(dir+'database.sqlite',{readOnly:true});
const target=fs.mkdtempSync('/tmp/lam3i-')+'/snapshot';
(async()=>{try{
 await sql.backup(db,target);
 const config=JSON.parse(fs.readFileSync(dir+'config'));
 if(process.env.N8N_ENCRYPTION_KEY && config.encryptionKey!==process.env.N8N_ENCRYPTION_KEY)throw Error('key mismatch');
 process.stdout.write(JSON.stringify({config,db:fs.readFileSync(target).toString('base64')}));
}finally{db.close();fs.rmSync(target,{force:true});fs.rmdirSync(require('path').dirname(target))}})()
"""
import base64
snapshot = json.loads(subprocess.check_output(['docker','exec','lam3i-n8n-n8n-1','node','-e',node]))
snapshot['env'] = Path('deploy/n8n/.env').read_text()
snapshot['compose'] = Path('deploy/n8n/compose.yaml').read_text()
assert snapshot['config']['encryptionKey'] in snapshot['env']
with key.open('xb') as f:
    f.write(AESGCM.generate_key(256))
nonce = os.urandom(12)
with archive.open('xb') as f:
    f.write(nonce + AESGCM(key.read_bytes()).encrypt(nonce,json.dumps(snapshot).encode(),None))
data = archive.read_bytes()
restored = json.loads(AESGCM(key.read_bytes()).decrypt(data[:12],data[12:],None))
assert restored == snapshot
with tempfile.TemporaryDirectory(dir='/dev/shm') as tmp:
    path = Path(tmp)/'restore.sqlite'
    path.write_bytes(base64.b64decode(restored['db']))
    db = sqlite3.connect('file:'+str(path)+'?immutable=1',uri=True)
    assert db.execute('pragma integrity_check').fetchall()==[('ok',)]
    assert not db.execute('pragma foreign_key_check').fetchall()
    credentials = dict(db.execute('select id,type from credentials_entity where length(data)>0'))
    print('credentials',len(credentials))
    for name,nodes,active in db.execute('select name,nodes,active from workflow_entity'):
        print(name,len(json.loads(nodes)),active)
        for n in json.loads(nodes):
            for kind,ref in n.get('credentials',{}).items():
                assert credentials[ref['id']]==kind
    for table,name in db.execute('select id,name from data_table'):
        assert table.isalnum()
        print(name,db.execute('select count(*) from data_table_user_'+table).fetchone())
    db.close()
print('verified',archive.name,hashlib.sha256(data).hexdigest())
