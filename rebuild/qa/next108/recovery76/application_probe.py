"""Execute image-extracted app GET against real owned PG fixture.
Only DB connection seam is local-peer provisioning; no production TLS override.
Native session, membership, tenant, metadata and canonical reader are real.
Does NOT prove real web-container user/TLS/Rust HTTP or worker startup.
"""
import asyncio,hashlib,json,os,sys
from pathlib import Path
assert os.getenv('LAJUR_NATIVE_SCOPE')=='OWNED_ACTIONS_SOCKET_ONLY'and os.getenv('GITHUB_RUN_ID','').isdigit()and os.geteuid()!=0
assert not any(k.startswith('RAILWAY_')for k in os.environ)
profile,config=sys.argv[1:];profile=Path(profile).resolve();assert profile.parent==Path('/qa108/profiles')and profile.name in('normal','recovery')
value=json.loads(Path(config).read_text());token=value['token'];company=value['company'];asset=value['asset']
os.environ.update(LAJUR_POSTING_ENABLED='1',LAJUR_ASET_TETAP_ENABLED='1',LAJUR_ASET_TETAP_WRITE_ENABLED='1',LAJUR_ASET_SUSUT_ENABLED='1',LAJUR_PUBLIC_HOST='recovery-fixture.up.railway.app',LAJUR_CSRF_SECRET=value['secret'],LAJUR_FRONTEND_DIST=str(profile/'frontend/dist'))
sys.path[:0]=[str(profile),'/qa108/src/rebuild/qa/startup108']
import psycopg
from psycopg import sql
from app import db
# Same genuine A/B/identity session authorization seam as approved native
# factories. No role grants, mocked readiness result or network endpoint.
def connection(role):
 assert role in('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity')
 c=psycopg.connect(host='/var/run/postgresql',dbname='postgres',user='postgres',connect_timeout=3)
 c.execute(sql.SQL('SET SESSION AUTHORIZATION {}').format(sql.Identifier(role)));c.commit();return c
db.identitas=lambda:connection('lajur_pilot_identity');db.perusahaan=connection
from app.main import app
from app import frontend_assets
entry=frontend_assets.artifact('src/asset-adjustment/main.tsx');assert entry is not None
async def get():
 sent=[];complete=asyncio.Event();received=False
 async def receive():
  nonlocal received
  if not received:received=True;return dict(type='http.request',body=b'',more_body=False)
  await complete.wait();return dict(type='http.disconnect')
 async def send(message):
  sent.append(message)
  if message['type']=='http.response.body'and not message.get('more_body',False):complete.set()
 scope=dict(type='http',asgi=dict(version='3.0'),http_version='1.1',method='GET',scheme='https',path='/aset-tetap/'+asset,raw_path=('/aset-tetap/'+asset).encode(),query_string=b'',root_path='',headers=[(b'host',b'recovery-fixture.up.railway.app'),(b'cookie',('lajur_session='+token).encode())],client=('127.0.0.1',12345),server=('recovery-fixture.up.railway.app',443))
 await asyncio.wait_for(app(scope,receive,send),10)
 status=next(x['status']for x in sent if x['type']=='http.response.start');body=b''.join(x.get('body',b'')for x in sent if x['type']=='http.response.body').decode()
 assert status==200,'Image-extracted app read status '+str(status)
 # Human-facing canonical book value must survive both profile changes.
 expected='<dt>Nilai buku</dt><dd>Rp700.000,00</dd>'
 assert expected in body,'Canonical adjusted book value not displayed'
 assert value['name']in body,'Actual same-tenant asset not rendered'
 print('NEXT110_RECOVERY_APP_READ='+json.dumps(dict(profile=profile.name,status=status,book_minor=70000000,asset_static_entry=entry[0],session_and_tenant='REAL_SYNTHETIC_SESSION_MEMBERSHIP_RRRO',limits=['Connection seam is owned local peer fixture, not production TLS','Not real Rust HTTP or container startup user'])),flush=True)
asyncio.run(get())
