"""A delayed catalog query must leave the staff form, table headings and navigation visible."""
import os
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.responses import HTMLResponse
from app import produk_web, web


class CatalogStream(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        p=patch.object(web,'_settings',return_value=('fixture.up.railway.app',b'synthetic-only-form-context-key-12345'));p.start();self.addCleanup(p.stop)

    async def test_first_chunk_has_page_structure_then_scoped_results(self):
        calls=[]
        class Empty:
            def execute(self,sql,params=()):
                calls.append(sql)
                return self
            def fetchall(self):
                return []
            def fetchone(self):return (False,)
        actor=('actor','company','csrf')
        with patch.dict(os.environ,{'LAJUR_PRODUK_ENABLED':'1'}), patch.object(
            web,'_page',return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')), patch.object(
            web,'_session',return_value=actor), patch.object(web,'_principal',return_value=nullcontext(Empty())):
            for handler,path,labels,loaded in (
                (produk_web.daftar,'/produk',('SKU','Harga jual','Tambah produk'),'Belum ada produk'),
                (produk_web.satuan,'/produk/satuan',('Kode','Kelompok','Simpan satuan'),'Belum ada satuan'),
                (produk_web.baru,'/produk/baru',('Nama produk','Satuan dasar','Simpan produk'),'Simpan produk')):
                calls.clear()
                req=SimpleNamespace(url=SimpleNamespace(path=path),cookies={'lajur_csrf':'test'})
                result=handler(req)
                first=await anext(result.body_iterator)
                self.assertFalse(calls)
                self.assertTrue(all(label in first for label in labels),path)
                second=await anext(result.body_iterator)
                self.assertTrue(calls)
                self.assertIn(loaded,second)
                self.assertEqual(result.headers['cache-control'],'no-store')


if __name__=='__main__':
    unittest.main()
