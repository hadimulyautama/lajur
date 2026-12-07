"""Stage C: audit records keep every original field/link and use true record keys."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
from datetime import date,datetime,timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock,patch
from uuid import UUID,uuid4
sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parent)]
from app import pajak_web as tax,persediaan_web as inventory,biaya_dimuka_tampilan as prepaid,biaya_dimuka_penanggung_tampilan as owner
from app import jurnal_umum_tampilan as manual,jurnal_berulang_tampilan as recurring,biaya_berulang58_tampilan as expense,manufaktur_web as formula,list_paging as paging
import test_master_cards70 as helpers
import test_biaya_berulang58_tampilan as expense_fixture
NOW=datetime(2027,1,1,tzinfo=timezone.utc)
ROOT=UUID('71000000-0000-0000-0000-000000000001');JOURNAL=UUID('72000000-0000-0000-0000-000000000001')
def records(dom,tag='tr'):return[a for t,a in dom.tags if t==tag and'data-record-row'in a]
class Histories(unittest.TestCase):
 def test_tax_history_fields_and_unique_natural_version_keys(self):
  row=(date(2027,1,1),None,date(2027,12,31),'terutang',Decimal('11'),'umum',1,1,'1131','Rujukan <sintetis>','Pasal pengujian')
  html=tax.history((uuid4(),uuid4(),'hash'),'token',ROOT,2,dict(nama='PPN',kode='P70',arah='beli'),True,1,[row,(date(2028,1,1),None,None,*row[3:])]);dom=helpers.Markup(html)
  keys=[a['data-row-key']for a in records(dom)];self.assertEqual(len(keys),2);self.assertEqual(len(set(keys)),2);self.assertTrue(all(str(ROOT)in k for k in keys));self.assertIn('mulai:2027-01-01',keys[0])
  self.assertEqual(sum(t=='td'and'data-record-label'in a for t,a in dom.tags),10);self.assertIn('11%',dom.text);self.assertIn('1131',dom.text);self.assertIn('Rujukan <sintetis>',dom.text);self.assertIn('Pasal pengujian',dom.text);self.assertNotIn('<sintetis>',html)
  self.assertEqual(sum(t=='form'and a.get('method','get').lower()=='post'for t,a in dom.tags),1);self.assertEqual(dom.nested_controls,[])
 def test_tax_history_loading_remains_explicit(self):
  dom=helpers.Markup(tax.history((uuid4(),uuid4(),'hash'),'token',ROOT,1,{},True,1,None));self.assertIn('Memuat riwayat versi PPN',dom.text);self.assertEqual(len(records(dom)),0)
 def test_inventory_configuration_audit_preserves_snapshots(self):
  values=dict(kode='G1',nama='Gudang',lokasi_fisik='Lokasi kini',catatan='',aktif='1')
  audit=[(2,NOW,dict(kode='G1',nama='Gudang',lokasi_fisik='Lokasi baru',aktif=True)),(1,NOW,dict(kode='G1',nama='Gudang',lokasi_fisik='Lokasi lama',aktif=True))];before=deepcopy(audit)
  html=inventory.editor('gudang',(uuid4(),uuid4(),'hash'),'token',ROOT,2,values,audit=audit);dom=helpers.Markup(html)
  keys=[a['data-row-key']for a in records(dom)];self.assertEqual(len(set(keys)),2);self.assertIn(':revisi:2',keys[0]);self.assertIn('Lokasi baru',dom.text);self.assertIn('Lokasi lama',dom.text);self.assertEqual(audit,before)
  self.assertEqual(sum(t=='form'and a.get('method','get').lower()=='post'for t,a in dom.tags),1);self.assertEqual(sum(t=='input'and a.get('name')=='nama'for t,a in dom.tags),1)
 def prepaid_data(self):
  ident=uuid4();row=dict(id=ident,akar_id=ROOT,versi=2,aksi='ubah',nomor='BDM70',referensi='Asuransi sintetis',nilai=12000,tanggal=date(2027,1,1),mulai=date(2027,1,1),jumlah_bulan=2,rekening_bayar='1110',akun_aset='1400',akun_beban='5500',jurnal_bayar=JOURNAL,pembalik_id=None,payload={})
  state=dict(status='aktif',berikutnya=date(2027,1,1),diakui=0,sisa=12000,jumlah_berhasil=0,pelaksana='sistem')
  events=[dict(id=uuid4(),versi_id=ident,ordinal=1,tanggal=date(2027,1,1),nilai=6000,jenis='berhasil',alasan='',jurnal_id=JOURNAL,snapshot={},waktu=NOW),dict(id=uuid4(),versi_id=ident,ordinal=1,tanggal=date(2027,1,1),nilai=0,jenis='gagal',alasan='periode',jurnal_id=None,snapshot={},waktu=NOW)]
  versions=[dict(row,versi=n,aksi='buat'if n==1 else'ubah',id=uuid4(),waktu=NOW)for n in(2,1)]
  preview=[SimpleNamespace(ordinal=n,day=date(2027,n,1),minor=6000,remaining_minor=12000-6000*n)for n in(1,2)]
  return row,state,events,versions,SimpleNamespace(preview=lambda:preview)
 def test_prepaid_plan_actual_and_versions_keep_distinct_keys_and_links(self):
  row,state,events,versions,plan=self.prepaid_data();before=deepcopy((row,state,events,versions))
  with patch.object(prepaid.domain,'plan_from',return_value=plan)as calc:html=prepaid.detail(row,state,events,versions,runner_enabled=True)
  dom=helpers.Markup(html);keys=[a['data-row-key']for a in records(dom)];self.assertEqual(len(keys),6);self.assertEqual(len(set(keys)),6);self.assertEqual(calc.call_count,1);self.assertEqual((row,state,events,versions),before)
  self.assertEqual(sum(t=='table'and'data-record-list'in a for t,a in dom.tags),3);self.assertIn('Rencana berikut — belum dibukukan',dom.text);self.assertIn('Riwayat pengakuan aktual',dom.text);self.assertIn('Tertahan',dom.text)
  self.assertTrue(any(t=='a'and a.get('href')=='/jurnal/'+str(JOURNAL)for t,a in dom.tags));self.assertTrue(any(k.endswith(':versi:2')for k in keys));self.assertTrue(any(k.startswith('pengakuan:')for k in keys))
 def test_prepaid_sparse_legacy_dto_is_not_assigned_fake_identity(self):
  row,state,events,versions,plan=self.prepaid_data();events[0].pop('id');events=events[:1]
  with patch.object(prepaid.domain,'plan_from',return_value=plan):dom=helpers.Markup(prepaid.detail(row,state,events,[],runner_enabled=True))
  unkeyed=[a for a in records(dom)if'data-row-key'not in a];self.assertEqual(len(unkeyed),1);self.assertIn('Berhasil',dom.text)
 def test_manual_version_identity_is_not_just_shared_journal_href(self):
  row=dict(akar_id=ROOT,nomor='JM70',tanggal=date(2027,1,1),referensi='Manual',versi=2,aksi='ubah',baris=[dict(akun='5500',deskripsi='Beban',debit=6000,kredit=0),dict(akun='2100',deskripsi='Utang',debit=0,kredit=6000)])
  history=[dict(versi=n,aksi='buat'if n==1 else'ubah',nomor='JM70',jurnal_id=JOURNAL,pembalik_id=None)for n in(2,1)]
  dom=helpers.Markup(manual.detail(row,history,reason='Periode terkunci'));keys=[a['data-row-key']for a in records(dom,'li')];self.assertEqual(len(keys),2);self.assertEqual(len(set(keys)),2);self.assertEqual(sum(t=='a'and a.get('href')=='/jurnal/'+str(JOURNAL)for t,a in dom.tags),2);self.assertIn('Periode terkunci',dom.text)
 def test_recurring_attempts_and_versions_keep_actual_ids(self):
  ident=uuid4();row=dict(id=ident,akar_id=ROOT,nomor='JB70',referensi='',aksi='buat',versi=1,mulai=date(2027,1,1),interval_bulan=1,selesai=None,baris=[dict(akun='5500',deskripsi='Beban',debit=6000,kredit=0),dict(akun='2100',deskripsi='Utang',debit=0,kredit=6000)])
  state=dict(status='aktif',berikutnya=date(2027,1,1),jumlah_berhasil=0,terakhir_gagal=None)
  attempts=[dict(id=uuid4(),tanggal=date(2027,1,1),ordinal=1,jenis='gagal',alasan='akun',snapshot={},waktu=NOW,jurnal_akar_id=None)for _ in range(2)]
  history=[dict(row,versi=n,aksi='buat'if n==1 else'ubah',waktu=NOW)for n in(2,1)]
  dom=helpers.Markup(recurring.detail(row,state,history,attempts));keys=[a['data-row-key']for a in records(dom,'li')];self.assertEqual(len(keys),4);self.assertEqual(len(set(keys)),4);self.assertIn('Akun tidak aktif',dom.text)
 def test_recurring_expense_event_and_version_hooks_preserve_links(self):
  event=expense_fixture.event();event['id']=str(uuid4());second=dict(event,id=str(uuid4()),ordinal=2)
  versions=[dict(id=str(uuid4()),versi=n,aksi='ubah',referensi='Revisi '+str(n),waktu=NOW)for n in(2,1)]
  html=expense.detail_panel(expense_fixture.state(),events=[event,second],versions=versions);dom=helpers.Markup(html)
  keys=[a['data-row-key']for a in records(dom,'li')];self.assertEqual(len(keys),4);self.assertEqual(len(set(keys)),4);self.assertEqual(sum(t=='a'and a.get('href')=='/biaya/dokumen/'+str(expense_fixture.DOC)for t,a in dom.tags),2)
 def test_formula_history_key_is_product_and_revision(self):
  conn=Mock();conn.execute.return_value.fetchall.return_value=[(2,NOW),(1,NOW)];dom=helpers.Markup(formula.history(conn,ROOT));keys=[a['data-row-key']for a in records(dom,'li')]
  self.assertEqual(len(set(keys)),2);self.assertTrue(all(str(ROOT)in key for key in keys));self.assertIn('/versi/2',' '.join(a.get('href','')for t,a in dom.tags));self.assertIn('ORDER BY revisi DESC',conn.execute.call_args.args[0])
 def test_legacy_ownership_articles_keep_actor_reason_once(self):
  events=[dict(id=uuid4(),waktu=NOW,dari='A',ke='B',alasan='Alasan pengujian '+str(n),pengalih='Admin')for n in(1,2)]
  dom=helpers.Markup(owner.history(dict(events=events)));keys=[a['data-row-key']for a in records(dom,'article')];self.assertEqual(len(keys),2);self.assertEqual(len(set(keys)),2);self.assertIn('Alasan pengujian 1',dom.text);self.assertEqual(sum(t=='article'for t,a in dom.tags),2);self.assertEqual(sum(t=='form'and a.get('method','get').lower()=='post'for t,a in dom.tags),0);self.assertEqual(dom.count('div','data-list-items'),1)
if __name__=='__main__':unittest.main()
