"""Preserve financial71; restore its synthetic backup into the existing QA host.
Install reviewed72 only in a NEW isolated database. Never targets hosted DB.
One-shot receipts require readback, rather than automatic uncertain retries.
"""
import hashlib,json,subprocess,sys,time
from pathlib import Path
from native_client import ROOT,DOCKER,literal
sys.path.insert(0,str(ROOT/'rebuild/tools'))
from physical72_source import assembled
SOURCE='186805c9d82a'
TARGET='541a94ed453200c73b54556293c7288c35b685476b4892c81efc597bab1f9fc5'
F=ROOT/'docs/qa/paket-pemasok-lot71'
def run(args,body=None,timeout=55):
    r=subprocess.run(DOCKER+args,input=body,capture_output=True,timeout=timeout)
    if r.returncode:raise RuntimeError(r.stderr.decode()[-3500:])
    return r.stdout
def sql(cid,db,q):
    return run(['exec','-i','-u','postgres',cid,'psql','-X','-q','-At','-v','ON_ERROR_STOP=1','-d',db],q.encode()).decode().strip()
def main():
    source,module,_,_=assembled();out=F/('LOT72-FIXTURE-'+module[1][:12]+'.json')
    assert not out.exists(),'Read/reconcile existing receipt; do not repeat'
    m=json.loads((F/'NATIVE-FIXTURE-SETUP.json').read_text())
    assert m['container']==SOURCE and m['module'][1]=='e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6'
    db='lajur_lot72_'+module[1][:16]
    proof="SELECT jsonb_build_object('module',lajur.registri_uang_pemasok71(),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'journals',(SELECT count(*)FROM lajur.jurnal),'journal_sha',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.jurnal x),'line_sha',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stock_sha',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x));"
    before=json.loads(sql(SOURCE,m['database'],proof));assert before['tables']==205 and before['journals']==72 and before['module']==m['module'][1]
    for cid in(SOURCE,TARGET):assert run(['inspect','--format','{{.HostConfig.NetworkMode}}',cid]).strip()==b'none'
    roles="SELECT jsonb_agg(jsonb_build_array(rolname,oid)ORDER BY rolname)FROM pg_roles WHERE rolname IN('lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity','lajur_pilot_owner');"
    assert sql(SOURCE,'postgres',roles)==sql(TARGET,'postgres',roles)
    assert sql(TARGET,'postgres','SELECT count(*)FROM pg_database WHERE datname='+literal(db))=='0'
    archive=Path('/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-kas-bank61-runtime/pemasok71-private-archives')/(db+'-pre72.dump')
    assert not archive.exists()
    s=dict(status='INTENT_SYNTHETIC72_SETUP',source_container=SOURCE,container=TARGET,source_database=m['database'],database=db,module=module,before=before,financial_writes=False,beta_changes=False)
    def save():out.write_text(json.dumps(s,indent=2)+'\n')
    save()
    try:
        started=time.monotonic();data=run(['exec','-u','postgres',SOURCE,'pg_dump','-Fc','-d',m['database']]);archive.write_bytes(data);archive.chmod(0o600)
        run(['exec','-i','-u','postgres',TARGET,'pg_restore','--list'],data)
        s.update(phase='PRIVATE_BACKUP_LIST_VERIFIED',backup_sha256=hashlib.sha256(data).hexdigest(),backup_bytes=len(data),dump_seconds=time.monotonic()-started,archive_path=str(archive));save()
        run(['exec','-u','postgres',TARGET,'createdb','--template=template0',db]);s['phase']='NEW_DATABASE_CREATED';save()
        started=time.monotonic();run(['exec','-i','-u','postgres',TARGET,'pg_restore','--exit-on-error','-d',db],data)
        restored=json.loads(sql(TARGET,db,proof));assert restored==before
        s.update(phase='RESTORE_EXACT',restore_seconds=time.monotonic()-started,restored=restored);save()
        migration='BEGIN;\n'+source+'\nINSERT INTO lajur.migrasi_modul VALUES('+literal(module[0])+','+literal(module[1])+');\nCOMMIT;'
        sql(TARGET,db,migration);s['phase']='MIGRATION_COMMIT_ACK';save()
        # Metadata verification uses owner only as migrator; application tests use
        # genuine pilot principals, with no private helper/table grant.
        verification=json.loads(sql(TARGET,db,"BEGIN;SET LOCAL ROLE lajur_pilot_owner;SELECT lajur._kontrak_lot72();SELECT jsonb_build_object('module',lajur.registri_lot_fisik72(),'shared',lajur._pin_bersama_lot72(),'pins',lajur._pin_instalasi_lot72(),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'markers',(SELECT count(*)FROM lajur.migrasi_modul));ROLLBACK;").splitlines()[-1])
        verification.update(json.loads(sql(TARGET,db,"SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'queue',(SELECT count(*)FROM lajur.antrean_lot72));")))
        assert verification['module']==module[1] and verification['tables']==212 and verification['markers']==69 and verification['journals']==72 and verification['queue']==0
        assert verification['shared']==verification['pins']['_shared']
        assert json.loads(sql(SOURCE,m['database'],proof))==before
        s.update(status='PASS_SYNTHETIC72_BACKUP_RESTORE_INSTALL',phase='VERIFIED',verification=verification,limitations=['No lot business posting or browser proof','Not Beta migration or release approval']);save()
        (F/'LOT72-FIXTURE-CURRENT.json').write_text(json.dumps(s,indent=2)+'\n')
        print(json.dumps({k:s[k]for k in('status','database','module','backup_bytes','restore_seconds','verification')}))
    except Exception as e:
        s.update(status='STOP_RECONCILE_SYNTHETIC72_SETUP',error=str(e));save();raise
if __name__=='__main__':main()
