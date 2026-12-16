"""Paired VAT contract boundaries; database acceptance is a separate fixture."""
from pathlib import Path
import sys,unittest
from uuid import uuid4
from decimal import Decimal
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pajak,pajak_pasangan as pair,pajak_pasangan_tampilan as view

def values(**changes):
    v=dict(nama='PPN uji',mulai='2026-01-01',sampai='',tarif='12',akun_masukan='UJI-IN',akun_keluaran='UJI-OUT',
      referensi='https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021',pasal='Fixture kontrak; bukan penetapan tarif',revisi='0',
      pemetaan_dikonfirmasi='1',beli_id=str(uuid4()),jual_id=str(uuid4()),permintaan_id=str(uuid4()),beli_versi_id=str(uuid4()),jual_versi_id=str(uuid4()))
    v.update(changes);return v

class PairContract(unittest.TestCase):
    def test_explicit_ids_canonical_profile_and_one_request(self):
        root=uuid4();raw=values();p=pair.command(root,FormData(raw));self.assertEqual(len(p),17);self.assertEqual(p[0],root)
        self.assertEqual(p[1:6],tuple(__import__('uuid').UUID(raw[k])for k in('beli_id','jual_id','permintaan_id','beli_versi_id','jual_versi_id')))
        self.assertEqual(p[7],'PPN-'+root.hex.upper());self.assertEqual(p[11],Decimal('12'));self.assertEqual(p[12:14],('UJI-IN','UJI-OUT'))
        self.assertEqual(pair.command(root,FormData(raw)),p)
    def test_no_rate_or_account_defaults(self):
        for field in('nama','mulai','tarif','akun_masukan','akun_keluaran','referensi','pasal','pemetaan_dikonfirmasi'):
            with self.subTest(field=field),self.assertRaises(pajak.IsianTidakValid):pair.command(uuid4(),FormData(values(**{field:''})))
        init=view.initial();self.assertEqual((init['nama'],init['tarif'],init['mulai'],init['akun_masukan'],init['akun_keluaran']),('','','','',''))
    def test_closed_envelope_rejects_amount_based_pairing_and_special_profiles(self):
        for key,value in [('arah','jual'),('metode','nilai_lain'),('pembilang','11'),('penyebut','12'),('perlakuan','dibebaskan'),('pajak_minor','1452000'),('dpp_minor','12000000'),('akun','2291')]:
            with self.subTest(field=key),self.assertRaises(pajak.IsianTidakValid):pair.command(uuid4(),FormData(values(**{key:value})))
    def test_same_amount_is_not_a_contract_identity(self):
        self.assertEqual(Decimal('132000')*Decimal('0.11'),Decimal('14520'))
        self.assertEqual(Decimal('120000')*Decimal('0.12'),Decimal('14400'))
        self.assertEqual(Decimal('132000')*Decimal('0.11'),Decimal('121000')*Decimal('0.12'))
        a,b=pair.command(uuid4(),FormData(values(tarif='11'))),pair.command(uuid4(),FormData(values(tarif='12')))
        self.assertNotEqual(a[:6],b[:6]);self.assertNotEqual(a[11],b[11]);self.assertNotIn(Decimal('14520'),a)
    def test_duplicate_fields_and_ids_rejected(self):
        raw=values();data=FormData([*raw.items(),('tarif','11')])
        with self.assertRaises(pajak.IsianTidakValid):pair.command(uuid4(),data)
        root=uuid4()
        for changes in[dict(beli_id=str(root)),dict(jual_id=raw['beli_id']),dict(jual_versi_id=raw['beli_versi_id'])]:
            with self.subTest(changes=changes),self.assertRaises(pajak.IsianTidakValid):pair.command(root,FormData({**raw,**changes}))
    def test_invalid_revision_rate_dates_and_confirmation_rejected(self):
        for changes in[dict(revisi='-1'),dict(revisi='1e2'),dict(tarif='0'),dict(tarif='100.000001'),dict(tarif='12.0000001'),dict(mulai='2026-02-30'),dict(mulai='2026-01-02',sampai='2026-01-01'),dict(pemetaan_dikonfirmasi='true'),dict(gantikan_terbuka='yes')]:
            with self.subTest(changes=changes),self.assertRaises(pajak.IsianTidakValid):pair.command(uuid4(),FormData(values(**changes)))
    def test_future_open_version_confirmation_preserved(self):
        p=pair.command(uuid4(),FormData(values(mulai='2027-01-01',gantikan_terbuka='1')));self.assertTrue(p[-1]);self.assertEqual(p[9].isoformat(),'2027-01-01')
    def test_native_pair_form_names_accounts_for_admin_not_codes(self):
        raw=view.initial();raw.update(values());raw['id']=str(uuid4());html=view.form((uuid4(),uuid4(),'x'),'x',raw,accounts=dict(beli=[('UJI-IN','PPN Masukan uji')],jual=[('UJI-OUT','PPN Keluaran uji')]))
        self.assertIn('Simpan PPN standar',html);self.assertIn('name="akun_masukan"',html);self.assertNotIn('name="arah"',html);self.assertNotIn('name="metode"',html);self.assertIn('Masa berlaku dan rujukan admin',html);self.assertIn('tidak ada tarif universal',html)

class PairUnavailableMarkup(unittest.TestCase):
    def test_disabled_changed_pair_does_not_reuse_scaffold_label_ids(self):
        from test_pajak_stream import Markup
        raw=view.initial();active=(uuid4(),uuid4(),'fixture')
        initial=view.form(active,'fixture',raw,loading=True)
        stale=view.form(active,'fixture',raw,model=dict(synchronized=False,latest=None))
        ids=[a['id']for _,a in Markup(initial+stale).elements if'id'in a];self.assertEqual(len(ids),len(set(ids)))

class PairConsumerState(unittest.TestCase):
    def test_disabled_private_feature_issues_no_queries(self):
        from unittest.mock import Mock,patch
        conn=Mock()
        with patch.dict(__import__('os').environ,{'LAJUR_PPN_PASANGAN_FIXTURE':'0'}):self.assertFalse(pair.ready(conn))
        conn.execute.assert_not_called()
    def test_unavailable_direction_or_mapping_has_no_effective_standard_choice(self):
        from unittest.mock import Mock,patch
        from datetime import date
        v=dict(mulai=date(2026,1,1),sampai=None,masukan_sesuai=True,keluaran_sesuai=True,dasar_sama=True,profil_sesuai=True)
        base=dict(synchronized=True,beli_aktif=True,jual_aktif=True,versions=[v])
        for altered in[dict(synchronized=False),dict(beli_aktif=False),dict(jual_aktif=False),dict(versions=[dict(v,masukan_sesuai=False)]),dict(versions=[dict(v,dasar_sama=False)])]:
            with patch.object(pair,'ready',return_value=True),patch.object(pair,'family',return_value={**base,**altered}):self.assertIsNone(pair.consumer_model(Mock(),date(2026,2,1))[1])
    def test_sale_choice_uses_explicit_version_identity_and_marks_stale_selection(self):
        from unittest.mock import Mock,patch
        from datetime import date
        current,future=uuid4(),uuid4();old=dict(jual_versi_id=current,tarif=11);new=dict(jual_versi_id=future,tarif=12);model=dict(nama='PPN uji',versions=[new,old])
        items=[(str(current),'technical-old'),(str(future),'technical-new'),('legacy','legacy caption')]
        with patch.object(pair,'consumer_model',return_value=(model,old)):
            result=pair.sale_captions(Mock(),items,[],date(2026,1,1));self.assertEqual(result,[(str(current),'PPN uji 11%'),('legacy','legacy caption')])
        with patch.object(pair,'consumer_model',return_value=(model,new)):
            result=pair.sale_captions(Mock(),items,[current],date(2027,1,1));self.assertIn('tidak berlaku pada tanggal ini',result[0][1]);self.assertEqual(result[1],(str(future),'PPN uji 12%'))

class PairStream(unittest.IsolatedAsyncioTestCase):
    async def test_form_scaffold_precedes_account_queries_and_has_unique_label_ids(self):
        from unittest.mock import patch,Mock
        from contextlib import nullcontext
        from starlette.requests import Request
        from app import pajak_web,web
        from test_pajak_stream import Markup
        active=(uuid4(),uuid4(),'fixture');db=Mock();identity=Mock();identity.execute.return_value.fetchone.return_value=('Perusahaan sintetis','operator@contoh.invalid',1)
        request=Request(dict(type='http',method='GET',scheme='https',server=('ppn-fixture.up.railway.app',443),path='/pajak/baru',query_string=b'',headers=[]))
        with patch.dict(__import__('os').environ,{'LAJUR_PAJAK_ENABLED':'1','LAJUR_PPN_PASANGAN_FIXTURE':'1'}),patch.object(web,'_session',return_value=active),patch.object(web.db,'identitas',return_value=nullcontext(identity)),patch.object(web,'_principal',return_value=nullcontext(db)),patch.object(pair,'ready',return_value=True),patch.object(pair,'family',return_value=None),patch.object(pair,'account_choices',return_value=dict(beli=[],jual=[]))as choices:
            response=pajak_web.baru(request);first=await anext(response.body_iterator);choices.assert_not_called();db.execute.assert_not_called()
            self.assertTrue(Markup(first).find('form',method='post'));self.assertTrue(Markup(first).find('select',name='akun_masukan',disabled=None))
            second=await anext(response.body_iterator);choices.assert_called_once();ids=[x['id']for _,x in Markup(first+second).elements if'id'in x];self.assertEqual(len(ids),len(set(ids)))

if __name__=='__main__':unittest.main()
