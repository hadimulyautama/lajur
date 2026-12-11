"""Presentation-only parents sourced from already authorized document readers."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import header_navigasi as header,pembelian_bayar_web as payments

class HeaderParents(unittest.TestCase):
 def test_legacy_asset_journal_has_exact_document_parent(self):
  document,event=uuid4(),uuid4();root='/pembelian-aset/'+str(document)
  module,crumbs=header.route(root+'/jurnal/'+str(event))
  self.assertEqual(module,'/pembelian-aset');self.assertEqual(crumbs,[('/pembelian-aset','Pembelian Aset'),(root,'Detail Pembelian'),('','Detail Jurnal')])
  with header.page_context(root+'/jurnal/'+str(event)):
   html=header.page_header('Jurnal Pembelian Aset')
  self.assertIn('id="page-back" class="page-back" data-nav-back href="'+root+'"',html)
 def test_malformed_journal_path_does_not_fabricate_document_parent(self):
  for path in ['/pembelian-aset/not-a-uuid/jurnal/'+str(uuid4()),'/pembelian-aset/'+str(uuid4())+'/jurnal/not-an-event']:
   self.assertNotIn(('','Detail Jurnal'),header.route(path)[1])
 def test_loaded_payment_removal_emits_same_authoritative_parent_as_cancel(self):
  invoice_id=uuid4();values={k:''for k in payments.domain.DELETE_FIELDS};values.update(tagihan=str(invoice_id),permintaan=str(uuid4()),csrf='fixture',company=str(uuid4()),fingerprint='')
  invoice=dict(id=invoice_id,nomor='FIXTURE',snapshot=dict(pemasok=dict(nama='Pemasok fixture')),jenis='masuk',pengganti=None,pembalik=None,total=100)
  for target in ['/pembelian/tagihan/'+str(invoice_id),'/pembelian/penyelesaian/dokumen/'+str(invoice_id)]:
   with self.subTest(target=target),patch.object(payments.domain,'invoice_url',return_value=target),patch.object(payments.gate,'writable',return_value=False):
    html=payments.editor(uuid4(),values,invoice=invoice,mode='hapus')
   self.assertIn('data-navigation-parent="'+target+'"',html);self.assertIn('href="'+target+'"',html)
 def test_unresolved_invoice_scaffold_does_not_invent_parent_evidence(self):
  values={k:''for k in payments.domain.DELETE_FIELDS};values.update(tagihan='',permintaan=str(uuid4()),csrf='fixture',company=str(uuid4()),fingerprint='')
  with patch.object(payments.gate,'writable',return_value=False):html=payments.editor(uuid4(),values,mode='hapus',loading=True)
  self.assertNotIn('data-navigation-parent',html)
if __name__=='__main__':unittest.main()
