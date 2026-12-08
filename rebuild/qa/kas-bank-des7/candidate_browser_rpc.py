"""QA-only ASGI bridge for the whole candidate composition, not hosted."""
from candidate_app import factory,socket
from readiness_rehearsal import OUT,snap,setup
from app import web
from fastapi.testclient import TestClient
import json,sys,secrets,base64
case=json.loads((OUT/'browser-case.json').read_text());authfile=OUT/'candidate-browser-auth.private.json'
if sys.argv[1:]==['init']:
 if authfile.exists():raise RuntimeError('Auth exists; do not repeat')
 token,csrf=secrets.token_urlsafe(36),secrets.token_urlsafe(36)
 with socket('postgres')as c:
  actor,company=c.execute("SELECT pengguna_id,perusahaan_id FROM lajur.prinsipal WHERE role_name='lajur_pilot_a'").fetchone();c.execute("INSERT INTO lajur.sesi VALUES(%s,%s,%s,%s,now()+interval '2hour')",(web._hash(token),actor,company,web._hash(csrf)))
 authfile.write_text(json.dumps(dict(token=token,csrf=csrf)));authfile.chmod(0o600)
 with socket('postgres')as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY');setup(c);v=snap(c,148)
 (OUT/'candidate-browser-before.private.json').write_text(json.dumps(v,default=str));(OUT/'browser-mode').write_text('write');print('CANDIDATE_BROWSER_READY');raise SystemExit
req=json.load(sys.stdin);auth=json.loads(authfile.read_text());mode=(OUT/'browser-mode').read_text().strip()
if req['method']not in('GET','POST')or not req['path'].startswith(('/kas-bank','/jurnal/','/akun/','/health')):raise RuntimeError('Candidate bridge scope only')
c=TestClient(factory(writes=mode=='write'),base_url='https://kas-bank-fixture.up.railway.app',follow_redirects=False);c.cookies.set('lajur_session',auth['token']);c.cookies.set('lajur_csrf',auth['csrf']);headers={'host':'kas-bank-fixture.up.railway.app'}
for name in('content-type','accept'):
 if name in req['headers']:headers[name]=req['headers'][name]
if req['method']=='POST':
 if req['headers'].get('origin')!='http://127.0.0.1:18875':raise RuntimeError('Local candidate origin only')
 headers['origin']='https://kas-bank-fixture.up.railway.app'
r=c.request(req['method'],req['path'],headers=headers,content=base64.b64decode(req['body']))
print(json.dumps(dict(status=r.status_code,headers={k:v for k,v in r.headers.items()if k in('content-type','location','cache-control')},body=base64.b64encode(r.content).decode())))
