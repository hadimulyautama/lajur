"""Combined70->71->72 wrapper over the frozen four-sequence backup engine.

Source-only draft. No DB action on import; run() fails before loading the
engine until native metadata, delta, checks and SQL renderer pins are reviewed.
No dump/restore/freeze implementation is copied or replaced here.
"""
from pathlib import Path
import hashlib,json,os,re,signal,sys
import advances70_maintenance as predecessor

shared=predecessor.shared
CODE=Path('/var/lib/postgresql/lajur-release-package72/code')
PARENT70_SHA='65196af063225a53d74641a5df1008893f67fd45af70cf2529b43f2c3dab85fd'
SOURCE_MODULE=['0070_uang_muka_pembelian','611eb2aec3fb8507c195f94301559b3dcd052b437e4bac1b755385105045872f']
MODULES=[['0071_uang_pemasok','e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6'],
    ['0072_lot_fisik','5a6ad0adafa0355823a802d53e5cf75ccb94affc5e1c3fed6cfd5d9caf48e0e1']]
# Exact published metadata target of predecessor70. It is the source here.
SOURCE_METADATA='76ce619939a8d505da70656ee81f599493ea4b12832e87f02a9f85a85ad9f5b6'
TARGET_METADATA='3efc50e0665e0eeef0eb52e243498902ce4e58254cc857b41d90d8af251f6752'
DELTA_SHA='6448e40914385aa3fbda60474f19b892516ae01815a3e795d720139696e5be42'
CHECKS_BEFORE_SHA='30c7fd6a10da9a3fe174329a521f5d2018fcbb9db531df5d23d555166a5b8875'
CHECKS_AFTER_SHA='cdff4896189b30d96199d7e84f3afc68500fadd8b5b7ab7366e6253a43399203'
SQL_RENDER_SHA='aad5ace0c537e1de0eaed111a0392143f964a5963731289586e5aabd89121bee'
require=shared.require
canonical_sha=shared.canonical_sha
EMPTY_CONTEXTS=predecessor.EMPTY_CONTEXTS
FINANCIAL_TABLES=frozenset(('nomor_uang_pemasok71','dokumen_uang_pemasok71','versi_uang_pemasok71','leg_uang_pemasok71','alokasi_bayar_pemasok71'))
LOT_TABLES=frozenset(('kebijakan_lot72','peristiwa_lot72','lot_fisik72','baris_lot72','dokumen_konversi_lot72','versi_konversi_lot72','antrean_lot72'))
NEW_TABLES=FINANCIAL_TABLES|LOT_TABLES


def dependencies():
    return dict(predecessor.dependencies(),**{'advances70_maintenance.py':PARENT70_SHA})


def inherited():
    require(hashlib.sha256(Path(predecessor.__file__).read_bytes()).hexdigest()==PARENT70_SHA,'Frozen70 wrapper differs')
    require(predecessor.TARGET_METADATA==SOURCE_METADATA and predecessor.MODULE==SOURCE_MODULE,
        'Exact70 source metadata/module differs')
    return predecessor.inherited()


def pinned():
    inherited()
    return all(shared.digest(value)for value in (SOURCE_MODULE[1],*[row[1]for row in MODULES],
        SOURCE_METADATA,TARGET_METADATA,DELTA_SHA,CHECKS_BEFORE_SHA,CHECKS_AFTER_SHA,SQL_RENDER_SHA))


def state(connection,config):
    rows=[list(row)for row in connection.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi')]
    if rows==config['modules_before']:mode='SOURCE70';checks=config['checks_before']
    elif rows==config['modules_after']:mode='COMMITTED72';checks=config['checks_after']
    elif rows==config['modules_before']+[MODULES[0]]:return'INTERMEDIATE71_HOLD'
    else:return'FOREIGN_OR_PARTIAL_HOLD'
    inherited().inherited()._checks(connection,checks,mode)
    return mode


def transition(before,after):
    require(shared.digest(TARGET_METADATA)and shared.digest(DELTA_SHA),'Unpinned combined successor')
    require(shared.metadata_digest(before)==SOURCE_METADATA and shared.metadata_digest(after)==TARGET_METADATA,'Exact source/target metadata differs')
    require(len(before['tables'])==200 and len(after['tables'])==212 and set(after['tables'])==set(before['tables'])|NEW_TABLES
        and not set(before['tables'])&NEW_TABLES and len(FINANCIAL_TABLES)==5 and len(LOT_TABLES)==7,
        'Exact200-to212 table membership differs')
    require(before['tables']['migrasi_modul']['count']==67 and after['tables']['migrasi_modul']['count']==69,'Registry67-to69 differs')
    require(EMPTY_CONTEXTS<=set(before['tables']),'Private predecessor contexts missing')
    for name in EMPTY_CONTEXTS:
        require(before['tables'][name]['count']==after['tables'][name]['count']==0,'Private predecessor context not empty: '+name)
    for name,fact in before['tables'].items():
        if name!='migrasi_modul':require(after['tables'][name]==fact,'Existing facts changed: '+name)
    empty=dict(count=0,sha256=hashlib.sha256(b'').hexdigest(),order='PK')
    require(all(after['tables'][name]==empty for name in NEW_TABLES),'All12 new financial/lot tables must start empty')
    require(set(before['sequences'])==shared.SEQUENCES and before['sequences']==after['sequences'],'Four raw sequence states changed')
    require(all(before[key]==after[key]for key in('database_locale','data_hash_algorithm')),'Locale/hash contract changed')
    delta=shared.metadata_delta(before,after)
    require(set(delta)=={'definitions','acl'}and all(set(delta[key])=={'removed','added'}for key in delta),'Malformed metadata delta')
    require(canonical_sha(delta)==DELTA_SHA,'Unreviewed schema or ACL delta')
    return delta


def validate(config,sql_bytes):
    require(pinned(),'Unpinned combined72 operator')
    require(type(config)is dict and type(sql_bytes)is bytes,'Explicit configuration and SQL bytes required')
    extra={'fixture_attestation'}if config.get('kind')=='fixture'else{'target','reader72_on70_flag0_verified','featureflags0_verified','old_readers_drained','workers0_verified','operator_rehearsal_pass','source_target_restore_pass'}
    fields={'kind','status','operation','budget_seconds','rollback_min_reader','modules_before','modules_after','checks_before','checks_after','dependencies','main_sha256','sql_sha256','source_app_sha','source_db_sha','system_bindings_before'}
    require(set(config)==fields|extra,'Missing or extra operator configuration')
    require(config['kind']in('fixture','beta')and config['budget_seconds']==90 and config['rollback_min_reader']==MODULES[-1][0],'Scope/budget/minimum reader differs')
    require(type(config['operation'])is str and re.fullmatch('[0-9a-f]{32}',config['operation'])and config['operation']!='0'*32,'Fresh operation identity required')
    before,after=config['modules_before'],config['modules_after']
    require(type(before)is list and len(before)==67 and all(type(row)is list and len(row)==2 and type(row[0])is str and re.fullmatch('[0-9]{4}_[a-z0-9_]+',row[0])and shared.digest(row[1])for row in before)
        and [int(row[0][:4])for row in before]==list(range(4,71)),'Exact4..70 predecessor registry required')
    require(before[-1]==SOURCE_MODULE and after==before+MODULES,'Atomic71/72 registry successor differs')
    for key,pin in (('checks_before',CHECKS_BEFORE_SHA),('checks_after',CHECKS_AFTER_SHA)):
        require(type(config[key])is list and len(config[key])==(64 if key=='checks_before'else 67)
            and all(type(row)is list and len(row)==3 and type(row[0])is str and type(row[2])is str for row in config[key])
            and canonical_sha(config[key])==pin,'Pinned reader SQL differs')
    require(config['dependencies']==dependencies()and shared.digest(config['main_sha256'])and config['sql_sha256']==SQL_RENDER_SHA==hashlib.sha256(sql_bytes).hexdigest(),'Sealed source/payload differs')
    require(shared.commit(config['source_app_sha'])and shared.commit(config['source_db_sha']),'Exact source commits required')
    bindings=config['system_bindings_before']
    require(type(bindings)is list and bindings and all(type(row)is list and len(row)==4 for row in bindings),'Actual System bindings required')
    if config['kind']=='fixture':
        att=config['fixture_attestation']
        require(os.environ.get('LAJUR_PACKAGE72_OPERATOR_FIXTURE')=='SYNTHETIC_CORE_ONLY'and not any(key.startswith('RAILWAY_')for key in os.environ),'Owned fixture only')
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
    return dict(status='SOURCE70_OBSERVED_HOLD'if observed=='SOURCE70'else observed,
        observed_registry_state=observed,error_type=type(error).__name__,sql_must_not_be_replayed=True,
        minimum_reader=MODULES[-1][0],required_flag='0',retry_policy='NO_SQL_RETRY',
        source70_recovery_requires='separate_installer_drain_and_stable_full_source_snapshot'if observed=='SOURCE70'else None)


def callback(core,backup4,config,sql_bytes):
    def install(connection,before,out,deadline):
        require(shared.metadata_digest(before)==SOURCE_METADATA,'Source70 backup metadata differs')
        require(EMPTY_CONTEXTS<=set(before['tables'])and all(before['tables'][name]['count']==0 for name in EMPTY_CONTEXTS),'Private predecessor contexts must be empty before migration')
        bindings=core.system_bindings41(connection);security=core.system_security41(connection)
        core.record(out/'install-intent71-72.json',dict(operation=config['operation'],modules=MODULES,sql_sha256=SQL_RENDER_SHA,minimum_reader=MODULES[-1][0],source_restore_verified=True))
        try:
            env={'PATH':'/usr/bin:/bin','LC_ALL':'C.UTF-8','PGOPTIONS':'-c default_transaction_read_only=off -c lock_timeout=5000 -c statement_timeout=30000 -c jit=off -c synchronous_commit=on'}
            with(out/'migration71-72-stdout.private').open('xb')as stream:
                os.chmod(stream.name,0o600)
                core.run_pg(['/usr/lib/postgresql/18/bin/psql','-X','-w','-v','ON_ERROR_STOP=1','-h','/var/run/postgresql','-U','postgres','-d','postgres'],out,'package71_72',deadline,data=sql_bytes,stdout=stream,env=env)
            observed=state(connection,config)
        except BaseException as error:
            try:observed=state(connection,config)
            except BaseException:observed='UNKNOWN_HOLD'
            core.record(out/'commit-reconciliation72.json',recovery_receipt(observed,error))
            if observed!='COMMITTED72':raise
        require(observed=='COMMITTED72','Unexpected intermediate/foreign72 state; hold without SQL retry')
        try:
            after=core.read_snapshot(connection,deadline);delta=transition(before,after)
            require(core.system_bindings41(connection)==bindings and core.system_security41(connection)==security,'Human/System identities or membership changed')
            core.record(out/'snapshot-after.json',after);core.record(out/'metadata-delta70-to72.json',delta)
            target=out/'target72-restore';target.mkdir(mode=0o700,exist_ok=False);core.fsync_dir(out)
            shared.capacity(core,connection,target,'target72');core.check_time(deadline)
            restored,proof=backup4(connection,target,'lajur_restore_indeks32_'+config['operation'][:16]+'_target72',config['modules_after'],config['operation'],deadline,expected_tables=212)
            require(restored==after and proof.get('status')=='PASS_INTERNAL_BACKUP_RESTORE'and proof.get('tables')==212 and proof.get('sequences')==4
                and proof.get('restore_quarantined')is True,'Target72 restore differs')
            core.record(out/'target72-restore-verified.json',proof);core.check_time(deadline)
            return dict(status='PASS_ATOMIC71_72_AND_TARGET_RESTORE',modules=MODULES,minimum_reader=MODULES[-1][0],target_restore=proof)
        except BaseException as error:
            core.record(out/'committed72-hold.json',dict(status='HOLD_COMMITTED72_VERIFICATION_OR_RESTORE',error_type=type(error).__name__,minimum_reader=MODULES[-1][0],required_flag='0',sql_must_not_be_replayed=True))
            raise
    return install


def run(config,sql_bytes):
    validate(config,sql_bytes)
    require((os.getuid(),os.getgid())==(999,999)and os.path.ismount('/var/lib/postgresql'),'Mounted postgres identity required')
    core,operation,backup4=inherited().load_engine()
    inherited().inherited()._shared_namespace(core,config)
    def preflight(connection):
        core.physical(connection);require(state(connection,config)=='SOURCE70','Not exact source70; reconcile receipts without retry')
        require(core.system_bindings41(connection)==config['system_bindings_before'],'Actual System bindings differ')
        core.system_security41(connection)
        require(connection.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,),'Prepared transaction requires review')
        names=[row[0]for row in connection.execute("SELECT sequencename FROM pg_sequences WHERE schemaname='lajur'ORDER BY sequencename")]
        require(names==sorted(shared.SEQUENCES),'Source four sequence identities differ')
        for name in sorted(EMPTY_CONTEXTS):require(connection.execute('SELECT count(*)FROM lajur.'+name).fetchone()==(0,),'Private predecessor context is not empty: '+name)
        metadata={key:connection.execute(query).fetchall()for key,query in core.QUERIES.items()}
        require(shared.metadata_digest(metadata)==SOURCE_METADATA,'Unreviewed source metadata')
        shared.capacity(core,connection,CODE.parent/'runs'/config['operation'],'source70')
    return operation(CODE.parent/'runs'/config['operation'],config['operation'],config['modules_before'],callback(core,backup4,config,sql_bytes),budget_seconds=90,
        restore_name='lajur_restore_indeks32_'+config['operation'][:16]+'_source70',preflight=preflight,expected_tables=200)


def private_file(name,pin):
    require(Path(name).name==name and shared.digest(pin),'Exact sealed basename/digest required')
    path=CODE/name
    require(path.is_file()and not path.is_symlink()and path.stat().st_uid==999 and path.stat().st_nlink==1 and path.stat().st_mode&0o077==0,'Unsafe private operator file')
    raw=path.read_bytes();require(hashlib.sha256(raw).hexdigest()==pin,'Sealed file digest differs');return raw


def main():
    require(len(sys.argv)==3 and Path(sys.argv[1])==CODE/'config.json'and shared.digest(sys.argv[2]),'Exact config path/digest required')
    for path in(CODE.parent,CODE):require(path.is_dir()and not path.is_symlink()and path.stat().st_uid==999 and path.stat().st_mode&0o077==0,'Private package72 namespace differs')
    config=json.loads(private_file('config.json',sys.argv[2]))
    for name,pin in dependencies().items():private_file(name,pin)
    private_file('package72_maintenance.py',config['main_sha256'])
    data=private_file('migration0071_0072.sql',config['sql_sha256'])
    def interrupted(signum,frame):raise RuntimeError('Package72 operator interrupted; reconcile receipts before retry')
    for event in(signal.SIGHUP,signal.SIGTERM,signal.SIGINT):signal.signal(event,interrupted)
    result=run(config,data)
    require(result['status']=='PASS'and result['phase']=='COMPLETED'and result['cleanup']['status']=='UNFROZEN'
        and result['backup']['tables']==200 and result['backup']['sequences']==4
        and result['callback']['status']=='PASS_ATOMIC71_72_AND_TARGET_RESTORE','Source200/target212 restores and owned cleanup required')
    print(json.dumps(dict(status=result['status'],operation=config['operation'],source_restore=result['backup']['status'],target_restore=result['callback']['target_restore']['status'],cleanup=result['cleanup']['status'],minimum_reader=MODULES[-1][0]),sort_keys=True))


if __name__=='__main__':main()
