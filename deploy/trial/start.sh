#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
D=$HOME/.local/share/lam3i-trial
M=$HOME/.local/share/lam3i-demo
A=sha256:9678934ddba8ba90cedaad1183fb9f9a830b241f9ee6bb3362320ed05952764f
install -m 600 admin.py submit.js owner.html data.py web.py answers.py template.xlsx "$D/code/"
install -m 600 owner.py "$D/"
sed -i "s/lam3i-private-/lam3i-trial-/g" "$D/ui/sw.js"
docker network create lam3i-trial-customer
docker network create lam3i-trial-owner
opts=(--restart unless-stopped --user 1000:1000 --cap-drop=ALL --security-opt no-new-privileges --pids-limit 80 --cpus=1 --log-opt max-size=2m --log-opt max-file=2 --tmpfs /tmp:mode=1777,size=24m --read-only -v "$D/code:/code:ro" -v "$D/deps:/deps:ro" -e PYTHONPATH=/deps --entrypoint python)
docker run -d --name lam3i-trial-owner "${opts[@]}" --network lam3i-trial-owner --memory=384m -p 127.0.0.1:9451:9451 -v "$D/db:/db" -v "$D/private:/private" -v "$M/google:/google:ro" "$A" -B /code/admin.py
docker run -d --name lam3i-trial-web "${opts[@]}" --network lam3i-trial-customer --memory=512m -p 127.0.0.1:9450:9450 -e TRIAL_HOST=trial-lam3i.172-238-105-230.sslip.io -v "$D/db:/db:ro" -v "$D/ui:/ui:ro" -v "$M/accept/ipc:/ipc:ro" -v "$M/accept/header:/header:ro" "$A" -B /code/web.py
