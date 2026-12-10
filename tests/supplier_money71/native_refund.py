"""Committed native refund life cycle on a disposable synthetic clone only.
Durable planned/exact-body receipts precede every write; no automatic rerun.
"""
from pathlib import Path
import json,sys,uuid,traceback
from native_client import Client,ROOT,literal

def main():
 c=Client();out=ROOT/('docs/qa/paket-pemasok-lot71/NATIVE-REFUND-'+c.manifest['module'][1][:12]+'.json')
 if out.exists():raise RuntimeError('Inspect the existing financial receipt; never replay this runner blindly')
 state={'status':'STARTED_SYNTHETIC_ONLY','database':c.manifest['database'],'module':c.manifest['module'],'completed':[],'current':None,'results':{}}
 def save():out.write_text(json.dumps(state,indent=2)+'\n')
 def step(name,fn):
  state['current']=name;save();v=fn();state['results'][name]=v;state['completed'].append(name);state['current']=None;save();return v
 def image(source):
  rows=c.read('advances',q=source['advance_event_id'])['items'];assert len(rows)==1
  ledger=c.sql("SELECT jsonb_build_object('journal_count',(SELECT count(*)FROM lajur.jurnal),'stock',"+
   "(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.peristiwa_stok s),"+
   "'assets',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.aset_register s));")
  return {'source':rows[0],'ledger':ledger}
 def apply(name,p):
  preview=c.command('preview',p);p['fingerprint']=preview['fingerprint']
  state['planned']={'name':name,'command':p,'preview':preview};save()
  ack=c.command('apply',p);state['planned']['ack']=ack;save();return dict(command=p,preview=preview,ack=ack)
 try:
  save();sources=step('read_sources',lambda:c.read('advances'))['items']
  eligible=[x for x in sources if x['source']['scope']=='legacy_acquisition'and int(x['remaining_minor'])>=100]
  assert eligible,'Existing approved fixture must contain the small legacy100minor DP; no new seed guessed'
  source=eligible[0]['source'];before=step('before',lambda:image(source));document=str(uuid.uuid4())
  def command(action,revision,amount=None):
   return dict(company_id=c.identity['company'],request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=document,revision=revision,
    kind='advance_refund',action=action,reason=''if action=='create'else'Koreksi sintetis',fingerprint=None,
    input=None if action=='delete'else dict(source=source,date=c.identity['today'],amount_minor=str(amount),cash_account='1130',reference='Pengembalian sisa DP pemasok'))
  created=step('create',lambda:apply('create',command('create',0,50)))
  after_create=step('after_create',lambda:image(source));assert int(after_create['source']['remaining_minor'])==int(before['source']['remaining_minor'])-50
  replay=step('replay',lambda:c.command('apply',created['command']));assert replay['replayed']is True and replay['event_id']==created['ack']['event_id']
  assert image(source)['ledger']['journal_count']==after_create['ledger']['journal_count']
  updated=step('update',lambda:apply('update',command('update',1,40)))
  after_update=step('after_update',lambda:image(source));assert int(after_update['source']['remaining_minor'])==int(before['source']['remaining_minor'])-40
  assert updated['preview']['cash_change_minor']=='-10'
  deleted=step('delete',lambda:apply('delete',command('delete',2)))
  after_delete=step('after_delete',lambda:image(source));assert after_delete['source']['remaining_minor']==before['source']['remaining_minor']
  assert deleted['preview']['cash_change_minor']=='-40'and deleted['preview']['amount_minor']=='40'
  for after in [after_create,after_update,after_delete]:
   assert after['ledger']['stock']==before['ledger']['stock']and after['ledger']['assets']==before['ledger']['assets']
  assert after_delete['ledger']['journal_count']==before['ledger']['journal_count']+4
  detail=step('detail_deleted',lambda:c.read('detail',id=document));assert detail['summary']['status']=='deleted'and detail['input']['amount_minor']=='40'
  history=step('history',lambda:c.read('history',id=document));assert history['pagination']['total']==3 and sum(len(v['journal_ids'])for v in history['items'])==4
  journal_ids=[j for entry in history['items']for j in entry['journal_ids']]
  encoded=','.join(literal(j)+'::uuid'for j in journal_ids)
  numbers=step('journal_numbers',lambda:c.sql("SELECT coalesce(jsonb_agg(jsonb_build_object('journal_id',n.jurnal_id,'number',n.nomor,'engine',n.mesin,'backfill',n.backfill)),'[]')FROM lajur.nomor_jurnal37 n WHERE n.jurnal_id IN("+encoded+");"))
  assert len(numbers)==len(journal_ids)and all(x['engine']=='RDP'and x['number'].startswith('LJ-RDP-')and x['backfill']is False for x in numbers)
  state.update(status='PASS_NATIVE_LEGACY_REFUND_LIFECYCLE',planned=None);save();print(json.dumps({'status':state['status'],'completed':state['completed'],'journals_added':4,'stock_assets_unchanged':True}));return 0
 except Exception as e:
  state.update(status='FAIL_STOP_RECONCILE',error=str(e),traceback=traceback.format_exc());save();print(json.dumps({'status':state['status'],'completed':state['completed'],'current':state['current'],'error':str(e)}));return 1
if __name__=='__main__':sys.exit(main())
