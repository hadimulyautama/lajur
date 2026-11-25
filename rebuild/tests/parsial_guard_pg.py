"""Metadata/data corruption probes against synthetic0016 only; every probe restores in finally."""
import hashlib,json,os,pathlib,subprocess
from unittest.mock import patch
from uuid import uuid4
from psycopg.types.json import Jsonb
from biaya_terutang_pg import settings,limited
from kontak_pg import base,real
from koreksi_dokumen_pg import all_rows,rejected,ap,DAY,CALL
from parsial_koreksi_pg import FLAGS,PAY
from app import dokumen_biaya_parsial_gate as gate,dokumen_biaya_gate as parent


def checks():
    assert os.environ.get('LAJUR_AUDIT_PORT_ADAPTER')=='synthetic-only-15439'
    state=json.loads(pathlib.Path('/private/tmp/lajur-parsial-0016-current.json').read_text());B=pathlib.Path(state['base']);T=state['target_id']
    assert T=='ee5dfc5696fa3ca8e54a643f44d489a1d5a624b4f18df3ebe3b572082e0c1ed9'
    root=pathlib.Path(__file__).resolve().parents[1]
    with settings(),patch.dict(os.environ,FLAGS),real(**base,autocommit=True) as admin,limited('a') as a:
        assert gate.ready(a) and parent.ready(a)
        rendered=subprocess.run(['python3','-B',str(root/'tools/migrasi_koreksi_parsial.py'),'--sql'],capture_output=True,check=True).stdout
        for label,alter,restore in (
            ('private-base-exec','GRANT EXECUTE ON FUNCTION lajur.posting_biaya_dasar(uuid,integer,uuid) TO lajur_pilot_a','REVOKE EXECUTE ON FUNCTION lajur.posting_biaya_dasar(uuid,integer,uuid) FROM lajur_pilot_a'),
            ('deferred-trigger','ALTER TABLE lajur.pembayaran_item_biaya DISABLE TRIGGER pembayaran_wajib_konteks','ALTER TABLE lajur.pembayaran_item_biaya ENABLE TRIGGER pembayaran_wajib_konteks')):
            before=all_rows(admin);admin.execute(alter)
            try:
                assert not gate.ready(a) and not parent.ready(a)
                result=subprocess.run(['docker','exec','-i',T,'psql','-X','-qAtw','-v','ON_ERROR_STOP=1','-U','postgres','-d','postgres'],input=rendered,capture_output=True)
                assert result.returncode!=0 and b'Metadata/ACL/guard0016' in result.stderr
                (B/('0016-metadata-'+label+'-denied.log')).write_bytes(result.stdout+result.stderr)
            finally:admin.execute(restore)
            assert gate.ready(a) and parent.ready(a) and all_rows(admin)==before
        print('PASS gate and rerun migration reject private EXEC/deferred-trigger drift before COMMIT; restored metadata/business unchanged',flush=True)
        # Remove an unused requested mapping only, leaving every original item/payment untouched.
        table='jangkar_item_biaya';row=admin.execute('''SELECT m.* FROM lajur.jangkar_item_biaya m WHERE NOT EXISTS(
          SELECT FROM lajur.konteks_pembayaran_biaya c WHERE (c.perusahaan_id,c.dokumen_id,c.urutan)=(m.perusahaan_id,m.dokumen_id,m.urutan))
          AND m.perusahaan_id=(SELECT perusahaan_id FROM lajur.prinsipal WHERE role_name='lajur_pilot_a') LIMIT 1''').fetchone();assert row
        before=all_rows(admin)
        admin.execute('ALTER TABLE lajur.jangkar_item_biaya DISABLE TRIGGER jangkar_item_tetap')
        try:admin.execute('DELETE FROM lajur.jangkar_item_biaya WHERE (perusahaan_id,dokumen_id,urutan)=(%s,%s,%s)',row[:3])
        finally:admin.execute('ALTER TABLE lajur.jangkar_item_biaya ENABLE TRIGGER jangkar_item_tetap')
        try:
            rejected(lambda:a.execute('SELECT * FROM lajur.item_biaya_terbaca LIMIT 1'))
            rejected(lambda:a.execute(PAY,(row[1],row[2],uuid4(),DAY,1)))
        finally:admin.execute('INSERT INTO lajur.jangkar_item_biaya VALUES(%s,%s,%s,%s,%s,%s)',row)
        assert all_rows(admin)==before and a.execute('SELECT lajur.cek_konteks_bayar_biaya()').fetchone()==(True,)
        c=admin.execute("SELECT c.* FROM lajur.konteks_pembayaran_biaya c WHERE c.jenis='bayar' AND c.perusahaan_id=%s LIMIT 1",(row[0],)).fetchone();assert c
        admin.execute('ALTER TABLE lajur.konteks_pembayaran_biaya DISABLE TRIGGER konteks_pembayaran_tetap')
        try:admin.execute('DELETE FROM lajur.konteks_pembayaran_biaya WHERE (perusahaan_id,permintaan_id)=(%s,%s)',c[:2])
        finally:admin.execute('ALTER TABLE lajur.konteks_pembayaran_biaya ENABLE TRIGGER konteks_pembayaran_tetap')
        try:rejected(lambda:a.execute('SELECT * FROM lajur.pembayaran_biaya_terbaca LIMIT 1'))
        finally:
            values=list(c);values[-1]=Jsonb(values[-1])
            # Lab-only restoration of the exact old ctx; operator has no runtime principal.
            admin.execute('ALTER TABLE lajur.konteks_pembayaran_biaya DISABLE TRIGGER konteks_wajib_sesuai')
            try:admin.execute('INSERT INTO lajur.konteks_pembayaran_biaya VALUES('+','.join(['%s']*len(values))+')',values)
            finally:admin.execute('ALTER TABLE lajur.konteks_pembayaran_biaya ENABLE TRIGGER konteks_wajib_sesuai')
        assert all_rows(admin)==before
        print('PASS missing mapping/context readers fail closed, payment cannot write, no SELF repair; exact rows restored, all hashes identical',flush=True)
        # A narrowly exposed synthetic writer deliberately omits context; deferred constraint must roll it all back.
        doc=uuid4();a.execute("SELECT lajur.simpan_draf_dokumen_biaya(%s,0,%s,'',%s,'GUARD-SYNTHETIC',%s)",(doc,uuid4(),DAY,Jsonb([ap(100)])))
        journal=a.execute('SELECT lajur.posting_multibaris_biaya(%s,1,%s)',(doc,uuid4())).fetchone()[0]
        admin.execute('''CREATE FUNCTION lajur.qa_orphan_payment(p_doc uuid,p_journal uuid,p_key uuid) RETURNS void
          LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE t uuid;u uuid; BEGIN
          SELECT perusahaan_id,pengguna_id INTO STRICT t,u FROM lajur.konteks();
          INSERT INTO lajur.pembayaran_item_biaya VALUES(t,p_doc,1,p_journal,u,p_key,'2026-07-13','1110',100); END$$''')
        admin.execute('ALTER FUNCTION lajur.qa_orphan_payment(uuid,uuid,uuid) OWNER TO lajur_pilot_owner');admin.execute('REVOKE ALL ON FUNCTION lajur.qa_orphan_payment(uuid,uuid,uuid) FROM PUBLIC');admin.execute('GRANT EXECUTE ON FUNCTION lajur.qa_orphan_payment(uuid,uuid,uuid) TO lajur_pilot_a')
        try:
            before=all_rows(admin);rejected(lambda:a.execute('SELECT lajur.qa_orphan_payment(%s,%s,%s)',(doc,journal,uuid4())));assert all_rows(admin)==before
        finally:admin.execute('DROP FUNCTION lajur.qa_orphan_payment(uuid,uuid,uuid)')
        print('PASS deferred PMT-context completeness rejects an old/unwrapped writer atomically at commit',flush=True)

if __name__=='__main__':checks()
