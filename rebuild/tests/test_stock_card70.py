"""Real return DTO shape: frozen nested product, nullable projected warehouse."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
from contextlib import nullcontext
from datetime import date
from html.parser import HTMLParser
from types import SimpleNamespace
from unittest.mock import Mock,patch
from uuid import UUID
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import saldo_awal_web as ui
PRODUCT=UUID(int=70);DESTINATION=UUID(int=71);ORIGINAL=UUID(int=72);INVOICE=UUID(int=73)
def returned_snapshot(warehouse_id=DESTINATION):
 return dict(produk=str(PRODUCT),gudang_id=str(DESTINATION),jumlah_dasar='2',source=dict(sku='BR-70',nama='Beras saat dicatat',dasar='kg',gudang=str(warehouse_id),registry_snapshot=dict(snapshot=dict(gudang=dict(id=str(warehouse_id),kode='G-70',nama='Gudang saat dicatat')))))
class StockSnapshotIdentity(unittest.TestCase):
 def test_actual_return_shape_resolves_nested_frozen_product_and_matching_warehouse(self):
  snapshot=returned_snapshot();before=deepcopy(snapshot)
  self.assertEqual(ui._stock_event_identity(snapshot,None),('BR-70 · Beras saat dicatat','kg','G-70 · Gudang saat dicatat'))
  self.assertEqual(snapshot,before)
 def test_different_return_destination_never_inherits_source_warehouse_name(self):
  snapshot=returned_snapshot(ORIGINAL);before=deepcopy(snapshot)
  product,unit,place=ui._stock_event_identity(snapshot,dict(id=str(ORIGINAL),kode='ORIGINAL',nama='Gudang asal berbeda'))
  self.assertEqual((product,unit),('BR-70 · Beras saat dicatat','kg'))
  self.assertIn('Nama gudang tidak tersimpan',place);self.assertIn(str(DESTINATION),place)
  self.assertNotIn('Gudang asal berbeda',place);self.assertNotIn('Gudang saat dicatat',place);self.assertEqual(snapshot,before)
 def test_flat_legacy_event_keeps_original_fields_without_catalogue_lookup(self):
  snapshot=dict(sku='PK',nama='Beras PK',dasar='kg');warehouse=dict(kode='LAMA',nama='Gudang lama')
  self.assertEqual(ui._stock_event_identity(snapshot,warehouse),('PK · Beras PK','kg','LAMA · Gudang lama'))
 def test_card_renders_return_dto_all_values_links_pager_and_event_key_unchanged(self):
  snapshot=returned_snapshot();day=date(2026,12,7);key='["retur47","actual-event","actual-product","actual-warehouse"]'
  event=(day,'PJ-70',2,'retur_masuk',INVOICE,None,2,200,8,800,snapshot,None,key)
  active=(UUID(int=80),UUID(int=81),'fixture');before=deepcopy(event)
  with patch.object(ui,'session_for',return_value=active),patch.object(ui.web,'_principal',return_value=nullcontext(Mock())),patch.object(ui,'available',return_value=True),patch.object(ui.domain,'choices',return_value=dict(items=[])),patch.object(ui.domain,'card',return_value=([],[event],[],0)),patch.object(ui.web,'_stream_page',side_effect=lambda title,active,request,load,*a,**kw:load()):html=ui.card(SimpleNamespace(),tanggal='07-12-2026')
  for value in('BR-70','Beras saat dicatat','G-70','Gudang saat dicatat','2 kg','8 kg',ui.domain.money(200),ui.domain.money(800),'data-list-path="/persediaan/kartu-stok"','data-list-key="saldo_page"','data-record-label="Saldo nilai"'):self.assertIn(value,html)
  self.assertIn('/penjualan/barang/'+str(INVOICE),html);self.assertIn('stock-event:[&quot;retur47&quot;',html);self.assertEqual(event,before)

class Element:
 def __init__(self,tag='root',attrs=(),parent=None):self.tag=tag;self.attrs=dict(attrs);self.parent=parent;self.children=[]
 def walk(self):
  yield self
  for child in self.children:yield from child.walk()
class Structure(HTMLParser):
 def __init__(self,html):super().__init__();self.root=Element();self.stack=[self.root];self.feed(html)
 def handle_starttag(self,tag,attrs):
  node=Element(tag,attrs,self.stack[-1]);self.stack[-1].children.append(node)
  if tag not in('area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'):self.stack.append(node)
 def handle_endtag(self,tag):
  for index in range(len(self.stack)-1,0,-1):
   if self.stack[index].tag==tag:self.stack=self.stack[:index];break
class StockPagerAdjacency(unittest.TestCase):
 def test_event_pager_resolves_its_immediate_safe_section_not_balance_table(self):
  from app import list_paging
  snapshot=returned_snapshot();day=date(2026,12,7)
  events=[(day,'PJ-70',2,'retur_masuk',INVOICE,None,2,200,8,800,snapshot,None,'event-'+str(i))for i in range(11)]
  active=(UUID(int=80),UUID(int=81),'fixture');token=list_paging._current.set(list_paging.Preferences(10,'/persediaan/kartu-stok',()))
  try:
   with patch.object(ui,'session_for',return_value=active),patch.object(ui.web,'_principal',return_value=nullcontext(Mock())),patch.object(ui,'available',return_value=True),patch.object(ui.domain,'choices',return_value=dict(items=[])),patch.object(ui.domain,'card',return_value=([],events,[],0)),patch.object(ui.web,'_stream_page',side_effect=lambda title,active,request,load,*a,**kw:load()):html=ui.card(SimpleNamespace(),tanggal='07-12-2026',qg='Gudang contoh',qb='Beras')
  finally:list_paging._current.reset(token)
  tree=Structure(html)
  footer=next(node for node in tree.root.walk()if node.attrs.get('data-list-key')=='page'and node.attrs.get('data-list-path')=='/persediaan/kartu-stok')
  siblings=footer.parent.children;previous=siblings[siblings.index(footer)-1]
  self.assertEqual(previous.tag,'section');self.assertEqual(previous.attrs.get('class'),'stock-events');self.assertEqual(previous.attrs.get('aria-label'),'Peristiwa stok')
  tables=[node for node in previous.walk()if node.tag=='table'];self.assertEqual(len(tables),1);self.assertIn('data-list-primary',tables[0].attrs)
  bodies=[node for node in tables[0].children if node.tag=='tbody'];self.assertEqual(len(bodies),1)
  records=[node for node in bodies[0].children if'data-record-row'in node.attrs];self.assertEqual(len(records),10)
  self.assertEqual(len(set(node.attrs['data-row-key']for node in records)),10)
  next_links=[node for node in footer.walk()if node.tag=='a'and'page=2'in node.attrs.get('href','')]
  self.assertEqual(len(next_links),1);self.assertIn('qg=Gudang+contoh',next_links[0].attrs['href']);self.assertIn('qb=Beras',next_links[0].attrs['href'])

if __name__=='__main__':unittest.main()
