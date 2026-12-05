"""Historic quote views stay read-only and remain scoped to their document."""
from pathlib import Path
import sys,unittest
from uuid import uuid4
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import penawaran_read as reads,penawaran_tampilan as view,penawaran_gate as gate
from test_penawaran_form import record,ACTIVE
class HistoryBoundary(unittest.TestCase):
 def test_old_snapshot_has_version_links_without_mutative_actions(self):
  r=record();r['historical']=True
  html=view.detail(r,[dict(id=uuid4(),revisi=1,aksi='buat',status='draf',waktu=r['waktu'],pengguna_nama='Operator contoh')],'csrf',str(ACTIVE[1]))
  self.assertIn('baca saja',html);self.assertIn('Buka versi terbaru',html)
  self.assertIn('?versi=1',html);self.assertIn('Deskripsi tetap',html)
  self.assertNotIn('method="post"',html);self.assertNotIn('Ubah Penawaran</a>',html);self.assertNotIn('Hapus Penawaran</a>',html)
 def test_version_read_requires_root_and_revision_in_same_rls_query(self):
  conn=Mock();conn.execute.return_value.fetchone.return_value=None
  ident=uuid4();self.assertIsNone(reads.version(conn,ident,2))
  query,params=conn.execute.call_args.args
  self.assertEqual(params,(ident,2));self.assertIn('v.akar_id=%s AND v.revisi=%s',query)
  self.assertNotIn('UPDATE',query);self.assertNotIn('DELETE',query)
 def test_unreviewed_catalogue_never_opens_gate(self):
  from unittest.mock import patch
  with patch.object(gate,'EXPECTED','0'*64):
   conn=Mock();self.assertFalse(gate.ready(conn));conn.execute.assert_not_called()
if __name__=='__main__':unittest.main()
