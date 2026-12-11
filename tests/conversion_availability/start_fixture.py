"""Debug-profile functional app on the NEW synthetic cluster only.
New test logins/CSRF are generated inside that cluster, never copied or printed.
"""
from pathlib import Path
import json,subprocess,hashlib,tarfile,io
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';O=W/'docs/qa/conversion-availability';D=['/usr/local/bin/docker','--context','desktop-linux']
m=json.loads((Q/'FIXTURE74-SOURCE73-availability-des11.json').read_text());meta=json.loads(subprocess.check_output(D+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
assert not(O/'AUTH-NEW-FIXTURE.json').exists()
child=r'''from pathlib import Path
import sys,json,secrets,hashlib
sys.path.insert(0,'/tmp/qa-deps');import psycopg
p=Path('/var/lib/postgresql/return74-bootstrap/auth.private.json');a=json.loads(p.read_text());assert set(a)=={'db_passwords'}
a['csrf_secret']=secrets.token_urlsafe(48);a['web_logins']={}
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 for role,key in [('lajur_pilot_a','a'),('lajur_pilot_b','b')]:
  actor,email=c.execute('SELECT u.id,u.email FROM lajur.prinsipal p JOIN lajur.pengguna u ON u.id=p.pengguna_id WHERE p.role_name=%s',(role,)).fetchone();password=secrets.token_urlsafe(24);salt=secrets.token_hex(16);digest=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),310000).hex()
  assert c.execute('UPDATE lajur.pengguna SET sandi_hash=%s WHERE id=%s',('pbkdf2_sha256$310000$'+salt+'$'+digest,actor)).rowcount==1
  a['web_logins'][key]=dict(email=email,password=password)
p.write_text(json.dumps(a));p.chmod(0o600)
print(json.dumps(dict(status='PASS_NEW_FIXTURE_ONLY_TEST_CREDENTIALS',existing_secret_files_read=False,new_web_logins=2,passwords_printed=False)))
'''
p=subprocess.run(D+['exec','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],capture_output=True,text=True,timeout=20);assert p.returncode==0,p.stderr;proof=json.loads(p.stdout);(O/'AUTH-NEW-FIXTURE.json').write_text(json.dumps(proof,indent=2)+'\n')
archive=O/'runtime-debug.private.tar';assert not archive.exists();raw=subprocess.check_output(D+['cp','lajur-availability-debug-runtime-des11:/build/backend/target/debug/lajur-api','-']);archive.write_bytes(raw);archive.chmod(0o600)
with tarfile.open(fileobj=io.BytesIO(raw))as tf:
 files=[x for x in tf if x.isfile()];assert len(files)==1;binary=tf.extractfile(files[0]).read()
pins={str(p.relative_to(W)):hashlib.sha256(p.read_bytes()).hexdigest()for p in [W/'backend/Cargo.toml',W/'backend/Cargo.lock',*sorted((W/'backend/src').rglob('*.rs'))]}
b=dict(status='PASS_OFFLINE_DEBUG_RUNTIME_BUILD',pins=pins,binary_archive=str(archive.resolve()),binary_archive_sha256=hashlib.sha256(raw).hexdigest(),binary_sha256=hashlib.sha256(binary).hexdigest(),profile='debug functional QA, not production performance')
(Q/'AVAILABILITY-RUNTIME-BUILD.json').write_text(json.dumps(b,indent=2)+'\n')
f=dict(status='PASS_TYPESCRIPT_AND_VITE_BUILD',pins={str(p.relative_to(W)):hashlib.sha256(p.read_bytes()).hexdigest()for p in [W/'frontend/package-lock.json',*sorted((W/'frontend/src').rglob('*'))]if p.is_file()},dist_pins={str(p.relative_to(W/'frontend/dist')):hashlib.sha256(p.read_bytes()).hexdigest()for p in (W/'frontend/dist').rglob('*')if p.is_file()})
(Q/'AVAILABILITY-FRONTEND-BUILD.json').write_text(json.dumps(f,indent=2)+'\n')
template=W/'tests/direct_return74/start_runtime.py';source=template.read_text()
for old,new in [('FIXTURE74-SOURCE73-system1.json','FIXTURE74-SOURCE73-availability-des11.json'),('HTTP74-RUNTIME-START.json','HTTP-AVAILABILITY-RUNTIME.json'),("next(Q.glob('RUNTIME74-ARM64-*.json'))","(Q/'AVAILABILITY-RUNTIME-BUILD.json')"),('PASS_OFFLINE_PRODUCTION_RUNTIME_BUILD','PASS_OFFLINE_DEBUG_RUNTIME_BUILD'),("next(Q.glob('FRONTEND74-BUILD-*.json'))","(Q/'AVAILABILITY-FRONTEND-BUILD.json')"),("profile='production release unchanged'","profile='debug functional fixture only; no production latency claim'")]:
 assert source.count(old)==1;source=source.replace(old,new,1)
needle="x=subprocess.run(d+['exec','-i',cid,'/usr/local/bin/python','-B','-c',child]"
add="child=child.replace(\"env.update(flags);\",\"env.update(flags);env['LAJUR_SYSTEM_PASSWORDS_JSON']=json.dumps({k:v for k,v in auth['db_passwords'].items()if k.startswith('lajur_sistem_')});\")\n"
assert source.count(needle)==1;source=source.replace(needle,add+needle,1)
exec(compile(source,str(template),'exec'),{'__file__':str(template),'__name__':'__main__'})
