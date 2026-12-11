"""Inspect the acknowledged create without resubmission after a QA assertion."""
from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-api1.json').read_text());r=json.loads((Q/'API74-LIFECYCLE-RESUME1.json').read_text());assert list(r['steps'])==['create_preview','create']and r['intents'][0]['status']=='COMMIT_ACK_OBSERVED';o=Q/'API74-CREATE-ACK-GENUINE-ROLE-READBACK.json';assert not o.exists();cmd=r['intents'][0]['command'];src=json.loads((Q/'UNBILLED74-SOURCE-JOURNEY-v3.json').read_text())
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''from pathlib import Path
import sys,json
sys.path.insert(0,'/tmp/qa-deps');import psycopg
p=json.load(sys.stdin)
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 c.execute('SET TRANSACTION READ ONLY')
 stock=c.execute('SELECT coalesce(sum(perubahan_jumlah),0)::text,coalesce(sum(perubahan_nilai),0)::text FROM lajur.peristiwa_stok WHERE(perusahaan_id,produk_id)=(%s,%s)',(p['company'],p['product'])).fetchone()
 e=c.execute('SELECT id::text,akar_id::text,revisi,snapshot FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(%s,%s)',(p['company'],p['request'])).fetchone();assert e
 s=e[3];items=s['item'];h=c.execute('SELECT hpp_minor,neto_minor,referensi FROM lajur.retur_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(%s,%s)',(p['company'],e[0])).fetchone()
 movements=c.execute('SELECT snapshot FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(%s,%s)',(p['company'],e[0])).fetchall()
 owner_stock=stock
 auth=json.loads(Path('/var/lib/postgresql/return74-bootstrap/auth.private.json').read_text())
 with psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_a',password=auth['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem')as a:
  a.execute('SET TRANSACTION READ ONLY');identity=a.execute('SELECT session_user,current_user,k.perusahaan_id::text FROM lajur.konteks()k').fetchone();assert identity==('lajur_pilot_a','lajur_pilot_a',p['company']);stock=a.execute('SELECT coalesce(sum(perubahan_jumlah),0)::text,coalesce(sum(perubahan_nilai),0)::text FROM lajur.peristiwa_stok WHERE(perusahaan_id,produk_id)=(%s,%s)',(p['company'],p['product'])).fetchone()
 print(json.dumps(dict(status='PASS_ACK_GENUINE_ROLE_STOCK_PROOF_NO_RETRY',owner_probe_not_business_stock=owner_stock,genuine_identity=identity,stock=stock,header=h,event=e[:3],items=[{k:v for k,v in i.items()if k in ['produk','jumlah','hpp_minor','gudang_id']}for i in items],movements=movements,full_ci=False,financial_write=False),default=str))
'''
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(company=cmd['company_id'],product=src['ids']['product'],request=cmd['request_id'])),capture_output=True,text=True,timeout=40);assert x.returncode==0,x.stderr;o.write_text(x.stdout);print(json.dumps({k:v for k,v in json.loads(x.stdout).items()if k!='movements'}))
