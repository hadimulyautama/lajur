"""Pure deterministic render/seal for0059 ->0060; never contacts a database."""
import hashlib
from pathlib import Path
import re
import sys
from uuid import uuid4

import pembelian60_maintenance as operator
from biaya69_bundle import bind, registry_mismatch, checks_sql
from migrasi_kontak import ROOT, core_guard
from migrasi_penanggung_biaya_dimuka import literal
from migrasi_indeks_buku_besar import BASE_CATALOG, EXPECTED_BASE, INDEX_READY


def contracts():
    sys.path.insert(0,str(ROOT))
    try:
        from app import biaya_berulang59_startup as source59
        from app import pembelian_ppn60_startup as successor60
    except ImportError as error:
        raise ValueError('Complete reviewed reader60 source required') from error
    if not source59.pinned() or not successor60.pinned():
        raise ValueError('Reviewed59/60 source/catalogue pins required')
    if [source59.VERSION,source59.MIGRATION_SHA] != operator.SOURCE_MODULE or \
            [successor60.VERSION,successor60.MIGRATION_SHA] != operator.MODULE:
        raise ValueError('Module pins differ')
    if successor60.EXPECTED != operator.CATALOG60 or successor60.SYSTEM_AFTER != operator.SYSTEM_AFTER60:
        raise ValueError('Successor catalogue/System pins differ')
    if not operator.commit(operator.REVIEWED_BACKEND_SHA):
        raise ValueError('Exact reviewed backend commit required')
    operator.inherited()
    return source59,successor60


def sources():
    source59,successor60 = contracts()
    paths = sorted(path for path in (ROOT/'migrations').glob('*.sql')
                   if path.name[:4].isdigit() and 4 <= int(path.name[:4]) <= 60)
    if [int(path.name[:4]) for path in paths] != list(range(4,61)):
        raise ValueError('Require exact registry4..60 source')
    rows = [[path.stem,hashlib.sha256(path.read_bytes()).hexdigest()] for path in paths]
    from app import penjualan47_startup as source56, biaya_lunas57_startup as source57
    from app import biaya_berulang58_startup as source58
    if dict(rows[43:53]) != source56.MIGRATION_PINS or rows[-4:] != [
            [source57.VERSION,source57.MIGRATION_SHA], [source58.VERSION,source58.MIGRATION_SHA],
            operator.SOURCE_MODULE,operator.MODULE]:
        raise ValueError('Reviewed source hashes changed')
    return paths,rows,(source59,successor60)


def migration():
    paths,rows,(source59,successor60) = sources()
    r59 = registry_mismatch(rows[:-1])
    r60 = registry_mismatch(rows)
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $registry60$
BEGIN
 IF (({r59})AND({r60}))
 OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}' OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Registry atau core sebelum PPN Pembelian60 berbeda';END IF;
END $registry60$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{successor60.VERSION}')AS apply_pembelian60 \\gset
\\if :apply_pembelian60
DO $before59$
BEGIN
 IF ({r59})OR({successor60.FOOTPRINT})IS DISTINCT FROM false OR {checks_sql(source59)}
 THEN RAISE EXCEPTION 'Prasyarat59 atau footprint60 berbeda';END IF;
END $before59$;
{paths[-1].read_text()}
INSERT INTO lajur.migrasi_modul VALUES({literal(successor60.VERSION)},{literal(successor60.MIGRATION_SHA)});
\\endif
DO $after60$
BEGIN
 IF ({r60})OR {checks_sql(successor60)}
 OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}' OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata atau ACL PPN Pembelian60 berbeda';END IF;
END $after60$;
COMMIT;
\\echo LAJUR_MIGRATION_0060_PPN_PEMBELIAN_OK
"""


def prepare(kind,bindings,*,operation=None,metadata_delta=None,target=None,fixture_attestation=None):
    if kind not in ('fixture','beta') or not operator.pinned():
        raise ValueError('Exact reviewed renderer and source59 required')
    _,rows,(source,successor) = sources()
    raw = migration().encode()
    if hashlib.sha256(raw).hexdigest() != operator.SQL_RENDER_SHA:
        raise ValueError('Official60 renderer differs')
    def checks(contract,label):
        return [[bind(query,params),expected,label+' '+str(index)]
                for index,(query,params,expected) in enumerate(contract.catalogue_checks())]
    common = [[BASE_CATALOG,EXPECTED_BASE,'ledger base'],[INDEX_READY,True,'index32']]
    config = dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation=operation or uuid4().hex,
        budget_seconds=90,rollback_min_reader=operator.MODULE[0],module_after=operator.MODULE[:],
        modules_before=rows[:-1],modules_after=rows,
        checks_before=checks(source,'source59')+common+[[successor.FOOTPRINT,False,'purchase60 absent']],
        checks_after=checks(successor,'reader60')+common+[[successor.FOOTPRINT,True,'purchase60 present']],
        system_bindings_before=bindings,metadata_delta=metadata_delta,
        sequence_names_before=sorted(operator.SEQUENCES),sql_sha256=hashlib.sha256(raw).hexdigest(),
        core_sha256=operator.CORE_SHA,backup4_sha256=operator.BACKUP4_SHA,
        inherited69_sha256=operator.INHERITED_SHA,reviewed_backend_sha=operator.REVIEWED_BACKEND_SHA,
        main_sha256=hashlib.sha256(Path(operator.__file__).read_bytes()).hexdigest())
    if target is not None:
        config['target'] = target
    if fixture_attestation is not None:
        config['fixture_attestation'] = fixture_attestation
    return config,raw


def bootstrap(config_sha):
    if not operator.digest(config_sha):
        raise ValueError('Exact config digest required')
    return '''import hashlib,json,os,pathlib,sys
p=pathlib.Path('/var/lib/postgresql/lajur-release-pembelian60/code')
if (os.getuid(),os.getgid())!=(999,999)or not os.path.ismount('/var/lib/postgresql'):raise RuntimeError('Physical identity mismatch')
for d in(p.parent,p):
 if d.is_symlink()or not d.is_dir()or d.stat().st_uid!=os.getuid()or d.stat().st_mode&0o077:raise RuntimeError('Private60 namespace differs')
def checked(name,digest):
 f=p/name
 if f.is_symlink()or not f.is_file()or f.stat().st_uid!=os.getuid()or f.stat().st_mode&0o077:raise RuntimeError('Sealed60 file differs')
 data=f.read_bytes()
 if hashlib.sha256(data).hexdigest()!=digest:raise RuntimeError('Sealed60 source differs')
 return data
config_sha='''+repr(config_sha)+'''
cfg=json.loads(checked('config.json',config_sha))
if cfg['core_sha256']!='''+repr(operator.CORE_SHA)+''':raise RuntimeError('Reviewed core differs')
if cfg['inherited69_sha256']!='''+repr(operator.INHERITED_SHA)+''':raise RuntimeError('Reviewed dependency differs')
checked('maintenance_core.py',cfg['core_sha256']);checked('biaya69_maintenance.py',cfg['inherited69_sha256']);checked('migration0060.sql',cfg['sql_sha256'])
main=checked('pembelian60_maintenance.py',cfg['main_sha256'])
sys.path.insert(0,str(p))
sys.argv=[str(p/'pembelian60_maintenance.py'),str(p/'config.json'),config_sha]
exec(compile(main,sys.argv[0],'exec'),{'__name__':'__main__','__file__':sys.argv[0]})
'''


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sql',action='store_true',required=True)
    parser.parse_args()
    print(migration(),end='')
