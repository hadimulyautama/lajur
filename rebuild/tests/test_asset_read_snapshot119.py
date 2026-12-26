"""Focused contract checks for one verified read snapshot per asset GET."""
import sys,unittest
from contextlib import ExitStack,contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from uuid import uuid4
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parents[1]/'tools')]
from fastapi import HTTPException
from app import pembelian_aset65_web as page

class AssetSnapshot(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.active=(uuid4(),uuid4(),'csrf');self.ident=uuid4()
  self.record=dict(id=self.ident,jenis='pembelian',nomor='AUDIT-1')
  self.values=dict(jenis='pembelian',raw=dict(pemasok=str(uuid4())))
  self.request=SimpleNamespace(cookies={'lajur_csrf':'csrf'})
  self.conn=Mock();self.conn.execute.return_value.fetchone.return_value=('pembelian',None)
  self.opened=[]
  @contextmanager
  def principal(active,**kw):
   self.assertEqual(active,self.active);self.assertEqual(kw,dict(read_snapshot=True))
   self.opened.append(self.conn);yield self.conn
  def mocked(obj,name,**kw):
   return self.stack.enter_context(patch.object(obj,name,**kw))
  self.mocked=mocked
  mocked(page,'active_session',return_value=self.active)
  self.verify=mocked(page,'verify')
  mocked(page.web,'_principal',side_effect=principal)
  mocked(page,'read_record',return_value=self.record)
  mocked(page.form,'initial',return_value=self.values)
  self.options=dict(items=[],more=False)
  self.lookup=mocked(page.ui,'lookup_choices',return_value=self.options)
  mocked(page.view,'nav',return_value='')
  mocked(page.view,'link',return_value='')
  mocked(page,'response',side_effect=lambda body,active,code=200:(body,code))
 def once(self):
  self.assertEqual(len(self.opened),1);self.verify.assert_called_once_with(self.conn)
 def test_edit_reads_options_and_source_in_one_snapshot(self):
  editor=self.mocked(page.editor,'editor',return_value='form')
  self.assertEqual(page.edit(self.request,self.ident),('form',200));self.once()
  self.lookup.assert_called_once_with(self.conn,'pemasok',selected=self.values['raw']['pemasok'])
  self.assertIs(editor.call_args.args[2],self.options)
 def test_duplicate_retains_notice_and_options_without_second_principal(self):
  self.mocked(page.domain,'duplicate_values',return_value=self.values['raw'])
  editor=self.mocked(page.editor,'editor',return_value='form')
  body,code=page.duplicate(self.request,self.ident);self.once()
  self.assertEqual(code,200);self.assertIn('pembayaran dan jurnal sumber tidak disalin',body)
  self.assertIsNone(editor.call_args.args[3]);self.assertIs(editor.call_args.args[2],self.options)
 def test_detail_reuses_full_record_after_scope_check(self):
  self.mocked(page.domain,'tax_ready',return_value=True)
  rendered=self.mocked(page.view,'detail',return_value='detail')
  self.mocked(page.gate,'writable',return_value=False)
  self.mocked(page.web,'_stream_page',side_effect=lambda title,active,req,load,*a,**kw:load())
  actor=uuid4();self.record['versions']=[(1,'buat','tercatat',actor,None,{})];names=self.mocked(page,'labels',return_value={actor:'staf@contoh.invalid'})
  sources=self.mocked(page.domain,'source_names',return_value={})
  body=page.detail(self.request,self.ident);self.once();self.assertIn('detail',body);sources.assert_called_once_with(self.conn,self.record)
  names.assert_called_once_with(self.active[1],{actor});self.assertEqual(self.record['nama_pelaku'],{actor:'staf@contoh.invalid'})
  self.assertIs(rendered.call_args.args[0],self.record);self.assertFalse(rendered.call_args.kwargs['writable'])
 def test_missing_or_foreign_document_still_returns404_before_stream(self):
  self.conn.execute.return_value.fetchone.return_value=None
  stream=self.mocked(page.web,'_stream_page')
  with self.assertRaises(HTTPException)as result:page.detail(self.request,self.ident)
  self.assertEqual(result.exception.status_code,404);stream.assert_not_called();page.read_record.assert_not_called();self.once()
 def test_source_order_redirect_still_avoids_loading_unneeded_record(self):
  target=uuid4();self.conn.execute.return_value.fetchone.return_value=('penawaran',target)
  result=page.detail(self.request,self.ident);self.once()
  self.assertEqual(result.status_code,303);self.assertIn(str(target),result.headers['location']);page.read_record.assert_not_called()
 def test_finance_get_reuses_options_in_verified_snapshot(self):
  values=dict(dp_sumber='',items=[])
  self.mocked(page,'financial_values',return_value=values)
  self.mocked(page.domain,'accounts',return_value=dict(aset=[],dp=[],utang=[],kas=[]))
  self.mocked(page.domain,'tax_ready',return_value=False)
  choices=self.mocked(page.domain,'dp_choices',return_value=self.options)
  render=self.mocked(page.view,'finance_form',return_value='finance')
  self.assertEqual(page.financial_form(self.request,self.ident,'alokasi'),('finance',200));self.once()
  choices.assert_called_once_with(self.conn,self.ident,selected='')
  self.assertIs(render.call_args.args[3]['dp_sumber'],self.options)
 def test_uncertain_post_recovery_never_reads_fresh_options(self):
  render=self.mocked(page.view,'finance_form',return_value='held')
  self.assertEqual(page.finance_form(self.request,self.active,self.record,'alokasi',dict(dp_sumber='',items=[]),uncertain=True,code=503),('held',503))
  self.assertEqual(self.opened,[]);self.assertTrue(render.call_args.kwargs['uncertain'])
if __name__=='__main__':unittest.main()
