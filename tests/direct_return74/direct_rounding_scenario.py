"""Public canonical writers, genuine app principal, one owned synthetic fixture.
Manifest and each intent are saved before a sole call. No automatic write retry.
"""
from pathlib import Path
import json,subprocess
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-catalogue1.json').read_text());assert m['status']=='ACTIVE_CANDIDATE74_SYNTHETIC_INTEGRATION';o=Q/'DIRECT74-ROUNDING-SCENARIO-v2.json';assert not o.exists()
child=r'''from pathlib import Path
import sys,json,uuid
sys.path.insert(0,'/tmp/qa-deps');import psycopg
from psycopg.types.json import Jsonb
root=Path('/var/lib/postgresql/return74-bootstrap');auth=json.loads((root/'auth.private.json').read_text());receipt=root/'direct-rounding-scenario.json'
ids={k:str(uuid.uuid4())for k in ['tax','tax_version','product','purchase','purchase_key','return1','return2','return3','event1','event2','event3','key1','key2','key3']}
r=dict(status='INTENT_SYNTHETIC_PUBLIC_WRITERS_ONLY',ids=ids,current=None,steps={},intents=[],full_ci=False,beta_touched=False)
def save():receipt.write_text(json.dumps(r,indent=2,default=str)+'\n')
def connect():return psycopg.connect(host='lajur-fixture68.railway.internal',hostaddr='127.0.0.1',dbname='postgres',user='lajur_pilot_a',password=auth['db_passwords']['lajur_pilot_a'],sslmode='verify-full',sslrootcert='/tmp/lajur-native68/public-ca.pem',connect_timeout=3,autocommit=True)
def call(name,sql,args=(),write=False):
 if name in r['steps']:return r['steps'][name]
 r['current']=name
 if write:r['intents'].append(dict(name=name,status='SAVED_BEFORE_SOLE_PUBLIC_CALL',sql=sql,args=[x.obj if isinstance(x,Jsonb)else x for x in args]))
 save()
 try:
  with connect()as c:result=c.execute(sql,args).fetchone()[0]
 except BaseException as e:r.update(status='STOP_READBACK_BEFORE_ANY_RETRY',error_type=type(e).__name__,error=str(e));save();raise
 r['steps'][name]=result;r['current']=None
 if write:r['intents'][-1].update(status='COMMIT_ACK_OBSERVED',result=result)
 save();return result
if receipt.exists():
 old=json.loads(receipt.read_text());assert old['status']=='STOP_READBACK_BEFORE_ANY_RETRY'and old['current']=='new_tax_rule'and old['error_type']=='CheckViolation'
 failed=root/'direct-rounding-scenario-rejected-tax-code.json';assert not failed.exists();failed.write_text(receipt.read_text())
 with connect()as c:
  assert c.execute('SELECT count(*)FROM lajur.pajak WHERE id=%s',(old['ids']['tax'],)).fetchone()[0]==0
  code=old['steps']['masters']['tax_code'];assert c.execute('SELECT nama,kategori,saldo_normal FROM lajur.rekening WHERE kode=%s',(code,)).fetchone()==('PPN Masukan skenario sintetis','aset','debit')
 r=old;ids=r['ids'];r['intents'][-1]['status']='DEFINITE_CHECK_REJECTION_VERIFIED_NO_TAX_ROW';r['status']='RESUMED_AFTER_VERIFIED_SETUP_REJECTION';r['current']=None
save()
identity=call('identity',"SELECT jsonb_build_object('company',k.perusahaan_id,'actor',k.pengguna_id,'session',session_user,'effective',current_user,'today',(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date,'tls',(SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()),'registry',lajur.registri_inti_keuangan74())FROM lajur.konteks()k")
assert identity['session']==identity['effective']=='lajur_pilot_a'and identity['tls']is True and identity['registry']
t=identity['company'];today=identity['today']
masters=call('masters',"SELECT jsonb_build_object('warehouse',(SELECT id FROM lajur.gudang WHERE aktif ORDER BY id LIMIT 1),'supplier',(SELECT id FROM lajur.kontak WHERE aktif AND 'pemasok'=ANY(tipe)ORDER BY id LIMIT 1),'tax_code',(SELECT code::text FROM generate_series(1294,1299)code WHERE NOT EXISTS(SELECT FROM lajur.rekening WHERE kode=code::text)ORDER BY code LIMIT 1))")
assert masters['warehouse']and masters['supplier']and masters['tax_code']
query=dict(company_id=t,id=None,document_kind=None,account_kind='vendor_credit_account',selected=None,q='',page=1,per_page=20,as_of=None)
choices=call('credit_choices','SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('choices',Jsonb(query)));credit=choices['items'][0]['value'];assert credit!=masters['tax_code']
call('new_input_vat_account','SELECT to_jsonb(lajur.buat_rekening(%s,%s,%s,%s,%s))',(masters['tax_code'],'PPN Masukan skenario sintetis','aset','debit','1000'),True)
call('new_tax_rule','SELECT to_jsonb(lajur.tambah_versi_pajak('+','.join(['%s']*17)+'))',(ids['tax'],0,'QA74-'+ids['tax'][:8].upper(),'PPN sintetis oracle 11 persen','beli',ids['tax_version'],today,None,'terutang',11,'umum',1,1,masters['tax_code'],'https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021','Fixture perhitungan; bukan penetapan kebijakan perusahaan',False),True)
call('new_product',"SELECT to_jsonb(lajur.simpan_produk(%s,0,%s,%s,'barang','Bahan baku','Oracle retur sintetis','kg',false,true,NULL,NULL,NULL,'5100',true,'[]'::jsonb))",(ids['product'],'QA74-'+ids['product'][:8],'Bahan pembanding pembulatan'),True)
profile=call('profile_state','SELECT coalesce((SELECT to_jsonb(p)FROM lajur.profil_persediaan p WHERE produk_id=%s),\'null\'::jsonb)',(ids['product'],))
if profile is None:call('new_profile',"SELECT to_jsonb(lajur.simpan_profil_persediaan(%s,0,'1300','5100',true))",(ids['product'],),True)
else:assert profile['akun_persediaan']=='1300'and profile['akun_hpp']=='5100'and profile['aktif']
items=[dict(produk=ids['product'],satuan='kg',jumlah='3',nilai=101,mode_pajak='belum_termasuk',pajak_id=ids['tax'],kredit_ppn='masukan')]
tail=(masters['warehouse'],masters['supplier'],today,today,None,'QA74-'+ids['purchase'][:8],'2100','Bukti pembelian sintetis',Jsonb(items))
preview=call('purchase_preview',"SELECT jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_pembelian_barang("+','.join(['%s']*10)+')s)x',(ids['purchase'],*tail))
assert preview['snapshot']['total']==112 and preview['snapshot']['total_ppn_masukan']==11
call('purchase','SELECT to_jsonb(lajur.simpan_pembelian_barang('+','.join(['%s']*12)+'))',(ids['purchase'],ids['purchase_key'],preview['fingerprint'],*tail),True)
source=dict(kind='direct_invoice',document_id=ids['purchase'],version_id=ids['purchase'],revision=1)
line=call('source','SELECT lajur.baca_penyelesaian_pembelian69(%s,%s)',('source',Jsonb(dict(query,id=ids['purchase'],account_kind=None,document_kind='return'))))['items'][0]['order_item_id']
for i,(cost,vat)in enumerate([(34,4),(34,4),(33,3)],1):
 command=dict(company_id=t,request_id=ids['key'+str(i)],event_id=ids['event'+str(i)],document_id=ids['return'+str(i)],revision=0,kind='return',action='create',source=source,reason='',fingerprint=None,input=dict(kind='return',returned_on=today,vendor_credit_account=credit,reference='Retur pembanding '+str(i),items=[dict(order_item_id=line,quantity='1')]))
 p=call('preview_return'+str(i),'SELECT lajur.pratinjau_penyelesaian_pembelian69(%s)',(Jsonb(command),))
 assert(p['items'][0]['value_minor'],p['items'][0]['input_vat_minor'],p['total_minor'])==(str(cost),str(vat),str(cost+vat)),p
 command['fingerprint']=p['fingerprint'];ack=call('return'+str(i),'SELECT lajur.simpan_penyelesaian_pembelian69(%s)',(Jsonb(command),),True)
 assert ack['document_id']==command['document_id']and ack['event_id']==command['event_id']and ack['revision']==1
 stock=call('stock_after'+str(i),"SELECT jsonb_build_object('quantity',sum(perubahan_jumlah)::text,'value',sum(perubahan_nilai)::text)FROM lajur.peristiwa_stok WHERE produk_id=%s",(ids['product'],))
 assert float(stock['quantity'])==3-i and int(stock['value'])==101-sum(x[0]for x in [(34,4),(34,4),(33,3)][:i])
 # Deliberate replay of the same command, not an uncertain retry.
 replay=call('replay_return'+str(i),'SELECT lajur.simpan_penyelesaian_pembelian69(%s)',(Jsonb(command),),True)
 assert replay['event_id']==ack['event_id']and replay['replayed']is True
r['status']='PASS_DIRECT_PURCHASE_RETURN_ROUNDING_AND_EXPLICIT_REPLAY_SQL_ONLY';r['limitations']=['Not browser/HTTP QA','No asset/shipment return or VAT DP writer coverage'];save();print(json.dumps(r,default=str))
'''
p=subprocess.run(['/usr/local/bin/docker','--context','desktop-linux','exec','-i','-u','postgres',m['container'],'/usr/local/bin/python','-B','-c',child],text=True,capture_output=True,timeout=90)
(Q/'DIRECT74-ROUNDING-SCENARIO.stdout.log').write_text(p.stdout);(Q/'DIRECT74-ROUNDING-SCENARIO.stderr.log').write_text(p.stderr)
if p.returncode:o.write_text(json.dumps(dict(status='FAIL_STOP_READBACK_BEFORE_RETRY',exit=p.returncode),indent=2)+'\n');print(p.stderr[-2400:]);raise SystemExit(p.returncode)
v=json.loads(p.stdout);o.write_text(json.dumps(v,indent=2)+'\n');print(json.dumps(dict(status=v['status'],steps=len(v['steps']),committed_intents=len(v['intents']))))
