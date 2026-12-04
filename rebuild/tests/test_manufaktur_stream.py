"""Operator shell precedes catalog IO; save errors retain the editable body."""
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4
import os,sys,unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.responses import HTMLResponse
from app import manufaktur_web as page,web
from test_manufaktur import fixture


class ManufacturingWebTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        p=patch.object(web,'_settings',return_value=('fixture.up.railway.app',b'synthetic-only-form-context-key-12345'));p.start();self.addCleanup(p.stop)

    async def test_shell_has_single_disabled_save_before_any_lookup(self):
        calls=[]
        class Empty:
            def execute(self,sql,params=()):calls.append(sql);return self
            def fetchall(self):return []
            def fetchone(self):return (False,)
        active=(uuid4(),uuid4(),'hash')
        req=SimpleNamespace(url=SimpleNamespace(path='/manufaktur/baru',query=''),cookies={'lajur_csrf':'token'})
        with patch.dict(os.environ,{'LAJUR_PRODUK_ENABLED':'1','LAJUR_MANUFAKTUR_ENABLED':'1'}),patch.object(web,'_page',return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')),patch.object(web,'_session',return_value=active),patch.object(web,'_principal',return_value=nullcontext(Empty())):
            result=page.new(req);first=await anext(result.body_iterator)
            self.assertEqual(calls,[])
            for label in ('Nama produk','Hasil produksi','Bahan / komponen','Hasil samping','Biaya produksi','Simpan produk manufaktur'):self.assertIn(label,first)
            self.assertIn('fieldset class="fields" disabled',first)
            second=await anext(result.body_iterator)
            self.assertTrue(calls);self.assertIn('data-loading="0"',second)
            self.assertEqual(second.count('>Simpan produk manufaktur</button>'),1)
            self.assertNotIn('action="/produk/',second);self.assertIn('action="/manufaktur/',second)
            self.assertEqual(result.headers['cache-control'],'no-store')

    async def test_validation_failure_preserves_input_without_writer(self):
        active=(uuid4(),uuid4(),'hash');ident=uuid4()
        data=fixture(bahan_jumlah='salah ketik',formula_catatan='Tetap utuh',revisi='0')
        req=SimpleNamespace()
        class Empty:
            def execute(self,*args):return self
            def fetchall(self):return []
            def fetchone(self):return (False,)
        def response(title,body,*args,**kwargs):return HTMLResponse(body,status_code=args[1] if len(args)>1 else 200)
        with patch.object(page.catalog,'authorize_form',return_value=active),patch.object(web,'_principal',return_value=nullcontext(Empty())),patch.object(page,'response_page',side_effect=response):
            result=page.save(req,ident,data)
        self.assertEqual(result.status_code,422)
        self.assertIn('salah ketik',result.body.decode());self.assertIn('Tetap utuh',result.body.decode())
        self.assertIn(data['permintaan'],result.body.decode())


    async def test_invalid_formula_revision_keeps_input_instead_of_error500(self):
        active=(uuid4(),uuid4(),'hash');ident=uuid4();data=fixture(revisi='0',revisi_formula='abc',formula_catatan='Tetap tersedia')
        class Empty:
            def execute(self,*a):return self
            def fetchall(self):return []
            def fetchone(self):return (False,)
        def response(title,body,*args,**kwargs):return HTMLResponse(body,status_code=args[1] if len(args)>1 else 200)
        with patch.object(page.catalog,'authorize_form',return_value=active),patch.object(web,'_principal',return_value=nullcontext(Empty())),patch.object(page,'response_page',side_effect=response):
            result=page.save(SimpleNamespace(),ident,data)
        self.assertEqual(result.status_code,422);self.assertIn('Tetap tersedia',result.body.decode());self.assertIn('value="abc"',result.body.decode())

    async def test_known_replay_while_paused_opens_its_receipt(self):
        active=(uuid4(),uuid4(),'hash');ident=uuid4();data=fixture(revisi='0')
        data.update(profil_aset='1300',profil_hpp='5100',profil_aktif='1',profil_revisi='0',profil_kontrak=page.produk_persediaan.token(active,ident,0,0,0,data['permintaan']))
        class Known:
            def execute(self,sql,params=()):return self
            def fetchone(self):return (active[0],ident,'1')
        with patch.object(page.catalog,'authorize_form',return_value=active),patch.object(web,'_principal',return_value=nullcontext(Known())),patch.object(page.gate,'installed',return_value=True),patch.object(page.gate,'ready',return_value=True),patch.object(page.gate,'enabled',return_value=False),patch.object(page.produk_persediaan,'manufacturing') as compose:
            response=page.save(SimpleNamespace(),ident,data)
        compose.assert_called_once()  # Adapter replay/atomicity has separate unit + PostgreSQL acceptance.
        self.assertEqual(response.status_code,303)
        self.assertEqual(response.headers['location'],'/manufaktur/hasil/'+data['permintaan'])


if __name__=='__main__':unittest.main()
