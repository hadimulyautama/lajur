"""Compile complete PRIVATE lot foundations + exact parser oracle in PG18.
All installation is rolled back; no canonical event or feature is activated.
"""
import json,hashlib
from native_setup import ROOT,call
F=ROOT/'docs/qa/paket-pemasok-lot71';m=json.loads((F/'NATIVE-FIXTURE-SETUP.json').read_text())
names=['0072_physical_lots_core.sql','0072_physical_lots_plan.sql','0072_physical_lots_sources.sql','0072_physical_lots_activation.sql','0072_physical_lots_mirror.sql','0072_physical_lots_documents.sql','0072_physical_lots_input.sql','0072_physical_lots_correction.sql','0072_physical_lots_choices.sql','0072_physical_lots_preview.sql','0072_physical_lots_write.sql','0072_physical_lots_hooks.sql'];parts={n:(ROOT/'backend/migrations'/n).read_bytes()for n in names};oracle=(ROOT/'tests/supplier_money71/lot72_input_oracle.sql').read_bytes();sha=hashlib.sha256(b'\n'.join(parts.values())+oracle).hexdigest();out=F/('LOT72-PRIVATE-CONTRACT-ROLLBACK-'+sha[:12]+'.json');assert not out.exists()
assert m['container']=='186805c9d82a'and m['module'][1]=='e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6'
probe="SELECT jsonb_build_object('module',lajur.registri_uang_pemasok71(),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'journals',(SELECT count(*)FROM lajur.jurnal),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.peristiwa_stok s));"
def pg(s):
 r=call(m['database'],s)
 if r.returncode:raise RuntimeError(r.stderr[-4000:])
 return r
before=json.loads(pg(probe).stdout);assert before['tables']==205 and before['journals']==72
state={'status':'INTENT_PRIVATE_CONTRACT_ROLLBACK','source_sha256':sha,'pins':{n:hashlib.sha256(b).hexdigest()for n,b in parts.items()},'oracle_sha256':hashlib.sha256(oracle).hexdigest(),'database':m['database'],'before':before,'financial_writes':False,'beta_changes':False}
def save():out.write_text(json.dumps(state,indent=2)+'\n')
save();proof="SELECT jsonb_build_object('private_input_denied',NOT has_function_privilege('lajur_pilot_a','lajur._perintah_konversi_lot72(jsonb)','EXECUTE'),'private_sources_denied',NOT has_function_privilege('lajur_pilot_a','lajur._sumber_kanonis_lot72(uuid,text,uuid,text,jsonb)','EXECUTE'),'private_document_denied',NOT has_table_privilege('lajur_pilot_a','lajur.versi_konversi_lot72','SELECT'),'new_tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur')-205,'private_correction_override_denied',NOT has_function_privilege('lajur_pilot_a','lajur._snapshot_aksi_konversi33(uuid,uuid,text,jsonb,bigint,boolean)','EXECUTE'),'final_parity_signature',to_regprocedure('lajur._bukti_saldo_cermin_lot72(uuid,jsonb,bigint,integer)')IS NOT NULL);"
try:
 r=pg('BEGIN;\n'+b'\n'.join(parts.values()).decode()+'\n'+oracle.decode()+'\n'+proof+'\nROLLBACK;');got=[json.loads(x)for x in r.stdout.splitlines()if x.startswith('{')]
 expected={'private_input_denied':True,'private_sources_denied':True,'private_document_denied':True,'new_tables':7,'private_correction_override_denied':True,'final_parity_signature':True};assert got==[expected];assert '32 invalid cases passed'in r.stderr
 after=json.loads(pg(probe).stdout);assert before==after
 state.update(status='PASS_PRIVATE_LOT_CONTRACT_ROLLED_BACK',proof=got[0],oracle_notice=r.stderr[-1600:],after=after,invalid_parser_cases=32,limits=['No genuine source row/mirror posting proof','No activation/outbound hooks or public RPC installed','No UI integration/browser/Beta claim']);save();print(json.dumps({'status':state['status'],'source':sha,'invalid_parser_cases':32,'tables_compiled':7}))
except Exception as e:
 state.update(status='FAIL_ROLLED_BACK_CHECK_RECEIPT',error=str(e));save();print(json.dumps(state));raise
