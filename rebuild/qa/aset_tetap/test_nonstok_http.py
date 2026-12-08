"""Targeted user-entry HTTP tests against real isolated PostgreSQL."""
import sys,unittest,re,os
from pathlib import Path
from unittest.mock import patch
from contextlib import contextmanager
from uuid import uuid4
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).parent))
from nonstok_fixture import *
from app import aset_nonstok_gate as gate,aset_nonstok as domain,web

class NonstockHTTP(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scope=cluster();cls.connect=staticmethod(cls.scope.__enter__());seed_nonstok(cls.connect)
        cls.env=environment_nonstok(cls.connect);cls.env.__enter__();cls.client=TestClient(app_nonstok(),base_url='https://asset-fixture.up.railway.app')
    @classmethod
    def tearDownClass(cls):
        cls.client.close();cls.env.__exit__(None,None,None);cls.scope.__exit__(None,None,None)
    def values(self,action,**change):
        raw=event_data(action)
        if 'jumlah'in raw:raw['jumlah']=str(int(raw['jumlah'])//100)
        return dict(csrf=CSRF,company=str(TA),permintaan=str(uuid4()),fingerprint='',event=str(uuid4()),asal='',aksi='pratinjau',**raw)|change
    def send(self,ident,action,v):
        v=dict(v)
        if action=='akui'and v.get('penerimaan_id')==str(UUID(int=0)):v['penerimaan_id']=str(evidence_id(ident))
        return self.client.post(f'/pembelian-aset/{ident}/aksi/{action}',data=v,headers=headers(),follow_redirects=False)
    def preview(self,ident,action,v):
        r=self.send(ident,action,v);self.assertEqual(r.status_code,200,r.text)
        self.assertIn('Pratinjau — belum dibukukan',r.text)
        fp=re.search('name="fingerprint" value="([0-9a-f]{64})"',r.text).group(1)
        return v|dict(fingerprint=fp,aksi='simpan')
    def post(self,ident,action,**change):
        v=self.preview(ident,action,self.values(action,**change));r=self.send(ident,action,v);self.assertEqual(r.status_code,303,r.text);return v
    def test_01_dedicated_list_form_and_nonposting_direct(self):
        ident,asset=acquisition(self.connect,kind='langsung')
        before=ledger_fingerprint(self.connect)
        r=self.client.get('/pembelian-aset',headers=headers());self.assertEqual(r.status_code,200);self.assertIn('Pembelian Aset Tetap',r.text);self.assertIn('Pembelian langsung',r.text)
        r=self.client.get('/pembelian-aset/baru',headers=headers());self.assertEqual(r.status_code,200);self.assertIn('Simpan dokumen nonposting',r.text)
        self.assertEqual(ledger_fingerprint(self.connect),before)
    def test_02_entry_chain_preview_journal_and_register_stays_blank(self):
        ident,asset=acquisition(self.connect,arrived=True)
        before=ledger_fingerprint(self.connect);v=self.preview(ident,'dp',self.values('dp'))
        self.assertEqual(ledger_fingerprint(self.connect),before)
        self.assertEqual(self.send(ident,'dp',v).status_code,303);dp=v['event']
        self.post(ident,'akui');self.post(ident,'alokasi',dp_sumber=dp);self.post(ident,'bayar');self.post(ident,'bayar',jumlah='50000000',tanggal='2026-03-05')
        r=self.client.get('/pembelian-aset/'+str(ident),headers=headers());self.assertEqual(r.status_code,200)
        self.assertIn('Rp100.000.000',r.text);self.assertIn('Belum ditetapkan',r.text);self.assertNotIn('name="tanggal_mulai"',r.text)
        r=self.client.get(f'/pembelian-aset/{ident}/jurnal/{dp}',headers=headers());self.assertEqual(r.status_code,200);self.assertIn('1400',r.text);self.assertIn('1101',r.text)
        r=self.client.get('/aset-tetap/'+str(asset),headers=headers());self.assertIn('Belum Dimulai',r.text);self.assertIn('Belum ada entri penyusutan',r.text);self.assertIn('Kembali ke pembelian aset',r.text);self.assertNotIn('<dd>Belum terhubung ke sumber Pembelian</dd>',r.text)
        with self.connect(A)as c:b=c.execute('SELECT lajur.saldo_nonstok_kandidat(%s)',(ident,)).fetchone()[0]
        self.assertEqual((b['dp'],b['utang'],b['aset'],b['kas_keluar']),(0,0,10000000000,10000000000))
    def test_03_unmapped_and_pre_arrival_cases_held_with_values(self):
        ident,asset=acquisition(self.connect)
        for action,v in [('akui',self.values('akui')),('bayar',self.values('bayar'))]:
            r=self.send(ident,action,v);self.assertEqual(r.status_code,409);self.assertIn(v['bukti'],r.text)
        ident,asset=acquisition(self.connect,arrived=True)
        for v in (self.values('akui',scope_pajak=''),self.values('akui',bunga='unknown'),self.values('akui',biaya='1')):
            self.assertEqual(self.send(ident,'akui',v).status_code,409)
    def test_04_preview_stale_payload_and_double_click(self):
        ident,asset=acquisition(self.connect);v=self.preview(ident,'dp',self.values('dp'))
        before=ledger_fingerprint(self.connect)
        self.assertEqual(self.send(ident,'dp',v|dict(jumlah='1')).status_code,409)
        self.assertEqual(ledger_fingerprint(self.connect),before)
        self.assertEqual(self.send(ident,'dp',v).status_code,303);after=ledger_fingerprint(self.connect)
        self.assertEqual(self.send(ident,'dp',v).status_code,303);self.assertEqual(ledger_fingerprint(self.connect),after)
    def test_05_auth_csrf_tenant_and_extra_fiscal_field(self):
        ident,asset=acquisition(self.connect);v=self.values('dp')
        self.assertEqual(self.client.get('/pembelian-aset').status_code,401)
        self.assertEqual(self.send(ident,'dp',v|dict(csrf='bad')).status_code,403)
        self.assertEqual(self.send(ident,'dp',v|dict(company=str(TB))).status_code,409)
        self.assertEqual(self.send(ident,'dp',v|dict(jadwal_fiskal='ikut_buku')).status_code,422)
        self.assertEqual(self.client.get('/pembelian-aset/'+str(ident),headers=headers('b')).status_code,404)
        self.assertEqual(self.client.get('/pembelian-aset',headers=headers('v')).status_code,403)
    def test_06_default_off_write_off_and_catalog_drift(self):
        ident,asset=acquisition(self.connect);v=self.preview(ident,'dp',self.values('dp'))
        with patch.dict(os.environ,{'LAJUR_ASET_NONSTOK_ISOLATED_SYNTHETIC':'0'}):self.assertEqual(self.client.get('/pembelian-aset',headers=headers()).status_code,404)
        with patch.dict(os.environ,{'LAJUR_ASET_NONSTOK_CANDIDATE_WRITE_ENABLED':'0'}):self.assertEqual(self.send(ident,'dp',v).status_code,503)
        with patch.object(gate,'EXPECTED','0'*64):
            self.assertEqual(self.client.get('/pembelian-aset',headers=headers()).status_code,200)
            self.assertEqual(self.send(ident,'dp',v).status_code,503)
    def test_06b_unique_invoice_index_and_public_grant_drift(self):
        with self.connect(autocommit=True)as c:
            index_sql=c.execute("SELECT pg_get_indexdef('lajur.nomor_invoice_nonstok_kandidat'::regclass)").fetchone()[0]
            c.execute('DROP INDEX lajur.nomor_invoice_nonstok_kandidat')
            try:self.assertEqual(self.client.get('/pembelian-aset',headers=headers()).status_code,503)
            finally:c.execute(index_sql)
            c.execute('GRANT EXECUTE ON FUNCTION lajur.simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)TO PUBLIC')
            try:self.assertEqual(self.client.get('/pembelian-aset',headers=headers()).status_code,503)
            finally:c.execute('REVOKE EXECUTE ON FUNCTION lajur.simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)FROM PUBLIC')
        self.assertEqual(self.client.get('/pembelian-aset',headers=headers()).status_code,200)

    def test_07_uncertain_commit_same_request_recovers(self):
        ident,asset=acquisition(self.connect);v=self.preview(ident,'dp',self.values('dp'));orig=web._principal
        @contextmanager
        def dropped(*args,**kw):
            with orig(*args,**kw)as c:yield c
            if not kw.get('read_snapshot'):raise psycopg.OperationalError('synthetic post-commit loss')
        with patch.object(web,'_principal',side_effect=dropped):r=self.send(ident,'dp',v)
        self.assertEqual(r.status_code,503);self.assertIn(v['permintaan'],r.text)
        r=self.client.get('/pembelian-aset/status/'+v['permintaan'],headers=headers());self.assertIn('Permintaan tersimpan',r.text)
        before=ledger_fingerprint(self.connect);self.assertEqual(self.send(ident,'dp',v).status_code,303);self.assertEqual(ledger_fingerprint(self.connect),before)
    def test_08_ordinary_start_and_pause_actions_unavailable(self):
        ident,asset=acquisition(self.connect)
        for action in ('penyusutan','jeda','lanjut','jadwal_fiskal'):
            self.assertEqual(self.client.get(f'/pembelian-aset/{ident}/form/{action}',headers=headers()).status_code,404)

    def test_09_create_http_and_uncertain_same_request_nonposting(self):
        _,asset=acquisition(self.connect)
        # An independent new register asset is required; unique acquisition per asset.
        asset=uuid4()
        with self.connect(A)as c:c.execute('SELECT lajur.simpan_aset_register(%s,0,%s,%s,%s)',(asset,uuid4(),'tambah',Jsonb(dict(nomor='AST-'+asset.hex,nama='HTTP New',kategori='Mesin',catatan='Synthetic',mode='tanpa'))))
        ident=uuid4();v=dict(csrf=CSRF,company=str(TA),permintaan=str(uuid4()),aset=str(asset),pemasok=str(SUPA),jenis='langsung',tanggal='',referensi='DIRECT-HTTP-'+str(ident),mata_uang='IDR')
        url=f'/pembelian-aset/{ident}/buat';before=ledger_fingerprint(self.connect);orig=web._principal
        @contextmanager
        def dropped(*args,**kw):
            with orig(*args,**kw)as c:yield c
            if not kw.get('read_snapshot'):raise psycopg.OperationalError('synthetic create post-commit loss')
        with patch.object(web,'_principal',side_effect=dropped):r=self.client.post(url,data=v,headers=headers(),follow_redirects=False)
        self.assertEqual(r.status_code,503);self.assertIn(v['permintaan'],r.text);self.assertIn(v['referensi'],r.text)
        r=self.client.get('/pembelian-aset/status/'+v['permintaan'],headers=headers());self.assertIn('Permintaan tersimpan',r.text)
        self.assertEqual(self.client.post(url,data=v,headers=headers(),follow_redirects=False).status_code,303)
        self.assertEqual(self.client.post(url,data=v|dict(referensi='changed'),headers=headers(),follow_redirects=False).status_code,409)
        self.assertEqual(ledger_fingerprint(self.connect),before)
        with self.connect(A)as c:self.assertEqual(c.execute('SELECT count(*)FROM lajur.event_nonstok_kandidat WHERE perolehan_id=%s',(ident,)).fetchone(),(1,))

if __name__=='__main__':unittest.main(verbosity=2)
