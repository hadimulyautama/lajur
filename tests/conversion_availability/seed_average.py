"""Create only run-owned synthetic stock via public canonical writers.
No direct financial DML, old credentials, implicit retry or hosted access.
"""
from pathlib import Path
import subprocess,json
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/conversion-availability';D=['/usr/local/bin/docker','--context','desktop-linux']
m=json.loads((W/'docs/qa/direct_return74/FIXTURE74-SOURCE73-availability-des11.json').read_text());out=Q/'AVERAGE-SOURCE.json';assert not out.exists()
meta=json.loads(subprocess.check_output(D+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
child=r'''from pathlib import Path
import json,sys,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
root=Path('/var/lib/postgresql/return74-bootstrap');auth=json.loads((root/'auth.private.json').read_text());out=root/'availability-average-source.json';assert not out.exists(),'Read existing receipt; no automatic retry'
ids={k:str(uuid.uuid4())for k in ['warehouse','raw','output','formula_key','policy','policy_key']};r=dict(status='INTENT_FRESH_AVERAGE_SOURCE',ids=ids,steps={},current=None,intents=[],beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2,default=str)+'\n')
def conn():return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_b',password=auth['db_passwords']['lajur_pilot_b'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',autocommit=True)
def call(name,query,args=(),write=False):
 assert name not in r['steps']and r['current']is None
 r['current']=name
 if write:r['intents'].append(dict(name=name,query=query,args=[x.obj if isinstance(x,Jsonb)else x for x in args],status='INTENT_BEFORE_SOLE_PUBLIC_CALL'))
 save()
 with conn()as c:v=c.execute(query,args).fetchone()[0]
 r['steps'][name]=v;r['current']=None
 if write:r['intents'][-1]['status']='COMMIT_ACK_OBSERVED'
 save();return v
save()
identity=call('identity',"SELECT jsonb_build_object('company',k.perusahaan_id,'actor',k.pengguna_id,'day',(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date,'policy',(SELECT metode FROM lajur.kebijakan_biaya_stok),'accounts',(SELECT count(*)FROM lajur.rekening),'raw_count',(SELECT count(*)FROM lajur.produk))FROM lajur.konteks()k")
assert identity['policy']is None and identity['accounts']==0 
company=identity['company'];day=identity['day'];r.update(company=company,day=day);save()
call('chart','SELECT lajur.siapkan_akun_awal()',write=True)
call('warehouse','SELECT to_jsonb(lajur.simpan_gudang('+','.join(['%s']*7)+'))',(ids['warehouse'],0,'QA-SIAP','Gudang stok siap','Lokasi sintetis','',True),True)
call('raw','SELECT to_jsonb(lajur.simpan_produk('+','.join(['%s']*16)+'))',(ids['raw'],0,'QA-SIAP-GABAH','Gabah pembanding stok siap','barang','Bahan baku','','kg',False,True,None,None,None,None,True,Jsonb([dict(satuan='g',qty_satuan=1000,qty_dasar=1)])),True)
prod=dict(sku='QA-SIAP-PK',nama='Beras PK pembanding stok siap',kategori='Hasil produksi',deskripsi='Fixture stok siap',dasar='kg',dijual=False,dibeli=False,jual=None,beli=None,akun_jual=None,akun_beli=None,aktif=True,konversi=[])
formula=dict(jumlah_hasil=None,satuan_hasil='kg',bahan=[dict(produk=ids['raw'],satuan='kg',jumlah=None),dict(produk=ids['raw'],satuan='g',jumlah=None)],hasil_samping=[],biaya=[],catatan='SKU berulang dengan satuan berbeda; aktual')
call('formula','SELECT to_jsonb(lajur.simpan_produk_manufaktur(%s,%s,0,0,%s,%s))',(ids['output'],ids['formula_key'],Jsonb(prod),Jsonb(formula)),True)
for label in ['raw','output']:
 profile=call(label+'_profile_read',"SELECT coalesce((SELECT to_jsonb(x)FROM lajur.profil_persediaan x WHERE produk_id=%s),'null'::jsonb)",(ids[label],))
 if profile is None:call(label+'_profile',"SELECT to_jsonb(lajur.simpan_profil_persediaan(%s,0,'1300','5100',true))",(ids[label],),True)
policy=call('policy_preview',"SELECT jsonb_build_object('fingerprint',encode(sha256(convert_to(v::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_kebijakan_biaya29(%s,'AVERAGE',%s)v)x",(ids['policy'],day))
call('policy','SELECT to_jsonb(lajur.simpan_kebijakan_biaya29(%s,%s,%s,\'AVERAGE\',%s))',(ids['policy'],ids['policy_key'],policy['fingerprint'],day),True)
def opening(label,qty,value):
 doc=str(uuid.uuid4());key=str(uuid.uuid4());items=Jsonb([dict(produk=ids['raw'],satuan='kg',jumlah=qty,nilai=value)])
 args=(doc,None,ids['warehouse'],day,'3200',label,items)
 p=call(label+'_preview',"SELECT jsonb_build_object('fingerprint',encode(sha256(convert_to(v::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_saldo_awal("+','.join(['%s']*7)+')v)x',args)
 return call(label,'SELECT to_jsonb(lajur.simpan_saldo_awal('+','.join(['%s']*9)+'))',(doc,None,key,p['fingerprint'],*args[2:]),True)
opening('QA-SIAP-FIRST','10001',6000600000)
q=dict(company_id=company,warehouse_id=ids['warehouse'],product_id=ids['raw'],q='',page=1,per_page=20)
lots=call('initial_lot',"SELECT lajur.baca_konversi_lot72('lots',%s)",(Jsonb(q),))['items'];assert len(lots)==1
lot=lots[0]
command=dict(company_id=company,request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,action='create',reason='',fingerprint=None,input=dict(warehouse_id=ids['warehouse'],date=day,manufactured_product_id=ids['output'],formula_revision=1,reference='QA aktifkan cermin melalui konversi standar',output=dict(quantity='0.67',unit='kg'),materials=[dict(product_id=ids['raw'],unit='kg',quantity='1',lots=[dict(lot_id=lot['lot_id'],revision=lot['revision'],quantity_base='1')]),dict(product_id=ids['raw'],unit='g',quantity='0',lots=[])],process_costs=[],byproducts=[],book_allocation_basis='',operational_allocation=None))
p=call('conversion_preview','SELECT lajur.pratinjau_konversi_lot72(%s)',(Jsonb(command),));command['fingerprint']=p['fingerprint']
call('conversion','SELECT lajur.simpan_konversi_lot72(%s)',(Jsonb(command),),True)
supplier=str(uuid.uuid4())
call('supplier','SELECT to_jsonb(lajur.simpan_kontak('+','.join(['%s']*11)+'))',(supplier,0,['pemasok'],'Pemasok pembanding stok siap','Perusahaan sintetis','stok-siap@fixture.invalid','','Alamat sintetis',Jsonb({}),'',True),True)
for i in range(24):
 label='QA-SIAP-RECEIPT-'+str(i+1);doc=str(uuid.uuid4());key=str(uuid.uuid4());items=Jsonb([dict(produk=ids['raw'],satuan='kg',jumlah='0.001',nilai=600)])
 args=(doc,ids['warehouse'],supplier,day,day,None,label,'2100',label,items)
 p=call(label+'_preview',"SELECT jsonb_build_object('fingerprint',encode(sha256(convert_to(v::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_pembelian_barang("+','.join(['%s']*10)+')v)x',args)
 call(label,'SELECT to_jsonb(lajur.simpan_pembelian_barang('+','.join(['%s']*12)+'))',(doc,key,p['fingerprint'],*args[1:]),True)

context=dict(company_id=company,warehouse_id=ids['warehouse'],date=day,manufactured_product_id=ids['output'],formula_revision=1,product_id=None,q='',page=1,per_page=20)
v=call('readiness',"SELECT lajur.baca_kesiapan_konversi('summary',%s)",(Jsonb(context),));assert len(v['materials'])==2 and all(x['available_quantity_base']=='10000.024'and x['state']=='ready'for x in v['materials'])
page=call('page1',"SELECT lajur.baca_kesiapan_konversi('lots',%s)",(Jsonb({**context,'product_id':ids['raw']}),));assert page['pagination']['total']==25 and page['pagination']['more']and len(page['items'])==20
page2=call('page2',"SELECT lajur.baca_kesiapan_konversi('lots',%s)",(Jsonb({**context,'product_id':ids['raw'],'page':2}),));assert len(page2['items'])==5 and not page2['pagination']['more']
assert not set(x['lot_id']for x in page['items'])&set(x['lot_id']for x in page2['items'])
r.update(status='PASS_FRESH_AVERAGE_25_LOTS_DUPLICATE_SKU',context=context,quantity_base='10000.024',material_rows=2,physical_lots=25,current=None);save();print(json.dumps(r,default=str))
'''
out.write_text(json.dumps(dict(status='INTENT_FRESH_AVERAGE_SOURCE',operation=m['operation']))+'\n')
p=subprocess.run(D+['exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],capture_output=True,text=True,timeout=180)
if p.returncode:r=dict(status='STOP_READBACK_NO_RETRY',exit=p.returncode,error=p.stderr[-2200:])
else:r=json.loads(p.stdout)
r.update(operation=m['operation']);out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:v for k,v in r.items()if k not in ['steps','intents']}));raise SystemExit(p.returncode)
