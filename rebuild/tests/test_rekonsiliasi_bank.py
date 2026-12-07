"""No fake matching inference; presentation is explicitly a local prototype."""
from datetime import date
from pathlib import Path
import sys,unittest
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import rekonsiliasi_bank as domain,rekonsiliasi_bank_tampilan as view
class Evidence(unittest.TestCase):
 def test_states_require_evidence_and_exact_amount(self):
  cases=[(100,0,False,'belum_diverifikasi'),(100,0,True,'belum_cocok'),(-100,20,True,'sebagian'),(100,100,True,'cocok')]
  for amount,allocated,proof,expected in cases:self.assertEqual(domain.state(amount,allocated,proof),expected)
 def test_invalid_allocations_are_not_presented_as_matching(self):
  for amount,allocated in[(0,0),(100,101),(100,-1),(True,1)]:
   with self.assertRaises(ValueError):domain.state(amount,allocated,True)
 def test_prototype_retains_escaping_status_all_fields_pager_and_audit(self):
  ident=uuid4();row=dict(id=ident,tanggal=date(2026,12,7),deskripsi='<Bukti>',referensi='<ref>',jumlah_minor=-10000,teralokasi=2500,sisa=7500,jurnal_id=ident,urutan=2,status='sebagian')
  data=dict(akun='1130',nama='Bank sintetis',aktif=True,revisi=1,side='jurnal',status='semua',page=1,size=20,more=False,rows=[row])
  audit=[dict(aksi='batal',versi=2,jumlah_minor=2500,waktu='2026-12-07T01:00Z',prinsipal='QA',pengguna='actor',alasan='<alasan>',pasangan=[dict(referensi_bank='ref',jurnal=ident,deskripsi_jurnal='<jurnal>',urutan=2,jumlah_minor=2500)])]
  html=view.render(data,audit)
  for value in('&lt;Bukti&gt;','&lt;ref&gt;','&lt;alasan&gt;','&lt;jurnal&gt;','Sebagian cocok','Rp25,00','Rp75,00','10','20','50','100','QA','actor','2026-12-07T01:00Z','belum tersedia di Beta','button disabled','/jurnal/'+str(ident)):
   self.assertIn(value,html)
  self.assertNotIn('method="post"',html)
 def test_scaffold_and_empty_are_distinct(self):
  self.assertIn('Memuat bukti',view.render())
  d=dict(akun='1130',nama='Bank',aktif=True,revisi=0,side='bank',status='semua',page=1,size=20,more=False,rows=[])
  self.assertIn('Belum ada bukti sesuai filter',view.render(d))
if __name__=='__main__':unittest.main()
