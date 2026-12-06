"""Deterministic render/seal for expense57+58; never applies SQL or contacts DB.

One atomic psql script accepts exact56, exact57 or verified58. An installed
marker only skips DDL after its source hash and full successor checks pass.
The maintenance adapter, not this renderer, owns target/drain/restore gates.
"""
import hashlib
import json
from pathlib import Path
import re
import sys
from uuid import uuid4

import biaya69_maintenance as operator
from migrasi_kontak import ROOT,core_guard
from migrasi_penanggung_biaya_dimuka import literal,condition
from migrasi_indeks_buku_besar import BASE_CATALOG,EXPECTED_BASE,INDEX_READY


def bind(query,params):
    # Same static binding contract as prior bundles, without importing a DB driver.
    for value in params or():
        if '%s'not in query:raise ValueError('Missing static placeholder')
        query=query.replace('%s',literal(value),1)
    if '%s'in query:raise ValueError('Unbound static placeholder')
    return query


def contracts():
    sys.path.insert(0,str(ROOT))
    # Frozen catalogue_checks, never ready()/delegating current capability gates.
    from app import penjualan47_startup as source56
    from app import biaya_lunas57_startup as source57
    from app import biaya_berulang58_startup as successor58
    if not all(c.pinned()for c in(source56,source57,successor58)):
        raise ValueError('Reviewed56/57/58 source/catalogue pins required')
    if operator.MODULES!=[[source57.VERSION,source57.MIGRATION_SHA],[successor58.VERSION,successor58.MIGRATION_SHA]]:
        raise ValueError('Adapter/module hashes differ from frozen contracts')
    if operator.CATALOG58!=successor58.EXPECTED or operator.SYSTEM_AFTER58!=successor58.SYSTEM_AFTER:
        raise ValueError('Adapter58 catalogue/System pins differ')
    return source56,source57,successor58


def sources():
    source56,source57,successor58=contracts()
    paths=sorted(p for p in(ROOT/'migrations').glob('*.sql')if 4<=int(p.name[:4])<=58)
    if [int(p.name[:4])for p in paths]!=list(range(4,59)):
        raise ValueError('Require exact registry4..58 source')
    rows=[[p.stem,hashlib.sha256(p.read_bytes()).hexdigest()]for p in paths]
    if dict(rows[43:53])!=source56.MIGRATION_PINS or rows[-2:]!=operator.MODULES:
        raise ValueError('Reviewed source56/57/58 hashes changed')
    return paths,rows,(source56,source57,successor58)


def registry_mismatch(rows):
    values=','.join('('+literal(v)+','+literal(h)+')'for v,h in rows)
    return ('EXISTS(WITH expected(versi,sha256)AS(VALUES '+values+
        '),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul) '
        'SELECT FROM((TABLE expected EXCEPT TABLE observed)UNION ALL'
        '(TABLE observed EXCEPT TABLE expected))x)')


def check_condition(query,params,expected):
    if type(expected)is dict:
        if params:raise ValueError('Static metadata cannot take parameters')
        return '('+query+') IS DISTINCT FROM '+literal(json.dumps(expected,sort_keys=True,separators=(',',':')))+'::jsonb'
    return condition(query,params,expected)


def checks_sql(contract):
    return ' OR\n'.join(check_condition(q,p,e)for q,p,e in contract.catalogue_checks())


def migration():
    """Pure render; same bytes regardless of observed database/source version."""
    paths,rows,(source56,source57,successor58)=sources()
    r56,r57,r58=(registry_mismatch(rows[:n])for n in(53,54,55))
    old,new=paths[-2:]
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $registry69$
BEGIN
 IF (({r56})AND({r57})AND({r58}))
 OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}' OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Registry atau core sebelum Biaya69 berbeda';END IF;
END $registry69$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{source57.VERSION}')AS apply_biaya57 \\gset
\\if :apply_biaya57
DO $before56$
BEGIN
 IF ({r56})OR({source57.FOOTPRINT})IS DISTINCT FROM false
 OR({successor58.FOOTPRINT})IS DISTINCT FROM false OR {checks_sql(source56)}
 THEN RAISE EXCEPTION 'Prasyarat56 atau footprint57/58 berbeda';END IF;
END $before56$;
{old.read_text()}
INSERT INTO lajur.migrasi_modul VALUES({literal(source57.VERSION)},{literal(source57.MIGRATION_SHA)});
\\endif
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{successor58.VERSION}')AS apply_biaya58 \\gset
\\if :apply_biaya58
DO $before57$
BEGIN
 IF ({r57})OR({successor58.FOOTPRINT})IS DISTINCT FROM false OR {checks_sql(source57)}
 THEN RAISE EXCEPTION 'Prasyarat57 atau footprint58 berbeda';END IF;
END $before57$;
{new.read_text()}
INSERT INTO lajur.migrasi_modul VALUES({literal(successor58.VERSION)},{literal(successor58.MIGRATION_SHA)});
\\endif
DO $after58$
BEGIN
 IF ({r58})OR {checks_sql(successor58)}
 OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}' OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata atau ACL Biaya58 berbeda';END IF;
END $after58$;
COMMIT;
\\echo LAJUR_MIGRATION_0057_0058_BIAYA69_OK
"""


def prepare(kind,bindings,*,source_version=56,operation=None,metadata_delta=None,target=None,fixture_attestation=None):
    """Return DRAFT config and exact SQL; no permission or sealing approval."""
    if kind not in('fixture','beta')or source_version not in(56,57)or not operator.pinned():
        raise ValueError('Exact reviewed renderer and source56/57 required')
    _,rows,contracts_tuple=sources()
    raw=migration().encode()
    if hashlib.sha256(raw).hexdigest()!=operator.SQL_RENDER_SHA:
        raise ValueError('Official69 renderer differs from reviewed pin')
    source=contracts_tuple[0]if source_version==56 else contracts_tuple[1]
    successor=contracts_tuple[2]
    def checks(contract,label):
        return [[bind(q,p),v,label+' '+str(i)]for i,(q,p,v)in enumerate(contract.catalogue_checks())]
    common=[[BASE_CATALOG,EXPECTED_BASE,'ledger base'],[INDEX_READY,True,'index32']]
    before=checks(source,'source'+str(source_version))+common+[[successor.FOOTPRINT,False,'biaya58 absent']]
    if source_version==56:before.append([contracts_tuple[1].FOOTPRINT,False,'biaya57 absent'])
    after=checks(successor,'reader58')+common+[[successor.FOOTPRINT,True,'biaya58 present']]
    cfg=dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation=operation or uuid4().hex,budget_seconds=90,
        rollback_min_reader='0058_biaya_berulang',module_after=list(operator.MODULES[-1]),modules_before=[r[:]for r in rows[:source_version-3]],modules_after=[r[:]for r in rows],
        checks_before=before,checks_after=after,system_bindings_before=bindings,metadata_delta=metadata_delta,
        sequence_names_before=sorted(operator.SEQUENCES),sql_sha256=hashlib.sha256(raw).hexdigest(),
        core_sha256=operator.CORE_SHA,backup4_sha256=operator.BACKUP4_SHA,
        main_sha256=hashlib.sha256(Path(operator.__file__).read_bytes()).hexdigest())
    if target is not None:cfg['target']=target
    if fixture_attestation is not None:cfg['fixture_attestation']=fixture_attestation
    return cfg,raw


def bootstrap(config_sha):
    """Authenticate private sealed operator artifacts before any executable code."""
    if re.fullmatch('[0-9a-f]{64}',config_sha)is None:raise ValueError('Exact config digest required')
    return '''import hashlib,json,os,pathlib,sys
p=pathlib.Path('/var/lib/postgresql/lajur-release-biaya69/code')
if (os.getuid(),os.getgid())!=(999,999)or not os.path.ismount('/var/lib/postgresql'):raise RuntimeError('Physical identity mismatch')
for d in(p.parent,p):
 if d.is_symlink()or not d.is_dir()or d.stat().st_uid!=os.getuid()or d.stat().st_mode&0o077:raise RuntimeError('Private69 namespace differs')
def checked(name,digest):
 f=p/name
 if f.is_symlink()or not f.is_file()or f.stat().st_uid!=os.getuid()or f.stat().st_mode&0o077:raise RuntimeError('Sealed69 file differs')
 data=f.read_bytes()
 if hashlib.sha256(data).hexdigest()!=digest:raise RuntimeError('Sealed69 source differs')
 return data
config_sha='''+repr(config_sha)+'''
cfg=json.loads(checked('config.json',config_sha))
if cfg['core_sha256']!='50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14':raise RuntimeError('Reviewed core differs')
checked('maintenance_core.py',cfg['core_sha256'])
checked('migration0057_0058.sql',cfg['sql_sha256'])
main=checked('biaya69_maintenance.py',cfg['main_sha256'])
sys.argv=[str(p/'biaya69_maintenance.py'),str(p/'config.json'),config_sha]
exec(compile(main,sys.argv[0],'exec'),{'__name__':'__main__','__file__':sys.argv[0]})
'''


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sql',action='store_true',required=True)
    parser.parse_args()
    print(migration(),end='')
