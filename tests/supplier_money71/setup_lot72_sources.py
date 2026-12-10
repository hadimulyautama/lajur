"""One-shot restore exact authorized synthetic pre72 archive to source-only DB.
No default/AVG/financial DB changes. No grants or application identity switch.
"""
import hashlib, json, subprocess, time
from pathlib import Path
from native_client import ROOT, DOCKER, literal
from lot72_sources_client import DB, CID, MODULE, MANIFEST

ARCHIVE = Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime/pemasok71-private-archives/lajur_lot72_3a1cf21d19ea145f-pre72.dump')
EXPECTED = '0d48b6b22f7b45a421ba7b5a80c183d43a6cc7d0d99cb8e914f3f689cd05f28c'

def run(args, body=None):
    r = subprocess.run(DOCKER + args, input=body, capture_output=True, timeout=55)
    if r.returncode:
        raise RuntimeError(r.stderr.decode()[-2500:])
    return r.stdout

def pg(db, sql):
    return run(['exec','-i','-u','postgres',CID,'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',db], sql.encode()).decode().strip()

def main():
    assert not MANIFEST.exists(), 'Reconcile saved manifest/operation; never repeat setup'
    data = ARCHIVE.read_bytes()
    assert hashlib.sha256(data).hexdigest() == EXPECTED
    assert run(['inspect','--format','{{.HostConfig.NetworkMode}}',CID]).strip() == b'none'
    assert pg('postgres', 'SELECT count(*)FROM pg_database WHERE datname='+literal(DB)) == '0'
    capacity = json.loads(pg('postgres', "SELECT jsonb_build_object('databases',(SELECT jsonb_agg(jsonb_build_object('name',datname,'bytes',pg_database_size(oid)))FROM pg_database WHERE datname LIKE 'lajur_lot72%'),'active',(SELECT count(*)FROM pg_stat_activity WHERE backend_type='client backend'AND state='active'AND pid<>pg_backend_pid()));"))
    assert capacity['active'] <= 2, 'Coordinate active test sessions before restore'
    state = dict(status='INTENT_SEPARATE_SOURCE_RESTORE', database=DB, container=CID, module=['0072_lot_fisik',MODULE], backup_sha256=EXPECTED, backup_bytes=len(data), capacity=capacity, beta_changes=False, default_db_changes=False)
    def save(): MANIFEST.write_text(json.dumps(state,indent=2)+'\n')
    save()
    try:
        run(['exec','-i','-u','postgres',CID,'pg_restore','--list'], data)
        run(['exec','-u','postgres',CID,'createdb','--template=template0',DB])
        state['phase']='CREATED_ACK'; save()
        started=time.monotonic()
        run(['exec','-i','-u','postgres',CID,'pg_restore','--exit-on-error','-d',DB],data)
        state['restore_seconds']=time.monotonic()-started
        proof=json.loads(pg(DB,"SELECT jsonb_build_object('tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'journals',(SELECT count(*)FROM lajur.jurnal),'stock',(SELECT count(*)FROM lajur.peristiwa_stok),'module',lajur.registri_uang_pemasok71());"))
        assert proof['tables']==205 and proof['journals']==72 and proof['stock']==0
        assert proof['module']=='e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6'
        state.update(status='RESTORED_PRE72_READY',phase='RESTORE_VERIFIED',proof=proof);save()
        print(json.dumps(dict(status=state['status'],database=DB,proof=proof,restore_seconds=state['restore_seconds'])))
    except Exception as exc:
        state.update(status='STOP_RECONCILE_SEPARATE_RESTORE',error=str(exc));save();raise

if __name__=='__main__': main()
