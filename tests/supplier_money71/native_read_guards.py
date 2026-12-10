"""Read-only two-principal and closed-contract checks on synthetic71 only."""
import json,sys,uuid
from native_client import Client,ROOT,literal

def main():
 c=Client();qa=ROOT/'docs/qa/paket-pemasok-lot71';out=qa/('NATIVE-READ-GUARDS-'+c.manifest['module'][1][:12]+'.json')
 if out.exists():raise RuntimeError('Inspect the existing guard receipt before rerunning')
 result={'status':'STARTED_READ_ONLY','module':c.manifest['module'],'database':c.manifest['database'],'checks':[],'financial_writes':False}
 def reject(name,fn,contains=None):
  try:fn()
  except RuntimeError as e:
   text=str(e);assert contains is None or contains.lower()in text.lower(),text
   result['checks'].append({'case':name,'result':'REJECTED','message':text.splitlines()[0]});out.write_text(json.dumps(result,indent=2)+'\n');return
  raise AssertionError(name+' unexpectedly succeeded')
 try:
  before=c.sql('SELECT to_jsonb(count(*))FROM lajur.jurnal;')
  for field,value in [('page',0),('page',100001),('per_page',19),('q','a\nb'),('actor_id',str(uuid.uuid4())),('id',str(uuid.uuid4()))]:
   reject('closedfilter:'+field+':'+str(value),lambda f=field,v=value:c.read('advances',**{f:v}))
  b=c.sql("SELECT jsonb_build_object('company',k.perusahaan_id,'actor',k.pengguna_id,'session',session_user,'effective',current_user)FROM lajur.konteks()k;",'b')
  assert b['company']!=c.identity['company']and b['session']==b['effective']=='lajur_pilot_b'
  own=c.read('suppliers',who='b',company_id=b['company']);assert own['pagination']['per_page']==20
  result['checks'].append({'case':'tenantBownauthorizedread','result':'PASS'})
  reject('tenantBcannotdeclarecompanyA',lambda:c.read('suppliers',who='b'))
  refund=json.loads((qa/('NATIVE-REFUND-'+c.manifest['module'][1][:12]+'.json')).read_text())
  document=refund['results']['delete']['ack']['document_id']
  reject('tenantBcannotreadAdocument',lambda:c.read('detail',who='b',company_id=b['company'],id=document))
  reject('privatehelperdeniedA',lambda:c.sql('SELECT to_jsonb(lajur._pembayaran_pembelian71());'),contains='permission denied')
  reject('privatehelperdeniedB',lambda:c.sql('SELECT to_jsonb(lajur._pembayaran_pembelian71());','b'),contains='permission denied')
  reject('privatefinancialtabledeniedA',lambda:c.sql('SELECT to_jsonb(count(*))FROM lajur.leg_uang_pemasok71;'),contains='permission denied')
  assert c.sql('SELECT to_jsonb(count(*))FROM lajur.jurnal;')==before
  result.update(status='PASS_NATIVE_TWO_TENANT_READ_GUARDS',journal_count_unchanged=True);out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({'status':result['status'],'checks':len(result['checks']),'financial_writes':False}));return 0
 except Exception as e:
  result.update(status='FAIL_GUARD_READ_ONLY',error=str(e));out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({'status':result['status'],'error':str(e)}));return 1
if __name__=='__main__':sys.exit(main())
