"""Semantic cards for existing transactions; no DB, browser, writer or posting."""
import sys,unittest
from pathlib import Path
from datetime import date
from decimal import Decimal
from html.parser import HTMLParser
from uuid import UUID
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pembelian_web as purchase,saldo_awal_web as opening,transfer_web as transfer,konversi_web as conversion,biaya_terutang_web as legacy,list_paging
IDENT=UUID('10000000-0000-0000-0000-000000000001')
DAY=date(2026,12,7)
NAME='Pemasok Gudang Selatan dengan nama cukup panjang <uji> & saudara'
class Markup(HTMLParser):
 def __init__(self,html):
  super().__init__();self.cards=[];self.months=[];self.rows=0;self.keys=[];self.tables=0;self.feed(html)
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='a'and'transaction-mobile-card'in a.get('class','').split():self.cards.append(a)
  if tag=='tr'and a.get('data-list-decoration')=='month':self.months.append(a['data-transaction-month'])
  if tag=='tr'and'data-transaction-row'in a:self.rows+=1;self.keys.append(a.get('data-row-key'))
  if tag=='table'and'data-list-primary'in a:self.tables+=1

def samples(ident=IDENT,day=DAY):
 snapshot=dict(produk=dict(sku='BR-70',nama='Beras contoh',dasar='kg'),gudang_asal=dict(kode='A',nama='Gudang asal'),gudang_tujuan=dict(kode='B',nama='Gudang tujuan'),mode='sebagian',sesudah_asal_jumlah='100',formula=dict(sku='F-70',nama='Beras hasil konversi',revisi=3),gudang=dict(kode='C',nama='Gudang hasil'),metode='fifo',total_hasil=98765432101)
 return (
  (purchase._listing_table,(ident,'PB-70',2,day,'VENDOR-70',NAME,'Gudang pembelian',100000000000000,'Dibayar sebagian',3000),purchase.BASE),
  (opening._listing_table,(ident,'SA-70',2,day,'Gudang pembukaan',98765432101),opening.BASE),
  (transfer._listing_table,(ident,'TR-70',day,snapshot,Decimal('1234.56789'),12345678900,'tercatat'),transfer.BASE),
  (conversion._listing_table,(ident,'KP-70',day,snapshot,'Tercatat'),conversion.BASE),
 )

class Transactions(unittest.TestCase):
 def test_one_paged_table_and_native_detail_card_each_module(self):
  for render,row,path in samples():
   with self.subTest(path=path):
    html=render([row]);parsed=Markup(html)
    self.assertEqual((parsed.tables,parsed.rows,len(parsed.cards)),(1,1,1));self.assertEqual(parsed.cards[0]['href'],path+'/'+str(IDENT))
    self.assertEqual(parsed.keys,[path+'/'+str(IDENT)])
    self.assertNotIn('onclick=',html);self.assertIn('07-12-2026',parsed.cards[0]['aria-label'])
 def test_month_groups_keep_year_and_input_order(self):
  days=(date(2027,1,1),date(2026,12,31),date(2026,12,1),date(2026,11,30))
  for index,(render,_,path)in enumerate(samples()):
   records=[samples(ident=UUID(int=i+1),day=d)[index][1]for i,d in enumerate(days)];parsed=Markup(render(records))
   with self.subTest(path=path):self.assertEqual(parsed.months,['2027-01','2026-12','2026-11']);self.assertEqual(parsed.rows,4)
 def test_renderer_never_includes_more_than_request_page_size(self):
  token=list_paging._current.set(list_paging.Preferences(size=10))
  try:
   for index,(render,_,path)in enumerate(samples()):
    records=[samples(ident=UUID(int=i+1))[index][1]for i in range(11)]
    with self.subTest(path=path):
     parsed=Markup(render(records));self.assertEqual(len(parsed.cards),10);self.assertEqual(parsed.cards[-1]['href'],path+'/'+str(UUID(int=10)))
  finally:list_paging._current.reset(token)
 def test_twelve_unique_records_straddle_month_and_page_boundary(self):
  token=list_paging._current.set(list_paging.Preferences(size=10))
  try:
   for index,(render,_,path)in enumerate(samples()):
    records=[samples(ident=UUID(int=i+1),day=date(2026,12,20-i)if i<11 else date(2026,11,30))[index][1]for i in range(12)]
    first=Markup(render(records[:11]));second=Markup(render(records[10:]))
    with self.subTest(path=path):
     self.assertEqual(first.rows,10);self.assertEqual(second.rows,2);self.assertEqual(len(set(first.keys+second.keys)),12)
     self.assertEqual(first.months,['2026-12']);self.assertEqual(second.months,['2026-12','2026-11'])
  finally:list_paging._current.reset(token)
 def test_large_purchase_amount_and_long_party_escape_are_complete(self):
  render,row,_=samples()[0];html=render([row]);parsed=Markup(html)
  self.assertIn(purchase.rupiah(100000000000000),parsed.cards[0]['aria-label'])
  self.assertIn(NAME,parsed.cards[0]['aria-label']);self.assertIn('&lt;uji&gt;',html);self.assertNotIn('<uji>',html)
  self.assertIn('Sisa '+purchase.rupiah(100000000000000-3000),html)
  self.assertIn('Faktur pemasok VENDOR-70',html);self.assertIn('Gudang pembelian',html)
 def test_transfer_quantity_and_route_are_not_invoice_price(self):
  render,row,_=samples()[2];html=render([row]);parsed=Markup(html)
  self.assertIn(transfer.domain.text_number(Decimal('1234.56789'))+' kg',parsed.cards[0]['aria-label'])
  self.assertIn('Nilai biaya '+transfer.domain.money(12345678900),html);self.assertIn('Gudang asal → B · Gudang tujuan',html)
  self.assertIn('Sebagian',html);self.assertNotIn('Pelanggan',html)
 def test_conversion_formula_version_and_warehouse_are_preserved(self):
  render,row,_=samples()[3];html=render([row])
  for label in('F-70','Beras hasil konversi','Formula v3','Gudang hasil','fifo',conversion.domain.money(98765432101)):self.assertIn(label,html)
 def test_loading_and_empty_are_explicit_not_fake_transactions(self):
  for render,_,path in samples():
   with self.subTest(path=path):
    loading=render(None);empty=render([])
    self.assertIn('role="status"',loading);self.assertIn('Memuat',loading);self.assertIn('Belum ada',empty)
    self.assertEqual(Markup(loading).rows,0);self.assertEqual(Markup(empty).rows,0);self.assertEqual(Markup(empty).tables,1)
 def test_desktop_headers_and_original_cell_counts_remain(self):
  for render,row,path in samples():
   html=render([row]);head=html.split('<thead>',1)[1].split('</thead>',1)[0]
   wanted=4 if path==purchase.BASE else 3 if path==opening.BASE else 5
   with self.subTest(path=path):self.assertEqual(head.count('<th scope="col">'),wanted);self.assertIn('transaction-desktop',html)

class LegacyPayables(unittest.TestCase):
 def row(self,ident=IDENT,day=DAY):
  return dict(id=str(ident),keterangan='Referensi biaya lama',nama_pemasok=NAME,tanggal=day,jatuh_tempo=date(2026,12,14),jumlah=12345678900,sisa=10000000000,status='sebagian')
 def test_legacy_due_balance_and_detail_are_available(self):
  html=legacy.listing([self.row()],'',1);parsed=Markup(html)
  self.assertEqual(parsed.cards[0]['href'],legacy.BASE+'/'+str(IDENT));self.assertIn('Dibayar sebagian',html)
  self.assertIn('Jatuh tempo 14-12-2026',html);self.assertIn('Sisa utang '+legacy.cash(10000000000),html)
  self.assertIn('Referensi biaya lama',html);self.assertEqual(parsed.tables,1)
 def test_pagination_fallback_retains_search_and_page_request(self):
  token=list_paging._current.set(list_paging.Preferences(size=10))
  try:html=legacy.listing([self.row(UUID(int=i+1))for i in range(11)],'beras & kemasan',1)
  finally:list_paging._current.reset(token)
  self.assertEqual(Markup(html).rows,10);self.assertIn('q=beras+%26+kemasan',html);self.assertIn('page=2',html);self.assertIn('Berikutnya',html)
 def test_legacy_empty_filter_and_loading_distinct(self):
  self.assertIn('Memuat biaya terutang',legacy.listing(None,'',1));self.assertIn('Tidak ada dokumen yang cocok',legacy.listing([],'cari',1))
  self.assertEqual(Markup(legacy.listing([],'',1)).rows,0)

# Secondary records preserve all source fields and actions without a fake invoice.
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock,patch
from datetime import datetime,timezone
from app import buku_besar as ledger_domain,buku_besar_tampilan as ledger,kas_bank_web as cash,faktur_jasa_web as sales
class Records(HTMLParser):
 def __init__(self,html):super().__init__();self.keys=[];self.labels=[];self.links=[];self.feed(html)
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='tr'and'data-record-row'in a:self.keys.append(a['data-row-key'])
  if tag=='td'and'data-record-label'in a:self.labels.append(a['data-record-label'])
  if tag=='a':self.links.append(a.get('href'))
class SecondaryRecords(unittest.TestCase):
 def test_ledger_repeated_journal_keeps_ordinals_all_eight_fields_and_actions(self):
  selected=ledger_domain.select(dict(mode='expanded',rincian='1110',baris_per_page='10'),DAY)
  account=ledger_domain.Account('1110','Kas pengujian',True,'debit',10000,3000,1000,2)
  now=datetime(2026,12,7,tzinfo=timezone.utc)
  identity=dict(nomor='JM-70',nomor_jurnal='J-70',referensi_sumber='<ref>',sumber=('Biaya','/biaya/dokumen/'+str(IDENT)))
  rows=(ledger_domain.Movement('1110',IDENT,DAY,now,1,3000,0,'baris debit',1,3000,2,identity),ledger_domain.Movement('1110',IDENT,DAY,now,2,0,1000,'baris kredit',2,2000,2,identity))
  html=ledger.detail(ledger_domain.Detail(account,rows,1,10000,10),selected,UUID(int=99));parsed=Records(html)
  self.assertEqual(parsed.keys,['ledger:'+str(IDENT)+':1','ledger:'+str(IDENT)+':2'])
  self.assertEqual(parsed.labels,['Tanggal','Sumber','Deskripsi','Referensi','Nomor','Debit','Kredit','Saldo Berjalan']*2)
  self.assertEqual(parsed.links.count('/jurnal/'+str(IDENT)),2);self.assertEqual(parsed.links.count('/biaya/dokumen/'+str(IDENT)),2)
  for value in('data-ledger-ordinal="1"','data-ledger-ordinal="2"','&lt;ref&gt;','Saldo Berjalan','data-ledger-line-pager','baris_per_page','Rp130,00 D','Rp120,00 D'):self.assertIn(value,html)
 def test_compact_keeps_native_toggle_header_pair_and_expanded_fallback(self):
  selected=ledger_domain.select({},DAY);account=ledger_domain.Account('1110','Kas',True,'debit',10000,3000,1000,2)
  html=ledger.result(selected,UUID(int=99),ledger_domain.Report((account,),1,3000,1000))
  for value in('<th scope="row"><a class="ledger-toggle"','data-ledger-toggle','ledger-detail-row','aria-expanded="false"','mode=expanded','data-row-key="account:1110"','data-label="Debit"','data-label="Kredit"'):self.assertIn(value,html)
  self.assertEqual(html.count('data-ledger-toggle data-account='),1)
 def test_cash_same_journal_and_account_different_ordinals_never_collapse(self):
  balances=[('1110','Kas contoh',True,12345678900)]
  moves=[(IDENT,DAY,'Satu jurnal','1110',10000,0,1),(IDENT,DAY,'Satu jurnal','1110',0,3000,2)]
  html=cash._ringkasan(balances,moves);parsed=Records(html)
  self.assertEqual(parsed.keys,['cash-account:1110','cash-movement:'+str(IDENT)+':1','cash-movement:'+str(IDENT)+':2'])
  self.assertEqual(parsed.labels,['Kode','Rekening','Saldo buku']+['Tanggal','Jurnal','Kode akun','Masuk','Keluar','Rekonsiliasi']*2)
  self.assertEqual(parsed.links.count('/jurnal/'+str(IDENT)),2)
  self.assertIn('Rp123.456.789,00',html);self.assertIn('Rp100,00',html);self.assertIn('Rp30,00',html)
 def test_legacy_report_retains_eight_fields_and_real_document_action_once(self):
  result=dict(dokumen=[dict(id=IDENT,keterangan='Asuransi lama',nama_pemasok='Pemasok contoh',tanggal=DAY,jatuh_tempo=DAY,jumlah=10000,dibayar=3000,sisa=7000,kategori='jatuh_hari_ini')],pemasok=[],kontrol=[],umur={},total_sisa=7000)
  html=legacy.report_content(result,DAY,1);parsed=Records(html)
  self.assertEqual(parsed.keys,['legacy-payable:'+str(IDENT)]);self.assertEqual(parsed.labels,['Dokumen','Pemasok','Tanggal biaya','Jatuh tempo','Nilai','Dibayar','Sisa utang','Umur utang'])
  self.assertEqual(parsed.links.count(legacy.BASE+'/'+str(IDENT)),1)
  for value in('Rp100,00','Rp30,00','Rp70,00','Jatuh tempo hari ini','Rekonsiliasi akun utang'):self.assertIn(value,html)
 def test_combined_payable_items_keep_document_plus_item_identity(self):
  source=UUID(int=22);report=dict(rows=[('biaya',source,1,UUID(int=23),'Pemasok A',DAY,DAY,'BY-70',10000,2000,8000,'2100'),('biaya',source,2,UUID(int=23),'Pemasok A',DAY,None,'BY-70',4000,0,4000,'2100')],control=[],suppliers=[],total=12000,overdue=0,undetermined=4000)
  request=SimpleNamespace();active=(UUID(int=90),UUID(int=91),'fixture')
  with patch.object(purchase,'session_for',return_value=active),patch.object(purchase.web,'_principal',return_value=nullcontext(Mock())),patch.object(purchase,'available',return_value=True),patch.object(purchase.utang_pemasok,'report',return_value=report),patch.object(purchase.web,'_stream_page',side_effect=lambda title,active,request,load,*a,**kw:load()):html=purchase.payable(request,tanggal='07-12-2026')
  parsed=Records(html);self.assertEqual(parsed.keys,['payable:biaya:'+str(source)+':1','payable:biaya:'+str(source)+':2'])
  self.assertEqual(parsed.labels,['Dokumen','Pemasok','Jatuh tempo','Sisa / akun']*2);self.assertEqual(parsed.links.count('/biaya/dokumen/'+str(source)),2)
  self.assertIn('Belum ditentukan',html);self.assertIn(purchase.rupiah(8000),html);self.assertIn(purchase.rupiah(4000),html)
 def test_receivables_keep_total_received_balance_and_age_separately(self):
  active=(UUID(int=90),UUID(int=91),'fixture');row=(IDENT,'FJ-70',UUID(int=5),'Pelanggan contoh',DAY,DAY,'Terbit',10000,3000,7000,4)
  from app import penjualan_barang_gate
  with patch.object(sales,'session',return_value=active),patch.object(sales.web,'_principal',return_value=nullcontext(Mock())),patch.object(penjualan_barang_gate,'installed',return_value=False),patch.object(sales.faktur_jasa,'laporan',return_value=([row],[7000,0,0,0,0],[])),patch.object(sales.web,'_stream_page',side_effect=lambda title,active,request,load,*a,**kw:load()):html=sales.piutang(SimpleNamespace(),sampai='2026-12-07')
  parsed=Records(html);self.assertEqual(parsed.keys,['receivable:jasa:'+str(IDENT)])
  self.assertEqual(parsed.labels,['Dokumen','Pelanggan','Jatuh tempo','Nilai','Diterima','Sisa','Umur (hari)']);self.assertEqual(parsed.links.count('/penjualan/'+str(IDENT)),1)
  for value in('Rp100,00','Rp30,00','Rp70,00','Rekonsiliasi terhadap jurnal Faktur Jasa'):self.assertIn(value,html)
 def test_stock_retour_and_reversal_keep_all_balances_and_source_invoice_links(self):
  product=UUID(int=40);warehouse=UUID(int=41);source=UUID(int=42)
  eventkeys=['event/reversal','event/return','event/return-reversal']
  events=[(DAY,'PJ-70',1,kind,source,None,-2,-200,8,800,dict(sku='BR70',nama='Beras',dasar='kg'),dict(kode='G1',nama='Gudang'),eventkeys[n])for n,kind in enumerate(('penjualan_balik','retur_masuk','retur_balik'))]
  summary=[(warehouse,'G1','Gudang',product,'BR70','Beras','kg',8,800)]
  active=(UUID(int=90),UUID(int=91),'fixture')
  with patch.object(opening,'session_for',return_value=active),patch.object(opening.web,'_principal',return_value=nullcontext(Mock())),patch.object(opening,'available',return_value=True),patch.object(opening.domain,'choices',return_value=dict(items=[])),patch.object(opening.domain,'card',return_value=(summary,events,[],0)),patch.object(opening.web,'_stream_page',side_effect=lambda title,active,request,load,*a,**kw:load()):html=opening.card(SimpleNamespace(),tanggal='07-12-2026')
  parsed=Records(html);self.assertEqual(parsed.keys,['stock-balance:'+str(warehouse)+':'+str(product),*['stock-event:'+key for key in eventkeys]])
  self.assertEqual(parsed.links.count('/penjualan/barang/'+str(source)),3)
  self.assertEqual(parsed.labels.count('Saldo jumlah'),3);self.assertEqual(parsed.labels.count('Saldo nilai'),3)
  for value in('Pembalik Penjualan','Retur Penjualan','Pembalik Retur',opening.domain.money(800),opening.domain.money(-200),'Kontrol saldo awal'):self.assertIn(value,html)

class DetailRecordContracts(unittest.TestCase):
 def test_opening_items_and_version_audit_keep_units_value_and_all_journal_links(self):
  product=UUID(int=51);journal=UUID(int=52);inverse=UUID(int=53);warehouse=UUID(int=54)
  item=dict(produk=str(product),sku='BR-51',nama='Beras contoh',jumlah='10',satuan='karung',jumlah_dasar='250',dasar='kg',nilai=100000)
  snapshot=dict(gudang=dict(kode='G1',nama='Gudang contoh',lokasi_fisik='Lokasi awal'),item=[item])
  row=dict(id=IDENT,akar=IDENT,gudang=warehouse,snapshot=snapshot,terbaru=IDENT,nomor='SA-51',versi=2,tanggal=DAY,total=100000,referensi='Catatan',jurnal=journal)
  conn=Mock()
  def query(sql,args):
   if sql.startswith('SELECT kode,nama,lokasi_fisik'):return Mock(fetchone=Mock(return_value=('G1','Gudang contoh','Lokasi kini')))
   return Mock(fetchall=Mock(return_value=[(IDENT,2,datetime(2026,12,7,tzinfo=timezone.utc),journal,inverse,100000)]))
  conn.execute.side_effect=query;active=(UUID(int=90),UUID(int=91),'fixture')
  with patch.object(opening,'session_for',return_value=active),patch.object(opening.web,'_principal',return_value=nullcontext(conn)),patch.object(opening,'available',return_value=True),patch.object(opening.domain,'source',return_value=row),patch.object(opening.gate,'writable',return_value=False),patch.object(opening.web,'_stream_page',side_effect=lambda title,active,request,load,*a,**kw:load()):html=opening.detail(SimpleNamespace(),IDENT)
  parsed=Records(html);self.assertEqual(parsed.keys,['opening-item:'+str(IDENT)+':'+str(product),'opening-version:'+str(IDENT)])
  self.assertEqual(parsed.labels,['Barang','Jumlah input','Jumlah dasar','Nilai total','Versi / waktu pencatatan','Nilai','Jejak jurnal'])
  for value in('10 karung','250 kg','Rp 1.000','Pembalik versi sebelumnya','data-list-key="versi_page"'):self.assertIn(value,html)
  self.assertEqual(parsed.links.count('/jurnal/'+str(inverse)),1)
 def test_payment_cards_key_receipt_ids_and_keep_existing_actions(self):
  from app import pembelian_bayar_tampilan as payments,nomor_jurnal
  a,b,journal=UUID(int=61),UUID(int=62),UUID(int=63);invoice=dict(id=IDENT,pemasok=UUID(int=64),nomor='PB-1',pembalik=None,pengganti=None,total=10000)
  history=[(ident,None,'bayar',DAY,2000,'1110','Kas',journal,'Ref',datetime(2026,12,7,tzinfo=timezone.utc))for ident in(a,b)]
  state=dict(paid=4000,remaining=6000,installed=True,history=history,more=False,has_history=True)
  with patch.object(payments.domain,'state',return_value=state),patch.object(payments.gate,'writable',return_value=True),patch.object(nomor_jurnal,'labels',return_value={journal:'J-63'}):status,summary,html=payments.parts(Mock(),invoice)
  self.assertEqual(status,'Dibayar sebagian');self.assertIn('Sisa utang',summary);self.assertNotIn('Riwayat pembayaran',summary)
  self.assertIn('data-record-items',html)
  self.assertIn('data-row-key="payment:'+str(a)+'"',html);self.assertIn('data-row-key="payment:'+str(b)+'"',html)
  self.assertEqual(html.count('/pembelian/pembayaran/'+str(a)+'/hapus'),1);self.assertEqual(html.count('/pembelian/pembayaran/'+str(b)+'/hapus'),1)
  self.assertIn('data-list-key="bayar_page"',html)
 def test_frozen_conversion_source_keys_use_global_snapshot_ordinals_across_pages(self):
  import test_konversi_sumber as fixtures
  row=fixtures.recorded(21);first=fixtures.trace.page(row,page=1);last=fixtures.trace.page(row,page=2)
  self.assertIn('data-row-key="trace:'+str(row['id'])+':1:1"',first)
  self.assertIn('data-row-key="trace:'+str(row['id'])+':1:20"',first)
  self.assertIn('data-row-key="trace:'+str(row['id'])+':1:21"',last)
  self.assertNotIn('data-row-key="trace:'+str(row['id'])+':1:1"',last)
  self.assertIn('data-record-items',last);self.assertIn('Sumber 21–21 dari 21',last)

if __name__=='__main__':unittest.main()
