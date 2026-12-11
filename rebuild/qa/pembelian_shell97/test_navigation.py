"""Registry behavior tests. No identity/database adapter or authorization claim."""
from pathlib import Path
from types import ModuleType
from unittest.mock import patch
from html.parser import HTMLParser
import importlib.util,os,sys,unittest
ROOT=Path(__file__).resolve().parents[3]
pkg=ModuleType('purchase_candidate');pkg.__path__=[];sys.modules[pkg.__name__]=pkg
spec=importlib.util.spec_from_file_location('purchase_candidate.navigasi_halaman',ROOT/'rebuild/app/navigasi_halaman.py')
helper=importlib.util.module_from_spec(spec);sys.modules[spec.name]=helper;spec.loader.exec_module(helper)
gate=ModuleType('purchase_candidate.aset_gate62');gate.enabled=lambda:True;sys.modules[gate.__name__]=gate
spec=importlib.util.spec_from_file_location('purchase_candidate.pembelian_navigasi67',ROOT/'rebuild/app/pembelian_navigasi67.py')
nav=importlib.util.module_from_spec(spec);sys.modules[spec.name]=nav;spec.loader.exec_module(nav)
FLAGS={'LAJUR_RECEIVING_ENABLED':'1','LAJUR_PURCHASING69_ENABLED':'1','LAJUR_SUPPLIER_MONEY71_ENABLED':'1'}
class Markup(HTMLParser):
 def __init__(self,source):super().__init__();self.anchors=[];self.nav=[];self.feed(source)
 def handle_starttag(self,tag,attrs):
  if tag=='a':self.anchors.append(dict(attrs))
  if tag=='nav':self.nav.append(dict(attrs))
class Registry(unittest.TestCase):
 def test_one_order_and_urls_for_all_current_stages(self):
  with patch.dict(os.environ,FLAGS),patch.object(gate,'enabled',return_value=True):
   keys=[x[0]for x in nav.destinations()]
   self.assertEqual(keys,['penawaran','pemesanan','penerimaan','tagihan','pembayaran','retur','utang'])
   for stage in keys:
    dom=Markup(nav.nav(stage));self.assertEqual(len(dom.nav),1);self.assertIn('data-purchase-navigation',dom.nav[0])
    self.assertEqual([a['data-purchase-stage']for a in dom.anchors],keys)
    self.assertEqual([a['data-purchase-stage']for a in dom.anchors if a.get('aria-current')=='page'],[stage])
 def test_procurement_gate_does_not_open_quotation_or_order_destinations(self):
  with patch.dict(os.environ,FLAGS),patch.object(gate,'enabled',return_value=False):
   self.assertNotIn('penawaran',[x[0]for x in nav.destinations()]);self.assertNotIn('pemesanan',[x[0]for x in nav.destinations()])
 def test_money_requires_both_existing_workspace_and_money_feature(self):
  for workspace,money,expected in [('0','0',False),('0','1',False),('1','0',False),('1','1',True)]:
   with self.subTest(workspace=workspace,money=money),patch.dict(os.environ,{**FLAGS,'LAJUR_PURCHASING69_ENABLED':workspace,'LAJUR_SUPPLIER_MONEY71_ENABLED':money}):
    self.assertEqual('pembayaran'in[x[0]for x in nav.destinations()],expected)
 def test_disabled_receiving_and_settlements_keep_native_invoice_route(self):
  with patch.dict(os.environ,{**FLAGS,'LAJUR_RECEIVING_ENABLED':'0','LAJUR_PURCHASING69_ENABLED':'0'}):
   links=dict((k,u)for k,u,_ in nav.destinations());self.assertNotIn('penerimaan',links);self.assertNotIn('retur',links);self.assertEqual(links['tagihan'],'/pembelian/tagihan')
 def test_advance_and_money_flags_are_independent_without_enabling_money_link(self):
  for advance in ('0','1'):
   for money in ('0','1'):
    with self.subTest(advance=advance,money=money),patch.dict(os.environ,{**FLAGS,'LAJUR_PURCHASING70_ENABLED':advance,'LAJUR_SUPPLIER_MONEY71_ENABLED':money}):
     links=dict((k,u)for k,u,_ in nav.destinations())
     self.assertEqual('pembayaran'in links,money=='1')
     self.assertEqual(links['pemesanan'],'/pembelian?tab=pemesanan')
 def test_unknown_stage_never_fabricates_an_active_destination(self):
  with patch.dict(os.environ,FLAGS):self.assertFalse(any(a.get('aria-current')for a in Markup(nav.nav('unknown')).anchors))
if __name__=='__main__':unittest.main()
