"""Sales56 adapter over the unchanged shared backup/freeze/restore core.

Render/source and catalogue transition pins remain closed until exact fixture QA.
Imports perform no PostgreSQL operation. Only sealed operator configuration can
reach a verified target; internal Sales functions never receive caller grants.
"""
import hashlib,json,os,pathlib,re,signal,sys
from types import SimpleNamespace
CODE=pathlib.Path('/var/lib/postgresql/lajur-release-penjualan56/code')
SCOPE={'RAILWAY_PROJECT_ID':'5518c07b-e1c9-4876-ae5c-89ac304ca476','RAILWAY_ENVIRONMENT_ID':'d88245f4-e0cc-4040-83ea-4ea6406ff50b','RAILWAY_SERVICE_ID':'83038144-9a2f-47f7-9644-7346cea62ea6','RAILWAY_VOLUME_NAME':'lajur-postgres-beta-volume','RAILWAY_VOLUME_MOUNT_PATH':'/var/lib/postgresql','PGDATA':'/var/lib/postgresql/18/docker'}
MODULE=['0056_penjualan_entrypoint','2c9fcf03e6772fd5eacbc789a7a12889af7931f3e245d84ad0b3435f10edc179']
SQL_RENDER_SHA='fe3e5a8887d0bfaf14238b74ec76926c265b1e9dfa888de877a5b013bcea96a1'
CORE_SHA='50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14'
NEW_TABLES={'akar_penjualan47','alokasi_dp_penjualan47','atribusi_alokasi_dp47','atribusi_pajak_dp47','atribusi_penerimaan47','atribusi_refund_penjualan47','cakupan_pajak_penyerahan47','gerakan_penjualan47','item_retur_penjualan47','item_tagihan_barang47','kaki_jurnal_penjualan47','komposisi_penjualan47','nomor_penjualan47','pemakaian_cakupan_dp47','penerimaan_penjualan47','peristiwa_penjualan47','refund_penjualan47','reservasi_penjualan47','retur_penjualan47','sasaran_piutang47','sumber_dana47','sumber_penyerahan47','tagihan_barang47'}
_core_path=pathlib.Path(__file__).with_name('maintenance_core.py')
if _core_path.is_symlink()or not _core_path.is_file():raise RuntimeError('Unsafe shared core source')
_core_bytes=_core_path.read_bytes()
if hashlib.sha256(_core_bytes).hexdigest()!=CORE_SHA:raise RuntimeError('Shared core source differs before execution')
_core_namespace={'__name__':'lajur_verified_shared_core56','__file__':str(_core_path)}
exec(compile(_core_bytes,str(_core_path),'exec'),_core_namespace)
core=SimpleNamespace(**_core_namespace)


def require(ok,message):
    if not ok:raise core.MaintenanceStopped(message)


def pinned():
    return len(NEW_TABLES)==23 and re.fullmatch('[0-9a-f]{64}',SQL_RENDER_SHA)is not None and SQL_RENDER_SHA!='0'*64


def private_file(name,digest):
    require(re.fullmatch('[0-9a-f]{64}',digest)is not None,'Invalid sealed digest')
    p=CODE/name
    require(p.parent==CODE and not p.is_symlink()and p.is_file()and p.stat().st_uid==os.getuid()and not p.stat().st_mode&0o077,'Unsafe sealed file')
    data=p.read_bytes();require(hashlib.sha256(data).hexdigest()==digest,'Sealed source differs')
    return data


def shipping_projection(c,deadline):
    # Same quiescent source and same UTC/PK/length-prefix encoding as core.
    digest=hashlib.sha256();count=0
    with c.transaction():
        c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ,READ ONLY')
        c.execute("SET LOCAL TimeZone='UTC'")
        c.execute("SET LOCAL statement_timeout='30s'")
        c.execute("SET LOCAL lock_timeout='2s'")
        require(c.execute('SELECT count(*)FROM lajur.versi_pengiriman46 WHERE dp_event_before54 IS NOT NULL').fetchone()==(0,),'Legacy shipment frontier unexpectedly populated')
        with c.cursor(name='sales56_legacy_shipping')as cur:
            cur.itersize=4096
            cur.execute("SELECT(to_jsonb(t)-'dp_event_before54')::text FROM lajur.versi_pengiriman46 t ORDER BY perusahaan_id,akar_id,revisi")
            for(raw,)in cur:
                data=raw.encode();digest.update(len(data).to_bytes(8,'big'));digest.update(data);count+=1
                if count%4096==0:core.check_time(deadline)
    core.check_time(deadline)
    return dict(count=count,sha256=digest.hexdigest(),order='PK')


def transition(before,after,projected_shipping,expected_delta=None,*,allow_golden=False):
    require(len(before['tables'])==114 and len(after['tables'])==137,'Require114 to137 tables')
    require(set(after['tables'])-set(before['tables'])==NEW_TABLES and not set(before['tables'])-set(after['tables']),'Unexpected Sales table transition')
    require(before['tables']['migrasi_modul']['count']==43 and after['tables']['migrasi_modul']['count']==53,'Require43 to53 registry rows')
    for name,value in before['tables'].items():
        if name=='migrasi_modul':continue
        candidate=projected_shipping if name=='versi_pengiriman46'else after['tables'][name]
        require(value==candidate,'Legacy source rows changed: '+name)
    for name in NEW_TABLES:
        require(after['tables'][name]['count']==0 and after['tables'][name]['sha256']==hashlib.sha256(b'').hexdigest(),'New Sales table is not empty')
    for key in('database_locale','data_hash_algorithm'):
        require(before[key]==after[key],'Locale/hash contract changed')
    require(len(before['sequences'])==3 and len(after['sequences'])==4,'Require3 retained plus1 new identity sequence')
    require(set(after['sequences'])-set(before['sequences'])=={'peristiwa_penjualan47_ordinal_seq'},'Unexpected new sequence')
    require(all(after['sequences'].get(k)==v for k,v in before['sequences'].items()),'Legacy sequence state changed')
    require(after['sequences']['peristiwa_penjualan47_ordinal_seq']==[1,False],'New Sales ordinal sequence is not unused')
    delta={part:{'removed':[x for x in before[part]if x not in after[part]],'added':[x for x in after[part]if x not in before[part]]}for part in('definitions','acl')}
    delta=json.loads(json.dumps(delta))
    if expected_delta is None:require(allow_golden,'Reviewed metadata delta required')
    else:require(delta==json.loads(json.dumps(expected_delta)),'Unexpected metadata transition')
    return delta


def verify_new_identity(c):
    row=c.execute("""SELECT pg_get_serial_sequence('lajur.peristiwa_penjualan47','ordinal'),
        pg_get_userbyid(r.relowner),s.seqtypid::regtype::text,s.seqstart,s.seqincrement,
        s.seqmin,s.seqmax,s.seqcache,s.seqcycle,
        (SELECT count(*)FROM pg_depend d JOIN pg_attribute a
         ON(a.attrelid,a.attnum)=(d.refobjid,d.refobjsubid)
         WHERE d.classid='pg_class'::regclass AND d.objid=r.oid AND d.deptype='i'
         AND d.refobjid='lajur.peristiwa_penjualan47'::regclass AND a.attname='ordinal')
        FROM pg_class r JOIN pg_namespace n ON n.oid=r.relnamespace
        JOIN pg_sequence s ON s.seqrelid=r.oid
        WHERE n.nspname='lajur'AND r.relname='peristiwa_penjualan47_ordinal_seq'""").fetchone()
    require(row==('lajur.peristiwa_penjualan47_ordinal_seq','lajur_pilot_owner','bigint',1,1,1,9223372036854775807,1,False,1),'New identity sequence ownership/settings differ')


def callback(config,sql_bytes):
    def install(c,before,out,deadline):
        bindings=core.system_bindings41(c);security=core.system_security41(c)
        core.record(out/'migration-intent.json',dict(operation=config['operation'],sql_sha256=config['sql_sha256'],modules=config['modules_after'][-10:]))
        env={'PATH':'/usr/bin:/bin','PGOPTIONS':'-c default_transaction_read_only=off -c lock_timeout=5000 -c statement_timeout=30000','LC_ALL':'C.UTF-8'}
        with(out/'migration-stdout.private').open('xb')as stream:
            os.chmod(stream.name,0o600)
            core.run_pg(['/usr/lib/postgresql/18/bin/psql','-X','-w','-v','ON_ERROR_STOP=1','-h','/var/run/postgresql','-U','postgres','-d','postgres'],out,'migration47to56',deadline,data=sql_bytes,stdout=stream,env=env)
        require([list(x)for x in c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi')]==config['modules_after'],'Registry after Sales56 differs')
        for query,expected,label in config['checks_after']:
            require(c.execute(query).fetchone()==(expected,),'After56 readiness differs: '+label)
        require(core.system_bindings41(c)==bindings and core.system_security41(c)==security,'System binding/security changed')
        after=core.read_snapshot(c,deadline)
        projected=shipping_projection(c,deadline)
        verify_new_identity(c)
        golden=transition(before,after,projected,config.get('metadata_delta'),allow_golden=config['kind']=='fixture')
        core.record(out/'metadata-transition56.json',golden);core.record(out/'snapshot-after.json',after)
        proof=dict(status='PASS_SCHEMA56',operation=config['operation'],tables_before=114,tables_after=137,old_rows_unchanged=True,legacy_shipping_nullable_column_only=True,new_tables_empty=sorted(NEW_TABLES),sequences_retained=3,new_identity_sequence_unused=True,system_bindings_unchanged=True,reader56_ready=True,rollback_min_reader=MODULE[0])
        core.record(out/'migration-verified.json',proof);return proof
    return install


def run(config,sql_bytes):
    require(pinned(),'Sales56 SQL/render pins are not reviewed')
    fixture=config.get('kind')=='fixture';operation=config.get('operation','')
    require(config.get('kind')in('fixture','beta')and re.fullmatch('[0-9a-f]{32}',operation)is not None,'Invalid operation/kind')
    require(config.get('core_sha256')==CORE_SHA and config.get('module_after')==MODULE,'Shared core/release identity differs')
    require(config.get('budget_seconds')==90 and config.get('rollback_min_reader')==MODULE[0],'Unreviewed rollback/budget')
    before,after=config['modules_before'],config['modules_after']
    require(len(before)==43 and[int(v[:4])for v,h in before]==list(range(4,47)),'Require exact43 prior versions')
    require(len(after)==53 and after[:43]==before and[int(v[:4])for v,h in after]==list(range(4,57))and after[-1]==MODULE,'Require exact53 successor versions')
    require(config['sql_sha256']==SQL_RENDER_SHA and hashlib.sha256(sql_bytes).hexdigest()==SQL_RENDER_SHA,'Official render differs')
    if fixture:
        require(os.environ.get('LAJUR_SALES56_OPERATOR_FIXTURE')=='SYNTHETIC_CORE_ONLY'and not any(k.startswith('RAILWAY_')for k in os.environ),'Synthetic operator fixture only')
    else:
        require(config.get('status')=='SEALED_AFTER_EXACT_QA_AND_READER_REVIEW','Beta bundle not sealed')
        target=config['target'];require(set(target)==set(SCOPE)|{'RAILWAY_DEPLOYMENT_ID'}and all(target[k]==v for k,v in SCOPE.items())and all(os.environ.get(k)==v for k,v in target.items()),'Exact Beta target differs')
        require(config.get('metadata_delta')is not None and config.get('reader56_workers0_drained')is True and config.get('operator56_rehearsal_pass')is True,'Promotion evidence missing')
    require((os.getuid(),os.getgid())==(999,999)and os.path.ismount('/var/lib/postgresql'),'Mounted PostgreSQL identity required')
    def preflight(c):
        core.physical(c)
        require(core.system_bindings41(c)==config['system_bindings_before'],'System bindings differ')
        core.system_security41(c)
        require(c.execute('SELECT count(*)FROM pg_prepared_xacts').fetchone()==(0,),'Prepared transactions require review')
        for query,expected,label in config['checks_before']:
            require(c.execute(query).fetchone()==(expected,),'Before46 readiness differs: '+label)
    return core.frozen_operation(CODE.parent/'runs'/operation,operation,before,callback(config,sql_bytes),budget_seconds=90,restore_name='lajur_restore_indeks32_'+operation[:16],preflight=preflight,expected_tables=114)


def main():
    for directory in(CODE.parent,CODE):
        require(not directory.is_symlink()and directory.is_dir()and directory.stat().st_uid==os.getuid()and not directory.stat().st_mode&0o077,'Private56 namespace differs')
    require(len(sys.argv)==3 and pathlib.Path(sys.argv[1])==CODE/'config.json','Expected sealed56 configuration')
    config=json.loads(private_file('config.json',sys.argv[2]))
    private_file('maintenance_core.py',config['core_sha256']);private_file('penjualan_utuh_maintenance.py',config['main_sha256'])
    sql_bytes=private_file('migration0047_0056.sql',config['sql_sha256'])
    def interrupted(signum,frame):raise core.MaintenanceStopped('Operator56 interrupted')
    for event in(signal.SIGHUP,signal.SIGTERM,signal.SIGINT):signal.signal(event,interrupted)
    result=run(config,sql_bytes)
    print(json.dumps(dict(status=result['status'],phase=result['phase'],operation=config['operation'],backup=result['backup']['status'],migration=result['callback']['status'],cleanup=result['cleanup']['status'])))
if __name__=='__main__':main()
