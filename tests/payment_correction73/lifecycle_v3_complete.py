"""Second correction, legacy bypass rejection, and delete on disposable v2."""
import copy,json,os,subprocess,uuid
from client import Client,ROOT,DOCKER,literal
c=Client();assert c.manifest['database'].endswith('_v3');F=ROOT/'docs/qa/payment_correction73';prior=json.loads((F/'SEALED-v3-FIRST-LIFECYCLE.json').read_text());assert prior['status']=='PASS_PUBLIC_FIRST_CORRECTION_FORCED_CONSTRAINT_REPLAY'
assert json.loads((F/'NEGATIVE-DELETE-CHILD-KEY.json').read_text())['status']=='PASS_DELETE_UNUSED_CHILD_REJECTED_ENTIRE_TRANSACTION_ROLLBACK'
out=F/'SEALED-v3-COMPLETE-LIFECYCLE.json';assert not out.exists();doc=prior['command']['document_id'];source=prior['source'];r=dict(status='INTENT_V2_COMPLETE_LIFECYCLE',database=c.manifest['database'],before=c.image(),steps=[],current=None,beta_touched=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
def run(name,sql,*,reject=None):
 entry=dict(name=name,status='INTENT_NOT_RETRIED',sql=sql);r['steps'].append(entry);r['current']=name;save();m=c.manifest;role='lajur_pilot_a'
 conn='host=lajur-fixture68.railway.internal hostaddr=127.0.0.1 dbname='+m['database']+' user='+role+' sslmode=verify-full sslrootcert=/tmp/lajur-native68/public-ca.pem connect_timeout=3'
 q=subprocess.run(DOCKER+['exec','-i','-e','PGPASSWORD',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',conn],input=sql,text=True,env=dict(os.environ,PGPASSWORD=c._auth['db_passwords'][role]),capture_output=True,timeout=25)
 entry.update(exit=q.returncode,stdout=q.stdout,stderr=q.stderr,after=c.image());save()
 if reject:assert q.returncode!=0 and reject in q.stderr,q.stderr;entry['status']='REJECTED';r['current']=None;save();return None
 assert q.returncode==0,q.stderr;ack=json.loads(q.stdout);entry.update(status='COMMIT_ACK_OBSERVED',ack=ack);r['current']=None;save();return ack
try:
 detail=c.read('detail',id=doc);assert detail['summary']['revision']==2
 hist=c.read('history',id=doc);leaf=hist['items'][0]['journal_ids'][1];wrong_id=str(uuid.uuid4());wrong_key=str(uuid.uuid4());invoice=source['source']['document_id']
 before=c.image();sql="WITH snap AS(SELECT lajur.snapshot_hapus_pembayaran_pembelian("+','.join([literal(wrong_id)+'::uuid',literal(invoice)+'::uuid',literal(leaf)+'::uuid',literal('Old tab must not bypass correction')])+")s)SELECT to_jsonb(lajur.simpan_hapus_pembayaran_pembelian("+','.join([literal(wrong_id)+'::uuid',literal(invoice)+'::uuid',literal(leaf)+'::uuid',literal(wrong_key)+'::uuid',"encode(sha256(convert_to(s::text,'UTF8')),'hex')",literal('Old tab must not bypass correction')])+"))FROM snap;"
 run('legacy_delete_after_correction',sql,reject='Pembayaran ini mempunyai riwayat koreksi');assert c.image()==before
 def command(revision,amount,cash,action='update'):
  p=copy.deepcopy(prior['command']);p.update(request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),revision=revision,action=action,reason='Koreksi lanjutan tersimpan',fingerprint=None)
  if action=='delete':p['input']=None
  else:p['input'].update(amount_minor=str(amount),cash_account=cash);p['input']['allocations'][0]['amount_minor']=str(amount)
  return p
 p=command(2,250000,'1120');preview=c.correction('preview',p);r['second_preview']=preview;save();assert preview['cash_change_minor']=='0'and {x['account']['value']:x['change_minor']for x in preview['cash_effects']}=={'1110':'250000','1120':'-250000'}
 assert preview['invoice_effects'][0]['before_minor']==preview['invoice_effects'][0]['after_minor'];p['fingerprint']=preview['fingerprint'];r['second_command']=p;save()
 ack=run('second_correction','BEGIN;SELECT lajur.simpan_uang_pemasok71('+literal(json.dumps(p))+'::jsonb);SET CONSTRAINTS ALL IMMEDIATE;COMMIT;');assert ack['revision']==3
 after_second=c.image();assert after_second['journals']==before['journals']+2 and after_second['stock']==before['stock'];r['after_second']=after_second;save()
 p=command(3,0,'',action='delete');preview=c.correction('preview',p);r['delete_preview']=preview;save();assert preview['invoice_effects'][0]['after_minor']==str(int(source['remaining_minor'])-100000)
 p['fingerprint']=preview['fingerprint'];r['delete_command']=p;save();ack=run('delete_leaf','BEGIN;SELECT lajur.simpan_uang_pemasok71('+literal(json.dumps(p))+'::jsonb);SET CONSTRAINTS ALL IMMEDIATE;COMMIT;');assert ack['revision']==4
 final=c.image();r['final']=final;r['detail']=c.read('detail',id=doc);r['history']=c.read('history',id=doc);save()
 assert final['journals']==r['before']['journals']+3 and final['stock']==r['before']['stock'];assert r['detail']['summary']['status']=='deleted'and not any(v['allowed']for v in r['detail']['actions'].values())
 assert r['history']['pagination']['total']==4 and sum(len(x['journal_ids'])for x in r['history']['items'])==6
 for label,body in [('delete_replay',p),('first_update_replay_after_delete',prior['command'])]:
  ack=c.correction('apply',body);r[label]=ack;save();assert ack['replayed']and c.image()==final
 journal_ids=[j for h in r['history']['items']for j in h['journal_ids']];numbers=c.sql("SELECT coalesce(jsonb_agg(jsonb_build_object('journal',jurnal_id,'number',nomor,'event',peristiwa_id,'leg',kaki,'original',asal_jurnal)),'[]')FROM lajur.nomor_jurnal37 WHERE jurnal_id=ANY(ARRAY["+','.join(literal(j)+'::uuid'for j in journal_ids)+"]);");r['numbers']=numbers;save();assert len(numbers)==6 and len({x['number']for x in numbers})==6 and all(x['number'].startswith('LJ-BPB-')for x in numbers)
 for h in r['history']['items']:
  if h['revision']in[2,3]:assert {x['event']for x in numbers if x['journal']in h['journal_ids']}=={h['event_id']}
 r.update(status='PASS_TWO_CORRECTIONS_DELETE_REPLAY_NUMBER_LINEAGE_AND_LEGACY_HOLD',current=None);save();print(json.dumps(dict(status=r['status'],history_count=4,journals_in_history=6,stock_unchanged=True)))
except BaseException as e:r.update(status='STOP_RECONCILE_V2_LIFECYCLE',error=str(e),after_error=c.image());save();raise
