"""Pure formal20 calendar delta. No clock override, database, worker or posting."""
from datetime import date
from pathlib import Path
import os,sys,unittest
from unittest.mock import patch
from uuid import UUID,uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import aset_susut as book,aset_adapter62 as release


def config(start='2026-02-20',**changes):
    return dict(pengakuan_id=str(uuid4()),mulai=start,metode='garis_lurus',umur_bulan='3',residu='1',prorata='bulan_penuh',kebijakan='buku_eksplisit',alasan='Pilihan eksplisit aset ini')|changes


def cutoff(day):
    return dict(efektif=day,kejadian='penghentian_permanen',referensi='Keputusan berhenti',alasan='Tidak dipakai permanen',prorata='batas_jadwal')


class FormalCalendar(unittest.TestCase):
    def setUp(self):
        flags=patch.dict(os.environ,{release.FLAG:'1'},clear=True);flags.start();self.addCleanup(flags.stop)

    def schedule(self,value=None,**kwargs):
        return book.schedule(value or config(),10000,date(2026,2,1),date(2026,2,1),**kwargs)

    def test_start20_posts_current_book_month_and_keeps_three_full_installments(self):
        result=self.schedule()
        self.assertEqual(result['tanggal_buku_pertama'],'2026-02-20')
        self.assertEqual([r['tanggal_buku']for r in result['baris']],['2026-02-20','2026-03-20','2026-04-20'])
        self.assertEqual([r['periode']for r in result['baris']],['2026-02','2026-03','2026-04'])
        self.assertEqual([r['jumlah']for r in result['baris']],[3333,3333,3333]);self.assertEqual(result['nilai_akhir'],1)

    def test_start25_shows_next20_without_rewriting_manual_start(self):
        result=self.schedule(config('2026-02-25'))
        self.assertEqual(result['mulai'],'2026-02-25');self.assertTrue(result['mulai_setelah_tanggal_20'])
        self.assertEqual(result['tanggal_buku_pertama'],'2026-03-20')
        self.assertEqual([r['periode']for r in result['baris']],['2026-03','2026-04','2026-05'])
        self.assertEqual([r['jumlah']for r in result['baris']],[3333,3333,3333])

    def test_start_before_or_on20_has_same_first20_and_full_amount(self):
        for day in(1,5,19,20):
            result=self.schedule(config('2026-02-'+str(day).zfill(2)))
            self.assertEqual(result['tanggal_buku_pertama'],'2026-02-20');self.assertEqual(result['baris'][0]['jumlah'],3333)
            self.assertFalse(result['mulai_setelah_tanggal_20'])

    def test_year_boundary_and_leapday_use_calendar_months(self):
        result=self.schedule(config('2026-12-21'));self.assertEqual([r['tanggal_buku']for r in result['baris']],['2027-01-20','2027-02-20','2027-03-20'])
        result=self.schedule(config('2028-02-29'));self.assertEqual(result['tanggal_buku_pertama'],'2028-03-20')
        self.assertEqual(book.first_booking_date(date(2028,2,20)),date(2028,2,20))

    def test_rounding_conserves_minor_units_and_residual_after_shift(self):
        result=book.schedule(config('2026-02-25',umur_bulan='2',residu='0'),5,date(2026,2,1),date(2026,2,1))
        self.assertEqual([r['jumlah']for r in result['baris']],[3,2]);self.assertEqual(result['nilai_akhir'],0)
        self.assertEqual(result['total'],5)

    def test_stop_uses_exact_book_date_not_first_of_month(self):
        v=config('2026-02-05')
        for stop,expected in [('2026-02-15',[]),('2026-02-20',[]),('2026-02-21',['2026-02']),('2026-03-19',['2026-02']),('2026-03-20',['2026-02']),('2026-03-21',['2026-02','2026-03'])]:
            with self.subTest(stop=stop):
                result=self.schedule(v,stop=cutoff(stop));self.assertEqual([r['periode']for r in result['baris']],expected)
                self.assertEqual(result['total'],3333*len(expected))

    def test_stop_on_start_before_first_booking_is_allowed_without_changing_balance(self):
        v=config('2026-02-20');stop=cutoff('2026-02-20')
        self.assertEqual(book.validate_stop(stop,date(2026,2,20),3,date(2026,2,20)),date(2026,2,20))
        result=self.schedule(v,stop=stop)
        self.assertEqual(result['baris'],[]);self.assertEqual(result['total'],0);self.assertEqual(result['nilai_akhir'],10000)
        with self.assertRaises(book.Invalid):self.schedule(v,stop=cutoff('2026-02-19'))

    def test_future_stop_is_an_audited_directive_and_never_claims_disposal(self):
        result=self.schedule(config('2027-02-20'),stop=cutoff('2027-04-20'),today=date(2026,12,7))
        self.assertEqual([r['periode']for r in result['baris']],['2027-02','2027-03'])
        self.assertEqual(result['berhenti'],'2027-04-20');self.assertEqual(result['status'],'Pratinjau sampai tanggal penghentian')
        self.assertGreater(result['nilai_akhir'],result['residu'])

    def test_new_activation_past_first_due_is_held_without_moving_any_date(self):
        v=config()
        with self.assertRaises(book.Invalid):book.validate_activation(v,10000,date(2026,2,1),date(2026,2,1),date(2026,2,21))
        result=self.schedule(v,activation_date=date(2026,2,21))
        self.assertTrue(result['aktivasi_ditahan']);self.assertIn('20-02-2026',result['alasan_aktivasi']);self.assertIn('21-02-2026',result['alasan_aktivasi'])
        self.assertEqual(result['baris'][0]['tanggal_buku'],'2026-02-20')

    def test_activation_on_or_before_first_due_is_not_backdated(self):
        for day in(date(2026,2,19),date(2026,2,20)):
            self.assertEqual(book.validate_activation(config(),10000,date(2026,2,1),date(2026,2,1),day),date(2026,2,20))
        self.assertEqual(book.validate_activation(config('2026-02-25'),10000,date(2026,2,1),date(2026,2,1),date(2026,3,19)),date(2026,3,20))

    def test_activation_requires_explicit_server_date_never_local_default(self):
        for missing in(None,'2026-02-20'):
            with self.assertRaises(book.Invalid):book.validate_activation(config(),10000,date(2026,2,1),date(2026,2,1),missing)

    def test_existing_plan_late_worker_is_not_a_new_activation(self):
        v=config();source=UUID(v['pengakuan_id'])
        state=dict(plan={'konfigurasi':v},mode='dengan',sources=[(source,date(2026,2,1),10000,uuid4())],siap=date(2026,2,1),audit=[],server_today=date(2026,4,7))
        existing=book.preview(state);new=book.preview(state,v)
        self.assertFalse(existing['aktivasi_ditahan']);self.assertTrue(new['aktivasi_ditahan'])
        self.assertNotIn('aktif',existing['status'].lower());self.assertEqual(existing['baris'][0]['tanggal_buku'],'2026-02-20')

    def test_readonly_formal_flag_zero_retains20_calendar(self):
        with patch.dict(os.environ,{release.FLAG:'0'}):self.assertEqual(self.schedule()['tanggal_buku_pertama'],'2026-02-20')

    def test_ready_and_recognition_boundaries_remain_strict(self):
        with self.assertRaises(book.Invalid):book.validate_start(config('2026-02-15'),10000,date(2026,2,16),date(2026,2,1))
        with self.assertRaises(book.Invalid):book.validate_start(config('2026-02-15'),10000,date(2026,2,1),date(2026,2,16))

    def test_range_checks_validate_last_book_date_not_unused_next_month(self):
        result=self.schedule(config('9999-12-20',umur_bulan='1'))
        self.assertEqual(result['baris'][0]['tanggal_buku'],'9999-12-20')
        for v in(config('9999-12-21',umur_bulan='1'),config('9999-12-20',umur_bulan='2')):
            with self.assertRaises(book.Invalid):self.schedule(v)

    def test_old_stop_token_is_not_a_formal_calendar_override(self):
        with self.assertRaises(book.Invalid):self.schedule(config('2026-02-05'),stop=cutoff('2026-03-01')|{'prorata':'batas_bulan'})

    def test_legacy_fixture_outside_formal_keeps_original_month_first_rows(self):
        with patch.dict(os.environ,{},clear=True):
            result=self.schedule(config('2026-03-01',kebijakan='fixture_buku_eksplisit'),today=date(2026,12,7))
            self.assertNotIn('tanggal_buku_pertama',result);self.assertNotIn('tanggal_buku',result['baris'][0]);self.assertEqual(result['baris'][0]['periode'],'2026-03')
            with self.assertRaises(book.Invalid):self.schedule(config('2026-03-02',kebijakan='fixture_buku_eksplisit'))

if __name__=='__main__':unittest.main()
