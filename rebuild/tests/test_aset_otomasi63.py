"""Pure presentation tests for the existing status RPC; never execute PostgreSQL."""
from datetime import date,datetime
from pathlib import Path
import os,sys,unittest
from unittest.mock import patch
from uuid import UUID,uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import aset_otomasi63 as view


class Cursor:
    def __init__(self,rows):self.rows=rows
    def fetchone(self):return self.rows[0]if self.rows else None
    def __iter__(self):return iter(self.rows)


class Connection:
    def __init__(self,payload=None,rows=None,error=None):self.payload=payload;self.rows=rows;self.error=error;self.calls=[]
    def execute(self,query,params):
        self.calls.append((query,params))
        if self.error:raise self.error
        if query==view.STATUS_SQL:return Cursor([(self.payload,)])
        if query==view.LIST_SQL:return Cursor(self.rows or [])
        raise AssertionError('No other DB action permitted')


def payload(asset,code='aktif',*,worker=None):
    return dict(status=code,aset_id=str(asset),jadwal_id=str(uuid4()),versi=1,
                tanggal_berikutnya=None if code in('selesai','dihentikan')else'2026-03-20',
                ordinal_berikutnya=3,penghentian='2026-03-20'if code=='dihentikan'else None,
                pelaksana='Sistem perusahaan',worker=worker)


class StatusDTO(unittest.TestCase):
    def setUp(self):
        chosen=patch.object(view.gate,'contract',return_value=view.metadata);chosen.start();self.addCleanup(chosen.stop)
        self.enabled=patch.object(view.gate,'enabled',return_value=True);self.enabled.start();self.addCleanup(self.enabled.stop)
        self.installed=patch.object(view.metadata,'installed',return_value=True);self.present=self.installed.start();self.addCleanup(self.installed.stop)
        self.ready_patch=patch.object(view.metadata,'ready',return_value=True);self.ready=self.ready_patch.start();self.addCleanup(self.ready_patch.stop)

    def test_status_reader_accepts_every_verified_automation_successor(self):
        for selected in view.gate.AUTOMATION_CONTRACTS:
            with self.subTest(contract=selected.__name__),patch.object(view.gate,'contract',return_value=selected),patch.object(selected,'installed',return_value=True),patch.object(selected,'ready',return_value=True):
                asset=uuid4();c=Connection(payload(asset,'dihentikan'));result=view.status(c,asset)
                self.assertTrue(result['available']);self.assertEqual(result['status'],'dihentikan');self.assertEqual(len(c.calls),1)

    def test_successor_drift_never_claims_an_automation_status(self):
        selected=view.gate.financial
        with patch.object(view.gate,'contract',return_value=selected),patch.object(selected,'installed',return_value=True),patch.object(selected,'ready',return_value=False):
            c=Connection();result=view.status(c,uuid4());self.assertFalse(result['available']);self.assertEqual(c.calls,[])

    def test_missing_or_plain_plan_never_becomes_active(self):
        asset=uuid4()
        for raw in(None,{},dict(jadwal={'id':str(uuid4())}),dict(status={'aktif':True}),dict(status='paused')):
            with self.subTest(raw=raw):
                result=view.status(Connection(raw),asset)
                self.assertFalse(result['available']);self.assertEqual(result['status'],'belum_diketahui');self.assertIsNone(result['tanggal_berikutnya'])

    def test_explicit_sql_no_schedule_is_belum_aktif_not_missing_metadata(self):
        asset=uuid4();raw=dict(status='belum_aktif',pelaksana='Sistem perusahaan')
        result=view.status(Connection(raw),asset)
        self.assertTrue(result['available']);self.assertEqual(result['status'],'belum_aktif');self.assertEqual(result['label'],'Belum diaktifkan')
        self.assertIsNone(result['jadwal_id']);self.assertIsNone(result['ordinal_berikutnya']);self.assertEqual(result['worker']['status'],'belum_diketahui')

    def test_active_schedule_and_unknown_worker_are_separate_facts(self):
        asset=uuid4();raw=payload(asset);raw['snapshot']={'history':'must not escape DTO'}
        c=Connection(raw);result=view.status(c,asset)
        self.assertTrue(result['available']);self.assertEqual(result['status'],'aktif');self.assertEqual(result['tanggal_berikutnya'],date(2026,3,20));self.assertEqual(result['ordinal_berikutnya'],3)
        self.assertIsInstance(result['jadwal_id'],UUID);self.assertEqual(result['worker']['status'],'belum_diketahui');self.assertEqual(result['worker']['freshness'],'tidak_dinilai')
        self.assertNotIn('snapshot',result);self.assertNotIn('jadwal',result);self.assertEqual(c.calls[0][1],(asset,))
        self.assertNotIn('snapshot',c.calls[0][0]);self.assertNotIn('pelaksanaan_terakhir',result)
        self.assertIn("data->'pelaksanaan_terakhir'->'alasan'",c.calls[0][0])

    def test_worker_report_is_typed_last_report_without_python_freshness_policy(self):
        asset=uuid4();worker=dict(status='siap',alasan='',diperiksa_pada='2020-01-01T00:00:00+00:00')
        result=view.status(Connection(payload(asset,worker=worker)),asset)
        self.assertEqual(result['worker']['status'],'siap');self.assertIn('terakhir',result['worker']['label']);self.assertIsInstance(result['worker']['diperiksa_pada'],datetime)
        self.assertEqual(result['worker']['freshness'],'tidak_dinilai')

    def test_malformed_worker_report_does_not_invent_current_health(self):
        asset=uuid4()
        for worker in(dict(status='siap',alasan='transport',diperiksa_pada='2026-03-01T00:00:00Z'),dict(status='siap',alasan='',diperiksa_pada='not-a-time'),dict(status='siap',alasan='',diperiksa_pada='2026-03-01T00:00:00')):
            result=view.status(Connection(payload(asset,worker=worker)),asset)
            self.assertEqual(result['worker']['status'],'belum_diketahui');self.assertIsNone(result['worker']['diperiksa_pada']);self.assertEqual(result['status'],'aktif')

    def test_stopped_and_correction_states_are_not_interchangeable(self):
        asset=uuid4();stopped=view.status(Connection(payload(asset,'dihentikan')),asset);held=view.status(Connection(payload(asset,'perlu_koreksi')),asset)
        self.assertEqual(stopped['status'],'dihentikan');self.assertEqual(stopped['penghentian'],date(2026,3,20));self.assertIsNone(stopped['tanggal_berikutnya'])
        self.assertEqual(held['status'],'perlu_koreksi');self.assertEqual(held['tanggal_berikutnya'],date(2026,3,20));self.assertNotEqual(stopped['label'],held['label']);self.assertIn('belum dapat diproses',held['keterangan'])

    def test_closed_period_reason_is_retained_and_escaped_by_existing_frontend(self):
        from app.aset_ui_web import automation_panel
        asset=uuid4();reason='Periode <Maret 2026> terkunci & belum tersedia'
        raw=payload(asset,'tertahan')|dict(alasan_tertahan=reason,tanggal_periode_tertahan='2026-03-20')
        result=view.status(Connection(raw),asset);html=automation_panel(result)
        self.assertEqual(result['status'],'tertahan');self.assertEqual(result['alasan_tertahan'],reason);self.assertEqual(result['keterangan'],reason)
        self.assertEqual(result['tanggal_periode_tertahan'],date(2026,3,20))
        self.assertIn('&lt;Maret 2026&gt;',html);self.assertIn('&amp; belum tersedia',html);self.assertNotIn('<Maret 2026>',html)

    def test_malformed_held_reason_stays_held_with_honest_unverified_note(self):
        asset=uuid4()
        for reason in(None,'','   ','x'*241,'bad\nreason','bad\x7freason','bad\x85reason',{'message':'not text'}):
            with self.subTest(reason=reason):
                result=view.status(Connection(payload(asset,'tertahan')|dict(alasan_tertahan=reason)),asset)
                self.assertTrue(result['available']);self.assertEqual(result['status'],'tertahan');self.assertIsNone(result['alasan_tertahan']);self.assertIn('belum dapat diverifikasi',result['keterangan'])

    def test_optional_malformed_held_date_does_not_replace_reason_or_worker_report(self):
        asset=uuid4();reason='Akun penyusutan diarsipkan'
        worker=dict(status='siap',alasan='',diperiksa_pada='2026-03-20T00:00:00+00:00')
        result=view.status(Connection(payload(asset,'tertahan',worker=worker)|dict(alasan_tertahan=reason,tanggal_periode_tertahan='not-a-date')),asset)
        self.assertEqual(result['alasan_tertahan'],reason);self.assertIsNone(result['tanggal_periode_tertahan']);self.assertIn(reason,result['keterangan']);self.assertIn('Tanggal periode tertahan belum dapat diverifikasi',result['keterangan'])
        self.assertEqual(result['worker']['status'],'siap');self.assertEqual(result['status'],'tertahan')

    def test_old_held_reason_is_not_exposed_for_other_sql_states(self):
        asset=uuid4()
        for code in('aktif','perlu_koreksi','dihentikan','selesai','belum_aktif'):
            raw=payload(asset,code)if code!='belum_aktif'else dict(status=code,pelaksana='Sistem perusahaan')
            raw.update(alasan_tertahan='Old failed attempt',tanggal_periode_tertahan='2026-03-20')
            result=view.status(Connection(raw),asset)
            self.assertEqual(result['status'],code);self.assertIsNone(result['alasan_tertahan']);self.assertIsNone(result['tanggal_periode_tertahan']);self.assertNotIn('Old failed attempt',result['keterangan'])

    def test_wrong_asset_or_incomplete_schedule_proof_is_unknown(self):
        asset=uuid4()
        for changes in(dict(aset_id=str(uuid4())),dict(jadwal_id=None),dict(versi=True),dict(ordinal_berikutnya=0),dict(tanggal_berikutnya='20260320')):
            result=view.status(Connection(payload(asset)|changes),asset)
            self.assertFalse(result['available']);self.assertEqual(result['status'],'belum_diketahui');self.assertIsNone(result['jadwal_id'])

    def test_metadata_absent_or_partial_does_not_call_rpc_or_fall_back_to_legacy(self):
        asset=uuid4()
        self.present.return_value=False;c=Connection(payload(asset));result=view.status(c,asset)
        self.assertFalse(result['available']);self.assertEqual(c.calls,[]);self.ready.assert_not_called()
        self.present.return_value=True;self.ready.return_value=False;c=Connection(payload(asset));result=view.status(c,asset)
        self.assertFalse(result['available']);self.assertEqual(c.calls,[])

    def test_foreign_or_unauthorized_rpc_error_is_not_a_legacy_fallback(self):
        c=Connection(error=PermissionError('Synthetic RPC denial'))
        with self.assertRaises(PermissionError):view.status(c,uuid4())
        self.assertEqual(len(c.calls),1)

    def test_invalid_identity_rejected_before_any_metadata_or_rpc_access(self):
        c=Connection()
        with self.assertRaises(view.Invalid):view.status(c,'not-a-uuid')
        self.present.assert_not_called();self.ready.assert_not_called();self.assertEqual(c.calls,[])


class WindowDTO(unittest.TestCase):
    def setUp(self):
        chosen=patch.object(view.gate,'contract',return_value=view.metadata);chosen.start();self.addCleanup(chosen.stop)
        self.gate=patch.object(view.gate,'enabled',return_value=True);self.gate.start();self.addCleanup(self.gate.stop)
        self.p=patch.object(view.metadata,'installed',return_value=True);self.present=self.p.start();self.addCleanup(self.p.stop)
        self.r=patch.object(view.metadata,'ready',return_value=True);self.ready=self.r.start();self.addCleanup(self.r.stop)

    def test_bounded_window_calls_one_projected_select_and_deduplicates_ids(self):
        a,b=uuid4(),uuid4();c=Connection(rows=[(a,'aktif','2026-03-20'),(b,'dihentikan',None)])
        result=view.statuses(c,[a,b,a])
        self.assertEqual(len(c.calls),1);self.assertEqual(c.calls[0][1],([a,b],));self.present.assert_called_once();self.ready.assert_called_once()
        self.assertEqual(result[a]['status'],'aktif');self.assertEqual(result[b]['status'],'dihentikan');self.assertIsNone(result[b]['tanggal_berikutnya'])
        self.assertNotIn('jadwal',result[a]);self.assertNotIn('worker',result[a]);self.assertNotIn('snapshot',c.calls[0][0]);self.assertIn('MATERIALIZED',c.calls[0][0])

    def test_100_selected_ids_supported_but_more_or_unbounded_input_rejected_without_io(self):
        ids=[uuid4()for _ in range(100)];c=Connection(rows=[(x,'belum_aktif',None)for x in ids]);self.assertEqual(len(view.statuses(c,ids)),100)
        for values in(ids+[uuid4()],iter(ids),'all'):
            other=Connection()
            with self.assertRaises(view.Invalid):view.statuses(other,values)
            self.assertEqual(other.calls,[])

    def test_empty_window_performs_no_metadata_or_rpc_access(self):
        c=Connection();self.assertEqual(view.statuses(c,[]),{});self.present.assert_not_called();self.ready.assert_not_called();self.assertEqual(c.calls,[])

    def test_missing_unrequested_or_duplicate_result_rows_fail_closed(self):
        a,b=uuid4(),uuid4()
        for rows in([],[(b,'aktif','2026-03-20')],[(a,'aktif','2026-03-20'),(a,'aktif','2026-03-20')]):
            with self.subTest(rows=rows):
                with self.assertRaises(view.Invalid):view.statuses(Connection(rows=rows),[a])


class FeatureConfiguration(unittest.TestCase):
    def setUp(self):
        chosen=patch.object(view.gate,'contract',return_value=view.metadata);chosen.start();self.addCleanup(chosen.stop)

    def test_default_off_never_queries_metadata_or_rpc(self):
        with patch.dict(os.environ,{},clear=True),patch.object(view.metadata,'installed')as installed,patch.object(view.metadata,'ready')as ready:
            c=Connection();result=view.status(c,uuid4())
        self.assertEqual(result['status'],'belum_diketahui');self.assertFalse(result['available']);self.assertEqual(c.calls,[]);installed.assert_not_called();ready.assert_not_called()

    def test_readonly_write_switch_off_does_not_hide_persisted_sql_status(self):
        asset=uuid4();flags={'LAJUR_ASET_TETAP_ENABLED':'1','LAJUR_POSTING_ENABLED':'1','LAJUR_ASET_TETAP_WRITE_ENABLED':'0'}
        with patch.dict(os.environ,flags,clear=True),patch.object(view.metadata,'installed',return_value=True),patch.object(view.metadata,'ready',return_value=True):
            result=view.status(Connection(payload(asset)),asset)
        self.assertEqual(result['status'],'aktif');self.assertTrue(result['available']);self.assertEqual(result['worker']['status'],'belum_diketahui')

if __name__=='__main__':unittest.main()
