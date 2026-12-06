"""Pure HTTP family guards: no database or claims of SQL historical-alias scope."""
from datetime import date
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from uuid import uuid4,uuid5
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import biaya_request_family as family
from app.dokumen_biaya_langsung import simpan_dan_posting

class Rows:
    def __init__(self,rows):self.rows=rows
    def fetchall(self):return self.rows
    def fetchone(self):return self.rows[0]if self.rows else None

class Connection:
    def __init__(self,company,*,footprint=False,known=False,execution=False,posting=False):
        self.autocommit=False;self.company=company;self.footprint=footprint;self.known=known
        self.execution=execution;self.posting=posting;self.calls=[]
        self.transaction=('read committed','off',True,True)
        self.saved_revision=1;self.journal=uuid4();self.save_error=None
    def execute(self,query,params=None):
        self.calls.append((query,params))
        if query==family.FRESH_SQL:return Rows([self.transaction])
        if query=='SELECT perusahaan_id FROM lajur.konteks()':return Rows([(self.company,)])
        if query.startswith('SELECT pg_advisory_xact_lock_shared('):return Rows([(None,)])
        if 'SELECT DISTINCT hashtext('in query:return Rows([(-8,),(2,),(11,)])
        if query=='SELECT pg_advisory_xact_lock(7146071,%s)':return Rows([(None,)])
        if query==family.recurring.FOOTPRINT:return Rows([(self.footprint,)])
        if 'EXISTS(SELECT FROM lajur.jadwal_biaya_berulang58'in query:
            return Rows([(self.known or self.execution if 'pelaksanaan_biaya_berulang58'in query else self.known,)])
        if 'EXISTS(SELECT FROM lajur.posting_dokumen_biaya'in query:return Rows([(self.posting,)])
        if query.startswith('SELECT lajur.simpan_draf_dokumen_biaya('):
            if self.save_error:raise self.save_error
            return Rows([(self.saved_revision,)])
        if query.startswith('SELECT lajur.posting_multibaris_biaya('):return Rows([(self.journal,)])
        if query=='SELECT lajur.simpan_biaya_berulang58(%s,%s,%s,%s,%s)':return Rows([(uuid4(),)])
        raise AssertionError('Unexpected SQL: '+query)

class FamilyTests(unittest.TestCase):
    def setUp(self):self.company=uuid4();self.key=uuid4();self.ident=uuid4()
    def conn(self,**kw):return Connection(self.company,**kw)
    def writers(self,conn):return[(q,p)for q,p in conn.calls if q.startswith('SELECT lajur.simpan_')or q.startswith('SELECT lajur.posting_')]
    def compose(self,conn,**kw):
        return simpan_dan_posting(conn,self.company,self.ident,0,self.key,dict(nomor='',referensi=kw.get('reference','before'),items=[dict(jumlah='10.00')]),date(2026,12,7))

    def test_old_schema_ordinary_unknown_preserves_tokens_and_canonical_writers(self):
        conn=self.conn()
        with patch.object(family.recurring,'ready',side_effect=AssertionError('Absent58 must not check ready')):
            self.assertEqual(self.compose(conn),conn.journal)
        calls=self.writers(conn);self.assertEqual(len(calls),2)
        self.assertEqual(calls[0][1][2],uuid5(self.key,'lajur/biaya/simpan'))
        self.assertEqual(calls[1][1],(self.ident,1,uuid5(self.key,'lajur/biaya/posting')))

    def test_all_three_family_keys_locked_in_sorted_sql_order_before_documents(self):
        conn=self.conn();self.compose(conn)
        hash_call=next((q,p)for q,p in conn.calls if 'SELECT DISTINCT hashtext('in q)
        self.assertIn('ORDER BY n',hash_call[0])
        self.assertEqual(hash_call[1],(self.company,[self.key,uuid5(self.key,'lajur/biaya/simpan'),uuid5(self.key,'lajur/biaya/posting')]))
        locks=[p for q,p in conn.calls if q=='SELECT pg_advisory_xact_lock(7146071,%s)']
        self.assertEqual(locks,[(-8,),(2,),(11,)])
        self.assertEqual(conn.calls[0][0],family.FRESH_SQL)
        self.assertEqual(conn.calls[1][0],'SELECT perusahaan_id FROM lajur.konteks()')
        lastlock=max(i for i,(q,p)in enumerate(conn.calls)if q=='SELECT pg_advisory_xact_lock(7146071,%s)')
        firstwriter=min(i for i,(q,p)in enumerate(conn.calls)if q.startswith('SELECT lajur.simpan_'))
        self.assertLess(lastlock,firstwriter)

    def test_autocommit_true_rejects_before_any_query_lock_or_write(self):
        conn=self.conn();conn.autocommit=True
        with self.assertRaises(family.RequestFamilyUnavailable):self.compose(conn)
        self.assertEqual(conn.calls,[])

    def test_unspecified_transaction_mode_rejects_before_any_query(self):
        conn=self.conn();del conn.autocommit
        with self.assertRaises(family.RequestFamilyUnavailable):family.guard_recurring(conn,self.company,self.key)
        self.assertEqual(conn.calls,[])

    def test_wrong_isolation_readonly_assigned_xid_or_existing_root_reject_before_lock(self):
        for transaction in [('repeatable read','off',True,True),('read committed','on',True,True),('read committed','off',False,True),('read committed','off',True,False)]:
            with self.subTest(transaction=transaction):
                conn=self.conn();conn.transaction=transaction
                with self.assertRaises(family.RequestFamilyUnavailable):self.compose(conn)
                self.assertEqual(conn.calls,[(family.FRESH_SQL,None)])

    def test_fresh_lock_query_covers_same_root_and_exclusive_barriers_as_sql58(self):
        for barrier in ('7146072','7146081','7146092','7146093','7146095','7146101'):
            self.assertIn(barrier,family.FRESH_SQL)
        self.assertIn("l.objsubid=1 AND l.mode='ExclusiveLock'",family.FRESH_SQL)
        self.assertNotIn('7146071',family.FRESH_SQL)

    def test_context_company_mismatch_rejects_before_any_lock(self):
        conn=Connection(uuid4())
        with self.assertRaises(family.RequestFamilyConflict):self.compose(conn)
        self.assertEqual(len(conn.calls),2)
        self.assertFalse(any('pg_advisory_xact_lock'in q for q,p in conn.calls))

    def test_ordinary_rejects_recurring_schedule_parent(self):
        conn=self.conn(footprint=True,known=True)
        with patch.object(family.recurring,'ready',return_value=True),self.assertRaises(family.RequestFamilyConflict):self.compose(conn)
        self.assertEqual(self.writers(conn),[])

    def test_ordinary_rejects_recurring_execution_parent(self):
        conn=self.conn(footprint=True,execution=True)
        with patch.object(family.recurring,'ready',return_value=True),self.assertRaises(family.RequestFamilyConflict):self.compose(conn)
        query,params=next((q,p)for q,p in conn.calls if 'pelaksanaan_biaya_berulang58'in q and q!=family.recurring.FOOTPRINT)
        self.assertEqual(params,(self.company,self.key,self.company,self.key))
        self.assertEqual(self.writers(conn),[])

    def test_present_but_unready_rejects_without_writes(self):
        conn=self.conn(footprint=True)
        with patch.object(family.recurring,'ready',return_value=False),self.assertRaises(family.RequestFamilyUnavailable):self.compose(conn)
        self.assertEqual(self.writers(conn),[])

    def test_unknown_footprint_is_not_treated_as_absent(self):
        conn=self.conn(footprint=None)
        with self.assertRaises(family.RequestFamilyUnavailable):self.compose(conn)
        self.assertEqual(self.writers(conn),[])

    def test_recurring_unknown_rejects_existing_ordinary_post_alias(self):
        conn=self.conn(footprint=True,posting=True)
        with patch.object(family.recurring,'ready',return_value=True),self.assertRaises(family.RequestFamilyConflict):family.guard_recurring(conn,self.company,self.key)
        query,params=next((q,p)for q,p in conn.calls if 'EXISTS(SELECT FROM lajur.posting_dokumen_biaya'in q)
        self.assertEqual(params,(self.company,uuid5(self.key,'lajur/biaya/posting')))
        self.assertEqual(self.writers(conn),[])

    def test_known_recurring_receipt_still_requires_rpc_even_if_legacy_collision_exists(self):
        conn=self.conn(footprint=True,known=True,posting=True)
        with patch.object(family.recurring,'ready',return_value=True):
            keys=family.guard_recurring(conn,self.company,self.key)
        self.assertEqual(keys,(uuid5(self.key,'lajur/biaya/simpan'),uuid5(self.key,'lajur/biaya/posting')))
        self.assertEqual(self.writers(conn),[])
        self.assertFalse(any('EXISTS(SELECT FROM lajur.posting_dokumen_biaya'in q for q,p in conn.calls))
        conn.execute('SELECT lajur.simpan_biaya_berulang58(%s,%s,%s,%s,%s)',(self.ident,0,self.key,'buat',{'payload':'still canonical'}))
        self.assertEqual(len(self.writers(conn)),1)

    def test_recurring_requires_installed_schema(self):
        conn=self.conn()
        with self.assertRaises(family.RequestFamilyUnavailable):family.guard_recurring(conn,self.company,self.key)
        self.assertFalse(any('jadwal_biaya_berulang58'in q and q!=family.recurring.FOOTPRINT for q,p in conn.calls))

    def test_ordinary_retry_always_calls_both_unchanged_writers(self):
        conn=self.conn()
        first=self.compose(conn);second=self.compose(conn)
        self.assertEqual(first,second)
        calls=self.writers(conn);self.assertEqual(len(calls),4)
        self.assertEqual(calls[0][1][:6],calls[2][1][:6]);self.assertEqual(calls[1],calls[3])

    def test_replay_tamper_is_forwarded_to_canonical_validation_not_returned_from_hint(self):
        conn=self.conn();self.compose(conn);conn.save_error=ValueError('canonical payload mismatch')
        with self.assertRaisesRegex(ValueError,'canonical payload mismatch'):self.compose(conn,reference='tampered')
        calls=self.writers(conn);self.assertEqual(len(calls),3);self.assertEqual(calls[-1][1][5],'tampered')
        self.assertEqual(calls[-1][1][2],uuid5(self.key,'lajur/biaya/simpan'))

    def test_no_private_audit_read_or_new_permission_or_transaction_write(self):
        source=Path(family.__file__).read_text()
        for forbidden in('audit_draf_dokumen_biaya','GRANT ','SET ROLE','INSERT INTO','UPDATE lajur.'):
            self.assertNotIn(forbidden,source)
        self.assertNotRegex(source,r'\bCOMMIT\b')
        self.assertIn('NOT a global SQL guarantee',source)

if __name__=='__main__':unittest.main()
