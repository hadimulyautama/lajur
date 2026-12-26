"""Operator stock shortcut keeps existing authorization and per-warehouse report."""
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
from uuid import UUID
import sys,unittest
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parent)]
from fastapi import HTTPException
from app import persediaan_web as inventory,saldo_awal_web as stock,web
from test_master_cards70 import Markup
P=UUID(int=3);SESSION=(UUID(int=1),UUID(int=2),'synthetic')
class Navigation(unittest.TestCase):
 def test_operational_destinations_keep_one_current_and_reports_use_catalogue(self):
  for current in ('gudang','barang','saldo-awal','transfer','stok'):
   dom=Markup(inventory.header(current))
   self.assertEqual(sum(t=='span'and a.get('aria-current')=='page'for t,a in dom.tags),1)
   destinations={a['href'] for t,a in dom.tags if t=='a'and a.get('href','').startswith('/persediaan/')}
   self.assertEqual(destinations,{'/persediaan/'+slug for slug in ('gudang','barang','saldo-awal','transfer','stok') if slug!=current})
  report=Markup(inventory.header('kartu-stok'))
  self.assertFalse(any(t=='nav'for t,a in report.tags))
 def test_archived_profile_keeps_stock_shortcut_outside_mobile_detail_anchor(self):
  html=inventory.listing('barang','','semua',1,[(P,'QA','Beras <QA>','kg','1300','Persediaan','5100','HPP',False,False,False)])
  dom=Markup(html);links=[a for t,a in dom.tags if t=='button'and a.get('class')=='stock-shortcut']
  self.assertEqual(len(links),1);self.assertEqual(links[0]['aria-label'],'Lihat Stok: Beras <QA>')
  self.assertTrue(any(t=='form'and a.get('method')=='get'and a.get('action')=='/persediaan/stok'for t,a in dom.tags))
  self.assertTrue(any(t=='input'and a.get('type')=='hidden'and a.get('name')=='barang'and a.get('value')==str(P)for t,a in dom.tags))
  self.assertEqual(dom.nested_controls,[])
  self.assertIn('data-mobile-actions="1"',html);self.assertIn('&lt;QA&gt;',html)
  self.assertEqual(len(dom.cards()),1);self.assertEqual(dom.cards()[0]['href'],'/persediaan/barang/'+str(P))
  self.assertNotIn('<a',html.split('class="transaction-mobile-card"',1)[1].split('</a>',1)[0])
 def test_no_shortcut_is_fabricated_for_loading_empty_or_warehouse(self):
  for tab,rows in [('barang',None),('barang',[]),('gudang',[(P,'G','Gudang QA','QA',True)])]:
   self.assertNotIn('Lihat Stok',inventory.listing(tab,'','aktif',1,rows))
 def test_shortcut_target_retains_validation_and_no_cross_company_fallback(self):
  request=SimpleNamespace()
  def render(title,session,request,load,*args,**kwargs):return load()
  conn=Mock();conn.execute.return_value.fetchone.return_value=None
  with patch.object(stock,'session_for',return_value=SESSION),patch.object(web,'_stream_page',side_effect=render),patch.object(web,'_principal',return_value=nullcontext(conn)),patch.object(stock,'available',return_value=True),patch.object(stock.domain,'card')as calculate:
   with self.assertRaises(HTTPException)as absent:stock.card(request,barang=str(P))
   self.assertEqual(absent.exception.status_code,404);calculate.assert_not_called()
   with self.assertRaises(HTTPException)as malformed:stock.card(request,barang='invalid')
   self.assertEqual(malformed.exception.status_code,422)
 def test_existing_admin_gate_denies_before_company_connection(self):
  identity=Mock();identity.__enter__=Mock(return_value=identity);identity.__exit__=Mock()
  identity.execute.return_value.fetchone.return_value=None
  with patch.object(web.identity_stream116,'lease',return_value=nullcontext(identity)),patch.object(web.db,'perusahaan')as connect:
   with self.assertRaises(HTTPException)as denied:web._principal(SESSION,read_snapshot=True)
   self.assertEqual(denied.exception.status_code,403);connect.assert_not_called()
   self.assertIn("m.peran='admin'",identity.execute.call_args.args[0])
if __name__=='__main__':unittest.main()
