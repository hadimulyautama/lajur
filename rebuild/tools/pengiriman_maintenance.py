"""Sealed shipment46 callback over the unchanged, rehearsed maintenance core.

Importing this module never contacts PostgreSQL. Beta use requires an exact sealed
configuration, compatible-reader/drain evidence and a fixture-derived metadata
transition. The fixture mode is accepted only inside the disposable CI service.
"""
import hashlib,json,os,pathlib,re,signal,sys
from types import SimpleNamespace
CODE=pathlib.Path('/var/lib/postgresql/lajur-release-pengiriman46/code')
SCOPE={'RAILWAY_PROJECT_ID':'5518c07b-e1c9-4876-ae5c-89ac304ca476','RAILWAY_ENVIRONMENT_ID':'d88245f4-e0cc-4040-83ea-4ea6406ff50b','RAILWAY_SERVICE_ID':'83038144-9a2f-47f7-9644-7346cea62ea6','RAILWAY_VOLUME_NAME':'lajur-postgres-beta-volume','RAILWAY_VOLUME_MOUNT_PATH':'/var/lib/postgresql','PGDATA':'/var/lib/postgresql/18/docker'}
NEW_TABLES={'nomor_pengiriman46','pengiriman46','versi_pengiriman46','reservasi_pengiriman46'}
MODULE=['0046_pengiriman', '153dd4c07dbb75e576adab07df1e797c527170b8e41cafea9bfdd30162ed74d7']
SQL_RENDER_SHA='fe110b113d30952b9c531bc8e0f98bec9309a49969e0e9471693497185f55659'
CORE_SHA='50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14'
_core_path=pathlib.Path(__file__).with_name('maintenance_core.py')
if _core_path.is_symlink()or not _core_path.is_file():raise RuntimeError('Unsafe shared core source')
_core_bytes=_core_path.read_bytes()
if hashlib.sha256(_core_bytes).hexdigest()!=CORE_SHA:raise RuntimeError('Shared core source differs before execution')
_core_namespace={'__name__':'lajur_verified_shared_core46','__file__':str(_core_path)}
exec(compile(_core_bytes,str(_core_path),'exec'),_core_namespace)
core=SimpleNamespace(**_core_namespace)



def pinned():
    return len(NEW_TABLES)==4 and all(re.fullmatch('[0-9a-f]{64}',v)is not None and v!='0'*64 for v in(MODULE[1],SQL_RENDER_SHA))

def require(ok,message):
    if not ok:raise core.MaintenanceStopped(message)

def private_file(name,digest):
    require(re.fullmatch('[0-9a-f]{64}',digest)is not None,'Invalid sealed digest')
    p=CODE/name
    require(p.parent==CODE and not p.is_symlink()and p.is_file()and p.stat().st_uid==os.getuid()and not p.stat().st_mode&0o077,'Unsafe sealed file')
    data=p.read_bytes();require(hashlib.sha256(data).hexdigest()==digest,'Sealed source changed')
    return data

def transition(before,after,expected_delta=None,*,allow_golden=False):
    require(len(before['tables'])==110 and len(after['tables'])==114,'Expected110 to114 tables')
    require(set(after['tables'])-set(before['tables'])==NEW_TABLES and not set(before['tables'])-set(after['tables']),'Unexpected table transition')
    require(before['tables']['migrasi_modul']['count']==42 and after['tables']['migrasi_modul']['count']==43,'Expected42 to43 registry rows')
    for name,value in before['tables'].items():
        if name!='migrasi_modul':require(value==after['tables'][name],'Legacy source rows changed: '+name)
    for name in NEW_TABLES:
        require(after['tables'][name]['count']==0 and after['tables'][name]['sha256']==hashlib.sha256(b'').hexdigest(),'New shipment table is not empty')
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
            core.run_pg(['/usr/lib/postgresql/18/bin/psql','-X','-w','-v','ON_ERROR_STOP=1','-h','/var/run/postgresql','-U','postgres','-d','postgres'],out,'migration46',deadline,data=sql_bytes,stdout=stream,env=env)
        require([list(x)for x in c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi')]==config['modules_before']+[MODULE],'Registry42 to43 differs')
        for query,expected,label in config['checks_after']:
            require(c.execute(query).fetchone()==(expected,),'After46 readiness differs: '+label)
        require(core.system_bindings41(c)==bindings and core.system_security41(c)==security,'System binding/security changed')
        after=core.read_snapshot(c,deadline)
        golden=transition(before,after,config.get('metadata_delta'),allow_golden=fixture)
        core.record(out/'metadata-transition46.json',golden);core.record(out/'snapshot-after.json',after)
        proof=dict(status='PASS_SCHEMA46',operation=operation,tables_before=110,tables_after=114,old_nonregistry_tables_unchanged=109,new_tables_empty=sorted(NEW_TABLES),sequences_retained=3,system_bindings_unchanged=True,reader46_ready=True,module=MODULE,rollback_min_reader=MODULE[0])
        core.record(out/'migration-verified.json',proof);return proof
    return install

def run(config,sql_bytes):
    require(pinned(),'Shipment46 SQL/render pins are not reviewed')
    fixture=config.get('kind')=='fixture';operation=config.get('operation','')
    require(config.get('kind')in('fixture','beta')and re.fullmatch('[0-9a-f]{32}',operation)is not None,'Invalid operation/kind')
    require(config.get('core_sha256')==CORE_SHA,'Shared maintenance core identity differs')
    require(config.get('module_after')==MODULE and config.get('budget_seconds')==90 and config.get('rollback_min_reader')==MODULE[0],'Unreviewed release/rollback contract')
    require(len(config['modules_before'])==42 and[int(v[:4])for v,h in config['modules_before']]==list(range(4,46)),'Require exact42 prior module versions')
    require(config['sql_sha256']==SQL_RENDER_SHA and hashlib.sha256(sql_bytes).hexdigest()==SQL_RENDER_SHA,'Official SQL render differs')
    if fixture:
        require(os.environ.get('GITHUB_ACTIONS')=='true'and os.environ.get('LAJUR_PENGIRIMAN_QA_FIXTURE')=='PENGIRIMAN46_CORE_ONLY'and not any(k.startswith('RAILWAY_')for k in os.environ),'Fixture mode requires isolated CI; no Railway context')
    else:
        require('fixture_signal_before_migration'not in config,'Fixture interruption switch forbidden on Beta')
        require(config.get('status')=='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW','Beta bundle is not sealed')
        target=config['target'];require(set(target)==set(SCOPE)|{'RAILWAY_DEPLOYMENT_ID'}and all(target[k]==v for k,v in SCOPE.items())and all(os.environ.get(k)==v for k,v in target.items()),'Exact Beta target differs')
        require(config.get('metadata_delta')is not None and config.get('reader46_workers0_drained')is True and config.get('operator46_rehearsal_pass')is True,'Beta promotion evidence missing')
    require((os.getuid(),os.getgid())==(999,999)and os.path.ismount('/var/lib/postgresql'),'Mounted PostgreSQL identity required')
    def preflight(c):
        core.physical(c)
        require(core.system_bindings41(c)==config['system_bindings_before'],'Actual System bindings differ')
        core.system_security41(c)
        require(c.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,),'Prepared transactions need separate review')
        for query,expected,label in config['checks_before']:
            require(c.execute(query).fetchone()==(expected,),'Before45 readiness differs: '+label)
    return core.frozen_operation(CODE.parent/'runs'/operation,operation,config['modules_before'],callback(config,sql_bytes),budget_seconds=90,restore_name='lajur_restore_indeks32_'+operation[:16],preflight=preflight,expected_tables=110)

def main():
    for directory in(CODE.parent,CODE):
        require(not directory.is_symlink()and directory.is_dir()and directory.stat().st_uid==os.getuid()and not directory.stat().st_mode&0o077,'Private46 namespace differs')
    require(len(sys.argv)==3 and pathlib.Path(sys.argv[1])==CODE/'config.json','Expected sealed46 configuration')
    config=json.loads(private_file('config.json',sys.argv[2]))
    private_file('maintenance_core.py',config['core_sha256']);private_file('pengiriman_maintenance.py',config['main_sha256'])
    sql_bytes=private_file('migration0046.sql',config['sql_sha256'])
    def interrupted(signum,frame):raise core.MaintenanceStopped('Operator46 interrupted')
    for event in(signal.SIGHUP,signal.SIGTERM,signal.SIGINT):signal.signal(event,interrupted)
    result=run(config,sql_bytes)
    print(json.dumps(dict(status=result['status'],phase=result['phase'],operation=config['operation'],backup=result['backup']['status'],migration=result['callback']['status'],cleanup=result['cleanup']['status'])))
if __name__=='__main__':main()
