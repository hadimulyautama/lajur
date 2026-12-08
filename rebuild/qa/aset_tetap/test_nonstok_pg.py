"""Real disposable PG18 first-stage journal contract tests, principal-only synthetic."""
import sys,unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4
import psycopg
from psycopg.types.json import Jsonb
sys.path.insert(0,str(Path(__file__).parent))
from nonstok_fixture import *

M=100_000_000  # exact minor units per Rp1 juta

class Nonstock(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scope=cluster();cls.connect=staticmethod(cls.scope.__enter__());cls.version=seed_nonstok(cls.connect)
    @classmethod
    def tearDownClass(cls):cls.scope.__exit__(None,None,None)
    def balance(self,ident,role=A):
        with self.connect(role)as c:return c.execute('SELECT lajur.saldo_nonstok_kandidat(%s)',(ident,)).fetchone()[0]
    def legs(self,event,role=A):
        with self.connect(role)as c:return c.execute('SELECT akun,debit,kredit FROM lajur.baris_jurnal WHERE jurnal_id=%s ORDER BY urutan',(event,)).fetchall()
    def post(self,ident,kind,**fields):return post_event(self.connect,ident,kind,event_data(kind,**fields))[0]
    def recognized(self):
        ident,asset=acquisition(self.connect,arrived=True);data=event_data('akui');event,key,fp=post_event(self.connect,ident,'akui',data)
        return ident,asset,event,data
    def test_01_full_chain_exact_oracle_no_cash_double(self):
        ident,asset=acquisition(self.connect)
        before=ledger_fingerprint(self.connect)
        with self.connect(A)as c:c.execute('SELECT lajur.simpan_aset_register(%s,1,%s,%s,%s)',(asset,uuid4(),'catat_tiba',Jsonb(dict(tanggal='2026-02-10'))))
        self.assertEqual(ledger_fingerprint(self.connect),before)
        dp=self.post(ident,'dp');self.assertEqual(self.legs(dp),[('1400',20*M,0),('1101',0,20*M)])
        seed_evidence(self.connect,ident)
        ak=self.post(ident,'akui');self.assertEqual(self.legs(ak),[('1500',100*M,0),('2100',0,100*M)])
        al=self.post(ident,'alokasi',dp_sumber=str(dp));self.assertEqual(self.legs(al),[('2100',20*M,0),('1400',0,20*M)])
        self.assertEqual(self.balance(ident)['utang'],80*M);self.assertEqual(self.balance(ident)['kas_keluar'],20*M)
        self.post(ident,'bayar');self.assertEqual(self.balance(ident)['utang'],50*M)
        self.post(ident,'bayar',jumlah=str(50*M),tanggal='2026-03-05')
        b=self.balance(ident);self.assertEqual((b['dp'],b['utang'],b['aset'],b['kas_keluar']),(0,0,100*M,100*M))
        oracle={r[0]:r[1]for r in browser_oracle(self.connect)}
        self.assertEqual(oracle[ident],b)
        with self.connect(A)as c:
            self.assertIsNone(c.execute('SELECT tanggal_mulai FROM lajur.aset_register WHERE id=%s',(asset,)).fetchone()[0])
            rows=c.execute('SELECT sum(debit),sum(kredit)FROM lajur.baris_jurnal WHERE jurnal_id IN(SELECT jurnal_id FROM lajur.event_nonstok_kandidat WHERE perolehan_id=%s)',(ident,)).fetchone()
            self.assertEqual(rows[0],rows[1])
            self.assertEqual(c.execute("SELECT count(*)FROM lajur.baris_jurnal WHERE jurnal_id IN(SELECT jurnal_id FROM lajur.event_nonstok_kandidat WHERE perolehan_id=%s)AND akun NOT IN('1101','1400','1500','2100')",(ident,)).fetchone(),(0,))
    def test_02_order_direct_receipt_and_preview_are_nonposting(self):
        before=ledger_fingerprint(self.connect);ident,asset=acquisition(self.connect,kind='langsung')
        self.assertEqual(ledger_fingerprint(self.connect),before)
        for _ in range(3):preview_event(self.connect,ident,'dp',event_data('dp'))
        self.assertEqual(ledger_fingerprint(self.connect),before)
        with self.connect(A)as c:self.assertEqual(c.execute('SELECT tanggal_pesanan FROM lajur.perolehan_nonstok_kandidat WHERE id=%s',(ident,)).fetchone(),(None,))
    def test_03_dp_before_arrival_allowed_but_recognition_held(self):
        ident,asset=acquisition(self.connect);self.post(ident,'dp')
        with self.assertRaises(psycopg.Error):preview_event(self.connect,ident,'akui',event_data('akui'))
        self.assertEqual((self.balance(ident)['aset'],self.balance(ident)['dp']),(0,20*M))
    def test_04_pre_receipt_invoice_and_bad_date_not_changed(self):
        ident,asset=acquisition(self.connect,arrived=True)
        for payload in (event_data('akui',tanggal_tagihan='2026-02-01'),event_data('akui',tanggal='2026-02-09'),event_data('akui',tanggal_tagihan='')):
            with self.assertRaises(psycopg.Error):preview_event(self.connect,ident,'akui',payload)
        self.assertEqual(self.balance(ident)['aset'],0)
    def test_05_unknown_tax_charges_are_held_never_exempt(self):
        ident,asset=acquisition(self.connect,arrived=True)
        for fields in ({'scope_pajak':''},{'scope_pajak':'belum_dipetakan'},{'scope_pajak':'bebas_ppn'},{'bunga':''},{'bunga':'1'},{'biaya':'unknown'}):
            with self.assertRaises(psycopg.Error):preview_event(self.connect,ident,'akui',event_data('akui',**fields))
        self.assertEqual(self.balance(ident)['aset'],0)
    def test_06_settlement_cannot_use_invoice_without_recognition(self):
        ident,asset=acquisition(self.connect,arrived=True);dp=self.post(ident,'dp')
        for kind,payload in [('bayar',event_data('bayar')),('alokasi',event_data('alokasi',dp_sumber=str(dp)))]:
            with self.assertRaises(psycopg.Error):preview_event(self.connect,ident,kind,payload)
    def test_07_retry_same_receipt_and_conflict(self):
        ident,asset=acquisition(self.connect);data=event_data('dp');event,key,fp=post_event(self.connect,ident,'dp',data)
        before=ledger_fingerprint(self.connect)
        self.assertEqual(post_event(self.connect,ident,'dp',data,event=event,key=key,fp=fp)[0],event)
        with self.assertRaises(psycopg.Error):post_event(self.connect,ident,'dp',data|dict(jumlah=str(M)),event=event,key=key,fp=fp)
        with self.assertRaises(psycopg.Error):post_event(self.connect,ident,'dp',data,event=uuid4())
        self.assertEqual(ledger_fingerprint(self.connect),before)
    def test_08_once_allocation_source_and_overpay(self):
        ident,asset,ak,_=self.recognized();dp=self.post(ident,'dp');self.post(ident,'alokasi',dp_sumber=str(dp))
        for kind,payload in [('alokasi',event_data('alokasi',dp_sumber=str(dp))),('bayar',event_data('bayar',jumlah=str(81*M)))]:
            with self.assertRaises(psycopg.Error):preview_event(self.connect,ident,kind,payload)
        self.assertEqual(self.balance(ident)['utang'],80*M)
    def test_09_two_concurrent_allocations_one_post(self):
        ident,asset,ak,_=self.recognized();dp=self.post(ident,'dp');calls=[]
        for _ in range(2):
            data=event_data('alokasi',dp_sumber=str(dp));ev,s,fp=preview_event(self.connect,ident,'alokasi',data);calls.append((data,ev,fp))
        def post(call):
            data,ev,fp=call
            try:post_event(self.connect,ident,'alokasi',data,event=ev,fp=fp);return 'posted'
            except psycopg.Error:return 'held'
        with ThreadPoolExecutor(max_workers=2)as pool:self.assertCountEqual(list(pool.map(post,calls)),['posted','held'])
        self.assertEqual((self.balance(ident)['dp'],self.balance(ident)['utang']),(0,80*M))
    def test_10_concurrent_allocate_and_payment_share_ap_lock(self):
        ident,asset,ak,_=self.recognized();dp=self.post(ident,'dp');calls=[]
        for kind,data in [('alokasi',event_data('alokasi',dp_sumber=str(dp))),('bayar',event_data('bayar',jumlah=str(90*M)))]:
            ev,s,fp=preview_event(self.connect,ident,kind,data);calls.append((kind,data,ev,fp))
        def post(call):
            kind,data,ev,fp=call
            try:post_event(self.connect,ident,kind,data,event=ev,fp=fp);return 'posted'
            except psycopg.Error:return 'held'
        with ThreadPoolExecutor(max_workers=2)as pool:self.assertCountEqual(list(pool.map(post,calls)),['posted','held'])
        self.assertIn(self.balance(ident)['utang'],(10*M,80*M))
    def test_11_snapshot_changes_require_repreview(self):
        ident,asset,ak,_=self.recognized();data=event_data('bayar');ev,s,fp=preview_event(self.connect,ident,'bayar',data)
        self.post(ident,'bayar',jumlah=str(M))
        with self.assertRaises(psycopg.Error):post_event(self.connect,ident,'bayar',data,event=ev,fp=fp)
        self.assertEqual(self.balance(ident)['utang'],99*M)
    def test_12_reversal_dependency_chain_and_original_journals_retained(self):
        ident,asset,ak,invoice=self.recognized();dp=self.post(ident,'dp');al=self.post(ident,'alokasi',dp_sumber=str(dp));pay=self.post(ident,'bayar')
        for src in (ak,dp):
            with self.assertRaises(psycopg.Error):preview_event(self.connect,ident,'balik',event_data('balik'),source=src)
        invpay=post_event(self.connect,ident,'balik',event_data('balik'),source=pay)[0]
        self.assertEqual(self.legs(invpay),[('2100',0,30*M),('1101',30*M,0)])
        inval=post_event(self.connect,ident,'balik',event_data('balik'),source=al)[0]
        self.assertEqual(self.legs(inval),[('2100',0,20*M),('1400',20*M,0)])
        post_event(self.connect,ident,'balik',event_data('balik'),source=ak)
        post_event(self.connect,ident,'balik',event_data('balik'),source=dp)
        self.assertEqual(tuple(self.balance(ident)[x]for x in ('dp','utang','aset','kas_keluar')),(0,0,0,0))
        post_event(self.connect,ident,'akui',invoice|dict(jumlah=str(110*M),bukti='CORRECT-'+str(uuid4())))
        self.assertEqual((self.balance(ident)['aset'],self.balance(ident)['utang']),(110*M,110*M))
        self.assertEqual(self.legs(ak),[('1500',100*M,0),('2100',0,100*M)])
        with self.assertRaises(psycopg.Error):preview_event(self.connect,ident,'balik',event_data('balik'),source=pay)
    def test_13_dp_source_cannot_reverse_used_dp_when_another_is_free(self):
        ident,asset,ak,_=self.recognized();dp1=self.post(ident,'dp');self.post(ident,'dp');self.post(ident,'alokasi',dp_sumber=str(dp1))
        self.assertEqual(self.balance(ident)['dp'],20*M)
        with self.assertRaises(psycopg.Error):preview_event(self.connect,ident,'balik',event_data('balik'),source=dp1)
    def test_14_closed_period_blocks_new_and_reversal_but_retry_reads(self):
        ident,asset=acquisition(self.connect);data=event_data('dp');ev,key,fp=post_event(self.connect,ident,'dp',data)
        with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=false WHERE perusahaan_id=%s',(TA,))
        try:
            for kind,payload,src in [('dp',event_data('dp'),None),('balik',event_data('balik'),ev)]:
                with self.assertRaises(psycopg.Error):preview_event(self.connect,ident,kind,payload,source=src)
            self.assertEqual(post_event(self.connect,ident,'dp',data,event=ev,key=key,fp=fp)[0],ev)
        finally:
            with self.connect(autocommit=True)as c:c.execute('UPDATE lajur.periode SET terbuka=true WHERE perusahaan_id=%s',(TA,))
    def test_15_two_tenant_rls_and_foreign_source_denied(self):
        a,asset,ak,_=self.recognized();b,basset=acquisition(self.connect,role=B);dp=post_event(self.connect,b,'dp',event_data('dp'),role=B)[0]
        with self.assertRaises(psycopg.Error):preview_event(self.connect,b,'dp',event_data('dp'),role=A)
        with self.assertRaises(psycopg.Error):preview_event(self.connect,a,'alokasi',event_data('alokasi',dp_sumber=str(dp)))
        with self.connect(A)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.event_nonstok_kandidat WHERE perusahaan_id=%s',(TB,)).fetchone(),(0,))
    def test_16_sql_dml_and_audit_mutation_denied(self):
        with self.connect(A)as c:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):c.execute('DELETE FROM lajur.event_nonstok_kandidat')
        with self.connect(A)as c:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):c.execute("UPDATE lajur.perolehan_nonstok_kandidat SET nomor_tagihan='bad'")
    def test_17_wrong_accounts_currency_identity_and_extra_start_rejected(self):
        ident,asset=acquisition(self.connect,arrived=True)
        for payload in (event_data('dp',akun_kas='1500'),event_data('akui')|dict(tanggal_mulai='2026-02-10'),event_data('akui')|dict(jadwal_fiskal='ikut_buku')):
            with self.assertRaises(psycopg.Error):preview_event(self.connect,ident,'akui'if 'nomor_tagihan'in payload else'dp',payload)
        with self.connect(A)as c:
            with self.assertRaises(psycopg.Error):c.execute('SELECT lajur.buat_perolehan_nonstok_kandidat(%s,%s,%s,%s,%s,%s,%s,%s)',(uuid4(),uuid4(),asset,SUPA,'langsung',None,'direct','USD'))
    def test_18_reading_register_never_posts_or_changes_start(self):
        ident,asset,ak,_=self.recognized();before=ledger_fingerprint(self.connect)
        for _ in range(3):
            with self.connect(A)as c:
                self.assertIsNone(c.execute('SELECT tanggal_mulai FROM lajur.aset_register WHERE id=%s',(asset,)).fetchone()[0]);domain.detail(c,ident)
        self.assertEqual(ledger_fingerprint(self.connect),before)

    def test_19_old_repeatable_snapshot_cannot_overpay_and_receipt_can_replay(self):
        ident,asset,ak,_=self.recognized();data=event_data('bayar');event,key=uuid4(),uuid4()
        with self.connect(A)as old:
            old.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ')
            snap,fp=old.execute("SELECT s,encode(sha256(convert_to(s::text,'UTF8')),'hex')FROM(SELECT lajur.snapshot_nonstok_kandidat(%s,%s,%s,%s,%s)s)x",(ident,event,'bayar',Jsonb(data),None)).fetchone()
            self.assertEqual(snap['saldo']['utang'],100*M)
            self.post(ident,'bayar',jumlah=str(80*M))
            with self.assertRaisesRegex(psycopg.Error,'READ COMMITTED'):
                old.execute('SELECT lajur.simpan_nonstok_kandidat(%s,%s,%s,%s,%s,%s,%s)',(ident,event,key,'bayar',Jsonb(data),None,fp))
        self.assertEqual(self.balance(ident)['utang'],20*M)
        dpdata=event_data('dp');dp,request,dp_fp=post_event(self.connect,ident,'dp',dpdata)
        for isolation in ('REPEATABLE READ','SERIALIZABLE'):
            with self.connect(A)as c:
                c.execute('SET TRANSACTION ISOLATION LEVEL '+isolation)
                self.assertEqual(c.execute('SELECT lajur.simpan_nonstok_kandidat(%s,%s,%s,%s,%s,%s,%s)',(ident,dp,request,'dp',Jsonb(dpdata),None,dp_fp)).fetchone()[0],dp)
            with self.connect(A)as c:
                c.execute('SET TRANSACTION ISOLATION LEVEL '+isolation)
                with self.assertRaisesRegex(psycopg.Error,'READ COMMITTED'):
                    c.execute('SELECT lajur.simpan_nonstok_kandidat(%s,%s,%s,%s,%s,%s,%s)',(ident,uuid4(),uuid4(),'dp',Jsonb(event_data('dp')),None,dp_fp))

    def test_20_two_concurrent_identical_dp_requests_one_cash_journal(self):
        ident,asset=acquisition(self.connect);data=event_data('dp');event,snap,fp=preview_event(self.connect,ident,'dp',data);key=uuid4()
        def same(_):return post_event(self.connect,ident,'dp',data,event=event,key=key,fp=fp)[0]
        with ThreadPoolExecutor(max_workers=2)as pool:self.assertEqual(list(pool.map(same,range(2))),[event,event])
        self.assertEqual(self.balance(ident)['kas_keluar'],20*M)
        self.assertEqual(self.legs(event),[('1400',20*M,0),('1101',0,20*M)])

if __name__=='__main__':unittest.main(verbosity=2)
