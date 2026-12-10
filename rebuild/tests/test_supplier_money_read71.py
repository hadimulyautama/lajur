"""Focused compatibility-reader regressions; no database or financial writes."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
from datetime import date,datetime,timezone
from uuid import UUID
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import supplier_money_read71 as m,supplier_money_startup71 as gate,lot_startup72 as lot,pembelian_aset65 as assets,utang_pemasok as ap
I='11111111-1111-4111-8111-111111111111';J='22222222-2222-4222-8222-222222222222'
class Result:
 def __init__(self,one=None,rows=()):self.one=one;self.rows=rows
 def fetchone(self):return self.one
 def fetchall(self):return list(self.rows)
class Fake:
 def __init__(self,data=None,footprint=False,lot_footprint=False):self.data=data;self.footprint=footprint;self.lot_footprint=lot_footprint;self.calls=[]
 def execute(self,sql,params=None):
  from app import payment_correction_startup73 as correction
  if sql==correction.FOOTPRINT:return Result((False,))
  self.calls.append((sql,params))
  if sql==gate.FOOTPRINT:return Result((self.footprint,))
  if sql==lot.FOOTPRINT:return Result((self.lot_footprint,))
  if sql=='SELECT perusahaan_id FROM lajur.konteks()':return Result((UUID(I),))
  if sql.startswith('SELECT lajur.baca_penyelesaian_pembelian69'):return Result((self.data,))
  if 'saldo_pengadaan65'in sql:return Result(({'dp':0,'utang':0},))
  if 'SELECT EXISTS'in sql:return Result((False,False,False))
  return Result()
class Reads71(unittest.TestCase):
 def test_partial_install_never_falls_back_to_raw_legacy_data(self):
  self.assertFalse(gate.installed(Fake(footprint=False)))
  c=Fake(footprint=True)
  with self.assertRaisesRegex(ValueError,'pemasok belum terverifikasi'):gate.installed(c)
  self.assertIn((lot.FOOTPRINT,None),c.calls)
  self.assertNotIn((lot.REGISTRY,None),c.calls)
 def test_partial_lot_successor_never_uses_legacy_money_catalogue(self):
  c=Fake(footprint=True,lot_footprint=True)
  with self.assertRaisesRegex(ValueError,'konversi lot belum'):gate.installed(c)
  self.assertIn((lot.AVAILABLE,None),c.calls)
  self.assertNotIn((gate.AVAILABLE,None),c.calls)
 def test_report_materializes_authorized_position_once_and_preserves_bind_count(self):
  with patch.object(ap.multibar,'posisi_sql',return_value='SELECT 1'):
   old=ap.sources(None,payments=True,assets=False,settlements=False,money=False)
   new=ap.sources(None,payments=True,assets=False,settlements=False,money=True)
  self.assertEqual(old.count('%s'),new.count('%s'))
  self.assertEqual(new.count('payment_position71 AS MATERIALIZED'),1)
  self.assertNotIn('_pembayaran_pembelian71()',new)
  self.assertIn("baca_penyelesaian_pembelian69('payment_position71'",new)
 def test_group_link_is_a_validated_local_record_path(self):
  good={'document_id':I,'number':'PGP-2026-000001','detail_path':m.ROOT+I}
  self.assertEqual(m._parent(good),good)
  for path in ['https://example.invalid/'+I,'//example.invalid/'+I,m.ROOT+J]:
   with self.assertRaises(ValueError):m._parent(good|{'detail_path':path})
 def test_position_rejects_another_invoice_and_keeps_server_counts(self):
  data={'as_of':'2026-12-10','items':[{'document_id':I,'paid_minor':'30','history_count':2,'original_count':1}]}
  self.assertEqual(m.position(Fake(data),I,cutoff=date(2026,12,10)),dict(paid=30,history_count=2,original_count=1))
  data['items'][0]['document_id']=J
  with self.assertRaises(ValueError):m.position(Fake(data),I,cutoff=date(2026,12,10))
 def test_cutoff_is_an_explicit_date_and_not_a_timestamp(self):
  with self.assertRaises(ValueError):m.position(Fake(),I,cutoff=datetime(2026,12,10,tzinfo=timezone.utc))
 def test_bulk_child_cannot_offer_independent_delete(self):
  row=dict(id=I,source_id=None,kind='payment',date='2026-12-10',amount_minor='50',cash={'value':'1130','label':'Bank'},journal_id=J,reference='Bayar',actor_label='Penguji',can_delete=False,hold_reason='Kelola parent',recorded_at='2026-12-10T00:00:00Z',parent={'document_id':J,'number':'PGP-2026-000001','detail_path':m.ROOT+J})
  data={'items':[row],'pagination':dict(page=1,per_page=20,more=False,total=1)}
  result=m.history(Fake(data),J);self.assertEqual(result['groups'][I]['document_id'],J)
  row['can_delete']=True
  with self.assertRaisesRegex(ValueError,'tidak boleh dihapus'):m.history(Fake(data),J)
 def test_single_owner_history_and_validated_source_actions(self):
  single=dict(document_id=I,detail_path=m.ROOT+I,revision=2,status='active',can_update=True,can_delete=True,hold_reason=None)
  row=dict(id=J,source_id=None,kind='payment',date='2026-12-10',amount_minor='50',cash={'value':'1130','label':'Bank'},journal_id=J,reference='',actor_label='Penguji',can_delete=False,hold_reason=None,recorded_at='2026-12-10T00:00:00Z',single=single)
  data={'items':[row],'pagination':dict(page=1,per_page=20,more=False,total=1)}
  result=m.history(Fake(data),I);self.assertEqual(result['singles'][J],single);self.assertEqual(result['groups'],{})
  row['parent']={'document_id':I,'number':'PGP-2026-1','detail_path':m.ROOT+I}
  with self.assertRaisesRegex(ValueError,'dua pemilik'):m.history(Fake(data),I)
 def test_single_historical_rows_and_paths_cannot_grant_actions(self):
  single=dict(document_id=I,detail_path=m.ROOT+I,revision=2,status='corrected',can_update=False,can_delete=False,hold_reason='Buka versi aktif')
  self.assertEqual(m._single(single),single)
  for patching in [dict(can_update=True),dict(can_delete=True),dict(detail_path='//bad.invalid/'+I),dict(revision=True),dict(status='replaced'),dict(hold_reason='x\n')]:
   with self.assertRaises((ValueError,TypeError)):m._single(single|patching)
 def test_asset_detail_uses_the_real_business_clock_when71_is_installed(self):
  # This previously raised AttributeError: pembelian_dokumen has no today().
  with patch.object(assets.documents,'get',return_value={'id':UUID(I)}),patch.object(assets.documents,'history',return_value=[]),patch.object(m,'installed',return_value=True),patch.object(m,'position',return_value=dict(paid=0,history_count=0,original_count=0))as position,patch('app.pembelian_barang.today',return_value=date(2026,12,10)):
   result=assets.get(Fake(),UUID(I))
  self.assertIsNotNone(result);self.assertEqual(position.call_args.kwargs['cutoff'],date(2026,12,10))
if __name__=='__main__':unittest.main()
