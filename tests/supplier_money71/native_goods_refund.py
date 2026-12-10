"""Goods DP source lifecycle and source guards through genuine public RPCs only.
Every financial intent is persisted before dispatch; never rerun an uncertain step.
"""
import copy,json,uuid,traceback,sys
from native_client import Client,ROOT,literal
SUPPLIER='ab897c74-f20c-49d2-bb33-dd726747dd7f'
def main():
 c=Client();out=ROOT/('docs/qa/paket-pemasok-lot71/NATIVE-GOODS-REFUND-'+c.manifest['module'][1][:12]+'.json')
 resume='--resume-after-canonical-resolution'in sys.argv
 if out.exists()and not resume:raise RuntimeError('Reconcile existing receipt before retrying any step')
 state={'status':'STARTED_SYNTHETIC_ONLY','database':c.manifest['database'],'module':c.manifest['module'],'completed':[],'results':{},'current':None}
 def save():out.write_text(json.dumps(state,indent=2)+'\n')
 def step(name,fn):
  state['current']=name;save();v=fn();state['results'][name]=v;state['completed'].append(name);state['current']=None;save();return v
 def image():return c.sql("SELECT jsonb_build_object('journal_count',(SELECT count(*)FROM lajur.jurnal),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.peristiwa_stok s),'assets',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.aset_register s));")
 def rpc(name,body):return c.sql('SELECT lajur.'+name+'('+literal(json.dumps(body))+'::jsonb);')
 def commit(name,body,family='new'):
  state['intent']={'name':name,'body':body,'family':family,'phase':'PREVIEW_ONLY'};save()
  preview=rpc('pratinjau_uang_muka_pembelian70',body)if family=='70'else c.command('preview',body)
  body['fingerprint']=preview['fingerprint'];state['intent']={'name':name,'body':body,'preview':preview,'family':family,'phase':'APPLY_PREPARED'};save()
  ack=rpc('simpan_uang_muka_pembelian70',body)if family=='70'else c.command('apply',body)
  state['intent']['ack']=ack;save();return dict(body=body,preview=preview,ack=ack)
 def denied(name,fn,needle):
  before=image()
  try:fn();raise AssertionError('Unexpected success: '+name)
  except RuntimeError as e:assert needle.lower()in str(e).lower(),str(e)
  assert image()==before;return {'rejected':True,'journal_stock_assets_unchanged':True}
 try:
  if resume:
   state=json.loads(out.read_text());resolution=json.loads((out.parent/'GOODS-DP70-OOM-RESOLUTION.json').read_text())
   assert state['status']=='FAIL_STOP_RECONCILE'and state['current']=='create_dp70'and state['intent']['name']=='create_dp70'
   old=state['intent']['body'];assert resolution['status']=='CANONICAL_RESOLUTION_OBSERVED'and resolution['ack']=={'state':'cancelled','request_id':old['request_id']}and resolution['database']==c.manifest['database']
   before=state['results']['before'];assert image()==before,'Reconcile any financial change before resuming'
   doc=old['source']['order']['document_id'];order=state['results']['order70'];order_payload=dict(company_id=c.identity['company'],id=None,order_id=doc,document_kind=None,account_kind=None,q='',page=1,per_page=20)
   assert c.sql("SELECT lajur.baca_uang_muka_pembelian70('order',"+literal(json.dumps(order_payload))+"::jsonb);")==order
   history=c.sql("SELECT lajur.baca_uang_muka_pembelian70('documents',"+literal(json.dumps(order_payload))+"::jsonb);");assert history['items']==[]and history['pagination']['total']==0
   state.update(status='RESUMED_AFTER_CANONICAL_CANCELLATION',resolved_unknown_command=state['intent'],reconciliation={'resolution':str(out.parent/'GOODS-DP70-OOM-RESOLUTION.json'),'no_dp_history':True,'journal_stock_assets_unchanged':True,'same_order_not_recreated':doc},current=None);save()
  else:
   save();before=step('before',image)
   product=step('product',lambda:c.sql("SELECT to_jsonb(p)FROM(SELECT id,nama,revisi,dasar FROM lajur.produk WHERE aktif AND jenis='barang'AND dibeli ORDER BY id LIMIT 1)p;"))
   doc,event,key=[str(uuid.uuid4())for _ in range(3)]
   raw=dict(tujuan='stok',pemasok=SUPPLIER,tanggal=c.identity['today'],berlaku_sampai='',nomor_pemasok='',termin='',referensi='Pemesanan pengujian refund pemasok',pesan='',item=[dict(id=str(uuid.uuid4()),produk=product['id'],nama=product['nama'],jenis='',merek='',model='',spesifikasi='',deskripsi='',jumlah='100',satuan=product['dasar'],harga='10000',produk_revisi=str(product['revisi']),mode_pajak='tanpa_pajak',pajak_id='',versi_pajak='')])
   preview=step('order_preview',lambda:c.sql("SELECT jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'))FROM(SELECT lajur.pratinjau_dokumen_pengadaan67("+literal(doc)+"::uuid,0,'pesanan',"+literal(json.dumps(raw))+"::jsonb,NULL::uuid)s)x;"))
   raw['_pratinjau']=preview['fingerprint'];state['intent']={'name':'create_order','doc':doc,'event':event,'key':key,'raw':raw};save()
   step('create_order',lambda:c.sql("SELECT to_jsonb(lajur.simpan_dokumen_pembelian65("+','.join(literal(v)+'::uuid'for v in [doc,event,key])+",0,'buat','pesanan',"+literal(json.dumps(raw))+"::jsonb,NULL::uuid,''));"))
   assert image()==before,'Order must not create stock or journal'
   order_payload=dict(company_id=c.identity['company'],id=None,order_id=doc,document_kind=None,account_kind=None,q='',page=1,per_page=20)
   order=step('order70',lambda:c.sql("SELECT lajur.baca_uang_muka_pembelian70('order',"+literal(json.dumps(order_payload))+"::jsonb);"))
  advance=dict(company_id=c.identity['company'],request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,kind='advance',action='create',source=dict(order=order['source'],advance=None,invoice=None),reason='',fingerprint=None,input=dict(date=c.identity['today'],amount_minor='20000000',cash_account='1130',advance_account='1400',reference='DP pembelian pengujian'))
  dp=step('create_dp70',lambda:commit('create_dp70',advance,'70'))
  choices=step('advance_sources',lambda:c.read('advances'))['items'];source=next(x for x in choices if x['source']['owner_document_id']==doc)
  assert source['source']['scope']=='goods_order'and source['remaining_minor']=='20000000'
  refund=dict(company_id=c.identity['company'],request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,kind='advance_refund',action='create',reason='',fingerprint=None,input=dict(source=source['source'],date=c.identity['today'],amount_minor='8000000',cash_account='1120',reference='Pengembalian DP pengujian'))
  posted=step('create_refund',lambda:commit('create_refund',refund))
  detail=step('detail_source_labels',lambda:c.read('detail',id=refund['document_id']))
  assert detail['sources'][0]['number']and detail['sources'][0]['source_path'].startswith('/pembelian/')and detail['sources'][0]['amount_minor']=='8000000'
  assert detail['cash_account']=={'value':'1120','label':'Kas Kecil'}
  position=step('position70_after_refund',lambda:c.sql("SELECT lajur.baca_uang_muka_pembelian70('order',"+literal(json.dumps(order_payload))+"::jsonb);"))
  assert position['advance_remaining_minor']=='12000000'and position['payable_remaining_minor']=='0'
  extra=copy.deepcopy(refund);extra.update(request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),fingerprint=None);extra['input']['amount_minor']='13000000'
  step('over_refund',lambda:denied('over_refund',lambda:c.command('preview',extra),'Refund melebihi sisa DP sumber'))
  for action in ['update','delete']:
   change=copy.deepcopy(advance);change.update(request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),revision=1,action=action,reason='Koreksi DP pengujian',fingerprint=None)
   if action=='update':change['input']['amount_minor']='15000000'
   else:change['input']=None
   step('source_dp_'+action+'_blocked',lambda v=change:denied('source_dp',lambda:rpc('pratinjau_uang_muka_pembelian70',v),'refund aktif'))
  all_rows=step('search_supplier',lambda:c.read('documents',q=detail['summary']['supplier']['label']))
  assert refund['document_id']in[x['document_id']for x in all_rows['items']]and all_rows['pagination']['total']>=1
  after=step('after',image);assert after['journal_count']==before['journal_count']+2 and after['stock']==before['stock']and after['assets']==before['assets']
  state.update(status='PASS_NATIVE_GOODS_REFUND_SOURCE_GUARDS',intent=None);save();print(json.dumps({'status':state['status'],'completed':state['completed'],'journals_added':2,'stock_assets_unchanged':True}));return 0
 except Exception as e:
  state.update(status='FAIL_STOP_RECONCILE',error=str(e),traceback=traceback.format_exc());save();print(json.dumps({'status':state['status'],'current':state['current'],'completed':state['completed'],'error':str(e)}));return 1
if __name__=='__main__':raise SystemExit(main())
