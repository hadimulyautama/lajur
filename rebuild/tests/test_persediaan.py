"""Targeted regression for stable master identity and recovery after an uncertain save."""
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID
import sys,unittest
import psycopg
from starlette.datastructures import FormData
from fastapi.responses import HTMLResponse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import persediaan as domain,persediaan_web as ui,web
A=UUID('11111111-1111-4111-8111-111111111111')
C=UUID('22222222-2222-4222-8222-222222222222')
P=UUID('33333333-3333-4333-8333-333333333333')
SESSION=(A,C,'hash')

def data(**extra):
    return FormData(dict(csrf='csrf',company=str(C),revisi='0',produk_id=str(P),akun_persediaan='1300',akun_hpp='5100',aktif='1',**extra))


class MasterContract(unittest.TestCase):
    def test_duplicate_authority_fields_rejected(self):
        pairs=list(data().multi_items())+[('company',str(C))]
        with self.assertRaises(domain.IsianTidakValid):domain.form_values(FormData(pairs),domain.PROFILE_FIELDS)

    def test_invalid_revision_and_unrepresentable_code_rejected(self):
        for revision in ('-1','1.0','2147483647',' 0 0'):
            pairs=[(k,revision if k=='revisi' else v) for k,v in data().multi_items()]
            with self.assertRaises(domain.IsianTidakValid):domain.form_values(FormData(pairs),domain.PROFILE_FIELDS)
        with self.assertRaises(domain.IsianTidakValid):domain.warehouse_parameters(dict(kode='A B',nama='Gudang',lokasi_fisik='Pabrik',catatan='',aktif='1'))

    def test_repeated_create_binds_same_uuid_without_sku_lookup(self):
        calls=[]
        class Connection:
            def execute(self,sql,args):calls.append((sql,args))
        req=SimpleNamespace()
        with patch.object(ui,'session_for',return_value=SESSION),patch.object(web,'_csrf'),patch.object(web,'_principal',return_value=nullcontext(Connection())):
            for _ in range(2):self.assertEqual(ui.save('barang',req,data()).status_code,303)
        self.assertEqual(len(calls),2)
        self.assertTrue(all(sql.startswith('SELECT lajur.simpan_profil_persediaan') for sql,_ in calls))
        self.assertEqual(calls[0][1],calls[1][1]);self.assertEqual(calls[0][1][0],P)

    def test_uncertain_database_outcome_keeps_uuid_values_and_disables_submit(self):
        with patch.object(ui,'session_for',return_value=SESSION),patch.object(web,'_csrf'),patch.object(web,'_principal',side_effect=psycopg.OperationalError('offline')),patch.object(web,'_page',side_effect=psycopg.OperationalError('offline')):
            response=ui.save('barang',SimpleNamespace(),data())
        body=response.body.decode()
        self.assertEqual(response.status_code,503)
        self.assertIn(f'value="{P}" selected',body)
        self.assertIn('value="1300"',body);self.assertIn('value="5100"',body)
        self.assertIn('<button disabled>Simpan profil',body)
        self.assertIn('/persediaan/barang/'+str(P),body)
        self.assertEqual(response.headers['cache-control'],'no-store')

    def test_read_only_maintenance_keeps_input_without_retry(self):
        for error in (psycopg.errors.ActiveSqlTransaction,psycopg.errors.ReadOnlySqlTransaction):
            with patch.object(ui,'session_for',return_value=SESSION),patch.object(web,'_csrf'),patch.object(web,'_principal',side_effect=error('maintenance')) as principal,patch.object(web,'_page',side_effect=psycopg.OperationalError('offline')):
                response=ui.save('barang',SimpleNamespace(),data())
            self.assertEqual(response.status_code,503)
            self.assertEqual(principal.call_count,1)
            self.assertIn(f'value="{P}" selected',response.body.decode())
            self.assertIn('<button disabled>Simpan profil',response.body.decode())

    def test_archive_and_audit_render_human_values_without_internal_snapshot(self):
        from datetime import datetime,timezone
        body=ui.editor('gudang',SESSION,'csrf',P,2,dict(kode='G1',nama='<script>bad()</script>',lokasi_fisik='Pabrik',catatan='',aktif='0'),audit=[(2,datetime(2026,11,26,tzinfo=timezone.utc),dict(perusahaan_id=str(C),kode='G1',nama='<script>bad()</script>',lokasi_fisik='Pabrik',catatan='',aktif=False))])
        self.assertNotIn('<script>bad()',body);self.assertIn('&lt;script&gt;bad()',body)
        self.assertIn('<dt>Lokasi fisik</dt>',body);self.assertNotIn("'perusahaan_id':",body)
        self.assertIn('26-11-2026',body)


class StreamingContract(unittest.IsolatedAsyncioTestCase):
    async def test_forms_render_before_master_queries(self):
        calls=[]
        class Empty:
            def execute(self,sql,args=()):calls.append(sql);return self
            def fetchall(self):return []
        with patch.object(ui,'session_for',return_value=SESSION),patch.object(web,'_page',return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')),patch.object(web,'_session',return_value=SESSION),patch.object(web,'_principal',return_value=nullcontext(Empty())):
            for tab in ('gudang','barang'):
                calls.clear();req=SimpleNamespace(cookies={'lajur_csrf':'csrf'},url=SimpleNamespace(path='/persediaan/'+tab+'/baru',query=''))
                response=ui.form_page(tab,req,new=True)
                first=await anext(response.body_iterator)
                self.assertFalse(calls);self.assertIn('<fieldset disabled',first)
                self.assertIn('Batal',first);self.assertIn('Persediaan hanya untuk barang milik perusahaan aktif',first)
                second=await anext(response.body_iterator)
                self.assertIn('Simpan',second)
                self.assertNotIn('Data belum dapat ditampilkan',second)


if __name__=='__main__':unittest.main()
