"""Expense usability boundaries: domain status, action context, escaping and cutoff."""
from pathlib import Path
import sys,unittest
from unittest.mock import patch
from datetime import date
from types import SimpleNamespace
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import dokumen_biaya_draf_web as screen
from app.dokumen_biaya import DokumenTidakValid
from app.dokumen_biaya_form import error_markup

class ExpensePresentation(unittest.TestCase):
 def test_detail_starts_with_document_and_actions_before_history(self):
  ident,journal=uuid4(),uuid4();row=('BY-2026-1',date(2026,12,7),'<ref>',[],1,journal)
  meta=dict(id=ident,versi=1,pengganti=None,terbaru=ident,akar=ident,nomor_akar='BY-2026-1',nomor_fisik='BY-2026-1',boleh_ubah=True,alasan_blokir='',dihapus=None)
  items=[(1,'Vendor <x>','Biaya <x>','2100',11100000,0,11100000,'terutang',8100000,'5600',[],None)]
  with patch.object(screen.koreksi_dokumen_gate,'enabled',return_value=True),patch.object(screen.removal,'enabled',return_value=True):
   html=screen._posted(row,ident,items,[],version=meta)
  self.assertLess(html.index('<h2>BY-2026-1</h2>'),html.index('Riwayat perubahan'))
  self.assertIn('Dibayar sebagian',html);self.assertIn('Rp30.000,00',html);self.assertIn('Rp81.000,00',html)
  self.assertIn('>Ubah</a>',html);self.assertIn('>Duplikat</a>',html);self.assertIn('>Hapus</a>',html)
  self.assertNotIn('Vendor <x>',html);self.assertIn('Vendor &lt;x&gt;',html)
 def test_item_validation_link_does_not_interpret_message_as_html(self):
  html=error_markup('Item 2: pilih akun <script>','ubah')
  self.assertIn('href="#biaya-ubah-item-2"',html);self.assertIn('&lt;script&gt;',html);self.assertNotIn('<script>',html)
 def test_closed_or_missing_period_is_not_a_valid_preview(self):
  for value in (False,None):
   conn=SimpleNamespace(execute=lambda *a:SimpleNamespace(fetchone=lambda:(value,)))
   with self.assertRaises(DokumenTidakValid):screen._preview_period(conn,{'tanggal':'2026-12-07'})
 def test_open_period_preview_uses_exact_document_date(self):
  calls=[]
  def execute(q,args):calls.append((q,args));return SimpleNamespace(fetchone=lambda:(True,))
  screen._preview_period(SimpleNamespace(execute=execute),{'tanggal':'2026-12-07'})
  self.assertEqual(calls[0][1],(date(2026,12,7),));self.assertNotIn('UPDATE',calls[0][0])

if __name__=='__main__':unittest.main()
