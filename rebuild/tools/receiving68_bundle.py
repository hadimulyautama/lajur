"""Deterministic67->68 source/contract renderer; never opens a database."""
from pathlib import Path
import hashlib,json
from uuid import uuid4
import receiving68_maintenance as operator
from migrasi_kontak import ROOT,core_guard
from migrasi_penanggung_biaya_dimuka import literal
from migrasi_indeks_buku_besar import BASE_CATALOG,INDEX_READY
from biaya69_bundle import bind,check_condition,registry_mismatch
def sources():
 import sys;sys.path.insert(0,str(ROOT))
 from app import pengadaan_startup67 as before,receiving_startup68 as after
 paths=sorted(p for p in(ROOT/'migrations').glob('*.sql')if p.name[:4].isdigit()and 4<=int(p.name[:4])<=67)+[ROOT.parent/'backend/migrations/0068_penerimaan_barang.sql']
 rows=[[p.stem,hashlib.sha256(p.read_bytes()).hexdigest()]for p in paths]
 operator.require([int(x[0][:4])for x in rows]==list(range(4,69))and rows[-1]==operator.MODULE,'Exact4..68 source registry required')
 operator.require(before.pinned()and after.pinned()and rows[-2]==[before.VERSION,before.MIGRATION_SHA]and rows[-1]==[after.VERSION,after.MIGRATION_SHA],'Reviewed67/68 contracts required')
 return paths,rows,before,after
def checks(spec):
 return [[bind(q,p),e,spec.VERSION+' '+str(i)]for i,(q,p,e)in enumerate(spec.catalogue_checks())]+[[BASE_CATALOG,spec.CORE_AFTER,'core'],[INDEX_READY,True,'ledger index32']]
def guard_checks(spec,rows,phase):
 # Each anonymous block releases its own SPI/planner memory. All blocks remain
 # inside the same outer transaction and installer locks; no check is omitted.
 if phase not in('before','after'):raise ValueError('Unknown receiving guard phase')
 message='Exact67 source differs; reconcile without retry'if phase=='before'else'Successor68 not ready; rollback entire transaction'
 conditions=[registry_mismatch(rows)]+[check_condition(q,p,e)for q,p,e in spec.catalogue_checks()]
 return ''.join("DO $receiving68_"+phase+"_"+str(i)+"$ BEGIN\n IF ("+condition+") THEN RAISE EXCEPTION '"+message+" ["+phase+" "+str(i)+"]';END IF;\nEND $receiving68_"+phase+"_"+str(i)+"$;\n"for i,condition in enumerate(conditions))
def migration():
 paths,rows,before,after=sources()
 return(core_guard()+"SELECT pg_advisory_xact_lock(714602983771::bigint);\n"
  +guard_checks(before,rows[:-1],'before')+paths[-1].read_text()+"\n"
  +"INSERT INTO lajur.migrasi_modul VALUES("+literal(after.VERSION)+","+literal(after.MIGRATION_SHA)+");\n"
  +guard_checks(after,rows,'after')+"COMMIT;\n\\echo LAJUR_RECEIVING_0068_COMMITTED\n")
def prepare(kind,bindings,*,source_app_sha,source_db_sha,operation=None,fixture_attestation=None,target=None):
 operator.require(kind in('fixture','beta'),'Unknown operator target kind')
 paths,rows,before,after=sources();sql=migration().encode()
 cfg=dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation=operation or uuid4().hex,budget_seconds=90,rollback_min_reader=after.VERSION,
  modules_before=rows[:-1],modules_after=rows,checks_before=checks(before),checks_after=checks(after),dependencies=operator.dependencies(),
  main_sha256=hashlib.sha256(Path(operator.__file__).read_bytes()).hexdigest(),sql_sha256=hashlib.sha256(sql).hexdigest(),source_app_sha=source_app_sha,source_db_sha=source_db_sha,system_bindings_before=bindings)
 if kind=='fixture':cfg['fixture_attestation']=fixture_attestation
 else:cfg.update(target=target,reader68_on67_flag0_verified=False,old_readers_drained=False,workers0_verified=False,operator_rehearsal_pass=False,source_target_restore_pass=False)
 return cfg,sql
if __name__=='__main__':
 print(hashlib.sha256(migration().encode()).hexdigest())
