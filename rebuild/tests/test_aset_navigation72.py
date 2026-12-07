"""Real GET ancestors for asset editors, not fake tabs or POST endpoints."""
import unittest,sys
from pathlib import Path
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.header_navigasi import route
class Ancestors(unittest.TestCase):
    def test_activation_returns_to_asset_plan_and_detail(self):
        ident=str(uuid4());root='/aset-tetap/'+ident
        module,crumbs=route(root+'/penyusutan-buku/form/mulai')
        self.assertEqual(module,'/aset-tetap')
        self.assertEqual([p for p,n in crumbs if p],['/aset-tetap',root,root+'/penyusutan-buku'])
        self.assertEqual(crumbs[-1],('','Aktifkan Penyusutan'))
    def test_asset_edit_has_real_detail_parent(self):
        ident=str(uuid4());root='/aset-tetap/'+ident
        self.assertEqual(route(root+'/form/ubah_info')[1][-2:],[(root,'Detail'),('','Ubah Informasi')])
    def test_proof_editor_preserves_order_and_evidence_context(self):
        order,proof=str(uuid4()),str(uuid4());base='/pembelian-aset/'+order
        module,crumbs=route(base+'/bukti/'+proof+'/form/cabut')
        self.assertEqual(module,'/pembelian-aset')
        self.assertEqual([p for p,n in crumbs if p],['/pembelian-aset',base,base+'/bukti',base+'/bukti/'+proof])
        self.assertEqual(crumbs[-1],('','Cabut Serah Terima'))
    def test_status_has_no_identifier_in_label_and_keeps_safe_section(self):
        ident,key=str(uuid4()),str(uuid4());root='/aset-tetap/'+ident
        _,crumbs=route(root+'/akun/status/'+key)
        self.assertEqual(crumbs[-2:],[(root+'/akun','Akun Aset'),('','Hasil Penyimpanan')])
        self.assertTrue(all(ident not in label and key not in label for p,label in crumbs))
if __name__=='__main__':unittest.main()
