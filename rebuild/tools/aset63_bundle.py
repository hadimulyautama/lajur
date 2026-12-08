"""Deterministic atomic61->62->63 asset source/config renderer, never executes SQL."""
from pathlib import Path
import hashlib,json,sys
from uuid import uuid4
import aset63_maintenance as operator
from migrasi_kontak import ROOT,core_guard
from migrasi_penanggung_biaya_dimuka import literal
from migrasi_indeks_buku_besar import BASE_CATALOG,INDEX_READY
from biaya69_bundle import bind,checks_sql,registry_mismatch


def contracts():
 sys.path.insert(0,str(ROOT))
 from app import rekonsiliasi_bank_startup61 as before,aset_startup62 as middle,aset_startup63 as after
 require=operator.require
 require(all(x.pinned()for x in(before,middle,after)),'Reviewed source61/intermediate62/final63 contracts required')
 require([before.VERSION,before.MIGRATION_SHA]==operator.SOURCE_MODULE
  and [[middle.VERSION,middle.MIGRATION_SHA],[after.VERSION,after.MIGRATION_SHA]]==operator.MODULES,'Frozen source/module identities differ')
 require(before.CORE_AFTER==middle.CORE_AFTER==after.CORE_AFTER==operator.CORE_AFTER,'Exact reviewed core state differs')
 require([before.SYSTEM_AFTER,middle.SYSTEM_AFTER,after.SYSTEM_AFTER]==[operator.SYSTEM61,operator.SYSTEM62,operator.SYSTEM63]
  and [middle.EXPECTED,after.EXPECTED]==[operator.CATALOG62,operator.CATALOG63],'Reviewed metadata pins differ')
 require(set(after.TABLES)==operator.NEW_TABLES and len(set(after.TABLES))==22,'Reviewed22-table final asset scope differs')
 require([len(list(x.catalogue_checks()))for x in(before,middle,after)]==[52,54,55],'Frozen readiness catalogue counts differ')
 operator.inherited();return before,middle,after


def sources():
 stages=contracts();paths=sorted(p for p in(ROOT/'migrations').glob('*.sql')if p.name[:4].isdigit()and 4<=int(p.name[:4])<=63)
 operator.require([int(p.name[:4])for p in paths]==list(range(4,64)),'Exact one immutable source4..63 required')
 rows=[[p.stem,hashlib.sha256(p.read_bytes()).hexdigest()]for p in paths]
 operator.require(rows[-3:]==[operator.SOURCE_MODULE]+operator.MODULES,'Immutable61/62/63 SQL differs')
 return paths,rows,stages


def migration():
 """Only exact source61 is installable. Never rerun DDL on committed63."""
 paths,rows,(before,middle,after)=sources()
 r61,r62,r63=(registry_mismatch(rows[:n])for n in(58,59,60))
 return core_guard()+f"""SELECT pg_advisory_xact_lock(714602983771::bigint);
DO $before_asset61$
BEGIN
 IF ({r61})OR {checks_sql(before)}
 OR({BASE_CATALOG})IS DISTINCT FROM '{operator.SOURCE_CORE}' OR({INDEX_READY})IS DISTINCT FROM true
 OR({middle.FOOTPRINT})IS DISTINCT FROM false OR({after.FOOTPRINT})IS DISTINCT FROM false
 THEN RAISE EXCEPTION 'Exact61 source or absent62/63 differs; reconcile, do not retry SQL';END IF;
END $before_asset61$;
{paths[-2].read_text()}
INSERT INTO lajur.migrasi_modul VALUES({literal(middle.VERSION)},{literal(middle.MIGRATION_SHA)});
DO $ready62_inside_atomic$
BEGIN
 IF ({r62})OR {checks_sql(middle)}
 OR({BASE_CATALOG})IS DISTINCT FROM '{operator.CORE_AFTER}' OR({INDEX_READY})IS DISTINCT FROM true
 OR({middle.FOOTPRINT})IS DISTINCT FROM true OR({after.FOOTPRINT})IS DISTINCT FROM false
 THEN RAISE EXCEPTION 'Intermediate62 not ready; abort entire62/63 transaction';END IF;
END $ready62_inside_atomic$;
{paths[-1].read_text()}
INSERT INTO lajur.migrasi_modul VALUES({literal(after.VERSION)},{literal(after.MIGRATION_SHA)});
DO $ready63_before_only_commit$
BEGIN
 IF ({r63})OR {checks_sql(after)}
 OR({BASE_CATALOG})IS DISTINCT FROM '{operator.CORE_AFTER}' OR({INDEX_READY})IS DISTINCT FROM true
 OR({middle.FOOTPRINT})IS DISTINCT FROM true OR({after.FOOTPRINT})IS DISTINCT FROM true
 THEN RAISE EXCEPTION 'Final63 not ready; abort entire62/63 transaction';END IF;
END $ready63_before_only_commit$;
COMMIT;
\\echo LAJUR_ATOMIC_ASSET_0062_0063_COMMITTED
"""


def readiness(contract,label):
 return [[bind(q,p),e,label+' '+str(i)]for i,(q,p,e)in enumerate(contract.catalogue_checks())]


def prepare(kind,bindings,*,source_app_sha,source_db_sha,operation=None,metadata_delta=None,target=None,fixture_attestation=None):
 operator.require(kind in('fixture','beta')and operator.pinned(),'Direct native asset policy/golden/source/renderer pins required')
 _,modules,(before,middle,after)=sources();sql=migration().encode()
 operator.require(hashlib.sha256(sql).hexdigest()==operator.SQL_RENDER_SHA,'Atomic asset renderer changed')
 common_before=[[BASE_CATALOG,operator.SOURCE_CORE,'source61 core'],[INDEX_READY,True,'ledger index32']]
 common_after=[[BASE_CATALOG,operator.CORE_AFTER,'successor core'],[INDEX_READY,True,'ledger index32']]
 config=dict(kind=kind,status='DRAFT_NOT_FOR_BETA',operation=operation or uuid4().hex,budget_seconds=90,
  rollback_min_reader=operator.MODULES[-1][0],modules_before=modules[:58],modules_62=modules[:59],modules_after=modules,
  tables_before=150,tables_after=172,sequence_names=sorted(operator.SEQUENCES),
  checks_before=readiness(before,'source61')+common_before+[[middle.FOOTPRINT,False,'asset62 absent'],[after.FOOTPRINT,False,'automation63 absent']],
  checks_62=readiness(middle,'intermediate62')+common_after+[[middle.FOOTPRINT,True,'asset62 present'],[after.FOOTPRINT,False,'automation63 absent']],
  checks_after=readiness(after,'final63')+common_after+[[middle.FOOTPRINT,True,'asset62 present'],[after.FOOTPRINT,True,'automation63 present']],
  system_bindings_before=bindings,metadata_delta=metadata_delta,schema_policy_sha256=operator.SCHEMA_POLICY_SHA,
  source_metadata_sha256=operator.SOURCE_METADATA_SHA,direct_golden_sha256=operator.DIRECT_GOLDEN_SHA,
  sql_sha256=hashlib.sha256(sql).hexdigest(),dependencies=operator.dependencies(),
  main_sha256=hashlib.sha256(Path(operator.__file__).read_bytes()).hexdigest(),source_app_sha=source_app_sha,source_db_sha=source_db_sha)
 if target is not None:config['target']=target
 if fixture_attestation is not None:config['fixture_attestation']=fixture_attestation
 return config,sql


def bootstrap(config_sha):
 operator.require(operator.digest(config_sha),'Exact asset config digest required')
 return '''import pathlib,hashlib,json,os,sys
p=pathlib.Path('/var/lib/postgresql/lajur-release-aset63/code')
if(os.getuid(),os.getgid())!=(999,999)or not os.path.ismount('/var/lib/postgresql'):raise RuntimeError('Physical identity differs')
for d in(p.parent,p):
 if not d.is_dir()or d.is_symlink()or d.stat().st_uid!=999 or d.stat().st_mode&0o077:raise RuntimeError('Private asset namespace differs')
def checked(name,digest):
 f=p/name
 if not f.is_file()or f.is_symlink()or f.stat().st_uid!=999 or f.stat().st_mode&0o077:raise RuntimeError('Private asset source differs')
 raw=f.read_bytes()
 if hashlib.sha256(raw).hexdigest()!=digest:raise RuntimeError('Sealed asset digest differs')
 return raw
cfg=json.loads(checked('config.json','''+repr(config_sha)+'''))
EXPECTED='''+repr(operator.dependencies())+'''
if cfg['dependencies']!=EXPECTED:raise RuntimeError('Frozen asset dependency contract differs')
for name,digest in EXPECTED.items():checked(name,digest)
checked('migration0062_0063.sql',cfg['sql_sha256']);main=checked('aset63_maintenance.py',cfg['main_sha256'])
sys.path.insert(0,str(p));sys.argv=[str(p/'aset63_maintenance.py'),str(p/'config.json'),'''+repr(config_sha)+''']
exec(compile(main,sys.argv[0],'exec'),{'__name__':'__main__','__file__':sys.argv[0]})
'''


if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--sql',action='store_true',required=True);p.parse_args()
 print(migration(),end='')
