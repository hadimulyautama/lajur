import os,sys,re,json,pathlib,hashlib,copy
from uuid import uuid4
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
assert os.environ.get('SYNTHETIC_CORE_ONLY')=='1'and not any(k.startswith('RAILWAY_')for k in os.environ)
DB='lajur_dokumen65_proto_v1';OUT=pathlib.Path('/tmp/qa-dokumen65/partial-bound-result.json');assert not OUT.exists(),'Reconcile existing result; never repeat writes'
old=pathlib.Path('/tmp/dokumen65-source-v3.sql').read_text();new=pathlib.Path('/tmp/dokumen65-source-partial-bound.sql').read_text()
pattern=r'CREATE FUNCTION lajur\.simpan_dokumen_pembelian65\([\s\S]*?\nEND \$\$;'
oldfn=re.findall(pattern,old);newfn=re.findall(pattern,new);assert len(oldfn)==len(newfn)==1
oldbody=oldfn[0].split('AS $$',1)[1].rsplit('$$;',1)[0];newbody=newfn[0].split('AS $$',1)[1].rsplit('$$;',1)[0]
auth=json.loads(pathlib.Path('/tmp/root61-auth.private.json').read_text())
r=dict(state='BEFORE_SYNTHETIC_DELTA',source_sha256=hashlib.sha256(new.encode()).hexdigest(),old_source_sha256=hashlib.sha256(old.encode()).hexdigest(),checks=[],intents=[],oracle=dict(offered='5',ordered='3',received='1',quote_remaining='2',order_remaining='2',supported=False,executed_end_to_end=False))
def save():OUT.write_text(json.dumps(r,indent=2,default=str))
def connect():
 c=psycopg.connect(host='lajur-fixture61.railway.internal',hostaddr='127.0.0.1',dbname=DB,user='lajur_pilot_a',password=auth['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/qa-final61/fixture61-ca.pem',connect_timeout=3)
 assert c.pgconn.ssl_in_use;c.rollback();return c
SQL='SELECT lajur.simpan_dokumen_pembelian65(%s,%s,%s,%s,%s,%s,%s,%s,%s)'
def snap():
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname=DB)as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY');out={}
  for(n,)in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='lajur'ORDER BY tablename"):
   out[n]=c.execute("SELECT count(*),encode(sha256(convert_to(coalesce(string_agg(v,E'\\n'ORDER BY v),''),'UTF8')),'hex')FROM(SELECT to_jsonb(t)::text v FROM lajur."+n+' t)x').fetchone()
  return out
PROTECTED=('aset_register','audit_aset_register','jurnal','baris_jurnal','audit_posting','perolehan_nonstok_kandidat','event_nonstok_kandidat','bukti_penerimaan_aset_kandidat','entry_susut_kandidat','jadwal_susut63')
def check(name):r['checks'].append(name);save();print('PASS '+name,flush=True)
def write(label,values):
 r['intents'].append(dict(label=label,doc=str(values[0]),event=str(values[1]),request=str(values[2]),state='BEFORE_CALL'));save()
 with connect()as c:c.execute("SET LOCAL statement_timeout='8s'");assert c.execute(SQL,values).fetchone()==(values[0],);c.execute('SET CONSTRAINTS ALL IMMEDIATE')
 r['intents'][-1]['state']='COMMIT_OBSERVED';save()
def args(doc,action,kind,raw,rev=0,source=None):return(doc,uuid4(),uuid4(),rev,action,kind,Jsonb(raw),source,'')
def deny(label,values):
 before=snap();error=None
 try:
  with connect()as c:c.execute(SQL,values);c.execute('SET CONSTRAINTS ALL IMMEDIATE')
 except psycopg.Error as e:error=(e.sqlstate,e.diag.message_primary)
 assert error and error[0]=='P0003'and'sebagian belum tersedia'in error[1],error
 assert snap()==before,'Rejected action changed document, request, financial or register facts'
 check(label)
save()
try:
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname=DB)as c:
  assert c.execute('SELECT oid FROM pg_database WHERE datname=current_database()').fetchone()==(42536,)
  meta=c.execute("SELECT oid,proowner,proacl::text,prosrc FROM pg_proc WHERE oid='lajur.simpan_dokumen_pembelian65(uuid,uuid,uuid,integer,text,text,jsonb,uuid,text)'::regprocedure").fetchone();assert meta[3]==oldbody
  r['state']='BEFORE_REPLACE_OWNED_PROTOTYPE_FUNCTION';save()
  c.execute('SET LOCAL ROLE lajur_pilot_owner');c.execute(newfn[0].replace('CREATE FUNCTION','CREATE OR REPLACE FUNCTION',1))
  after=c.execute("SELECT oid,proowner,proacl::text,prosrc FROM pg_proc WHERE oid=%s",(meta[0],)).fetchone();assert after[:3]==meta[:3]and after[3]==newbody
 r['state']='DELTA_COMMIT_OBSERVED';save()
 check('guard-delta-preserves-function-oid-owner-acl')
 before=snap()
 with connect()as c:c.execute('SET TRANSACTION READ ONLY');supplier=c.execute("SELECT id FROM lajur.kontak WHERE aktif AND'pemasok'=ANY(tipe)ORDER BY id LIMIT 1").fetchone()[0]
 raw=dict(pemasok=str(supplier),tanggal='2026-12-08',berlaku_sampai='',nomor_pemasok='',termin='',referensi='',pesan='',item=[dict(id=str(uuid4()),produk='',nama='Mesin dari penawaran lima unit',jenis='',merek='',model='',spesifikasi='',deskripsi='',jumlah='5',satuan='unit',harga='1000000')])
 doc=uuid4();write('create-five-offered',args(doc,'buat','penawaran',raw));approved=args(doc,'setujui','penawaran',raw,rev=1);write('approve-five',approved);source=approved[1]
 partial=dict(tanggal='2026-12-08',referensi='',item=[dict(id=raw['item'][0]['id'],jumlah='3')])
 deny('partial-conversion-three-of-five-rejected-without-writes',args(uuid4(),'pesan','pesanan',partial,source=source))
 with connect()as c:
  c.execute('SET TRANSACTION READ ONLY')
  assert c.execute('SELECT count(*)FROM lajur.asal_pesanan_pembelian65 WHERE penawaran_id=%s',(doc,)).fetchone()==(0,)
  q=c.execute('SELECT snapshot,status FROM lajur.versi_dokumen_pembelian65 WHERE id=%s',(source,)).fetchone();assert q[0]['isian']['item'][0]['jumlah']=='5'and q[1]=='disetujui'
 check('unsupported-three-never-coerced-to-five-or-marked-complete')
 order=uuid4();full=args(order,'pesan','pesanan',dict(tanggal='2026-12-08',referensi=''),source=source);write('explicit-full-five-conversion',full)
 with connect()as c:c.execute('SET TRANSACTION READ ONLY');orderraw=c.execute('SELECT snapshot FROM lajur.versi_dokumen_pembelian65 WHERE id=%s',(full[1],)).fetchone()[0]['isian']
 reduced=copy.deepcopy(orderraw);reduced['item'][0]['jumlah']='3';deny('edit-source-order-five-to-three-rejected-without-writes',args(order,'ubah','pesanan',reduced,rev=1))
 before_retry=snap();write('identical-full-order-retry',full);assert snap()==before_retry;check('supported-full-conversion-retry-does-not-duplicate')
 after=snap();assert all(before[n]==after[n]for n in PROTECTED)
 check('register-journal-stock-depreciation-facts-unchanged')
 r.update(state='PASS_PARTIAL_UNSUPPORTED_BOUNDARY_PROTOTYPE_NOT_FORMAL65',checks_count=len(r['checks']),protected_unchanged=True,full_ci=False,hosted_writes=0,received_one_not_executed=True);save();print(json.dumps({k:v for k,v in r.items()if k!='intents'}))
except BaseException as e:r.update(state='STOPPED_RECONCILE',error_type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=str(e));save();print(json.dumps(dict(state=r['state'],message=r['message'])));raise
