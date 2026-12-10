"""Owned fixture-only composition; genuine human TLS dispatcher preview.
No privileges are granted, no financial command is sent and no Beta is used.
"""
from pathlib import Path
import hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';o=Q/'UNBILLED74-GENUINE-PREVIEW.json';assert not o.exists()
mp=Q/'FIXTURE74-SOURCE73-unbilled1.json';m=json.loads(mp.read_text());assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
names=['0074_sales_unbilled_return_sources.sql','0074_sales_return_details.sql','0074_sales_return_capacity.sql','0074_sales_return_source_adapter.sql','0074_sales_return_planner.sql','0074_sales_return_preview_entry.sql','0074_sales_return_entry.sql']
fragments={n:(W/'backend/migrations'/n).read_text()for n in names};pins={n:hashlib.sha256(s.encode()).hexdigest()for n,s in fragments.items()}
child=r'''from pathlib import Path
import sys,json,hashlib,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
root=Path('/var/lib/postgresql/return74-bootstrap');out=root/'unbilled-genuine-preview.json';assert not out.exists();payload=json.load(sys.stdin)
r=dict(status='INTENT_FIXTURE_ONLY_PREVIEW_COMPOSITION',pins=payload['pins'],financial_write=False,full_ci=False,beta_touched=False,checks=[])
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def facts(c):
 tables={}
 for(table,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(table))).fetchall()
  tables[table]=dict(rows=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
 return dict(tables=tables,sequences=c.execute("SELECT schemaname,sequencename,start_value,min_value,max_value,increment_by,cycle,cache_size,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall(),functions=c.execute("SELECT md5(jsonb_agg(to_jsonb(p)ORDER BY p.oid)::text)FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace").fetchone()[0],registry=c.execute('SELECT lajur.registri_koreksi_pembayaran73()').fetchone()[0])
def admin():return psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)
auth=json.loads((root/'auth.private.json').read_text())
def actor(who):return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_'+who,password=auth['db_passwords']['lajur_pilot_'+who],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,autocommit=True)
save()
try:
 with admin()as c:
  c.execute('BEGIN READ ONLY');assert c.execute("SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()==(0,);before=facts(c);c.execute('ROLLBACK');r['before']=before;save()
  # One all-fragment DDL rehearsal first; no helper executed under the owner
  # as if it were a human. RLS continues to reject that wrong identity.
  with c.transaction(force_rollback=True):
   c.execute("SET LOCAL statement_timeout='20s'")
   for source in payload['fragments'].values():c.execute(source)
  c.execute('BEGIN READ ONLY');rolled=facts(c);c.execute('ROLLBACK');assert rolled==before
  r['checks'].append('seven-fragments-exact-all-facts-functions-sequences-rollback');save()
  # Synthetic fixture only, after exact rollback. No marker/seal claims: the
  # overall financial74 assembler still rejects Beta purpose.
  r['status']='BEFORE_SOLE_FIXTURE_PREVIEW_DDL_COMMIT';save()
  with c.transaction():
   c.execute("SET LOCAL statement_timeout='20s'")
   for source in payload['fragments'].values():c.execute(source)
  r['status']='FIXTURE_PREVIEW_DDL_COMMIT_ACK';save()
  assert c.execute("SELECT NOT EXISTS(SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a WHERE p.pronamespace='lajur'::regnamespace AND p.proname IN('_dasar_retur_pengiriman74','_snapshot_retur_inti74','_source_ref_retur_pengiriman74','pratinjau_retur_sumber74')AND a.grantee<>p.proowner)").fetchone()==(True,)
  r['checks'].append('four-new-helpers-private-no-grants')
 source=json.loads((root/'unbilled-source-journey.json').read_text());assert source['status']=='PASS_NATIVE_UNBILLED_SOURCE_JOURNEY_ONLY';ids=source['ids'];sj=source['steps']['proof']['source'];t=source['steps']['identity']['company']
 raw=dict(tanggal=source['steps']['identity']['today'],alasan='Pengembalian pembanding',akun_kredit='',referensi_pajak='',tanggal_pajak='',dokumen_pajak_sah=False,item=[dict(sumber=sj['registered_source'],jumlah='4',gudang=ids['warehouse'],kondisi='layak_jual')])
 command=dict(source=dict(kind='unbilled_delivery',document_id=ids['shipment'],version_id=sj['version'],revision=1),akar=str(uuid.uuid4()),raw=raw)
 with actor('a')as c:
  identity=c.execute("SELECT session_user,current_user,k.perusahaan_id,(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid())FROM lajur.konteks()k").fetchone();assert identity==('lajur_pilot_a','lajur_pilot_a',uuid.UUID(t),True)
  response=c.execute("SELECT lajur.permintaan_penjualan56('pratinjau_retur_sumber74',%s)",(Jsonb(command),)).fetchone()[0]
  assert response['kind']=='preview';plan=response['data']['snapshot'];r['preview']=response['data']
  assert plan['source_kind']=='unbilled_delivery'and 'tagihan'not in plan
  assert(plan['neto_minor'],plan['ppn_minor'],plan['total_hpp_minor'],plan['kurang_belum_tagih_minor'])==(80000,0,52000,80000)
  assert plan['kurang_piutang_minor']==plan['kredit_pelanggan_minor']==0 and plan['sasaran_piutang_id']is None
  assert len(plan['item'])==1 and plan['item'][0]['legacy_faktur31_id']is None and plan['item'][0]['tagihan_peristiwa_id']is None
  journal={x['akun']:int(x['debit'])-int(x['kredit'])for x in plan['expected_jurnal']['catat']}
  assert journal=={'4100':80000,'1300':52000,'5100':-52000,'1200':-80000},journal
  r['checks'].append('genuine-a-tls-four-of-ten-preview-oracle')
  for label,body,expected in [('quantity',dict(command,raw=dict(raw,item=[dict(raw['item'][0],jumlah='11')])),'P0003'),('source-kind',dict(command,source=dict(command['source'],kind='invoice')),'22023')]:
   try:c.execute("SELECT lajur.permintaan_penjualan56('pratinjau_retur_sumber74',%s)",(Jsonb(body),));raise AssertionError('Invalid source accepted: '+label)
   except psycopg.Error as e:assert e.sqlstate==expected,(label,e.sqlstate,expected)
  try:c.execute('SELECT lajur.pratinjau_retur_sumber74(%s,%s,%s)',(Jsonb(command['source']),command['akar'],Jsonb(raw)));raise AssertionError('Private preview callable')
  except psycopg.Error as e:assert e.sqlstate=='42501'
 with actor('b')as c:
  try:c.execute("SELECT lajur.permintaan_penjualan56('pratinjau_retur_sumber74',%s)",(Jsonb(command),));raise AssertionError('Other tenant source visible')
  except psycopg.Error as e:assert e.sqlstate=='P0002'
 r['checks'].append('quantity-discriminator-private-execute-other-tenant-denied')
 with admin()as c:
  c.execute('BEGIN READ ONLY');after=facts(c);c.execute('ROLLBACK')
 assert before['tables']==after['tables']and before['sequences']==after['sequences']and before['registry']==after['registry'];r['after']=after
 r.update(status='PASS_GENUINE_TYPED_UNBILLED_PREVIEW_ONLY',all_business_rows_sequences_registry_unchanged=True,limitations=['No return Save/Ubah/Hapus or posting proof','No historical source resolver/legacy invoice parity yet','No HTTP/browser or Beta','No tax DP coverage; held explicitly','Fixture composition is not a sealed release candidate']);save();print(json.dumps(r,default=str))
except BaseException as e:
 r.update(status='FAIL_STOP_RECONCILE_FIXTURE_PREVIEW',error_type=type(e).__name__,error=str(e));save();raise
'''
o.write_text(json.dumps(dict(status='INTENT_FIXTURE_PREVIEW',operation=m['operation'],pins=pins),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(fragments=fragments,pins=pins)),capture_output=True,text=True,timeout=120)
o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
if x.returncode:
 raw=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/unbilled-genuine-preview.json'],capture_output=True,text=True,timeout=15)
 r=json.loads(raw.stdout)if raw.returncode==0 else dict(status='FAIL_STOP_READBACK_BEFORE_RETRY',exit=x.returncode,error=x.stderr[-2400:])
else:r=json.loads(x.stdout)
r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n')
print(json.dumps({k:v for k,v in r.items()if k not in ('before','after','preview')}))
if r['status']=='PASS_GENUINE_TYPED_UNBILLED_PREVIEW_ONLY':
 m.update(status='ACTIVE_UNBILLED74_PREVIEW_ONLY',source_fragments=pins,preview_receipt=o.name);mp.write_text(json.dumps(m,indent=2)+'\n')
raise SystemExit(x.returncode)
