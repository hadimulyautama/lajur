"""Compile and catalogue-seal ONLY in a rolled-back isolated PG fixture.
This is a trusted-source pin preflight, not feature posting/QA or release proof.
"""
import json,sys,hashlib
from native_setup import ROOT,call,DOCKER,CONTAINER
sys.path[:0]=[str(ROOT/'rebuild/tools')]
from physical72_source import probe_source,MODULES,PIN_PATH
from native_client import literal
F=ROOT/'docs/qa/paket-pemasok-lot71';m=json.loads((F/'NATIVE-FIXTURE-SETUP.json').read_text());source,input_sha,_,_=probe_source();out=F/('LOT72-CATALOGUE-PROBE-'+input_sha[:12]+'.json');assert not out.exists()
assert m['container']==CONTAINER=='186805c9d82a'and m['database'].startswith('lajur_supplier71_')and m['module'][1]=='e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6'
probe="SELECT jsonb_build_object('module',lajur.registri_uang_pemasok71(),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'journals',(SELECT count(*)FROM lajur.jurnal),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x));"
def pg(q):
 r=call(m['database'],q)
 if r.returncode:raise RuntimeError(r.stderr[-4500:])
 return r
before=json.loads(pg(probe).stdout);assert before['tables']==205 and before['journals']==72
s={'status':'INTENT_ROLLBACK_SOURCE_CATALOGUE_PROBE','source_input_sha256':input_sha,'database':m['database'],'before':before,'financial_writes':False,'beta_changes':False}
def save():out.write_text(json.dumps(s,indent=2)+'\n')
save()
query="""SELECT jsonb_build_object(
 'pins',(SELECT jsonb_object_agg(module,lajur._pin_sumber_lot72(module))FROM unnest(ARRAY["""+','.join(literal(x)for x in MODULES)+"""])module)||jsonb_build_object('_shared',lajur._pin_bersama_lot72()),
 'public_facades',(SELECT bool_and(has_function_privilege('lajur_pilot_a',oid,'EXECUTE')AND has_function_privilege('lajur_pilot_b',oid,'EXECUTE'))FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname IN('baca_konversi_lot72','pratinjau_konversi_lot72','simpan_konversi_lot72','batalkan_permintaan_konversi_lot72')),
 'all_other_lot_helpers_denied',(SELECT bool_and(NOT has_function_privilege('lajur_pilot_a',oid,'EXECUTE')AND NOT has_function_privilege('lajur_pilot_b',oid,'EXECUTE'))FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname LIKE'%lot72'AND proname NOT IN('baca_konversi_lot72','pratinjau_konversi_lot72','simpan_konversi_lot72','batalkan_permintaan_konversi_lot72')),
 'lot_tables_denied',(SELECT bool_and(NOT has_table_privilege('lajur_pilot_a',c.oid,'SELECT')AND NOT has_table_privilege('lajur_pilot_a',c.oid,'INSERT')AND NOT has_table_privilege('lajur_pilot_b',c.oid,'SELECT')AND NOT has_table_privilege('lajur_pilot_b',c.oid,'INSERT'))FROM pg_class c WHERE c.relnamespace='lajur'::regnamespace AND c.relkind='r'AND c.relname IN('kebijakan_lot72','peristiwa_lot72','lot_fisik72','baris_lot72','dokumen_konversi_lot72','versi_konversi_lot72','antrean_lot72')),
 'unsealed_registry',lajur.registri_lot_fisik72()IS NULL,
 'canonical_owner_guard_private',NOT has_function_privilege('lajur_pilot_a','lajur._jaga_pemilik_konversi_lot72(uuid,uuid,text)','EXECUTE'),
 'queue_empty',(SELECT count(*)=0 FROM lajur.antrean_lot72));"""
try:
 oracle=(ROOT/'tests/supplier_money71/lot72_input_oracle.sql').read_text()
 r=pg('BEGIN;\n'+source+'\n'+oracle+'\n'+query+'\nROLLBACK;');rows=[json.loads(x)for x in r.stdout.splitlines()if x.startswith('{')];assert len(rows)==1
 proof=rows[0];assert set(proof['pins'])==set(MODULES)|{'_shared'};assert all(proof[k]is True for k in['public_facades','all_other_lot_helpers_denied','lot_tables_denied','unsealed_registry','canonical_owner_guard_private','queue_empty']);assert '32 invalid cases passed'in r.stderr
 after=json.loads(pg(probe).stdout);assert before==after
 s.update(status='PASS_REVIEWED_SYNTHETIC_CATALOGUES',pins=proof['pins'],proof=proof,after=after,invalid_parser_cases=32,limits=['Catalogue/SQL contract only','No application commands/source mirror committed','Not release approval or hosted verification']);save()
 if PIN_PATH.exists():
  old=PIN_PATH.read_bytes();archive=PIN_PATH.with_name('LOT72-PINS-HISTORY-'+hashlib.sha256(old).hexdigest()[:16]+'.json');assert not archive.exists();archive.write_bytes(old)
 PIN_PATH.write_text(json.dumps(s,indent=2)+'\n');print(json.dumps({'status':s['status'],'source_input':input_sha,'pins':proof['pins'],'rolled_back':True}))
except Exception as e:
 s.update(status='FAIL_PROBE_ROLLED_BACK',error=str(e));save();print(json.dumps({'status':s['status'],'source':input_sha,'error':str(e)}));raise
