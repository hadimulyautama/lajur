"""Schema-only transaction rollback; not app/financial or authorization QA."""
from pathlib import Path
import json,subprocess,hashlib,argparse,re
R=Path(__file__).resolve().parents[2];Q=R/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-replay1.json').read_text());assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74';parser=argparse.ArgumentParser();parser.add_argument('--attempt',default='1');args=parser.parse_args();assert re.fullmatch('[0-9]{1,3}',args.attempt);tag=''if args.attempt=='1'else'-v'+args.attempt;out=Q/('REPLAY74-SCHEMA-REHEARSAL'+tag+'.json');assert not out.exists();d=['/usr/local/bin/docker','--context','desktop-linux'];cid=m['container'];meta=json.loads(subprocess.check_output(d+['inspect',cid]))[0];assert meta['Config']['Labels']['lajur.owner']=='root'and meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
files=[R/'backend/migrations/0074_financial_replay_core.sql',R/'backend/migrations/0074_financial_replay_bridge.sql'];pins={str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest()for p in files}
proof=dict(status='INTENT_SCHEMA_ONLY_ROLLBACK',container=cid,pins=pins,full_ci=False,applied_to_beta=False,limits=['Privileged disposable-schema unit test, not app authentication or posting proof','Financial replay/concurrency/metadata successor/readiness remain pending'])
def save():out.write_text(json.dumps(proof,indent=2)+'\n')
def query(sql):
 p=subprocess.run(d+['exec','-i','-u','postgres',cid,'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=sql,capture_output=True,text=True,timeout=30);return p
snapshot="""SELECT jsonb_build_object('registry',lajur.registri_koreksi_pembayaran73(),'helper_absent',to_regprocedure('lajur._replay_pelunasan74(text,uuid,uuid,uuid,jsonb,text)')IS NULL,'journal_count',(SELECT count(*)FROM lajur.jurnal),'journal_lines_sha',(SELECT encode(sha256(convert_to(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text,'UTF8')),'hex')FROM lajur.baris_jurnal x),'payments_sha',(SELECT encode(sha256(convert_to(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text,'UTF8')),'hex')FROM lajur.pembayaran_pembelian x),'writers',(SELECT jsonb_object_agg(p.oid::regprocedure::text,encode(sha256(convert_to(prosrc,'UTF8')),'hex'))FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname IN('bayar_item_biaya','balik_pembayaran_item_biaya','_simpan_pembayaran27','koreksi_penerimaan_jasa','terima_faktur_jasa','simpan_penerimaan47')));"""
save();p=query('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert p.returncode==0,p.stderr;proof['before']=json.loads(p.stdout);assert proof['before']['helper_absent'];save()
tests="""
SET LOCAL ROLE postgres;
DO $tests$
DECLARE t uuid;a uuid;k uuid:=gen_random_uuid();kind text;phase text;expected jsonb;v uuid;p record;matches integer:=0;empty_checks integer:=0;bad_checks integer:=0;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.pembayaran_pembelian LIMIT 1;
 FOREACH kind IN ARRAY ARRAY['expense_pay','expense_reverse','purchase_payment','service_receive','service_correct','sales_receive']LOOP
  expected:=CASE kind WHEN 'expense_pay'THEN jsonb_build_array('bayar',gen_random_uuid(),1,a,'{}'::jsonb)
   WHEN 'expense_reverse'THEN jsonb_build_array('balik',gen_random_uuid(),gen_random_uuid(),a,'{}'::jsonb)
   WHEN 'purchase_payment'THEN jsonb_build_array(a,'{}'::jsonb)
   WHEN 'service_receive'THEN jsonb_build_array(gen_random_uuid(),a,'terima','[]'::jsonb)
   WHEN 'service_correct'THEN jsonb_build_array(a,'{}'::jsonb)
   WHEN 'sales_receive'THEN jsonb_build_array(gen_random_uuid(),'penerimaan','{}'::jsonb,a,session_user::name,10::oid)END;
  FOREACH phase IN ARRAY ARRAY['before_lock','after_lock']LOOP
   v:=lajur._replay_pelunasan74(kind,t,a,k,expected,phase);IF v IS NOT NULL THEN RAISE EXCEPTION 'Unknown request leaked a result';END IF;empty_checks:=empty_checks+1;
  END LOOP;
 END LOOP;
 FOR p IN SELECT * FROM lajur.pembayaran_pembelian LOOP
  v:=lajur._replay_pelunasan74('purchase_payment',p.perusahaan_id,p.pengguna_id,p.permintaan_id,jsonb_build_array(p.pengguna_id,p.payload),'before_lock');
  IF v IS DISTINCT FROM p.id THEN RAISE EXCEPTION 'Known receipt mismatch';END IF;matches:=matches+1;
  BEGIN PERFORM lajur._replay_pelunasan74('purchase_payment',p.perusahaan_id,p.pengguna_id,p.permintaan_id,jsonb_build_array(p.pengguna_id,p.payload||jsonb_build_object('tamper',true)),'after_lock');RAISE EXCEPTION 'Payload collision accepted';EXCEPTION WHEN SQLSTATE 'P0003'T HEN NULL;END;
  IF lajur._replay_pelunasan74('purchase_payment',gen_random_uuid(),p.pengguna_id,p.permintaan_id,jsonb_build_array(p.pengguna_id,p.payload),'before_lock')IS NOT NULL THEN RAISE EXCEPTION 'Cross-tenant receipt leaked';END IF;
 END LOOP;
 BEGIN PERFORM lajur._replay_pelunasan74('unknown',t,a,k,jsonb_build_array(a,'{}'::jsonb),'before_lock');RAISE EXCEPTION 'Kind accepted';EXCEPTION WHEN SQLSTATE '22023'T HEN bad_checks:=bad_checks+1;END;
 BEGIN PERFORM lajur._replay_pelunasan74('purchase_payment',t,a,k,jsonb_build_array(a,'{}'::jsonb),'unknown');RAISE EXCEPTION 'Phase accepted';EXCEPTION WHEN SQLSTATE '22023'T HEN bad_checks:=bad_checks+1;END;
 BEGIN PERFORM lajur._replay_pelunasan74('purchase_payment',t,a,k,'[]'::jsonb,'before_lock');RAISE EXCEPTION 'Arity accepted';EXCEPTION WHEN SQLSTATE '22023'T HEN bad_checks:=bad_checks+1;END;
 BEGIN PERFORM lajur._replay_pelunasan74('purchase_payment',t,a,k,jsonb_build_array(gen_random_uuid(),'{}'::jsonb),'before_lock');RAISE EXCEPTION 'Actor accepted';EXCEPTION WHEN SQLSTATE '22023'T HEN bad_checks:=bad_checks+1;END;
 IF matches<>4 OR empty_checks<>12 OR bad_checks<>4 THEN RAISE EXCEPTION 'Unexpected fixture/test count';END IF;
END $tests$;
SELECT jsonb_build_object('status','PASS_SCHEMA_ONLY_HELPER_AND_SIX_WRITER_BRIDGE','new_helper_private',NOT EXISTS(SELECT FROM pg_roles r WHERE r.rolcanlogin AND NOT r.rolsuper AND has_function_privilege(r.oid,'lajur._replay_pelunasan74(text,uuid,uuid,uuid,jsonb,text)','EXECUTE')),'helper_volatile',(SELECT provolatile='v'FROM pg_proc WHERE oid='lajur._replay_pelunasan74(text,uuid,uuid,uuid,jsonb,text)'::regprocedure),'service_reader_config',(SELECT proconfig FROM pg_proc WHERE oid='lajur.terima_faktur_jasa(uuid,uuid,date,text,bigint)'::regprocedure),'coverage',jsonb_build_object('missing_source_phase_probes',12,'existing_purchase_replays',4,'purchase_payload_collisions',4,'purchase_cross_tenant_missing',4,'shape_rejections',4));
""".replace('T HEN','THEN')
sql='BEGIN;\n'+''.join(p.read_text()+'\n'for p in files)+tests+'\nROLLBACK;\n';p=query(sql);(Q/('REPLAY74-SCHEMA-stdout'+tag+'.log')).write_text(p.stdout);(Q/('REPLAY74-SCHEMA-stderr'+tag+'.log')).write_text(p.stderr);proof.update(exit=p.returncode,stdout_sha256=hashlib.sha256(p.stdout.encode()).hexdigest(),stderr_sha256=hashlib.sha256(p.stderr.encode()).hexdigest());save()
after=query('BEGIN READ ONLY;'+snapshot+'ROLLBACK;');assert after.returncode==0,after.stderr;proof['after']=json.loads(after.stdout);proof['rollback_unchanged']=proof['before']==proof['after'];save();assert proof['rollback_unchanged']
if p.returncode:proof['status']='FAIL_SCHEMA_PROTOTYPE_ROLLED_BACK';save();print(p.stderr[-1800:]);raise SystemExit(p.returncode)
proof.update(status='PASS_SCHEMA_ONLY_AND_ROLLBACK_NO_FINANCIAL_WRITES',result=json.loads(p.stdout));save();print(json.dumps({k:v for k,v in proof.items()if k not in ['before','after']}))
