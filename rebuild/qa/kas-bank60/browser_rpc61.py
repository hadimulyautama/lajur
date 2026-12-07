"""QA-only request bridge to ASGI inside the networkless synthetic container."""
from local_http61 import factory
from pg59_fixture import connect
from app import web
from fastapi.testclient import TestClient
from pathlib import Path
import json,sys,secrets,base64,os
app=factory();authpath=Path('/tmp/kasbank60')/'browser-auth.private.json'
if sys.argv[1:] == ['init']:
 if authpath.exists():raise RuntimeError('Browser auth exists; inspect before repeating')
 token,csrf=secrets.token_urlsafe(36),secrets.token_urlsafe(36)
 with connect()as c:
  actor,company=c.execute("SELECT pengguna_id,perusahaan_id FROM lajur.prinsipal WHERE role_name='lajur_pilot_a'").fetchone()
  c.execute("INSERT INTO lajur.sesi VALUES(%s,%s,%s,%s,now()+interval '1hour')",(web._hash(token),actor,company,web._hash(csrf)))
 authpath.write_text(json.dumps(dict(token=token,csrf=csrf)));authpath.chmod(0o600);print('SYNTHETIC_BROWSER_AUTH_READY');raise SystemExit
request=json.load(sys.stdin);auth=json.loads(authpath.read_text());path=request['path']
if not path.startswith('/kas-bank/1130/rekonsiliasi'):raise RuntimeError('Bridge is limited to candidate reconciliation')
client=TestClient(app,base_url='https://kas-bank-fixture.up.railway.app',follow_redirects=False);client.cookies.set('lajur_session',auth['token']);client.cookies.set('lajur_csrf',auth['csrf'])
headers={'host':'kas-bank-fixture.up.railway.app'}
for name in ('content-type','accept'):
 if name in request['headers']:headers[name]=request['headers'][name]
if request['method']=='POST':
 if request['headers'].get('origin')!='http://127.0.0.1:18875':raise RuntimeError('Local synthetic browser origin required')
 headers['origin']='https://kas-bank-fixture.up.railway.app'
r=client.request(request['method'],path,content=base64.b64decode(request['body']),headers=headers)
print(json.dumps(dict(status=r.status_code,headers={k:v for k,v in r.headers.items()if k in ('content-type','location','cache-control')},body=base64.b64encode(r.content).decode())))
