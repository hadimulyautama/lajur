"""Deterministic68->69 operator renderer. Never opens a database."""
from pathlib import Path
import hashlib,json
from uuid import uuid4
import purchasing69_maintenance as operator
from purchasing69_source import assembled
from migrasi_kontak import ROOT,core_guard
from migrasi_penanggung_biaya_dimuka import literal
from migrasi_indeks_buku_besar import BASE_CATALOG,INDEX_READY
from biaya69_bundle import bind,check_condition,registry_mismatch

def sources():
 import sys;sys.path.insert(0,str(ROOT))
 from app import receiving_startup68 as before,purchasing_startup69 as after
 raw,module,paths,rows=assembled();rows=rows+[module]
 operator.require(before.pinned()and after.pinned()and rows[-2]==[before.VERSION,before.MIGRATION_SHA]
  and module==operator.MODULE==[after.VERSION,after.MIGRATION_SHA],'Reviewed68/69 source contracts required')
 return raw,rows,before,after

def checks(spec):
 return [[bind(q,p),e,spec.VERSION+' '+str(i)]for i,(q,p,e)in enumerate(spec.catalogue_checks())]+[[BASE_CATALOG,spec.CORE_AFTER,'core'],[INDEX_READY,True,'ledger index32']]

def guard_checks(spec,rows,phase):
 if phase not in('before','after'):raise ValueError('Unknown purchase guard phase')
 message='Exact68 source differs; reconcile without retry'if phase=='before'else'Successor69 not ready; rollback entire transaction'
 conditions=[registry_mismatch(rows)]+[check_condition(q,p,e)for q,p,e in spec.catalogue_checks()]
 return ''.join("DO $purchasing69_"+phase+"_"+str(i)+"$ BEGIN\n IF ("+condition+") THEN RAISE EXCEPTION '"+message+" ["+phase+" "+str(i)+"]';END IF;\nEND $purchasing69_"+phase+"_"+str(i)+"$;\n"for i,condition in enumerate(conditions))

def migration():
 raw,rows,before,after=sources()
 return(core_guard()+"SELECT pg_advisory_xact_lock(714602983771::bigint);\n"
  +guard_checks(before,rows[:-1],'before')+raw+'\n'
  +'INSERT INTO lajur.migrasi_modul VALUES('+literal(after.VERSION)+','+literal(after.MIGRATION_SHA)+');\n'
  +guard_checks(after,rows,'after')+"COMMIT;\n\\echo LAJUR_PURCHASING_0069_COMMITTED\n")

def prepare(kind,bindings,*,source_app_sha,source_db_sha,operation=None,fixture_attestation=None,target=None):
 operator.require(kind in('fixture','beta'),'Unknown operator target kind')
 raw,rows,before,after=sources();sql=migration().encode()
 cfg=dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation=operation or uuid4().hex,budget_seconds=90,rollback_min_reader=after.VERSION,
  modules_before=rows[:-1],modules_after=rows,checks_before=checks(before),checks_after=checks(after),dependencies=operator.dependencies(),
  main_sha256=hashlib.sha256(Path(operator.__file__).read_bytes()).hexdigest(),sql_sha256=hashlib.sha256(sql).hexdigest(),source_app_sha=source_app_sha,source_db_sha=source_db_sha,system_bindings_before=bindings)
 if kind=='fixture':cfg['fixture_attestation']=fixture_attestation
 else:cfg.update(target=target,reader69_on68_flag0_verified=False,old_readers_drained=False,workers0_verified=False,operator_rehearsal_pass=False,source_target_restore_pass=False)
 return cfg,sql

if __name__=='__main__':print(hashlib.sha256(migration().encode()).hexdigest())
