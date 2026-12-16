"""Only decrypt the two QA provider credentials, never log secrets."""
from verify import recover
import base64, json, hashlib
from pathlib import Path

def credentials(db,key):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from cryptography.hazmat.primitives.padding import PKCS7
    for kind,data in db.execute("select type,data from credentials_entity where type in ('googleSheetsOAuth2Api','groqApi')"):
        blob = base64.b64decode(data)
        assert blob.startswith(b'Salted__')
        material = previous = b''
        for _ in range(3):
            previous = hashlib.md5(previous + key.encode() + blob[8:16]).digest()
            material += previous
        dec = Cipher(algorithms.AES(material[:32]), modes.CBC(material[32:])).decryptor()
        pad = PKCS7(128).unpadder()
        fields = json.loads(pad.update(dec.update(blob[16:])+dec.finalize()) + pad.finalize())
        yield kind,fields

def approved_sheet(root):
    sheet=(root/'sheet-id').read_text().strip()
    if hashlib.sha256(sheet.encode()).hexdigest()!='bda2360efa558c2c3457e632fb96d90300d37f69a21f1611c748edb87d177b72':
        raise ValueError('unapproved sheet')
    return sheet

if __name__ == '__main__':
    import http.client, urllib.parse, sys
    def request(host, path, body=None, headers=None):
        c=http.client.HTTPSConnection(host,timeout=15)
        try:
            c.request('POST' if body else 'GET',path,body,headers or {})
            res=c.getresponse()
            print(host, res.status,flush=True)
            data=json.loads(res.read())
            if res.status!=200:
                print('provider error',data.get('error',{}).get('code') if isinstance(data.get('error'),dict) else data.get('error'))
                return {}
            return data
        finally:
            c.close()
    SHEET=approved_sheet(Path(sys.argv[2]).parent)
    fields=dict(credentials(*recover(Path(sys.argv[1]))))
    g=fields['googleSheetsOAuth2Api']
    token=request('oauth2.googleapis.com','/token',urllib.parse.urlencode(dict(client_id=g['clientId'],client_secret=g['clientSecret'],refresh_token=g['oauthTokenData']['refresh_token'],grant_type='refresh_token')),{'Content-Type':'application/x-www-form-urlencoded'})
    if token.get('access_token'):
        rows=request('sheets.googleapis.com',f'/v4/spreadsheets/{SHEET}/values/Leads!A1:L25',headers={'Authorization':'Bearer '+token['access_token']}).get('values',[])
        print('exact approved dataset',rows==json.loads(Path(sys.argv[2]).read_text()))
    chat=request('api.groq.com','/openai/v1/chat/completions',json.dumps({'model':'openai/gpt-oss-20b','messages':[{'role':'user','content':'Answer just OK'}],'max_completion_tokens':256}),{'Authorization':'Bearer '+fields['groqApi']['apiKey'],'Content-Type':'application/json','User-Agent':'LAM3I-QA/1'})
    print('model reply',bool(chat.get('choices')))
