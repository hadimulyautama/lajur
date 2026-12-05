"""Read/display and installer compatibility contracts; accounting invariants are tested on synthetic PG."""
import sys,os,unittest,hashlib
from pathlib import Path
from uuid import uuid4
from datetime import date,datetime,timezone
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tools')]
from app import nomor_jurnal as n,jurnal_umum as d,jurnal_umum_tampilan as v
import migrasi_nomor_jurnal as migration
from migrasi_koreksi_penerimaan import _check
class Read:
 def __init__(self,rows):self.rows=rows;self.calls=[]
 def execute(self,sql,args=None):self.calls.append((sql,args));return self
 def fetchall(self):return self.rows
class Numbers(unittest.TestCase):
 def setUp(self):self.env=patch.dict(os.environ,LAJUR_NOMOR_JURNAL_ENABLED='1');self.env.start();self.addCleanup(self.env.stop)
 def test_known_source_number_and_status_are_retained(self):
  j=uuid4();original={j:dict(nomor='FJ-2026-1',aksi='balik',sumber=('Faktur Jasa','/penjualan/asal'))};c=Read([(j,'LJ-FJ-2026-000003','FJ','koreksi',uuid4(),True)]);r=n.enrich(c,[j],original)[j]
  self.assertEqual(r['nomor'],'FJ-2026-1');self.assertEqual(r['aksi'],'balik');self.assertEqual(r['nomor_jurnal'],'LJ-FJ-2026-000003');self.assertNotIn('nomor_jurnal',original[j]);self.assertEqual(len(c.calls),1);self.assertTrue(c.calls[0][0].startswith('SELECT '))
 def test_payment_own_identity_is_not_parent_invoice_number(self):
  j=uuid4();c=Read([(j,'LJ-BPB-2026-000001','BPB','catat',None,False)]);r=n.enrich(c,[j],{})[j]
  self.assertEqual(r['nomor'],'LJ-BPB-2026-000001');self.assertEqual(r['label_sumber_jurnal'],'Pembayaran Pembelian');self.assertNotIn('sumber',r);self.assertFalse(r['nomor_jurnal_backfill'])
 def test_missing_number_fails_instead_of_fabricating_UUID_or_parent(self):
  with self.assertRaises(ValueError):n.enrich(Read([]),[uuid4()],{})
 def test_flag_off_never_queries_new_schema(self):
  c=Read([])
  with patch.dict(os.environ,LAJUR_NOMOR_JURNAL_ENABLED='0'):self.assertEqual(n.enrich(c,[uuid4()],{}),{});self.assertEqual(c.calls,[])
 def test_history_uses_one_unique_nonnull_batch(self):
  j=uuid4();c=Read([(j,'LJ-TFJ-2026-000001','TFJ','catat',None,False)]);self.assertEqual(n.labels(c,[j,None,j]),{j:'LJ-TFJ-2026-000001'});self.assertEqual(c.calls[0][1],([j],))
 def test_general_manual_reversal_retains_source_status(self):
  j=uuid4();row=(j,j,'JU-2026-1','R',date(2026,12,4),[dict(akun='A',debit=100,kredit=0),dict(akun='B',debit=0,kredit=100)],'balik','canonical',datetime.now(timezone.utc));c=Read([row])
  with patch('app.sumber_nomor_jurnal.resolve',return_value={j:dict(nomor='JU-2026-1',aksi='buat',nomor_jurnal='LJ-JU-2026-000002')}):r=d.general_listing(c)[0]
  self.assertEqual(r['aksi'],'balik');self.assertEqual(r['nomor_jurnal'],'LJ-JU-2026-000002')
 def test_general_four_columns_show_both_source_and_journal(self):
  j=uuid4();row=dict(id=j,akar_id=j,nomor='FJ-2026-1',nomor_jurnal='LJ-FJ-2026-000001',referensi='<b>Ref</b>',tanggal=date(2026,12,4),baris=[dict(akun='A',debit=100,kredit=0),dict(akun='B',debit=0,kredit=100)],aksi='buat',jenis='canonical');html=v.listing([row],1,general=True)
  self.assertIn('FJ-2026-1',html);self.assertIn('Jurnal LJ-FJ-2026-000001',html);self.assertIn('&lt;b&gt;',html);self.assertNotIn('Tambah Jurnal Manual',html);self.assertEqual(v.LIST_HEAD.count('<th '),4)
 def test_installer_is_pinned_and_has_no_unbound_placeholders(self):
  rendered=migration.migration();self.assertNotIn('%s',rendered);self.assertIn('SET LOCAL ROLE postgres;',rendered);self.assertIn('ORDER BY perusahaan_id,tanggal,diposting_pada,id',rendered);self.assertIn('LAJUR_MIGRATION_0037_NOMOR_JURNAL_OK',rendered)
  from app import nomor_jurnal_gate as gate
  self.assertEqual(gate.MIGRATION_SHA,hashlib.sha256((ROOT/'migrations/0037_nomor_jurnal.sql').read_bytes()).hexdigest())
 def test_recognition_is_a_posting_not_a_reversal_in_fallback_reader(self):
  journal=uuid4()
  class C:
   def execute(self,*args):return self
   def fetchall(self):return [(journal,'LJ-ABDM-2026-000001','ABDM','pengakuan',uuid4(),False)]
  with patch.dict(os.environ,LAJUR_NOMOR_JURNAL_ENABLED='1'):
   row=n.enrich(C(),[journal],{})[journal]
  self.assertEqual(row['aksi'],'buat');self.assertEqual(row['label_sumber_jurnal'],'Pengakuan Biaya Dibayar di Muka')
 def test_historical_generator_still_extracts_original_partial_SQL(self):
  old=_check('dokumen_biaya_parsial_gate.py');self.assertIn("strpos(prosrc,'lajur.kunci_request_biaya')",old);self.assertIn("to_regprocedure('lajur.posting_draf(uuid,integer,date,uuid)')",old);self.assertNotIn('_posting_draf_inti16_37',old)
if __name__=='__main__':unittest.main()
