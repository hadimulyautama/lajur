"""A paused old form must fail before any SQL or accidental new operation."""
from copy import deepcopy
from pathlib import Path
import os,sys,unittest
from unittest.mock import patch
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
if __name__=='__main__':unittest.main()
