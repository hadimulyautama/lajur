"""Tenant-readable asset proof contract: canonical source/number, no private audit."""
from copy import deepcopy
from pathlib import Path
import sys,unittest
from unittest.mock import patch
from uuid import UUID,uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import aset_register as register,aset_susut_posting as posting,aset_susut_koreksi as correction


class Cursor:
    def __init__(self,rows):self.rows=rows
    def fetchone(self):return self.rows[0]if self.rows else None
    def fetchall(self):return self.rows
    def __iter__(self):return iter(self.rows)


def source():
    company,asset,ident,key,system,activation_human,review=[str(uuid4())for _ in range(7)]
    entry=dict(id=ident,jurnal_id=ident,perusahaan_id=company,aset_id=asset,periode='2026-02-01',tanggal='2026-02-20',permintaan_id=key,pengguna_id=system,review_id=review,jumlah=3333,waktu='2026-02-20T02:00:00Z',snapshot={'binding':{'profil':{'akun_beban':'6100','akun_akumulasi':'1590'}}})
    header=dict(id=ident,perusahaan_id=company,tanggal=entry['tanggal'],permintaan_id=key,diposting_oleh=system,draf_id=ident,revisi_draf=1)
    number=dict(perusahaan_id=company,jurnal_id=ident,nomor='LJ-SUSUT-2026-000001',mesin='SUSUT',tahun=2026,urutan=1,peristiwa_id=ident,kaki='catat',asal_jurnal=None)
    state={'plan':{'basis':10000,'pembuat':activation_human}}
    return UUID(asset),entry,header,number,state


class ReadConnection:
    def __init__(self,entry,header,proof,lines=None,*,formal=True,mirror=None,summary=None,corrections=False):
        self.entry=entry;self.header=header;self.proof=proof;self.lines=lines if lines is not None else[('6100',3333,0),('1590',0,3333)]
        self.formal=formal;self.mirror=mirror;self.summary=summary;self.corrections=corrections;self.calls=[]
    def execute(self,query,args=None):
        self.calls.append((query,args))
        if self.formal and 'lajur.audit_posting'in query:raise AssertionError('A/B must not query private posting audit')
        if query.startswith('SELECT to_jsonb(e)FROM lajur.entry_susut_kandidat'):return Cursor([(self.entry,)])if self.entry else Cursor([])
        if query.startswith('SELECT to_jsonb(r)FROM lajur.koreksi_susut_kandidat'):return Cursor([(self.mirror,)])if self.mirror else Cursor([])
        # Batch transport returns the same immutable header/proof and exact
        # legs. Preserve every existing missing/wrong-source assertion below.
        if query.startswith('SELECT j.id,to_jsonb(j)'):
            ids=args[0];assert len(ids)==1
            return Cursor([(UUID(str(ids[0])),self.header,self.proof)])if self.header else Cursor([])
        if query.startswith('SELECT jurnal_id,akun,debit,kredit'):
            ids=args[0];assert len(ids)==1
            return Cursor([(UUID(str(ids[0])),*line)for line in self.lines])
        if query.startswith('SELECT akun,debit,kredit'):return Cursor(self.lines)
        if query.startswith('SELECT to_jsonb(j)'):return Cursor([(self.header,self.proof)])if self.header else Cursor([])
        if query.startswith("SELECT to_regclass('lajur.koreksi_susut_kandidat')"):return Cursor([(self.corrections,)])
        if query==register.BOOK_SUMMARY_SQL:return Cursor(self.summary or [])
        raise AssertionError('Unexpected read query: '+query)


class PublicSourceReads(unittest.TestCase):
    def setUp(self):
        # This suite is the unchanged schema63 public-proof contract. The new
        # schema76 projection has separate native coverage and must not be
        # accidentally simulated by its old cursors.
        from app import period_control_startup
        guard=patch.object(period_control_startup,'MODULE',None);guard.start();self.addCleanup(guard.stop)
    def reconcile(self,c,asset,state,*,formal=True,amount=3333):
        with patch.object(register,'_return_projection_available',return_value=False),patch.object(posting.release62,'formal',return_value=formal),patch.object(posting.book,'facts',return_value=state),patch.object(posting.book,'preview',return_value={'baris':[{'periode':'2026-02','jumlah':amount}]}):
            return posting.reconciliation(c,asset)

    def test_formal_header_system_actor_and_number_prove_source_without_private_audit(self):
        asset,e,j,n,state=source();c=ReadConnection(e,j,n);result=self.reconcile(c,asset,state)
        self.assertTrue(result['clean']);self.assertEqual(result['nilai_buku_aktual'],6667)
        row=result['journals'][0];self.assertTrue(row['header_sumber_sesuai']);self.assertNotIn('header_audit_sesuai',row)
        self.assertEqual(row['nomor_jurnal'],n['nomor']);self.assertNotEqual(j['diposting_oleh'],state['plan']['pembuat'])
        self.assertTrue(any('lajur.nomor_jurnal37'in q for q,p in c.calls));self.assertFalse(any('lajur.audit_posting'in q for q,p in c.calls))

    def test_missing_or_wrong_number_source_never_produces_clean_book_value(self):
        alterations=[None,{'mesin':'LAMA'},{'mesin':'AT'},{'peristiwa_id':str(uuid4())},{'kaki':'balik'},{'asal_jurnal':str(uuid4())},{'perusahaan_id':str(uuid4())},{'jurnal_id':str(uuid4())},{'tahun':2025},{'urutan':0},{'nomor':'nomor-bebas'}]
        for change in alterations:
            with self.subTest(change=change):
                asset,e,j,n,state=source();proof=None if change is None else n|change;c=ReadConnection(e,j,proof)
                result=self.reconcile(c,asset,state)
                self.assertFalse(result['clean']);self.assertIsNone(result['nilai_buku_aktual']);self.assertIsNone(result['gl_total']);self.assertFalse(result['journals'][0]['header_sumber_sesuai'])

    def test_missing_header_leg_extra_leg_or_activation_actor_substitution_is_unverified(self):
        for case in('missing_header','missing_leg','extra_leg','wrong_actor'):
            with self.subTest(case=case):
                asset,e,j,n,state=source();lines=None
                if case=='missing_header':j=None
                if case=='missing_leg':lines=[('6100',3333,0)]
                if case=='extra_leg':lines=[('6100',3333,0),('1590',0,3333),('9990',0,0)]
                if case=='wrong_actor':j['diposting_oleh']=state['plan']['pembuat']
                result=self.reconcile(ReadConnection(e,j,n,lines),asset,state)
                self.assertFalse(result['clean']);self.assertIsNone(result['nilai_buku_aktual'])

    def test_expected_plan_amount_still_checked_after_public_source_verification(self):
        asset,e,j,n,state=source();result=self.reconcile(ReadConnection(e,j,n),asset,state,amount=4000)
        self.assertTrue(result['journals'][0]['header_sumber_sesuai']);self.assertFalse(result['journals'][0]['cocok_jadwal']);self.assertFalse(result['clean'])

    def test_number_shape_supports_large_ordinal_and_rejects_missing_source_fields(self):
        asset,e,j,n,state=source();n.update(urutan=1000000,nomor='LJ-SUSUT-2026-1000000')
        self.assertTrue(posting._number_matches(n,e,'SUSUT','catat'))
        for field in('peristiwa_id','asal_jurnal','nomor'):
            incomplete=n.copy();del incomplete[field]
            self.assertFalse(posting._number_matches(incomplete,e,'SUSUT','catat'))

    def preplan(self,c,asset,state):
        with patch.object(register,'_return_projection_available',return_value=False),patch.object(posting.release62,'formal',return_value=True),patch.object(posting.book,'facts',return_value=state),patch.object(posting.book,'preview',return_value=None):
            return posting.reconciliation(c,asset)

    def test_preplan_zero_entries_uses_verified_public_recognition_amount(self):
        asset=uuid4();recognized=10000000000;state={'plan':None,'sources':[(uuid4(),'2026-02-12',recognized,uuid4())]};before=deepcopy(state)
        c=ReadConnection(None,None,None,summary=[(asset,uuid4(),1,recognized,0,True)])
        result=self.preplan(c,asset,state)
        self.assertTrue(result['clean']);self.assertEqual(result['nilai_buku_aktual'],recognized);self.assertEqual(result['gl_total'],0)
        self.assertEqual(result['actual'],{'rows':[],'total':0});self.assertEqual(result['journals'],[]);self.assertIsNone(result['estimate']);self.assertEqual(state,before)
        queries=[(q,args)for q,args in c.calls if q==register.BOOK_SUMMARY_SQL];self.assertEqual(len(queries),1);q,args=queries[0]
        self.assertEqual(args,([asset],[asset],[asset]));self.assertNotIn('lajur.audit_posting',q)
        for proof in ('lajur.jurnal j JOIN lajur.nomor_jurnal37','j.permintaan_id','j.diposting_oleh','j.draf_id','j.revisi_draf',"('AT',e.id,'catat')",'number.asal_jurnal IS NOT DISTINCT FROM NULL::uuid','SELECT count(*)FROM lajur.baris_jurnal',"e.snapshot->>'debit'","e.snapshot->>'kredit'"):
            self.assertIn(proof,q)

    def test_preplan_book_value_survives_empty_reversal_reader(self):
        from app import aset_susut_koreksi_gate
        asset=uuid4();c=ReadConnection(None,None,None,summary=[(asset,uuid4(),1,10000000000,0,True)],corrections=True)
        with patch.object(aset_susut_koreksi_gate,'local_ready',return_value=True):result=self.preplan(c,asset,{'plan':None})
        self.assertTrue(result['clean']);self.assertEqual(result['nilai_buku_aktual'],10000000000)
        self.assertEqual(result['corrections'],[]);self.assertEqual(result['reversed_total'],0);self.assertFalse(result['needs_plan_review'])

    def test_preplan_unverified_or_ambiguous_recognition_is_not_a_book_value(self):
        asset=uuid4()
        for row in (None,(asset,uuid4(),0,None,0,False),(asset,uuid4(),2,10000000000,0,True),(asset,uuid4(),1,10000000000,0,False)):
            with self.subTest(row=row):
                c=ReadConnection(None,None,None,summary=[]if row is None else[row])
                result=self.preplan(c,asset,{'plan':None,'sources':[(uuid4(),'2026-02-12',10000000000,uuid4())]})
                self.assertFalse(result['clean']);self.assertIsNone(result['nilai_buku_aktual']);self.assertIsNone(result['gl_total']);self.assertIn('belum terverifikasi',result['held'])

    def test_preplan_valid_summary_cannot_cover_missing_or_unverified_depreciation(self):
        asset,e,j,n,state=source();state['plan']=None
        for entry,net in ((None,3333),(e,3333)):
            with self.subTest(entry=entry is not None):
                c=ReadConnection(entry,j,n,summary=[(asset,uuid4(),1,10000,net,True)])
                result=self.preplan(c,asset,state)
                self.assertFalse(result['clean']);self.assertIsNone(result['nilai_buku_aktual']);self.assertIsNone(result['gl_total'])

    def test_legacy_fixture_audit_path_remains_outside_formal(self):
        asset,e,j,n,state=source();audit=dict(perusahaan_id=e['perusahaan_id'],jurnal_id=e['id'],pengguna_id=e['pengguna_id'])
        c=ReadConnection(e,j,audit,formal=False);result=self.reconcile(c,asset,state,formal=False)
        self.assertTrue(result['clean']);self.assertTrue(result['journals'][0]['header_audit_sesuai']);self.assertNotIn('header_sumber_sesuai',result['journals'][0])
        self.assertTrue(any('lajur.audit_posting'in q for q,p in c.calls))

    def mirror(self):
        asset,e,j,n,state=source();ident,key,actor=[str(uuid4())for _ in range(3)]
        r=dict(id=ident,jurnal_id=ident,perusahaan_id=e['perusahaan_id'],aset_id=str(asset),asal_id=e['id'],tanggal=e['tanggal'],permintaan_id=key,pengguna_id=actor,jumlah=e['jumlah'],snapshot={'entry':deepcopy(e)})
        header=dict(id=ident,perusahaan_id=r['perusahaan_id'],tanggal=r['tanggal'],permintaan_id=key,diposting_oleh=actor,draf_id=ident,revisi_draf=1)
        number=n|dict(jurnal_id=ident,peristiwa_id=ident,kaki='balik',asal_jurnal=e['jurnal_id'],urutan=2,nomor='LJ-SUSUT-2026-000002')
        result=dict(actual={'rows':[e],'total':e['jumlah']},clean=True,state=state,gl_total=e['jumlah'],nilai_buku_aktual=6667)
        return asset,e,r,header,number,result

    def test_net_reversal_requires_public_number_source_before_verified_book_value(self):
        asset,e,r,j,n,result=self.mirror();original=deepcopy(e)
        c=ReadConnection(e,j,n,[('6100',0,3333),('1590',3333,0)],mirror=r)
        with patch.object(correction.release62,'formal',return_value=True):out=correction.apply_reversals(c,asset,result)
        self.assertTrue(out['clean']);self.assertEqual(out['actual']['total'],0);self.assertEqual(out['nilai_buku_aktual'],10000)
        self.assertTrue(out['corrections'][0]['header_sumber_sesuai']);self.assertTrue(out['corrections'][0]['verified']);self.assertEqual(e,original)
        self.assertFalse(any('lajur.audit_posting'in q for q,p in c.calls))

    def test_missing_or_wrong_mirror_number_keeps_net_book_value_unverified(self):
        for change in(None,{'asal_jurnal':str(uuid4())},{'kaki':'catat'},{'peristiwa_id':str(uuid4())}):
            with self.subTest(change=change):
                asset,e,r,j,n,result=self.mirror();original=deepcopy(e)
                c=ReadConnection(e,j,None if change is None else n|change,[('6100',0,3333),('1590',3333,0)],mirror=r)
                with patch.object(correction.release62,'formal',return_value=True):out=correction.apply_reversals(c,asset,result)
                self.assertFalse(out['clean']);self.assertIsNone(out['nilai_buku_aktual']);self.assertIsNone(out['gl_total']);self.assertEqual(e,original)

    def test_register_summary_is_public_only_and_keeps_three_bounded_id_windows(self):
        asset=uuid4();items=[{'id':asset}]
        class SummaryConnection:
            def __init__(self):self.calls=[]
            def execute(self,q,p):
                self.calls.append((q,p));self.assert_public(q)
                return Cursor([(asset,uuid4(),1,10000,3333,True)])
            def assert_public(self,q):
                if 'lajur.audit_posting'in q:raise AssertionError('Private audit not allowed')
        c=SummaryConnection()
        with patch.object(register.release62,'formal',return_value=True),patch.object(register,'_return_projection_available',return_value=False):register._book_summaries(c,items)
        self.assertEqual(c.calls[0][1],([asset],[asset],[asset]));self.assertEqual(c.calls[0][0].count('%s'),3)
        self.assertEqual(items[0]['book_value'],6667);self.assertTrue(items[0]['book_verified'])

if __name__=='__main__':unittest.main()
