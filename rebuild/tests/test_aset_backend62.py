"""Pure backend regressions; no PostgreSQL, HTTP server, fixture or release action."""
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch
from uuid import uuid4
import os,sys
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import aset_adapter62 as release,aset_register as register,aset_pengaturan62 as profile,period_control_startup as successor
from app import aset_penerimaan as evidence,aset_susut as book,aset_susut_posting as posting,aset_susut_koreksi as correction
from app import aset_register_gate,aset_nonstok_gate,aset_penawaran_gate,aset_penerimaan_gate,aset_request_gate,aset_susut_gate,aset_susut_posting_gate,aset_susut_koreksi_gate

FORMAL={release.FLAG:'1',release.WRITE_FLAG:'1','LAJUR_POSTING_ENABLED':'1'}
GATES=(aset_register_gate,aset_nonstok_gate,aset_penawaran_gate,aset_penerimaan_gate,aset_request_gate,aset_susut_gate,aset_susut_posting_gate,aset_susut_koreksi_gate)

class Cursor:
    def __init__(self,rows):self.rows=rows
    def fetchone(self):return self.rows[0]if self.rows else None
    def fetchall(self):return self.rows
    def __iter__(self):return iter(self.rows)

class Connection:
    def __init__(self,rows=()):self.rows=rows;self.calls=[]
    def execute(self,query,args=None):self.calls.append((query,args));return Cursor(self.rows)

class Dispatch(TestCase):
    def test_formal_rpc_mapping_preserves_tables_and_canonical_writer(self):
        connection=Connection()
        with patch.object(release,'gate',return_value=SimpleNamespace(installed=lambda c:True)),patch.dict(os.environ,FORMAL,clear=True):
            for old,new in release.RPCS.items():
                self.assertEqual(release.sql(connection,'SELECT lajur.'+old+'(%s)'), 'SELECT lajur.'+new+'(%s)')
            self.assertEqual(release.sql(connection,'SELECT lajur.posting_draf(%s),la.simpan_aset_register(%s)FROM lajur.aset_register'),
                             'SELECT lajur.posting_draf(%s),la.simpan_aset_register(%s)FROM lajur.aset_register')
        self.assertEqual(connection.calls,[])

    def test_configured_missing_footprint_fails_before_candidate_call(self):
        c=Connection()
        with patch.object(release,'gate',return_value=SimpleNamespace(installed=lambda c:False)),patch.dict(os.environ,FORMAL,clear=True):
            self.assertIs(release.readiness(c),False)
            with self.assertRaises(RuntimeError):release.sql(c,'SELECT lajur.simpan_aset_register(%s)')
        self.assertEqual(c.calls,[])

    def test_readiness_ignores_write_flag_and_partial_never_falls_back(self):
        for expected in(True,False):
            with patch.object(release,'gate',return_value=SimpleNamespace(installed=lambda c:True,ready=lambda c:True,automatic_ready=lambda c:expected)),patch.dict(os.environ,{release.FLAG:'0',release.WRITE_FLAG:'0'},clear=True):
                for gate in GATES:self.assertIs(gate.ready(Connection()),expected,gate.__name__)
                self.assertIs(aset_nonstok_gate.operational_ready(Connection()),expected)
                self.assertIs(aset_susut_koreksi_gate.local_ready(Connection()),expected)

    def test_intermediate62_cannot_open_formal_module_before_automatic63(self):
        with patch.object(release,"gate",return_value=SimpleNamespace(installed=lambda c:True,ready=lambda c:True,automatic_ready=lambda c:False)),patch.dict(os.environ,FORMAL,clear=True):
            for gate in GATES:self.assertIs(gate.ready(Connection()),False,gate.__name__)

    def test_formal_zero_overrides_every_legacy_write_flag(self):
        legacy={name:'1'for name in('LAJUR_ASET_REGISTER_ENABLED','LAJUR_ASET_REGISTER_WRITE_ENABLED','LAJUR_ASET_NONSTOK_CANDIDATE_ENABLED','LAJUR_ASET_NONSTOK_ISOLATED_SYNTHETIC','LAJUR_ASET_NONSTOK_CANDIDATE_WRITE_ENABLED','LAJUR_ASET_PENAWARAN_CANDIDATE_ENABLED','LAJUR_ASET_PENAWARAN_CANDIDATE_WRITE_ENABLED','LAJUR_ASET_SUSUT_CANDIDATE_ENABLED','LAJUR_ASET_SUSUT_CANDIDATE_WRITE_ENABLED','LAJUR_ASET_SUSUT_POSTING_FIXTURE_ENABLED','LAJUR_ASET_SUSUT_POSTING_FIXTURE_WRITE_ENABLED','LAJUR_ASET_SUSUT_KOREKSI_FIXTURE_ENABLED','LAJUR_ASET_SUSUT_KOREKSI_FIXTURE_WRITE_ENABLED','LAJUR_POSTING_ENABLED')}
        with patch.dict(os.environ,legacy|{release.FLAG:'0',release.WRITE_FLAG:'1'},clear=True):
            for gate in GATES:
                if hasattr(gate,'enabled'):self.assertFalse(gate.enabled(),gate.__name__)
                if hasattr(gate,'writable'):self.assertFalse(gate.writable(),gate.__name__)
        with patch.dict(os.environ,legacy|{release.FLAG:'1',release.WRITE_FLAG:'0'},clear=True):
            for gate in GATES:
                if hasattr(gate,'enabled'):self.assertTrue(gate.enabled(),gate.__name__)
                if hasattr(gate,'writable'):self.assertFalse(gate.writable(),gate.__name__)

    def test_global_posting_freeze_disables_all_formal_entrypoints_without_weakening_metadata_readiness(self):
        with patch.dict(os.environ,FORMAL|{'LAJUR_POSTING_ENABLED':'0'},clear=True),patch.object(release,'gate',return_value=SimpleNamespace(installed=lambda c:True,ready=lambda c:True,automatic_ready=lambda c:True)):
            for gate in GATES:
                if hasattr(gate,'enabled'):self.assertFalse(gate.enabled(),gate.__name__)
                if hasattr(gate,'writable'):self.assertFalse(gate.writable(),gate.__name__)
                self.assertTrue(gate.ready(Connection()),gate.__name__)

    def test_explicit_legacy_mode_still_reproducible_without_formal_footprint(self):
        c=Connection()
        with patch.object(release,'gate',return_value=SimpleNamespace(installed=lambda c:False)),patch.dict(os.environ,{},clear=True):
            self.assertIsNone(release.readiness(c))
            self.assertEqual(release.sql(c,'SELECT lajur.posting_susut_fixture(%s)'),'SELECT lajur.posting_susut_fixture(%s)')
            self.assertTrue(release.token('ditinjau_fixture','ditinjau','ditinjau_fixture'))
        with patch.dict(os.environ,FORMAL,clear=True):self.assertFalse(release.token('ditinjau_fixture','ditinjau','ditinjau_fixture'))

class InputContracts(TestCase):
    def register_form(self):
        return dict(csrf='x',company=str(uuid4()),permintaan=str(uuid4()),revisi='0',nomor='',nama='Mesin pengemas',kategori='Mesin',catatan='',mode='tanpa')

    def test_new_asset_number_is_server_owned_edit_cannot_empty_it(self):
        v=self.register_form();_,data=register.parse(FormData(v),'tambah');self.assertEqual(data['nomor'],'')
        v['revisi']='1'
        with self.assertRaises(register.Invalid):register.parse(FormData(v),'ubah_info')

    def test_known_autonumber_retry_compares_every_other_field_exactly(self):
        ident,actor=uuid4(),uuid4();v=self.register_form();_,data=register.parse(FormData(v),'tambah')
        stored=dict(aset=str(ident),revisi=0,aksi='tambah',data=data|{'nomor':'AST-2026-000001'})
        c=Connection([(ident,actor,stored)])
        with patch.object(release,'formal',return_value=True):
            self.assertEqual(register.known(c,ident,actor,v,data,'tambah'),ident)
            with self.assertRaises(register.Invalid):register.known(c,ident,actor,v,data|{'nama':'Mesin berbeda'},'tambah')
        self.assertEqual(data['nomor'],'')

    def profile_form(self):
        return dict(csrf='x',company=str(uuid4()),permintaan=str(uuid4()),revisi='0',akun_aset='1501',akun_dp='1401',akun_utang='2101',akun_beban='',akun_akumulasi='',referensi='Pemetaan aset ini')

    def test_profile_optional_depreciation_pair_and_version_are_explicit(self):
        v=self.profile_form();values,data=profile.parse(FormData(v));self.assertEqual(values['revisi'],'0');self.assertIsNone(data['akun_beban']);self.assertIsNone(data['akun_akumulasi'])
        v['akun_beban']='6101'
        with self.assertRaises(profile.Invalid):profile.parse(FormData(v))
        v['akun_akumulasi']='1591';self.assertEqual(profile.parse(FormData(v))[1]['akun_akumulasi'],'1591')
        v['revisi']='-1'
        with self.assertRaises(profile.Invalid):profile.parse(FormData(v))

    def test_duplicate_unknown_control_and_required_profile_fields_rejected(self):
        v=self.profile_form()
        for form in(FormData([*v.items(),('referensi','twice')]),FormData(v|{'extra':'x'}),FormData(v|{'akun_dp':''}),FormData(v|{'referensi':'bad\nref'})):
            with self.assertRaises(profile.Invalid):profile.parse(form)

    def evidence_form(self):
        return dict(csrf='x',company=str(uuid4()),permintaan=str(uuid4()),event=str(uuid4()),revisi='0',jenis='bast',nomor='BAST-3',digest='',tanggal_serah_terima='01-03-2026',tanggal_diterima='02-03-2026',referensi='Serah terima mesin',mengganti='')

    def test_metadata_digest_is_deterministic_source_bound_not_file_claim(self):
        v=self.evidence_form();source=uuid4()
        with patch.dict(os.environ,FORMAL,clear=True):
            values,data=evidence.parse(FormData(v),'catat',source=source)
            self.assertRegex(data['digest'],r'^[0-9a-f]{64}$');self.assertEqual(values['digest'],data['digest'])
            self.assertEqual(evidence.parse(FormData(v),'catat',source=source)[1]['digest'],data['digest'])
            self.assertNotEqual(evidence.parse(FormData(v),'catat',source=uuid4())[1]['digest'],data['digest'])
            with self.assertRaises(evidence.Invalid):evidence.parse(FormData(v),'catat')

    def test_operational_book_parameters_explicit_and_no_fixture_approval(self):
        p=dict(pengakuan_id=str(uuid4()),mulai='2026-03-01',metode='garis_lurus',umur_bulan='3',residu='1',prorata='bulan_penuh',kebijakan='buku_eksplisit',alasan='Dipilih eksplisit untuk aset')
        with patch.dict(os.environ,FORMAL,clear=True):
            s=book.schedule(p,10000,date(2026,2,20),date(2026,2,20),today=date(2026,12,7));self.assertEqual(s['total'],9999);self.assertEqual(s['nilai_akhir'],1)
            with self.assertRaises(book.Invalid):book.validate_start(p|{'kebijakan':'fixture_buku_eksplisit'},10000,date(2026,2,20),date(2026,2,20))
            start,_,_=book.validate_start(p|{'mulai':'2026-03-02'},10000,date(2026,2,20),date(2026,2,20))
            self.assertEqual(book.first_booking_date(start),date(2026,3,20))

class BoundedBookList(TestCase):
    def test_summary_receives_only_rendered_window_and_holds_unverified_value(self):
        a,b,c=uuid4(),uuid4(),uuid4();items=[dict(id=a),dict(id=b),dict(id=c)]
        connection=Connection([(a,uuid4(),1,Decimal(10000),Decimal(3000),True),(b,uuid4(),1,Decimal(20000),Decimal(100),False)])
        with patch.object(successor,'MODULE',None),patch.object(release,'formal',return_value=True),patch.object(register,'_return_projection_available',return_value=False):register._book_summaries(connection,items)
        self.assertEqual(len(connection.calls),1);self.assertEqual(connection.calls[0][1],([a,b,c],[a,b,c],[a,b,c]))
        self.assertEqual(items[0]['book_value'],7000);self.assertIs(type(items[0]['book_value']),int);self.assertTrue(items[0]['book_verified'])
        self.assertIsNone(items[1]['book_value']);self.assertFalse(items[1]['book_verified']);self.assertFalse(items[2]['capitalized'])

    def test_missing_or_multiple_recognition_never_reports_verified_book_value(self):
        a,b=uuid4(),uuid4();items=[dict(id=a),dict(id=b)]
        c=Connection([(a,uuid4(),0,None,0,False),(b,uuid4(),2,30000,0,True)])
        with patch.object(successor,'MODULE',None),patch.object(release,'formal',return_value=True),patch.object(register,'_return_projection_available',return_value=False):register._book_summaries(c,items)
        self.assertFalse(items[0]['capitalized']);self.assertIsNone(items[1]['capitalized'])
        self.assertTrue(all(i['book_value']is None and not i['book_verified']for i in items))

    def test_profile_choices_separate_inventory_cash_and_account_purposes(self):
        class ChoicesConnection(Connection):
            def execute(self,query,args=None):
                self.calls.append((query,args))
                if 'SELECT to_jsonb(p)'in query:return Cursor([])
                if 'SELECT r.kode,r.nama,r.kategori' in query:
                    return Cursor([('1501','Mesin','aset','debit',False,False),('1130','Bank','aset','debit',True,False),('1300','Persediaan','aset','debit',False,True),('2100','Utang','liabilitas','kredit',False,False),('6100','Penyusutan','beban','debit',False,False),('1590','Akumulasi','aset','kredit',False,False)])
                if 'SELECT EXISTS'in query:return Cursor([(True,False)])
                raise AssertionError('Unexpected SQL')
        c=ChoicesConnection();asset=uuid4()
        with patch.object(release,'formal',return_value=True),patch.object(register,'get',return_value={'id':asset}):
            result=profile.facts(c,asset)
        choices={row['kode']:row for row in result['choices']}
        self.assertTrue(result['locked']);self.assertEqual(result['revision'],0)
        self.assertEqual(c.calls[-1][1],(asset,asset,asset))
        self.assertTrue(choices['1501']['allowed_aset']);self.assertTrue(choices['1501']['allowed_dp'])
        self.assertFalse(choices['1130']['allowed_aset']);self.assertFalse(choices['1300']['allowed_dp'])
        self.assertTrue(choices['2100']['allowed_utang']);self.assertFalse(choices['1501']['allowed_utang'])
        self.assertTrue(choices['6100']['allowed_beban']);self.assertTrue(choices['1590']['allowed_akumulasi'])

    def test_only_missing_depreciation_pair_can_be_added_after_finance_before_plan(self):
        class SettingsConnection(Connection):
            def __init__(self,has_plan):super().__init__();self.has_plan=has_plan
            def execute(self,query,args=None):
                self.calls.append((query,args))
                if 'SELECT to_jsonb(p)'in query:return Cursor([({'revisi':2,'akun_aset':'1501','akun_dp':'1401','akun_utang':'2101','akun_beban':None,'akun_akumulasi':None},)])
                if 'SELECT r.kode,r.nama,r.kategori'in query:return Cursor([])
                if 'SELECT EXISTS'in query:return Cursor([(True,self.has_plan)])
                raise AssertionError(query)
        with patch.object(release,'formal',return_value=True),patch.object(register,'get',return_value={'mode':'tanpa'}):
            before=profile.facts(SettingsConnection(False),uuid4());after=profile.facts(SettingsConnection(True),uuid4())
        self.assertTrue(before['core_locked']);self.assertTrue(before['can_add_depreciation_accounts']);self.assertFalse(before['locked'])
        self.assertTrue(after['core_locked']);self.assertFalse(after['can_add_depreciation_accounts']);self.assertTrue(after['locked'])

    def test_profile_receipt_uses_exact_request_not_latest_revision(self):
        asset,key,actor=uuid4(),uuid4(),uuid4();c=Connection([(2,'Mapping revision two','2026-12-07T00:00:00Z',actor)])
        with patch.object(release,'formal',return_value=True):result=profile.receipt(c,asset,key)
        self.assertEqual(result['revisi'],2);self.assertEqual(result['pengguna_id'],actor)
        self.assertEqual(c.calls[0][1],(asset,key));self.assertIn('permintaan_id=%s',c.calls[0][0]);self.assertNotIn('ORDER BY',c.calls[0][0])

    def test_missing_asset_never_reads_or_writes_another_profile(self):
        c=Connection()
        with patch.object(release,'formal',return_value=True),patch.object(register,'get',return_value=None):
            with self.assertRaises(profile.Invalid):profile.facts(c,uuid4())
        self.assertEqual(c.calls,[])

if __name__=='__main__':main()
