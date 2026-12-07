"""Pure deterministic render/seal for58->59; never applies SQL or contacts DB."""
import hashlib
import json
from pathlib import Path
import re
import sys
from uuid import uuid4
import biaya70_maintenance as operator
from biaya69_bundle import bind,registry_mismatch,checks_sql
from migrasi_kontak import ROOT,core_guard
from migrasi_penanggung_biaya_dimuka import literal
from migrasi_indeks_buku_besar import BASE_CATALOG,EXPECTED_BASE,INDEX_READY


def contracts():
    sys.path.insert(0,str(ROOT))
    from app import biaya_berulang58_startup as source58,biaya_berulang59_startup as successor59
    if not source58.pinned()or not successor59.pinned():raise ValueError('Reviewed58/59 source/catalogue pins required')
    if [source58.VERSION,source58.MIGRATION_SHA]!=operator.SOURCE_MODULE or[successor59.VERSION,successor59.MIGRATION_SHA]!=operator.MODULE:raise ValueError('Module pins differ')
    if successor59.EXPECTED!=operator.CATALOG59 or successor59.SYSTEM_AFTER!=operator.SYSTEM_AFTER59:raise ValueError('Successor catalogue/System pins differ')
    operator.inherited();return source58,successor59


def sources():
    source58,successor59=contracts()
    paths=sorted(p for p in(ROOT/'migrations').glob('*.sql')if 4<=int(p.name[:4])<=59)
    if [int(p.name[:4])for p in paths]!=list(range(4,60)):raise ValueError('Require exact registry4..59 source')
    rows=[[p.stem,hashlib.sha256(p.read_bytes()).hexdigest()]for p in paths]
    from app import penjualan47_startup as source56,biaya_lunas57_startup as source57
    if dict(rows[43:53])!=source56.MIGRATION_PINS or rows[-3:]!=[[source57.VERSION,source57.MIGRATION_SHA],operator.SOURCE_MODULE,operator.MODULE]:raise ValueError('Reviewed source hashes changed')
    return paths,rows,(source58,successor59)


def migration():
    paths,rows,(source58,successor59)=sources();r58=registry_mismatch(rows[:-1]);r59=registry_mismatch(rows)
    return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $registry70$
BEGIN
 IF (({r58})AND({r59}))
 OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}' OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Registry atau core sebelum Biaya70 berbeda';END IF;
END $registry70$;
SELECT NOT EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi='{successor59.VERSION}')AS apply_biaya59 \\gset
\\if :apply_biaya59
DO $before58$
BEGIN
 IF ({r58})OR({successor59.FOOTPRINT})IS DISTINCT FROM false OR {checks_sql(source58)}
 THEN RAISE EXCEPTION 'Prasyarat58 atau footprint59 berbeda';END IF;
END $before58$;
{paths[-1].read_text()}
INSERT INTO lajur.migrasi_modul VALUES({literal(successor59.VERSION)},{literal(successor59.MIGRATION_SHA)});
\\endif
DO $after59$
BEGIN
 IF ({r59})OR {checks_sql(successor59)}
 OR({BASE_CATALOG})IS DISTINCT FROM '{EXPECTED_BASE}' OR({INDEX_READY})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Metadata atau ACL Biaya59 berbeda';END IF;
END $after59$;
COMMIT;
\\echo LAJUR_MIGRATION_0059_BIAYA70_OK
"""


def prepare(kind,bindings,*,operation=None,metadata_delta=None,target=None,fixture_attestation=None):
    if kind not in('fixture','beta')or not operator.pinned():raise ValueError('Exact reviewed renderer and source58 required')
    _,rows,(source,successor)=sources();raw=migration().encode()
    if hashlib.sha256(raw).hexdigest()!=operator.SQL_RENDER_SHA:raise ValueError('Official70 renderer differs')
    def checks(contract,label):return [[bind(q,p),v,label+' '+str(i)]for i,(q,p,v)in enumerate(contract.catalogue_checks())]
    common=[[BASE_CATALOG,EXPECTED_BASE,'ledger base'],[INDEX_READY,True,'index32']]
    cfg=dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation=operation or uuid4().hex,budget_seconds=90,rollback_min_reader=operator.MODULE[0],module_after=operator.MODULE[:],modules_before=rows[:-1],modules_after=rows,checks_before=checks(source,'source58')+common+[[successor.FOOTPRINT,False,'biaya59 absent']],checks_after=checks(successor,'reader59')+common+[[successor.FOOTPRINT,True,'biaya59 present']],system_bindings_before=bindings,metadata_delta=metadata_delta,sequence_names_before=sorted(operator.SEQUENCES),sql_sha256=hashlib.sha256(raw).hexdigest(),core_sha256=operator.CORE_SHA,backup4_sha256=operator.BACKUP4_SHA,inherited69_sha256=operator.INHERITED_SHA,main_sha256=hashlib.sha256(Path(operator.__file__).read_bytes()).hexdigest())
    if target is not None:cfg['target']=target
    if fixture_attestation is not None:cfg['fixture_attestation']=fixture_attestation
    return cfg,raw


def bootstrap(config_sha):
    if re.fullmatch('[0-9a-f]{64}',config_sha)is None:raise ValueError('Exact config digest required')
    return '''import hashlib,json,os,pathlib,sys
p=pathlib.Path('/var/lib/postgresql/lajur-release-biaya70/code')
if (os.getuid(),os.getgid())!=(999,999)or not os.path.ismount('/var/lib/postgresql'):raise RuntimeError('Physical identity mismatch')
for d in(p.parent,p):
 if d.is_symlink()or not d.is_dir()or d.stat().st_uid!=os.getuid()or d.stat().st_mode&0o077:raise RuntimeError('Private70 namespace differs')
def checked(name,digest):
 f=p/name
 if f.is_symlink()or not f.is_file()or f.stat().st_uid!=os.getuid()or f.stat().st_mode&0o077:raise RuntimeError('Sealed70 file differs')
 data=f.read_bytes()
 if hashlib.sha256(data).hexdigest()!=digest:raise RuntimeError('Sealed70 source differs')
 return data
config_sha='''+repr(config_sha)+'''
cfg=json.loads(checked('config.json',config_sha))
if cfg['core_sha256']!='50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14':raise RuntimeError('Reviewed core differs')
if cfg['inherited69_sha256']!='8b928c44bc94eafc86320e6f8792cd52e19de31b2d27275ef4875b0bc770afec':raise RuntimeError('Reviewed dependency differs')
checked('maintenance_core.py',cfg['core_sha256']);checked('biaya69_maintenance.py',cfg['inherited69_sha256']);checked('migration0059.sql',cfg['sql_sha256'])
main=checked('biaya70_maintenance.py',cfg['main_sha256'])
sys.path.insert(0,str(p))
sys.argv=[str(p/'biaya70_maintenance.py'),str(p/'config.json'),config_sha]
exec(compile(main,sys.argv[0],'exec'),{'__name__':'__main__','__file__':sys.argv[0]})
'''


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--sql',action='store_true',required=True);parser.parse_args();print(migration(),end='')
