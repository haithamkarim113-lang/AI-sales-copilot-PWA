"""Owner-local QA Desktop authorization. Default is offline. No SSH or import."""
import base64
import ctypes as ct
import hashlib
import hmac
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
import socket
import ssl
import sys
import time
from urllib.parse import parse_qs, urlencode, urlsplit

SCOPE = 'https://www.googleapis.com/auth/spreadsheets.readonly'
AUTH = 'https://accounts.google.com/o/oauth2/v2/auth'
TOKEN = 'https://oauth2.googleapis.com/token'


def require(ok):
    if not ok:
        raise ValueError()


def desktop(raw):
    require(len(raw) < 65536)
    cfg = json.loads(raw)
    require(set(cfg) == {'installed'})
    c = cfg['installed']
    require(c['client_id'].endswith('.apps.googleusercontent.com') and c['client_secret'])
    require(c['token_uri'] == TOKEN and c['auth_uri'] in
            (AUTH, 'https://accounts.google.com/o/oauth2/auth'))
    require('http://localhost' in c['redirect_uris'])
    return c


def authorization(client, redirect, state, verifier):
    digest = hashlib.sha256(verifier.encode('ascii')).digest()
    challenge = base64.urlsafe_b64encode(digest).decode().rstrip('=')
    return AUTH + '?' + urlencode(dict(client_id=client['client_id'],
        redirect_uri=redirect, response_type='code', scope=SCOPE, state=state,
        code_challenge_method='S256', code_challenge=challenge,
        access_type='offline', prompt='select_account consent',
        include_granted_scopes='false'))


def callback(path, state):
    require(path.startswith('/?') and len(path) < 8192)
    query = parse_qs(urlsplit(path).query, keep_blank_values=True, max_num_fields=16)
    require(len(query['state']) == 1 and hmac.compare_digest(query['state'][0], state))
    require('error' not in query and len(query['code']) == 1 and query['code'][0])
    return query['code'][0]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        require(self.headers.get_all('Host') == [self.server.authority])
        self.server.code = callback(self.path, self.server.state)
        self.send_response(200)
        self.send_header('Content-Type', 'text/plain')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'none'")
        self.end_headers()
        self.wfile.write(b'Return to PowerShell to check the result. Close this tab.')


class Loopback(HTTPServer):
    allow_reuse_address = False

    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        # Avoid HTTPServer's hostname lookup.
        self.socket.bind(self.server_address)
        self.server_address = self.socket.getsockname()

    def handle_error(self, request, client_address):
        pass  # Never log callback contents.

    def get_request(self):
        conn, peer = super().get_request()
        conn.settimeout(3)
        return conn, peer


def consent(client):
    verifier = secrets.token_urlsafe(64)
    with Loopback(('127.0.0.1', 0), Handler) as server:
        server.state = secrets.token_urlsafe(32)
        server.authority = '127.0.0.1:' + str(server.server_address[1])
        redirect = 'http://' + server.authority + '/'
        server.code = None
        server.timeout = 180
        deadline = time.monotonic() + server.timeout
        os.startfile(authorization(client, redirect, server.state, verifier))
        server.handle_request()
        require(server.code and time.monotonic() <= deadline)
    body = urlencode(dict(client_id=client['client_id'], client_secret=client['client_secret'],
                          code=server.code, code_verifier=verifier, redirect_uri=redirect,
                          grant_type='authorization_code'))
    conn = http.client.HTTPSConnection('oauth2.googleapis.com', timeout=20,
                                       context=ssl.create_default_context())
    try:
        conn.request('POST', '/token', body, {'Content-Type': 'application/x-www-form-urlencoded'})
        res = conn.getresponse()
        require(res.status == 200 and res.getheader('Content-Type', '').startswith('application/json'))
        return validate(json.loads(res.read(65536)))
    finally:
        conn.close()


def validate(token):
    require(token['scope'].split() == [SCOPE] and token['token_type'].lower() == 'bearer')
    require(token['refresh_token'] and token['access_token'] and int(token['expires_in']) > 0)
    return token


class Blob(ct.Structure):
    _fields_ = [('size', ct.c_uint32), ('data', ct.c_void_p)]


def dpapi(data, decrypt=False):
    buf = ct.create_string_buffer(data)
    source = Blob(len(data), ct.addressof(buf))
    dest = Blob()
    api = ct.windll.crypt32
    fn = api.CryptUnprotectData if decrypt else api.CryptProtectData
    require(fn(ct.byref(source), None, None, None, None, 1, ct.byref(dest)))
    try:
        return ct.string_at(dest.data, dest.size)
    finally:
        ct.memset(dest.data, 0, dest.size)
        ct.windll.kernel32.LocalFree(ct.c_void_p(dest.data))


def main():
    require(os.name == 'nt' and sys.version_info >= (3, 11))
    require(sys.argv[1:] in ([], ['--check'], ['--authorize']))
    from tkinter import Tk, filedialog
    root = Tk()
    root.withdraw()
    try:
        path = filedialog.askopenfilename(title='Choose the NEW QA Desktop JSON only',
                                          filetypes=[('Desktop client', '*.json')])
    finally:
        root.destroy()
    require(path and not path.startswith(('//', chr(92)*2)))
    with open(path, 'rb') as f:
        client = desktop(f.read(65536))
    # Owner must compare these locally. Never display client secrets or tokens.
    require(client['project_id'].isascii() and client['project_id'].replace('-', '').isalnum())
    print('Local project ID (keep private)', client['project_id'])
    sample = secrets.token_bytes(32)
    require(dpapi(dpapi(sample), True) == sample)
    folder = Path(os.environ['LOCALAPPDATA']) / 'LAM3I-QA'
    target = folder / 'grant.dpapi'
    require(not target.exists())
    if sys.argv[1:] != ['--authorize']:
        print('PASS offline Desktop JSON and current-user DPAPI. No consent or transfer.')
        return
    require(input('After approval, verify QA project and synthetic workbook. Type QA ONLY to continue: ') == 'QA ONLY')
    folder.mkdir(exist_ok=True)
    token = consent(client)
    payload = json.dumps(dict(clientId=client['client_id'], clientSecret=client['client_secret'],
                              oauthTokenData=token, customScopes=True, enabledScopes=SCOPE)).encode()
    encrypted = dpapi(payload)
    require(dpapi(encrypted, True) == payload)
    with target.open('xb') as f:
        f.write(encrypted)
    require(target.read_bytes() == encrypted)
    print('Saved current-user encrypted QA grant locally. No transfer or import.')


if __name__ == '__main__':
    try:
        main()
    except (Exception, KeyboardInterrupt):
        sys.exit('Stopped. Check local file, approval, scope, timeout and existing output. Do not share private details.')
