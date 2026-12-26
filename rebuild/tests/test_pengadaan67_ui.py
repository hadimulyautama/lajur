"""Pure rendering/ASGI-form contracts; no database, browser or posting."""
import unittest,sys,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from unittest.mock import patch
from copy import deepcopy
from datetime import date
from html.parser import HTMLParser
from uuid import uuid4
from starlette.datastructures import FormData
from app import pengadaan67 as domain,pengadaan67_ui as ui,pembelian_navigasi67 as navigation


class Fields(HTMLParser):
    """Successful text/select fields, excluding disabled recovery copies/buttons."""
    def __init__(self,body):
        super().__init__();self.disabled=[];self.values=[];self.selection=None;self.area=None;self.buttons=[];self.forms=[];self.feed(re.sub('<template.*?</template>','',body,flags=re.S))  # A browser never submits template content.
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='form':self.forms.append(a)
        if tag=='fieldset':self.disabled.append('disabled'in a)
        enabled=not any(self.disabled)and'disabled'not in a
        if tag=='input'and enabled and a.get('name'):self.values.append((a['name'],a.get('value','')))
        if tag=='select':self.selection=dict(name=a.get('name'),enabled=enabled,first=None,selected=None)
        if tag=='option'and self.selection:
            if self.selection['first']is None:self.selection['first']=a.get('value','')
            if'selected'in a:self.selection['selected']=a.get('value','')
        if tag=='textarea':self.area=dict(name=a.get('name'),enabled=enabled,text='')
        if tag=='button'and enabled and a.get('name'):self.buttons.append((a['name'],a.get('value','')))
    def handle_data(self,data):
        if self.area:self.area['text']+=data
    def handle_endtag(self,tag):
        if tag=='fieldset':self.disabled.pop()
        if tag=='select'and self.selection:
            item=self.selection
            if item['enabled']and item['name']:self.values.append((item['name'],item['selected']if item['selected']is not None else item['first']or''))
            self.selection=None
        if tag=='textarea'and self.area:
            if self.area['enabled']and self.area['name']:self.values.append((self.area['name'],self.area['text']))
            self.area=None
    def submit(self,action='simpan'):return FormData([*self.values,('aksi',action)])


class Navigation(HTMLParser):
    """Inspect current destinations inside nav elements, never CSS/text matches."""
    def __init__(self,body):
        super().__init__();self.navs=[];self.stack=[];self.feed(body)
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='nav':
            node=dict(attrs=attrs,current=[]);self.navs.append(node);self.stack.append(node)
        if attrs.get('aria-current')=='page'and self.stack:self.stack[-1]['current'].append((tag,attrs))
    def handle_endtag(self,tag):
        if tag=='nav':self.stack.pop()


def fixture(count=1,*,kind='penawaran',mode='belum_ditetapkan'):
    values=domain.initial(uuid4(),'csrf',kind);supplier=str(uuid4());product=str(uuid4());tax=str(uuid4());version=str(uuid4())
    values['raw'].update(pemasok=supplier,tanggal='2026-12-08',berlaku_sampai='2026-12-31'if kind=='penawaran'else'',referensi='Referensi <contoh>',pesan='Catatan contoh')
    values['raw']['item']=[]
    for i in range(count):
        row=domain.blank_item();row.update(produk=product,produk_revisi='2',nama='Gabah <uji>',jumlah='2',satuan='karung',harga='250000',mode_pajak=mode)
        if mode in('termasuk','belum_termasuk'):row.update(pajak_id=tax,versi_pajak=version)
        values['raw']['item'].append(row)
    options=dict(pemasok=dict(items=[dict(value=supplier,label='Pemasok contoh')],more=False,page=1),produk=dict(items=[dict(value=product,label='GAB · Gabah <uji>',name='Gabah <uji>',revision='2',base='kg',default_price='10000',units=[dict(code='kg',label='Kilogram',rs='1',rd='1'),dict(code='karung',label='Karung',rs='1',rd='25')])],more=True,page=1),pajak=dict(items=[dict(value=tax,label='PPN contoh',version=version,rate='12',method='umum',**{'from':'2026-01-01','until':None})],more=False,page=1))
    return values,options


def snapshot(values):
    raw=deepcopy(values['raw']);items=[]
    for row in raw['item']:
        unknown=row['mode_pajak']=='belum_ditetapkan';taxed=row['mode_pajak']in('termasuk','belum_termasuk')
        items.append(dict(isian=row,jumlah_minor='50000000',produk_referensi=dict(id=row['produk'],revisi=2,sku='GAB',nama=row['nama'],dasar='kg',satuan='karung',rasio_satuan='1',rasio_dasar='25',jumlah_dasar='50'),komersial=dict(nilai_input='50000000',neto='50000000',ppn=None if unknown else'6000000'if taxed else'0',bruto='56000000'if taxed else'50000000',mode_pajak=row['mode_pajak'],data_pajak=dict(versi=row['versi_pajak'],tarif='12',tanggal='2026-12-08')if taxed else None,belum_ditetapkan=unknown)))
    return dict(isian=raw,pemasok=dict(nama='Pemasok contoh'),item=items,total_minor='56000000'if taxed else'50000000',estimasi_ppn='6000000'if taxed else'0',belum_ditetapkan=unknown,tujuan='stok',kontrak_komersial=67,kontrak=65)


def record(values):
    return dict(id=uuid4(),nomor='PP-2026-000001',jenis=values['jenis'],status='tercatat',revisi=1,versi=uuid4(),tanggal=date(2026,12,8),snapshot=snapshot(values),pesanan=None,versions=[])


class ProcurementUI(unittest.TestCase):
    def test_validation_names_the_operator_row_and_field_without_losing_control_binding(self):
        values,options=fixture();values['raw']['item'][0]['jumlah']='0'
        body=ui.editor(uuid4(),values,options,error='item.0.jumlah harus lebih dari nol.',field='item.0.jumlah')
        self.assertIn('Barang 1 — Jumlah harus lebih dari nol.',body)
        self.assertIn('name="item.0.jumlah" value="0" required aria-invalid="true"',body)
        self.assertEqual(Fields(body).submit()['item.0.jumlah'],'0')

    def test_editor_roundtrips_40_rows_into_real_parser(self):
        values,options=fixture(40);ident=uuid4();fields=Fields(ui.editor(ident,values,options));parsed=domain.parse(fields.submit())
        self.assertEqual(domain.normalize_input(parsed['raw']),domain.normalize_input(values['raw']));self.assertEqual(len(parsed['raw']['item']),40)
        self.assertEqual(fields.forms[0]['action'],'/pembelian/dokumen/'+str(ident)+'/simpan')
        self.assertEqual(len(fields.values),len(dict(fields.values)))
    def test_blank_row_is_the_server_row_and_only_offered_where_rows_may_change(self):
        values,options=fixture();blank=lambda body:re.findall('<template data-commercial-blank>(.*?)</template>',body,re.S)
        body=ui.editor(uuid4(),values,options);row,=blank(body);filled=Fields(body.replace('</form>',row.replace(ui.BLANK,'1')+'</form>',1))
        parsed=domain.parse(filled.submit())['raw']['item'];self.assertEqual(len(parsed),2);self.assertEqual({k:v for k,v in parsed[1].items()if k!='id'},{k:v for k,v in domain.blank_item().items()if k!='id'})
        self.assertEqual(blank(ui.editor(uuid4(),values,options,uncertain=True)),[])
        order,choices=fixture(kind='pesanan');source=record(order);source['snapshot']['asal_penawaran']=dict(id=str(uuid4()),versi=str(uuid4()),revisi=1)
        self.assertEqual(blank(ui.editor(source['id'],order,choices,source)),[])
    def test_unknown_tax_and_explicit_no_tax_remain_distinct(self):
        for mode in('belum_ditetapkan','tanpa_pajak','belum_termasuk','termasuk'):
            with self.subTest(mode=mode):
                values,options=fixture(mode=mode);parsed=domain.parse(Fields(ui.editor(uuid4(),values,options)).submit());self.assertEqual(parsed['raw']['item'][0]['mode_pajak'],mode)
    def test_uncertain_roundtrip_preserves_every_raw_field_and_nonce(self):
        values,options=fixture(2,mode='termasuk');values.update(fingerprint='a'*64);values['raw']['item'][0]['harga']='salah <angka>'
        body=ui.editor(uuid4(),values,options,uncertain=True);fields=Fields(body);parsed=domain.parse(fields.submit())
        self.assertEqual(parsed,values);self.assertEqual(len(fields.values),len(dict(fields.values)))
        self.assertNotIn('fetch(',body);self.assertIn('/pembelian/status/'+values['permintaan'],body)
    def test_field_error_preserves_invalid_input_and_marks_control(self):
        values,options=fixture();values['raw']['item'][0]['jumlah']='jumlah salah';body=ui.editor(uuid4(),values,options,error='Barang 1: periksa jumlah',field='item.0.jumlah')
        self.assertEqual(domain.parse(Fields(body).submit())['raw']['item'][0]['jumlah'],'jumlah salah')
        self.assertIn('aria-invalid="true" aria-describedby="document-error"',body);self.assertIn('role="alert"',body)
    def test_pickers_include_product_revision_units_and_price_without_executable_markup(self):
        values,options=fixture();body=ui.editor(uuid4(),values,options)
        for value in('data-kind="produk"','data-kind="pajak"','pilih_produk.0','pilih_pajak.0','data-commercial-unit','data-commercial-price-unit','produk_revisi','versi_pajak'):self.assertIn(value,body)
        self.assertNotIn('Gabah <uji>',body);self.assertIn('Gabah &lt;uji&gt;',body)
        self.assertNotIn('name="akun_',body);self.assertNotIn('name="gudang"',body)
    def test_source_order_locks_physical_fields_but_keeps_price_and_tax(self):
        values,options=fixture(kind='pesanan');r=record(values);r['snapshot']['asal_penawaran']=dict(id=str(uuid4()),versi=str(uuid4()),revisi=1)
        body=ui.editor(r['id'],values,options,r);parsed=domain.parse(Fields(body).submit())
        self.assertEqual(domain.normalize_input(parsed['raw']),domain.normalize_input(values['raw']));self.assertIn('Produk sumber tetap',body);self.assertNotIn('value="pilih_produk.0"',body)
        self.assertIn('value="tambah_baris" formnovalidate disabled',body)
    def test_conversion_posts_only_source_and_date_reference(self):
        original,options=fixture(mode='belum_termasuk');source=record(original);values=domain.initial(uuid4(),'csrf','pesanan');values.update(sumber=str(source['versi']));values['raw']=dict(tujuan='stok',tanggal='09-12-2026',referensi='PO referensi')
        for uncertain in(False,True):
            with self.subTest(uncertain=uncertain):
                fields=Fields(ui.conversion(source,uuid4(),values,uncertain=uncertain));parsed=domain.parse(fields.submit());self.assertEqual(parsed,values);self.assertFalse(any(k.startswith('item.')for k,v in fields.values))
    def test_conversion_shows_the_source_and_keeps_its_reference(self):
        original,_=fixture(mode='belum_termasuk');original['raw'].update(termin='30 hari');source=record(original);values=domain.initial(uuid4(),'csrf','pesanan');values.update(sumber=str(source['versi']))
        for day,late in(('2026-12-31',False),('2027-01-01',True)):
            values['raw']=dict(tujuan='stok',tanggal=day,referensi=source['snapshot']['isian']['referensi'])
            body=ui.conversion(source,uuid4(),values);parsed=domain.parse(Fields(body).submit())
            self.assertEqual(parsed['raw']['referensi'],'Referensi <contoh>');self.assertEqual('Masa berlaku Penawaran sudah lewat'in body,late)
            for text in('Pemasok contoh','Rp560.000','Berlaku sampai 31-12-2026','30 hari'):self.assertIn(text,body)
            self.assertIn('<a data-nav-cancel class="action secondary" href="/pembelian/dokumen/'+str(source['id'])+'">Batal',body)
    def test_ordered_quote_reads_the_same_in_list_and_detail(self):
        values,_=fixture();r=record(values);r.update(status='disetujui');self.assertIn('Buat Pemesanan',ui.detail(r))
        r['pesanan']=uuid4();body=ui.detail(r);self.assertIn('· '+ui.STATES['dipesan'],body);self.assertNotIn('Buat Pemesanan',body)
    def test_redrawn_form_marks_the_row_to_continue_with(self):
        values,options=fixture(2);self.assertIn('data-row-index="1" data-focus-row>',ui.editor(uuid4(),values,options,focus_row=1));self.assertNotIn('data-focus-row>',ui.editor(uuid4(),values,options))
    def test_action_has_one_reason_and_exact_control_envelope(self):
        values,options=fixture();r=record(values);values['alasan']='Salah penawaran'
        for name in('setujui','tolak','hapus','batal'):
            for uncertain in(False,True):
                fields=Fields(ui.action(r,name,values,uncertain=uncertain));self.assertEqual(len(fields.values),len(dict(fields.values)));self.assertEqual(dict(fields.values)['alasan'],values['alasan']);self.assertEqual(fields.buttons,[('aksi',name)])
    def test_detail_shows_frozen_ratios_and_commercial_tax_without_posting_actions(self):
        values,options=fixture(mode='belum_termasuk');r=record(values);body=ui.detail(r)
        for value in('50 kg','1 karung = 25 kg','Rp60.000','Rp560.000','Versi pajak tersimpan'):self.assertIn(value,body)
        for value in('Catat DP','Catat Penerimaan','Daftarkan Aset','name="akun_','/keuangan/'):self.assertNotIn(value,body)
    def test_detail_unknown_tax_is_not_presented_as_zero_or_final(self):
        values,options=fixture();body=ui.detail(record(values))
        self.assertIn('PPN belum ditetapkan',body);self.assertIn('Total sementara',body);self.assertIn('total ini belum final',body)
    def test_the_form_keeps_optional_fields_folded_until_they_are_used(self):
        values,options=fixture();raw=values['raw'];raw.update(nomor_pemasok='',termin='',referensi='',pesan='',berlaku_sampai='')
        folded=ui.editor(uuid4(),values,options);self.assertIn('data-optional-details><summary>',folded)
        for name in('nomor_pemasok','termin','referensi','pesan'):self.assertIn('name="'+name+'"',folded)
        raw['termin']='30 hari';self.assertIn('data-optional-details open><summary>',ui.editor(uuid4(),values,options))
    def test_row_subtotal_never_guesses(self):
        self.assertEqual(ui.subtotal(dict(jumlah='1,5',harga='1000')),ui.money(150000))
        for row in({},dict(jumlah='',harga='1'),dict(jumlah='x',harga='1'),dict(jumlah='0',harga='1'),dict(jumlah='NaN',harga='1')):self.assertEqual(ui.subtotal(row),'—')
    def test_order_link_replaces_conversion_when_source_is_used(self):
        values,options=fixture();r=record(values);r.update(status='disetujui',pesanan=uuid4());body=ui.detail(r)
        self.assertIn('Buka Pemesanan',body);self.assertNotIn('Buat Pemesanan',body);self.assertNotIn('>Ubah<',body);self.assertNotIn('>Hapus<',body)
    def test_shared_navigation_keeps_invoice_and_moves_payables_to_catalogue(self):
        flags={'LAJUR_RECEIVING_ENABLED':'0','LAJUR_PURCHASING69_ENABLED':'0','LAJUR_SUPPLIER_MONEY71_ENABLED':'0'}
        targets={'penawaran':'/pembelian?tab=penawaran','pemesanan':'/pembelian?tab=pemesanan','tagihan':'/pembelian/tagihan'}
        with patch('app.aset_gate62.enabled',return_value=True),patch.dict(navigation.os.environ,flags):
            for stage,target in targets.items():
                with self.subTest(stage=stage):
                    body=navigation.nav(stage);parsed=Navigation(body)
                    self.assertTrue(parsed.navs)
                    for nav in parsed.navs:self.assertEqual(len(nav['current']),1)
                    purchase=[nav for nav in parsed.navs if nav['attrs'].get('aria-label')=='Halaman Pembelian']
                    self.assertEqual(len(purchase),1)
                    tag,current=purchase[0]['current'][0]
                    self.assertEqual(tag,'a');self.assertEqual(current['data-purchase-stage'],stage);self.assertEqual(current['href'],target)
                    self.assertIn('Penawaran',body);self.assertIn('Pemesanan',body);self.assertIn('Tagihan',body);self.assertNotIn('Utang Pemasok',body)
            self.assertIn('href="/pembelian/tagihan"',navigation.nav('penawaran'));self.assertNotIn('href="/pembelian/utang"',navigation.nav('penawaran'))
            self.assertEqual(navigation.nav('utang'),'')
        from app.report_catalog_web import DESCRIPTORS
        self.assertEqual(next(row[4]for row in DESCRIPTORS if row[0]=='utang'),'/pembelian/utang')


    def test_lists_only_offer_their_own_document(self):
        for writable in (True,False):
            with patch('app.pembelian_gate.writable',return_value=writable):
                for kind,other in (('penawaran','pesanan'),('pesanan','penawaran')):
                    with self.subTest(kind=kind,writable=writable):
                        body=ui.listing_actions(kind)
                        self.assertEqual(body.count('<a '),1)
                        self.assertIn('/pembelian/baru?jenis='+kind,body);self.assertNotIn('jenis='+other,body)
                        self.assertNotIn('/pembelian/tagihan/baru',body)


if __name__=='__main__':unittest.main()
