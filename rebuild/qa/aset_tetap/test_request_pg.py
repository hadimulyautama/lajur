"""Candidate-wide request collision and atomicity tests; isolated PG only."""
import sys,unittest,hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from queue import Queue
import time
sys.path.insert(0,str(Path(__file__).parent))
from penerimaan_fixture import *

class Requests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.scope=cluster();cls.connect=staticmethod(cls.scope.__enter__());seed_penawaran(cls.connect)
 @classmethod
 def tearDownClass(cls):cls.scope.__exit__(None,None,None)
 def operation(self,kind,role=A):
  if kind=='register':
   asset=uuid4();data=dict(nomor='AST-'+asset.hex,nama='Request Fixture',kategori='Mesin',catatan='synthetic',mode='dengan')
   def write(key):
    with self.connect(role)as c:return c.execute('SELECT lajur.simpan_aset_register(%s,0,%s,%s,%s)',(asset,key,'tambah',Jsonb(data))).fetchone()[0]
   return write
  if kind=='penawaran':
   q,event=uuid4(),uuid4();data=quote_data(self.connect,role)
   return lambda key:quote_store(self.connect,q,'tambah',data,role=role,event=event,key=key)[0]
  if kind=='perolehan':
   asset=asset_only(self.connect,role);order=uuid4();supplier=SUPA if role==A else SUPB
   def write(key):
    with self.connect(role)as c:return c.execute('SELECT lajur.buat_perolehan_nonstok_kandidat(%s,%s,%s,%s,%s,%s,%s,%s)',(order,key,asset,supplier,'langsung',None,'DIRECT-'+str(order),'IDR')).fetchone()[0]
   return write
  if kind=='penerimaan':
   order,_=acquisition(self.connect,role=role);ident,event=uuid4(),uuid4();data=document_data(ident)
   return lambda key:evidence_action(self.connect,order,ident,'catat',data,role=role,event=event,key=key)[0]
  order,_=acquisition(self.connect,role=role);data=event_data('dp');event,s,fp=preview_event(self.connect,order,'dp',data,role)
  return lambda key:post_event(self.connect,order,'dp',data,role=role,event=event,fp=fp,key=key)[0]
 def count(self,key,role=A):
  with self.connect(role)as c:return c.execute('SELECT count(*)FROM lajur.request_aset_kandidat WHERE permintaan_id=%s',(key,)).fetchone()[0]
 def approved(self):
  q=uuid4();quote_store(self.connect,q,'tambah',quote_data(self.connect));quote_store(self.connect,q,'setujui',dict(alasan='Synthetic approval'),1)
  return q
 def test_01_all_ordered_route_collisions_rejected_no_side_effect(self):
  routes=('register','penawaran','perolehan','nonstok','penerimaan')
  for first in routes:
   for second in routes:
    with self.subTest(first=first,second=second):
     a,b=self.operation(first),self.operation(second);key=uuid4();a(key);before=ledger_fingerprint(self.connect)
     with self.assertRaises(psycopg.Error):b(key)
     self.assertEqual(self.count(key),1);self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_02_exact_retry_all_routes_returns_original_receipt(self):
  for route in ('register','penawaran','perolehan','nonstok','penerimaan'):
   op=self.operation(route);key=uuid4();result=op(key);before=ledger_fingerprint(self.connect)
   self.assertEqual(op(key),result);self.assertEqual(self.count(key),1);self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_03_concurrent_mixed_routes_one_claim_one_result(self):
  for pair in (('penawaran','nonstok'),('perolehan','register'),('nonstok','perolehan')):
   ops=[self.operation(x)for x in pair];key=uuid4();barrier=Barrier(2)
   def run(op):
    barrier.wait()
    try:op(key);return 'saved'
    except psycopg.Error:return 'held'
   with ThreadPoolExecutor(max_workers=2)as pool:self.assertCountEqual(list(pool.map(run,ops)),['saved','held'])
   self.assertEqual(self.count(key),1)
 def test_04_concurrent_identical_financial_request_single_cash_journal(self):
  op=self.operation('nonstok');key=uuid4();barrier=Barrier(2)
  def run(_):barrier.wait();return op(key)
  with ThreadPoolExecutor(max_workers=2)as pool:values=list(pool.map(run,range(2)))
  self.assertEqual(values[0],values[1]);self.assertEqual(self.count(key),1)
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.jurnal WHERE id=%s',(values[0],)).fetchone(),(1,))
 def test_05_quote_conversion_root_child_retry_and_alias_held(self):
  q=self.approved();order,event,key=uuid4(),uuid4(),uuid4();data=dict(perolehan=str(order),tanggal='2026-01-10',referensi='PO-'+str(order),alasan='Convert synthetic')
  quote_store(self.connect,q,'pesan',data,2,event=event,key=key)
  child=UUID(hashlib.md5(('aset-order/'+str(key)+'/'+str(q)).encode()).hexdigest())
  self.assertEqual((self.count(key),self.count(child)),(1,1));before=ledger_fingerprint(self.connect)
  self.assertEqual(quote_store(self.connect,q,'pesan',data,2,event=event,key=key)[0],event)
  for collision in (key,child):
   with self.assertRaises(psycopg.Error):post_event(self.connect,order,'dp',event_data('dp'),key=collision)
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT permintaan_id FROM lajur.event_nonstok_kandidat WHERE id=%s',(order,)).fetchone(),(child,))
  self.assertEqual(ledger_fingerprint(self.connect),before)
 def test_06_preclaimed_child_rolls_back_parent_order_and_claim(self):
  q=self.approved();key=uuid4();child=UUID(hashlib.md5(('aset-order/'+str(key)+'/'+str(q)).encode()).hexdigest());self.operation('register')(child)
  order=uuid4()
  with self.assertRaises(psycopg.Error):quote_store(self.connect,q,'pesan',dict(perolehan=str(order),tanggal='2026-01-10',referensi='PO-held',alasan='child collision'),2,key=key)
  self.assertEqual(self.count(key),0)
  with self.connect(A)as c:self.assertEqual(quote.get(c,q)['status'],'disetujui');self.assertEqual(c.execute('SELECT count(*)FROM lajur.perolehan_nonstok_kandidat WHERE id=%s',(order,)).fetchone(),(0,))
 def test_07_same_key_two_companies_independent_and_rls(self):
  key=uuid4();self.operation('penawaran',A)(key);self.operation('nonstok',B)(key)
  self.assertEqual((self.count(key,A),self.count(key,B)),(1,1))
  with self.connect(A)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.request_aset_kandidat WHERE perusahaan_id=%s',(TB,)).fetchone(),(0,))
 def test_08_same_tenant_other_actor_cannot_replay(self):
  op=self.operation('nonstok');key=uuid4();op(key);actor=uuid4()
  with self.connect(autocommit=True)as c:
   c.execute("INSERT INTO lajur.pengguna(id,email,sandi_hash)VALUES(%s,%s,'synthetic')",(actor,str(actor)+'@example.test'))
   c.execute("INSERT INTO lajur.keanggotaan VALUES(%s,%s,'admin',true)",(actor,TA));c.execute('UPDATE lajur.prinsipal SET pengguna_id=%s WHERE role_name=%s',(actor,A))
  try:
   with self.assertRaises(psycopg.Error):op(key)
  finally:
   with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.prinsipal SET pengguna_id=%s WHERE role_name=%s',(UA,A))
 def test_09_failed_payload_rolls_back_claim(self):
  q=self.approved();key=uuid4()
  with self.assertRaises(psycopg.Error):quote_store(self.connect,q,'pesan',dict(perolehan=str(uuid4()),tanggal='2026-01-01',referensi='bad date',alasan='reject'),2,key=key)
  self.assertEqual(self.count(key),0)
 def test_10_request_table_and_internal_claim_not_writable_by_runtime(self):
  with self.connect(A)as c:
   with self.assertRaises(psycopg.errors.InsufficientPrivilege):c.execute('DELETE FROM lajur.request_aset_kandidat')
  with self.connect(A)as c:
   with self.assertRaises(psycopg.errors.InsufficientPrivilege):c.execute('SELECT lajur.klaim_request_aset_kandidat(%s,%s,%s,%s)',(uuid4(),'nonstok',Jsonb({}),uuid4()))
 def test_11_legacy_conversion_exact_receipts_replay_without_rewriting_audit(self):
  names=[('aset_nonstok.sql','buat_perolehan_nonstok_kandidat'),('aset_penawaran.sql','simpan_penawaran_aset_kandidat')]
  def function(text,name):
   start=text.index('CREATE FUNCTION lajur.'+name+'(');end=text.index('END $$;',start)+len('END $$;')
   return text[start:end].replace('CREATE FUNCTION','CREATE OR REPLACE FUNCTION',1)
  current={name:function((Path(__file__).parent/'candidate'/file).read_text(),name)for file,name in names}
  with self.connect(autocommit=True)as c:
   c.execute('SET ROLE '+OWNER)
   c.execute((Path(__file__).parent/'fixtures/legacy_a398_request_writers.sql').read_text())
  try:
   q=self.approved();order,event,key=uuid4(),uuid4(),uuid4();data=dict(perolehan=str(order),tanggal='2026-01-10',referensi='PO-legacy',alasan='Original legacy conversion')
   quote_store(self.connect,q,'pesan',data,2,event=event,key=key)
  finally:
   with self.connect(autocommit=True)as c:
    c.execute('SET ROLE '+OWNER)
    for body in current.values():c.execute(body)
  with self.connect(A)as c:
   payload=c.execute('SELECT payload FROM lajur.event_nonstok_kandidat WHERE id=%s',(order,)).fetchone()[0]
   audit_before=c.execute('SELECT to_jsonb(e)FROM lajur.audit_penawaran_aset_kandidat e WHERE penawaran_id=%s ORDER BY revisi',(q,)).fetchall()
  self.assertEqual(quote_store(self.connect,q,'pesan',data,2,event=event,key=key)[0],event)
  with self.connect(A)as c:
   self.assertEqual(c.execute('SELECT lajur.buat_perolehan_nonstok_kandidat(%s,%s,%s,%s,%s,%s,%s,%s)',(order,key,UUID(payload['aset']),UUID(payload['pemasok']),payload['jenis'],date.fromisoformat(payload['tanggal']),payload['referensi'],payload['mata_uang'])).fetchone()[0],order)
   self.assertEqual(c.execute('SELECT to_jsonb(e)FROM lajur.audit_penawaran_aset_kandidat e WHERE penawaran_id=%s ORDER BY revisi',(q,)).fetchall(),audit_before)
  self.assertEqual(self.count(key),0)
  with self.assertRaises(psycopg.Error):post_event(self.connect,order,'dp',event_data('dp'),key=key)

 def test_12_conversion_waiting_child_key_does_not_hold_quote_lock(self):
  q=self.approved();key,order,event=uuid4(),uuid4(),uuid4();child=UUID(hashlib.md5(('aset-order/'+str(key)+'/'+str(q)).encode()).hexdigest());pids=Queue()
  data=dict(perolehan=str(order),tanggal='2026-01-10',referensi='PO-no-deadlock',alasan='Synthetic conversion')
  def convert():
   with self.connect(A)as c:
    pids.put(c.execute('SELECT pg_backend_pid()').fetchone()[0])
    try:c.execute('SELECT lajur.simpan_penawaran_aset_kandidat(%s,%s,%s,%s,%s,%s)',(q,event,key,2,'pesan',Jsonb(data)));return 'saved'
    except psycopg.errors.DeadlockDetected:raise
    except psycopg.Error as exc:
     if exc.sqlstate!='P0003':raise
     return 'held'
  with ThreadPoolExecutor(max_workers=1)as pool:
   with self.connect(A)as b:
    b.execute("SELECT pg_advisory_xact_lock(hashtextextended('aset/request/'||%s::text||'/'||%s::text,0))",(TA,child))
    future=pool.submit(convert);pid=pids.get(timeout=3);deadline=time.monotonic()+3;waiting=False
    while time.monotonic()<deadline:
     with self.connect()as monitor:waiting=monitor.execute("SELECT EXISTS(SELECT FROM pg_locks WHERE pid=%s AND locktype='advisory'AND NOT granted)",(pid,)).fetchone()[0]
     if waiting:break
     time.sleep(.01)
    self.assertTrue(waiting,'conversion did not reach held child request lock')
    b.execute("SET LOCAL lock_timeout='1500ms'")
    b.execute('SELECT lajur.simpan_penawaran_aset_kandidat(%s,%s,%s,%s,%s,%s)',(q,uuid4(),child,2,'tutup',Jsonb(dict(alasan='Close using conversion child identity'))))
   self.assertEqual(future.result(timeout=3),'held')
  with self.connect(A)as c:self.assertEqual(quote.get(c,q)['status'],'ditutup');self.assertIsNone(quote.get(c,q)['perolehan'])
  self.assertEqual((self.count(key),self.count(child)),(0,1))

if __name__=='__main__':unittest.main(verbosity=2)
