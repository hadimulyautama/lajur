"""Owned fixture-only official70 refresh: dry-run rollback then guarded commit.

Exactly four already-reviewed native186 function definitions and marker70.
No user business writer, ACL change, global freeze or operator invocation.
Original definitions and full frozen hashes remain in private uid999 files.
"""
import hashlib,json,os,sys,time
from pathlib import Path


def main():
    code=Path(__file__).resolve().parent
    if(os.getuid(),os.getgid())!=(999,999)or code.is_symlink()or code.stat().st_mode&0o777!=0o700:
        raise RuntimeError('Private postgres999 fixture namespace required')
    raw=(code/'config.json').read_bytes()
    if len(sys.argv)!=2 or hashlib.sha256(raw).hexdigest()!=sys.argv[1]:raise RuntimeError('Host-bound source manifest required')
    config=json.loads(raw)
    for name,digest in config['files'].items():
        path=code/name
        if Path(name).name!=name or not path.is_file()or path.is_symlink()or path.stat().st_uid!=999 or path.stat().st_nlink!=1 or path.stat().st_mode&0o077 or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise RuntimeError('Staged source differs: '+name)
    import package72_maintenance as operator
    shared=operator.inherited();core,_,_=shared.load_engine()
    source='06c93a6119977f5e0941f8578bbddd45e3ed5fb6a559c69c6ff986b6911012b2'
    target='611eb2aec3fb8507c195f94301559b3dcd052b437e4bac1b755385105045872f'
    source_metadata='e30233b5e65b667fb43ff0ffaa5a9cfc0350e765a060051d17771ecd05a343d4'
    target_metadata='76ce619939a8d505da70656ee81f599493ea4b12832e87f02a9f85a85ad9f5b6'
    if operator.SOURCE_MODULE[1]!=target or operator.SOURCE_METADATA!=target_metadata:raise RuntimeError('Reviewed source70 contract differs')
    payload=json.loads((code/'official-functions.json').read_text())
    functions=payload['functions'];expected=set(config['four_signatures'])
    if set(functions)!=expected or len(expected)!=4:raise RuntimeError('Exactly four official functions required')
    batch=';\n'.join(functions[name]['definition'].rstrip().rstrip(';')for name in sorted(functions))+';\n'
    batch+="\nUPDATE lajur.migrasi_modul SET sha256='"+target+"'WHERE versi='0070_uang_muka_pembelian'AND sha256='"+source+"';\n"
    result_path=code/'result.json'
    if result_path.exists():raise RuntimeError('Read existing intent/result; never repeat uncertain writes')
    result=dict(status='INTENT_FIXTURE70_OFFICIAL_FOUR_FUNCTIONS',phase='SOURCE_PREFLIGHT',
        source_module=source,target_module=target,source_metadata=source_metadata,target_metadata=target_metadata,
        global_role_freeze=False,business_writes=False,acl_changes=False,beta_changes=False,
        ddl_sha256=hashlib.sha256(batch.encode()).hexdigest())
    receipt_index=0
    def save():
        nonlocal receipt_index
        core.record(code/('phase-'+str(receipt_index).zfill(3)+'.json'),result)
        receipt_index+=1
    def modules(connection):return[list(row)for row in connection.execute('SELECT versi,sha256 FROM lajur.migrasi_modul ORDER BY versi')]
    def no_clients(connection):
        if connection.execute("SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()!=(0,):
            raise RuntimeError('Another fixture client/startup exists; no write allowed')
    def target_checks(before,after,old_modules,new_modules,bindings,security,connection):
        if shared.metadata_digest(after)!=target_metadata:raise RuntimeError('Target schema is not reviewed76ce')
        if len(after['tables'])!=200 or set(after['tables'])!=set(before['tables']):raise RuntimeError('Table membership changed')
        if new_modules!=old_modules[:-1]+[['0070_uang_muka_pembelian',target]]:raise RuntimeError('Only marker70 may change')
        for name,facts in before['tables'].items():
            if name!='migrasi_modul'and after['tables'][name]!=facts:raise RuntimeError('Original table facts changed: '+name)
        if after['tables']['migrasi_modul']['count']!=67:raise RuntimeError('Marker count changed')
        if before['sequences']!=after['sequences']or set(after['sequences'])!=shared.SEQUENCES:raise RuntimeError('Four raw sequences changed')
        if any(before[k]!=after[k]for k in('database_locale','data_hash_algorithm')):raise RuntimeError('Snapshot/locale contract changed')
        delta=shared.metadata_delta(before,after)
        if delta['acl']!={'removed':[],'added':[]}:raise RuntimeError('No ACL change allowed')
        for side in('removed','added'):
            if len(delta['definitions'][side])!=4 or any(row[0]!='function'for row in delta['definitions'][side])or{row[1]for row in delta['definitions'][side]}!=expected:
                raise RuntimeError('Only four reviewed function definitions may change')
        old={row[1]:row[2]for row in delta['definitions']['removed']}
        if any(attrs[:-1]!=old[name][:-1]for _,name,attrs in delta['definitions']['added']):raise RuntimeError('Function security/attributes changed')
        if core.system_bindings41(connection)!=bindings or core.system_security41(connection)!=security:raise RuntimeError('Human/System bindings changed')
        return delta
    deadline=time.monotonic()+90;connection=core.connect(override=True);before=None
    try:
        core.physical(connection);no_clients(connection)
        before=core.read_snapshot(connection,deadline);old_modules=modules(connection)
        if shared.metadata_digest(before)!=source_metadata or len(before['tables'])!=200 or len(old_modules)!=67 or old_modules[-1]!=['0070_uang_muka_pembelian',source]:
            raise RuntimeError('Exact06c/e302 historical fixture required')
        bindings=core.system_bindings41(connection);security=core.system_security41(connection)
        core.record(code/'original06c-snapshot.private.json',before)
        core.record(code/'original06c-functions.private.json',payload['original_functions'])
        result.update(snapshot_before_sha256=shared.canonical_sha(before),phase='DRYRUN_INTENT');save()
        connection.execute('BEGIN ISOLATION LEVEL REPEATABLE READ')
        try:
            connection.execute(batch,prepare=False)
            dry_after=core.snapshot(connection,deadline)
            delta=target_checks(before,dry_after,old_modules,modules(connection),bindings,security,connection)
        finally:connection.execute('ROLLBACK')
        restored=core.read_snapshot(connection,deadline)
        if restored!=before or modules(connection)!=old_modules:raise RuntimeError('Dry-run rollback not identical')
        result.update(phase='DRYRUN_ROLLBACK_PROVEN',dry_run=dict(target_metadata=shared.metadata_digest(dry_after),four_function_delta_sha256=shared.canonical_sha(delta),all199_original_tables_identical=True,sequences=4,rollback_identical=True));save()
        # Root explicitly authorized commit only after this exact dry-run proof.
        no_clients(connection)
        if core.read_snapshot(connection,deadline)!=before:raise RuntimeError('Source changed between dry-run and commit')
        result['phase']='COMMIT_INTENT_SAVED_BEFORE_ONE_ATTEMPT';save()
        connection.execute('BEGIN ISOLATION LEVEL REPEATABLE READ')
        try:
            connection.execute(batch,prepare=False)
            candidate=core.snapshot(connection,deadline)
            target_checks(before,candidate,old_modules,modules(connection),bindings,security,connection)
            connection.execute('COMMIT')
            result['phase']='COMMIT_ACK_OBSERVED';save()
        except BaseException:
            connection.execute('ROLLBACK');raise
        after=core.read_snapshot(connection,deadline)
        target_checks(before,after,old_modules,modules(connection),bindings,security,connection)
        if after!=dry_after:raise RuntimeError('Committed snapshot differs from dry run')
        core.record(code/'official611e-snapshot.private.json',after)
        result.update(status='PASS_FIXTURE70_OFFICIAL_FOUR_FUNCTION_REFRESH',phase='COMMITTED611E_FULL_FACTS_VERIFIED',
            snapshot_after_sha256=shared.canonical_sha(after),table_count=200,markers=67,sequences=4,
            preserved_original_tables=199,seconds=90-(deadline-time.monotonic()),
            private_preservation=['original06c-snapshot.private.json','original06c-functions.private.json'])
        save()
        core.record(result_path,result)
    except BaseException as error:
        result.update(status='STOP_RECONCILE_FIXTURE70_NO_SQL_RETRY',error_type=type(error).__name__,error=str(error));save()
        core.record(code/'error.json',result);raise
    finally:
        try:connection.execute('ROLLBACK')
        finally:connection.close()
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
