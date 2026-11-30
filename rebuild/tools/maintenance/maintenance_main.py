"""Sealed schema31->32 maintenance entry point; never restores over the source."""
import hashlib,json,os,pathlib,re,signal,sys

CODE = pathlib.Path('/var/lib/postgresql/lajur-release-indeks32/code')
RUNS = CODE.parent/'runs'
TARGET = {
 'RAILWAY_PROJECT_ID':'5518c07b-e1c9-4876-ae5c-89ac304ca476',
 'RAILWAY_ENVIRONMENT_ID':'d88245f4-e0cc-4040-83ea-4ea6406ff50b',
 'RAILWAY_SERVICE_ID':'83038144-9a2f-47f7-9644-7346cea62ea6',
 'RAILWAY_DEPLOYMENT_ID':'9562ed18-dbf2-4394-a843-b308bc244286',
 'RAILWAY_VOLUME_NAME':'lajur-postgres-beta-volume',
 'RAILWAY_VOLUME_MOUNT_PATH':'/var/lib/postgresql',
 'PGDATA':'/var/lib/postgresql/18/docker',
}


def sealed_file(name, digest):
    if not re.fullmatch('[0-9a-f]{64}', digest):
        raise RuntimeError('Invalid sealed hash')
    p = CODE/name
    if p.is_symlink() or not p.is_file() or p.stat().st_uid != os.getuid() or p.stat().st_mode & 0o022:
        raise RuntimeError('Unsafe sealed file ownership/mode')
    data = p.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise RuntimeError('Sealed file hash mismatch')
    return data


def main():
    if len(sys.argv) != 3 or not re.fullmatch('[0-9a-f]{64}',sys.argv[2]):
        raise RuntimeError('Expected config filename and sealed digest')
    if pathlib.Path(sys.argv[1]).resolve() != CODE/'config.json':
        raise RuntimeError('Config outside fixed release scope')
    cfg = json.loads(sealed_file('config.json', sys.argv[2]))
    sealed_file('maintenance_main.py', cfg['main_sha256'])
    if cfg['purpose'] != 'LAJUR_BETA_ACCOUNTING_LEDGER_INDEX32' or cfg['target'] != TARGET:
        raise RuntimeError('Configuration target mismatch')
    if any(os.environ.get(k) != v for k,v in TARGET.items()):
        raise RuntimeError('Runtime deployment/volume mismatch')
    if os.getuid() == 0 or not os.path.ismount('/var/lib/postgresql'):
        raise RuntimeError('Require postgres owner and mounted existing volume')
    op = cfg['operation']
    if not re.fullmatch('[0-9a-f]{32}', op):
        raise RuntimeError('Operation nonce mismatch')
    if cfg['budget_seconds'] != 90 or cfg['base_digest'] != '0fe37d6d51fc333a25c49cecd8627052c722fb50b5f8d43f05820e45cd7da60f':
        raise RuntimeError('Release contract mismatch')
    if len(cfg['modules_before']) != 28 or [int(v[:4]) for v,h in cfg['modules_before']] != list(range(4,32)):
        raise RuntimeError('Release prerequisites mismatch')
    if cfg['module_after'] != ['0032_indeks_buku_besar','5ac80c472aa45c2f45f82c892e464bf174401a1893efac629216f56a030be9da']:
        raise RuntimeError('Migration contract mismatch')
    sql_bytes = sealed_file('migration0032.sql', cfg['sql_sha256'])
    if cfg['sql_sha256'] != 'db400d1d1e95ea9b8aea7882db108cf3ed57f60fb4245f3481df97a77adf24ce':
        raise RuntimeError('SQL release identity mismatch')
    ns = {'__name__':'sealed_maintenance_core'}
    exec(compile(sealed_file('operator_core.py',cfg['core_sha256']),str(CODE/'operator_core.py'),'exec'),ns)
    def interrupted(signum, frame):
        raise ns['MaintenanceStopped']('Operator signal interruption')
    for sig in (signal.SIGHUP,signal.SIGTERM,signal.SIGINT):
        signal.signal(sig,interrupted)
    def preflight(c):
        ns['physical'](c)
        if c.execute(cfg['base_sql']).fetchone() != (cfg['base_digest'],):
            raise ns['MaintenanceStopped']('Ledger base mismatch')
        if c.execute(cfg['reader31_sql']).fetchone() != (True,):
            raise ns['MaintenanceStopped']('Reader31 contract mismatch')
        if c.execute("SELECT to_regclass('lajur.baris_jurnal_perusahaan_akun_nilai_idx') IS NULL").fetchone() != (True,):
            raise ns['MaintenanceStopped']('Index already present; reconcile receipts without retry')
        core=c.execute('SELECT versi,sha256 FROM lajur.migrasi ORDER BY versi').fetchall()
        if [list(x) for x in core] != cfg['core_migrations']:
            raise ns['MaintenanceStopped']('Core migration checksum mismatch')
        if c.execute("SELECT count(*) FROM pg_prepared_xacts").fetchone() != (0,):
            raise ns['MaintenanceStopped']('Prepared transactions require separate review')
    def install(c,before,out,deadline):
        ns['check_time'](deadline)
        ns['record'](out/'migration-intent.json',dict(operation=op,sql_sha256=cfg['sql_sha256'],module=cfg['module_after']))
        env={'PATH':'/usr/bin:/bin','PGOPTIONS':'-c default_transaction_read_only=off -c lock_timeout=5000 -c statement_timeout=30000','LC_ALL':'C.UTF-8'}
        with (out/'migration-stdout.private').open('xb') as stdout:
            os.chmod(stdout.name,0o600)
            ns['run_pg'](['/usr/lib/postgresql/18/bin/psql','-X','-w','-v','ON_ERROR_STOP=1','-h','/var/run/postgresql','-U','postgres','-d','postgres'],out,'migration',deadline,data=sql_bytes,stdout=stdout,env=env)
        ns['check_time'](deadline)
        actual=[list(x) for x in c.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi').fetchall()]
        if actual != cfg['modules_before']+[cfg['module_after']]:
            raise ns['MaintenanceStopped']('Post-migration registry mismatch')
        if c.execute(cfg['index_ready_sql']).fetchone() != (True,) or c.execute(cfg['base_sql']).fetchone() != (cfg['base_digest'],) or c.execute(cfg['reader31_sql']).fetchone() != (True,):
            raise ns['MaintenanceStopped']('Post-migration catalog/readiness mismatch')
        after=ns['read_snapshot'](c,deadline)
        if set(before['tables']) != set(after['tables']) or len(after['tables']) != 84:
            raise ns['MaintenanceStopped']('Post-migration footprint mismatch')
        if before['tables']['migrasi_modul']['count'] != 28 or after['tables']['migrasi_modul']['count'] != 29:
            raise ns['MaintenanceStopped']('Post-migration marker count mismatch')
        for name in before['tables']:
            if name != 'migrasi_modul' and before['tables'][name] != after['tables'][name]:
                raise ns['MaintenanceStopped']('Source rows changed outside migration registry')
        for key in ('sequences','acl','database_locale','data_hash_algorithm'):
            if before[key] != after[key]:
                raise ns['MaintenanceStopped']('Source sequences/ACL/locale changed')
        removed=[x for x in before['definitions'] if x not in after['definitions']]
        added=[x for x in after['definitions'] if x not in before['definitions']]
        if removed or added != cfg['definitions_added']:
            raise ns['MaintenanceStopped']('Unexpected metadata change')
        ns['record'](out/'snapshot-after.json',after)
        proof=dict(status='PASS_SCHEMA32',operation=op,sql_sha256=cfg['sql_sha256'],old_tables_retained=83,sequences_retained=3,old_markers_retained=28,new_marker=cfg['module_after'],metadata_added=5,index_ready=True,reader31_ready=True)
        ns['record'](out/'migration-verified.json',proof)
        return proof
    result=ns['frozen_operation'](RUNS/op,op,cfg['modules_before'],install,budget_seconds=90,restore_name='lajur_restore_indeks32_'+op[:16],preflight=preflight)
    # Summary only; hashes and backup stay internal, never emit source rows.
    print(json.dumps(dict(status=result['status'],operation=op,backup_status=result['backup']['status'],migration_status=result['callback']['status'],cleanup=result['cleanup']['status'])))


if __name__=='__main__':
    main()
