"""Targeted actual PostgreSQL/HTTP tests of the operational candidate only."""
import os,sys,unittest
from unittest.mock import patch
from contextlib import contextmanager
from queue import Queue
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4
from fastapi.testclient import TestClient
import psycopg
from psycopg.types.json import Jsonb
sys.path.insert(0,str(Path(__file__).parent))
from register_fixture import cluster,seed,environment,app,headers,form,ledger_fingerprint,A,B,VIEWER,UNBOUND,TA,TB,UA,CSRF
from app import web,aset_register_gate as gate

class Register(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cluster=cluster();cls.connect=staticmethod(cls.cluster.__enter__());cls.version=seed(cls.connect)
        cls.env=environment(cls.connect);cls.env.__enter__();cls.client=TestClient(app(),base_url='https://asset-fixture.up.railway.app');cls.before=ledger_fingerprint(cls.connect)
    @classmethod
    def tearDownClass(cls):
        try:
            assert ledger_fingerprint(cls.connect)==cls.before,'canonical historical ledger changed'
            cls.client.close();cls.env.__exit__(None,None,None)
        finally:cls.cluster.__exit__(None,None,None)
    def create(self,*,key='a',mode='dengan'):
        ident=uuid4();data=form(company=TA if key=='a' else TB,nomor='AST-'+ident.hex,mode=mode)
        r=self.client.post(f'/aset-tetap/{ident}/simpan/tambah',data=data,headers=headers(key),follow_redirects=False)
        self.assertEqual(r.status_code,303,r.text);return ident,data
    def write(self,ident,action,rev,**data):
        return self.client.post(f'/aset-tetap/{ident}/simpan/{action}',data=form(action,rev=rev,**data),headers=headers(),follow_redirects=False)
    def test_01_actual_entry_and_default_blank_start(self):
        r=self.client.get('/aset-tetap/baru',headers=headers());self.assertEqual(r.status_code,200)
        self.assertIn('Dengan Penyusutan',r.text);self.assertNotIn('name="tanggal_mulai"',r.text)
        ident,data=self.create();r=self.client.get('/aset-tetap/'+str(ident),headers=headers())
        self.assertEqual(r.status_code,200);self.assertIn('Belum Dimulai',r.text);self.assertIn('Belum ada entri penyusutan',r.text)
    def test_02_receipt_readiness_and_retry_never_start(self):
        ident,_=self.create();data=form('catat_tiba',rev=1)
        url=f'/aset-tetap/{ident}/simpan/catat_tiba'
        for _ in range(2):self.assertEqual(self.client.post(url,data=data,headers=headers(),follow_redirects=False).status_code,303)
        self.assertEqual(self.write(ident,'catat_siap',2,tanggal='15-02-2026').status_code,303)
        with self.connect(A) as c:
            row=c.execute('SELECT revisi,tanggal_tiba,tanggal_siap,tanggal_mulai FROM lajur.aset_register WHERE id=%s',(ident,)).fetchone()
            self.assertEqual(row[0],3);self.assertIsNone(row[3]);self.assertEqual(c.execute('SELECT count(*) FROM lajur.audit_aset_register WHERE aset_id=%s',(ident,)).fetchone()[0],3)
    def test_03_without_depreciation_after_arrival(self):
        ident,_=self.create(mode='tanpa');self.assertEqual(self.write(ident,'catat_tiba',1).status_code,303)
        r=self.client.get('/aset-tetap/'+str(ident),headers=headers());self.assertIn('Tanpa Penyusutan',r.text);self.assertIn('Belum ada entri',r.text)
    def test_04_unknown_depreciation_field_cannot_cross_http_or_sql(self):
        ident,data=self.create();data=form('catat_tiba',rev=1,tanggal_mulai='2026-02-10')
        self.assertEqual(self.client.post(f'/aset-tetap/{ident}/simpan/catat_tiba',data=data,headers=headers()).status_code,422)
        with self.connect(A) as c:
            with self.assertRaises(psycopg.errors.InvalidParameterValue):c.execute('SELECT lajur.simpan_aset_register(%s,1,%s,%s,%s)',(ident,uuid4(),'catat_tiba',Jsonb(dict(tanggal='2026-02-10',tanggal_mulai='2026-02-10'))))
    def test_05_stale_revisions_dates_and_unscheduled_background(self):
        ident,_=self.create();self.assertEqual(self.write(ident,'catat_siap',1).status_code,409)
        self.assertEqual(self.write(ident,'catat_tiba',1,tanggal='31-02-2026').status_code,422)
        self.assertEqual(self.write(ident,'catat_tiba',1,tanggal='01-01-9999').status_code,422)
        self.assertEqual(self.write(ident,'catat_tiba',1).status_code,303)
        self.assertEqual(self.write(ident,'catat_tiba',1).status_code,409)
        self.assertEqual(self.write(ident,'catat_siap',2,tanggal='09-02-2026').status_code,409)
        self.assertEqual(self.write(ident,'catat_tiba',2,tanggal='11-02-2026').status_code,409)
    def test_06_request_conflict_and_changed_actor(self):
        ident,data=self.create();url=f'/aset-tetap/{ident}/simpan/tambah'
        self.assertEqual(self.client.post(url,data=data,headers=headers(),follow_redirects=False).status_code,303)
        self.assertEqual(self.client.post(url,data=data|dict(nama='Different'),headers=headers()).status_code,409)
    def test_07_two_tenant_http_and_rls_isolation(self):
        ident,_=self.create(key='b');self.assertEqual(self.client.get('/aset-tetap/'+str(ident),headers=headers()).status_code,404)
        self.assertEqual(self.write(ident,'catat_tiba',1).status_code,404)
        with self.connect(A) as c:self.assertEqual(c.execute('SELECT count(*) FROM lajur.aset_register WHERE perusahaan_id=%s',(TB,)).fetchone(),(0,))
        with self.connect(UNBOUND) as c:self.assertEqual(c.execute('SELECT count(*) FROM lajur.aset_register').fetchone(),(0,))
    def test_08_no_direct_dml_or_audit_mutation(self):
        with self.connect(A) as c:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):c.execute("UPDATE lajur.aset_register SET nama='bad'")
        with self.connect(A) as c:
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):c.execute('DELETE FROM lajur.audit_aset_register')
    def test_09_csrf_changed_company_no_session_viewer_and_revocation(self):
        ident,_=self.create()
        self.assertEqual(self.client.post(f'/aset-tetap/{ident}/simpan/catat_tiba',data=form('catat_tiba',rev=1,csrf='bad'),headers=headers()).status_code,403)
        self.assertEqual(self.client.post(f'/aset-tetap/{ident}/simpan/catat_tiba',data=form('catat_tiba',company=TB,rev=1),headers=headers()).status_code,409)
        for key,code in [('v',403),('n',403)]:self.assertEqual(self.client.get('/aset-tetap',headers=headers(key)).status_code,code)
        self.assertEqual(self.client.get('/aset-tetap').status_code,401)
        with self.connect(autocommit=True) as c:c.execute('UPDATE lajur.keanggotaan SET aktif=false WHERE pengguna_id=%s',(UA,))
        try:self.assertEqual(self.client.get('/aset-tetap',headers=headers()).status_code,403)
        finally:
            with self.connect(autocommit=True) as c:c.execute('UPDATE lajur.keanggotaan SET aktif=true WHERE pengguna_id=%s',(UA,))
    def test_10_real_concurrent_duplicate_request_once(self):
        ident=uuid4();data=dict(nomor='AST-'+ident.hex,nama='Concurrent',kategori='',catatan='',mode='dengan');key=uuid4()
        def write(_):
            with self.connect(A) as c:return c.execute('SELECT lajur.simpan_aset_register(%s,0,%s,%s,%s)',(ident,key,'tambah',Jsonb(data))).fetchone()[0]
        with ThreadPoolExecutor(max_workers=2) as pool:self.assertEqual(list(pool.map(write,range(2))),[ident,ident])
        with self.connect(A) as c:self.assertEqual(c.execute('SELECT count(*) FROM lajur.audit_aset_register WHERE aset_id=%s',(ident,)).fetchone(),(1,))
    def test_11_pagination_full_total_and_filtered_set(self):
        for i in range(23):
            ident=uuid4();v=dict(nomor='P-'+ident.hex,nama=f'Pagination {i:02}',kategori='',catatan='',mode='dengan')
            with self.connect(A) as c:c.execute('SELECT lajur.simpan_aset_register(%s,0,%s,%s,%s)',(ident,uuid4(),'tambah',Jsonb(v)))
        for size in (10,20,50,100):
            r=self.client.get(f'/aset-tetap?q=Pagination&size={size}',headers=headers());self.assertEqual(r.status_code,200);self.assertIn('Total hasil: 23',r.text)
            self.assertEqual(r.text.count('<tr><td><a href="/aset-tetap/'),min(size,23))
        r=self.client.get('/aset-tetap?q=Pagination&size=20&page_no=2',headers=headers());self.assertEqual(r.text.count('<tr><td><a href="/aset-tetap/'),3)
        self.assertEqual(self.client.get('/aset-tetap?size=21',headers=headers()).status_code,422)
    def test_12_default_off_write_gate_and_retained_values(self):
        ident,data=self.create()
        with patch.dict(os.environ,{'LAJUR_ASET_REGISTER_ENABLED':'0'}):
            self.assertEqual(self.client.get('/aset-tetap',headers=headers()).status_code,404)
        with patch.dict(os.environ,{'LAJUR_ASET_REGISTER_WRITE_ENABLED':'0'}):
            r=self.write(ident,'catat_tiba',1)
            self.assertEqual(r.status_code,503);self.assertIn('10-02-2026',r.text)
        r=self.write(ident,'catat_tiba',0)
        self.assertEqual(r.status_code,409);self.assertIn('10-02-2026',r.text)
    def test_13_duplicate_field_and_xss(self):
        ident,data=self.create()
        r=self.client.post(f'/aset-tetap/{ident}/simpan/ubah_info',content='&'.join(k+'='+v for k,v in form('ubah_info',rev=1).items())+'&nama=duplicate',headers=headers()|{'Content-Type':'application/x-www-form-urlencoded'})
        self.assertEqual(r.status_code,422)
        data=form('ubah_info',rev=1,nomor='X-'+ident.hex,nama='<script>alert(1)</script>')
        r=self.client.post(f'/aset-tetap/{ident}/simpan/ubah_info',data=data,headers=headers(),follow_redirects=False);self.assertEqual(r.status_code,303)
        r=self.client.get('/aset-tetap/'+str(ident),headers=headers());self.assertEqual(r.text.count('<h1>'),1);self.assertNotIn('<script>alert(1)</script>',r.text);self.assertIn('&lt;script&gt;',r.text)
    def test_14_uncertain_commit_recovers_same_request_without_duplicate(self):
        ident=uuid4();data=form(nomor='AST-'+ident.hex);original=web._principal
        @contextmanager
        def commit_then_drop(*args,**kwargs):
            with original(*args,**kwargs) as c:yield c
            if not kwargs.get('read_snapshot'):raise psycopg.OperationalError('synthetic response lost after commit')
        url=f'/aset-tetap/{ident}/simpan/tambah'
        with patch.object(web,'_principal',side_effect=commit_then_drop):
            r=self.client.post(url,data=data,headers=headers(),follow_redirects=False)
        self.assertEqual(r.status_code,503);self.assertIn(data['permintaan'],r.text);self.assertIn('Coba simpan isian yang sama',r.text)
        r=self.client.get('/aset-tetap/status/'+data['permintaan'],headers=headers());self.assertIn('Permintaan tersimpan',r.text)
        self.assertEqual(self.client.post(url,data=data,headers=headers(),follow_redirects=False).status_code,303)
        with self.connect(A) as c:self.assertEqual(c.execute('SELECT count(*) FROM lajur.audit_aset_register WHERE aset_id=%s',(ident,)).fetchone(),(1,))
    def test_15_queued_writer_rechecks_revoked_membership(self):
        ident=uuid4();payload=dict(nomor='AST-'+ident.hex,nama='Blocked actor',kategori='',catatan='',mode='dengan');q=Queue()
        def write():
            with self.connect(A) as c:
                q.put(c.info.backend_pid)
                try:c.execute('SELECT lajur.simpan_aset_register(%s,0,%s,%s,%s)',(ident,uuid4(),'tambah',Jsonb(payload)))
                except psycopg.errors.NoDataFound:return 'revoked'
            return 'unexpected write'
        try:
            with self.connect() as control,ThreadPoolExecutor(max_workers=1) as pool:
                control.execute('UPDATE lajur.keanggotaan SET aktif=false WHERE pengguna_id=%s',(UA,))
                f=pool.submit(write);pid=q.get(timeout=2);blocked=False
                for _ in range(100):
                    if control.execute('SELECT EXISTS(SELECT FROM pg_locks WHERE pid=%s AND NOT granted)',(pid,)).fetchone()[0]:blocked=True;break
                    time.sleep(.01)
                control.commit();self.assertTrue(blocked);self.assertEqual(f.result(timeout=3),'revoked')
            with self.connect() as c:self.assertEqual(c.execute('SELECT count(*) FROM lajur.aset_register WHERE id=%s',(ident,)).fetchone(),(0,))
        finally:
            with self.connect(autocommit=True) as c:c.execute('UPDATE lajur.keanggotaan SET aktif=true WHERE pengguna_id=%s',(UA,))
    def test_16_catalog_drift_fails_closed(self):
        with self.connect(A) as c:self.assertTrue(gate.ready(c))
        with self.connect() as c:
            c.execute('ALTER TABLE lajur.aset_register DISABLE ROW LEVEL SECURITY')
            c.execute('SET LOCAL ROLE lajur_pilot_a');self.assertFalse(gate.ready(c))
            c.rollback()
        with self.connect() as c:
            c.execute('ALTER TABLE lajur.aset_register DROP CONSTRAINT aset_register_tanggal_mulai_check')
            # Metadata changes are visible to this owner's txn, checked with its controlled role.
            c.execute('SET LOCAL ROLE lajur_pilot_a');self.assertFalse(gate.ready(c));c.rollback()
        with patch.object(gate,'EXPECTED','0'*64):
            self.assertEqual(self.client.get('/aset-tetap',headers=headers()).status_code,503)
    def test_17_unsupported_financial_actions_and_ledger_unchanged(self):
        ident,_=self.create()
        for action in ('bayar','alokasi_dp','posting','mulai','jeda','lanjut','hentikan'):
            self.assertEqual(self.client.post(f'/aset-tetap/{ident}/simpan/{action}',data=form(),headers=headers()).status_code,422)
        self.assertEqual(ledger_fingerprint(self.connect),self.before)

if __name__=='__main__':unittest.main(verbosity=2)
