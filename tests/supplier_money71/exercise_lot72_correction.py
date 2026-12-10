"""Real PG owner guard, lot-only correction and traced deletion oracle."""
import copy,hashlib,json,uuid
from lot72_client import Client
from native_client import ROOT,literal
F=ROOT/'docs/qa/paket-pemasok-lot71'
def main():
 c=Client();source=json.loads((F/('LOT72-CREATE-'+c.manifest['module'][1][:12]+'-v2.json')).read_text());assert source['status']=='PASS_REAL_PG_BATCH_B_FIFO_BOOK_CREATE_REPLAY'
 seed=json.loads((F/'LOT72-ORACLE-CURRENT.json').read_text());doc=source['command']['document_id'];raw=seed['raw'];g=seed['warehouse'];product=seed['ids']['product']
 out=F/('LOT72-CORRECTION-'+c.manifest['module'][1][:12]+'.json');assert not out.exists()
 s=dict(status='INTENT_REAL_PG_LOT72_CORRECTION',module=c.manifest['module'],document_id=doc,results={},intents=[],current=None)
 def save():out.write_text(json.dumps(s,indent=2)+'\n')
 def u(v):return literal(v)+'::uuid'
 def step(name,fn,command=None):
  s['current']=name
  if command is not None:s['intents'].append(dict(name=name,command=copy.deepcopy(command),state='SAVED_BEFORE_ONE_PUBLIC_CALL'))
  save();r=fn();s['results'][name]=r
  if command is not None:s['intents'][-1].update(state='COMMIT_ACK_OBSERVED',result=r)
  s['current']=None;save();return r
 def image():
  return c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'gl',(SELECT jsonb_object_agg(akun,n::text)FROM(SELECT akun,sum(debit::numeric-kredit::numeric)n FROM lajur.baris_jurnal GROUP BY akun)x),'stock',(SELECT coalesce(jsonb_object_agg(p::text,jsonb_build_object('quantity',q::text,'value',v::text)),'{}')FROM(SELECT produk_id p,sum(perubahan_jumlah)q,sum(perubahan_nilai)v FROM lajur.peristiwa_stok WHERE gudang_id="+u(g)+" GROUP BY produk_id)x));")
 try:
  save();before=step('before',image);assert before==source['results']['after']
  canonical=str(uuid.UUID(hashlib.md5(('lajur/conversion-lot72/'+source['command']['event_id']+'/create').encode()).hexdigest()))
  denied=[]
  for action in('hapus','ubah'):
   i=str(uuid.uuid4());key=str(uuid.uuid4());input_value={}if action=='hapus'else dict(jumlah='1',satuan='kg',bahan=[dict(produk=raw,satuan='kg',jumlah='2')],biaya=[],samping=[],dasar='',referensi='QA72 actual batch B')
   q='SELECT to_jsonb(lajur.simpan_aksi_konversi33('+u(i)+','+u(canonical)+','+u(key)+','+literal('0'*64)+','+literal(action)+','+literal(json.dumps(input_value))+'::jsonb));'
   s['current']='legacy_owned_'+action;s['intents'].append(dict(name=s['current'],state='SAVED_NEGATIVE_PUBLIC_CALL',source=canonical,id=i,key=key));save()
   try:c.sql(q)
   except RuntimeError as e:
    assert 'Gunakan Ubah atau Hapus pada detail dokumen konversi lot'in str(e);denied.append(dict(action=action,error=str(e)))
   else:raise AssertionError('Native legacy write unexpectedly accepted owned source')
  s['results']['legacy_owned_denied']=denied;assert image()==before;save()
  choices=step('correction_lots',lambda:c.read_lot('lots',id=doc,document_revision=1,warehouse_id=g,product_id=raw))
  a=next(x for x in choices['items']if x['origin']['document_id']==seed['ids']['purchase_a'])
  body=copy.deepcopy(source['command']);body.update(request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),revision=1,action='update',reason='Salah memilih batch B; gunakan batch A',fingerprint=None)
  body['input']['materials'][0]['lots']=[dict(lot_id=a['lot_id'],revision=a['revision'],quantity_base='2')]
  p=step('update_preview',lambda:c.lot_command('preview',body));assert (p['book_total_minor'],p['operational_cost_minor'],p['difference_minor'])==('1200000','1200000','0')
  assert image()==before
  body['fingerprint']=p['fingerprint'];ack=step('update_apply',lambda:c.lot_command('apply',body),body);assert ack['revision']==2
  detail=step('detail_after_update',lambda:c.read_lot('detail',id=doc));assert detail['preview']==p and detail['summary']['revision']==2
  after=step('after_update',image);assert after==before,'Only lot attribution changed; canonical qty/value/GL must remain equal'
  r=step('update_replay',lambda:c.lot_command('apply',body),body);assert r['replayed']and r['revision']==2 and image()==after
  delete=dict(company_id=c.identity['company'],request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=doc,revision=2,action='delete',reason='Transaksi uji selesai; hapus melalui pembalik',fingerprint=None,input=None)
  p=step('delete_preview',lambda:c.lot_command('preview',delete));assert image()==after
  delete['fingerprint']=p['fingerprint'];ack=step('delete_apply',lambda:c.lot_command('apply',delete),delete);assert ack['revision']==3
  final=step('final',image);assert final['journals']==before['journals']and final['gl']==before['gl']
  assert final['stock'][raw]==dict(quantity='10',value='6250000')and final['stock'][product]==dict(quantity='0',value='0')
  lots=step('restored_lots',lambda:c.read_lot('lots',warehouse_id=g,product_id=raw));assert sorted((x['available_quantity_base'],x['operational_cost_minor'])for x in lots['items'])==[('5','3000000'),('5','3250000')]
  history=step('history',lambda:c.read_lot('history',id=doc));assert [x['action']for x in history['items']]==['delete','update','create']
  r=step('delete_replay',lambda:c.lot_command('apply',delete),delete);assert r['replayed']and r['revision']==3 and image()==final
  s.update(status='PASS_REAL_PG_LOT_ONLY_CORRECTION_DELETE_OWNER_GUARD_REPLAY',current=None);save();print(json.dumps(dict(status=s['status'],document_id=doc,journals=final['journals'])))
 except Exception as e:
  s.update(status='STOP_READBACK_BEFORE_ANY_RETRY',error=str(e));save();raise
if __name__=='__main__':main()
