"""Fixture-only metadata calibration. NEVER calls frozen operation/freeze.

Runs as existing postgres999 on isolated541 default postgres/source70.
One explicit transaction: frozen snapshots + official combined DDL + ROLLBACK.
No COMMIT, business writer calls, global role changes or operator pin edits.
"""
import hashlib,json,os,re,sys,time
from pathlib import Path


def main():
    code=Path(__file__).resolve().parent
    if (os.getuid(),os.getgid())!=(999,999):raise RuntimeError('Existing postgres999 identity required')
    if not code.is_dir()or code.is_symlink()or(code.stat().st_uid,code.stat().st_gid)!=(999,999)or code.stat().st_mode&0o777!=0o700:
        raise RuntimeError('Private calibration code namespace required')
    config_raw=(code/'calibration.json').read_bytes()
    if len(sys.argv)!=2 or hashlib.sha256(config_raw).hexdigest()!=sys.argv[1]:
        raise RuntimeError('Host-bound calibration configuration digest required')
    config=json.loads(config_raw)
    for name,digest in config['files'].items():
        path=code/name
        if Path(name).name!=name or not path.is_file()or path.is_symlink()or path.stat().st_uid!=999 or path.stat().st_nlink!=1 or path.stat().st_mode&0o077 or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise RuntimeError('Frozen staged source differs: '+name)
    import package72_maintenance as operator
    shared=operator.inherited()
    core,_,_=shared.load_engine()  # Load definitions only; operation is UNUSED.
    if operator.pinned():raise RuntimeError('Calibration requires still-unassigned operator pins')
    body=(code/'calibration-body.sql').read_text()
    if re.search(r'^COMMIT\s*;',body,re.M|re.I)or re.search(r'^\\',body,re.M):
        raise RuntimeError('No COMMIT or psql directive allowed in calibration body')
    result_path=code/'result.json'
    if result_path.exists():raise RuntimeError('Calibration result exists; inspect before repeating')
    deadline=time.monotonic()+90
    result=dict(status='INTENT_FULL_METADATA70_TO72_ROLLBACK_CALIBRATION',module=operator.MODULES[-1],
        source_metadata=operator.SOURCE_METADATA,phase='PREPARED',global_role_freeze=False,
        financial_writes=False,operator_pins_sealed=False,beta_changes=False)
    receipt_index=0
    def save():
        nonlocal receipt_index
        core.record(code/('phase-'+str(receipt_index).zfill(3)+'.json'),result)
        receipt_index+=1
    connection=core.connect(override=True)
    before=None
    try:
        core.physical(connection)
        other=connection.execute("SELECT count(*)FROM pg_stat_activity WHERE datname=current_database()AND backend_type='client backend'AND pid<>pg_backend_pid()").fetchone()[0]
        if other:raise RuntimeError('Source70 has another client; no calibration started')
        connection.execute('BEGIN ISOLATION LEVEL REPEATABLE READ')
        connection.execute("SET LOCAL lock_timeout='5s'")
        connection.execute("SET LOCAL statement_timeout='30s'")
        before=core.snapshot(connection,deadline)
        result.update(snapshot_before=before,observed_source_metadata=shared.metadata_digest(before),
            observed_tables=len(before['tables']),observed_markers=before['tables']['migrasi_modul']['count'],
            observed_registry70=connection.execute('SELECT lajur.registri_uang_muka70()').fetchone()[0]);save()
        if shared.metadata_digest(before)!=operator.SOURCE_METADATA or len(before['tables'])!=200 or before['tables']['migrasi_modul']['count']!=67:
            raise RuntimeError('Exact preregistered70 metadata/200tables/67markers required')
        if set(before['sequences'])!=shared.SEQUENCES:raise RuntimeError('Four source sequence states required')
        if any(before['tables'][name]['count']!=0 for name in operator.EMPTY_CONTEXTS):
            raise RuntimeError('Private source contexts must be empty')
        bindings=core.system_bindings41(connection);security=core.system_security41(connection)
        shared.inherited()._checks(connection,config['checks_before'],'SOURCE70')
        result.update(phase='SOURCE70_PREREGISTERED_PASS',snapshot_before=before,system_bindings_before=bindings);save()
        # Body is byte-derived from reviewed renderer, only its outer BEGIN,
        # final COMMIT and psql directives removed by the host preparer.
        result['phase']='OFFICIAL_DDL_IN_TRANSACTION_INTENT';save()
        connection.execute(body,prepare=False)
        connection.execute('RESET ROLE')
        after=core.snapshot(connection,deadline)
        shared.inherited()._checks(connection,config['checks_after'],'TARGET72_UNCOMMITTED')
        if len(after['tables'])!=212 or set(after['tables'])!=set(before['tables'])|operator.NEW_TABLES:
            raise RuntimeError('Exact200-to212 membership differs')
        if after['tables']['migrasi_modul']['count']!=69:raise RuntimeError('Exact69 temporary markers required')
        for name,facts in before['tables'].items():
            if name!='migrasi_modul'and after['tables'][name]!=facts:raise RuntimeError('Old table facts changed: '+name)
        empty=dict(count=0,sha256=hashlib.sha256(b'').hexdigest(),order='PK')
        if any(after['tables'][name]!=empty for name in operator.NEW_TABLES):raise RuntimeError('All12 new tables must be empty')
        if before['sequences']!=after['sequences']:raise RuntimeError('Raw sequence state changed')
        if any(before[key]!=after[key]for key in('database_locale','data_hash_algorithm')):raise RuntimeError('Snapshot contract changed')
        if core.system_bindings41(connection)!=bindings or core.system_security41(connection)!=security:
            raise RuntimeError('System/human identity or privilege bindings changed')
        delta=shared.metadata_delta(before,after)
        result.update(phase='TARGET72_UNCOMMITTED_VERIFIED',snapshot_after=after,metadata_delta=delta,
            proposed_pins=dict(TARGET_METADATA=shared.metadata_digest(after),DELTA_SHA=shared.canonical_sha(delta),
                CHECKS_BEFORE_SHA=config['checks_before_sha256'],CHECKS_AFTER_SHA=config['checks_after_sha256'],
                SQL_RENDER_SHA=config['sql_render_sha256']));save()
    except BaseException as error:
        result.update(status='STOP_PACKAGE72_CALIBRATION',error_type=type(error).__name__,error=str(error));save();raise
    finally:
        try:connection.execute('ROLLBACK')
        finally:connection.close()
    # New genuine owner connection verifies rollback itself, without relying on
    # an in-memory promise that rollback happened. No global freeze is used.
    with core.connect()as fresh:
        restored=core.read_snapshot(fresh,deadline)
        footprint=fresh.execute("SELECT EXISTS(SELECT FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='lajur'AND c.relname=ANY(%s))OR to_regprocedure('lajur.registri_lot_fisik72()')IS NOT NULL OR to_regprocedure('lajur.registri_uang_pemasok71()')IS NOT NULL",(sorted(operator.NEW_TABLES),)).fetchone()[0]
        if restored!=before or footprint:raise RuntimeError('Rollback source70 facts/metadata/footprint differ')
        if core.system_bindings41(fresh)!=bindings or core.system_security41(fresh)!=security:raise RuntimeError('Rollback bindings differ')
        result.update(status='PASS_FULL_METADATA70_TO72_ROLLBACK_CALIBRATION',phase='SOURCE70_ROLLBACK_VERIFIED',
            rollback_source_identical=True,footprint71_72_after_rollback=False,sequences=4,
            seconds=90-(deadline-time.monotonic()),limitations=['DDL rollback metadata calibration only; no freeze/dump/restore rehearsal or deployment.'])
        save()
        core.record(result_path,result)
    print(json.dumps({key:result[key]for key in('status','phase','proposed_pins','seconds','rollback_source_identical','global_role_freeze')}),flush=True)


if __name__=='__main__':main()
