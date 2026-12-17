"""Generate one short-lived sign-in code over the existing SSH session."""
import os,secrets,hashlib,time
from pathlib import Path
os.umask(0o077)
p=Path.home()/'.local/share/lam3i-trial/private'
code=secrets.token_urlsafe(15)
tmp=p/secrets.token_hex(12)
tmp.write_text(hashlib.sha256(code.encode()).hexdigest())
tmp.replace(p/'login')
print('http://lam3i-owner.localhost:9451/    One-use owner code (5 min):',code,flush=True)
try:
    while True:time.sleep(3600)
except KeyboardInterrupt:pass
