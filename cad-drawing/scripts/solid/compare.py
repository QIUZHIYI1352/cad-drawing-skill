"""Create an offline sensitivity worksheet from a verified F-series release."""
from pathlib import Path
import json,sys,hashlib
def generate(root,dest):
    manifest=json.loads((root/'manifest.json').read_text())
    if manifest['state']!='PASS':raise ValueError('须先复核放行')
    def get(k):
        b=(root/k).read_bytes()
        if hashlib.sha256(b).hexdigest()!=manifest['sha256'][k]:raise ValueError('源文件变更')
        return json.loads(b)
    data=get('strength.json')
    cfg=get('load-case.json')
    state={'power':cfg['power_kW'],'speed':get('engineering.json')['input_rpm'],'service':cfg['service'],
           'revision':get('parameters.json')['revision'],'checks':data['checks']}
    page=(Path(__file__).resolve().parents[2]/'assets'/'sensitivity.html').read_text()
    with dest.open('x',encoding='utf8') as f:
        f.write(page.replace('__BASELINE__',json.dumps(state,ensure_ascii=False).replace('<',r'\u003c')))
if __name__=='__main__':generate(Path(sys.argv[1]),Path(sys.argv[2]))
