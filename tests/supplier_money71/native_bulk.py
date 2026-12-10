"""Two-invoice, one-journal native lifecycle; isolated synthetic DB only."""
import json,sys,uuid,traceback
from native_client import Client,ROOT,literal
SUPPLIER='ab897c74-f20c-49d2-bb33-dd726747dd7f'
def main():
 c=Client();out=ROOT/('docs/qa/paket-pemasok-lot71/NATIVE-BULK-'+c.manifest['module'][1][:12]+'.json')
 if out.exists():raise RuntimeError('Reconcile existing committed receipt before retrying')
 state={'status':'STARTED_SYNTHETIC_ONLY','database':c.manifest['database'],'module':c.manifest['module'],'completed':[],'current':None,'results':{}}
 def save():out.write_text(json.dumps(state,indent=2)+'\n')
 def step(name,fn):
  state['current']=name;save();v=fn();state['results'][name]=v;state['completed'].append(name);state['current']=None;save();return v
 def apply(name,p):
  preview=c.command('preview',p);p['fingerprint']=preview['fingerprint'];state['planned']={'name':name,'command':p,'preview':preview};save()
  ack=c.command('apply',p);state['planned']['ack']=ack;save();return dict(command=p,preview=preview,ack=ack)
 def image(selected):
  all_rows=c.read('invoices',supplier_id=SUPPLIER)['items'];rows={x['source']['document_id']:x for x in all_rows}
  wanted=[x['source']['document_id']for x in selected];assert all(x in rows for x in wanted)
  where=','.join(literal(x)+'::uuid'for x in wanted)
  ledger=c.sql("SELECT jsonb_build_object('journal_count',(SELECT count(*)FROM lajur.jurnal),"+
   "'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.peristiwa_stok s),"+
   "'assets',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.aset_register s),"+
   "'ap',(SELECT jsonb_object_agg(z.id,z.remaining::text)FROM(SELECT p.id,sum(p.sisa)remaining FROM lajur.posisi_utang_aset65("+literal(c.identity['today'])+"::date)p WHERE p.id IN("+where+")GROUP BY p.id)z));")
  return {'remaining':{x:rows[x]['remaining_minor']for x in wanted},'ledger':ledger}
 try:
  save();available=step('sources',lambda:c.read('invoices',supplier_id=SUPPLIER))['items']
  selected=[x for x in available if x['source']['scope']=='asset_purchase'and int(x['remaining_minor'])>=100000000][:2];assert len(selected)==2
  before=step('before',lambda:image(selected));doc=str(uuid.uuid4())
  def command(action,revision,amounts,cash='1130'):
   return dict(company_id=c.identity['company'],request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=doc,revision=revision,kind='batch_payment',action=action,
    reason=''if action=='create'else'Koreksi pembayaran sintetis',fingerprint=None,input=None if action=='delete'else dict(supplier_id=SUPPLIER,date=c.identity['today'],amount_minor=str(sum(amounts)),cash_account=cash,reference='Pembayaran dua tagihan',allocations=[dict(source=x['source'],amount_minor=str(n))for x,n in zip(selected,amounts)]))
  created=step('create',lambda:apply('create',command('create',0,[10000000,20000000])))
  after_create=step('after_create',lambda:image(selected));
  for x,paid in zip(selected,[10000000,20000000]):
   i=x['source']['document_id'];assert int(after_create['remaining'][i])==int(before['remaining'][i])-paid
   assert after_create['ledger']['ap'][i]==after_create['remaining'][i]
  h=step('first_history',lambda:c.read('history',id=doc));assert len(h['items'])==1 and len(h['items'][0]['journal_ids'])==1
  journal=h['items'][0]['journal_ids'][0]
  proof=step('one_journal',lambda:c.sql("SELECT jsonb_build_object('debit',sum(b.debit)::text,'credit',sum(b.kredit)::text,'bank_credits',count(*)FILTER(WHERE b.akun='1130'AND b.kredit>0))FROM lajur.baris_jurnal b WHERE b.jurnal_id="+literal(journal)+"::uuid;"))
  assert int(proof['debit'])==int(proof['credit'])==30000000 and proof['bank_credits']==1
  replay=step('replay',lambda:c.command('apply',created['command']));assert replay['replayed']and replay['event_id']==created['ack']['event_id']
  assert image(selected)['ledger']['journal_count']==after_create['ledger']['journal_count']
  updated=step('update_allocations',lambda:apply('update_allocations',command('update',1,[5000000,25000000])))
  assert updated['preview']['cash_change_minor']=='0';after_update=step('after_update',lambda:image(selected))
  for x,paid in zip(selected,[5000000,25000000]):
   i=x['source']['document_id'];assert int(after_update['remaining'][i])==int(before['remaining'][i])-paid and after_update['ledger']['ap'][i]==after_update['remaining'][i]
  changed_bank=step('update_bank',lambda:apply('update_bank',command('update',2,[5000000,25000000],'1120')))
  assert changed_bank['preview']['cash_change_minor']=='0'and {x['account']['value']:x['change_minor']for x in changed_bank['preview']['cash_effects']}=={'1120':'-30000000','1130':'30000000'}
  deleted=step('delete',lambda:apply('delete',command('delete',3,[])))
  final=step('after_delete',lambda:image(selected));assert final['remaining']==before['remaining']and final['ledger']['ap']==before['ledger']['ap']
  assert final['ledger']['journal_count']==before['ledger']['journal_count']+6
  for v in [after_create,after_update,final]:assert v['ledger']['stock']==before['ledger']['stock']and v['ledger']['assets']==before['ledger']['assets']
  h=step('history_final',lambda:c.read('history',id=doc));assert h['pagination']['total']==4 and sum(len(x['journal_ids'])for x in h['items'])==6
  journal_ids=[j for entry in h['items']for j in entry['journal_ids']]
  encoded=','.join(literal(j)+'::uuid'for j in journal_ids)
  numbers=step('journal_numbers',lambda:c.sql("SELECT coalesce(jsonb_agg(jsonb_build_object('journal_id',n.jurnal_id,'number',n.nomor,'engine',n.mesin,'backfill',n.backfill)),'[]')FROM lajur.nomor_jurnal37 n WHERE n.jurnal_id IN("+encoded+");"))
  assert len(numbers)==len(journal_ids)and all(x['engine']=='BPB'and x['number'].startswith('LJ-BPB-')and x['backfill']is False for x in numbers)
  state.update(status='PASS_NATIVE_TWO_INVOICE_BULK_LIFECYCLE',planned=None);save();print(json.dumps({'status':state['status'],'completed':state['completed'],'journals_added':6,'one_bank_credit_per_payment':True,'stock_assets_unchanged':True}));return 0
 except Exception as e:
  state.update(status='FAIL_STOP_RECONCILE',error=str(e),traceback=traceback.format_exc());save();print(json.dumps({'status':state['status'],'completed':state['completed'],'current':state['current'],'error':str(e)}));return 1
if __name__=='__main__':sys.exit(main())
