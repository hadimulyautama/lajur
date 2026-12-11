"""Readback after the expected P0003; never replay the rejected conversion."""
from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/conversion-availability';D=['/usr/local/bin/docker','--context','desktop-linux'];m=json.loads((W/'docs/qa/direct_return74/FIXTURE74-SOURCE73-availability-des11.json').read_text());o=Q/'PG-DELTA-RESUME.json';assert not o.exists()
child=r'''from pathlib import Path
import sys,json
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
root=Path('/var/lib/postgresql/return74-bootstrap');a=json.loads((root/'auth.private.json').read_text());r=json.loads((root/'availability-delta.json').read_text());s=json.loads((root/'availability-average-source.json').read_text());ctx=s['context'];company=s['company'];ids=s['ids'];assert r['current']=='stale_apply'and 'late_receipt_ack'in r['cases']
def conn():return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_b',password=a['db_passwords']['lajur_pilot_b'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',autocommit=True)
def q(sql,args=()):
 with conn()as c:return c.execute(sql,args).fetchone()[0]
def facts():return q("SELECT jsonb_build_object('balanced',NOT EXISTS(SELECT FROM lajur.baris_jurnal GROUP BY jurnal_id HAVING sum(debit)<>sum(kredit)),'journals',(SELECT count(*)FROM lajur.jurnal),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x))")
try:q("SELECT lajur.baca_konversi_lot72('request',%s)",(Jsonb(dict(company_id=company,id=r['command']['request_id'])),))
except psycopg.errors.NoDataFound:pass
else:raise AssertionError('Rejected request unexpectedly exists')
v=q("SELECT lajur.baca_kesiapan_konversi('summary',%s)",(Jsonb(ctx),));assert all(x['available_quantity_base']=='10000.025'for x in v['materials'])
r['cases']['stale_apply']='Verified SQLSTATE P0003 (TooManyRows), no recorded request; no retry performed';r['cases']['after_concurrent_change']=v;r['current']=None;before=facts();assert before['balanced']
with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
 assert c.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s AND %s::date BETWEEN awal AND akhir AND terbuka',(company,s['day'])).rowcount==1
try:
 held=q("SELECT lajur.baca_kesiapan_konversi('summary',%s)",(Jsonb(ctx),));assert all(x['state']=='blocked'and x['available_quantity_base']is None and 'periode'in x['reason'].lower()for x in held['materials']);r['cases']['closed_period']=held
finally:
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres')as c:
  assert c.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s AND %s::date BETWEEN awal AND akhir AND NOT terbuka',(company,s['day'])).rowcount==1
assert facts()==before
r.update(status='PASS_HISTORICAL_AVERAGE_MICRO_STALE_APPLY_CLOSED_PERIOD',current=None,period_fixture_restored=True,financial_facts_unchanged_by_reads=True);(root/'availability-delta-final.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r))
'''
p=subprocess.run(D+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],capture_output=True,text=True,timeout=45)
r=json.loads(p.stdout)if p.returncode==0 else dict(status='STOP_READBACK_NO_RETRY',exit=p.returncode,error=p.stderr[-2200:]);r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['cases','command']}));raise SystemExit(p.returncode)
