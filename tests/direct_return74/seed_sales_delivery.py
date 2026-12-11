"""One acknowledged source journey via public native writers, owned fixture only.
No role switching, direct financial INSERT, mock date or automatic write retry.
"""
from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';o=Q/'UNBILLED74-SOURCE-JOURNEY-v3.json';assert not o.exists()
m=json.loads((Q/'FIXTURE74-SOURCE73-unbilled1.json').read_text());assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0]
assert meta['Config']['Labels']['lajur.operation']==m['operation'] and meta['HostConfig']['NetworkMode']=='none'
child=r'''from pathlib import Path
import sys,json,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
root=Path('/var/lib/postgresql/return74-bootstrap');auth=json.loads((root/'auth.private.json').read_text());out=root/'unbilled-source-journey.json'
ids={n:str(uuid.uuid4())for n in ('customer','product','warehouse','opening','opening_key','order','order_key','item','shipment','shipment_key')}
r=dict(status='INTENT_NATIVE_SOURCE_JOURNEY',ids=ids,steps={},intents=[],current=None,shipment_account='1200',full_ci=False,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def conn(who='a'):
 return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_'+who,password=auth['db_passwords']['lajur_pilot_'+who],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,autocommit=True)
def call(label,query,args=(),write=False,who='a'):
 if label in r['steps']:return r['steps'][label]
 r['current']=label
 if write:r['intents'].append(dict(label=label,status='INTENT_BEFORE_SOLE_CALL',query=query,args=[v.obj if isinstance(v,Jsonb)else v for v in args]))
 save()
 try:
  with conn(who)as c:v=c.execute(query,args).fetchone()[0]
 except BaseException as e:r.update(status='STOP_READBACK_NO_WRITE_RETRY',error_type=type(e).__name__,error=str(e));save();raise
 r['steps'][label]=v;r['current']=None
 if write:r['intents'][-1].update(status='COMMIT_ACK_OBSERVED',result=v)
 save();return v
if out.exists():
 old=json.loads(out.read_text());assert old['status']=='STOP_READBACK_NO_WRITE_RETRY' and old['current']=='shipment_preview' and old['error_type']=='InvalidParameterValue' and 'kelompok1200' in old['error']
 rejected=root/'unbilled-source-journey-rejected-account-group.json';assert not rejected.exists()
 with conn()as c:
  assert c.execute('SELECT count(*)FROM lajur.versi_pengiriman46 WHERE akar_id=%s',(old['ids']['shipment'],)).fetchone()==(0,)
  assert c.execute('SELECT count(*)FROM lajur.versi_pemesanan44 WHERE akar_id=%s',(old['ids']['order'],)).fetchone()==(1,)
  assert c.execute("SELECT aktif,kategori,saldo_normal FROM lajur.rekening WHERE kode='1200'").fetchone()==(True,'aset','debit')
 assert old['intents'][-1]['label']=='order' and old['intents'][-1]['status']=='COMMIT_ACK_OBSERVED'
 rejected.write_text(out.read_text());r=old;ids=r['ids'];r['status']='RESUMED_AFTER_PREVIEW_ONLY_ACCOUNT_GROUP_REJECTION';r['current']=None
 r['shipment_account']='1200'
save()
identity=call('identity',"SELECT jsonb_build_object('company',k.perusahaan_id,'actor',k.pengguna_id,'today',(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date,'session',session_user,'effective',current_user,'ssl',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()),'policy',(SELECT metode FROM lajur.kebijakan_biaya_stok))FROM lajur.konteks()k")
assert identity['session']==identity['effective']=='lajur_pilot_a' and identity['ssl'] is True and identity['policy'] in ('FIFO','AVERAGE')
t=identity['company'];day=identity['today']
masters=call('masters',"SELECT jsonb_build_object('unbilled_code',(SELECT c::text FROM generate_series(1204,1209)c WHERE NOT EXISTS(SELECT FROM lajur.rekening WHERE kode=c::text)ORDER BY c LIMIT 1),'accounts',(SELECT jsonb_agg(kode ORDER BY kode)FROM lajur.rekening WHERE aktif AND kode IN('1200','1300','3200','4100','5100')))")
assert masters['accounts']==['1200','1300','3200','4100','5100'] and masters['unbilled_code']
call('new_unbilled_account','SELECT to_jsonb(lajur.buat_rekening(%s,%s,%s,%s,%s))',(masters['unbilled_code'],'Piutang belum ditagih pembanding retur','aset','debit',None),True)
call('customer','SELECT to_jsonb(lajur.simpan_kontak('+','.join(['%s']*11)+'))',(ids['customer'],0,['pelanggan'],'Pelanggan pembanding retur','Perusahaan sintetis','retur@fixture.invalid','','Alamat contoh',Jsonb({}),'',True),True)
call('warehouse','SELECT to_jsonb(lajur.simpan_gudang('+','.join(['%s']*7)+'))',(ids['warehouse'],0,'RT74-'+ids['warehouse'][:8],'Gudang pembanding retur','Lokasi sintetis','',True),True)
call('product','SELECT to_jsonb(lajur.simpan_produk('+','.join(['%s']*16)+'))',(ids['product'],0,'RT74-'+ids['product'][:8],'Barang pembanding retur','barang','Bahan','','kg',True,True,200,None,'4100',None,True,Jsonb([])),True)
profile=call('profile','SELECT coalesce((SELECT to_jsonb(p)FROM lajur.profil_persediaan p WHERE produk_id=%s),\'null\'::jsonb)',(ids['product'],))
if profile is None:call('create_profile',"SELECT to_jsonb(lajur.simpan_profil_persediaan(%s,0,'1300','5100',true))",(ids['product'],),True)
else:assert profile['aktif'] and profile['akun_persediaan']=='1300' and profile['akun_hpp']=='5100'
items=Jsonb([dict(produk=ids['product'],satuan='kg',jumlah='10',nilai=130000)])
opening=call('opening_preview',"SELECT jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_saldo_awal("+','.join(['%s']*7)+')s)x',(ids['opening'],None,ids['warehouse'],day,'3200','Persediaan pembanding retur',items))
call('opening','SELECT to_jsonb(lajur.simpan_saldo_awal('+','.join(['%s']*9)+'))',(ids['opening'],None,ids['opening_key'],opening['fingerprint'],ids['warehouse'],day,'3200','Persediaan pembanding retur',items),True)
raw=dict(pelanggan=ids['customer'],tanggal=day,jatuh_tempo='',termin='Custom',referensi='Pesanan pembanding retur',harga_termasuk_pajak=False,pesan='',item=[dict(id=ids['item'],produk=ids['product'],produk_revisi='1',deskripsi='Barang pembanding',jumlah='10',satuan='kg',harga='200',diskon_jenis='persen',diskon='0',versi_ppn='')])
p=call('order_preview','SELECT lajur.pratinjau_pemesanan44(%s,0,%s,NULL)',(ids['order'],Jsonb(raw)))
call('order','SELECT to_jsonb(lajur.simpan_pemesanan44(%s,0,%s,\'buat\',\'open\',%s,%s,NULL))',(ids['order'],ids['order_key'],Jsonb(raw),p['fingerprint']),True)
shipment=dict(tanggal=day,jatuh_tempo=day,gudang=ids['warehouse'],item=ids['item'],jumlah='10',akun_belum_tagih=r['shipment_account'],akun_pendapatan='4100',referensi='Serah terima pembanding retur',serah_terima='ya')
p=call('shipment_preview','SELECT lajur.pratinjau_pengiriman46(%s,1,%s,0,\'buat\',%s)',(ids['order'],ids['shipment'],Jsonb(shipment)))
ack=call('shipment','SELECT to_jsonb(lajur.simpan_pengiriman46(%s,1,%s,0,%s,\'buat\',%s,%s))',(ids['order'],ids['shipment'],ids['shipment_key'],Jsonb(shipment),p['fingerprint']),True)
r['shipment_version']=ack
proof=call('proof',"SELECT jsonb_build_object('source',(SELECT jsonb_build_object('version',v.id,'quantity',v.jumlah::text,'base_quantity',v.jumlah_dasar::text,'value',v.nilai,'cost',v.hpp,'journal',v.jurnal_id,'snapshot',v.snapshot,'registered_source',s.id)FROM lajur.versi_pengiriman46 v JOIN lajur.sumber_penyerahan47 s ON(s.perusahaan_id,s.legacy_pengiriman46_id)=(v.perusahaan_id,v.id)WHERE(v.akar_id,v.revisi)=(%s,1)),'stock',(SELECT jsonb_build_array(sum(perubahan_jumlah)::text,sum(perubahan_nilai)::text)FROM lajur.peristiwa_stok WHERE produk_id=%s))",(ids['shipment'],ids['product']))
assert proof['source']['quantity']=='10' and proof['source']['value']==200000 and proof['source']['cost']==130000
assert float(proof['stock'][0])==0 and int(proof['stock'][1])==0
r.update(status='PASS_NATIVE_UNBILLED_SOURCE_JOURNEY_ONLY',limitations=['No return command yet','Not HTTP/browser or Beta','No cross-month/cutoff/concurrency proof']);save();print(json.dumps(r,default=str))
'''
o.write_text(json.dumps(dict(status='INTENT_SEED_NATIVE_SALES_SOURCE',operation=m['operation']),indent=2)+'\n')
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],capture_output=True,text=True,timeout=100)
o.with_suffix('.stdout.log').write_text(x.stdout);o.with_suffix('.stderr.log').write_text(x.stderr)
if x.returncode:
 r=dict(status='FAIL_STOP_READBACK_NATIVE_SOURCE',exit=x.returncode,error=x.stderr[-2400:])
else:r=json.loads(x.stdout)
r['operation']=m['operation'];o.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items() if k not in ('steps','intents','ids')}));raise SystemExit(x.returncode)
