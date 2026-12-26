"""Boundary tests: preview is separate/rollback-only; Save auth is unchanged."""
import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, MagicMock, patch, call
from uuid import UUID
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import penjualan47_preview as preview, penjualan47_api as api, web
from app.penjualan_kontrak47 import Invalid

ACTIVE=(UUID(int=101),UUID(int=102),'csrfhash')


class PreviewBoundary(TestCase):
    def test_success_rolls_back_then_closes_never_commits(self):
        conn=MagicMock();events=[]
        conn.rollback.side_effect=lambda:events.append('rollback')
        conn.close.side_effect=lambda:events.append('close')
        with patch.object(web,'_principal',return_value=conn) as principal:
            with preview.connection(ACTIVE) as wrapped:
                self.assertTrue(wrapped.penjualan_preview)
                wrapped.execute('SELECT 1')
                with wrapped.transaction(): pass
        principal.assert_called_once_with(ACTIVE,preview_snapshot=True)
        self.assertEqual(events,['rollback','close'])
        conn.commit.assert_not_called()
        conn.__enter__.assert_not_called() if hasattr(conn,'__enter__') else None
        conn.transaction.assert_called_once_with()

    def test_exception_still_rolls_back_and_closes(self):
        conn=Mock()
        with patch.object(web,'_principal',return_value=conn):
            with self.assertRaisesRegex(RuntimeError,'calculation'):
                with preview.connection(ACTIVE):
                    raise RuntimeError('calculation')
        conn.rollback.assert_called_once_with();conn.close.assert_called_once_with()
        conn.commit.assert_not_called()

    def test_failed_rollback_discards_connection(self):
        conn=Mock();conn.rollback.side_effect=RuntimeError('connection lost')
        with patch.object(web,'_principal',return_value=conn):
            with self.assertRaisesRegex(RuntimeError,'connection lost'):
                with preview.connection(ACTIVE): pass
        conn.close.assert_called_once_with();conn.commit.assert_not_called()

    def test_event_cannot_execute_from_preview(self):
        conn=Mock()
        with patch.object(web,'_principal',return_value=conn):
            with preview.connection(ACTIVE) as wrapped:
                with self.assertRaises(Invalid):
                    api.request(wrapped,'hapus_tagihan47',dict(akar=UUID(int=1),revisi=1,key=UUID(int=2),alasan='Salah',fp='a'*64))
        conn.execute.assert_not_called();conn.rollback.assert_called_once_with()

    def test_manual_auth_sets_mode_before_context_query_and_checks_binding(self):
        identity=Mock();identity.__enter__=Mock(return_value=identity);identity.__exit__=Mock(return_value=False)
        identity.execute.return_value.fetchone.return_value=('lajur_pilot_a',)
        for preview_mode,read_mode,first in (
            (True,False,'SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ WRITE'),
            (False,True,'SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'),
            (False,False,None)):
            with self.subTest(preview=preview_mode,read=read_mode):
                conn=Mock();conn.execute.return_value.fetchone.return_value=ACTIVE[:2]
                with patch.object(web.identity_stream116,'lease',return_value=identity),patch.object(web.db,'perusahaan',return_value=conn) as opener:
                    result=web._principal(ACTIVE,read_snapshot=read_mode,preview_snapshot=preview_mode)
                    self.assertIs(result.connection if read_mode else result,conn)
                opener.assert_called_once_with('lajur_pilot_a')
                calls=conn.execute.call_args_list
                if first: self.assertEqual(calls[0],call(first))
                else:self.assertEqual(len(calls),1)
                self.assertEqual(calls[-1],call('SELECT pengguna_id,perusahaan_id FROM lajur.konteks()'))
        with self.assertRaises(ValueError):
            web._principal(ACTIVE,read_snapshot=True,preview_snapshot=True)
