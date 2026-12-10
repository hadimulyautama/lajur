"""Public72 cancel-family and late-error/deferred rollback on synthetic PG."""
import copy,hashlib,json,os,subprocess,uuid
from lot72_client import Client
from native_client import ROOT,DOCKER,literal
F=ROOT/'docs/qa/paket-pemasok-lot71'
def main():
 c=Client();seed=json.loads((F/'LOT72-ORACLE-CURRENT.json').read_text());raw=seed['raw'];g=seed['warehouse'];product=seed['ids']['product'];day=c.identity['today']
 old_path=F/('LOT72-CANCEL-ROLLBACK-'+c.manifest['module'][1][:12]+'.json');old=json.loads(old_path.read_text());assert old['current']=='native_retired_alias_0'and old['results']['cancel']['state']=='cancelled'
 out=F/('LOT72-CANCEL-ROLLBACK-'+c.manifest['module'][1][:12]+'-resume.json');assert not out.exists()
 def u(x):return literal(x)+'::uuid'
 def j(x):return literal(json.dumps(x))+'::jsonb'
 def image():return c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'journal_sha',(SELECT md5(jsonb_agg(to_jsonb(x)ORDER BY id)::text)FROM lajur.jurnal x),'stock_sha',(SELECT md5(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text)::text)FROM lajur.peristiwa_stok x));")
 lot=c.read_lot('lots',warehouse_id=g,product_id=raw)['items'][0]
 def body():return dict(company_id=c.identity['company'],request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=str(uuid.uuid4()),revision=0,action='create',reason='',fingerprint=None,input=dict(warehouse_id=g,date=day,manufactured_product_id=product,formula_revision=2,reference='QA72 cancellation and rollback',output=dict(quantity='0.67',unit='kg'),materials=[dict(product_id=raw,unit='kg',quantity='1',lots=[dict(lot_id=lot['lot_id'],revision=lot['revision'],quantity_base='1')])],process_costs=[],byproducts=[dict(product_id='2037370a-ebca-45e7-aded-fb96eb24f0f3',unit='kg',quantity='0',book_value_minor='0')],book_allocation_basis='Hasil samping aktual nol',operational_allocation=None))
 cancelled=old['cancelled_command'];s=copy.deepcopy(old);s.update(status='RESUME_AFTER_NEGATIVE_ASSERTION_MATCHER_FIX',previous_receipt=str(old_path.relative_to(ROOT)),current=None);s.pop('error',None)
 def save():out.write_text(json.dumps(s,indent=2)+'\n')
 def step(name,fn):
  if name in s['results']:return s['results'][name]
  s['current']=name;save();r=fn();s['results'][name]=r;s['current']=None;save();return r
 try:
  save();before=step('before',image)
  result=step('cancel',lambda:c.lot_command('cancel',cancelled));assert result['state']=='cancelled'
  assert step('cancel_replay',lambda:c.lot_command('cancel',cancelled))==result
  try:c.lot_command('apply',cancelled)
  except RuntimeError as e:assert 'Permintaan sudah ditutup tanpa posting'in str(e);s['results']['cancelled_apply_denial']=str(e);save()
  else:raise AssertionError('Cancelled apply accepted')
  def derived(v,p):return str(uuid.UUID(hashlib.md5(('lajur/conversion-lot72/'+v+'/'+p).encode()).hexdigest()))
  correction=derived(cancelled['request_id'],'correction');replacement=str(uuid.UUID(hashlib.md5(('lajur-conversion-correction33/'+correction+'/pengganti').encode()).hexdigest()))
  aliases=[cancelled['request_id'],derived(cancelled['request_id'],'create'),correction,replacement]
  for index,key in enumerate(aliases):
   native=str(uuid.uuid4());args=','.join((u(native),u(g),literal(day)+'::date',u(product),'2',"'QA72 retired alias'",'0.67',"'kg'",j([dict(produk=raw,satuan='kg',jumlah='1')]),"'[]'::jsonb",j([dict(produk='2037370a-ebca-45e7-aded-fb96eb24f0f3',satuan='kg',jumlah='0',nilai=0)]),"'Hasil samping aktual nol'"))
   p=c.sql("SELECT jsonb_build_object('fingerprint',encode(sha256(convert_to(z::text,'UTF8')),'hex'))FROM(SELECT lajur.snapshot_konversi30("+args+')z)x;')
   s['current']='native_retired_alias_'+str(index);s.setdefault('negative_intents',[]).append(dict(alias=key,canonical_id=native,fingerprint=p['fingerprint']));save()
   tail=args[len(u(native))+1:]
   try:c.sql('BEGIN;SELECT to_jsonb(lajur.simpan_konversi30('+u(native)+','+u(key)+','+literal(p['fingerprint'])+','+tail+'));ROLLBACK;')
   except RuntimeError as e:
    s['results']['alias_'+str(index)+'_denied']=str(e);save()
    assert ('permintaan'in str(e).lower()or'Kunci sudah digunakan oleh Aset Tetap'in str(e))and'fingerprint'not in str(e).lower()
   else:raise AssertionError('Retired alias accepted by old writer; transaction explicitly rolled back')
  assert image()==before
  late=body();late['fingerprint']=c.lot_command('preview',late)['fingerprint'];s['late_command']=late;s['current']='one_apply_then_constraints_immediate_then_error';save()
  role='lajur_pilot_a';m=c.manifest;conn='host=lajur-fixture68.railway.internal hostaddr=127.0.0.1 dbname='+m['database']+' user='+role+' sslmode=verify-full sslrootcert=/tmp/lajur-native68/public-ca.pem connect_timeout=3'
  q='BEGIN ISOLATION LEVEL READ COMMITTED;SELECT jsonb_build_object(\'provisional_ack\',lajur.simpan_konversi_lot72('+j(late)+'));SET CONSTRAINTS ALL IMMEDIATE;SELECT jsonb_build_object(\'constraints\',\'validated\');SELECT 1/0;COMMIT;'
  r=subprocess.run(DOCKER+['exec','-i','-e','PGPASSWORD',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',conn],input=q,text=True,env=dict(os.environ,PGPASSWORD=c._auth['db_passwords'][role]),capture_output=True,timeout=25)
  observed=[json.loads(x)for x in r.stdout.splitlines()if x.startswith('{')];s['results']['late_error']=dict(exit_code=r.returncode,error=r.stderr[-2200:],observed=observed);save()
  assert r.returncode!=0 and 'division by zero'in r.stderr and len(observed)==2 and observed[1]==dict(constraints='validated')
  assert observed[0]['provisional_ack']['event_id']==late['event_id']
  assert image()==before
  try:c.read_lot('request',id=late['request_id'])
  except RuntimeError as e:assert 'no_data_found'in str(e)or'query returned no rows'in str(e)
  else:raise AssertionError('Rolled-back lot request persisted')
  s.update(status='PASS_CANCEL_FOUR_ALIASES_AND_LATE_DEFERRED_ROLLBACK',current=None,after=image(),limits=['Failure before COMMIT, not lost-COMMIT network fault','PostgreSQL RPC proof only']);save();print(json.dumps(dict(status=s['status'],journal_count=before['journals'],aliases_denied=4)))
 except Exception as e:
  s.update(status='STOP_RECONCILE_NO_RETRY',error=str(e));save();raise
if __name__=='__main__':main()
