"""Adapt verified source copies only. Never write into a mounted release."""
from hashlib import sha256
from pathlib import Path
import sys

base, target = map(Path, sys.argv[1:])
target.mkdir(mode=0o700, exist_ok=False)
def read(name, digest):
    data = (base/name).read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError('review changed release before applying adapter')
    return data.decode()

auth = read('auth.py','b4453749518aeb40ccfe1f5bf99cc535d4d861544c6f1515ce21c0a42e29621c')
web = read('serve.py','4a29516d512796155e3e5df8f6372569ec60a85b592ad08ebf70cbf4f23786b4')
gateway = read('gateway.py','035e94f2fca6d3bad9f788ae43988a1df43f6467cb749a000f873d128406bb74')
web = web[:web.index('    @app.get("/")')] + '''
    from flask import send_from_directory
    @app.get("/")
    @app.get("/<filename>")
    def asset(filename="index.html"):
        if filename not in {"index.html", "client.js", "manifest.json", "sw.js",
                            "icon-192.png", "icon-512.png", "LAM3I_App_Logo.png",
                            "LAM3I_Mobile_Icon_1024.png"}:
            return g.DENY
        return send_from_directory(UI, filename, conditional=False)

''' + web[web.index('    @app.post("/api/'):]
web = web.replace('COOKIE = ', 'UI = "/ui"\nCOOKIE = ')
# Keep a short auth timeout. Allow the chat path time for inference.
web = web.replace('conn.sock.settimeout(5)', 'conn.sock.settimeout(50 if path in ("/chat", g.HOOK) else 5)')
web = web.replace('[], [], 12)', '[], [], 55)').replace('channel_timeout=10','channel_timeout=60')
gateway = gateway.replace('data["message"] not in MESSAGES','not valid_message(data["message"])')
gateway = gateway.replace('body["message"] not in MESSAGES','not valid_message(body["message"])')
gateway = gateway.replace('separators=(",", ":")','ensure_ascii=False, separators=(",", ":")')
gateway = gateway.replace('return public_reply(reply, alias, body["message"])','''if not shape(reply, "output") or not valid_answer(reply["output"]):
            return DOWN
        return reply''')
gateway = gateway[:gateway.index('# Independent client vocabulary')] + '''
def valid_message(value):
    return isinstance(value, str) and 0 < len(value) <= 500 and value.strip() and value.isprintable()


def valid_answer(value):
    return (isinstance(value, str) and value.strip() and len(encode({"output":value})) <= LIMIT
            and all(c.isprintable() or c in "\\n\\r\\t" for c in value))


''' + gateway[gateway.index('def application()'):]
gateway = gateway.replace('def runner(bridge, clock=time.time):','def runner(bridge, clock=time.time, approved_query=None):')
gateway = gateway.replace('return {"output": model(data["tenant"], data["message"])}','''alias, message = data["tenant"], data["message"]
        if alias == "demo-a" and approved_query is not None:
            output = approved_query(data["subject"], message)
        elif message in MESSAGES:
            output = model(alias, message)
        else:
            output = "بيانات تجريبية فقط — " + model(alias, "list leads")
        if not valid_answer(output):
            return DOWN
        return {"output": output}''')
for name,source in [('gateway.py',gateway),('serve.py',web),('auth.py',auth)]:
    compile(source,name,'exec')
    (target/name).write_text(source)
