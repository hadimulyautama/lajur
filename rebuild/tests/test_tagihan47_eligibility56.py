"""Discover forms without private-period reads or masking integrity failures."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock,patch
from uuid import UUID
import psycopg
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import tagihan47_web as web,pemesanan_dp47_read as advances
from test_penjualan_kontrak47 import invoice
ROOT=UUID(int=201);ORDER=UUID(int=202)
def record():
 return dict(id=str(ROOT),pesanan_id=str(ORDER),sasaran_id=str(ROOT),aksi='buat',
             editor_isian=invoice(),revisi=1,sisa_minor=1000,kredit_minor=0,tanggal='2026-12-06')
class Eligibility(TestCase):
 def setUp(self):
  self.conn=MagicMock();self.has_return=False
  def execute(sql,args):
   if 'FROM lajur.retur_penjualan47' in sql:return SimpleNamespace(fetchone=lambda:(self.has_return,))
   raise AssertionError('Unexpected direct private query: '+sql)
  self.conn.execute.side_effect=execute
  self.patches=[patch.object(web.read.api,'request',return_value=[dict(jumlah_tersisa='1')]),
                patch.object(advances,'summary',return_value=dict(tersedia_minor=0)),
                patch.object(web.dispatch,'preview_invoice'),
                patch.object(web.dispatch,'preview_delete_invoice',return_value=({},'b'*64))]
  for p in self.patches:p.start()
 def tearDown(self):
  for p in reversed(self.patches):p.stop()
 def test_open_form_never_reads_private_period_or_guarantees_save(self):
  value=web._actions(self.conn,record())
  self.assertTrue(value['can_edit']);self.assertIn('pratinjau',value['edit_discovery_note'])
  web.dispatch.preview_invoice.assert_not_called()
  self.assertTrue(all('lajur.periode'not in c.args[0]for c in self.conn.execute.call_args_list))
 def test_invalid_old_account_does_not_prevent_opening_form_to_fix_it(self):
  value=record();value['editor_isian']['akun_pendapatan'][0]['akun']='arsip-lama'
  self.assertTrue(web._actions(self.conn,value)['can_edit'])
  web.dispatch.preview_invoice.assert_not_called()
 def test_return_history_still_explains_unsupported_correction(self):
  self.has_return=True;value=web._actions(self.conn,record())
  self.assertFalse(value['can_edit']);self.assertIn('riwayat retur',value['edit_blocked_reason'])
 def test_expected_legacy_return_provenance_hold_does_not_crash_detail(self):
  web.read.api.request.side_effect=psycopg.errors.TooManyRows('Provenance retur belum tersedia')
  value=web._actions(self.conn,record())
  self.assertFalse(value['can_return']);self.assertTrue(value['return_blocked_reason'])
  self.assertTrue(value['can_edit']);self.assertTrue(value['can_delete'])
 def test_unexpected_permission_failure_is_not_hidden_as_zero_stock(self):
  web.read.api.request.side_effect=psycopg.errors.InsufficientPrivilege('denied')
  with self.assertRaises(psycopg.errors.InsufficientPrivilege):web._actions(self.conn,record())
 def test_allocation_uses_entire_order_available_not_picker_slice(self):
  advances.summary.return_value=dict(tersedia_minor=500)
  self.assertTrue(web._actions(self.conn,record())['can_allocate'])
  advances.summary.assert_called_once_with(self.conn,str(ORDER))
  self.assertEqual([c.args[1]for c in web.read.api.request.call_args_list],['sumber_retur_tagihan53'])
 def test_historical_document_never_probes_or_advertises_mutation(self):
  value=web._actions(self.conn,dict(record(),historical=True))
  self.assertTrue(all(value['can_'+name]is False for name in('edit','delete','receive','allocate','return')))
  web.dispatch.preview_invoice.assert_not_called();web.read.api.request.assert_not_called();self.conn.execute.assert_not_called()
