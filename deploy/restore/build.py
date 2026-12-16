"""Generate an isolated release from the original PWA. No service operations."""
import json, re, shutil, sys
from pathlib import Path
from PIL import Image

here = Path(__file__).resolve().parent
repo = here.parents[1]
out = Path(sys.argv[1]).resolve()
out.mkdir(mode=0o700, exist_ok=False)
original = (repo/'index.html').read_text()
page = original.split('  <script>')[0]
page = re.sub(r'''onclick="sendQuick\('([^']+)'\)"''', r'data-question="\1"',page)
for name in ('logout','resetChat','sendMessage'):
    page = page.replace(f'onclick="{name}()"', '' if name=='sendMessage' else f'id="{name}"')
assert page.count('data-question=')==5 and 'onclick' not in page
(out/'index.html').write_text(page+'  <script src="/client.js"></script>\n</body></html>\n')
def portion(start,end):
    return original[original.index(start):original.index(end,original.index(start))]
js = portion('    const loginScreen','    function getAuthUser') + portion('    function addMessage','    function sendQuick')
js += (here/'client.js').read_text()
assert all(x not in js for x in ('localStorage','n8n.cloud','WEBHOOK_URL'))
(out/'client.js').write_text(js)
m = json.loads((repo/'manifest.json').read_text())
m.update(start_url='/',scope='/')
for icon in m['icons']:
    size = int(icon['sizes'].split('x')[0])
    image = Image.open(repo/icon['src'])
    icon['src'] = f'icon-{size}.png'
    image.resize((size,size),Image.Resampling.LANCZOS).save(out/icon['src'])
(out/'manifest.json').write_text(json.dumps(m,ensure_ascii=False,indent=2))
for asset in ['LAM3I_App_Logo.png','LAM3I_Mobile_Icon_1024.png']:
    shutil.copyfile(repo/asset,out/asset)
shutil.copyfile(here/'sw.js',out/'sw.js')
