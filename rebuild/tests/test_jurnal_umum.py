"""Manual journal acceptance boundaries; no hosted data or full-suite runner."""
import copy,sys,unittest
from pathlib import Path
from datetime import date
from uuid import uuid4
from unittest.mock import patch
from contextlib import nullcontext
from types import SimpleNamespace
from fastapi.responses import HTMLResponse
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import jurnal_umum as d,jurnal_umum_tampilan as v,jurnal_umum_web as routes,web
def values():
 return dict(tanggal='04-12-2026',nomor='',referensi='Penyesuaian',baris=[
  dict(akun='A',deskripsi='Beban A',debit='60.01',kredit=''),
  dict(akun='B',deskripsi='Beban B',debit='39.99',kredit=''),
  dict(akun='C',deskripsi='Utang',debit='',kredit='100')],
  csrf='fixture',company=str(uuid4()),permintaan=str(uuid4()),revisi='0',aksi='simpan')
class Contract(unittest.TestCase):
 def test_three_lines_exact_minor_units(self):
  p=d.payload(values());self.assertEqual(p['tanggal'],'2026-12-04');self.assertEqual([r['debit'] for r in p['baris']],[6001,3999,0]);self.assertEqual(p['baris'][2]['kredit'],10000)
 def test_unbalanced_rejected_before_writer(self):
  p=values();p['baris'][0]['debit']='60';self.assertRaises(d.Invalid,d.payload,p)
 def test_one_cent_and_maximum_precision(self):
  p=values();p['baris']=p['baris'][::2];p['baris'][0]['debit']='0.01';p['baris'][1]['kredit']='0.01';self.assertEqual(d.payload(p)['baris'][0]['debit'],1)
  p['baris'][0]['debit']='0.001';self.assertRaises(d.Invalid,d.payload,p)
 def test_empty_double_sided_and_negative_rejected(self):
  for debit,credit in [('',''),('1','1'),('-1','0'),('1e2','0')]:
   p=values();p['baris'][0].update(debit=debit,kredit=credit);self.assertRaises(d.Invalid,d.payload,p)
 def test_bad_dates_and_control_characters(self):
  for value in ['31-02-2026','1899-12-31','2026-12-04junk']:
   p=values();p['tanggal']=value;self.assertRaises(d.Invalid,d.payload,p)
  p=values();p['baris'][0]['deskripsi']='x\x00';self.assertRaises(d.Invalid,d.payload,p)
 def test_roundtrip_preserves_values_and_descriptions(self):
  p=d.payload(values());p['tanggal']=date.fromisoformat(p['tanggal']);self.assertEqual(d.payload(d.values_from(p)),d.payload(values()))
 def test_duplicate_control_fields_and_uneven_arrays_rejected(self):
  p=FormData([('company','a'),('company','b'),('akun','A'),('akun','B')]);self.assertRaises(d.Invalid,d.form_values,p)
  p=FormData([('akun','A'),('akun','B'),('debit','1')]);self.assertRaises(d.Invalid,d.form_values,p)
 def test_sidebar_switch_keeps_manual_input_and_catalogue(self):
  import os
  class Identity:
   def __init__(self):self.n=0
   def execute(self,*args):self.n+=1;return self
   def fetchone(self):return ('Perusahaan','qa@example.invalid',1)
  with patch.dict(os.environ,{'LAJUR_JURNAL_MANUAL_ENABLED':'1','LAJUR_POSTING_ENABLED':'1'}),patch.object(web.db,'identitas',return_value=nullcontext(Identity())):
   body=web._page('Jurnal','Isi',('a','b','c')).body.decode()
  self.assertNotIn('href="/jurnal-umum"',body);self.assertIn('href="/jurnal-manual"',body);self.assertIn('href="/laporan"',body);self.assertNotIn('>Draf Jurnal</a>',body)
  from app import report_catalog_web
  self.assertEqual(next(row[4] for row in report_catalog_web.DESCRIPTORS if row[0]=='jurnal-umum'),'/jurnal-umum')
 def test_new_form_single_save_and_escaped_input(self):
  p=values();p['referensi']='<script>bad()</script>';body=v.editor(uuid4(),p,[('A','Akun A',True)])
  self.assertIn('Tambah baris',body);self.assertIn('Simpan',body);self.assertNotIn('Simpan draf',body);self.assertNotIn('<script>bad()',body);self.assertIn('&lt;script&gt;',body);self.assertIn('Tanggal Transaksi',body)
 def test_deleted_or_locked_has_no_edit_action(self):
  root=uuid4();p=d.payload(values());row=dict(p,id=root,akar_id=root,versi=1,aksi='buat',jurnal_id=root,pembalik_id=None)
  body=v.detail(row,[row],'Periode terkunci');self.assertNotIn('/ubah',body);self.assertNotIn('/hapus',body);self.assertIn('Periode terkunci',body)
  row['aksi']='hapus';body=v.detail(row,[row]);self.assertNotIn('/ubah',body);self.assertNotIn('>Hapus</a>',body)
 def test_deletion_confirmation_has_no_implicit_submit_link(self):
  p=values();p['nomor']='JU-1';body=v.editor(uuid4(),p,[],kind='hapus');self.assertIn('Hapus Jurnal',body);self.assertIn('Batal</a>',body);self.assertIn('pembalik',body);self.assertNotIn('data-journal-save',body)
 def test_delete_invalid_amount_renders_422_body_without_exception(self):
  p=values();p['nomor']='JU-1';p['baris'][0]['debit']='abc'
  body=v.editor(uuid4(),p,[],kind='hapus',error='Periksa nilai')
  self.assertIn('Periksa nilai',body);self.assertIn('disabled',body);self.assertNotIn('nan',body)
 def test_unknown_outcome_keeps_key_and_payload_for_read_only_recovery(self):
  p=values();root=uuid4();body=v.editor(root,p,[],uncertain=True,error='Belum pasti')
  self.assertIn('/'+str(root)+'/buat/periksa',body);self.assertIn(p['permintaan'],body);self.assertIn('value="60.01"',body);self.assertIn('Periksa hasil Simpan',body)
  self.assertNotIn('data-journal-save',body);self.assertNotIn('<pre>',body)
 def test_edit_comparison_exposes_prior_accounts_and_date(self):
  p=values();old=d.payload(p);old.update(tanggal=date(2026,1,1),nomor='JU-1')
  body=v.editor(uuid4(),p,[],kind='ubah',before=old);self.assertIn('Baris sebelum perubahan',body);self.assertIn('01-01-2026',body);self.assertIn('Beban A',body)
class Scaffold(unittest.IsolatedAsyncioTestCase):
 async def test_menu_and_form_before_database(self):
  calls=[];active=('a','b','csrf');req=SimpleNamespace(url=SimpleNamespace(path='/jurnal-umum/baru',query=''),cookies={})
  with patch.object(routes,'session',return_value=active),patch.object(web,'_page',return_value=HTMLResponse('<main>LAJUR_PRIVATE_STREAM_CONTENT_7fb92</main>')),patch.object(web,'_session',return_value=active),patch.object(web,'_principal',side_effect=lambda *a,**kw:calls.append(1) or nullcontext()):
   response=routes.new(req);first=await anext(response.body_iterator);self.assertIn('Tanggal',first);self.assertIn('disabled',first);self.assertEqual(calls,[])
class UnifiedList(unittest.TestCase):
 def test_exact_four_columns_and_inline_status(self):
  from html.parser import HTMLParser
  class Headers(HTMLParser):
   def __init__(self):super().__init__();self.on=False;self.names=[]
   def handle_starttag(self,t,a):self.on=t=='th'
   def handle_data(self,t):
    if self.on:self.names.append(t)
   def handle_endtag(self,t):
    if t=='th':self.on=False
  root=uuid4();r=dict(akar_id=root,nomor='JU-1',referensi='<ref>',tanggal=date(2026,12,4),baris=[dict(debit=6500000,kredit=0),dict(debit=0,kredit=6500000)],aksi='ubah',jenis='manual')
  body=v.listing([r],1);h=Headers();h.feed(body)
  self.assertEqual(h.names,['Nomor','Referensi','Tanggal','Jumlah']);self.assertIn('Diubah',body)
  self.assertIn('Rp65.000,00',body);self.assertNotIn('Rp130.000',body);self.assertIn('&lt;ref&gt;',body);self.assertIn('04-12-2026',body)
  self.assertNotIn('Draf lama',body);self.assertNotIn('href="/draf"',body)
 def test_general_is_read_only_and_links_canonical_facts(self):
  root=uuid4();r=dict(id=root,akar_id=root,nomor='JU-1',referensi='Penyesuaian',tanggal=date(2026,12,4),baris=[dict(debit=100,kredit=0),dict(debit=0,kredit=100)],aksi='balik',jenis='canonical')
  body=v.listing([r],1,general=True)
  self.assertNotIn('Tambah',body);self.assertNotIn('method="post"',body);self.assertIn('method="get"',body);self.assertNotIn('/ubah',body);self.assertNotIn('/hapus',body);self.assertNotIn('Transaksi Berulang',body)
  self.assertIn('/jurnal/'+str(root),body);self.assertIn('Pembalik',body);self.assertIn('total debit jurnal',body)
 def test_legacy_missing_identity_is_not_invented(self):
  root=uuid4();r=dict(akar_id=root,nomor=None,referensi='Keterangan lama',tanggal=None,baris=[dict(debit=100,kredit=0)],aksi='draf',jenis='lama')
  body=v.listing([r],1);self.assertIn('Belum bernomor',body);self.assertIn('Belum ditentukan',body);self.assertIn('/draf/'+str(root),body);self.assertIn('>Draf</span>',body)
 def test_invalid_legacy_amount_does_not_break_list(self):
  for lines in [[],[None],[dict(debit='100',kredit=0)],[dict(debit=True,kredit=0)],[dict(debit=-1,kredit=0)]]:self.assertIsNone(d.display_total(lines))
 def test_empty_and_loading_keep_four_columns(self):
  from html.parser import HTMLParser
  class Columns(HTMLParser):
   def __init__(self):super().__init__();self.header=False;self.names=[];self.cells=[]
   def handle_starttag(self,tag,attrs):
    if tag=='th':self.header=True
    if tag=='td':self.cells.append(dict(attrs))
   def handle_data(self,value):
    if self.header:self.names.append(value)
   def handle_endtag(self,tag):
    if tag=='th':self.header=False
  for loading in [False,True]:
   with self.subTest(loading=loading):
    body=v.listing([],1,loading=loading);columns=Columns();columns.feed(body)
    self.assertEqual(columns.names,['Nomor','Referensi','Tanggal','Jumlah'])
    self.assertNotIn('<th>Status',body)
    if loading:self.assertEqual(columns.cells,[]) # Loading is not a fake transaction row.
    else:self.assertEqual([cell.get('colspan')for cell in columns.cells],['4'])
 def test_legacy_posted_cannot_manually_edit_or_repost(self):
  root=uuid4();row=dict(id=root,referensi='Biaya',tanggal=date(2026,12,4),baris=[dict(akun='A',debit=100,kredit=0)],revisi=1,jurnal_id=root,sumber=('Biaya','/biaya/dokumen/'+str(root)))
  body=v.legacy_detail(row,csrf='token',company=uuid4(),posting_enabled=True)
  self.assertNotIn('<form',body);self.assertNotIn('/ubah',body);self.assertIn('Dokumen asal',body);self.assertIn('/biaya/dokumen/',body)
 def test_legacy_unposted_has_explicit_posting_date_and_no_get_write(self):
  root=uuid4();row=dict(id=root,referensi='Lama',tanggal=None,baris=[dict(akun='A',debit=100,kredit=0),dict(akun='B',debit=0,kredit=100)],revisi=3,jurnal_id=None)
  body=v.legacy_detail(row,csrf='token',company=uuid4(),posting_enabled=True)
  self.assertIn('method="post"',body);self.assertIn('/draf/'+str(root)+'/posting',body);self.assertIn('name="revision" value="3"',body);self.assertIn('DD-MM-YYYY',body);self.assertIn('Posting Jurnal',body)
 def test_unbalanced_and_huge_legacy_do_not_offer_posting(self):
  root=uuid4()
  for lines in [[dict(akun='A',debit=100,kredit=0),dict(akun='B',debit=0,kredit=90)],[dict(akun='A',debit=10**500,kredit=0),dict(akun='B',debit=0,kredit=10**500)]]:
   row=dict(id=root,referensi='Lama',tanggal=None,baris=lines,revisi=1,jurnal_id=None)
   body=v.legacy_detail(row,csrf='token',company=uuid4(),posting_enabled=True)
   self.assertNotIn('<form',body);self.assertNotIn('>Posting Jurnal<',body)
 def test_failed_posting_keeps_date_revision_and_request_key(self):
  root=uuid4();key=uuid4();row=dict(id=root,referensi='Lama',tanggal=None,baris=[dict(akun='A',debit=100,kredit=0),dict(akun='B',debit=0,kredit=100)],revisi=3,jurnal_id=None)
  body=v.legacy_detail(row,csrf='token',company=uuid4(),posting_enabled=True,error='Periode terkunci',posting_date='31-02-2026',request_key=key,revision=3)
  self.assertIn('Periode terkunci',body);self.assertIn('value="31-02-2026"',body);self.assertIn(str(key),body);self.assertIn('name="revision" value="3"',body)
 def test_legacy_bookmarks_redirect_only_when_enabled(self):
  import os
  req=SimpleNamespace(cookies={});root=uuid4()
  with patch.dict(os.environ,{'LAJUR_JURNAL_MANUAL_ENABLED':'1'}),patch.object(web,'_session',return_value=('a','b','c')),patch.object(web,'_principal',side_effect=AssertionError('Redirect must not query or write')):
   self.assertEqual(web.drafts(req).headers['location'],'/jurnal-manual')
   self.assertEqual(web.draft_detail(req,root).headers['location'],'/jurnal-manual/draf/'+str(root))
 def test_manual_historical_legacy_bookmark_resolves_to_root(self):
  root=uuid4();ident=uuid4()
  class C:
   def execute(self,*args):return self
   def fetchone(self):return (root,)
  self.assertEqual(d.legacy(C(),ident),dict(manual_root=root))

if __name__=='__main__':unittest.main()
