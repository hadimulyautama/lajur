"""Sealed dp45 callback over the unchanged, rehearsed maintenance core.

Importing this module never contacts PostgreSQL. Beta use requires an exact sealed
configuration, compatible-reader/drain evidence and a fixture-derived metadata
transition. The fixture mode is accepted only inside the disposable CI service.
"""
import hashlib,json,os,pathlib,re,signal,sys
from types import SimpleNamespace
CODE=pathlib.Path('/var/lib/postgresql/lajur-release-dp45/code')
SCOPE={'RAILWAY_PROJECT_ID':'5518c07b-e1c9-4876-ae5c-89ac304ca476','RAILWAY_ENVIRONMENT_ID':'d88245f4-e0cc-4040-83ea-4ea6406ff50b','RAILWAY_SERVICE_ID':'83038144-9a2f-47f7-9644-7346cea62ea6','RAILWAY_VOLUME_NAME':'lajur-postgres-beta-volume','RAILWAY_VOLUME_MOUNT_PATH':'/var/lib/postgresql','PGDATA':'/var/lib/postgresql/18/docker'}
NEW_TABLES={'nomor_dp_pemesanan45','dp_pemesanan45','versi_dp_pemesanan45','reservasi_dp_pemesanan45'}
MODULE=['0045_dp_pemesanan', 'ea7d72053c3628f9bbac3efa5f6005543747c7c2aab3cc6b65a0422213e8a7da']
SQL_RENDER_SHA='e28888e6525194d81b272dadf7b153801ef4ed235cc77cee4f3631b28acb3096'
CORE_SHA='50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14'
_core_path=pathlib.Path(__file__).with_name('maintenance_core.py')
if _core_path.is_symlink()or not _core_path.is_file():raise RuntimeError('Unsafe shared core source')
_core_bytes=_core_path.read_bytes()
if hashlib.sha256(_core_bytes).hexdigest()!=CORE_SHA:raise RuntimeError('Shared core source differs before execution')
_core_namespace={'__name__':'lajur_verified_shared_core45','__file__':str(_core_path)}
exec(compile(_core_bytes,str(_core_path),'exec'),_core_namespace)
core=SimpleNamespace(**_core_namespace)



def require(ok,message):
    if not ok:raise core.MaintenanceStopped(message)

def private_file(name,digest):
    require(re.fullmatch('[0-9a-f]{64}',digest)is not None,'Invalid sealed digest')
    p=CODE/name
    require(p.parent==CODE and not p.is_symlink()and p.is_file()and p.stat().st_uid==os.getuid()and not p.stat().st_mode&0o077,'Unsafe sealed file')
    data=p.read_bytes();require(hashlib.sha256(data).hexdigest()==digest,'Sealed source changed')
    return data

def transition(before,after,expected_delta=None,*,allow_golden=False):
    require(len(before['tables'])==106 and len(after['tables'])==110,'Expected106 to110 tables')
    require(set(after['tables'])-set(before['tables'])==NEW_TABLES and not set(before['tables'])-set(after['tables']),'Unexpected table transition')
    require(before['tables']['migrasi_modul']['count']==41 and after['tables']['migrasi_modul']['count']==42,'Expected41 to42 registry rows')
    for name,value in before['tables'].items():
        if name!='migrasi_modul':require(value==after['tables'][name],'Legacy source rows changed: '+name)
    for name in NEW_TABLES:
        require(after['tables'][name]['count']==0 and after['tables'][name]['sha256']==hashlib.sha256(b'').hexdigest(),'New quote table is not empty')
    for key in ('sequences','database_locale','data_hash_algorithm'):
        require(before[key]==after[key],'Sequence/locale/hash contract changed')
    require(len(after['sequences'])==3,'Expected3 retained sequences')
    delta={part:{'removed':[x for x in before[part]if x not in after[part]],'added':[x for x in after[part]if x not in before[part]]}for part in('definitions','acl')}
    if expected_delta is None:require(allow_golden,'Reviewed metadata transition is required')
    else:require(delta==expected_delta,'Unexpected metadata transition')
    return delta

def callback(config,sql_bytes):
    operation=config['operation'];fixture=config['kind']=='fixture'
    def install(c,before,out,deadline):
        bindings=core.system_bindings41(c);security=core.system_security41(c)
        if fixture and config.get('fixture_signal_before_migration')is True:
            core.record(out/'fixture-signal-intent.json',dict(operation=operation,signal='SIGTERM',phase='AFTER_BACKUP_BEFORE_SQL'))
            os.kill(os.getpid(),signal.SIGTERM)
            raise core.MaintenanceStopped('Fixture signal handler did not stop callback')
        core.record(out/'migration-intent.json',dict(operation=operation,sql_sha256=config['sql_sha256'],module=MODULE))
        env={'PATH':'/usr/bin:/bin','PGOPTIONS':'-c default_transaction_read_only=off -c lock_timeout=5000 -c statement_timeout=30000','LC_ALL':'C.UTF-8'}
        with(out/'migration-stdout.private').open('xb')as stream:
            os.chmod(stream.name,0o600)
            core.run_pg(['/usr/lib/postgresql/18/bin/psql','-X','-w','-v','ON_ERROR_STOP=1','-h','/var/run/postgresql','-U','postgres','-d','postgres'],out,'migration45',deadline,data=sql_bytes,stdout=stream,env=env)
        require([list(x)for x in c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi')]==config['modules_before']+[MODULE],'Registry41 to42 differs')
        for query,expected,label in config['checks_after']:
            require(c.execute(query).fetchone()==(expected,),'After45 readiness differs: '+label)
        require(core.system_bindings41(c)==bindings and core.system_security41(c)==security,'System binding/security changed')
        after=core.read_snapshot(c,deadline)
        golden=transition(before,after,config.get('metadata_delta'),allow_golden=fixture)
        core.record(out/'metadata-transition45.json',golden);core.record(out/'snapshot-after.json',after)
        proof=dict(status='PASS_SCHEMA45',operation=operation,tables_before=106,tables_after=110,old_nonregistry_tables_unchanged=105,new_tables_empty=sorted(NEW_TABLES),sequences_retained=3,system_bindings_unchanged=True,reader45_ready=True,module=MODULE)
        core.record(out/'migration-verified.json',proof);return proof
    return install

def run(config,sql_bytes):
    fixture=config.get('kind')=='fixture';operation=config.get('operation','')
    require(config.get('kind')in('fixture','beta')and re.fullmatch('[0-9a-f]{32}',operation)is not None,'Invalid operation/kind')
    require(config.get('core_sha256')==CORE_SHA,'Shared maintenance core identity differs')
    require(config.get('module_after')==MODULE and config.get('budget_seconds')==90,'Unreviewed release contract')
    require(len(config['modules_before'])==41 and[int(v[:4])for v,h in config['modules_before']]==list(range(4,45)),'Require exact41 prior module versions')
    require(config['sql_sha256']==SQL_RENDER_SHA and hashlib.sha256(sql_bytes).hexdigest()==SQL_RENDER_SHA,'Official SQL render differs')
    if fixture:
        require(os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('LAJUR_DP_QA_FIXTURE')=='DP45_CORE_ONLY'and not any(k.startswith('RAILWAY_')for k in os.environ),'Fixture mode requires isolated CI; no Railway context')
    else:
        require('fixture_signal_before_migration'not in config,'Fixture interruption switch forbidden on Beta')
        require(config.get('status')=='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW','Beta bundle is not sealed')
        target=config['target'];require(set(target)==set(SCOPE)|{'RAILWAY_DEPLOYMENT_ID'}and all(target[k]==v for k,v in SCOPE.items())and all(os.environ.get(k)==v for k,v in target.items()),'Exact Beta target differs')
        require(config.get('metadata_delta')is not None and config.get('reader45_workers0_drained')is True and config.get('operator45_rehearsal_pass')is True,'Beta promotion evidence missing')
    require((os.getuid(),os.getgid())==(999,999)and os.path.ismount('/var/lib/postgresql'),'Mounted PostgreSQL identity required')
    def preflight(c):
        core.physical(c)
        require(core.system_bindings41(c)==config['system_bindings_before'],'Actual System bindings differ')
        core.system_security41(c)
        require(c.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,),'Prepared transactions need separate review')
        for query,expected,label in config['checks_before']:
            require(c.execute(query).fetchone()==(expected,),'Before44 readiness differs: '+label)
    return core.frozen_operation(CODE.parent/'runs'/operation,operation,config['modules_before'],callback(config,sql_bytes),budget_seconds=90,restore_name='lajur_restore_indeks32_'+operation[:16],preflight=preflight,expected_tables=106)

def main():
    for directory in(CODE.parent,CODE):
        require(not directory.is_symlink()and directory.is_dir()and directory.stat().st_uid==os.getuid()and not directory.stat().st_mode&0o077,'Private45 namespace differs')
    require(len(sys.argv)==3 and pathlib.Path(sys.argv[1])==CODE/'config.json','Expected sealed45 configuration')
    config=json.loads(private_file('config.json',sys.argv[2]))
    private_file('maintenance_core.py',config['core_sha256']);private_file('dp_pemesanan_maintenance.py',config['main_sha256'])
    sql_bytes=private_file('migration0045.sql',config['sql_sha256'])
    def interrupted(signum,frame):raise core.MaintenanceStopped('Operator45 interrupted')
    for event in(signal.SIGHUP,signal.SIGTERM,signal.SIGINT):signal.signal(event,interrupted)
    result=run(config,sql_bytes)
    print(json.dumps(dict(status=result['status'],phase=result['phase'],operation=config['operation'],backup=result['backup']['status'],migration=result['callback']['status'],cleanup=result['cleanup']['status'])))
if __name__=='__main__':main()
