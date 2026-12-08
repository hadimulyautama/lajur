"""Pure0060 ->0061 renderer; final schema/source contract must be supplied by root."""
import hashlib
import importlib
from pathlib import Path
import sys
from uuid import uuid4

import rekonsiliasi61_maintenance as operator
from biaya69_bundle import bind,registry_mismatch,checks_sql
from migrasi_kontak import ROOT,core_guard
from migrasi_penanggung_biaya_dimuka import literal
from migrasi_indeks_buku_besar import BASE_CATALOG,EXPECTED_BASE,INDEX_READY


def core_contract(successor):
    """The schema60 and61 core states are separate, reviewed identities."""
    if operator.SOURCE_CORE_CATALOG != EXPECTED_BASE or not operator.digest(operator.CORE_AFTER61) \
            or operator.CORE_AFTER61 == EXPECTED_BASE \
            or getattr(successor,'CORE_AFTER',None) != operator.CORE_AFTER61:
        raise ValueError('Reviewed source60/successor61 core pins differ or are missing')
    return EXPECTED_BASE,operator.CORE_AFTER61


def state_mismatch(registry,core_hash):
    """Reject a mismatched pair, rather than accepting either hash independently."""
    if not operator.digest(core_hash):raise ValueError('Exact state core digest required')
    return f"(({registry})OR({BASE_CATALOG})IS DISTINCT FROM '{core_hash}')"


def contracts():
    sys.path.insert(0,str(ROOT))
    if type(operator.CONTRACT_MODULE) is not str or not operator.policy_pinned():
        raise ValueError('Final0061 contract/schema policy is not reviewed')
    try:
        from app import pembelian_ppn60_startup as source60
        successor61 = importlib.import_module(operator.CONTRACT_MODULE)
    except ImportError as error:
        raise ValueError('Complete reviewed reader61 source required') from error
    if not source60.pinned() or not successor61.pinned():
        raise ValueError('Reviewed60/61 source/catalogue pins required')
    if [source60.VERSION,source60.MIGRATION_SHA] != operator.SOURCE_MODULE or \
            [successor61.VERSION,successor61.MIGRATION_SHA] != operator.MODULE:
        raise ValueError('Module pins differ')
    if successor61.EXPECTED != operator.CATALOG61 or successor61.SYSTEM_AFTER != operator.SYSTEM_AFTER61:
        raise ValueError('Successor61 catalogue/System pins differ')
    core_contract(successor61)
    if not operator.commit(operator.REVIEWED_FEATURE_SHA):
        raise ValueError('Exact reviewed feature commit required')
    dependency = operator.inherited()
    if source60.EXPECTED != dependency.CATALOG60 or source60.SYSTEM_AFTER != dependency.SYSTEM_AFTER60:
        raise ValueError('Frozen source60 catalogue/System differs')
    return source60,successor61


def sources():
    source60,successor61 = contracts()
    paths = sorted(path for path in (ROOT/'migrations').glob('*.sql')
                   if path.name[:4].isdigit() and 4 <= int(path.name[:4]) <= 61)
    if [int(path.name[:4]) for path in paths] != list(range(4,62)):
        raise ValueError('Require exact registry4..61 source')
    rows = [[path.stem,hashlib.sha256(path.read_bytes()).hexdigest()] for path in paths]
    from app import penjualan47_startup as source56,biaya_lunas57_startup as source57
    from app import biaya_berulang58_startup as source58,biaya_berulang59_startup as source59
    if dict(rows[43:53]) != source56.MIGRATION_PINS or rows[-5:] != [
            [source57.VERSION,source57.MIGRATION_SHA],[source58.VERSION,source58.MIGRATION_SHA],
            [source59.VERSION,source59.MIGRATION_SHA],operator.SOURCE_MODULE,operator.MODULE]:
        raise ValueError('Reviewed source hashes changed')
    return paths,rows,(source60,successor61)


def migration():
    paths,rows,(source60,successor61) = sources()
    old,new = registry_mismatch(rows[:-1]),registry_mismatch(rows)
    core_before,core_after = core_contract(successor61)
    source_bad = state_mismatch(old,core_before);successor_bad = state_mismatch(new,core_after)
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $registry61$
BEGIN
 IF ({source_bad}AND{successor_bad})
 OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Registry atau core sebelum Rekonsiliasi61 berbeda';END IF;
END $registry61$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{successor61.VERSION}')AS apply_rekonsiliasi61 \\gset
\\if :apply_rekonsiliasi61
DO $before60$
BEGIN
 IF {source_bad}OR({successor61.FOOTPRINT})IS DISTINCT FROM false OR {checks_sql(source60)}
 THEN RAISE EXCEPTION 'Prasyarat60 atau footprint61 berbeda';END IF;
END $before60$;
{paths[-1].read_text()}
INSERT INTO lajur.migrasi_modul VALUES({literal(successor61.VERSION)},{literal(successor61.MIGRATION_SHA)});
\\endif
DO $after61$
BEGIN
 IF {successor_bad}OR {checks_sql(successor61)}
 OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata atau ACL Rekonsiliasi61 berbeda';END IF;
END $after61$;
COMMIT;
\\echo LAJUR_MIGRATION_0061_REKONSILIASI_OK
"""


def prepare(kind,bindings,*,operation=None,metadata_delta=None,target=None,fixture_attestation=None):
    if kind not in ('fixture','beta') or not operator.pinned():
        raise ValueError('Final0061 reviewed source/schema/renderer pins required')
    _,rows,(source,successor) = sources();raw = migration().encode()
    if hashlib.sha256(raw).hexdigest() != operator.SQL_RENDER_SHA:
        raise ValueError('Official61 renderer differs')
    def checks(contract,label):
        return [[bind(query,params),expected,label+' '+str(index)]
                for index,(query,params,expected) in enumerate(contract.catalogue_checks())]
    core_before,core_after = core_contract(successor)
    common_before = [[BASE_CATALOG,core_before,'ledger base60'],[INDEX_READY,True,'index32']]
    common_after = [[BASE_CATALOG,core_after,'ledger base61'],[INDEX_READY,True,'index32']]
    config = dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation=operation or uuid4().hex,
        budget_seconds=90,rollback_min_reader=operator.MODULE[0],module_after=operator.MODULE[:],
        modules_before=rows[:-1],modules_after=rows,tables_before=operator.SOURCE_TABLE_COUNT,
        tables_after=operator.target_table_count(),core_catalog_before=core_before,core_catalog_after=core_after,
        checks_before=checks(source,'source60')+common_before+[[successor.FOOTPRINT,False,'reconciliation61 absent']],
        checks_after=checks(successor,'reader61')+common_after+[[successor.FOOTPRINT,True,'reconciliation61 present']],
        system_bindings_before=bindings,metadata_delta=metadata_delta,
        sequence_names_before=sorted(operator.SEQUENCES),sql_sha256=hashlib.sha256(raw).hexdigest(),
        core_sha256=operator.CORE_SHA,backup4_sha256=operator.BACKUP4_SHA,
        dependency60_sha256=operator.DEPENDENCY60_SHA,inherited69_sha256=operator.INHERITED69_SHA,
        reviewed_feature_sha=operator.REVIEWED_FEATURE_SHA,schema_policy_sha256=operator.SCHEMA_POLICY_SHA,
        main_sha256=hashlib.sha256(Path(operator.__file__).read_bytes()).hexdigest())
    if target is not None:config['target'] = target
    if fixture_attestation is not None:config['fixture_attestation'] = fixture_attestation
    return config,raw


def bootstrap(config_sha):
    if not operator.digest(config_sha):raise ValueError('Exact config digest required')
    return '''import hashlib,json,os,pathlib,sys
p=pathlib.Path('/var/lib/postgresql/lajur-release-rekonsiliasi61/code')
if(os.getuid(),os.getgid())!=(999,999)or not os.path.ismount('/var/lib/postgresql'):raise RuntimeError('Physical identity mismatch')
for d in(p.parent,p):
 if d.is_symlink()or not d.is_dir()or d.stat().st_uid!=os.getuid()or d.stat().st_mode&0o077:raise RuntimeError('Private61 namespace differs')
def checked(name,digest):
 f=p/name
 if f.is_symlink()or not f.is_file()or f.stat().st_uid!=os.getuid()or f.stat().st_mode&0o077:raise RuntimeError('Sealed61 file differs')
 raw=f.read_bytes()
 if hashlib.sha256(raw).hexdigest()!=digest:raise RuntimeError('Sealed61 source differs')
 return raw
cfg=json.loads(checked('config.json','''+repr(config_sha)+'''))
if cfg['core_sha256']!='''+repr(operator.CORE_SHA)+''':raise RuntimeError('Reviewed core differs')
if cfg['inherited69_sha256']!='''+repr(operator.INHERITED69_SHA)+''':raise RuntimeError('Reviewed69 dependency differs')
if cfg['dependency60_sha256']!='''+repr(operator.DEPENDENCY60_SHA)+''':raise RuntimeError('Reviewed60 dependency differs')
checked('maintenance_core.py',cfg['core_sha256']);checked('biaya69_maintenance.py',cfg['inherited69_sha256'])
checked('pembelian60_maintenance.py',cfg['dependency60_sha256']);checked('migration0061.sql',cfg['sql_sha256'])
main=checked('rekonsiliasi61_maintenance.py',cfg['main_sha256'])
sys.path.insert(0,str(p));sys.argv=[str(p/'rekonsiliasi61_maintenance.py'),str(p/'config.json'),'''+repr(config_sha)+''']
exec(compile(main,sys.argv[0],'exec'),{'__name__':'__main__','__file__':sys.argv[0]})
'''


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sql',action='store_true',required=True);parser.parse_args()
    print(migration(),end='')
