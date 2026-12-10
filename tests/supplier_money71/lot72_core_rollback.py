"""Private physical foundation only, source untouched after rollback.
Arithmetic oracle is operational attribution, never a financial policy switch.
"""
import json,hashlib
from pathlib import Path
from native_setup import call,ROOT
folder=ROOT/'docs/qa/paket-pemasok-lot71';m=json.loads((folder/'NATIVE-FIXTURE-SETUP.json').read_text());raw=(ROOT/'backend/migrations/0072_physical_lots_core.sql').read_text();pin=hashlib.sha256(raw.encode()).hexdigest();out=folder/('LOT72-CORE-ROLLBACK-'+pin[:12]+'-v2.json');assert not out.exists()
assert m['container']=='186805c9d82a'and m['module'][1]=='bcf0c53f266d476552f73780597610da6ecec0a29e2392bcecb34356578f924a'
probe="SELECT jsonb_build_object('module',lajur.registri_uang_pemasok71(),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'journals',(SELECT count(*)FROM lajur.jurnal),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.peristiwa_stok s));"
before=call(m['database'],probe);assert before.returncode==0;before=json.loads(before.stdout);assert before['tables']==205 and before['journals']==72
state=dict(status='INTENT_PRIVATE_LOT_DDL_ROLLBACK',database=m['database'],source_sha256=pin,before=before,beta_changes=False,financial_writes=False)
def save():out.write_text(json.dumps(state,indent=2)+'\n')
save()
oracle="""DO $oracle$BEGIN
 IF lajur._biaya_bagian_lot72(7,2,2)<>1 OR lajur._biaya_bagian_lot72(5,1,1)<>0 OR lajur._biaya_bagian_lot72(4,1,4)<>1
 OR lajur._biaya_bagian_lot72(5,15000,2)<>6000 OR lajur._biaya_bagian_lot72(1,0,0.125)<>0
 OR lajur._biaya_bagian_lot72(1,NULL,0.125)IS NOT NULL OR lajur._biaya_bagian_lot72(0.000001,1,0.000001)<>1
 OR lajur._biaya_bagian_lot72(1000000000,100000000000000,999999999.999999)<>100000000000000 THEN RAISE EXCEPTION 'Lot allocation oracle failed';END IF;
 BEGIN PERFORM lajur._biaya_bagian_lot72(0,1,1);RAISE EXCEPTION 'Zero quantity accepted';EXCEPTION WHEN invalid_parameter_value THEN NULL;END;
 BEGIN PERFORM lajur._biaya_bagian_lot72(1,1,2);RAISE EXCEPTION 'Overdraw accepted';EXCEPTION WHEN invalid_parameter_value THEN NULL;END;
 BEGIN PERFORM lajur._biaya_bagian_lot72(1,1,0.0000001);RAISE EXCEPTION 'Overprecision accepted';EXCEPTION WHEN invalid_parameter_value THEN NULL;END;
 BEGIN PERFORM lajur._biaya_bagian_lot72(1,-1,1);RAISE EXCEPTION 'Negative cost accepted';EXCEPTION WHEN invalid_parameter_value THEN NULL;END;
END $oracle$;
"""
proof="SELECT jsonb_build_object('new_tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'AND tablename IN('kebijakan_lot72','peristiwa_lot72','lot_fisik72','baris_lot72')),'rls',(SELECT bool_and(c.relrowsecurity AND c.relforcerowsecurity)FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname IN('kebijakan_lot72','peristiwa_lot72','lot_fisik72','baris_lot72')),'app_table_access',has_table_privilege('lajur_pilot_a','lajur.lot_fisik72','SELECT'),'app_helper_access',has_function_privilege('lajur_pilot_a','lajur._biaya_bagian_lot72(numeric,bigint,numeric)','EXECUTE'),'journal_scope_role',current_user,'journals_visible_in_ddl_context',(SELECT count(*)FROM lajur.jurnal));"
r=call(m['database'],'BEGIN;\n'+raw+'\n'+oracle+'\n'+proof+'\nROLLBACK;');state.update(sql_status=r.returncode,error=r.stderr[-2400:]);save()
if r.returncode==0:
 got=[json.loads(x)for x in r.stdout.splitlines()if x.startswith('{')];state['proof_observed']=got;save();assert len(got)==1;assert all(got[0][k]==v for k,v in dict(new_tables=4,rls=True,app_table_access=False,app_helper_access=False,journal_scope_role='lajur_pilot_owner').items())
 after=call(m['database'],probe);assert after.returncode==0;after=json.loads(after.stdout);assert after==before
 state.update(status='PASS_PRIVATE_LOT_FOUNDATION_ROLLED_BACK',proof=got[0],after=after,arithmetic_cases=12,limits=['No lot activation or public endpoint','No canonical event adapter yet','No physical genealogy/correction integration','Not a selected-lot book valuation policy','No feature release proof']);save()
print(json.dumps({k:v for k,v in state.items()if k not in['before','after']}));raise SystemExit(r.returncode)
