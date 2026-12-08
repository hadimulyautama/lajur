import os,sys,json,hashlib,pathlib,copy
from uuid import uuid4
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
assert os.environ.get('SYNTHETIC_CORE_ONLY')=='1'and not any(k.startswith('RAILWAY_')for k in os.environ)
DB='lajur_dokumen65_proto_v1';O=pathlib.Path('/tmp/qa-dokumen65/public-proto-result.json');assert not O.exists(),'Read receipt before another attempt'
auth=json.loads(pathlib.Path('/tmp/root61-auth.private.json').read_text())
r=dict(state='STARTED_PROTOTYPE_NOT_FORMAL65',checks=[],intents=[])
def save():O.write_text(json.dumps(r,indent=2,default=str))
def connect(role='lajur_pilot_a'):
 c=psycopg.connect(host='lajur-fixture61.railway.internal',hostaddr='127.0.0.1',dbname=DB,user=role,password=auth['db_passwords'][role],sslmode='verify-full',sslrootcert='/tmp/qa-final61/fixture61-ca.pem',connect_timeout=3)
 assert c.pgconn.ssl_in_use and c.execute('SELECT current_database(),session_user,current_user').fetchone()==(DB,role,role);c.rollback();return c
def read(q,args=(),role='lajur_pilot_a'):
 with connect(role)as c:c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY');return c.execute(q,args).fetchall()
def observe():
 names=['aset_register','audit_aset_register','jurnal','baris_jurnal','audit_posting','perolehan_nonstok_kandidat','event_nonstok_kandidat','bukti_penerimaan_aset_kandidat','entry_susut_kandidat','jadwal_susut63']
 with psycopg.connect(host='/var/run/postgresql',user='postgres',dbname=DB)as c:
  c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY');out={}
  for n in names:
   out[n]=c.execute("SELECT count(*),encode(sha256(convert_to(coalesce(string_agg(v,E'\\n'ORDER BY v),''),'UTF8')),'hex')FROM(SELECT to_jsonb(t)::text v FROM lajur."+n+' t)x').fetchone()
  return out
SQL='SELECT lajur.simpan_dokumen_pembelian65(%s,%s,%s,%s,%s,%s,%s,%s,%s)'
def args(doc,action,kind,raw,rev=0,src=None,reason=''):
 return(doc,uuid4(),uuid4(),rev,action,kind,Jsonb(raw),src,reason)
def write(label,parameters):
 r['intents'].append(dict(label=label,state='BEFORE_CALL',doc=str(parameters[0]),event=str(parameters[1]),key=str(parameters[2])));save()
 with connect()as c:c.execute("SET LOCAL statement_timeout='8s'");result=c.execute(SQL,parameters).fetchone();c.execute('SET CONSTRAINTS ALL IMMEDIATE')
 assert result==(parameters[0],);r['intents'][-1]['state']='COMMIT_OBSERVED';save();return result
def check(label):r['checks'].append(label);save();print('PASS '+label,flush=True)
def deny(label,parameters,role='lajur_pilot_a'):
 before=observe();error=None
 try:
  with connect(role)as c:c.execute(SQL,parameters).fetchone();c.execute('SET CONSTRAINTS ALL IMMEDIATE')
 except psycopg.Error as e:error=e.sqlstate
 assert error in('22023','22007','22008','P0002','P0003','23503','42501'),(label,error)
 assert observe()==before
 check(label)
def latest(doc):return read('SELECT id,revisi,status,snapshot FROM lajur.versi_dokumen_pembelian65 WHERE dokumen_id=%s ORDER BY revisi DESC LIMIT 1',(doc,))[0]
save()
try:
 before=observe();r['protected_before']=before
 supplier=read("SELECT id FROM lajur.kontak WHERE aktif AND'pemasok'=ANY(tipe)ORDER BY id LIMIT 1")[0][0]
 raw=dict(pemasok=str(supplier),tanggal='2026-12-08',berlaku_sampai='2026-12-10',nomor_pemasok='',termin='',referensi='',pesan='',item=[dict(id=str(uuid4()),produk='',nama='Mesin baru model sama',jenis='',merek='',model='',spesifikasi='',deskripsi='',jumlah='2',satuan='unit',harga='50000000')])
 doc=uuid4();params=args(doc,'buat','penawaran',raw);r['quote']=str(doc);write('create-two-units-no-register',params)
 version,rev,state,snap=latest(doc);assert state=='tercatat'and snap['total_minor']==10000000000 and snap['isian']['item']==raw['item'];assert observe()==before;check('two-new-units-no-register-gl-stock-schedule')
 write('replay-same-create',params);assert latest(doc)[1]==1;check('identical-retry-one-version')
 changed=copy.deepcopy(raw);changed['item'][0]['harga']='1';bad=list(params);bad[6]=Jsonb(changed);deny('same-key-different-payload-denied',bad)
 write('approve-quote',args(doc,'setujui','penawaran',raw,rev=1));source=latest(doc)[0]
 deny('order-before-quote-date-denied',args(uuid4(),'pesan','pesanan',dict(tanggal='2026-12-07',referensi=''),src=source))
 deny('order-after-expiry-denied',args(uuid4(),'pesan','pesanan',dict(tanggal='2026-12-11',referensi=''),src=source))
 order=uuid4();orderargs=args(order,'pesan','pesanan',dict(tanggal='2026-12-09',referensi=''),src=source);write('create-order-from-approved-version',orderargs)
 osv=latest(order);assert osv[2]=='disetujui'and osv[3]['item']==snap['item']and osv[3]['asal_penawaran']['versi']==str(source);assert observe()==before;check('order-carries-exact-lines-no-register-or-posting')
 write('replay-order-identical',orderargs);assert latest(order)[1]==1;check('order-replay-one-root-one-version')
 deny('second-order-from-same-quote-denied',args(uuid4(),'pesan','pesanan',dict(tanggal='2026-12-09',referensi=''),src=source))
 deny('delete-linked-quote-denied',args(doc,'hapus','penawaran',raw,rev=2,reason='Batal contoh'))
 deny('other-company-cannot-append-to-quote',args(doc,'ubah','penawaran',raw,rev=2),role='lajur_pilot_b')
 doc2=uuid4();raw2=copy.deepcopy(raw);raw2['item'][0]['id']=str(uuid4());write('second-offer-same-model',args(doc2,'buat','penawaran',raw2));assert latest(doc2)[0]!=version;check('separate-purchases-repeat-model-without-reusing-asset')
 write('reject-second-offer',args(doc2,'tolak','penawaran',raw2,rev=1,reason='Tidak dilanjutkan'));assert latest(doc2)[2]=='ditolak'
 doc3=uuid4();raw3=copy.deepcopy(raw2);raw3['item'][0]['id']=str(uuid4());write('create-cancel-offer',args(doc3,'buat','penawaran',raw3));write('cancel-offer',args(doc3,'batal','penawaran',raw3,rev=1,reason='Tidak jadi membeli'));assert latest(doc3)[2]=='dibatalkan';assert observe()==before;check('reject-and-cancel-zero-register-gl-depreciation')
 doc4=uuid4();raw4=copy.deepcopy(raw2);raw4['item'][0].update(id=str(uuid4()),jumlah='0.5',harga='0.01');write('decimal-rounding',args(doc4,'buat','penawaran',raw4));assert latest(doc4)[3]['total_minor']==1;check('half-cent-rounds-up-on-server')
 r.update(state='PASS_PUBLIC_TLS_PROTOTYPE_NOT_FORMAL65',protected_unchanged=observe()==before,checks_count=len(r['checks']),business_calls=len(r['intents']),full_ci=False);save();print(json.dumps({k:v for k,v in r.items()if k not in('protected_before','intents')}))
except BaseException as e:
 r.update(state='STOPPED_RECONCILE',error_type=type(e).__name__,sqlstate=getattr(e,'sqlstate',None),message=getattr(getattr(e,'diag',None),'message_primary',str(e)));save();print(json.dumps(dict(state=r['state'],sqlstate=r['sqlstate'],message=r['message'])));raise
