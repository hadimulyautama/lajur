"""Primary master/schedule/journal cards preserve identities, controls and page bounds."""
import sys,unittest
from pathlib import Path
from datetime import date
from decimal import Decimal
from contextlib import contextmanager
from html.parser import HTMLParser
from unittest.mock import Mock,patch
from uuid import UUID,uuid4
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parent)]
from app import produk_web as products,persediaan_web as inventory,pajak_web as tax,manufaktur_web as manufacture
from app import kontak_web as contacts,jurnal_umum_tampilan as journals,jurnal_berulang_tampilan as recurring,biaya_dimuka_tampilan as prepaid,biaya_berulang58_tampilan as expenses,list_paging as paging,web
import test_biaya_berulang58_tampilan as expense_fixture
ID=UUID('10000000-0000-0000-0000-000000000001')
class Markup(HTMLParser):
 def __init__(self,source):
  super().__init__();self.tags=[];self.words=[];self.ignored=0;self.open_anchor=0;self.nested_controls=[];self.feed(source)
 def handle_starttag(self,tag,attrs):
  attrs=dict(attrs);self.tags.append((tag,attrs))
  if tag in('style','script'):self.ignored+=1
  if tag=='a':self.open_anchor+=1
  if tag in('input','button','form')and self.open_anchor:self.nested_controls.append((tag,attrs))
 def handle_endtag(self,tag):
  if tag in('style','script'):self.ignored-=1
  if tag=='a':self.open_anchor-=1
 def handle_data(self,value):
  if not self.ignored:self.words.append(value)
 @property
 def text(self):return' '.join(self.words)
 def count(self,tag,attr):return sum(t==tag and attr in a for t,a in self.tags)
 def cards(self):return[a for t,a in self.tags if t in('a','div')and'transaction-mobile-card'in a.get('class','').split()]
class CardAssertions(unittest.TestCase):
 def assert_primary(self,html,number=1):
  dom=Markup(html);self.assertEqual(dom.count('table','data-list-primary'),1);self.assertEqual(dom.count('tr','data-transaction-row'),number);self.assertEqual(len(dom.cards()),number);self.assertEqual(sum(t=='tbody'for t,a in dom.tags),1);self.assertEqual(dom.nested_controls,[]);return dom
 def assert_nonfinancial(self,dom):
  self.assertNotIn('Tanggal belum tersedia',dom.text);self.assertFalse(any('transaction-date'in a.get('class','')for t,a in dom.tags));self.assertFalse(any('transaction-amount'in a.get('class','')for t,a in dom.tags))
class Masters(CardAssertions):
 def test_product_has_real_sku_unit_and_prices_not_fake_transaction(self):
  html=products.listing('','barang','aktif',1,[(ID,'SKU-70','Nama <panjang>','barang','kg',True,Decimal('12345.67'),False,None,True)])
  dom=self.assert_primary(html);self.assert_nonfinancial(dom);self.assertIn('SKU-70',dom.text);self.assertIn('Nama <panjang>',dom.text);self.assertNotIn('<panjang>',html);self.assertIn('Harga jual: Rp12.345,67',dom.text);self.assertEqual(dom.cards()[0]['href'],'/produk/'+str(ID))
 def test_unit_is_readonly_card_with_stable_key_no_fake_detail(self):
  dom=self.assert_primary(products.unit_page('',1,[('kg','Kilogram','massa',Decimal('1'))]));self.assert_nonfinancial(dom);self.assertNotIn('href',dom.cards()[0]);self.assertTrue(any(a.get('data-row-key')=='satuan:kg'for t,a in dom.tags));self.assertIn('Baku',dom.text)
 def test_warehouse_and_profile_keep_semantic_mapping_warnings(self):
  wh=self.assert_primary(inventory.listing('gudang','','aktif',1,[(ID,'G70','Gudang contoh','Lokasi panjang',True)]));self.assert_nonfinancial(wh);self.assertIn('Lokasi: Lokasi panjang',wh.text)
  profile=self.assert_primary(inventory.listing('barang','','aktif',1,[(ID,'SKU70','Gabah','kg','1300','Persediaan','5100','HPP',True,False,False)]));self.assert_nonfinancial(profile);self.assertIn('Pemetaan akun perlu diperiksa',profile.text);self.assertIn('Produk katalog diarsipkan',profile.text);self.assertIn('Aset 1300 · HPP 5100',profile.text)
 def test_tax_and_formula_cards_do_not_invent_rates_or_money(self):
  # Exact 14-column listing projection: an effective percentage is not money.
  for treatment,method,rate,num,den,account,expected in (
      ('belum_ditetapkan','belum_ditetapkan',None,None,None,None,'Belum dapat dihitung'),
      ('terutang','umum',Decimal('12'),1,1,'1400','12%')):
   with self.subTest(treatment=treatment):
    row=(ID,'PPN70','Katalog sintetis','beli',True,date(2027,1,1),treatment,method,rate,num,den,account,None,'PPN Masukan'if account else'')
    dom=self.assert_primary(tax.listing('','beli','aktif',1,[row]));self.assertIn(expected,dom.text)
    self.assertIn('Versi terbaru mulai 01-01-2027',dom.text);self.assertIn('Pembelian',dom.text)
    self.assertNotIn('Rp',dom.text);self.assertNotIn('Tanggal belum tersedia',dom.text)
    self.assertFalse(any('transaction-date'in a.get('class','')for t,a in dom.tags))
    self.assertEqual(dom.cards()[0]['href'],'/pajak/'+str(ID))
    if rate is None:self.assertNotRegex(dom.text,r'\d+(?:[,.]\d+)?%')
  dom=self.assert_primary(manufacture.listing('','aktif',1,[(ID,'PK70','Beras PK',True,3,'kg')]));self.assert_nonfinancial(dom);self.assertIn('Formula versi 3',dom.text);self.assertEqual(dom.cards()[0]['href'],'/manufaktur/'+str(ID))
 def test_contacts_keep_one_real_bulk_checkbox_outside_link(self):
  session=(uuid4(),uuid4(),'hash');html=contacts.listing(session,'token','','','aktif',1,[(ID,4,['pemasok'],'Pemasok <contoh>','Organisasi','Grup','qa@contoh.invalid','081200000',True)])
  dom=self.assert_primary(html);self.assert_nonfinancial(dom);inputs=[a for t,a in dom.tags if t=='input'and a.get('name')=='pilih'];self.assertEqual(len(inputs),1);self.assertEqual(inputs[0]['form'],'bulk-kontak');self.assertEqual(inputs[0]['value'],str(ID)+'.4');self.assertEqual(sum(t=='form'and a.get('id')=='bulk-kontak'for t,a in dom.tags),1);self.assertIn('qa@contoh.invalid',dom.text)
 def test_loading_and_empty_are_distinct_master_states(self):
  renderers=[lambda rows:products.listing('','','aktif',1,rows),lambda rows:products.unit_page('',1,rows),lambda rows:inventory.listing('gudang','','aktif',1,rows),lambda rows:tax.listing('','','aktif',1,rows),lambda rows:manufacture.listing('','aktif',1,rows)]
  for render in renderers:
   with self.subTest(render=render):self.assertIn('Memuat',Markup(render(None)).text);self.assertNotIn('Memuat',Markup(render([])).text)
 def test_server_page_sentinel_not_added_as_card_or_link(self):
  token=paging._current.set(paging.Preferences(10,'/produk',(('q','uji'),('per_page','10'))))
  try:
   rows=[(UUID(int=i+1),'SKU-'+str(i),'Produk '+str(i),'barang','kg',False,None,False,None,True)for i in range(11)]
   dom=self.assert_primary(products.listing('uji','','aktif',1,rows),10);self.assertNotIn('SKU-10',dom.text);self.assertTrue(any(t=='a'and'page=2'in a.get('href','')for t,a in dom.tags));self.assertEqual(len({a['data-row-key']for t,a in dom.tags if'data-transaction-row'in a}),10)
  finally:paging._current.reset(token)
 def test_account_controls_appear_once_and_no_fake_financial_amount(self):
  conn=Mock();conn.execute.return_value.fetchall.return_value=[('1100','Kas utama','aset','debit',None,True)]
  @contextmanager
  def principal(*args,**kwargs):yield conn
  request=Mock();request.cookies={}
  with patch.object(web,'_posting_enabled',return_value=True),patch.object(web,'_session',return_value=(uuid4(),uuid4(),'hash')),patch.object(web,'_principal',side_effect=principal),patch.object(web,'_stream_page',side_effect=lambda title,session,request,load,*args,**kwargs:load()),patch.dict(web.os.environ,{'LAJUR_BUKU_BESAR_ENABLED':'1'}):html=web.daftar_akun(request)
  dom=self.assert_primary(html);self.assert_nonfinancial(dom);self.assertEqual(sum(t=='a'and a.get('href')=='/akun/1100/ubah'for t,a in dom.tags),1);self.assertEqual(sum(t=='a'and a.get('href','').startswith('/buku-besar?')for t,a in dom.tags),1);self.assertTrue(any(a.get('data-mobile-actions')=='1'for t,a in dom.tags))
class SchedulesAndJournals(CardAssertions):
 def test_journal_amount_is_total_debit_and_detail_routes_are_real(self):
  row=dict(id=ID,akar_id=ID,nomor='JM-70',referensi='Jurnal pengujian',tanggal=date(2027,1,1),baris=[dict(debit=3001,kredit=0),dict(debit=0,kredit=3001)],aksi='buat',jenis='manual')
  for general,path in((False,'/jurnal-manual/'),(True,'/jurnal/')):
   with self.subTest(general=general):
    dom=self.assert_primary(journals.listing([row],1,general=general));self.assertEqual(dom.cards()[0]['href'],path+str(ID));self.assertIn('Rp30,01',dom.text);self.assertIn('Total debit jurnal',dom.text)
 def test_prepaid_emphasizes_remaining_asset_and_next_event(self):
  row=dict(akar_id=ID,aksi='buat',nilai=120000,nomor='BDM-70',referensi='Asuransi sintetis',tanggal=date(2027,1,1));state=dict(diakui=10000,sisa=110000,berikutnya=date(2027,2,1),status='aktif',pelaksana='sistem')
  dom=self.assert_primary(prepaid.listing([row],{ID:state},1));self.assertIn('Sisa aset dokumen',dom.text);self.assertIn('Berikutnya: 01-02-2027',dom.text);self.assertIn('Diakui',dom.text);self.assertFalse(any('data-transaction-month'in a and'data-list-decoration'in a for t,a in dom.tags))
 def test_recurring_journal_schedule_no_fake_transaction_date(self):
  row=dict(id=ID,akar_id=ID,nomor='JB-70',referensi='Beban rutin',interval_bulan=1,selesai=None,baris=[dict(debit=120000,kredit=0)]);state=dict(status='aktif',berikutnya=date(2027,2,1))
  dom=self.assert_primary(recurring.listing([row],{ID:state},1));self.assertIn('Total debit per kejadian',dom.text);self.assertIn('Berikutnya: 01-02-2027',dom.text);self.assertFalse(any('transaction-date'in a.get('class','')for t,a in dom.tags))
 def test_expense_schedule_labels_nominal_not_guaranteed_gross(self):
  state=expense_fixture.state();dom=self.assert_primary(expenses.list_panel([state]));self.assertIn('Nominal isian',dom.text);self.assertIn('Berikutnya: 07-12-2027',dom.text);self.assertIn('Aturan PPN ada pada setiap item',dom.text);self.assertEqual(dom.cards()[0]['href'],'/biaya/berulang/'+str(expense_fixture.ROOT))
if __name__=='__main__':unittest.main()
