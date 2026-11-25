"""Restore ONLY into a new DB within the identity-guarded disposable correction lab."""
import hashlib,json,os,pathlib,subprocess
from uuid import uuid4
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real
from koreksi_dokumen_pg import CALL,all_rows,rejected,DAY
from app import dokumen_biaya_koreksi as domain,dokumen_biaya_koreksi_gate as gate,dokumen_biaya_laporan as reports


def checks():
    state=json.loads(pathlib.Path('/private/tmp/lajur-koreksi-0014-current.json').read_text());B=pathlib.Path(state['base']);T=state['target_id']
    assert state['purpose']=='synthetic-only-lajur-koreksi-0014' and state['stage']=='0014-installed-lab-only' and T=='648efbb21c8a4ac6d994d0768a63bcd5f39a902120f983a5358650ccc7c01a7e' and T!=state['source_id']
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15438'
    def run(args,data=None):
        r=subprocess.run(args,input=data,capture_output=True)
        if r.returncode:
            (B/'restore-failure-private.log').write_bytes(r.stdout+r.stderr);raise RuntimeError('Inspect private lab restore log')
        return r.stdout
    inspected=json.loads(run(['docker','inspect',T]))[0]
    assert inspected['Id']==T and inspected['Config']['Image']==state['image'] and inspected['Config']['Labels']['lajur.task']=='koreksi-0014' and inspected['Config']['Labels']['lajur.audit']=='synthetic-only'
    assert inspected['NetworkSettings']['Ports']['5432/tcp']==[{'HostIp':'127.0.0.1','HostPort':'15438'}] and '/var/lib/postgresql' in inspected['HostConfig']['Tmpfs'] and not inspected['Mounts']
    restore_name='koreksi_restore_check'
    def snapshot(c):
        result=all_rows(c)
        result['_sequences']=c.execute("SELECT jsonb_agg(jsonb_build_array(sequencename,last_value) ORDER BY sequencename) FROM pg_sequences WHERE schemaname='lajur'").fetchone()[0]
        return result
    with settings(),real(**base,autocommit=True) as admin,limited('a') as a:
        assert admin.execute('SELECT oid FROM pg_database WHERE datname=%s',(restore_name,)).fetchone() is None,'Inspect existing restore DB; do not repeat or drop'
        before=snapshot(admin);dump=run(['docker','exec',T,'pg_dump','-w','-U','postgres','-Fc','-d','postgres'])
        path=B/'after-0014.dump';path.write_bytes(dump);path.chmod(0o600)
        admin.execute('CREATE DATABASE koreksi_restore_check TEMPLATE template0')
        run(['docker','exec','-i',T,'pg_restore','-w','-U','postgres','--exit-on-error','--single-transaction','-d',restore_name],dump)
        with real(**dict(base,dbname=restore_name),autocommit=True) as restored,limited('a',restore_name) as ar,limited('b',restore_name) as br:
            assert snapshot(restored)==before
            assert gate.ready(ar) and gate.ready(br)
            event=ar.execute('SELECT asal_id,permintaan_id,payload,pengganti_id FROM lajur.koreksi_dokumen_biaya ORDER BY waktu LIMIT 1').fetchone()
            source,key,payload,target=event
            expected=a.execute(CALL,(source,payload['revisi'],key,payload['referensi'],Jsonb(payload['item']),payload['alasan'])).fetchone()[0]
            actual=ar.execute(CALL,(source,payload['revisi'],key,payload['referensi'],Jsonb(payload['item']),payload['alasan'])).fetchone()[0]
            assert actual==expected
            assert br.execute('SELECT id FROM lajur.koreksi_dokumen_biaya WHERE asal_id=%s',(source,)).fetchone() is None
            assert domain.info(ar,source)['pengganti']==target
            rejected(lambda:ar.execute("SELECT lajur.bayar_item_biaya(%s,1::smallint,%s,%s,'1110',100)",(source,uuid4(),DAY)))
            assert reports.pengakuan(ar,DAY)==reports.pengakuan(a,DAY)
            assert snapshot(restored)==before and snapshot(admin)==before
        (B/'restore-summary.json').write_text(json.dumps(dict(status='PASS',target_id=T,database=restore_name,backup_sha256=hashlib.sha256(dump).hexdigest(),tables=len(before)-1,scope='Same-cluster restore of post0014 events, grants, roles/OIDs, sequences, reports, replay and tenant guard; no original fixture/Beta write'),indent=2))
        print('PASS post0014 backup→new empty DB restore: all tables/sequences/role bindings, grants, lineage/reservations, replay, old-source payment denial, tenant and AP control identical; source unchanged',flush=True)

if __name__=='__main__':checks()
