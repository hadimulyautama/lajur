"""Real GET ancestors for asset editors, not fake tabs or POST endpoints."""
import unittest,sys,json,shutil,subprocess
from pathlib import Path
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.header_navigasi import route,SCRIPT
class Ancestors(unittest.TestCase):
    def test_activation_returns_to_asset_plan_and_detail(self):
        ident=str(uuid4());root='/aset-tetap/'+ident
        module,crumbs=route(root+'/penyusutan-buku/form/mulai')
        self.assertEqual(module,'/aset-tetap')
        self.assertEqual([p for p,n in crumbs if p],['/aset-tetap',root,root+'/penyusutan-buku'])
        self.assertEqual(crumbs[-1],('','Aktifkan Penyusutan'))
    def test_back_walks_reversal_history_depreciation_and_asset(self):
        root='/aset-tetap/'+str(uuid4());path=root+'/koreksi-buku';walk=[]
        while path!='/aset-tetap':path=[p for p,n in route(path)[1]if p][-1];walk.append(path)
        self.assertEqual(walk,[root+'/posting-buku',root+'/penyusutan-buku',root,'/aset-tetap'])
        self.assertEqual([p for p,n in route(root+'/koreksi-buku/'+str(uuid4()))[1]if p][-1],root+'/koreksi-buku')
    def test_adjustment_returns_to_its_asset(self):
        root='/aset-tetap/'+str(uuid4())
        self.assertEqual(route(root+'/penyesuaian'),('/aset-tetap',[('/aset-tetap','Aset Tetap'),(root,'Detail Aset'),('','Penyesuaian')]))
    def test_asset_edit_has_real_detail_parent(self):
        ident=str(uuid4());root='/aset-tetap/'+ident
        self.assertEqual(route(root+'/form/ubah_info')[1][-2:],[(root,'Detail'),('','Ubah Informasi')])
    def test_proof_editor_preserves_order_and_evidence_context(self):
        order,proof=str(uuid4()),str(uuid4());base='/pembelian-aset/'+order
        module,crumbs=route(base+'/bukti/'+proof+'/form/cabut')
        self.assertEqual(module,'/pembelian-aset')
        self.assertEqual([p for p,n in crumbs if p],['/pembelian-aset',base,base+'/bukti',base+'/bukti/'+proof])
        self.assertEqual(crumbs[-1],('','Cabut Serah Terima'))
    def test_asset_back_targets_keep_filters_and_reject_unsafe_urls(self):
        node=shutil.which('node')
        if node is None:self.skipTest('Node unavailable; actual browser acceptance remains required')
        start=SCRIPT.index(' const roots=')
        gate=SCRIPT[start:SCRIPT.index(" const key=",start)]
        js="const location={origin:'https://fixture.invalid'},main={dataset:{company:'company-a'}};"+gate+";process.stdout.write(JSON.stringify(JSON.parse(require('fs').readFileSync(0,'utf8')).map(safe)));"
        values=['/aset-tetap?q=Mesin&per_page=20&page=2',
                '/pembelian-aset?status=terutang&per_page=10',
                '/penawaran-aset?q=unit&per_page=50',
                '/aset-tetap/abc?company=other',
                '/aset-tetap/abc/pratinjau/mulai',
                '/pembelian-aset/api/private',
                '/penawaran-aset/export',
                'https://outside.invalid/aset-tetap',
                '/aset-tetap/%2fadmin',
                '/aset-tetap?secret=removed&q=ok']
        result=subprocess.run([node,'-e',js],input=json.dumps(values),capture_output=True,text=True,check=True,timeout=5)
        self.assertEqual(json.loads(result.stdout),values[:3]+[None]*6+['/aset-tetap?q=ok'])

    def test_status_has_no_identifier_in_label_and_keeps_safe_section(self):
        ident,key=str(uuid4()),str(uuid4());root='/aset-tetap/'+ident
        _,crumbs=route(root+'/akun/status/'+key)
        self.assertEqual(crumbs[-2:],[(root+'/akun','Akun Aset'),('','Hasil Penyimpanan')])
        self.assertTrue(all(ident not in label and key not in label for p,label in crumbs))
if __name__=='__main__':unittest.main()
