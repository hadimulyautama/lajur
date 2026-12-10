"""Pure70->71->72 atomic renderer; no DB/network/operator action on import."""
from pathlib import Path
import hashlib
from uuid import uuid4

import package72_maintenance as operator
from purchasing71_source import assembled as financial_source
from physical72_source import assembled as physical_source
from migrasi_kontak import ROOT, core_guard
from migrasi_penanggung_biaya_dimuka import literal
from migrasi_indeks_buku_besar import BASE_CATALOG, INDEX_READY
from biaya69_bundle import bind, check_condition, registry_mismatch


def sources():
    import sys
    sys.path.insert(0,str(ROOT))
    from app import advances_startup70 as before, supplier_money_startup71 as financial, lot_startup72 as after
    raw71,module71,_,rows70=financial_source()
    raw72,module72,_,rows71=physical_source()
    operator.require(before.pinned() and financial.pinned() and after.pinned(),'Sealed70/71/72 reader contracts required')
    operator.require(rows70[-1]==operator.SOURCE_MODULE==[before.VERSION,before.MIGRATION_SHA]
        and module71==operator.MODULES[0]==[financial.VERSION,financial.MIGRATION_SHA]
        and module72==operator.MODULES[1]==[after.VERSION,after.MIGRATION_SHA],
        'Exact reviewed combined source identities differ')
    operator.require(len(rows70)==67 and rows71==rows70+[module71],
        'Exact70 registry or71 source ancestry differs')
    return raw71,raw72,rows70,rows71+[module72],before,after


def checks(spec):
    return [[bind(q,p),e,spec.VERSION+' '+str(i)]for i,(q,p,e)in enumerate(spec.catalogue_checks())]+[
        [BASE_CATALOG,spec.CORE_AFTER,'core'],[INDEX_READY,True,'ledger index32']]


def guard_checks(spec,rows,phase):
    if phase not in('before','after'):raise ValueError('Unknown package72 guard phase')
    message='Exact70 source differs; reconcile without retry'if phase=='before'else'Combined72 not ready; rollback entire transaction'
    conditions=[registry_mismatch(rows)]+[check_condition(q,p,e)for q,p,e in spec.catalogue_checks()]+[
        check_condition(BASE_CATALOG,None,spec.CORE_AFTER),check_condition(INDEX_READY,None,True)]
    return ''.join("DO $package72_"+phase+'_'+str(i)+"$ BEGIN\n IF ("+condition+") THEN RAISE EXCEPTION '"+message+' ['+phase+' '+str(i)+"]';END IF;\nEND $package72_"+phase+'_'+str(i)+"$;\n"for i,condition in enumerate(conditions))


def marker(module):
    return 'INSERT INTO lajur.migrasi_modul VALUES('+literal(module[0])+','+literal(module[1])+');\n'


def migration():
    raw71,raw72,rows_before,rows_after,before,after=sources()
    # Exactly one transaction: financial71 followed by its marker, then lots72
    # and its marker. No commit/release boundary or operator invocation at71.
    return (core_guard()+"SELECT pg_advisory_xact_lock(714602983771::bigint);\n"
        +guard_checks(before,rows_before,'before')+raw71+'\n'+marker(operator.MODULES[0])
        +raw72+'\n'+marker(operator.MODULES[1])+guard_checks(after,rows_after,'after')
        +"COMMIT;\n\\echo LAJUR_PACKAGE_0071_0072_COMMITTED\n")


def prepare(kind,bindings,*,source_app_sha,source_db_sha,operation=None,fixture_attestation=None,target=None):
    operator.require(kind in('fixture','beta'),'Unknown operator target kind')
    _,_,rows_before,rows_after,before,after=sources();sql=migration().encode()
    config=dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation=operation or uuid4().hex,
        budget_seconds=90,rollback_min_reader=operator.MODULES[-1][0],
        modules_before=rows_before,modules_after=rows_after,checks_before=checks(before),checks_after=checks(after),
        dependencies=operator.dependencies(),main_sha256=hashlib.sha256(Path(operator.__file__).read_bytes()).hexdigest(),
        sql_sha256=hashlib.sha256(sql).hexdigest(),source_app_sha=source_app_sha,source_db_sha=source_db_sha,
        system_bindings_before=bindings)
    if kind=='fixture':config['fixture_attestation']=fixture_attestation
    else:config.update(target=target,reader72_on70_flag0_verified=False,featureflags0_verified=False,
        old_readers_drained=False,workers0_verified=False,operator_rehearsal_pass=False,source_target_restore_pass=False)
    return config,sql


if __name__=='__main__':print(hashlib.sha256(migration().encode()).hexdigest())
