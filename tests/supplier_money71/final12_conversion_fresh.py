"""Final source12: both multioutput branches through the public writer, rollback only."""
import copy,json,uuid
from decimal import Decimal
from lot72_client import Client
from native_client import ROOT,literal
F=ROOT/'docs/qa/paket-pemasok-lot71';out=F/'LOT72-FINAL12-ZERO-MIXED-FRESH.json';assert not out.exists()
c=Client();assert c.manifest['module'][1]=='12cb15cffbc9618109742d7a35491b84011f7e48bbb08a735bb84839a73aa0fc'
old=json.loads((F/'LOT72-P2-ZERO-OUTPUT-7c4f1d842da1-resume-finish-complete.json').read_text());assert old['status']=='PASS_PUBLIC_ZERO_AND_MIXED_OUTPUT_CREATE_REPLAY_INVERSE'
def image():return c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.peristiwa_stok s),'lines',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.baris_jurnal s));")
r=dict(status='INTENT_FINAL12_PUBLIC_MULTI_ROLLBACK',module=c.manifest['module'],before=image(),intents=[],results={},beta_changes=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
try:
 for name in('zero_apply','mixed_apply'):
  body=copy.deepcopy(next(v['command']for v in old['intents']if v['name']==name));body.update(request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),fingerprint=None)
  for material in body['input']['materials']:
   lots=c.read_lot('lots',warehouse_id=body['input']['warehouse_id'],product_id=material['product_id'])['items'];lot=max(lots,key=lambda v:Decimal(v['operational_cost_minor'])/Decimal(v['available_quantity_base']));material['lots']=[dict(lot_id=lot['lot_id'],revision=lot['revision'],quantity_base=material['quantity'])]
  preview=c.lot_command('preview',body);assert image()==r['before'];body['fingerprint']=preview['fingerprint'];r['intents'].append(dict(name=name,command=body,transaction='BEGIN;PUBLIC APPLY;SET CONSTRAINTS ALL IMMEDIATE;ROLLBACK',status='SAVED_BEFORE_ROLLBACK_ONLY_CALL'));save()
  ack=c.sql('BEGIN;SELECT lajur.simpan_konversi_lot72('+literal(json.dumps(body))+'::jsonb);SET CONSTRAINTS ALL IMMEDIATE;ROLLBACK;')
  r['results'][name]=dict(ack=ack,preview=preview,after=image());save()
  assert ack['revision']==1 and ack['document_id']==body['document_id'];assert image()==r['before']
  try:
   c.read_lot('detail',id=body['document_id']);raise AssertionError('Rolled-back document must not exist')
  except RuntimeError as missing:
   assert 'no_data_found'in str(missing);r['results'][name]['expected_not_found']=str(missing);save()
  r['results'][name]=dict(ack=ack,preview=preview,after=image());r['intents'][-1]['status']='PUBLIC_APPLY_ACK_THEN_FORCED_CONSTRAINT_AND_ROLLBACK_OBSERVED';save()
 r.update(status='PASS_FINAL12_ZERO_AND_MIXED_PUBLIC_FORCED_ROLLBACK',after=image());save();print(json.dumps(dict(status=r['status'],module=c.manifest['module'],cases=2,journals=r['after']['journals'],financial_commit=False)))
except BaseException as e:r.update(status='STOP_RECONCILE_FINAL12_NO_RETRY',error=str(e));save();raise
