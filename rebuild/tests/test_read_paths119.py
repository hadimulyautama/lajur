"""New read batching parity and rollback-only cache boundaries. No DB or clock."""
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch
from uuid import UUID,uuid4
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from psycopg.pq import TransactionStatus
from app import aset_susut_posting as posting,aset_susut_koreksi as reversal,penjualan47_preview as preview
from app.health_catalogue import HealthCatalogue,_key

class Cursor:
 def __init__(self,rows):self.rows=rows
 def fetchall(self):return self.rows
 def fetchone(self):return self.rows[0]if self.rows else None
 def __iter__(self):return iter(self.rows)

def fixtures(n):
 company,actor,asset=map(str,(uuid4(),uuid4(),uuid4()))
 entries=[];headers={};lines={};corrections=[]
 for i in range(n):
  ident,key,review=map(str,(uuid4(),uuid4(),uuid4()));year=2000+i//12;month=1+i%12;day=f'{year:04}-{month:02}-20'
  e=dict(id=ident,jurnal_id=ident,perusahaan_id=company,pengguna_id=actor,permintaan_id=key,tanggal=day,periode=day,review_id=review,waktu=day,jumlah=100,snapshot=dict(binding=dict(profil=dict(akun_beban='5200',akun_akumulasi='1590'))))
  j=dict(id=ident,perusahaan_id=company,tanggal=day,permintaan_id=key,diposting_oleh=actor,draf_id=ident,revisi_draf=1)
  number=dict(perusahaan_id=company,jurnal_id=ident,nomor=f'LJ-SUSUT-{year}-{i+1:06}',mesin='SUSUT',tahun=year,urutan=i+1,peristiwa_id=ident,kaki='catat',asal_jurnal=None)
  entries.append(e);headers[UUID(ident)]=(j,number);lines[UUID(ident)]=[('5200',100,0),('1590',0,100)]
 return asset,entries,headers,lines,corrections

class ProofDB:
 def __init__(self,entries,headers,lines,corrections=()):
  self.entries=entries;self.headers=headers;self.lines=lines;self.corrections=corrections;self.calls=[]
 def execute(self,q,p=None):
  self.calls.append((q,p))
  if q.startswith('SELECT j.id,to_jsonb(j)'):
   return Cursor([(i,*self.headers[i])for i in p[0]if i in self.headers])
  if q.startswith('SELECT to_jsonb(j)'):
   return Cursor([self.headers[p[0]]]if p[0]in self.headers else[])
  if q.startswith('SELECT jurnal_id,akun'):
   return Cursor([(i,*line)for i in sorted(p[0])for line in self.lines.get(i,[])])
  if q.startswith('SELECT akun,debit'):
   return Cursor(self.lines.get(p[0],[]))
  if q.startswith('SELECT to_jsonb(e)'):
   return Cursor([(e,)for e in self.entries])
  if q.startswith('SELECT to_jsonb(r)'):
   return Cursor([(e,)for e in self.corrections])
  if 'to_regclass'in q:return Cursor([(False,)])
  raise AssertionError(q[:120])

class BatchProofs(TestCase):
 def test_batch_equal_to_original_individual_proofs_at_many_sizes(self):
  for n in(0,1,12,120):
   asset,entries,headers,lines,_=fixtures(n);c=ProofDB(entries,headers,lines)
   ids=[UUID(e['id'])for e in entries];batched,legs=posting.journal_proofs(c,ids,True)
   self.assertEqual(len(c.calls),2 if n else 0)
   for ident in ids:
    self.assertEqual(batched[ident],posting._read_header_proof(c,ident,True))
    self.assertEqual(legs[ident],c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(ident,)).fetchall())
 def test_missing_and_out_of_scope_rows_are_not_invented(self):
  asset,entries,headers,lines,_=fixtures(1);ident=UUID(entries[0]['id']);foreign=uuid4()
  h,l=posting.journal_proofs(ProofDB(entries,headers,lines),[ident,foreign],True)
  self.assertNotIn(foreign,h);self.assertNotIn(foreign,l);self.assertEqual(h[ident],headers[ident])
 def test_empty_batch_has_no_reads_and_duplicate_requested_id_is_one_read(self):
  c=ProofDB([],{},{});self.assertEqual(posting.journal_proofs(c,[],True),({},{}));self.assertEqual(c.calls,[])
  asset,entries,headers,lines,_=fixtures(1);ident=UUID(entries[0]['id']);c=ProofDB(entries,headers,lines)
  h,l=posting.journal_proofs(c,[ident,ident],True);self.assertEqual(len(c.calls),2);self.assertEqual(len(h),1);self.assertEqual(l[ident],lines[ident])
 def test_duplicate_header_proof_is_rejected(self):
  class Duplicate(ProofDB):
   def execute(self,q,p=None):
    cursor=super().execute(q,p)
    if q.startswith('SELECT j.id'):cursor.rows*=2
    return cursor
  asset,entries,headers,lines,_=fixtures(1)
  with self.assertRaises(posting.Invalid):posting.journal_proofs(Duplicate(entries,headers,lines),[entries[0]['id']],True)
 def reconcile(self,n,*,bad_header=False,bad_leg=False):
  asset,entries,headers,lines,_=fixtures(n)
  if bad_header:headers.pop(UUID(entries[-1]['id']))
  if bad_leg:lines[UUID(entries[-1]['id'])][0]=('5200',99,0)
  c=ProofDB(entries,headers,lines)
  state=dict(plan=dict(basis=50000))
  estimate=dict(baris=[dict(periode=e['periode'][:7],jumlah=100)for e in entries])
  from app import aset_register
  with patch.object(posting.book,'facts',return_value=state),patch.object(posting.book,'preview',return_value=estimate),patch.object(posting.release62,'formal',return_value=True),patch.object(aset_register,'_return_projection_available',return_value=False):
   result=posting.reconciliation(c,UUID(asset))
  return result,c
 def test_reconciliation_exact_legs_and_book_value_preserved_at120_periods(self):
  result,c=self.reconcile(120)
  self.assertTrue(result['clean']);self.assertEqual(result['gl_total'],12000);self.assertEqual(result['nilai_buku_aktual'],38000)
  self.assertEqual(len(result['journals']),120);self.assertEqual(len(c.calls),4)
 def test_bad_proof_keeps_balance_held(self):
  for options in(dict(bad_header=True),dict(bad_leg=True)):
   result,c=self.reconcile(12,**options)
   self.assertFalse(result['clean']);self.assertIsNone(result['gl_total']);self.assertIsNone(result['nilai_buku_aktual'])
 def test_reversals_batch_retains_original_date_source_and_net_balance(self):
  asset,entries,headers,lines,_=fixtures(12);corrections=[]
  for i,e in enumerate(entries[:3]):
   r=deepcopy(e);ident=str(uuid4());r.update(id=ident,jurnal_id=ident,aset_id=asset,asal_id=e['id'],snapshot=dict(entry=deepcopy(e)))
   header=deepcopy(headers[UUID(e['id'])][0]);header.update(id=ident,draf_id=ident,permintaan_id=r['permintaan_id'])
   number=deepcopy(headers[UUID(e['id'])][1]);number.update(jurnal_id=ident,peristiwa_id=ident,kaki='balik',asal_jurnal=e['jurnal_id'])
   headers[UUID(ident)]=(header,number);lines[UUID(ident)]=[('5200',0,100),('1590',100,0)];corrections.append(r)
  c=ProofDB(entries,headers,lines,corrections)
  result=dict(actual=dict(rows=entries,total=1200),clean=True,state=dict(plan=dict(basis=50000)))
  with patch.object(posting.release62,'formal',return_value=True):
   result=reversal.apply_reversals(c,UUID(asset),result)
  self.assertTrue(result['clean']);self.assertEqual(result['actual']['total'],900);self.assertEqual(result['nilai_buku_aktual'],49100);self.assertEqual(len(c.calls),3)
  self.assertEqual([r['tanggal']for r in result['corrections']],[e['tanggal']for e in entries[:3]])

class Raw:
 def __init__(self):
  self.info=SimpleNamespace(transaction_status=TransactionStatus.INTRANS);self.calls=[];self.fail=False
 def execute(self,q,p=None,**kwargs):
  self.calls.append(q)
  if self.fail:raise ValueError('synthetic query error')
  return Cursor([(True,)])
 @contextmanager
 def transaction(self):yield 'savepoint'

class PreviewReads(TestCase):
 def wrapped(self):
  c=Raw();wrapped=preview._Preview(c)
  wrapped._catalogue=HealthCatalogue(c,[('SELECT synthetic_metadata119',None,True)])
  return c,wrapped
 def test_same_bound_metadata_once_never_caches_business_read(self):
  c,w=self.wrapped()
  for _ in range(2):self.assertEqual(w.execute('SELECT synthetic_metadata119').fetchone(),(True,))
  self.assertEqual(len(c.calls),1)
  w.execute('SELECT business_value');w.execute('SELECT business_value')
  self.assertEqual(len(c.calls),3);self.assertEqual(w._catalogue.rows,{})
  w.execute('SELECT synthetic_metadata119');self.assertEqual(len(c.calls),4)
 def test_savepoint_boundary_clears_metadata_and_preserves_context_value(self):
  c,w=self.wrapped();w.execute('SELECT synthetic_metadata119')
  with w.transaction()as value:
   self.assertEqual(value,'savepoint');self.assertEqual(w._catalogue.rows,{})
   w.execute('SELECT synthetic_metadata119')
  self.assertEqual(w._catalogue.rows,{})
 def test_transaction_or_session_escape_disables_reuse(self):
  for sql in('COMMIT','SET ROLE example',"SELECT set_config('role','example',true)"):
   c,w=self.wrapped();w.execute('SELECT synthetic_metadata119');w.execute(sql)
   self.assertFalse(w._reusable);w.execute('SELECT synthetic_metadata119');w.execute('SELECT synthetic_metadata119')
   self.assertEqual(len(c.calls),4)
 def test_lost_transaction_never_reenables_cached_verdict(self):
  c,w=self.wrapped();w.execute('SELECT synthetic_metadata119')
  c.info.transaction_status=TransactionStatus.IDLE;w.execute('SELECT synthetic_metadata119')
  c.info.transaction_status=TransactionStatus.INTRANS;w.execute('SELECT synthetic_metadata119')
  self.assertFalse(w._reusable);self.assertEqual(len(c.calls),3)
 def test_error_clears_results_without_committing(self):
  c,w=self.wrapped();w.execute('SELECT synthetic_metadata119');c.fail=True
  with self.assertRaises(ValueError):w.execute('SELECT business_value')
  self.assertEqual(w._catalogue.rows,{})

if __name__=='__main__':main()
