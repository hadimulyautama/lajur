"""Append one new synthetic PO+DP through public65 only; no old DP modification.
This supplies the positive-source case missing from the existing fixture.
"""
import json,uuid,traceback
from http_fixture_client import Client,ROOT
from native_client import literal
c=Client();out=ROOT/'docs/qa/paket-pemasok-lot71/ASSET-REFUND-SOURCE-SEED.json';assert not out.exists(),'Read seed receipt before any repeat'
s={'status':'STARTED_SYNTHETIC_ONLY','database':c.manifest['database'],'module':c.manifest['module'],'completed':[],'current':None,'results':{}}
def save():out.write_text(json.dumps(s,indent=2)+'\n')
def step(name,fn):
 s['current']=name;save();v=fn();s['results'][name]=v;s['completed'].append(name);s['current']=None;save();return v
def image():return c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'assets',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.aset_register x));")
try:
 save();before=step('before',image);assert before['journals']==92
 supplier='ab897c74-f20c-49d2-bb33-dd726747dd7f';doc,event,key=[str(uuid.uuid4())for _ in range(3)]
 raw=dict(pemasok=supplier,tanggal=c.identity['today'],berlaku_sampai='',nomor_pemasok='',termin='',referensi='Sumber uji pengembalian DP aset',pesan='',item=[dict(id=str(uuid.uuid4()),produk='',nama='Perangkat produksi pengujian',jenis='Mesin',merek='',model='',spesifikasi='',deskripsi='',jumlah='2',satuan='unit',harga='50000000')])
 s['intent']={'operation':'create_new_asset_order','doc':doc,'event':event,'key':key,'input':raw};save()
 step('create_order',lambda:c.sql("SELECT to_jsonb(lajur.simpan_dokumen_pembelian65("+','.join(literal(x)+'::uuid'for x in[doc,event,key])+",0,'buat','pesanan',"+literal(json.dumps(raw))+"::jsonb,NULL::uuid,''));"));assert image()==before
 event,key=[str(uuid.uuid4())for _ in range(2)];data=dict(tanggal=c.identity['today'],jumlah='20000000',akun_kas='1130',akun_dp='1400',bukti='DP aset untuk uji refund')
 preview=step('dp_preview',lambda:c.sql("SELECT jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'))FROM(SELECT lajur.pratinjau_keuangan_pembelian65("+literal(doc)+"::uuid,"+literal(event)+"::uuid,'dp',"+literal(json.dumps(data))+"::jsonb,NULL::uuid)s)x;"))
 s['intent']={'operation':'create_new_asset_dp','doc':doc,'event':event,'key':key,'input':data,'fingerprint':preview['fingerprint']};save()
 step('create_dp',lambda:c.sql("SELECT to_jsonb(lajur.simpan_keuangan_pembelian65("+','.join(literal(x)+'::uuid'for x in[doc,event,key])+",'dp',"+literal(json.dumps(data))+"::jsonb,NULL::uuid,"+literal(preview['fingerprint'])+"));"))
 choices=step('sources',lambda:c.read('advances'))['items'];choice=next(x for x in choices if x['source']['owner_document_id']==doc);assert choice['source']['scope']=='asset_purchase'and choice['remaining_minor']=='20000000'
 after=step('after',image);assert after['journals']==93 and after['stock']==before['stock']and after['assets']==before['assets']
 s.update(status='PASS_NEW_SYNTHETIC_ASSET_DP_SOURCE',intent=None,source=choice,no_register_or_stock_created=True);save();print(json.dumps({'status':s['status'],'source':choice,'journals':93}))
except Exception as e:
 s.update(status='FAIL_STOP_RECONCILE',error=str(e),traceback=traceback.format_exc());save();print(json.dumps({'status':s['status'],'current':s['current'],'error':str(e)}));raise
