"""Targeted race recovery, receipt revision and navigation contracts."""
import unittest
from contextlib import contextmanager
from datetime import date
from html.parser import HTMLParser
from unittest.mock import patch,Mock
from uuid import uuid4
import psycopg
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pembelian_aset65 as d,pembelian_aset65_web as c,pembelian_aset65_ui as ui
from app import pembelian_dokumen_form as f,daftar_transaksi_mobile as mobile,header_navigasi as header
class Fields(HTMLParser):
 def __init__(self,body):super().__init__();self.disabled=[];self.enabled={};self.feed(body)
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='fieldset':self.disabled.append('disabled'in a)
  if tag in('input','textarea','select')and a.get('name')and not any(self.disabled)and'disabled'not in a:self.enabled.setdefault(a['name'],[]).append(a.get('value',''))
 def handle_endtag(self,tag):
  if tag=='fieldset':self.disabled.pop()
def record():
 raw=f.initial(uuid4(),'csrf')['raw'];raw['item'][0].update(nama='Mesin baru',jumlah='2',satuan='set',harga='50000000',jenis='Mesin',spesifikasi='Kapasitas 10')
 return dict(id=uuid4(),nomor='LJ-PA-2026-1',jenis='pembelian',status='disetujui',revisi=1,versi=uuid4(),tanggal=date(2026,12,8),snapshot=dict(isian=raw,item=[dict(isian=raw['item'][0],jumlah_minor=10000000000)],pemasok=dict(nama='Pemasok contoh')),receipt=None,units=[],events=[],payments=[],balance=dict(gross=0,dp=0,utang=0,akui_aktif=0),pesanan=None,versions=[])
class Recovery(unittest.TestCase):
 def setUp(self):
  self.values=dict(permintaan=str(uuid4()),event=str(uuid4()),asal='',fingerprint='');self.conn=Mock();self.rolled_back=False
  @contextmanager
  def tx():
   try:yield
   except BaseException:self.rolled_back=True;raise
  self.conn.transaction=tx
 def resolve(self):return d.resolve_fingerprint(self.conn,uuid4(),uuid4(),self.values,'akui',{})
 def test_known_receipt_avoids_preview(self):
  with patch.object(d,'known_fingerprint',return_value='a'*64),patch.object(d,'preview')as preview:self.assertEqual(self.resolve(),(None,'a'*64));preview.assert_not_called()
 def test_commit_invalidating_preview_recovers_only_after_rollback(self):
  def known(*args):
   if known.calls==0:known.calls+=1;return None
   self.assertTrue(self.rolled_back);return 'b'*64
  known.calls=0
  with patch.object(d,'known_fingerprint',side_effect=known),patch.object(d,'preview',side_effect=psycopg.errors.RaiseException('Already acknowledged')):self.assertEqual(self.resolve(),(None,'b'*64))
 def test_validation_failure_not_suppressed(self):
  with patch.object(d,'known_fingerprint',return_value=None),patch.object(d,'preview',side_effect=psycopg.errors.RaiseException('Invalid account')):
   with self.assertRaises(psycopg.Error):self.resolve()
  self.assertTrue(self.rolled_back)
 def test_commit_between_known_read_and_successful_preview(self):
  with patch.object(d,'known_fingerprint',side_effect=[None,'c'*64]),patch.object(d,'preview',return_value=({'jumlah':1},'d'*64)):self.assertEqual(self.resolve(),({'jumlah':1},'c'*64))
 def test_mismatched_actor_payload_cannot_recover(self):
  conn=Mock();conn.execute.return_value.fetchone.return_value=(uuid4(),uuid4(),dict(fingerprint='a'*64))
  with self.assertRaises(d.documents.Invalid):d.known_fingerprint(conn,uuid4(),uuid4(),self.values,'dp',{})
class Readiness65(unittest.TestCase):
 def test_partial65_never_falls_back_to_valid64(self):
  from app import aset_gate62 as gate,aset_startup65 as current,aset_startup64 as prior,aset_startup66 as newest
  with patch.object(gate.financial,'installed',return_value=False),patch.object(gate.correction,'installed',return_value=False),patch.object(gate.lot,'installed',return_value=False),patch.object(gate.settlements,'installed',return_value=False),patch.object(gate.receiving,'installed',return_value=False),patch.object(gate.goods_purchasing,'installed',return_value=False),patch.object(newest,'installed',return_value=False),patch.object(current,'installed',return_value=True),patch.object(current,'ready',return_value=False),patch.object(prior,'ready')as old:
   self.assertFalse(gate.ready(object()));self.assertFalse(gate.worker_ready(object()));old.assert_not_called()
 def test_exact_source_pin_matches_deterministic_renderer(self):
  from pathlib import Path
  import sys,hashlib
  root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root/'tools'))
  import pembelian_aset65_source as source
  from app import aset_startup65 as current
  raw=(root/'migrations'/(current.VERSION+'.sql')).read_bytes()
  self.assertTrue(current.pinned());self.assertEqual(hashlib.sha256(raw).hexdigest(),current.MIGRATION_SHA);self.assertEqual(source.render().encode(),raw)
 def test_missing_pin_stays_fail_closed(self):
  from app import aset_startup65 as current
  with patch.object(current,'MIGRATION_SHA',None):self.assertFalse(current.pinned())

class Workspace(unittest.TestCase):
 def setUp(self):self.r=record();self.request=Mock(cookies=dict(lajur_csrf='csrf'));self.active=(uuid4(),uuid4())
 def test_two_sets_have_two_editable_unit_plans(self):
  v=c.receipt_values(self.request,self.active,self.r);self.assertEqual([x['jumlah']for x in v['items']],['1','1']);self.assertEqual(v['tindakan_penerimaan'],'catat')
  body=ui.receipt_form(self.r,v);self.assertIn('Tambah unit Mesin baru',body);self.assertIn('Hapus unit 2',body)
 def test_fractional_quantity_requires_explicit_units(self):
  self.r['snapshot']['isian']['item'][0]['jumlah']='2.5';v=c.receipt_values(self.request,self.active,self.r);self.assertEqual(v['items'][0]['jumlah'],'')
 def test_receipt_retry_keeps_original_action_and_revision(self):
  v=c.receipt_values(self.request,self.active,self.r);v['revisi_penerimaan']='2';self.r['receipt']=dict(status='diterima')
  conn=Mock();conn.execute.return_value.fetchone.return_value=(uuid4(),);d.receipt_store(conn,self.r['id'],self.r,v,{});args=conn.execute.call_args.args[1];self.assertEqual(args[4:6],(2,'catat'))
 def test_unknown_receipt_freezes_fields_preserves_one_envelope(self):
  v=c.receipt_values(self.request,self.active,self.r);parsed=Fields(ui.receipt_form(self.r,v,uncertain=True))
  for key in d.CONTROL+('tindakan_penerimaan','revisi_dokumen','revisi_penerimaan'):self.assertEqual(parsed.enabled[key],[str(v[key])])
  for n,row in enumerate(v['items']):
   for key,value in row.items():self.assertEqual(parsed.enabled['item.'+str(n)+'.'+key],[value])
 def test_mobile_card_native_link_rejects_extra_query(self):
  path=d.DETAIL+str(self.r['id'])+'?tab=tagihan';body=mobile.row(['Nomor'],url=path,party='Pemasok',row_key=str(self.r['id']))
  self.assertIn('href="'+path+'"',body);self.assertNotIn('onclick',body)
  for bad in(path+'&next=https://example.com',path.replace('tagihan','wrong'),path+'#fragment'):self.assertEqual(mobile._url(bad),'')
 def test_breadcrumb_form_has_detail_parent(self):
  path=d.DETAIL+str(self.r['id']);self.assertIn((path,'Detail Pembelian'),header.route(path+'/keuangan/akui')[1])
 def test_detail_names_latest_stage_and_history_reads_plainly(self):
  from datetime import datetime,timezone
  actor=uuid4();self.r.update(jenis='penawaran',pesanan=uuid4(),versions=[(2,'setujui','disetujui',actor,datetime(2026,12,25,9,7,16,341375,tzinfo=timezone.utc),{}),(1,'buat','tercatat',uuid4(),datetime(2026,12,24,20,0,tzinfo=timezone.utc),{})],nama_pelaku={actor:'staf@contoh.invalid'})
  body=ui.detail(self.r,'penawaran',writable=True);head=body.split('</p>',1)[0]
  self.assertIn('Pemesanan sudah dibuat',head);self.assertIn('Buka Pemesanan terkait',body)
  self.assertIn('Versi 2 · Disetujui</strong><p>Disetujui · 25-12-2026 16:07 WIB · oleh staf@contoh.invalid',body);self.assertIn('Versi 1 · Dibuat</strong><p>Tercatat · 25-12-2026 03:00 WIB · oleh Pengguna terdahulu',body);self.assertNotIn(str(actor),body)
 def test_every_cancel_follows_the_page_it_was_opened_from(self):
  v=c.financial_values(self.request,self.active,self.r,'dp');body=ui.finance_form(self.r,'dp',v,dict(aset=[],dp=[],utang=[],kas=[],dp_sumber=dict(items=[],more=False)))
  self.assertIn('<a data-nav-cancel class="action secondary" href="'+d.DETAIL+str(self.r['id'])+'?tab=tagihan">Batal',body)
  self.assertIn('<a data-nav-cancel',ui.receipt_form(self.r,c.receipt_values(self.request,self.active,self.r)))
 def test_receipt_names_both_statuses_and_opens_an_existing_bill(self):
  root=d.DETAIL+str(self.r['id']);self.r.update(jenis='pesanan');body=ui.detail(self.r,'penerimaan',writable=True)
  self.assertIn('Status dokumen: Pemesanan tercatat',body);self.assertIn('Status penerimaan: <strong>Belum diterima',body)
  self.r['receipt']=dict(status='diterima',revisi=1,tanggal=date(2026,12,8),nomor_bukti='Terima-1');body=ui.detail(self.r,'penerimaan',writable=True)
  self.assertIn('Status penerimaan: <strong>Diterima',body);self.assertIn('?tab=tagihan">Lanjut ke Tagihan',body);self.assertIn(root+'/keuangan/akui',body)
  self.r['balance']['akui_aktif']=1;body=ui.detail(self.r,'penerimaan',writable=True)
  self.assertIn('href="'+root+'?tab=tagihan">Buka Tagihan',body);self.assertNotIn('Lanjut ke Tagihan',body);self.assertNotIn('/keuangan/akui',body)
 def test_booked_bill_names_assets_and_accounts(self):
  unit,asset=uuid4(),uuid4();item=self.r['snapshot']['isian']['item'][0]['id'];snapshot=dict(data=dict(nomor_tagihan='F-1',item=[dict(id=item,harga='600',akun_aset='1510')]),basis_unit=[dict(unit=str(unit),basis=60000,akun_aset='1510')])
  self.r.update(events=[(uuid4(),'akui',None,None,date(2026,12,8),60000,'B-1',uuid4(),snapshot)],balance=dict(gross=60000,dp=0,utang=0,akui_aktif=1,bayar=60000,alokasi=0))
  conn=Mock();conn.execute.return_value.fetchall.side_effect=[[('1510','Mesin')],[(unit,asset,'AST-1','Mesin baru')]];self.r['sumber']=d.source_names(conn,self.r)
  self.assertEqual([x.args[1]for x in conn.execute.call_args_list],[(['1510'],),(self.r['id'],[str(unit)])])
  body=ui.detail(self.r,'tagihan',writable=True)
  self.assertIn('akun 1510 · Mesin',body);self.assertIn('Aset <a href="/aset-tetap/'+str(asset)+'">AST-1 · Mesin baru</a>',body);self.assertIn('<summary>ID teknis unit</summary><p>'+str(unit),body);self.assertIn('Status pembayaran: <strong>Lunas',body)
  self.r['sumber']={};body=ui.detail(self.r,'tagihan',writable=True);self.assertIn('1510 (nama akun belum tersedia)',body);self.assertIn('Unit belum mempunyai nomor aset',body)
 def test_payment_status_reads_the_lists_own_rule(self):
  read=lambda **kw:d.payment_status(dict(dict(akui_aktif=1,utang=5,bayar=0,alokasi=0),**kw))
  self.assertEqual([read(akui_aktif=0),read(),read(bayar=1),read(alokasi=1),read(utang=0)],['','Belum dibayar','Dibayar sebagian','Dibayar sebagian','Lunas'])
 def test_document_without_a_stage_returns_to_its_bill_list(self):
  path=d.DETAIL+str(self.r['id'])
  for query,stage in(('','tagihan'),('pay_page=1&per_page=50','tagihan'),('tab=penerimaan','penerimaan')):
   with header.page_context(path,query):self.assertIn('data-nav-back href="/pembelian-aset?tab='+stage+'"',header.page_header('Pembelian'))
 def test_quote_stage_has_correct_next_action(self):
  self.r.update(jenis='penawaran',status='disetujui');body=ui.detail(self.r,'penerimaan',writable=True);self.assertIn('Buat Pemesanan',body);self.assertNotIn('Catat Penerimaan',body)
 def test_canceled_document_has_no_write_dead_ends(self):
  self.r['status']='dibatalkan';body=ui.detail(self.r,'penerimaan',writable=True);self.assertNotIn('>Ubah<',body);self.assertNotIn('>Catat Penerimaan<',body)
 def test_reversal_displays_source_without_js(self):
  self.r['reversal_source']=dict(label='Pembayaran',reference='Bukti asal',date=date(2026,12,7),amount=3000000000)
  v=c.financial_values(self.request,self.active,self.r,'balik',str(uuid4()));body=ui.finance_form(self.r,'balik',v,dict(aset=[],dp=[],utang=[],kas=[],dp_sumber=dict(items=[],more=False)))
  for text in('Bukti asal','Rp30.000.000','bukan pencatatan refund'):self.assertIn(text,body)
 def test_delete_confirmation_is_readonly_and_keeps_revisions(self):
  self.r['receipt']=dict(status='diterima',revisi=3,tanggal=date(2026,12,8),tanggal_penguasaan=date(2026,12,8),nomor_bukti='Terima-1',referensi='')
  with patch.object(c,'response',side_effect=lambda body,*a:body),patch.object(d,'receipt_store')as store:body=c.receipt_delete_response(self.request,self.active,self.r)
  parsed=Fields(body);self.assertEqual(parsed.enabled['revisi_penerimaan'],['3']);self.assertEqual(parsed.enabled['tindakan_penerimaan'],['batal']);store.assert_not_called();self.assertIn('?tab=penerimaan',body)
if __name__=='__main__':unittest.main()
