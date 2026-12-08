"""Deterministic66->67 source/contract renderer; never opens a database."""
from pathlib import Path
import hashlib,json
from uuid import uuid4
import pengadaan67_maintenance as operator
from migrasi_kontak import ROOT,core_guard
from migrasi_penanggung_biaya_dimuka import literal
from migrasi_indeks_buku_besar import BASE_CATALOG,INDEX_READY
from biaya69_bundle import bind,checks_sql,registry_mismatch
def sources():
 import sys;sys.path.insert(0,str(ROOT))
 from app import aset_startup66 as before,pengadaan_startup67 as after
 paths=sorted(p for p in(ROOT/'migrations').glob('*.sql')if p.name[:4].isdigit()and 4<=int(p.name[:4])<=67)
 rows=[[p.stem,hashlib.sha256(p.read_bytes()).hexdigest()]for p in paths]
 operator.require([int(x[0][:4])for x in rows]==list(range(4,68))and rows[-1]==operator.MODULE,'Exact4..67 source registry required')
 operator.require(before.pinned()and after.pinned()and rows[-2]==[before.VERSION,before.MIGRATION_SHA]and rows[-1]==[after.VERSION,after.MIGRATION_SHA],'Reviewed66/67 contracts required')
 return paths,rows,before,after
def checks(spec):
 return [[bind(q,p),e,spec.VERSION+' '+str(i)]for i,(q,p,e)in enumerate(spec.catalogue_checks())]+[[BASE_CATALOG,spec.CORE_AFTER,'core'],[INDEX_READY,True,'ledger index32']]
def migration():
 paths,rows,before,after=sources()
 return core_guard()+"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $before_pengadaan67$ BEGIN
 IF (%s)OR %s THEN RAISE EXCEPTION 'Exact66 source differs; reconcile without retry';END IF;
END $before_pengadaan67$;
%s
INSERT INTO lajur.migrasi_modul VALUES(%s,%s);
DO $after_pengadaan67$ BEGIN
 IF (%s)OR %s THEN RAISE EXCEPTION 'Successor67 not ready; rollback entire transaction';END IF;
END $after_pengadaan67$;
COMMIT;
\\echo LAJUR_PENGADAAN_0067_COMMITTED
"""%(registry_mismatch(rows[:-1]),checks_sql(before),paths[-1].read_text(),literal(after.VERSION),literal(after.MIGRATION_SHA),registry_mismatch(rows),checks_sql(after))
def prepare(kind,bindings,*,source_app_sha,source_db_sha,operation=None,fixture_attestation=None,target=None):
 operator.require(kind in('fixture','beta'),'Unknown operator target kind')
 paths,rows,before,after=sources();sql=migration().encode()
 cfg=dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation=operation or uuid4().hex,budget_seconds=90,rollback_min_reader=after.VERSION,
  modules_before=rows[:-1],modules_after=rows,checks_before=checks(before),checks_after=checks(after),dependencies=operator.dependencies(),
  main_sha256=hashlib.sha256(Path(operator.__file__).read_bytes()).hexdigest(),sql_sha256=hashlib.sha256(sql).hexdigest(),source_app_sha=source_app_sha,source_db_sha=source_db_sha,system_bindings_before=bindings)
 if kind=='fixture':cfg['fixture_attestation']=fixture_attestation
 else:cfg.update(target=target,reader67_on66_flag0_verified=False,old_readers_drained=False,workers0_verified=False,operator_rehearsal_pass=False,source_target_restore_pass=False)
 return cfg,sql
if __name__=='__main__':
 print(hashlib.sha256(migration().encode()).hexdigest())
