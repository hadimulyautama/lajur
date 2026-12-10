"""Prepared-only disjoint old30/new72 auxiliary-lock proof; root review first.
Default invocation does not connect. No automatic write retries or forced cleanup.
"""
import argparse,copy,json,subprocess,uuid
from pathlib import Path
from decimal import Decimal
ROOT=Path(__file__).resolve().parents[3];F=ROOT/'docs/qa/paket-pemasok-lot71'
FINAL='9980befa641a64e4e363319aee1c2eb94e39c92af87dad8fb739ab5dcf69f741'

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--execute-reviewed',action='store_true');args=ap.parse_args()
 if not args.execute_reviewed:print('PREPARED_NOT_EXECUTED: review old-new lock plan; no database connection');return 0
 from lot72_client import Client
 from native_client import DOCKER,literal
 from physical72_source import assembled
 out=F/'LOT72-INDEPENDENT-OLD-NEW-LOCK-RESUME-PG.json';assert not out.exists(),'Reconcile receipt IDs; do not rerun unknown writes'
 c=Client();assert c.manifest['database']=='lajur_lot72_3a1cf21d19ea145f'and c.identity['module']==FINAL and assembled()[1][1]==FINAL
 prior=json.loads((F/'LOT72-INDEPENDENT-OLD-NEW-LOCK-PG.json').read_text());assert prior['status']=='STOP_OLD_NEW_RECONCILE_NO_RETRY'and prior['known_commits']==[]and prior['slot_released']and prior['readonly_reconciliation']['old_doc_request']['documents']==0 and not prior['readonly_reconciliation']['new_request']['found']
 day=c.identity['today'];groups=prior['groups'];assert len(groups)==4
 saved=next(i['metadata']for i in prior['intents']if i['name']=='old_first')
 s=dict(status='STARTED_REVIEWED_OLD_NEW_PUBLIC_PG',database=c.manifest['database'],module=c.manifest['module'],groups=groups,results={},intents=[],current=None,browser=False,policy_changes=False)
 def save():out.write_text(json.dumps(s,indent=2,default=str)+'\n')
 def u(x):return literal(x)+'::uuid'
 def j(x):return literal(json.dumps(x))+'::jsonb'
 def step(name,fn,command=None):
  s['current']=name
  if command is not None:s['intents'].append(dict(name=name,state='SAVED_BEFORE_SOLE_PUBLIC_CALL',command=copy.deepcopy(command)))
  save();v=fn();s['results'][name]=v
  if command is not None:s['intents'][-1].update(state='ACK_OBSERVED',result=v)
  s['current']=None;save();return v
 def write(name,q):return step(name,lambda:c.sql(q),dict(public_sql=q))
 def image():return c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'gl',(SELECT jsonb_object_agg(akun,n::text)FROM(SELECT akun,sum(debit::numeric-kredit::numeric)n FROM lajur.baris_jurnal GROUP BY akun)z),'stock',(SELECT coalesce(jsonb_object_agg(k,v),'{}')FROM(SELECT gudang_id::text||':'||produk_id::text k,jsonb_build_object('quantity',sum(perubahan_jumlah)::text,'value',sum(perubahan_nilai)::text)v FROM lajur.peristiwa_stok GROUP BY gudang_id,produk_id)z));")
 def norm(stock):return {k:{n:str(Decimal(v[n]).normalize())for n in('quantity','value')}for k,v in stock.items()if Decimal(v['quantity'])or Decimal(v['value'])}
 def fp(expression):return c.sql("SELECT jsonb_build_object('snapshot',z,'fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT "+expression+'z)x;')
 committed=[]
 try:
  save();baseline=step('baseline_existing_sources',image);assert baseline==prior['results']['baseline_after_setup']and baseline['journals']==78
  for case in('old_first','new_first'):
   for kind in('old','new'):
    ids=groups[case+'_'+kind];stock=baseline['stock'][ids['warehouse']+':'+ids['raw']];assert Decimal(stock['quantity'])==3 and Decimal(stock['value'])==1800000
  step('saved_old_absent',lambda:c.sql("SELECT jsonb_build_object('count',(SELECT count(*)FROM lajur.konversi_produk WHERE id="+u(saved['old']['document_id'])+' OR permintaan_id='+u(saved['old']['request_id'])+'))'))
  assert s['results']['saved_old_absent']['count']==0
  try:c.read_lot('request',id=saved['new']['request_id']);raise AssertionError('Saved known-rollback request unexpectedly exists')
  except RuntimeError as e:
   assert 'no_data_found'in str(e)or'query returned no rows'in str(e)
  s['results']['saved_new_absent']=True;save()
  assert len({v[k]for v in groups.values()for k in('warehouse','raw','product')})==12
  child_path=Path(__file__).with_name('lot72_old_new_lock_child.py');child=child_path.read_text()
  for case,order in [('old_first',('old','new')),('new_first',('new','old'))]:
   q={};metadata={}
   oi=groups[case+'_old'];old_doc,old_request=(saved['old']['document_id'],saved['old']['request_id'])if case=='old_first'else(str(uuid.uuid4()),str(uuid.uuid4()))
   old_args=','.join((u(old_doc),u(oi['warehouse']),literal(day)+'::date',u(oi['product']),'1',literal('QALK '+case),'0.67',"'kg'",j([dict(produk=oi['raw'],satuan='kg',jumlah='1')]),"'[]'::jsonb","'[]'::jsonb","''"))
   old_preview=step(case+'_old_preview',lambda:fp('lajur.snapshot_konversi30('+old_args+')'))
   q['old']='SELECT to_jsonb(lajur.simpan_konversi30('+u(old_doc)+','+u(old_request)+','+literal(old_preview['fingerprint'])+','+old_args[len(u(old_doc))+1:]+'));'
   metadata['old']=dict(document_id=old_doc,request_id=old_request,warehouse=oi['warehouse'],products=[oi['raw'],oi['product']])
   ni=groups[case+'_new'];lots=c.read_lot('lots',warehouse_id=ni['warehouse'],product_id=ni['raw'])['items'];lot=next(x for x in lots if x['origin']['document_id']==ni['purchase'])
   cmd=dict(company_id=c.identity['company'],request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,action='create',reason='',fingerprint=None,input=dict(warehouse_id=ni['warehouse'],date=day,manufactured_product_id=ni['product'],formula_revision=1,reference='QALK '+case,output=dict(quantity='0.67',unit='kg'),materials=[dict(product_id=ni['raw'],unit='kg',quantity='1',lots=[dict(lot_id=lot['lot_id'],revision=lot['revision'],quantity_base='1')])],process_costs=[],byproducts=[],book_allocation_basis='',operational_allocation=None))
   if case=='old_first':
    for key in('request_id','event_id','document_id'):cmd[key]=saved['new'][key]
   p=step(case+'_new_preview',lambda:c.lot_command('preview',cmd));cmd['fingerprint']=p['fingerprint'];q['new']='SELECT to_jsonb(lajur.simpan_konversi_lot72('+j(cmd)+'));';metadata['new']=cmd
   payload=dict(database=c.manifest['database'],company=c.identity['company'],queries={'a':q[order[0]],'b':q[order[1]]},commands=[None,None])
   s['current']=case;s['intents'].append(dict(name=case,state='SAVED_BEFORE_BOUNDED_TWO_PUBLIC_CALLS',order=order,payload=payload,metadata=metadata));save()
   proc=subprocess.run(DOCKER+['exec','-i',c.manifest['container'],'/usr/local/bin/python','-B','-c',child],input=json.dumps(payload).encode(),capture_output=True,timeout=12)
   if proc.returncode or not proc.stdout:raise RuntimeError('Unknown child outcome; read saved IDs before any continuation, no retry: '+proc.stderr.decode()[-1200:])
   race=json.loads(proc.stdout);s['results'][case]=race;save()
   # Record known commits before asserting results. Never resend either call.
   for letter,kind in zip(('a','b'),order):
    event=race.get('results',{}).get(letter,{})
    if event.get('state')=='COMMIT_OBSERVED':committed.append(dict(kind=kind,metadata=metadata[kind],case=case))
   assert not race.get('error')and race['all_connections_closed']and race['duration_seconds']<10
   assert race['auxiliary_wait_samples']>0,'No observed company-auxiliary lock match; timing alone is insufficient'
   assert all(race['results'][letter]['state']=='COMMIT_OBSERVED'for letter in('a','b')),'Known stale/rejection is not retried; report partial proof'
   # Normal public/read-only status paths, preserving original source identities.
   step(case+'_new_status',lambda:c.read_lot('request',id=cmd['request_id']))
   step(case+'_old_status',lambda:c.sql('SELECT to_jsonb(z)FROM(SELECT id,permintaan_id,ordinal FROM lajur.konversi_produk WHERE id='+u(old_doc)+' AND permintaan_id='+u(old_request)+')z;'))
  # Later canonical dependencies are unwound in reverse commit order only.
  for n,entry in enumerate(reversed(committed)):
   if entry['kind']=='new':
    original=entry['metadata'];detail=step('cleanup_new_detail_'+str(n),lambda original=original:c.read_lot('detail',id=original['document_id']));assert detail['actions']['delete']['allowed'],detail['actions']['delete']['reason']
    cmd=dict(company_id=c.identity['company'],request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=original['document_id'],revision=detail['summary']['revision'],action='delete',reason='QA cleanup own disjoint lock case',input=None,fingerprint=None);p=step('cleanup_new_preview_'+str(n),lambda:c.lot_command('preview',cmd));cmd['fingerprint']=p['fingerprint'];step('cleanup_new_'+str(n),lambda:c.lot_command('apply',cmd),cmd)
   else:
    source=entry['metadata']['document_id'];correction,key=str(uuid.uuid4()),str(uuid.uuid4());pa=','.join((u(correction),u(source),"'hapus'","'{}'::jsonb"));p=step('cleanup_old_preview_'+str(n),lambda:fp('lajur.snapshot_aksi_konversi33('+pa+')'));write('cleanup_old_'+str(n),'SELECT to_jsonb(lajur.simpan_aksi_konversi33('+','.join((u(correction),u(source),u(key),literal(p['fingerprint']),"'hapus'","'{}'::jsonb"))+'));')
  final=step('final',image);assert final['journals']==baseline['journals']and final['gl']==baseline['gl']and norm(final['stock'])==norm(baseline['stock'])
  assert assembled()[1][1]==FINAL
  s.update(status='PASS_RESUMED_DISJOINT_OLD30_NEW72_BOTH_ORDERS_AUXILIARY_GRAPH',current=None,limits=['No reseed; four prior source purchases remain, baseline78; own conversion parents only reversed','No browser/HTTP or hosted claim','Actual company auxiliary advisory key matched in pg_locks, not merely elapsed timing']);save();print(s['status']);return 0
 except BaseException as error:
  s.update(status='STOP_OLD_NEW_RECONCILE_NO_RETRY',error_type=type(error).__name__,error=str(error)[:2600],known_commits=committed,cleanup_limit='No forced cleanup or implicit resume; saved source/parent IDs must be reviewed');save()
  try:s['results']['readonly_after_error']=image();save()
  except Exception as e:s['readback_error']=str(e)[:1600];save()
  print(json.dumps(dict(status=s['status'],current=s['current'],error=s['error'])));return 1
if __name__=='__main__':raise SystemExit(main())
