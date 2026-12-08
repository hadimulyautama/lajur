"""Shared invoice dispatcher regression, without DB, fixture writes or full CI."""
from pathlib import Path
import sys,unittest,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'));sys.path.insert(0,str(ROOT))
import pengadaan67_source as renderer
from app import pengadaan_startup67 as metadata
class ExistingInvoiceBoundary(unittest.TestCase):
 def test_stock_invoice_dispatch_branch_remains_the_exact_supported_predecessor(self):
  old=renderer.original('_sumber_tagihan_pembelian65');new=renderer.asset_guard('_sumber_tagihan_pembelian65')
  def stock(fn):return fn.split(" IF r.jenis='stok'THEN",1)[1].split(" ELSIF r.jenis='aset'THEN",1)[0]
  self.assertEqual(stock(old),stock(new))
  before=new.split(" ELSIF r.jenis='aset'THEN",1)[0]
  self.assertNotIn('_tujuan_dokumen_pengadaan67',before)
  asset=new.split(" ELSIF r.jenis='aset'THEN",1)[1]
  self.assertIn('lajur._tujuan_dokumen_pengadaan67(p_t,r.aset_dokumen_id)',asset)
 def test_render_matches_the_exact_reviewed_migration_and_readiness_pin(self):
  raw=(ROOT/'migrations'/f'{metadata.VERSION}.sql').read_bytes()
  self.assertEqual(renderer.render().encode(),raw)
  self.assertEqual(hashlib.sha256(raw).hexdigest(),metadata.MIGRATION_SHA)
if __name__=='__main__':unittest.main()
