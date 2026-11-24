import sys
import unittest
from base64 import b64encode
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi.responses import HTMLResponse

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import kontak, kontak_csv, kontak_web as ui, web


class KontakTests(unittest.IsolatedAsyncioTestCase):
    async def test_table_actions_before_query_and_empty_state(self):
        calls=[]
        class Connection:
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def execute(self,sql,args): calls.append(True); return self
            def fetchall(self): return []
        session=(uuid4(),uuid4(),'csrf')
        request=SimpleNamespace(cookies={},url=SimpleNamespace(path='/kontak'))
        with patch.object(ui,'_session',return_value=session),patch.object(web,'_session',return_value=session), \
             patch.object(web,'_principal',side_effect=lambda *a,**kw:Connection()), \
             patch.object(web,'_page',return_value=HTMLResponse('LAJUR_PRIVATE_STREAM_CONTENT_7fb92')):
            response=ui.daftar(request)
            first=await anext(response.body_iterator)
            self.assertFalse(calls)
            for text in ('Tambah kontak','Kelola grup','Impor CSV','Cetak halaman ini','Nama','Telepon','Memuat','Ubah pilihan'):
                self.assertIn(text,first)
            second=await anext(response.body_iterator)
            self.assertTrue(calls)
            self.assertIn('Belum ada kontak aktif',second)
            self.assertIn('Daftar kontak',second)

    def test_image_size_and_format(self):
        self.assertTrue(kontak.photo_url(b64encode(bytes(96*96*3)).decode()).startswith('data:image/png;base64,iVBOR'))
        for bad in ('AAAA','x'*(96*96*4-1)+'=','<script>'):
            with self.assertRaises(kontak.IsianTidakValid): kontak.photo_pixels(bad)

    def test_csv_reversible_formula_escape(self):
        for val in ('=1+1','+62000','-kode','  @contoh',"'literal",'nama'):
            value=kontak_csv.safe_cell(val)
            if value!=val: self.assertEqual(value,"'"+val)
        with self.assertRaises(kontak.IsianTidakValid): kontak_csv.parse(b'no,name\n000,one\n')
        with self.assertRaises(kontak.IsianTidakValid): kontak_csv.parse(kontak_csv.export_data([]).encode())


if __name__=='__main__':
    unittest.main()
