"""Fresh source in rollback vs existing delta fixture; exact metadata only.
Seal disposable fixture marker only after all catalogue values are identical.
Never writes financial rows or targets a hosted service.
"""
import json,hashlib,re,sys
from native_setup import call,ROOT
from calibrate_catalogue import run
sys.path[:0]=[str(ROOT/'rebuild'),str(ROOT/'rebuild/tools')]
from purchasing71_source import assembled
from app import advances_startup70 as prior,supplier_money_startup71 as spec
from migrasi_penanggung_biaya_dimuka import literal
from biaya69_bundle import bind
from migrasi_indeks_buku_besar import BASE_CATALOG

def main():
 folder=ROOT/'docs/qa/paket-pemasok-lot71';raw,module,_,_=assembled();out=folder/('FINANCIAL-SCHEMA-SEAL-'+module[1][:12]+'.json')
 if out.exists():raise RuntimeError('Read existing seal receipt before repeating')
 manifest=json.loads((folder/'NATIVE-FIXTURE-SETUP.json').read_text());assert manifest['database']=='lajur_supplier71_460e6f5e06f524ad'and manifest['network']=='none'
 if '--reviewed-label-delta'in sys.argv or '--reviewed-wib-delta'in sys.argv:
  reviewed_name='ASSET-DP-WIB-NATIVE-DELTA.json'if '--reviewed-wib-delta'in sys.argv else'DP-LABEL-NATIVE-DELTA.json'
  reviewed=json.loads((folder/reviewed_name).read_text());assert reviewed['status']=='PASS_REVIEWED_SYNTHETIC_SOURCE_DELTA'and reviewed['base_module']==manifest['module'][1]
 else:assert manifest['module'][1].startswith('460e6f5e')
 delta=json.loads((folder/'NATIVE-GOODS-GUARD-DELTA.json').read_text());assert delta['status']=='PASS_EXACT_SOURCE_GUARD_DELTA_NO_FINANCIAL_WRITE'
 checks=list(prior.catalogue_checks());queries=[(hashlib.sha256(q.encode()).hexdigest(),q,p)for q,p,e in checks];before=run('postgres',queries)
 assert all(before[k]==e for(k,q,p),(_,_,e)in zip(queries,checks)),'Predecessor drift'
 tables=tuple(sorted(set(prior.TABLES)|set(spec.NEW_TABLES)));names=set(re.findall(r'CREATE(?:\s+OR\s+REPLACE)?\s+FUNCTION\s+lajur\.([a-zA-Z0-9_]+)',raw,re.I));names.update(re.findall(r'RENAME\s+TO\s+([a-zA-Z0-9_]+)',raw,re.I));functions=tuple(sorted(set(prior.FUNCTIONS)|names))
 catalog,n=re.subn(r'c.relname IN\([^)]*\)',"c.relname IN("+','.join(literal(x)for x in tables)+")",prior.CATALOG,count=1);assert n==1
 catalog,n=re.subn(r'p.proname IN\([^)]*\)',"p.proname IN("+','.join(literal(x)for x in functions)+")",catalog,count=1);assert n==1
 all_queries=queries+[('new_catalogue',catalog,None),('core',BASE_CATALOG,None)]
 bound=[(k,bind(q,p).strip().removesuffix(';'))for k,q,p in all_queries]
 selects='\n'.join("SELECT jsonb_build_object('key',"+literal(k)+",'value',("+q+"));"for k,q in bound)
 state={'status':'STARTED_SYNTHETIC_SCHEMA_EQUIVALENCE','database':manifest['database'],'before_module':manifest['module'],'module':module,'predecessor_checks':len(checks),'financial_writes':False,'beta_changes':False}
 def save():out.write_text(json.dumps(state,indent=2)+'\n')
 def observed(db,sql):
  r=call(db,sql)
  if r.returncode:raise RuntimeError(r.stderr[-4000:])
  rows=[json.loads(x)for x in r.stdout.splitlines()if x.startswith('{')];assert len(rows)==len(bound),r.stdout[-200:];return {x['key']:x['value']for x in rows}
 save()
 try:
  fresh=observed('postgres','BEGIN;\n'+raw+'\nINSERT INTO lajur.migrasi_modul VALUES('+literal(module[0])+','+literal(module[1])+');\n'+selects+'\nROLLBACK;')
  assert fresh['core']==prior.CORE_AFTER
  source=call('postgres',"SELECT lajur.registri_uang_muka70(),(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),(SELECT count(*)FROM lajur.jurnal);");assert source.returncode==0 and source.stdout.strip()==prior.MIGRATION_SHA+'|200|70'
  state.update(fresh_transactional_install='PASS_ROLLED_BACK',source_unchanged=True);save()
  update="UPDATE lajur.migrasi_modul SET sha256="+literal(module[1])+" WHERE versi="+literal(module[0])+" AND sha256="+literal(manifest['module'][1])+";"
  target=observed(manifest['database'],'BEGIN;'+update+'\n'+selects+'\nROLLBACK;')
  assert target==fresh,{'differences':[k for k in fresh if fresh[k]!=target.get(k)]}
  state.update(metadata_equivalence='PASS',expected=fresh);save()
  verify=[dict(query='SELECT to_jsonb(('+q+'))',expected=fresh[k],key=k)for k,q in bound]
  check="DO $seal$DECLARE v jsonb;observed jsonb;n integer;BEGIN "+update+"GET DIAGNOSTICS n=ROW_COUNT;IF n<>1 THEN RAISE EXCEPTION 'Fixture predecessor marker changed';END IF; FOR v IN SELECT value FROM jsonb_array_elements("+literal(json.dumps(verify))+"::jsonb)LOOP EXECUTE v->>'query'INTO observed;IF observed IS DISTINCT FROM v->'expected'THEN RAISE EXCEPTION 'Unreviewed fixture metadata delta: %',v->>'key';END IF;END LOOP;END $seal$;"
  sealed=call(manifest['database'],'BEGIN;'+check+'COMMIT;');assert sealed.returncode==0,sealed.stderr[-2000:]
  state['fixture_marker_seal']='COMMIT_OBSERVED';save()
  old=(folder/'NATIVE-FIXTURE-SETUP.json').read_bytes();archive=folder/('NATIVE-FIXTURE-SETUP-HISTORY-'+hashlib.sha256(old).hexdigest()[:16]+'.json')
  if not archive.exists():archive.write_bytes(old)
  manifest.update(module=module,observed=module[1]+'|205|72|f|t',schema_equivalence_receipt=str(out.relative_to(ROOT)),financial_posting_tested='Lifecycle retained; full-schema equivalence proved, HTTP/browser/restore pending')
  (folder/'NATIVE-FIXTURE-SETUP.json').write_text(json.dumps(manifest,indent=2)+'\n')
  registry=hashlib.sha256(prior.REGISTRY.encode()).hexdigest();baseline={k:e for(k,q,p),(_,_,e)in zip(queries,checks)if k!=registry and fresh[k]!=e};after={k:fresh[k]for k in baseline}
  system_keys=[k for(k,q,p),(_,_,e)in zip(queries,checks)if e==prior.SYSTEM_AFTER];assert len(system_keys)==1
  pins={'MIGRATION_SHA':module[1],'EXPECTED':fresh['new_catalogue'],'SYSTEM_AFTER':fresh[system_keys[0]],'CORE_AFTER':fresh['core'],'PRIOR_BEFORE':baseline,'PRIOR_AFTER':after}
  p=ROOT/'rebuild/app/supplier_money_startup71.py';text=p.read_text()
  for key,value in pins.items():text,count=re.subn('^'+key+'=.*$',key+'='+repr(value),text,flags=re.M);assert count==1,key
  p.write_text(text)
  p=ROOT/'backend/src/persistence/dao/supplier_money.rs';text=p.read_text();text,count=re.subn(r'pub const REGISTRY_SHA:Option<&str>=Some\("[0-9a-f]{64}"\);','pub const REGISTRY_SHA:Option<&str>=Some("'+module[1]+'");',text);assert count==1;p.write_text(text)
  state.update(status='PASS_FRESH_SOURCE_EQUALS_KNOWN_DELTA_FIXTURE',pins=pins,release_authorized=False,note='Financial submodule only; physical lot, browser and restore gates remain.');save();print(json.dumps({k:state[k]for k in ['status','module','predecessor_checks','source_unchanged','financial_writes','release_authorized']}));return 0
 except Exception as e:
  state.update(status='FAIL_STOP_RECONCILE',error=str(e));save();print(json.dumps({'status':state['status'],'error':str(e),'phase':state.get('fixture_marker_seal')}));return 1
if __name__=='__main__':raise SystemExit(main())
