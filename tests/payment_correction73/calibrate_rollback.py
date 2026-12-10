"""Privileged metadata compile on exact synthetic72, always ROLLBACK.
This does not pretend owner metadata checks are genuine-user business QA.
The final sealed fixture must still pass real A/B startup and lifecycle tests.
"""
import hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OLD=ROOT.parent/'lajur-pemasok-lot-des9'
sys.path[:0]=[str(ROOT/'rebuild/tools'),str(ROOT/'rebuild')]
from app import lot_startup72 as before,payment_correction_startup73 as after
import payment_correction73_source as source
from biaya69_bundle import bind
sys.path.insert(0,str(OLD/'tests/supplier_money71'));from lot72_client import Client as SourceClient
from native_client import DOCKER,literal
c=SourceClient();assert c.manifest['module']==[before.VERSION,before.MIGRATION_SHA]
mode=sys.argv[1:];assert mode in [[],['--sealed']]
if mode:raw,module,_,rows=source.assembled();sha=module[1]
else:raw,sha,_,rows=source.probe_source();module=[source.VERSION,sha]
out=ROOT/'docs/qa/payment_correction73'/('CATALOGUE-SEALED-'if mode else'CATALOGUE-PROBE-');out=out.with_name(out.name+sha[:12]+'.json');out.parent.mkdir(parents=True,exist_ok=True);assert not out.exists()
checks=list(before.catalogue_checks());base_queries=[('prior_'+str(i),bind(q,p))for i,(q,p,e)in enumerate(checks)]
observed_before=c.metadata_batch(base_queries)
for i,(q,p,e)in enumerate(checks):assert type(observed_before['prior_'+str(i)])is type(e)and observed_before['prior_'+str(i)]==e,'Exact baseline check '+str(i)
def image():return c.sql("SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'lines',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'module73',to_regprocedure('lajur.registri_koreksi_pembayaran73()')IS NOT NULL);")
r=dict(status='INTENT_OWNER_CATALOGUE_ROLLBACK_ONLY',module=module,database=c.manifest['database'],before=image(),source_sha256=sha,prior_checks_before={hashlib.sha256(q.encode()).hexdigest():e for q,p,e in checks},beta_touched=False,financial_writes=False)
def save():out.write_text(json.dumps(r,indent=2)+'\n')
save();queries=base_queries+[('shared72',"SELECT lajur._pin_bersama_lot72()"),('catalogue73',after.CATALOG),('registry73',after.REGISTRY),('registry72',before.REGISTRY),('tables',"SELECT count(*)FROM pg_tables WHERE schemaname='lajur'"),('private_apply_acl',"SELECT has_function_privilege('lajur_pilot_a','lajur.simpan_koreksi_pembayaran73(jsonb)','EXECUTE')"),('public71_acl',"SELECT has_function_privilege('lajur_pilot_a','lajur.simpan_uang_pemasok71(jsonb)','EXECUTE')")]
sql='BEGIN;\n'+raw+'\nINSERT INTO lajur.migrasi_modul VALUES('+literal(module[0])+','+literal(module[1])+');\n'+''.join("SELECT jsonb_build_object('key',"+literal(k)+",'value',("+q.strip().removesuffix(';')+"));\n"for k,q in queries)+'ROLLBACK;\n'
queries += [('source72_'+name,"SELECT lajur._pin_sumber_lot72("+literal(name)+")")for name in source.prior.MODULES]
sql='BEGIN;\n'+raw+'\nINSERT INTO lajur.migrasi_modul VALUES('+literal(module[0])+','+literal(module[1])+');\n'+''.join("SELECT jsonb_build_object('key',"+literal(k)+",'value',("+q.strip().removesuffix(';')+"));\n"for k,q in queries)+'ROLLBACK;\n'
q=subprocess.run(DOCKER+['exec','-i','-u','postgres',c.manifest['container'],'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',c.manifest['database']],input=sql,text=True,capture_output=True,timeout=60)
r.update(exit=q.returncode,stderr=q.stderr,after=image(),observed=[json.loads(x)for x in q.stdout.splitlines()if x.startswith('{')]);save();assert q.returncode==0,q.stderr;assert r['before']==r['after'];assert len(r['observed'])==len(queries)
values={x['key']:x['value']for x in r['observed']};assert values['registry73']==sha and values['registry72']==before.MIGRATION_SHA and values['tables']==213 and not values['private_apply_acl']and values['public71_acl']
expected_pins=json.loads(source.prior.PIN_PATH.read_text())['pins']
for name in source.prior.MODULES:assert values['source72_'+name]==expected_pins[name],name
changes={}
for i,(sql,p,expected)in enumerate(checks):
 got=values['prior_'+str(i)]
 if got!=expected:assert isinstance(got,str)and len(got)==64 and isinstance(expected,str)and len(expected)==64;changes[hashlib.sha256(sql.encode()).hexdigest()]=dict(before=expected,after=got)
r.update(status='PASS_OWNER_NATIVE_CATALOGUE_ROLLBACK73',values=values,prior_changes=changes,limits=['Owner metadata compile; not A/B application or browser QA','No financial write/commit; source72 facts identical']);save()
if not mode:
 pin=source.PIN_PATH;assert not pin.exists();pin.write_text(json.dumps(dict(status='PASS_REVIEWED_ROLLBACK_CATALOGUE73',source_input_sha256=sha,shared72_after=values['shared72'],receipt=str(out.relative_to(ROOT)),review_scope='Root exact72 metadata compile and rollback; actual A/B check remains mandatory'),indent=2)+'\n')
else:
 # Pin app startup only from the sealed-source metadata compile, not runtime data.
 p=ROOT/'rebuild/app/payment_correction_startup73.py';text=p.read_text()
 old_pins={name:getattr(after,name)for name in('MIGRATION_SHA','EXPECTED','SYSTEM_AFTER','PRIOR_BEFORE','PRIOR_AFTER')}
 history=out.with_name('STARTUP-PINS-HISTORY-'+old_pins['MIGRATION_SHA'][:12]+'.json')
 assert not history.exists();history.write_text(json.dumps(old_pins,indent=2)+'\n')
 import re
 def replace_pin(name,value):
  global text
  text,n=re.subn('^'+name+'=.*$',lambda m:name+'='+repr(value),text,count=1,flags=re.M)
  assert n==1,'Missing unique source pin '+name
 replace_pin('MIGRATION_SHA',sha);replace_pin('EXPECTED',values['catalogue73'])
 system=[values['prior_'+str(i)]for i,(q,p,e)in enumerate(checks)if e==before.SYSTEM_AFTER];assert system and len(set(system))==1
 replace_pin('SYSTEM_AFTER',system[0]);replace_pin('PRIOR_BEFORE',{k:v['before']for k,v in changes.items()});replace_pin('PRIOR_AFTER',{k:v['after']for k,v in changes.items()});p.write_text(text)
 r['startup_pins_written']=True;save()
print(json.dumps(dict(status=r['status'],sealed=bool(mode),source_sha256=sha,shared72_after=values['shared72'],prior_catalogues_changed=len(changes),tables=213,before_after_identical=True)))
