"""A paused old form must fail before any SQL or accidental new operation."""
from copy import deepcopy
from pathlib import Path
import os,sys,unittest
from unittest.mock import patch,Mock
from uuid import uuid4
from fastapi import HTTPException
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pengiriman_web as w

class PausedShipping(unittest.TestCase):
    def test_pause_before_any_database_access_preserves_original_payload(self):
        values={'permintaan':str(uuid4()),'raw':{'jumlah':'60'},'revisi':'0'};original=deepcopy(values)
        for operation in (w.preview_values,w.save_values):
            with self.subTest(operation=operation.__name__),patch.dict(os.environ,{'LAJUR_PENGIRIMAN_ENABLED':'0'}),patch.object(w.web,'_principal')as connect:
                with self.assertRaises(HTTPException)as raised:operation((uuid4(),uuid4(),'hash'),uuid4(),values)
                self.assertEqual(raised.exception.status_code,503);connect.assert_not_called();self.assertEqual(values,original)
class RecoverablePreviewError(unittest.TestCase):
    def test_only_input_and_recoverable_quota_errors_can_clear_after_preview(self):
        self.assertTrue(w.preview_can_clear_error(w.domain.Invalid('jumlah','Periksa jumlah')))
        self.assertTrue(w.preview_can_clear_error(w.psycopg.errors.InvalidParameterValue()))
        for message,allowed in(('Jumlah melebihi sisa pesanan yang belum diserahkan',True),('Pesanan, pemenuhan, stok atau dampak berubah; isian tetap, hitung kembali',True),('Permintaan Pengiriman dipakai untuk tindakan atau isian lain',False),('Pesanan berubah; buka versi terbaru',False)):
            error=Mock(spec=w.psycopg.errors.TooManyRows);error.diag.message_primary=message
            with self.subTest(message=message):self.assertEqual(w.preview_can_clear_error(error),allowed)
    def test_preview_does_not_clear_permission_uncertain_or_invariant_errors(self):
        for kind in(w.psycopg.errors.InsufficientPrivilege,w.psycopg.OperationalError,w.psycopg.errors.CheckViolation,w.psycopg.errors.UniqueViolation,w.psycopg.errors.SerializationFailure):
            with self.subTest(kind=kind):self.assertFalse(w.preview_can_clear_error(kind()))

if __name__=='__main__':unittest.main()
