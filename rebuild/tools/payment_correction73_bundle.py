"""Pure exact72->73 SQL/config renderer; never invokes DB or operator on import."""
from pathlib import Path
from uuid import uuid4
import hashlib,sys
import payment_correction73_maintenance as operator
from payment_correction73_source import assembled
from migrasi_kontak import ROOT,core_guard
from migrasi_penanggung_biaya_dimuka import literal
from migrasi_indeks_buku_besar import BASE_CATALOG,INDEX_READY
from biaya69_bundle import bind,check_condition,registry_mismatch

def sources():
 sys.path.insert(0,str(ROOT))
 from app import lot_startup72 as before,payment_correction_startup73 as after
 raw,module,_,rows=assembled()
 operator.require(before.pinned()and after.pinned(),'Sealed72/73 reader contracts required')
 operator.require(rows[-1]==operator.SOURCE_MODULE==[before.VERSION,before.MIGRATION_SHA]and module==operator.MODULES[0]==[after.VERSION,after.MIGRATION_SHA],'Exact source identities differ')
 operator.require(len(rows)==69,'Exact72 source registry required')
 return raw,rows,rows+[module],before,after

def checks(spec):
 return [[bind(q,p),e,spec.VERSION+' '+str(i)]for i,(q,p,e)in enumerate(spec.catalogue_checks())]+[[BASE_CATALOG,spec.CORE_AFTER,'core'],[INDEX_READY,True,'ledger index32']]

def guard_checks(spec,rows,phase):
 if phase not in('before','after'):raise ValueError('Unknown correction73 guard phase')
 message='Exact72 source differs; reconcile without retry'if phase=='before'else'Correction73 not ready; rollback entire transaction'
 conditions=[registry_mismatch(rows)]+[check_condition(q,p,e)for q,p,e in spec.catalogue_checks()]+[check_condition(BASE_CATALOG,None,spec.CORE_AFTER),check_condition(INDEX_READY,None,True)]
 return ''.join("DO $payment73_"+phase+'_'+str(i)+"$ BEGIN\n IF ("+condition+") THEN RAISE EXCEPTION '"+message+' ['+phase+' '+str(i)+"]';END IF;\nEND $payment73_"+phase+'_'+str(i)+"$;\n"for i,condition in enumerate(conditions))

def migration():
 raw,before_rows,after_rows,before,after=sources();module=operator.MODULES[0]
 return(core_guard()+"SELECT pg_advisory_xact_lock(714602983771::bigint);\n"+guard_checks(before,before_rows,'before')+raw+'\nINSERT INTO lajur.migrasi_modul VALUES('+literal(module[0])+','+literal(module[1])+');\n'+guard_checks(after,after_rows,'after')+"COMMIT;\n\\echo LAJUR_CORRECTION_0073_COMMITTED\n")

def prepare(kind,bindings,*,source_app_sha,source_db_sha,operation=None,fixture_attestation=None,target=None):
 operator.require(kind in('fixture','beta'),'Unknown operator target kind')
 _,before_rows,after_rows,before,after=sources();sql=migration().encode()
 cfg=dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation=operation or uuid4().hex,budget_seconds=90,rollback_min_reader=operator.MODULES[-1][0],modules_before=before_rows,modules_after=after_rows,checks_before=checks(before),checks_after=checks(after),dependencies=operator.dependencies(),main_sha256=hashlib.sha256(Path(operator.__file__).read_bytes()).hexdigest(),sql_sha256=hashlib.sha256(sql).hexdigest(),source_app_sha=source_app_sha,source_db_sha=source_db_sha,system_bindings_before=bindings)
 if kind=='fixture':cfg['fixture_attestation']=fixture_attestation
 else:cfg.update(target=target,reader73_on72_flag0_verified=False,featureflags0_verified=False,old_readers_drained=False,workers0_verified=False,operator_rehearsal_pass=False,source_target_restore_pass=False)
 return cfg,sql
if __name__=='__main__':print(hashlib.sha256(migration().encode()).hexdigest())
