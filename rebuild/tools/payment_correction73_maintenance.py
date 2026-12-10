"""Correction72->73 adapter over the frozen four-sequence backup engine.

Source-only draft. No DB action on import; run() fails before loading the
engine until native metadata, delta, checks and SQL renderer pins are reviewed.
No dump/restore/freeze implementation is copied or replaced here.
"""
from pathlib import Path
import hashlib,json,os,re,signal,sys
import package72_maintenance as predecessor

shared=predecessor.shared
CODE=Path('/var/lib/postgresql/lajur-release-payment73/code')
PARENT72_SHA='e5be1b9caa57a472224a64bcafc547e39f93e24a0d27ef69f74ce23942350a9d'
SOURCE_MODULE=['0072_lot_fisik', '12cb15cffbc9618109742d7a35491b84011f7e48bbb08a735bb84839a73aa0fc']
MODULES=[['0073_koreksi_pembayaran_tunggal', 'b2e300d9ed14e26147b02bff8231fc5073c444a301b02aa7a46699b31c6b04cf']]
# Exact published metadata target of predecessor72. It is the source here.
SOURCE_METADATA='8b020488cc7583ac14342232dddf8044d1e6c3938fb47d68b0c090711469a61a'
TARGET_METADATA='7d4d9ff2db61e14fd881a3b7f73f189b8a364c2f86b78256fd5ee4b51ea68adb'
DELTA_SHA='059bd3247d03cee377c6b2e8fd6b3af3676709c1e7f8adf1d28a48d130c6b54b'
CHECKS_BEFORE_SHA='7ea39da3917bb6663709a5a010b7c0f4eb40144d2ab9dc637539992b413357d7'
CHECKS_AFTER_SHA='8e9d474974c811302055f47005dce61d7ec1f3123b164a783d6c64f5951b32a0'
SQL_RENDER_SHA='263f67a49908e7fd75393e3fbe3b2a60b32577a3c5411e12796a048a9c3a2e82'
require=shared.require
canonical_sha=shared.canonical_sha
EMPTY_CONTEXTS=predecessor.EMPTY_CONTEXTS
NEW_TABLES=frozenset(('koreksi_pembayaran73',))


def dependencies():
    return dict(predecessor.dependencies(),**{'package72_maintenance.py':PARENT72_SHA})


def inherited():
    require(hashlib.sha256(Path(predecessor.__file__).read_bytes()).hexdigest()==PARENT72_SHA,'Frozen72 wrapper differs')
    require(predecessor.TARGET_METADATA==SOURCE_METADATA and predecessor.MODULES[-1]==SOURCE_MODULE,
        'Exact72 source metadata/module differs')
    return predecessor.inherited()


def pinned():
    inherited()
    return all(shared.digest(value)for value in (SOURCE_MODULE[1],*[row[1]for row in MODULES],
        SOURCE_METADATA,TARGET_METADATA,DELTA_SHA,CHECKS_BEFORE_SHA,CHECKS_AFTER_SHA,SQL_RENDER_SHA))


def state(connection,config):
    rows=[list(row)for row in connection.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi')]
    if rows==config['modules_before']:mode='SOURCE72';checks=config['checks_before']
    elif rows==config['modules_after']:mode='COMMITTED73';checks=config['checks_after']
    else:return'FOREIGN_OR_PARTIAL_HOLD'
    inherited().inherited()._checks(connection,checks,mode)
    return mode


def transition(before,after):
    require(shared.digest(TARGET_METADATA)and shared.digest(DELTA_SHA),'Unpinned combined successor')
    require(shared.metadata_digest(before)==SOURCE_METADATA and shared.metadata_digest(after)==TARGET_METADATA,'Exact source/target metadata differs')
    require(len(before['tables'])==212 and len(after['tables'])==213 and set(after['tables'])==set(before['tables'])|NEW_TABLES
        and not set(before['tables'])&NEW_TABLES,
        'Exact212-to213 table membership differs')
    require(before['tables']['migrasi_modul']['count']==69 and after['tables']['migrasi_modul']['count']==70,'Registry69-to70 differs')
    require(EMPTY_CONTEXTS<=set(before['tables']),'Private predecessor contexts missing')
    for name in EMPTY_CONTEXTS:
        require(before['tables'][name]['count']==after['tables'][name]['count']==0,'Private predecessor context not empty: '+name)
    for name,fact in before['tables'].items():
        if name!='migrasi_modul':require(after['tables'][name]==fact,'Existing facts changed: '+name)
    empty=dict(count=0,sha256=hashlib.sha256(b'').hexdigest(),order='PK')
    require(all(after['tables'][name]==empty for name in NEW_TABLES),'New correction audit table must start empty')
    require(set(before['sequences'])==shared.SEQUENCES and before['sequences']==after['sequences'],'Four raw sequence states changed')
    require(all(before[key]==after[key]for key in('database_locale','data_hash_algorithm')),'Locale/hash contract changed')
    delta=shared.metadata_delta(before,after)
    require(set(delta)=={'definitions','acl'}and all(set(delta[key])=={'removed','added'}for key in delta),'Malformed metadata delta')
    require(canonical_sha(delta)==DELTA_SHA,'Unreviewed schema or ACL delta')
    return delta


def validate(config,sql_bytes):
    require(pinned(),'Unpinned correction73 operator')
    require(type(config)is dict and type(sql_bytes)is bytes,'Explicit configuration and SQL bytes required')
    extra={'fixture_attestation'}if config.get('kind')=='fixture'else{'target','reader73_on72_flag0_verified','featureflags0_verified','old_readers_drained','workers0_verified','operator_rehearsal_pass','source_target_restore_pass'}
    fields={'kind','status','operation','budget_seconds','rollback_min_reader','modules_before','modules_after','checks_before','checks_after','dependencies','main_sha256','sql_sha256','source_app_sha','source_db_sha','system_bindings_before'}
    require(set(config)==fields|extra,'Missing or extra operator configuration')
    require(config['kind']in('fixture','beta')and config['budget_seconds']==90 and config['rollback_min_reader']==MODULES[-1][0],'Scope/budget/minimum reader differs')
    require(type(config['operation'])is str and re.fullmatch('[0-9a-f]{32}',config['operation'])and config['operation']!='0'*32,'Fresh operation identity required')
    before,after=config['modules_before'],config['modules_after']
    require(type(before)is list and len(before)==69 and all(type(row)is list and len(row)==2 and type(row[0])is str and re.fullmatch('[0-9]{4}_[a-z0-9_]+',row[0])and shared.digest(row[1])for row in before)
        and [int(row[0][:4])for row in before]==list(range(4,73)),'Exact4..72 predecessor registry required')
    require(before[-1]==SOURCE_MODULE and after==before+MODULES,'Atomic73 registry successor differs')
    for key,pin in (('checks_before',CHECKS_BEFORE_SHA),('checks_after',CHECKS_AFTER_SHA)):
        require(type(config[key])is list and len(config[key])==(67 if key=='checks_before'else 69)
            and all(type(row)is list and len(row)==3 and type(row[0])is str and type(row[2])is str for row in config[key])
            and canonical_sha(config[key])==pin,'Pinned reader SQL differs')
    require(config['dependencies']==dependencies()and shared.digest(config['main_sha256'])and config['sql_sha256']==SQL_RENDER_SHA==hashlib.sha256(sql_bytes).hexdigest(),'Sealed source/payload differs')
    require(shared.commit(config['source_app_sha'])and shared.commit(config['source_db_sha']),'Exact source commits required')
    bindings=config['system_bindings_before']
    require(type(bindings)is list and bindings and all(type(row)is list and len(row)==4 for row in bindings),'Actual System bindings required')
    if config['kind']=='fixture':
        att=config['fixture_attestation']
        require(os.environ.get('LAJUR_PAYMENT73_OPERATOR_FIXTURE')=='SYNTHETIC_CORE_ONLY'and not any(key.startswith('RAILWAY_')for key in os.environ),'Owned fixture only')
        require(type(att)is dict and att.get('status')=='ATTESTED_OWNED_SYNTHETIC_CONTAINER'and att.get('owner')=='root'and att.get('network_mode')=='none'
            and shared.digest(att.get('container_id'))and att.get('image_id')=='sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8','Frozen fixture attestation differs; adapter requires separate review')
    else:
        require(config['status']=='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW','Beta not sealed')
        target=config['target']
        require(type(target)is dict and set(target)==set(shared.SCOPE)|{'RAILWAY_DEPLOYMENT_ID'}and all(target[key]==value for key,value in shared.SCOPE.items())
            and all(os.environ.get(key)==value for key,value in target.items()),'Exact Beta target differs')
        require(re.fullmatch('[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}',target['RAILWAY_DEPLOYMENT_ID'])
            and os.getenv('RAILWAY_GIT_COMMIT_SHA')==config['source_db_sha'],'Exact DB reader deployment differs')
        require(all(config[key]is True for key in extra-{'target'}),'Reader/feature0/drain/restore/QA gates incomplete')


def recovery_receipt(observed,error):
    return dict(status='SOURCE72_OBSERVED_HOLD'if observed=='SOURCE72'else observed,
        observed_registry_state=observed,error_type=type(error).__name__,sql_must_not_be_replayed=True,
        minimum_reader=MODULES[-1][0],required_flag='0',retry_policy='NO_SQL_RETRY',
        source72_recovery_requires='separate_installer_drain_and_stable_full_source_snapshot'if observed=='SOURCE72'else None)


def callback(core,backup4,config,sql_bytes):
    def install(connection,before,out,deadline):
        require(shared.metadata_digest(before)==SOURCE_METADATA,'Source72 backup metadata differs')
        require(EMPTY_CONTEXTS<=set(before['tables'])and all(before['tables'][name]['count']==0 for name in EMPTY_CONTEXTS),'Private predecessor contexts must be empty before migration')
        bindings=core.system_bindings41(connection);security=core.system_security41(connection)
        core.record(out/'install-intent73.json',dict(operation=config['operation'],modules=MODULES,sql_sha256=SQL_RENDER_SHA,minimum_reader=MODULES[-1][0],source_restore_verified=True))
        try:
            env={'PATH':'/usr/bin:/bin','LC_ALL':'C.UTF-8','PGOPTIONS':'-c default_transaction_read_only=off -c lock_timeout=5000 -c statement_timeout=30000 -c jit=off -c synchronous_commit=on'}
            with(out/'migration73-stdout.private').open('xb')as stream:
                os.chmod(stream.name,0o600)
                core.run_pg(['/usr/lib/postgresql/18/bin/psql','-X','-w','-v','ON_ERROR_STOP=1','-h','/var/run/postgresql','-U','postgres','-d','postgres'],out,'payment73',deadline,data=sql_bytes,stdout=stream,env=env)
            observed=state(connection,config)
        except BaseException as error:
            try:observed=state(connection,config)
            except BaseException:observed='UNKNOWN_HOLD'
            core.record(out/'commit-reconciliation73.json',recovery_receipt(observed,error))
            if observed!='COMMITTED73':raise
        require(observed=='COMMITTED73','Unexpected foreign73 state; hold without SQL retry')
        try:
            after=core.read_snapshot(connection,deadline);delta=transition(before,after)
            require(core.system_bindings41(connection)==bindings and core.system_security41(connection)==security,'Human/System identities or membership changed')
            core.record(out/'snapshot-after.json',after);core.record(out/'metadata-delta72-to73.json',delta)
            target=out/'target73-restore';target.mkdir(mode=0o700,exist_ok=False);core.fsync_dir(out)
            shared.capacity(core,connection,target,'target73');core.check_time(deadline)
            restored,proof=backup4(connection,target,'lajur_restore_indeks32_'+config['operation'][:16]+'_target73',config['modules_after'],config['operation'],deadline,expected_tables=213)
            require(restored==after and proof.get('status')=='PASS_INTERNAL_BACKUP_RESTORE'and proof.get('tables')==213 and proof.get('sequences')==4
                and proof.get('restore_quarantined')is True,'Target73 restore differs')
            core.record(out/'target73-restore-verified.json',proof);core.check_time(deadline)
            return dict(status='PASS_ATOMIC73_AND_TARGET_RESTORE',modules=MODULES,minimum_reader=MODULES[-1][0],target_restore=proof)
        except BaseException as error:
            core.record(out/'committed73-hold.json',dict(status='HOLD_COMMITTED73_VERIFICATION_OR_RESTORE',error_type=type(error).__name__,minimum_reader=MODULES[-1][0],required_flag='0',sql_must_not_be_replayed=True))
            raise
    return install


def run(config,sql_bytes):
    validate(config,sql_bytes)
    require((os.getuid(),os.getgid())==(999,999)and os.path.ismount('/var/lib/postgresql'),'Mounted postgres identity required')
    core,operation,backup4=inherited().load_engine()
    inherited().inherited()._shared_namespace(core,config)
    def preflight(connection):
        core.physical(connection);require(state(connection,config)=='SOURCE72','Not exact source72; reconcile receipts without retry')
        require(core.system_bindings41(connection)==config['system_bindings_before'],'Actual System bindings differ')
        core.system_security41(connection)
        require(connection.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,),'Prepared transaction requires review')
        names=[row[0]for row in connection.execute("SELECT sequencename FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename")]
        require(names==sorted(shared.SEQUENCES),'Source four sequence identities differ')
        for name in sorted(EMPTY_CONTEXTS):require(connection.execute('SELECT count(*)FROM lajur.'+name).fetchone()==(0,),'Private predecessor context is not empty: '+name)
        metadata={key:connection.execute(query).fetchall()for key,query in core.QUERIES.items()}
        require(shared.metadata_digest(metadata)==SOURCE_METADATA,'Unreviewed source metadata')
        shared.capacity(core,connection,CODE.parent/'runs'/config['operation'],'source72')
    return operation(CODE.parent/'runs'/config['operation'],config['operation'],config['modules_before'],callback(core,backup4,config,sql_bytes),budget_seconds=90,
        restore_name='lajur_restore_indeks32_'+config['operation'][:16]+'_source72',preflight=preflight,expected_tables=212)


def private_file(name,pin):
    require(Path(name).name==name and shared.digest(pin),'Exact sealed basename/digest required')
    path=CODE/name
    require(path.is_file()and not path.is_symlink()and path.stat().st_uid==999 and path.stat().st_nlink==1 and path.stat().st_mode&0o077==0,'Unsafe private operator file')
    raw=path.read_bytes();require(hashlib.sha256(raw).hexdigest()==pin,'Sealed file digest differs');return raw


def main():
    require(len(sys.argv)==3 and Path(sys.argv[1])==CODE/'config.json'and shared.digest(sys.argv[2]),'Exact config path/digest required')
    for path in(CODE.parent,CODE):require(path.is_dir()and not path.is_symlink()and path.stat().st_uid==999 and path.stat().st_mode&0o077==0,'Private payment73 namespace differs')
    config=json.loads(private_file('config.json',sys.argv[2]))
    for name,pin in dependencies().items():private_file(name,pin)
    private_file('payment_correction73_maintenance.py',config['main_sha256'])
    data=private_file('migration0073.sql',config['sql_sha256'])
    def interrupted(signum,frame):raise RuntimeError('Payment73 operator interrupted; reconcile receipts before retry')
    for event in(signal.SIGHUP,signal.SIGTERM,signal.SIGINT):signal.signal(event,interrupted)
    result=run(config,data)
    require(result['status']=='PASS'and result['phase']=='COMPLETED'and result['cleanup']['status']=='UNFROZEN'
        and result['backup']['tables']==212 and result['backup']['sequences']==4
        and result['callback']['status']=='PASS_ATOMIC73_AND_TARGET_RESTORE','Source212/target213 restores and owned cleanup required')
    print(json.dumps(dict(status=result['status'],operation=config['operation'],source_restore=result['backup']['status'],target_restore=result['callback']['target_restore']['status'],cleanup=result['cleanup']['status'],minimum_reader=MODULES[-1][0]),sort_keys=True))


if __name__=='__main__':main()
