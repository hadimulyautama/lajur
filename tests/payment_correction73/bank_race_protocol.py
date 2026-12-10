"""Independent bank/correction race QA on the explicitly disposable v2 only.
No implementation/schema/GRANT changes. All mutations use existing public
human facades; credentials stay in process environment and never in evidence.
"""
import copy,hashlib,json,os,subprocess,time,uuid
from pathlib import Path
from client import Client,ROOT,DOCKER,literal

c=Client();assert c.manifest['database']=='uji_lajur_payment73_12cb15cf_v2'
F=ROOT/'docs/qa/payment_correction73';out=F/'BANK-RACE-PROTOCOL.json';assert not out.exists(),'Reconcile prior QA receipt; never rerun uncertain financial writes'
first=json.loads((F/'PROTOTYPE-v2-FIRST-LIFECYCLE.json').read_text());complete=json.loads((F/'PROTOTYPE-v2-COMPLETE-LIFECYCLE.json').read_text())
assert complete['status']=='PASS_TWO_CORRECTIONS_DELETE_REPLAY_NUMBER_LINEAGE_AND_LEGACY_HOLD'
B=first['seed_ids']['b'];d=c.read('detail',id=B);assert d['summary']['revision']==1 and d['input']['amount_minor']=='100000'and d['input']['cash_account']=='1120'
role='lajur_pilot_a';m=c.manifest;tag=uuid.uuid4().hex[:8];opened=[]
r=dict(status='INTENT_BANK_RACE_PROTOCOL',database=m['database'],source_module=m['module'],payment_b=B,scope='public facade SQL, genuine principal, verify-full TLS, synthetic only',beta_touched=False,full_ci=False,steps=[],current=None,overlaps=[])

def save():out.write_text(json.dumps(r,indent=2,ensure_ascii=False)+'\n')
def revision():return c.sql("SELECT to_jsonb(coalesce((SELECT revisi FROM lajur.kas_bank_revisi WHERE akun='1120'),0));")
def bank_state():return c.sql("SELECT jsonb_build_object('revision',coalesce((SELECT revisi FROM lajur.kas_bank_revisi WHERE akun='1120'),0),'bank_rows',(SELECT count(*)FROM lajur.kas_bank_baris_bank WHERE akun='1120'),'matches',(SELECT count(*)FROM lajur.kas_bank_cocok WHERE akun='1120'),'active_matches',(SELECT count(*)FROM lajur.kas_bank_cocok z WHERE z.akun='1120'AND NOT EXISTS(SELECT FROM lajur.kas_bank_peristiwa e WHERE(e.perusahaan_id,e.cocok_id,e.aksi)=(z.perusahaan_id,z.id,'batal'))),'active_allocations_minor',(SELECT coalesce(sum(x.jumlah_minor),0)::text FROM lajur.kas_bank_alokasi x WHERE x.akun='1120'AND NOT EXISTS(SELECT FROM lajur.kas_bank_peristiwa e WHERE(e.perusahaan_id,e.cocok_id,e.aksi)=(x.perusahaan_id,x.cocok_id,'batal'))));")
def financial():
 x=c.image();x['cash_ap']=c.sql("SELECT coalesce(jsonb_object_agg(z.akun,z.saldo::text),'{}')FROM(SELECT akun,sum(debit::numeric-kredit::numeric)saldo FROM lajur.baris_jurnal WHERE akun IN('1110','1120','1130','2100')GROUP BY akun)z;")
 x['original_b']=c.sql("SELECT to_jsonb(p)FROM lajur.pembayaran_pembelian p WHERE p.id="+literal(B)+"::uuid;")
 return x

def public(fn,key,version,body):
 assert fn in('kas_bank_manual7','kas_bank_cocok7','kas_bank_batal7')
 return 'SELECT lajur.'+fn+'('+literal(key)+'::uuid,'+str(version)+','+literal(json.dumps(body))+'::jsonb);'
def correct(body):return 'SELECT lajur.simpan_uang_pemasok71('+literal(json.dumps(body))+'::jsonb);'
def make_correction():
 body=dict(company_id=c.identity['company'],request_id=str(uuid.uuid4()),event_id=str(uuid.uuid4()),document_id=B,revision=1,kind='single_payment',action='update',reason='QA race bank dan koreksi pembayaran',fingerprint=None,input=copy.deepcopy(d['input']))
 body['input'].update(amount_minor='90000',reference='QA73 koreksi bank sinkron');body['input']['allocations'][0]['amount_minor']='90000'
 preview=c.correction('preview',body);body['fingerprint']=preview['fingerprint'];return body,preview

def start(name,sql,hold=False):
 app='qa73_'+tag+'_'+name
 stdout=F/('BANK-'+tag+'-'+name+'.stdout');stderr=F/('BANK-'+tag+'-'+name+'.stderr');assert not stdout.exists()and not stderr.exists()
 entry=dict(name=name,application_name=app,sql=sql,sql_sha256=hashlib.sha256(sql.encode()).hexdigest(),status='INTENT_NOT_RETRIED',hold_transaction=hold,started_monotonic=time.monotonic(),stdout_path=str(stdout),stderr_path=str(stderr))
 r['steps'].append(entry);r['current']=name;save()
 conn='host=lajur-fixture68.railway.internal hostaddr=127.0.0.1 dbname='+m['database']+' user='+role+' sslmode=verify-full sslrootcert=/tmp/lajur-native68/public-ca.pem connect_timeout=3 application_name='+app
 so=stdout.open('xb');se=stderr.open('xb')
 p=subprocess.Popen(DOCKER+['exec','-i','-e','PGPASSWORD',m['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-v','VERBOSITY=verbose','-d',conn],stdin=subprocess.PIPE,stdout=so,stderr=se,text=True,env=dict(os.environ,PGPASSWORD=c._auth['db_passwords'][role]))
 h=dict(p=p,entry=entry,stdout=stdout,stderr=stderr,so=so,se=se,hold=hold);opened.append(h);entry['supervisor_pid']=p.pid;save()
 full='BEGIN;\n'+sql+'\n'+(''if hold else'SET CONSTRAINTS ALL IMMEDIATE;COMMIT;\n')
 p.stdin.write(full);p.stdin.flush()
 if not hold:p.stdin.close()
 return h

def activity(names):
 return c.sql("SELECT coalesce(jsonb_agg(jsonb_build_object('pid',pid,'application_name',application_name,'state',state,'wait_event_type',wait_event_type,'wait_event',wait_event,'blockers',pg_blocking_pids(pid),'xact_start',xact_start,'query_start',query_start)),'[]')FROM pg_stat_activity WHERE datname=current_database()AND application_name=ANY(ARRAY["+','.join(literal(x)for x in names)+"]);")
def wait_idle(h):
 end=time.monotonic()+12
 while time.monotonic()<end:
  values=activity([h['entry']['application_name']]);h['entry']['activity_before_release']=values;save()
  if any(v['state']=='idle in transaction'for v in values):
   # Persist any observable ACK before we reason about the financial result.
   h['entry']['uncommitted_stdout']=h['stdout'].read_text();h['entry']['status']='ACK_OR_STATE_OBSERVED_UNCOMMITTED';save();return values[0]
  if h['p'].poll()is not None:finish(h);raise RuntimeError('Winner exited before uncommitted hold')
  time.sleep(.03)
 raise RuntimeError('No observable idle-in-transaction hold')
def wait_blocked(winner,loser):
 end=time.monotonic()+12
 while time.monotonic()<end:
  values=activity([winner['entry']['application_name'],loser['entry']['application_name']]);r['last_activity']=values;save();by={v['application_name']:v for v in values}
  w=by.get(winner['entry']['application_name']);l=by.get(loser['entry']['application_name'])
  if w and l and l['wait_event_type']=='Lock'and w['pid']in l['blockers']:
   locks=c.sql("SELECT coalesce(jsonb_agg(jsonb_build_object('pid',pid,'locktype',locktype,'mode',mode,'granted',granted,'classid',classid::text,'objid',objid::text,'objsubid',objsubid)),'[]')FROM pg_locks WHERE pid IN("+str(w['pid'])+','+str(l['pid'])+")AND locktype='advisory';")
   event=dict(winner=winner['entry']['name'],loser=loser['entry']['name'],observed_monotonic=time.monotonic(),activity=values,advisory_locks=locks);r['overlaps'].append(event);save();return event
  if loser['p'].poll()is not None:finish(loser);raise RuntimeError('Loser exited without measured blocking')
  time.sleep(.03)
 raise RuntimeError('No observed race lock wait')
def release(h):
 assert h['hold']and h['p'].poll()is None
 h['entry']['released_monotonic']=time.monotonic();h['entry']['release_sql']='SET CONSTRAINTS ALL IMMEDIATE;COMMIT;';save()
 h['p'].stdin.write('SET CONSTRAINTS ALL IMMEDIATE;COMMIT;\n');h['p'].stdin.flush();h['p'].stdin.close();h['hold']=False

def finish(h):
 code=h['p'].wait(timeout=20);h['so'].close();h['se'].close();e=h['entry'];text=h['stdout'].read_text();err=h['stderr'].read_text();parsed=[]
 for line in text.splitlines():
  if line.startswith('{'):parsed.append(json.loads(line))
 e.update(exit=code,stdout=text,stderr=err,acks=parsed,finished_monotonic=time.monotonic(),status='RETURN_CAPTURED_NOT_YET_ASSERTED');save();return e

def run(name,sql,reject=None):
 h=start(name,sql);e=finish(h)
 if reject:assert e['exit']!=0 and reject in e['stderr'],e['stderr'];e['status']='EXPECTED_REJECTION';save();return None
 assert e['exit']==0 and len(e['acks'])==1,e;e['status']='COMMIT_ACK_OBSERVED';save();return e['acks'][0]

try:
 r['baseline_financial']=financial();r['baseline_bank']=bank_state();r['baseline_detail']=d
 r['database_function_pins']=c.sql("SELECT jsonb_object_agg(p.proname,encode(sha256(convert_to(p.prosrc,'UTF8')),'hex'))FROM pg_proc p WHERE p.oid IN('lajur.kas_bank_cocok7(uuid,integer,jsonb)'::regprocedure,'lajur._simpan_koreksi73(jsonb)'::regprocedure,'lajur._validasi_kaki_koreksi73(uuid,uuid,uuid,uuid,date,text,bigint,text,uuid)'::regprocedure);");save()
 manual=dict(akun='1120',tanggal=d['input']['date'],jumlah_minor=-100000,referensi='QA73-BANK-RACE-'+tag,deskripsi='Bukti sintetis untuk QA race pembayaran',konfirmasi_sumber='rekening_koran_bank')
 bank=run('manual_statement',public('kas_bank_manual7',str(uuid.uuid4()),revision(),manual));r['bank_statement']=bank;save();assert financial()==r['baseline_financial']
 bank_id=bank['id'];ord_b=c.sql("SELECT to_jsonb(urutan)FROM lajur.baris_jurnal WHERE jurnal_id="+literal(B)+"::uuid AND akun='1120'AND kredit>0;")
 def match_body(journal,ordinal,amount):return dict(akun='1120',alokasi=[dict(baris_bank=bank_id,jurnal=journal,urutan=ordinal,jumlah_minor=amount)],catatan='QA race bank73')
 body1,preview1=make_correction();r.update(correction_match_wins=body1,preview_match_wins=preview1);save()
 matcher=start('match_wins',public('kas_bank_cocok7',str(uuid.uuid4()),revision(),match_body(B,ord_b,100000)),hold=True);wait_idle(matcher)
 loser=start('correction_waits',correct(body1));wait_blocked(matcher,loser);release(matcher);mw=finish(matcher);cl=finish(loser)
 assert mw['exit']==0 and len(mw['acks'])==1,mw
 assert cl['exit']!=0 and 'P0003'in cl['stderr']and 'sudah dicocokkan'in cl['stderr'],cl
 mw['status']='COMMIT_ACK_OBSERVED';cl['status']='EXPECTED_MATCHED_PAYMENT_REJECTION';r['match_wins_ack']=mw['acks'][0];save()
 assert financial()==r['baseline_financial'];r['after_match_wins']=dict(bank=bank_state(),detail=c.read('detail',id=B));save()
 assert not r['after_match_wins']['detail']['actions']['update']['allowed']and'sudah dicocokkan'in r['after_match_wins']['detail']['actions']['update']['reason']
 run('preview_matched_rejected','SELECT lajur.pratinjau_uang_pemasok71('+literal(json.dumps(body1))+'::jsonb);',reject='sudah dicocokkan')
 cancelled=run('cancel_first_matching',public('kas_bank_batal7',str(uuid.uuid4()),revision(),dict(akun='1120',cocok_id=mw['acks'][0]['id'],alasan='Selesai QA urutan matching menang')));r['cancel_first_ack']=cancelled;save();assert bank_state()['active_matches']==r['baseline_bank']['active_matches']
 body2,preview2=make_correction();r.update(correction_wins=body2,preview_correction_wins=preview2);save()
 cv=start('correction_wins',correct(body2),hold=True);wait_idle(cv)
 stale=start('stale_match_waits',public('kas_bank_cocok7',str(uuid.uuid4()),revision(),match_body(B,ord_b,100000)));wait_blocked(cv,stale);release(cv);cw=finish(cv);sm=finish(stale)
 assert cw['exit']==0 and len(cw['acks'])==1,cw
 assert sm['exit']!=0 and 'P0003'in sm['stderr']and 'sumber sudah dikoreksi'in sm['stderr'],sm
 cw['status']='COMMIT_ACK_OBSERVED';sm['status']='EXPECTED_STALE_SOURCE_REJECTION';r['correction_wins_ack']=cw['acks'][0];r['after_correction_wins']=dict(bank=bank_state(),financial=financial(),detail=c.read('detail',id=B),history=c.read('history',id=B));save()
 after=r['after_correction_wins'];assert after['financial']['journals']==r['baseline_financial']['journals']+2 and after['financial']['stock']==r['baseline_financial']['stock']and after['financial']['original_b']==r['baseline_financial']['original_b'];assert after['bank']['active_matches']==r['baseline_bank']['active_matches']and after['bank']['matches']==r['baseline_bank']['matches']+1
 assert int(after['financial']['cash_ap']['1120'])-int(r['baseline_financial']['cash_ap']['1120'])==10000
 assert int(after['financial']['cash_ap']['2100'])-int(r['baseline_financial']['cash_ap']['2100'])==-10000
 assert after['detail']['summary']['revision']==2 and after['detail']['input']['amount_minor']=='90000'
 replacement=after['history']['items'][0]['journal_ids'][1];r['replacement']=replacement;save()
 ord_new=c.sql("SELECT to_jsonb(urutan)FROM lajur.baris_jurnal WHERE jurnal_id="+literal(replacement)+"::uuid AND akun='1120'AND kredit>0;")
 valid=run('match_active_replacement',public('kas_bank_cocok7',str(uuid.uuid4()),revision(),match_body(replacement,ord_new,90000)));r['replacement_match_ack']=valid;save();assert bank_state()['active_allocations_minor']=='90000'
 run('cancel_replacement_matching',public('kas_bank_batal7',str(uuid.uuid4()),revision(),dict(akun='1120',cocok_id=valid['id'],alasan='Selesai QA pengganti; kembalikan fixture tanpa pencocokan aktif')))
 r['after_cleanup_bank']=bank_state();save();assert r['after_cleanup_bank']['active_matches']==r['baseline_bank']['active_matches']and r['after_cleanup_bank']['active_allocations_minor']==r['baseline_bank']['active_allocations_minor']
 bad_id=str(uuid.uuid4());bad_key=str(uuid.uuid4());invoice=d['input']['allocations'][0]['source']['document_id'];args=[literal(bad_id)+'::uuid',literal(invoice)+'::uuid',literal(replacement)+'::uuid',literal('Old delete must not bypass correction')]
 old="WITH snap AS(SELECT lajur.snapshot_hapus_pembayaran_pembelian("+','.join(args)+")s)SELECT to_jsonb(lajur.simpan_hapus_pembayaran_pembelian("+','.join([args[0],args[1],args[2],literal(bad_key)+'::uuid',"encode(sha256(convert_to(s::text,'UTF8')),'hex')",args[3]])+"))FROM snap;"
 before_old=financial();run('legacy_delete_owned_replacement',old,reject='mempunyai riwayat koreksi');assert financial()==before_old
 r['final_financial']=financial();r['final_detail']=c.read('detail',id=B);r['final_history']=c.read('history',id=B)
 r['final_function_pins']=c.sql("SELECT jsonb_object_agg(p.proname,encode(sha256(convert_to(p.prosrc,'UTF8')),'hex'))FROM pg_proc p WHERE p.oid IN('lajur.kas_bank_cocok7(uuid,integer,jsonb)'::regprocedure,'lajur._simpan_koreksi73(jsonb)'::regprocedure,'lajur._validasi_kaki_koreksi73(uuid,uuid,uuid,uuid,date,text,bigint,text,uuid)'::regprocedure);");save();assert r['final_function_pins']==r['database_function_pins']
 for pair in r['overlaps']:
  winner=next(x for x in r['steps']if x['name']==pair['winner']);loser=next(x for x in r['steps']if x['name']==pair['loser']);assert winner['started_monotonic']<loser['started_monotonic']<winner['released_monotonic']<loser['finished_monotonic']
 r.update(status='PASS_BOTH_BANK_CORRECTION_RACES_ACTIVE_REPLACEMENT_AND_LEGACY_HOLD',current=None,cleanup='No active QA matching; bank statement retained as synthetic audit evidence',limits=['Public SQL facade QA, not HTTP/browser or Beta','Prototype c2ab66 on source72 clone; final installer/schema73 not certified here']);save();print(json.dumps(dict(status=r['status'],measured_lock_overlaps=len(r['overlaps']),final_payment_minor='90000',journals_added=2,stock_unchanged=True,active_qa_matches=0)))
except BaseException as e:
 r.update(status='STOP_RECONCILE_BANK_RACE_PROTOCOL',error=str(e));save()
 for h in opened:
  if h['p'].poll()is None:
   try:
    if h['hold']and h['p'].stdin and not h['p'].stdin.closed:h['p'].stdin.write('ROLLBACK;\n');h['p'].stdin.flush();h['p'].stdin.close()
    h['p'].wait(timeout=12)
   except BaseException:pass
   try:finish(h)
   except BaseException:pass
 try:r['observed_after_stop']=dict(bank=bank_state(),financial=financial(),detail=c.read('detail',id=B));save()
 except BaseException as read_error:r['reconcile_read_error']=str(read_error);save()
 raise
