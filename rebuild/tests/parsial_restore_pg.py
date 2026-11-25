"""Post0016 restore in a new empty DB inside the guarded disposable15439 cluster."""
import hashlib,json,os,pathlib,subprocess
from datetime import date
from uuid import uuid4
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real
from koreksi_dokumen_pg import CALL,all_rows,rejected,DAY
from app import dokumen_biaya_gate as gate,dokumen_biaya_parsial_gate as partial,dokumen_biaya_laporan as reports


def checks():
    state=json.loads(pathlib.Path('/private/tmp/lajur-parsial-0016-current.json').read_text());B=pathlib.Path(state['base']);T=state['target_id']
    assert state['purpose']=='synthetic-only-lajur-parsial-0016' and state['stage']=='0016-installed-lab-only'
    assert T=='ee5dfc5696fa3ca8e54a643f44d489a1d5a624b4f18df3ebe3b572082e0c1ed9' and T!=state['source_id'] and os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15439'
    def run(args,data=None):
        r=subprocess.run(args,input=data,capture_output=True)
        if r.returncode:(B/'0016-restore-failure-private.log').write_bytes(r.stdout+r.stderr);raise RuntimeError('Inspect private0016 restore log before retry')
        return r.stdout
    x=json.loads(run(['docker','inspect',T]))[0]
    assert x['Config']['Image']==state['image'] and x['Config']['Labels']['lajur.task']=='parsial-0016' and x['Config']['Labels']['lajur.audit']=='synthetic-only'
    assert x['NetworkSettings']['Ports']['5432/tcp']==[{'HostIp':'127.0.0.1','HostPort':'15439'}] and not x['Mounts'] and '/var/lib/postgresql' in x['HostConfig']['Tmpfs']
    name='parsial_restore_check'
    def snapshot(c):
        data=all_rows(c);data['_sequences']=c.execute("SELECT jsonb_agg(jsonb_build_array(sequencename,last_value) ORDER BY sequencename) FROM pg_sequences WHERE schemaname='lajur'").fetchone()[0];return data
    with settings(),real(**base,autocommit=True) as admin,limited('a') as a:
        assert admin.execute('SELECT oid FROM pg_database WHERE datname=%s',(name,)).fetchone() is None,'Inspect existing restore DB; do not repeat/drop'
        before=snapshot(admin);dump=run(['docker','exec',T,'pg_dump','-w','-U','postgres','-Fc','-d','postgres']);path=B/'after-0016.dump';path.write_bytes(dump);path.chmod(0o600)
        admin.execute('CREATE DATABASE parsial_restore_check TEMPLATE template0');run(['docker','exec','-i',T,'pg_restore','-w','-U','postgres','--exit-on-error','--single-transaction','-d',name],dump)
        with real(**dict(base,dbname=name),autocommit=True) as restored,limited('a',name) as ar,limited('b',name) as br:
            assert snapshot(restored)==before and gate.ready(ar) and partial.ready(ar) and gate.ready(br)
            events=ar.execute('''SELECT k.asal_id,k.permintaan_id,k.payload FROM lajur.koreksi_dokumen_biaya k
               WHERE EXISTS(SELECT FROM lajur.jangkar_item_biaya m JOIN lajur.pembayaran_biaya_terbaca p
                ON (p.perusahaan_id,p.dokumen_id,p.urutan)=(m.perusahaan_id,m.jangkar_dokumen_id,m.jangkar_urutan)
                WHERE (m.perusahaan_id,m.dokumen_id)=(k.perusahaan_id,k.asal_id)) ORDER BY k.waktu DESC LIMIT 1''').fetchall();assert events
            for source,key,payload in events:
                args=(source,payload['revisi'],key,payload['referensi'],Jsonb(payload['item']),payload['alasan'])
                assert ar.execute(CALL,args).fetchone()==a.execute(CALL,args).fetchone()
                rejected(lambda:ar.execute("SELECT lajur.bayar_item_biaya(%s,1::smallint,%s,%s,'1110',1)",(source,uuid4(),DAY)))
            ctx=ar.execute('''SELECT jenis,dokumen_id,urutan,pembayaran_id,permintaan_id,payload FROM lajur.konteks_pembayaran_biaya
              WHERE dokumen_id<>jangkar_dokumen_id ORDER BY jenis LIMIT 8''').fetchall();assert any(c[0]=='bayar' for c in ctx) and any(c[0]=='balik' for c in ctx)
            legacy=ar.execute("SELECT DISTINCT ON(jenis) jenis,dokumen_id,urutan,pembayaran_id,permintaan_id,payload FROM lajur.konteks_pembayaran_biaya WHERE dokumen_id=jangkar_dokumen_id ORDER BY jenis,permintaan_id").fetchall();assert legacy
            for kind,doc,no,payment,key,payload in ctx+legacy:
                if kind=='bayar':q='SELECT lajur.bayar_item_biaya(%s,%s::smallint,%s,%s,%s,%s)';args=(doc,no,key,date.fromisoformat(payload['tanggal']),payload['kas'],payload['jumlah'])
                else:q='SELECT lajur.balik_pembayaran_item_biaya(%s,%s,%s,%s,%s)';args=(doc,payment,key,date.fromisoformat(payload['tanggal']),payload['alasan'])
                assert ar.execute(q,args).fetchone()==a.execute(q,args).fetchone()
            assert ar.execute('SELECT lajur.cek_konteks_bayar_biaya()').fetchone()==(True,)
            assert reports.pengakuan(ar,DAY)==reports.pengakuan(a,DAY) and all(v[-1]==0 for v in reports.pengakuan(ar,date(2026,12,31))[1])
            assert not br.execute('SELECT * FROM lajur.item_biaya_terbaca WHERE dokumen_id=%s',(ctx[0][1],)).fetchall()
            rejected(lambda:ar.execute('SELECT * FROM lajur.pembayaran_item_biaya'),('42501',))
            assert snapshot(restored)==before and snapshot(admin)==before
        summary=dict(status='PASS',target_id=T,database=name,tables=len(before)-1,backup_sha256=hashlib.sha256(dump).hexdigest(),backup_bytes=len(dump),scope='Same-cluster0016 all table data/role bindings/sequence last_value; views/ACL/gates, partial edit and legacy/V2 PMT+REV replay, old-source rejection, tenant/APcontrol. Not is_called/allclusterACL/crosscluster/hosted.')
        (B/'0016-restore-summary.json').write_text(json.dumps(summary,indent=2));print('PASS post0016 empty-DB restore:46 tables+anchors/context/rolebindings/sequence last_values, viewACL/gates, partial+legacy/V2 replay, isolation/control0; source unchanged',flush=True)

if __name__=='__main__':checks()
