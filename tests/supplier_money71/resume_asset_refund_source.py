"""Finish only the known synthetic PO whose DP preview failed before any write."""
import json,uuid,traceback,datetime
from http_fixture_client import Client,ROOT
from native_client import literal
c=Client();folder=ROOT/'docs/qa/paket-pemasok-lot71';prior=json.loads((folder/'ASSET-REFUND-SOURCE-SEED.json').read_text());out=folder/'ASSET-REFUND-SOURCE-RESUME.json';assert not out.exists(),'Reconcile existing receipt instead of repeating'
assert prior['status']=='FAIL_STOP_RECONCILE'and prior['completed']==['before','create_order']and prior['current']=='dp_preview'
doc=prior['intent']['doc'];s={'status':'STARTED_RESUME_SYNTHETIC_ONLY','database':c.manifest['database'],'module':c.manifest['module'],'source_order':doc,'completed':[],'current':None,'results':{}}
def save():out.write_text(json.dumps(s,indent=2)+'\n')
def step(name,fn):
 s['current']=name;save();v=fn();s['results'][name]=v;s['completed'].append(name);s['current']=None;save();return v
def image():return c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'assets',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.aset_register x));")
def preview(event,data):return c.sql("SELECT jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'))FROM(SELECT lajur.pratinjau_keuangan_pembelian65("+literal(doc)+"::uuid,"+literal(event)+"::uuid,'dp',"+literal(json.dumps(data))+"::jsonb,NULL::uuid)s)x;")
try:
 save();before=step('before',image);assert before==prior['results']['before']
 choices=step('sources_before',lambda:c.read('advances',per_page=100))['items'];assert not any(x['source']['owner_document_id']==doc for x in choices)
 event,key=[str(uuid.uuid4())for _ in range(2)];data=dict(tanggal=c.identity['today'],jumlah='20000000',akun_kas='1130',akun_dp='1400',bukti='DP aset untuk uji refund')
 nextday=str(datetime.date.fromisoformat(data['tanggal'])+datetime.timedelta(days=1))
 def future_rejected():
  try:preview(str(uuid.uuid4()),data|{'tanggal':nextday})
  except RuntimeError as e:
   assert 'Tanggal atau nominal pengadaan tidak sah'in str(e);return {'rejected':True,'date':nextday,'no_write':True}
  raise AssertionError('Future date was accepted')
 step('future_rejected',future_rejected);assert image()==before
 p=step('dp_preview',lambda:preview(event,data));assert image()==before
 s['intent']={'operation':'create_dp_for_existing_synthetic_po','doc':doc,'event':event,'key':key,'input':data,'fingerprint':p['fingerprint']};save()
 step('create_dp',lambda:c.sql("SELECT to_jsonb(lajur.simpan_keuangan_pembelian65("+','.join(literal(x)+'::uuid'for x in[doc,event,key])+",'dp',"+literal(json.dumps(data))+"::jsonb,NULL::uuid,"+literal(p['fingerprint'])+"));"))
 choice=next(x for x in step('sources_after',lambda:c.read('advances',per_page=100))['items']if x['source']['owner_document_id']==doc)
 assert choice['source']['scope']=='asset_purchase'and choice['remaining_minor']=='20000000'
 after=step('after',image);assert after['journals']==93 and after['stock']==before['stock']and after['assets']==before['assets']
 s.update(status='PASS_NEW_SYNTHETIC_ASSET_DP_SOURCE',intent=None,source=choice,no_register_or_stock_created=True,prior_order_not_recreated=True);save();print(json.dumps({'status':s['status'],'source':choice,'journals':after['journals']}))
except Exception as e:
 s.update(status='FAIL_STOP_RECONCILE',error=str(e),traceback=traceback.format_exc());save();print(json.dumps({'status':s['status'],'current':s['current'],'error':str(e)}));raise
