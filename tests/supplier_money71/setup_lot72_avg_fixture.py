"""Restore the authorized pre72 archive into one NEW isolated AVG QA DB.

No clone of a running DB/RAM. No role/permission edits outside the exact
official assembled migration; no change to default fixture manifest.
Intents precede each write. Any interruption requires readback, never replay.
"""
import hashlib
import json
from pathlib import Path
import sys
import time

from native_client import ROOT, DOCKER, literal
from setup_lot72_fixture import run, sql, TARGET, F
sys.path.insert(0, str(ROOT/'rebuild/tools'))
from physical72_source import assembled

SOURCE = '186805c9d82a'
DB = 'lajur_lot72_avg_6c41cdbdb4f3'
FINAL = '6c41cdbdb4f33681a77713bc8cce4cb865c609a2fed5b1146c0ec9461d403698'
BACKUP = '0d48b6b22f7b45a421ba7b5a80c183d43a6cc7d0d99cb8e914f3f689cd05f28c'


def main():
    source, module, _, _ = assembled()
    if module[1] != FINAL: raise ValueError('Immutable reviewed72 source required')
    output = F/'LOT72-AVG-FIXTURE-6c41cdbdb4f3.json'
    if output.exists(): raise ValueError('AVG receipt exists; inspect phase before any repeat')
    original = json.loads((F/'LOT72-FIXTURE-CURRENT.json').read_text())
    archive = Path(original['archive_path'])
    allowed = (ROOT.parent/'lajur-kas-bank61-runtime/pemasok71-private-archives').resolve()
    if archive.resolve().parent != allowed: raise ValueError('Only original private synthetic archive allowed')
    data = archive.read_bytes()
    if hashlib.sha256(data).hexdigest() != BACKUP or original['backup_sha256'] != BACKUP or len(data) != 3604685:
        raise ValueError('Private pre72 archive hash/size mismatch')
    for container in (SOURCE, TARGET):
        if run(['inspect','--format','{{.HostConfig.NetworkMode}}',container]).strip() != b'none':
            raise ValueError('Isolated fixture network required')
    names="'lajur_pilot_a','lajur_pilot_b','lajur_pilot_identity','lajur_pilot_owner','lajur_automation_executor'"
    role_query="SELECT jsonb_agg(jsonb_build_array(rolname,oid,rolcanlogin,rolsuper,rolinherit,rolcreaterole,rolcreatedb,rolreplication,rolbypassrls)ORDER BY rolname)FROM pg_roles WHERE rolname IN("+names+");"
    roles=json.loads(sql(TARGET,'postgres',role_query))
    if len(roles)!=5 or roles!=json.loads(sql(SOURCE,'postgres',role_query)):
        raise ValueError('Existing role identities/attributes differ; no role edits permitted')
    if sql(TARGET,'postgres','SELECT count(*)FROM pg_database WHERE datname='+literal(DB))!='0':
        raise ValueError('AVG DB exists; reconcile instead of restore again')
    space=run(['exec',TARGET,'df','-k','/var/lib/postgresql']).decode()
    available=int(space.splitlines()[-1].split()[3])
    if available<262144:raise ValueError('Less than256MiB fixture storage free; stop')
    run(['exec','-i','-u','postgres',TARGET,'pg_restore','--list'],data)
    s=dict(status='INTENT_SYNTHETIC_AVG72_RESTORE',container=TARGET,database=DB,
        source_container=SOURCE,source_database=original['source_database'],module=module,
        archive_path=str(archive),backup_sha256=BACKUP,backup_bytes=len(data),roles=roles,
        capacity=dict(available_kib=available,network='none'),phase='PREFLIGHT_PASS',
        intents=[],financial_writes=False,beta_changes=False)
    def save():output.write_text(json.dumps(s,indent=2)+'\n')
    def intent(name):s['phase']=name;s['intents'].append(dict(name=name,state='SAVED_BEFORE_SOLE_CALL'));save()
    def ack():s['intents'][-1]['state']='COMMAND_ACK_OBSERVED';save()
    proof="SELECT jsonb_build_object('module',lajur.registri_uang_pemasok71(),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'journals',(SELECT count(*)FROM lajur.jurnal),'journal_sha',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.jurnal x),'line_sha',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.baris_jurnal x),'stock_sha',(SELECT md5(coalesce(jsonb_agg(to_jsonb(x)ORDER BY to_jsonb(x)::text),'[]')::text)FROM lajur.peristiwa_stok x));"
    try:
        save();intent('CREATE_NEW_AVG_DATABASE')
        run(['exec','-u','postgres',TARGET,'createdb','--template=template0',DB]);ack()
        intent('RESTORE_AUTHORIZED_PRE72_ARCHIVE');started=time.monotonic()
        run(['exec','-i','-u','postgres',TARGET,'pg_restore','--exit-on-error','-d',DB],data);ack()
        restored=json.loads(sql(TARGET,DB,proof))
        if restored!=original['before'] or restored['journals']!=72:
            raise ValueError('Restored71 archive differs from recorded72-journal baseline')
        s.update(restored=restored,restore_seconds=time.monotonic()-started);save()
        if assembled()[1]!=module:raise ValueError('Source changed before installation')
        intent('INSTALL_EXACT_OFFICIAL72_AND_MARKER')
        sql(TARGET,DB,'BEGIN;\n'+source+'\nINSERT INTO lajur.migrasi_modul VALUES('+literal(module[0])+','+literal(module[1])+');\nCOMMIT;');ack()
        verification=json.loads(sql(TARGET,DB,"BEGIN;SET LOCAL ROLE lajur_pilot_owner;SELECT lajur._kontrak_lot72();SELECT jsonb_build_object('module',lajur.registri_lot_fisik72(),'shared',lajur._pin_bersama_lot72(),'pins',lajur._pin_instalasi_lot72(),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'markers',(SELECT count(*)FROM lajur.migrasi_modul));ROLLBACK;").splitlines()[-1])
        verification.update(json.loads(sql(TARGET,DB,"SELECT jsonb_build_object('journals',(SELECT count(*)FROM lajur.jurnal),'queue',(SELECT count(*)FROM lajur.antrean_lot72));")))
        if verification['module']!=FINAL or verification['tables']!=212 or verification['markers']!=69 or verification['journals']!=72 or verification['queue']!=0 or verification['shared']!=verification['pins']['_shared']:
            raise ValueError('Installed72 contract/marker/core differs')
        s.update(status='PASS_SYNTHETIC72_BACKUP_RESTORE_INSTALL',phase='VERIFIED',verification=verification,
            limitations=['Separate AVG synthetic fixture only; no AVG business posting yet.','No default fixture/Beta state changed.'])
        save();print(json.dumps(dict(status=s['status'],database=DB,module=module,restore_seconds=s['restore_seconds'])),flush=True)
    except Exception as error:
        s.update(status='STOP_RECONCILE_AVG72_SETUP',error=str(error));save();raise


if __name__=='__main__':main()
