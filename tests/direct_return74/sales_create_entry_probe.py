"""One typed native return plus explicit replay, on the owned synthetic lab.
No grant, identity switch, direct financial INSERT, HTTP bypass or Beta access.
"""
from pathlib import Path
import hashlib,json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';o=Q/'UNBILLED74-NATIVE-CREATE.json';assert not o.exists()
mp=Q/'FIXTURE74-SOURCE73-unbilled1.json';m=json.loads(mp.read_text());assert m['status']=='ACTIVE_UNBILLED74_PREVIEW_ONLY'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
old=(Q/'UNBILLED74-PREVIEW-ENTRY-INSTALLED.sql').read_text();assert hashlib.sha256(old.encode()).hexdigest()==m['source_fragments']['0074_sales_return_entry.sql']
current=W/'backend/migrations/0074_sales_return_entry.sql';a,payload,b=current.read_text().split('$payload_return74$');new=json.loads(payload);previous=json.loads(old.split('$payload_return74$')[1]);assert len(new)==len(previous)==1 and new[0]['old']==previous[0]['old']
new[0]['old']=previous[0]['new'];new[0]['old_sha256']=hashlib.sha256(previous[0]['new'].encode()).hexdigest();delta=a+'$payload_return74$'+json.dumps(new,ensure_ascii=False)+'$payload_return74$'+b
fragments={'0074_sales_return_write.sql':(W/'backend/migrations/0074_sales_return_write.sql').read_text(),'dispatcher-preview-to-create-fixture-delta.sql':delta}
pins={n:hashlib.sha256(s.encode()).hexdigest()for n,s in fragments.items()};(Q/'UNBILLED74-CREATE-DISPATCH-DELTA.sql').write_text(delta)
child=r'''from pathlib import Path
import sys,json,hashlib,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb
root=Path('/var/lib/postgresql/return74-bootstrap');out=root/'unbilled-native-create.json';assert not out.exists();payload=json.load(sys.stdin)
r=dict(status='INTENT_TYPED_NATIVE_RETURN_CREATE',pins=payload['pins'],intents=[],checks=[],full_ci=False,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def admin():return psycopg.connect(host='/var/run/postgresql',user='postgres',dbname='postgres',autocommit=True)
auth=json.loads((root/'auth.private.json').read_text())
def actor(who='a'):return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_'+who,password=auth['db_passwords']['lajur_pilot_'+who],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,autocommit=True)
def facts(c):
 tables={}
 for(table,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
  rows=c.execute(sql.SQL('SELECT to_jsonb(x)::text FROM lajur.{} x ORDER BY to_jsonb(x)::text').format(sql.Identifier(table))).fetchall();tables[table]=dict(rows=len(rows),sha256=hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest())
 return dict(tables=tables,sequences=c.execute("SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename").fetchall(),functions=c.execute("SELECT md5(jsonb_agg(to_jsonb(p)ORDER BY p.oid)::text)FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace").fetchone()[0])
source=json.loads((root/'unbilled-source-journey.json').read_text());assert source['status']=='PASS_NATIVE_UNBILLED_SOURCE_JOURNEY_ONLY';ids=source['ids'];sj=source['steps']['proof']['source'];t=source['steps']['identity']['company'];today=source['steps']['identity']['today']
command=dict(source=dict(kind='unbilled_delivery',document_id=ids['shipment'],version_id=sj['version'],revision=1),akar=str(uuid.uuid4()),key=str(uuid.uuid4()),raw=dict(tanggal=today,alasan='Pengembalian pembanding',akun_kredit='',referensi_pajak='',tanggal_pajak='',dokumen_pajak_sah=False,item=[dict(sumber=sj['registered_source'],jumlah='4',gudang=ids['warehouse'],kondisi='layak_jual')]))
r['command']=command;save()
try:
 with admin()as c:
  c.execute('BEGIN READ ONLY');before=facts(c);old_journals={str(k):v for k,v in c.execute("SELECT jurnal_id,md5(jsonb_agg(to_jsonb(b)ORDER BY urutan)::text)FROM lajur.baris_jurnal b GROUP BY jurnal_id")};c.execute('ROLLBACK');r['before']=before;save()
  with c.transaction(force_rollback=True):
   for source_sql in payload['fragments'].values():c.execute(source_sql)
  c.execute('BEGIN READ ONLY');assert facts(c)==before;c.execute('ROLLBACK');r['checks'].append('create-proof-dispatch-fragments-rollback-exact');save()
  r['status']='BEFORE_SOLE_FIXTURE_CREATE_DDL';save()
  with c.transaction():
   for source_sql in payload['fragments'].values():c.execute(source_sql)
  r['status']='FIXTURE_CREATE_DDL_COMMIT_ACK';save()
  assert c.execute("SELECT NOT EXISTS(SELECT FROM pg_proc p CROSS JOIN LATERAL aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))a WHERE p.pronamespace='lajur'::regnamespace AND p.proname IN('_simpan_retur_inti74','simpan_retur_sumber74')AND a.grantee<>p.proowner)").fetchone()==(True,)
 with actor()as c:
  preview=c.execute("SELECT lajur.permintaan_penjualan56('pratinjau_retur_sumber74',%s)",(Jsonb({k:command[k]for k in ('source','akar','raw')}),)).fetchone()[0]
  assert preview['kind']=='preview';command['fp']=preview['data']['fingerprint'];r['command']=command;r['preview']=preview['data'];save()
  r['intents'].append(dict(action='create',status='INTENT_BEFORE_SOLE_PUBLIC_CALL',request=command['key']));r['status']='BEFORE_CANONICAL_RETURN_CREATE';save()
  ack=c.execute("SELECT lajur.permintaan_penjualan56('simpan_retur_sumber74',%s)",(Jsonb(command),)).fetchone()[0]
  assert ack['kind']=='event';event=ack['data'];r['event']=event;r['intents'][-1].update(status='COMMIT_ACK_OBSERVED',event=event);r['status']='CANONICAL_RETURN_CREATE_ACK';save()
  # Deliberate, fully acknowledged replay; never an uncertain Save retry.
  replay=c.execute("SELECT lajur.permintaan_penjualan56('simpan_retur_sumber74',%s)",(Jsonb(command),)).fetchone()[0];assert replay==ack;r['checks'].append('exact-acknowledged-request-replay-same-event')
  for label,body,state in [('payload',dict(command,raw=dict(command['raw'],alasan='Isi lain')),'P0003'),('source-root-key',dict(command,key=ids['shipment']),'22023')]:
   try:c.execute("SELECT lajur.permintaan_penjualan56('simpan_retur_sumber74',%s)",(Jsonb(body),));raise AssertionError('Invalid replay accepted: '+label)
   except psycopg.Error as e:assert e.sqlstate==state,(label,e.sqlstate,state)
  # Genuine current reader, not private capacity helper impersonation.
  remaining=c.execute("SELECT lajur.permintaan_penjualan56('rincian_sumber_tagihan53',%s)",(Jsonb(dict(ids=[sj['version']])),)).fetchone()[0]
  row,=remaining['data']['pengiriman'];assert(row['jumlah_tersisa'],row['neto_tersisa_minor'],row['ppn_tersisa_minor'])==('6',120000,0),row
  stock=c.execute('SELECT sum(perubahan_jumlah)::text,sum(perubahan_nilai)::text FROM lajur.peristiwa_stok WHERE produk_id=%s',(ids['product'],)).fetchone();assert float(stock[0])==4 and int(stock[1])==52000
  r['remaining']=remaining;r['stock']=stock;r['checks'].append('current-invoice-reader-six-left-stock-four-cost-52000')
 with actor('b')as c:
  try:c.execute("SELECT lajur.permintaan_penjualan56('simpan_retur_sumber74',%s)",(Jsonb(command),));raise AssertionError('Cross-tenant return accepted')
  except psycopg.Error as e:assert e.sqlstate=='P0002'
 with admin()as c:
  c.execute('BEGIN READ ONLY');after=facts(c)
  actual={str(k):v for k,v in c.execute("SELECT jurnal_id,md5(jsonb_agg(to_jsonb(b)ORDER BY urutan)::text)FROM lajur.baris_jurnal b GROUP BY jurnal_id")};assert all(actual[k]==v for k,v in old_journals.items())and len(actual)==len(old_journals)+1
  assert c.execute('SELECT sum(b.debit-b.kredit),count(*)FROM lajur.baris_jurnal b JOIN lajur.kaki_jurnal_penjualan47 k ON(k.perusahaan_id,k.jurnal_id)=(b.perusahaan_id,b.jurnal_id)WHERE k.peristiwa_id=%s',(event,)).fetchone()==(0,4)
  h=c.execute('SELECT pengiriman46_versi_id,sasaran_piutang_id,kurang_piutang_minor,kredit_pelanggan_minor,kurang_belum_tagih_minor FROM lajur.retur_penjualan47 WHERE peristiwa_id=%s',(event,)).fetchone();assert tuple(map(str,h))==(sj['version'],'None','0','0','80000')
  assert c.execute('SELECT count(*)FROM lajur.peristiwa_penjualan47 WHERE permintaan_id=%s',(command['key'],)).fetchone()==(1,)
  r['after']=after;r['header']=[str(v)for v in h];c.execute('ROLLBACK')
 r.update(status='PASS_TYPED_NATIVE_RETURN_CREATE_AND_ACK_REPLAY_SQL_ONLY',checks=r['checks']+['one-balanced-journal-old-journals-intact','no-ar-target-or-customer-credit','cross-tenant-and-key-collision-denied'],limitations=['No Ubah/Hapus yet','No HTTP/browser UI or Beta','No concurrency/cutoff/legacy parity or tax-DP graph','Unsealed fixture composition; not release approval']);save();print(json.dumps(r,default=str))
except BaseException as e:
 r.update(status='FAIL_STOP_READBACK_TYPED_CREATE',error_type=type(e).__name__,error=str(e));save();raise
'''
o.write_text(json.dumps(dict(status='INTENT_FIXTURE_TYPED_CREATE',operation=m['operation'],pins=pins),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(dict(fragments=fragments,pins=pins)),capture_output=True,text=True,timeout=120)
o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
if x.returncode:
 read=subprocess.run(d+['exec',m['container'],'cat','/var/lib/postgresql/return74-bootstrap/unbilled-native-create.json'],capture_output=True,text=True,timeout=15);r=json.loads(read.stdout)if read.returncode==0 else dict(status='FAIL_STOP_READBACK_UNAVAILABLE',exit=x.returncode,error=x.stderr[-2400:])
else:r=json.loads(x.stdout)
r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ('before','after','command','preview','remaining')}))
if r['status']=='PASS_TYPED_NATIVE_RETURN_CREATE_AND_ACK_REPLAY_SQL_ONLY':
 m.update(status='ACTIVE_UNBILLED74_NATIVE_CREATE_QA',create_receipt=o.name,write_fragments=pins);mp.write_text(json.dumps(m,indent=2)+'\n')
raise SystemExit(x.returncode)
