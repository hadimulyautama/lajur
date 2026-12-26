"""Purchase VAT display oracles and scoped form boundary; no database or posting."""
import sys, unittest, copy, re
from pathlib import Path
from uuid import uuid4
from html.parser import HTMLParser
from unittest.mock import patch
from contextlib import nullcontext
from types import SimpleNamespace
import psycopg
from starlette.datastructures import FormData
from urllib.parse import urlencode
from starlette.requests import Request
from fastapi import HTTPException
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pembelian_ppn60_web as tax, pembelian_web as ui


def snapshot():
    # Three products: recoverable VAT, nonrecoverable inclusive VAT, no VAT.
    return dict(kontrak_ppn=60,total=138200000,akun_utang=dict(kode='2101',nama='Utang pemasok'),item=[
        dict(produk='A',sku='A',nama='Bahan',jumlah='100',jumlah_dasar='100',satuan='kg',dasar='kg',nilai=100000000,nilai_input=100000000,nilai_dasar=100000000,ppn=11000000,bruto=111000000,mode_pajak='belum_termasuk',kredit_ppn='masukan',akun_pajak='1140',data_pajak=dict(tarif='11',mulai='2026-01-01',referensi_bukti='FP-A'),saldo=dict(jumlah='0',nilai=0),sesudah_jumlah='100',sesudah_nilai=100000000),
        dict(produk='B',sku='B',nama='Kemasan',jumlah='10',jumlah_dasar='10',satuan='pack',dasar='pack',nilai=22200000,nilai_input=22200000,nilai_dasar=20000000,ppn=2200000,bruto=22200000,mode_pajak='termasuk',kredit_ppn='persediaan',akun_pajak=None,data_pajak=dict(tarif='11',mulai='2026-01-01',referensi_bukti='FP-B'),saldo=dict(jumlah='0',nilai=0),sesudah_jumlah='10',sesudah_nilai=22200000),
        dict(produk='C',sku='C',nama='Lain',jumlah='5',jumlah_dasar='5',satuan='unit',dasar='unit',nilai=5000000,saldo=dict(jumlah='0',nilai=0),sesudah_jumlah='5',sesudah_nilai=5000000)])


def correction_case():
    before=snapshot();before['item']=before['item'][:1];before['total']=111000000
    before['item'][0]['saldo']=dict(jumlah='100',nilai=100000000)
    after=copy.deepcopy(before)
    item=after['item'][0];item.update(nilai=111000000,kredit_ppn='persediaan',akun_pajak=None,sesudah_nilai=111000000)
    return dict(inverse=before,pengganti=after)


class Controls(HTMLParser):
    def __init__(self,html):
        super().__init__();self.controls=[];self.feed(html)
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ('input','select','textarea') and 'name' in a:self.controls.append((tag,a))


class Presentation(unittest.TestCase):
    def test_totals_keep_inventory_vat_and_payable_separate(self):
        self.assertEqual(tax.totals(snapshot()),dict(persediaan=127200000,dasar=125000000,ppn=13200000,masukan=11000000,utang=138200000))
        html=tax.summary(snapshot())
        for value in ('Rp1.272.000,00','Rp1.250.000,00','Rp132.000,00','Rp110.000,00','Rp1.382.000,00'):self.assertIn(value,html)

    def test_unit_named_dasar_is_not_a_money_field(self):
        html=ui.impact(snapshot())
        self.assertIn('100 kg',html);self.assertIn('10 pack',html)
        self.assertIn('nilai persediaan Rp1.272.000,00 dan utang Rp1.382.000,00',html)
        self.assertNotIn('persediaan dan utang sebesar',html)

    def test_legacy_snapshot_still_renders_without_inventing_tax(self):
        s=dict(total=12345,item=[dict(nilai=12345,dasar='kg')])
        self.assertEqual(tax.summary(s),'')
        self.assertEqual(tax.item_snapshot(s['item'][0]),'<span class="purchase-tax-snapshot">Tanpa PPN</span>')
        self.assertEqual(tax.totals(s)['persediaan'],12345)

    def test_zero_rate_is_not_no_tax(self):
        s=snapshot();s['item']=s['item'][:1];s['item'][0]['ppn']=0;s['item'][0]['data_pajak']['tarif']='0'
        self.assertIn('tarif tersimpan 0%',tax.item_snapshot(s['item'][0]));self.assertIn('Ringkasan PPN',tax.summary(s))

    def test_historical_tax_values_not_recalculated(self):
        i=snapshot()['item'][1];i['data_pajak']['tarif']='99'
        html=tax.item_snapshot(i)
        self.assertIn('PPN: Rp22.000,00',html);self.assertIn('Nilai diisi: Rp222.000,00',html)
        self.assertIn('Neto: Rp200.000,00',html);self.assertIn('tarif tersimpan 99%',html)
        self.assertIn('01-01-2026',html)

    def test_stored_references_are_escaped(self):
        i=snapshot()['item'][0];i['data_pajak']['referensi_bukti']='<script>alert(1)</script>'
        self.assertNotIn('<script>',tax.item_snapshot(i));self.assertIn('&lt;script&gt;',tax.item_snapshot(i))

    def test_explicit_treatment_has_no_masukan_default(self):
        html=tax.item_row(dict(produk='',satuan='',jumlah='',nilai=''),1,{},ppn_ready=True)
        c=Controls(html);self.assertEqual([a['name']for _,a in c.controls],['produk','satuan','jumlah','nilai','mode_pajak','pajak_id','kredit_ppn'])
        self.assertIn('value="" selected>Pilih pencatatan PPN',html)
        self.assertNotIn('value="masukan" selected',html)
        self.assertNotIn('value="persediaan" selected',html)

    def test_entered_inclusive_value_and_tax_choice_retained(self):
        pid=str(uuid4());i=dict(produk='A',satuan='kg',jumlah='10',nilai='222000.00',mode_pajak='termasuk',pajak_id=pid,kredit_ppn='persediaan')
        html=tax.item_row(i,2,{},dict(items=[dict(value=pid,label='PPN Beli')]),ppn_ready=True)
        for value in ('value="222000.00"','value="termasuk" selected','value="persediaan" selected','value="'+pid+'" selected'):self.assertIn(value,html)

    def test_ppn_not_ready_does_not_block_legacy_controls(self):
        html=tax.item_row({},1,{},ppn_ready=False)
        self.assertIn('value="belum_termasuk" disabled',html)
        self.assertIn('PPN Pembelian belum aktif',html)
        self.assertNotIn('name="produk" disabled',html)
        self.assertIn('value="tanpa_pajak" selected',html)

    def test_scaffold_and_options_boolean_do_not_crash_or_invent_zero(self):
        values=dict(company=str(uuid4()),csrf='fixture',permintaan=str(uuid4()),asal='',fingerprint='',items=[{}])
        with patch.object(ui.gate,'writable',return_value=True):
            html=ui.editor(uuid4(),values,dict(ppn_siap=True,pajak=dict(items=[])),loading=True)
        self.assertIn('data-loading="1"',html);self.assertIn('fieldset disabled',html)
        self.assertIn('tanggal barang diterima dan tanggal faktur harus sama',html)
        self.assertIn('Referensi / bukti PPN',html);self.assertNotIn('Rp0,00',html)

    def test_uncertain_save_preserves_tax_controls_outside_disabled_fieldset(self):
        row=dict(produk='A',satuan='kg',jumlah='10',nilai='222000',mode_pajak='termasuk',pajak_id=str(uuid4()),kredit_ppn='persediaan')
        v=dict(company=str(uuid4()),csrf='fixture',permintaan=str(uuid4()),asal='',fingerprint='f'*64,items=[row])
        with patch.object(ui.gate,'writable',return_value=True):html=ui.editor(uuid4(),v,uncertain=True)
        recovery=html.split('</fieldset>',2)[-1]
        for k in ('mode_pajak','pajak_id','kredit_ppn'):self.assertIn('name="'+k+'" value="'+row[k]+'"',recovery)


class CorrectionAndConflict(unittest.TestCase):
    def test_same_payable_treatment_change_shows_all_three_deltas(self):
        root=correction_case();html=ui.impact(root,'ubah')
        expected={
            'persediaan':('Sumber<strong>Rp1.000.000,00','Pengganti<strong>Rp1.110.000,00','Selisih +Rp110.000,00'),
            'masukan':('Sumber<strong>Rp110.000,00','Pengganti<strong>Rp0,00','Selisih −Rp110.000,00'),
            'utang':('Sumber<strong>Rp1.110.000,00','Pengganti<strong>Rp1.110.000,00','Selisih Rp0,00 (tidak berubah)')}
        for key,phrases in expected.items():
            section=re.search('<section data-correction-metric="'+key+'">(.*?)</section>',html).group(1)
            for phrase in phrases:self.assertIn(phrase,section)

    def test_legacy_no_tax_correction_summary_is_unchanged(self):
        root=correction_case()
        for s in(root['inverse'],root['pengganti']):
            s.pop('kontrak_ppn');s['item'][0].pop('data_pajak')
        self.assertEqual(tax.correction_summary(root['inverse'],root['pengganti']),'')
        self.assertIn('Utang sumber Rp1.110.000,00 → pengganti Rp1.110.000,00',ui.impact(root,'ubah'))

    def test_nowait_conflict_is_a_definite_no_write_409(self):
        code,message=ui.problem(psycopg.errors.LockNotAvailable('synthetic lock'))
        self.assertEqual(code,409);self.assertEqual(message,'Master persediaan sedang diperbarui. Tidak ada perubahan disimpan; coba lagi.')
        from test_pembelian_web import data_for
        active=(uuid4(),uuid4(),'session')
        with patch.object(ui,'authorize',return_value=active),patch.object(ui.gate,'writable',return_value=True),patch.object(ui.web,'_principal',side_effect=lambda*a,**k:nullcontext(object())),patch.object(ui,'available',return_value=True),patch.object(ui.domain,'store',side_effect=psycopg.errors.LockNotAvailable('synthetic lock')),patch.object(ui.domain,'options',return_value={}),patch.object(ui,'response_page',side_effect=lambda title,body,session,code:SimpleNamespace(body=body,code=code)):
            result=ui.save(SimpleNamespace(),'baru',uuid4(),data_for('baru','simpan'))
        self.assertEqual(result.code,409);self.assertIn('data-uncertain="0"',result.body)
        self.assertNotIn('data-retry',result.body.split('</form>')[0]);self.assertIn(message,result.body)


class FormBoundary(unittest.IsolatedAsyncioTestCase):
    async def request(self,pairs):
        body=urlencode(pairs).encode();sent=False
        async def receive():
            nonlocal sent
            if sent:return dict(type='http.disconnect')
            sent=True;return dict(type='http.request',body=body,more_body=False)
        return Request(dict(type='http',method='POST',path='/pembelian/tagihan/simpan/baru/x',headers=[(b'content-type',b'application/x-www-form-urlencoded')]),receive)

    async def test_twenty_tax_rows_fit_scoped_purchase_boundary(self):
        pairs=[('header'+str(n),'')for n in range(13)]+[(key,'')for _ in range(20)for key in ('produk','satuan','jumlah','nilai','mode_pajak','pajak_id','kredit_ppn')]+[('aksi','hitung')]
        data=await ui.browser_form(await self.request(pairs));self.assertEqual(len(data.multi_items()),154)

    async def test_budget_remains_bounded(self):
        with self.assertRaises(HTTPException) as exc:await ui.browser_form(await self.request([('x','')]*171))
        self.assertEqual(exc.exception.status_code,422)

    async def test_shared_product_form_keeps_original_boundary(self):
        from app.produk_web import browser_form
        with self.assertRaises(HTTPException):await browser_form(await self.request([('x','')]*97))


if __name__=='__main__':unittest.main()
