"""Shipment UI transport and accounting distinctions, without database/browser claims."""
from copy import deepcopy
from datetime import datetime,timezone
from pathlib import Path
import sys,unittest
from types import SimpleNamespace
from uuid import uuid4
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pengiriman as domain,pengiriman_form as forms,pengiriman_tampilan as view,pengiriman_client as client
ACTOR,COMPANY,ORDER,SHIPMENT,LINE,PRODUCT,WAREHOUSE,KEY=(uuid4()for _ in range(8))
CSRF='s'*48

def order():
    master=dict(sku='GABAH-25',nama='Gabah kemasan 25 kg',satuan='karung',dasar='kg',rasio_satuan='1',rasio_dasar='25')
    raw=dict(id=str(LINE),produk=str(PRODUCT),produk_revisi='1',deskripsi='',jumlah='100',satuan='karung',harga='250000',diskon_jenis='persen',diskon='0',versi_ppn='')
    return dict(id=ORDER,nomor='PS-2026-000001',revisi=1,status='open',fulfilment={},snapshot=dict(pelanggan={'nama':'Pelanggan Contoh'},isian={'item':[raw]},item=[dict(id=str(LINE),master=master)]))

def values():
    value=forms.initial((ACTOR,COMPANY,'hash'),SimpleNamespace(cookies={'lajur_csrf':CSRF}),order(),item=str(LINE))
    value['raw'].update(tanggal='06-12-2026',jatuh_tempo='06-01-2027',gudang=str(WAREHOUSE),jumlah='60',akun_belum_tagih='1120',akun_pendapatan='4100',referensi='Surat jalan contoh')
    return value

def options():
    return dict(item=[dict(value=str(LINE),label='GABAH-25 · Gabah kemasan 25 kg')],gudang=[dict(value=str(WAREHOUSE),label='Gudang Contoh')],belum_tagih=[dict(value='1120',label='Piutang belum ditagih')],pendapatan=[dict(value='4100',label='Pendapatan penjualan')])

def snapshot():
    raw=deepcopy(values()['raw']);raw['serah_terima']='ya'
    return dict(isian=raw,pesanan=dict(id=str(ORDER),nomor='PS-2026-000001',revisi=1,pelanggan={'nama':'Pelanggan Contoh'}),item=dict(sku='GABAH-25',nama='Gabah kemasan 25 kg',satuan='karung',dasar='kg',dipesan='100',sudah_dikirim='0',sisa_sebelum='100',jumlah='60',jumlah_dasar='1500',sisa_sesudah='40',stok_sebelum={'jumlah':'2500','nilai':'2000000000'},stok_setelah_pembalik={'jumlah':'2500','nilai':'2000000000'},stok_sesudah={'jumlah':'1000','nilai':'800000000'},metode='FIFO',nilai=1500000000,pendapatan='4100',hpp=1200000000),dp_minor=200000000,belum_ditagih_minor=1500000000,total=1500000000,total_hpp=1200000000,jurnal=[dict(akun='1120',nama='Piutang belum ditagih',debit=1500000000,kredit=0),dict(akun='4100',nama='Pendapatan',debit=0,kredit=1500000000)])

def record():return dict(id=SHIPMENT,nomor='PG-2026-000001',revisi=1,aksi='buat',tanggal='2026-12-06',jumlah='60',referensi='Contoh',snapshot=snapshot(),jurnal_id=uuid4(),pembalik_id=None,can_edit=True,waktu=datetime.now(timezone.utc),pengguna_nama='Operator Contoh')

class ShipmentTransport(unittest.TestCase):
    def test_handover_is_never_checked_or_inferred_on_initial_form(self):
        value=values();html=view.editor(order(),SHIPMENT,value,options())
        self.assertIn('name="serah_terima" value="ya" required>',html)
        self.assertNotIn('name="serah_terima" value="ya" required checked',html)
        pairs=[(key,value[key])for key in forms.CONTROL]+list(value['raw'].items())
        pairs=[(key,val)for key,val in pairs if key!='serah_terima']
        parsed=forms.parse(FormData(pairs));self.assertEqual(parsed['raw']['serah_terima'],'')
        with self.assertRaises(domain.Invalid):domain.normalize_input(parsed['raw'])
        parsed['raw']['serah_terima']='ya';self.assertEqual(domain.normalize_input(parsed['raw'])['jumlah'],'60')

    def test_source_transport_rejects_duplicate_unknown_and_revision_tampering(self):
        value=values();pairs=[(key,value[key])for key in forms.CONTROL]+list(value['raw'].items())
        for bad in [pairs+[('pesanan',str(uuid4()))],pairs+[('harga','1')],[(key,('0'if key=='order_revisi'else val))for key,val in pairs],[(key,('on'if key=='serah_terima'else val))for key,val in pairs]]:
            with self.subTest(bad=bad[-1]),self.assertRaises(domain.Invalid):forms.parse(FormData(bad))

    def test_source_quantity_ratio_impact_and_dp_are_distinct(self):
        html=view.editor(order(),SHIPMENT,values(),options(),snap=snapshot())
        for expected in('100 karung','60 karung','1500 kg','40 karung','2500 kg','1000 kg','1 karung = 25 kg','FIFO','Rp 15.000.000,00','Rp 12.000.000,00','DP tercatat terpisah','Rp 2.000.000,00'):
            self.assertIn(expected,html)
        self.assertEqual(html.count('<form method="post"'),1)
        self.assertIn('Simpan Pengiriman</button>',html)
        self.assertNotIn('name="harga"',html)
        self.assertIn('tidak dipotong otomatis',html)
        self.assertNotIn('Rp 13.000.000,00',html)

    def test_edit_fixes_source_fields_and_preserves_original_input_snapshot(self):
        saved=record();value=forms.initial((ACTOR,COMPANY,'hash'),SimpleNamespace(cookies={'lajur_csrf':CSRF}),order(),saved)
        value['raw']['referensi']='Koreksi';self.assertEqual(saved['snapshot']['isian']['referensi'],'Surat jalan contoh')
        html=view.editor(order(),SHIPMENT,value,options(),snap=snapshot())
        for name in('tanggal','item','gudang','pesanan'):self.assertIn('type="hidden" name="'+name+'"',html)
        self.assertNotIn('name="gudang" required',html);self.assertNotIn('name="tanggal" type="text"',html)
        self.assertIn('name="jatuh_tempo" type="text" required',html)
        self.assertIn('Tanggal, pesanan, barang dan gudang tidak berubah',html)

    def test_loading_unknown_save_and_validation_are_accessible_without_false_metrics(self):
        loading=view.editor(order(),SHIPMENT,values(),options(),loading=True)
        self.assertNotIn('<form',loading);self.assertNotIn('name="jumlah"',loading)
        uncertain=view.editor(order(),SHIPMENT,values(),options(),uncertain=True)
        self.assertIn('<fieldset disabled>',uncertain);self.assertIn('/status/',uncertain)
        invalid=view.editor(order(),SHIPMENT,values(),options(),error='Jumlah salah',error_field='jumlah kirim')
        self.assertIn('aria-invalid="true" data-delivery-invalid',invalid)
        partial=view.impact({'item':{}});self.assertIn('Belum tersedia',partial);self.assertNotIn('Rp 0,00',partial)

    def test_wrong_record_delete_is_explicit_and_blocked_actions_do_not_submit(self):
        saved=record();html=view.confirm_delete(order(),saved,CSRF,str(COMPANY),KEY)
        self.assertIn('Ini bukan pencatatan retur',html)
        self.assertEqual(html.count('<form method="post"'),1);self.assertIn('DP tidak berubah',html)
        saved['can_edit']=False;saved['blocked_reason']='Ada transaksi persediaan berikutnya'
        blocked=view.confirm_delete(order(),saved,CSRF,str(COMPANY),KEY)
        self.assertNotIn('<form method="post"',blocked);self.assertIn(saved['blocked_reason'],blocked)
        detail=view.detail(order(),saved,[]);self.assertNotIn('Ubah Pengiriman</a>',detail);self.assertIn(saved['blocked_reason'],detail)

    def test_net_position_is_separate_from_frozen_shipment_and_never_dp_allocation(self):
        saved=record();saved['position']={'belum_ditagih_minor':100000,'dp_minor':150000,'neto_minor':-50000}
        html=view.detail(order(),saved,[])
        self.assertIn('Posisi saat ini untuk pesanan',html);self.assertIn('Posisi neto kewajiban',html);self.assertIn('Rp 500,00',html)
        self.assertIn('bukan saldo faktur, alokasi DP, atau jumlah yang harus dibayar',html)
        self.assertIn('Rp 15.000.000,00',html)
        positive=view.position({'belum_ditagih_minor':200000,'dp_minor':100000,'neto_minor':100000})
        self.assertIn('Posisi neto piutang',positive)
        zero=view.position({'belum_ditagih_minor':100000,'dp_minor':100000,'neto_minor':0})
        self.assertIn('Seimbang',zero)

    def test_actual_sql_stock_objects_show_quantity_and_value_not_serialized_dict(self):
        actual=snapshot();html=view.impact(actual)
        self.assertIn('2500 kg',html);self.assertIn('1000 kg',html)
        self.assertIn('Rp 20.000.000,00',html);self.assertIn('Rp 8.000.000,00',html)
        self.assertIn('Rp 15.000.000,00',html);self.assertNotIn('Rp 41,00',html)
        self.assertNotIn("&#x27;jumlah&#x27;",html);self.assertNotIn("{'jumlah'",html)
        actual['item']['stok_sesudah']={'jumlah':'0','nilai':'0'}
        zero=view.impact(actual);self.assertIn('0 kg',zero);self.assertIn('Rp 0,00',zero)
        actual['item']['stok_sesudah']={}
        absent=view.impact(actual);self.assertIn('Belum tersedia',absent)

    def test_actual_sql_correction_uses_original_source_and_separate_journal_legs(self):
        actual=snapshot();actual['sebelum']={'belum_ditagih_minor':1500000000,'dp_minor':200000000,'neto_minor':1300000000}
        actual['sumber_sebelumnya']={'id':str(uuid4()),'jumlah':'40','jumlah_dasar':'1000','nilai':1000000000,'hpp':800000000}
        actual['jurnal_balik']=[{'akun':'1120','nama':'Piutang belum ditagih','debit':0,'kredit':1000000000}]
        actual['jurnal_baru']=[{'akun':'1120','nama':'Piutang belum ditagih','debit':1500000000,'kredit':0}]
        actual['jurnal']=[{'akun':'UNTRUSTED_AGGREGATE_SENTINEL','nama':'Do not render combined duplicate-account legs','debit':0,'kredit':0}]
        html=view.impact(actual,editing=True)
        self.assertIn('40 karung',html);self.assertIn('1000 kg',html);self.assertIn('Rp 10.000.000,00',html)
        self.assertIn('Penyerahan asal sebelum perubahan',html);self.assertIn('Posisi pesanan sebelum perubahan',html)
        self.assertIn('Jurnal pembalik penyerahan asal',html);self.assertIn('Jurnal pengganti',html)
        self.assertNotIn('UNTRUSTED_AGGREGATE_SENTINEL',html)
        self.assertLess(html.index('Jurnal pembalik penyerahan asal'),html.index('Jurnal pengganti'))
        self.assertIn('snapshot.sumber_sebelumnya',client.SCRIPT)

    def test_escape_and_async_guards_do_not_trust_document_html(self):
        value=values();value['raw']['referensi']='<script>alert(1)</script>'
        html=view.editor(order(),SHIPMENT,value,options())
        self.assertNotIn('<script>alert(1)</script>',html);self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;',html)
        for expected in('AbortController','current!==epoch','main.dataset.company===company','if(sent){event.preventDefault();return;}','data-delivery-source-item'):
            self.assertIn(expected,client.SCRIPT)
        self.assertIn('delivery-cards',view.listing([record()],1,False))

class StoredJournalIdentity(unittest.TestCase):
    def test_actual_journal_number_visible_and_actions_near_heading(self):
        item=record();item['jurnal_id_nomor']='LJ-SJ-2026-77'
        html=view.detail(order(),item,[item])
        self.assertEqual(html.count('LJ-SJ-2026-77'),2)
        self.assertLess(html.index('Ubah Pengiriman'),html.index('Tanggal penyerahan'))
        self.assertEqual(html.count('Ubah Pengiriman'),1)

class ShippingListScaffold(unittest.TestCase):
    def test_filters_and_pager_visible_while_loading_without_false_empty_state(self):
        html=view.listing([],1,False,'PS-2026','',loading=True)
        self.assertIn('Filter Pengiriman',html)
        self.assertIn('data-list-paging',html)
        self.assertIn('Memuat Pengiriman',html)
        self.assertNotIn('Belum ada Pengiriman',html)

if __name__=='__main__':unittest.main()
