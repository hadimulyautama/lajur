"""HTTP/form outcomes without claiming PostgreSQL or browser QA."""
import sys,unittest
from pathlib import Path
from uuid import uuid4
from types import SimpleNamespace
from contextlib import nullcontext,contextmanager
from unittest.mock import patch,MagicMock
from html.parser import HTMLParser
import psycopg
from starlette.datastructures import FormData
from fastapi import HTTPException
from fastapi.responses import HTMLResponse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import penjualan_barang as domain,penjualan_barang_web as ui,penjualan_barang_tampilan as view
from test_penjualan_barang import entry


def body(action='simpan'):
    return FormData([*entry().items(),('aksi',action)])


def response(title,html,active,status_code=200,**kwargs):return SimpleNamespace(body=html,code=status_code)


class Flow(unittest.TestCase):
    def test_csrf_and_company_are_checked_before_writer(self):
        data=domain.form_values(body());active=(uuid4(),uuid4(),'session')
        with patch.object(ui,'session_for',return_value=active),patch.object(ui.web,'_csrf',side_effect=HTTPException(403,'CSRF')),patch.object(domain,'store') as store:
            with self.assertRaises(HTTPException) as e:ui.authorize(SimpleNamespace(),data)
            self.assertEqual(e.exception.status_code,403);store.assert_not_called()
        with patch.object(ui,'session_for',return_value=active),patch.object(ui.web,'_csrf'),patch.object(ui.web,'_check_company',side_effect=HTTPException(409,'company')),patch.object(domain,'store') as store:
            with self.assertRaises(HTTPException):ui.authorize(SimpleNamespace(),data)
            store.assert_not_called()

    def test_read_failure_is_not_uncertain_posting(self):
        with patch.object(ui,'authorize',return_value=(uuid4(),uuid4(),'s')),patch.object(ui.web,'_principal',side_effect=psycopg.OperationalError('fixture')),patch.object(ui,'response_page',side_effect=response),patch.object(domain,'store') as store:
            r=ui.save(SimpleNamespace(),uuid4(),body('hitung'))
        self.assertEqual(r.code,503);self.assertIn('tidak ada perubahan disimpan',r.body);self.assertIn('data-uncertain="0"',r.body);store.assert_not_called()

    def test_json_read_failure_has_no_fingerprint_or_uncertain_receipt(self):
        with patch.object(ui,'authorize',return_value=(uuid4(),uuid4(),'s')),patch.object(ui.gate,'configured',return_value=True),patch.object(ui.web,'_principal',side_effect=psycopg.OperationalError('fixture')),patch.object(ui,'checked_json',side_effect=lambda req,active,data,code=200:(data,code)):
            data,code=ui.preview(SimpleNamespace(),uuid4(),body('hitung'))
        self.assertEqual(code,503);self.assertNotIn('fingerprint',data);self.assertIn('tidak ada perubahan disimpan',data['error'])

    def test_redirect_only_after_transaction_commits(self):
        steps=[];ident=uuid4()
        @contextmanager
        def conn(*args,**kwargs):
            steps.append('begin');yield object();steps.append('commit')
        def store(*args):steps.append('writer');return ident
        with patch.object(ui,'authorize',return_value=(uuid4(),uuid4(),'s')),patch.object(ui.web,'_principal',side_effect=conn),patch.object(ui,'available',return_value=True),patch.object(ui.gate,'configured',return_value=True),patch.object(domain,'receipt',return_value=None),patch.object(domain,'store',side_effect=store):
            r=ui.save(SimpleNamespace(),ident,body())
        self.assertEqual(steps,['begin','writer','commit']);self.assertEqual(r.status_code,303);self.assertEqual(r.headers['location'],domain.BASE+'/'+str(ident))

    def test_commit_disconnect_preserves_identity_and_locks_input(self):
        data=body();ident=uuid4()
        @contextmanager
        def conn(*args,**kwargs):
            yield object();raise psycopg.OperationalError('commit result unknown')
        with patch.object(ui,'authorize',return_value=(uuid4(),uuid4(),'s')),patch.object(ui.web,'_principal',side_effect=conn),patch.object(ui,'available',return_value=True),patch.object(ui.gate,'configured',return_value=True),patch.object(domain,'receipt',return_value=None),patch.object(domain,'store',return_value=ident),patch.object(ui,'response_page',side_effect=response):
            r=ui.save(SimpleNamespace(),ident,data)
        self.assertEqual(r.code,503);self.assertIn('data-uncertain="1"',r.body);self.assertIn('data-retry',r.body);self.assertIn(data['permintaan'],r.body);self.assertIn(str(ident),r.body)

    def test_paused_flag_accepts_known_replay_but_rejects_new(self):
        for known in (None,(uuid4(),)):
            with self.subTest(known=bool(known)),patch.object(ui,'authorize',return_value=(uuid4(),uuid4(),'s')),patch.object(ui.web,'_principal',return_value=nullcontext(object())),patch.object(ui,'available',return_value=True),patch.object(ui.gate,'configured',return_value=False),patch.object(domain,'receipt',return_value=known),patch.object(domain,'store',return_value=uuid4()) as store,patch.object(domain,'options',return_value={}),patch.object(domain,'current_policy',return_value=None),patch.object(ui,'response_page',side_effect=response):
                r=ui.save(SimpleNamespace(),uuid4(),body())
            self.assertEqual(store.call_count,int(bool(known)));self.assertEqual(r.status_code if known else r.code,303 if known else 503)

    def test_form_escaping_and_successful_recovery_controls(self):
        values=domain.form_values(body());values['referensi']='<img onerror=alert(1)>'
        values['items'][0]['satuan']='<img src=x onerror=alert(1)>'
        html=view.editor(uuid4(),values,error='<script>x</script>',uncertain=True)
        self.assertNotIn('<img onerror',html);self.assertIn('&lt;img',html);self.assertIn('&lt;script&gt;x',html);self.assertNotIn('<img src=x',html)
        class Controls(HTMLParser):
            def __init__(self):super().__init__();self.depth=0;self.disabled=[];self.names=[]
            def handle_starttag(self,tag,attrs):
                a=dict(attrs)
                if tag=='fieldset':self.disabled.append('disabled' in a)
                if tag=='input' and not any(self.disabled) and 'name' in a:self.names.append(a['name'])
            def handle_endtag(self,tag):
                if tag=='fieldset':self.disabled.pop()
        parser=Controls();parser.feed(html)
        self.assertEqual(set(parser.names),set(domain.FIELDS)|set(domain.ITEM_FIELDS));self.assertEqual(len(parser.names),len(set(parser.names)))
        form=html.split('</form>')[0];self.assertNotIn('>Batal</a>',form)
        self.assertLess(form.index('data-recovery-summary'),form.index('<fieldset disabled'))

    def test_source_links_are_module_typed_and_never_arbitrary_urls(self):
        ident=str(uuid4())
        self.assertEqual(domain.source_url({'asal':{'modul':'konversi','dokumen_asal':ident}}),'/manufaktur/konversi/'+ident)
        for origin in ({'modul':'javascript:','dokumen_asal':ident},{'modul':'konversi','dokumen_asal':'../../outside'}):self.assertIsNone(domain.source_url({'asal':origin}))

    def test_static_routes_before_uuid_and_script_immediately_follows_form(self):
        paths=[r.path for r in ui.router.routes]
        for path in ('/baru','/pilihan','/status/{key}'):self.assertLess(paths.index(domain.BASE+path),paths.index(domain.BASE+'/{ident}'))
        html=view.editor(uuid4(),domain.form_values(body()))
        self.assertIn('</form><script>(()=>{',html);self.assertNotIn('data-add',html)


class Streaming(unittest.IsolatedAsyncioTestCase):
    async def test_scaffold_before_any_database_lookup(self):
        active=('actor','company','session');req=SimpleNamespace(url=SimpleNamespace(path=domain.BASE+'/baru'),cookies={'lajur_csrf':'fixture'});calls=[]
        with patch.object(ui,'session_for',return_value=active),patch.object(ui.web,'_session',return_value=active),patch.object(ui.web,'_page',return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')),patch.object(ui.web,'_principal',side_effect=lambda *a,**k:calls.append('query') or (_ for _ in ()).throw(psycopg.OperationalError('not yet'))):
            r=ui.new(req);first=await anext(r.body_iterator)
        self.assertEqual(calls,[])
        for label in ('Faktur Barang','Simpan Faktur Barang','Jatuh tempo','Harga jual per satuan','data-loading="1"','aria-current="page"'):self.assertIn(label,first)


if __name__=='__main__':unittest.main()
