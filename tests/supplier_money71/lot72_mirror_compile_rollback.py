"""Compile canonical source bindings and inspect private catalogues only.
This does not claim runtime source row, lot activation or stock integration QA.
"""
import json,hashlib
from native_setup import ROOT,call
F=ROOT/'docs/qa/paket-pemasok-lot71';m=json.loads((F/'NATIVE-FIXTURE-SETUP.json').read_text());names=['0072_physical_lots_core.sql','0072_physical_lots_plan.sql','0072_physical_lots_sources.sql','0072_physical_lots_activation.sql','0072_physical_lots_mirror.sql'];raw='\n'.join((ROOT/'backend/migrations'/x).read_text()for x in names);sha=hashlib.sha256(raw.encode()).hexdigest();out=F/('LOT72-MIRROR-COMPILE-ROLLBACK-'+sha[:12]+'.json');assert not out.exists()
assert m['container']=='186805c9d82a'and m['module'][1]=='e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6'
probe="SELECT jsonb_build_object('module',lajur.registri_uang_pemasok71(),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'journals',(SELECT count(*)FROM lajur.jurnal));"
def pg(s):
 r=call(m['database'],s)
 if r.returncode:raise RuntimeError(r.stderr[-3500:])
 return r
before=json.loads(pg(probe).stdout);assert before['tables']==205 and before['journals']==72
state={'status':'INTENT_PRIVATE_SOURCE_CATALOGUE_ROLLBACK','source_sha256':sha,'source_paths':names,'database':m['database'],'before':before,'financial_writes':False,'beta_changes':False}
def save():out.write_text(json.dumps(state,indent=2)+'\n')
save()
modules=['opening','purchase','receiving','transfer','conversion','sale','shipment','sales_return','purchase_return']
query="SELECT jsonb_build_object('catalogues',(SELECT jsonb_object_agg(m,lajur._pin_sumber_lot72(m))FROM unnest(ARRAY["+','.join("'"+x+"'"for x in modules)+"])m),'private_source_denied',NOT has_function_privilege('lajur_pilot_a','lajur._sumber_kanonis_lot72(uuid,text,uuid,text,jsonb)','EXECUTE'));"
try:
 r=pg('BEGIN;\n'+raw+'\n'+query+'\nROLLBACK;');got=[json.loads(x)for x in r.stdout.splitlines()if x.startswith('{')];assert len(got)==1 and got[0]['private_source_denied']is True;assert set(got[0]['catalogues'])==set(modules)
 after=json.loads(pg(probe).stdout);assert before==after
 state.update(status='PASS_PRIVATE_MIRROR_COMPILED_ROLLED_BACK',proof=got[0],after=after,limits=['Typed runtime row resolver not exercised','No mirror/activation/genealogy/feature proof']);save();print(json.dumps({'status':state['status'],'source':sha,'modules':modules}))
except Exception as e:
 state.update(status='FAIL_ROLLED_BACK_CHECK_RECEIPT',error=str(e));save();print(json.dumps(state));raise
