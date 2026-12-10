"""Exact two-function metadata patch on stopped synthetic fixtures only."""
import json,hashlib,subprocess
from native_setup import call,ROOT,DOCKER
from migrasi_penanggung_biaya_dimuka import literal
folder=ROOT/'docs/qa/paket-pemasok-lot71';source=json.loads((folder/'ASSET-DP-WIB-SOURCE-DELTA.json').read_text());source['changes']=[{k:source[k]for k in ['signature','before_sha256','after_sha256','after_body']}];out=folder/'ASSET-DP-WIB-NATIVE-DELTA.json';assert not out.exists()
assert json.loads((folder/'HTTP-RUNTIME-STOP-WIB.json').read_text())['status']=='PASS_OWNED_FIXTURE_STOPPED'
m=json.loads((folder/'NATIVE-FIXTURE-SETUP.json').read_text());h=json.loads((folder/'HTTP-FIXTURE-CURRENT.json').read_text());h['target_container']=h['container'];assert m['module'][1]==source['base_module']and h['module'][1]==source['base_module']
statement="""DO $label_delta$DECLARE v jsonb;src text;definition text;attrs jsonb;actual text;after_attrs jsonb;BEGIN
 FOR v IN SELECT value FROM jsonb_array_elements("""+literal(json.dumps(source['changes']))+"""::jsonb)LOOP
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs FROM pg_proc p WHERE p.oid=to_regprocedure(v->>'signature')AND p.proowner='lajur_pilot_owner'::regrole;
 IF encode(sha256(convert_to(src,'UTF8')),'hex')IS DISTINCT FROM v->>'before_sha256'OR(length(definition)-length(replace(definition,src,'')))/length(src)<>1 THEN RAISE EXCEPTION 'Unknown label-delta predecessor';END IF;
 EXECUTE replace(definition,src,v->>'after_body');
 SELECT p.prosrc,to_jsonb(p)-'prosrc'INTO STRICT actual,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure(v->>'signature');
 IF encode(sha256(convert_to(actual,'UTF8')),'hex')IS DISTINCT FROM v->>'after_sha256'OR after_attrs IS DISTINCT FROM attrs THEN RAISE EXCEPTION 'Label delta changed signature/ACL or unrelated attributes';END IF;
 END LOOP;END $label_delta$;
"""
probe="SELECT jsonb_build_object('module',lajur.registri_uang_pemasok71(),'journals',(SELECT count(*)FROM lajur.jurnal),'lines',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x),'assets',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.aset_register x));"
state={'status':'INTENT_SYNTHETIC_LABEL_ONLY','base_module':source['base_module'],'changes':[dict(signature=v['signature'],before_sha256=v['before_sha256'],after_sha256=v['after_sha256'])for v in source['changes']],'targets':[],'financial_writes':False,'beta_changes':False}
def save():out.write_text(json.dumps(state,indent=2)+'\n')
def query(cid,db,sql):
 r=subprocess.run(DOCKER+['exec','-i','-u','postgres',cid,'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',db],input=sql,text=True,capture_output=True,timeout=35)
 if r.returncode:raise RuntimeError(r.stderr[-1800:])
 return r.stdout
save()
for cid,db in[(m['container'],m['database']),(h['target_container'],h['database'])]:
 assert subprocess.check_output(DOCKER+['inspect','--format','{{.HostConfig.NetworkMode}}',cid]).strip()==b'none'
 before=json.loads(query(cid,db,probe));assert before['module']==source['base_module'];target=dict(container=cid,database=db,before=before,status='PATCH_PREPARED');state['targets'].append(target);save()
 query(cid,db,'BEGIN;SET LOCAL ROLE lajur_pilot_owner;'+statement+'COMMIT;');target['status']='COMMIT_OBSERVED';save()
 after=json.loads(query(cid,db,probe));assert after==before;target.update(after=after,status='PASS_FUNCTION_DELTA_NO_FINANCIAL_CHANGE');save()
state['status']='PASS_REVIEWED_SYNTHETIC_SOURCE_DELTA';state['note']='Markers still predecessor until complete fresh-source metadata equivalence is proved.';save();print(json.dumps({k:v for k,v in state.items()if k not in['targets','changes']}))
