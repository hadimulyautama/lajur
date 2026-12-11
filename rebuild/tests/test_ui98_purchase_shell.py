"""Purchase-asset detail shell before data, with synthetic boundary adapters."""
from contextlib import contextmanager
from html.parser import HTMLParser
from types import SimpleNamespace
from unittest.mock import patch,Mock
from uuid import uuid4
import sys,unittest,asyncio
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pembelian_aset65_web as controller,pembelian_aset65_ui as view
from test_pembelian_aset65_workspace import record
from fastapi import HTTPException
from fastapi.responses import HTMLResponse
REAL_STREAM=controller.web._stream_page

class Navigation(HTMLParser):
 def __init__(self,html):super().__init__();self.navs=0;self.current=[];self.feed(html)
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='nav'and a.get('aria-label')=='Tahap Pembelian Aset':self.navs+=1
  if tag=='a'and a.get('aria-current')=='page':self.current.append(a['href'])

class DetailShell(unittest.TestCase):
 def setUp(self):
  self.document=record();self.ident=self.document['id'];self.actor,self.company=uuid4(),uuid4();self.connection=Mock();self.connection.execute.return_value.fetchone.return_value=('pembelian',None)
  @contextmanager
  def principal(*args,**kwargs):yield self.connection
  def stream(title,session,request,loader,scaffold,**kwargs):return SimpleNamespace(title=title,session=session,loader=loader,scaffold=scaffold,**kwargs)
  self.patches=[patch.object(controller,'active_session',return_value=(self.actor,self.company)),patch.object(controller.web,'_principal',side_effect=principal),patch.object(controller,'verify'),patch.object(controller.web,'_stream_page',side_effect=stream),patch.object(controller,'read_record',return_value=self.document),patch.object(controller.domain,'tax_ready',return_value=False),patch.object(controller.gate,'writable',return_value=False)]
  self.mocks=[p.start()for p in self.patches]
 def tearDown(self):
  for p in reversed(self.patches):p.stop()
 def test_all_stages_exist_before_aggregate_and_only_once_after_load(self):
  for stage,_ in controller.domain.STAGES:
   with self.subTest(stage=stage):
    self.mocks[4].reset_mock();response=controller.detail(Mock(),self.ident,tab=stage);self.mocks[4].assert_not_called()
    initial=Navigation(response.fixed);self.assertEqual(initial.navs,1);self.assertEqual(initial.current,[controller.domain.DETAIL+str(self.ident)+'?tab='+stage])
    content=response.loader();self.mocks[4].assert_called_once_with(self.connection,self.ident)
    self.assertEqual(Navigation(content).navs,0);self.assertEqual(Navigation(response.fixed+content).navs,1)
 def test_failed_aggregate_does_not_remove_or_replace_initial_navigation(self):
  response=controller.detail(Mock(),self.ident,tab='penerimaan');before=response.fixed
  self.mocks[4].side_effect=RuntimeError('Synthetic read failure')
  with self.assertRaises(RuntimeError):response.loader()
  self.assertEqual(response.fixed,before);self.assertEqual(Navigation(response.fixed).navs,1)
 def test_missing_or_foreign_tenant_document_fails_before_stream(self):
  self.connection.execute.return_value.fetchone.return_value=None
  with self.assertRaises(HTTPException)as raised:controller.detail(Mock(),self.ident,tab='tagihan')
  self.assertEqual(raised.exception.status_code,404);self.mocks[3].assert_not_called();self.mocks[4].assert_not_called()
 def test_invalid_stage_does_not_query_or_stream(self):
  with self.assertRaises(HTTPException)as raised:controller.detail(Mock(),self.ident,tab='not-a-stage')
  self.assertEqual(raised.exception.status_code,422);self.connection.execute.assert_not_called();self.mocks[3].assert_not_called()
 def test_quote_to_order_redirect_keeps_authoritative_order_and_stage(self):
  order=uuid4();self.connection.execute.return_value.fetchone.return_value=('penawaran',order)
  response=controller.detail(Mock(),self.ident,tab='penerimaan')
  self.assertEqual(response.status_code,303);self.assertEqual(response.headers['location'],controller.domain.DETAIL+str(order)+'?tab=penerimaan');self.mocks[3].assert_not_called()
 def test_existing_standalone_renderer_retains_navigation_by_default(self):
  self.assertEqual(Navigation(view.detail(self.document,'penerimaan',writable=False)).navs,1)
 def streamed(self,*,failure=False):
  request=SimpleNamespace(url=SimpleNamespace(path=controller.domain.DETAIL+str(self.ident),query='tab=penerimaan'))
  if failure:self.mocks[4].side_effect=RuntimeError('Synthetic aggregate failure')
  chunks=[]
  async def consume(response):
   first=await anext(response.body_iterator);chunks.append(first.decode()if isinstance(first,bytes)else first)
   self.mocks[4].assert_not_called();self.assertEqual(Navigation(chunks[0]).navs,1)
   async for chunk in response.body_iterator:chunks.append(chunk.decode()if isinstance(chunk,bytes)else chunk)
  with patch.object(controller.web,'_stream_page',REAL_STREAM),patch.object(controller.web,'_page',return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')),patch.object(controller.web,'_session',return_value=(self.actor,self.company)):
   response=controller.detail(request,self.ident,tab='penerimaan');asyncio.run(consume(response))
  return chunks
 def test_actual_stream_yields_navigation_before_running_aggregate(self):
  chunks=self.streamed();self.assertEqual(Navigation(''.join(chunks)).navs,1);self.assertIn('Rincian barang',chunks[1])
 def test_actual_stream_failure_keeps_navigation_and_error_within_same_shell(self):
  chunks=self.streamed(failure=True);body=''.join(chunks);self.assertEqual(Navigation(body).navs,1);self.assertIn('role="alert"',body);self.assertIn('Coba lagi',body)

if __name__=='__main__':unittest.main()
