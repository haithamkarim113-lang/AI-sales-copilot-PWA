"""Read-only, in-memory recovery check. Never print secret values or customer records."""
import base64, hashlib, json, sqlite3, sys
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

def recover(path):
    key = Path.home()/'.config/lam3i-recovery'/(path.stem+'.key')
    data = path.read_bytes()
    obj = json.loads(AESGCM(key.read_bytes()).decrypt(data[:12], data[12:], None))
    db = sqlite3.connect(':memory:')
    raw = bytearray(base64.b64decode(obj['db']))
    # SQLite's deserialize API needs rollback mode on a standalone WAL snapshot.
    raw[18:20] = b'\1\1'
    db.deserialize(bytes(raw))
    db.execute('pragma query_only=ON')
    assert db.execute('pragma integrity_check').fetchall()==[('ok',)]
    assert not db.execute('pragma foreign_key_check').fetchall()
    return db, obj['config']['encryptionKey']

if __name__ == '__main__':
    db, key = recover(Path(sys.argv[1]))
    for name,nodes,edges in db.execute('select name,nodes,connections from workflow_entity'):
        print(name,len(json.loads(nodes)), 'cloud references', (nodes+edges).count('n8n.cloud'))

    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.primitives.padding import PKCS7
    for kind,data in db.execute('select type,data from credentials_entity'):
        blob = base64.b64decode(data)
        assert blob.startswith(b'Salted__')
        material = previous = b''
        for _ in range(3):
            previous = hashlib.md5(previous + key.encode() + blob[8:16]).digest()
            material += previous
        dec = Cipher(algorithms.AES(material[:32]), modes.CBC(material[32:])).decryptor()
        pad = PKCS7(128).unpadder()
        fields = json.loads(pad.update(dec.update(blob[16:])+dec.finalize()) + pad.finalize())
        print(kind, 'decrypted', bool(fields), 'OAuth token present',bool(fields.get('oauthTokenData')) if 'OAuth' in kind else 'N/A')
