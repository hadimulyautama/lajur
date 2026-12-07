"""Independent adapters: scheduled version resolution and real canonical rounding."""
import sys,unittest
from pathlib import Path
from copy import deepcopy
from datetime import date
from decimal import Decimal
from uuid import UUID
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import biaya_berulang59_preview as p,biaya_berulang58_web as w
from app import dokumen_biaya_preview as ordinary
ROOT='10000000-0000-0000-0000-000000000001'
VERSION='20000000-0000-0000-0000-000000000001'
RECEIVER='30000000-0000-0000-0000-000000000001'
class Cursor:
 def __init__(self,rows):self.rows=rows
 def fetchall(self):return self.rows
 def fetchone(self):return self.rows[0]
class Connection:
 def __init__(self,record=None):self.record=record;self.calls=[]
 def execute(self,q,args=None):
  self.calls.append((q,args))
  if q==p.VERSION_SQL:return Cursor(self.record if self.record is not None else[(UUID(ROOT),True,'beli','PPN','Pajak sintetis',UUID(VERSION),date(2027,1,1),None,'umum','terutang',Decimal('11'))])
  if 'SELECT id,nama,tipe' in q:return Cursor([(UUID(RECEIVER),'Pemasok sintetis',['pemasok'],'2100')])
  if 'SELECT r.kode,r.nama,r.kategori' in q:return Cursor([('5600','Beban','beban','debit',False),('2100','Utang','liabilitas','kredit',False),('1150','PPN Masukan','aset','debit',False)])
  if 'SELECT v.id,p.kode' in q:return Cursor([(UUID(VERSION),'PPN','Pajak sintetis',date(2027,1,1),None,Decimal('11'),'1150')])
  if 'periode_jurnal_manual35' in q:return Cursor([(True,)])
  raise AssertionError(q)
def values():
 v=w.initial();v.update(mulai='2027-01-31',referensi='Sewa bulanan')
 v['items'][0].update(penerima=RECEIVER,uraian='Sewa sintetis',akun_beban='5600',jumlah='100000',tempo_hari='7',mode_pajak='belum_termasuk',pajak_id=ROOT,kredit_ppn='masukan')
 return v
class Preview(unittest.TestCase):
 def test_invalid_id_error_can_render_choices_without_second_exception(self):
  from unittest.mock import Mock
  v=values();v['items'][0]['pajak_id']='invalid-id';before=deepcopy(v)
  conn=Mock();conn.execute.return_value.fetchall.return_value=[]
  self.assertEqual(p.choices(conn,v),[]);self.assertEqual(v,before)
  self.assertEqual(conn.execute.call_args.args[1],([],))
 def test_scheduled_day_root_to_version_no_input_mutation(self):
  raw=w.form.normalize(values());before=deepcopy(raw);conn=Connection()
  rows,labels=p.isian(conn,raw,date(2027,1,31))
  self.assertEqual(raw,before);self.assertEqual(conn.calls[0][1],([UUID(ROOT)],date(2027,1,31)))
  self.assertNotIn('pajak_id',rows[0]);self.assertNotIn('tempo_hari',rows[0]);self.assertEqual(rows[0]['versi_pajak'],VERSION)
  self.assertEqual(rows[0]['jatuh_tempo'],'2027-02-07');self.assertEqual(rows[0]['kredit_ppn'],'masukan');self.assertIn('11%',labels[VERSION])
 def test_no_tax_has_no_catalogue_query_and_legacy_shape(self):
  v=values();v['items'][0].update(mode_pajak='tanpa_pajak',pajak_id='',kredit_ppn='')
  raw=w.form.normalize(v);conn=Connection();rows,labels=p.isian(conn,raw,date(2027,1,31))
  self.assertEqual(conn.calls,[]);self.assertEqual(labels,{})
  self.assertEqual(rows[0]['versi_pajak'],'');self.assertEqual(rows[0]['kredit_ppn'],'');self.assertNotIn('kontrak',raw)
 def test_latest_unsupported_and_gap_never_fall_back(self):
  base=[UUID(ROOT),True,'beli','PPN','Pajak sintetis',UUID(VERSION),date(2027,1,1),None,'umum','terutang',Decimal('11')]
  for field,value in((1,False),(2,'jual'),(5,None),(7,date(2027,1,30)),(8,'nilai_lain'),(9,'dibebaskan')):
   record=base.copy();record[field]=value
   with self.subTest(field=field),self.assertRaises(p.DokumenTidakValid):p.isian(Connection([tuple(record)]),w.form.normalize(values()),date(2027,1,31))
 def test_missing_or_ambiguous_scoped_master_rejected(self):
  for records in([],[(UUID(ROOT),True,'beli','X','Y',UUID(VERSION),date(2027,1,1),None,'umum','nol',Decimal('0'))]*2):
   with self.assertRaises(p.DokumenTidakValid):p.isian(Connection(records),w.form.normalize(values()),date(2027,1,31))
 def test_real_preview_uses_canonical_amounts_and_dates(self):
  v=values();conn=Connection()
  with patch.object(w.biaya_terutang,'hari_ini',return_value=date(2026,12,7)),patch.object(w,'tax_available',return_value=True),patch.object(ordinary,'hitung',wraps=ordinary.hitung)as canonical:
   raw,html=w.calculate(conn,v)
  self.assertEqual(raw['kontrak'],59);self.assertEqual(canonical.call_args.args[1]['tanggal'],'2027-01-31')
  self.assertIn('111.000',html);self.assertIn('11.000',html);self.assertIn('Utang pada 31-01-2027',html);self.assertIn('snapshot',html)
 def test_disabled_tax_preserves_intent_and_never_resolves(self):
  v=values();before=deepcopy(v);conn=Connection()
  with patch.object(w.biaya_terutang,'hari_ini',return_value=date(2026,12,7)),patch.object(w,'tax_available',return_value=False):
   with self.assertRaises(p.DokumenTidakValid):w.calculate(conn,v)
  self.assertEqual(v,before);self.assertEqual(conn.calls,[])
 def test_inclusive_non_credit_rounding_is_canonical(self):
  v=values();v['items'][0].update(mode_pajak='termasuk',kredit_ppn='beban',jumlah='111000')
  with patch.object(w.biaya_terutang,'hari_ini',return_value=date(2026,12,7)),patch.object(w,'tax_available',return_value=True):raw,html=w.calculate(Connection(),v)
  self.assertIn('111.000',html);self.assertIn('PPN menjadi biaya',html);self.assertIn('11.000',html)
if __name__=='__main__':unittest.main()
