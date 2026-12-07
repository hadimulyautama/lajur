import unittest
from datetime import date
from app.aset_susut import schedule,validate_stop,Invalid
from uuid import uuid4

def cfg(**changes):return dict(pengakuan_id=str(uuid4()),mulai='2026-03-01',metode='garis_lurus',umur_bulan='3',residu='0',prorata='bulan_penuh',kebijakan='fixture_buku_eksplisit',alasan='Explicit fixture')|changes
class BookContract(unittest.TestCase):
 def run_plan(self,values,basis=100,**kw):return schedule(values,basis,date(2026,2,12),date(2026,2,20),today=date(2026,12,7),**kw)
 def test01_cumulative_rounding_exact_residual(self):
  r=self.run_plan(cfg(residu='1'));self.assertEqual([x['jumlah']for x in r['baris']],[33,33,33]);self.assertEqual((r['total'],r['nilai_akhir']),(99,1))
  r=self.run_plan(cfg(umur_bulan='2'),5);self.assertEqual([x['jumlah']for x in r['baris']],[3,2])
 def test02_many_bases_lives_conserve_minor_units(self):
  for b in(1,2,5,101,99999999999999):
   for n in(1,2,3,7,1200):
    r=self.run_plan(cfg(umur_bulan=str(n)),b);self.assertEqual(sum(x['jumlah']for x in r['baris']),b);self.assertEqual(r['nilai_akhir'],0);self.assertTrue(all(x['jumlah']>=0 for x in r['baris']))
 def test03_empty_and_unknown_inputs_no_defaults(self):
  for field in cfg():
   v=cfg();del v[field]
   with self.assertRaises(Invalid):self.run_plan(v)
  for field in('mulai','metode','umur_bulan','residu','prorata','kebijakan','alasan'):
   with self.assertRaises(Invalid):self.run_plan(cfg(**{field:''}))
 def test04_nonfirstdate_never_rounded(self):
  with self.assertRaises(Invalid):self.run_plan(cfg(mulai='2026-03-15'))
 def test05_separate_ready_recognized_and_start(self):
  with self.assertRaises(Invalid):schedule(cfg(),100,date(2026,3,2),date(2026,2,20))
  with self.assertRaises(Invalid):schedule(cfg(),100,date(2026,2,12),None)
 def test06_future_is_preview_not_entry(self):
  r=self.run_plan(cfg(mulai='2027-01-01'));self.assertEqual(r['jenis'],'pratinjau_bukan_entry');self.assertIn('belum dimulai',r['status'])
 def test07_bad_residual_life_and_method_held(self):
  for v in(cfg(residu='100'),cfg(residu='-1'),cfg(umur_bulan='0'),cfg(umur_bulan='1201'),cfg(metode='saldo_menurun'),cfg(prorata='harian')):
   with self.assertRaises(Invalid):self.run_plan(v)
 def test08_permanent_stop_preserves_earlier_estimates(self):
  stop=dict(efektif='2026-05-01',kejadian='pelepasan_terverifikasi_fixture',referensi='Synthetic evidence',alasan='Explicit fixture disposal',prorata='batas_bulan')
  full=self.run_plan(cfg());part=self.run_plan(cfg(),stop=stop);self.assertEqual(part['baris'],full['baris'][:2]);self.assertGreater(part['nilai_akhir'],full['nilai_akhir']);self.assertIn('permanen',part['status'])
 def test09_idle_pause_and_projected_exhaustion_not_actual_reason(self):
  for reason in('idle','jeda','tahan','basis_habis_fixture','habis',''):
   with self.assertRaises(Invalid):validate_stop(dict(efektif='2026-06-01',kejadian=reason,referensi='review',alasan='fixture',prorata='batas_bulan'),date(2026,3,1),3,date(2026,12,7))
 def test10_stop_dates_are_explicit_not_rounded_or_backdated(self):
  for value in('','2026-05-02','2026-03-01','2027-01-01'):
   with self.assertRaises(Invalid):validate_stop(dict(efektif=value,kejadian='pelepasan_terverifikasi_fixture',referensi='review',alasan='fixture',prorata='batas_bulan'),date(2026,3,1),3,date(2026,12,7))
 def test11_calendar_year_boundary_not_daydivision(self):
  r=self.run_plan(cfg(mulai='2026-12-01',umur_bulan='3'));self.assertEqual([x['periode']for x in r['baris']],['2026-12','2027-01','2027-02'])
 def test12_date_overflow_and_control_characters_held(self):
  with self.assertRaises(Invalid):self.run_plan(cfg(mulai='9999-12-01'))
  with self.assertRaises(Invalid):self.run_plan(cfg(alasan='bad\ninput'))
