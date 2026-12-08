import os,sys,json,pathlib,copy,time
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
assert os.environ.get('SYNTHETIC_CORE_ONLY')=='1'
DB='lajur_dokumen65_proto_v1';OUT=pathlib.Path('/tmp/qa-dokumen65/races-proto-result.json');assert not OUT.exists()
auth=json.loads(pathlib.Path('/tmp/root61-auth.private.json').read_text())
r=dict(state='STARTED',intents=[],checks=[])
def save():OUT.write_text(json.dumps(r,indent=2,default=str))
def c0():
 c=psycopg.connect(host='lajur-fixture61.railway.internal',hostaddr='127.0.0.1',dbname=DB,user='lajur_pilot_a',password=auth['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/qa-final61/fixture61-ca.pem',connect_timeout=3);assert c.pgconn.ssl_in_use;return c
SQL='SELECT lajur.simpan_dokumen_pembelian65(%s,%s,%s,%s,%s,%s,%s,%s,%s)'
def args(doc,act,kind,raw,rev=0,source=None):return(doc,uuid4(),uuid4(),rev,act,kind,Jsonb(raw),source,'')
def call(a):
 try:
  with c0()as c:c.execute("SET LOCAL statement_timeout='8s'");x=c.execute(SQL,a).fetchone();c.execute('SET CONSTRAINTS ALL IMMEDIATE')
  return dict(result=str(x[0]),state='COMMIT_OBSERVED')
 except psycopg.Error as e:return dict(state='REJECTED_ROLLED_BACK',sqlstate=e.sqlstate,message=e.diag.message_primary)
def protected():
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname=DB)as c:
  c.execute('SET TRANSACTION READ ONLY');return c.execute('SELECT(SELECT count(*)FROM lajur.aset_register),(SELECT count(*)FROM lajur.jurnal),(SELECT count(*)FROM lajur.baris_jurnal),(SELECT count(*)FROM lajur.entry_susut_kandidat),(SELECT count(*)FROM lajur.jadwal_susut63)').fetchone()
save()
try:
 before=protected()
 with c0()as c:c.execute('SET TRANSACTION READ ONLY');supplier=c.execute("SELECT id FROM lajur.kontak WHERE aktif AND'pemasok'=ANY(tipe)ORDER BY id LIMIT 1").fetchone()[0]
 raw=dict(pemasok=str(supplier),tanggal='2026-12-08',berlaku_sampai='',nomor_pemasok='',termin='',referensi='',pesan='',item=[dict(id=str(uuid4()),produk='',nama='Barang baru untuk balapan',jenis='',merek='',model='',spesifikasi='',deskripsi='',jumlah='2',satuan='unit',harga='50000000')])
 doc=uuid4();create=args(doc,'buat','penawaran',raw);r['intents'].append(dict(label='create-race-quote',doc=str(doc),key=str(create[2])));save();assert call(create)['state']=='COMMIT_OBSERVED'
 approve=args(doc,'setujui','penawaran',raw,rev=1);r['intents'].append(dict(label='approve-race-quote',doc=str(doc),key=str(approve[2])));save();assert call(approve)['state']=='COMMIT_OBSERVED';source=approve[1]
 a,b=args(uuid4(),'pesan','pesanan',dict(tanggal='2026-12-08',referensi=''),source=source),args(uuid4(),'pesan','pesanan',dict(tanggal='2026-12-08',referensi=''),source=source)
 r['intents'].append(dict(label='two-orders-same-source',docs=[str(a[0]),str(b[0])],keys=[str(a[2]),str(b[2])]));save()
 with ThreadPoolExecutor(max_workers=2)as pool:results=list(pool.map(call,[a,b]))
 assert sum(x['state']=='COMMIT_OBSERVED'for x in results)==1 and sum(x.get('sqlstate')=='P0003'for x in results)==1,results
 with c0()as c:
  c.execute('SET TRANSACTION READ ONLY');assert c.execute('SELECT count(*)FROM lajur.asal_pesanan_pembelian65 WHERE penawaran_id=%s',(doc,)).fetchone()==(1,)
 r['checks'].append(dict(label='two-concurrent-orders-one-winner',results=results));save()
 raw2=copy.deepcopy(raw);raw2['item'][0]['id']=str(uuid4());retry=args(uuid4(),'buat','penawaran',raw2)
 r['intents'].append(dict(label='two-identical-requests',doc=str(retry[0]),key=str(retry[2])));save()
 with ThreadPoolExecutor(max_workers=2)as pool:results=list(pool.map(call,[retry,retry]))
 assert all(x['state']=='COMMIT_OBSERVED'and x['result']==str(retry[0])for x in results),results
 with c0()as c:
  c.execute('SET TRANSACTION READ ONLY');assert c.execute('SELECT count(*)FROM lajur.versi_dokumen_pembelian65 WHERE dokumen_id=%s',(retry[0],)).fetchone()==(1,)
 r['checks'].append(dict(label='same-request-concurrent-one-version',results=results));save()
 with c0()as c:
  for q in("SELECT lajur._isian_dokumen_pembelian65('{}'::jsonb)","INSERT INTO lajur.nomor_dokumen_pembelian65 VALUES(gen_random_uuid(),'penawaran',2026,1)"):
   try:
    with c.transaction():c.execute(q)
   except psycopg.Error as e:assert e.sqlstate=='42501'
   else:raise AssertionError('Direct private access unexpectedly allowed')
 r['checks'].append(dict(label='private-helper-and-table-write-denied'))
 assert protected()==before
 r.update(state='PASS_PUBLIC_TLS_RACES_PROTOTYPE_NOT_FORMAL65',protected_unchanged=True,checks_count=len(r['checks']));save();print(json.dumps({k:v for k,v in r.items()if k!='intents'}))
except BaseException as e:r.update(state='STOPPED_RECONCILE',sqlstate=getattr(e,'sqlstate',None),message=str(e));save();print(json.dumps(dict(state=r['state'],sqlstate=r['sqlstate'],message=r['message'])));raise
