#!/bin/bash
# New HTTPS-only owner process. Existing SSH console and customer app stay running.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
D=$HOME/.local/share/lam3i-trial
M=$HOME/.local/share/lam3i-demo
A=sha256:9678934ddba8ba90cedaad1183fb9f9a830b241f9ee6bb3362320ed05952764f
mkdir -p "$D"/{remote,auth}
install -m 600 admin.py remote.py owner.html submit.js data.py template.xlsx "$D/remote/"
python3 - "$D/auth" <<'PY'
import os,hashlib,base64,secrets,sys
from pathlib import Path
p=Path(sys.argv[1])
if not (p/'key').exists():
    if any(p.iterdir()):sys.exit('Existing account files found')
    (p/'key').write_bytes(base64.urlsafe_b64encode(os.urandom(32)))
    code=secrets.token_urlsafe(32)
    (p/'invite.hash').write_text(hashlib.sha256(code.encode()).hexdigest())
    (p/'SETUP.txt').write_text(code+'\n')
PY
docker run -d --name lam3i-trial-https-owner --restart unless-stopped --user 1000:1000 \
  --network lam3i-trial-owner --cap-drop=ALL --security-opt no-new-privileges --pids-limit 80 --cpus=1 --memory=384m \
  --log-opt max-size=2m --log-opt max-file=2 --tmpfs /tmp:mode=1777,size=24m --read-only \
  -p 127.0.0.1:9452:9451 -v "$D/remote:/code:ro" -v "$D/deps:/deps:ro" -v "$D/auth:/auth" \
  -v "$D/db:/db" -v "$M/google:/google:ro" -e TRIAL_OWNER_HOST=admin-lam3i.172-238-105-230.sslip.io \
  -e PYTHONPATH=/deps --entrypoint python "$A" -B /code/admin.py
