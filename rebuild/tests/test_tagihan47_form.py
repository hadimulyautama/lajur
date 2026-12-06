"""Native invoice transport and duplicate preparation; no database or writer."""
from copy import deepcopy
from datetime import date
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from uuid import UUID
from starlette.datastructures import FormData, UploadFile
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import tagihan47_form as form
from app import penjualan_kontrak47 as domain

COMPANY='10000000-0000-0000-0000-000000000001'
CUSTOMER='10000000-0000-0000-0000-000000000002'
ROOT='10000000-0000-0000-0000-000000000003'
REQUEST='10000000-0000-0000-0000-000000000004'
PRODUCT='20000000-0000-0000-0000-000000000001'
ITEM='30000000-0000-0000-0000-000000000001'
WAREHOUSE='40000000-0000-0000-0000-000000000001'
SHIPMENT='50000000-0000-0000-0000-000000000001'
FUND='60000000-0000-0000-0000-000000000001'
VERSION='70000000-0000-0000-0000-000000000001'
ACTIVE=(UUID(CUSTOMER),UUID(COMPANY))
REQUEST_OBJ=SimpleNamespace(cookies={'lajur_csrf':'csrf-token'})


def payload():
    raw=dict(csrf='csrf-token',company=COMPANY,permintaan=REQUEST,revisi='0',fingerprint='',aksi='simpan',
             pelanggan=CUSTOMER,tanggal='06-12-2026',jatuh_tempo='06-01-2027',termin='30 hari',referensi='',
             harga_termasuk_pajak='0',pesan='',mode='langsung',gudang=WAREHOUSE,akun_piutang='1201',
             alasan_penyesuaian='',tanggal_pajak='06-12-2026',kejadian_pajak='penyerahan')
    row=dict(id=ITEM,produk=PRODUCT,produk_revisi='1',deskripsi='Kemasan 25 kg',jumlah='60.000000',
             satuan='karung',harga='400000.00',diskon_jenis='persen',diskon='0',versi_ppn='',
             akun_pendapatan='4101',pengiriman='')
    raw.update({'item.0.'+key:value for key,value in row.items()})
    return raw


def record(linked=False):
    data=payload()
    if linked:
        data.update(mode='dari_pengiriman',gudang='',tanggal_pajak='',kejadian_pajak='')
        data['item.0.pengiriman']=SHIPMENT
        data.update({'dp.0.sumber':FUND,'dp.0.versi':VERSION,'dp.0.item':ITEM,'dp.0.jumlah':'500000'})
    return dict(id=ROOT,revisi=4,nomor='FB-2026-000004',status='lunas',jurnal='old-journal',
                snapshot={'isian':form.parse(FormData(data))['raw']},payments=['old-payment'])


class NativeInvoiceForm(unittest.TestCase):
    def test_commercial_columns_reused_without_status_or_draft_step(self):
        values=form.parse(FormData(payload()))
        self.assertNotIn('status',values)
        self.assertEqual(values['aksi'],'simpan')
        self.assertEqual(values['raw']['item'][0]['jumlah'],'60.000000')
        self.assertEqual(values['raw']['item'][0]['harga'],'400000.00')
        self.assertEqual(domain.normalize_invoice(values['raw'])['item'][0]['jumlah'],'60')
        self.assertEqual(values['raw']['akun_pendapatan'],[dict(item=ITEM,akun='4101')])

    def test_linked_source_amount_comes_from_same_quantity_control(self):
        data=payload();data.update(mode='dari_pengiriman',gudang='',tanggal_pajak='',kejadian_pajak='')
        data['item.0.pengiriman']=SHIPMENT
        data.update({'dp.0.sumber':FUND,'dp.0.versi':VERSION,'dp.0.item':ITEM,'dp.0.jumlah':'500000'})
        raw=form.parse(FormData(data))['raw']
        self.assertEqual(raw['sumber'],[dict(item=ITEM,pengiriman=SHIPMENT,jumlah='60.000000')])
        self.assertEqual(raw['alokasi_dp'],[dict(sumber=FUND,versi=VERSION,item=ITEM,jumlah='500000')])

    def test_duplicate_controls_and_items_rejected_without_shift(self):
        for key in ('csrf','permintaan','item.0.jumlah','item.0.pengiriman'):
            pairs=list(payload().items())+[(key,'other')]
            with self.subTest(key=key),self.assertRaises(domain.Invalid):form.parse(FormData(pairs))

    def test_missing_paired_item_fields_cannot_shift_rows(self):
        for key in ('item.0.jumlah','item.0.akun_pendapatan','item.0.pengiriman'):
            data=payload();del data[key]
            with self.subTest(key=key),self.assertRaises(domain.Invalid):form.parse(FormData(data))
        data={key.replace('item.0.','item.1.'):value for key,value in payload().items()}
        with self.assertRaises(domain.Invalid):form.parse(FormData(data))

    def test_dp_indices_and_fields_must_be_complete(self):
        for extra in ({'dp.0.sumber':FUND},
                      {'dp.1.sumber':FUND,'dp.1.versi':VERSION,'dp.1.item':ITEM,'dp.1.jumlah':'1'}):
            data=payload();data.update(extra)
            with self.subTest(extra=extra),self.assertRaises(domain.Invalid):form.parse(FormData(data))

    def test_unknown_financial_controls_and_uploads_rejected(self):
        for key,value in [('status','draf'),('hpp','0'),('total_minor','1'),
                          ('item.0.hpp','1'),('item.0.sumber_jumlah','60'),
                          ('nomor','FB-old'),('file',UploadFile(BytesIO(b''),filename='anything'))]:
            data=payload();data[key]=value
            with self.subTest(key=key),self.assertRaises(domain.Invalid):form.parse(FormData(data))

    def test_transport_keeps_invalid_user_text_key_and_fingerprint(self):
        data=payload();data.update(fingerprint='a'*64,referensi='Catatan tetap')
        data['item.0.jumlah']='salah ketik'
        result=form.parse(FormData(data))
        self.assertEqual(result['permintaan'],REQUEST)
        self.assertEqual(result['fingerprint'],'a'*64)
        self.assertEqual(result['raw']['item'][0]['jumlah'],'salah ketik')
        with self.assertRaises(domain.Invalid):domain.normalize_invoice(result['raw'])
        self.assertEqual(result['raw']['referensi'],'Catatan tetap')

    def test_malformed_control_types_versions_and_fingerprints_rejected(self):
        for key,value in [('csrf',''),('csrf','c'*513),('company','wrong'),('permintaan','wrong'),
                          ('revisi','-1'),('revisi','01'),('revisi','2147483647'),
                          ('aksi','hapus'),('fingerprint','A'*64),('harga_termasuk_pajak','true')]:
            data=payload();data[key]=value
            with self.subTest(key=key,value=value),self.assertRaises(domain.Invalid):form.parse(FormData(data))

    def test_absent_checkbox_false_but_missing_header_not_silently_filled(self):
        data=payload();del data['harga_termasuk_pajak']
        self.assertFalse(form.parse(FormData(data))['raw']['harga_termasuk_pajak'])
        data=payload();del data['akun_piutang']
        with self.assertRaises(domain.Invalid):form.parse(FormData(data))

    def test_all_40_rows_supported_but_41st_rejected(self):
        data=payload();row={key.removeprefix('item.0.'):value for key,value in data.items() if key.startswith('item.0.')}
        for index in range(1,40):
            data.update({'item.'+str(index)+'.'+key:value for key,value in row.items()})
            data['item.'+str(index)+'.id']=str(UUID(int=1000+index))
        for index in range(40):
            data.update({'dp.'+str(index)+'.sumber':FUND,'dp.'+str(index)+'.versi':VERSION,
                         'dp.'+str(index)+'.item':data['item.'+str(index)+'.id'],
                         'dp.'+str(index)+'.jumlah':'1'})
        parsed=form.parse(FormData(data))
        self.assertEqual(len(parsed['raw']['item']),40)
        self.assertEqual(len(parsed['raw']['alokasi_dp']),40)
        self.assertEqual(len(data),form.MAX_CONTROLS-len(form.OPTIONAL_CREATE_CONTROL))
        data.update({'item.40.'+key:value for key,value in row.items()})
        with self.assertRaises(domain.Invalid):form.parse(FormData(data))

    def test_initial_is_a_fresh_unsaved_model_without_status(self):
        first=form.initial(ACTIVE,REQUEST_OBJ);second=form.initial(ACTIVE,REQUEST_OBJ)
        self.assertNotEqual(first['ident'],second['ident'])
        self.assertNotEqual(first['permintaan'],second['permintaan'])
        self.assertEqual(first['revisi'],'0');self.assertEqual(first['fingerprint'],'')
        self.assertEqual(first['raw']['tanggal'],date.today().isoformat())
        self.assertEqual(first['raw']['alokasi_dp'],[]);self.assertEqual(first['raw']['sumber'],[])
        self.assertNotIn('status',first)

    def test_edit_keeps_source_ids_and_revision_without_mutating_record(self):
        source=record(linked=True);before=deepcopy(source)
        result=form.initial(ACTIVE,REQUEST_OBJ,source)
        self.assertEqual(result['ident'],ROOT);self.assertEqual(result['revisi'],'4')
        self.assertEqual(result['raw']['sumber'][0]['pengiriman'],SHIPMENT)
        result['raw']['item'][0]['jumlah']='1'
        self.assertEqual(source,before)

    def test_duplicate_is_new_direct_invoice_without_source_dp_paid_identity(self):
        source=record(linked=True);before=deepcopy(source)
        result=form.initial(ACTIVE,REQUEST_OBJ,source,duplicate=True)
        self.assertNotEqual(result['ident'],ROOT);self.assertNotEqual(result['permintaan'],REQUEST)
        self.assertEqual(result['revisi'],'0');self.assertEqual(result['fingerprint'],'')
        raw=result['raw'];self.assertEqual(raw['mode'],'langsung');self.assertEqual(raw['gudang'],'')
        self.assertEqual(raw['sumber'],[]);self.assertEqual(raw['alokasi_dp'],[])
        self.assertNotEqual(raw['item'][0]['id'],ITEM)
        self.assertEqual(raw['akun_pendapatan'][0]['item'],raw['item'][0]['id'])
        self.assertEqual(raw['tanggal'],date.today().isoformat())
        self.assertEqual(raw['tanggal_pajak'],raw['tanggal'])
        self.assertEqual(raw['kejadian_pajak'],'penyerahan')
        self.assertEqual(set(result),{'ident','csrf','company','permintaan','revisi','fingerprint','aksi','mode_aksi','alasan_koreksi','raw'})
        self.assertNotIn('old-journal',repr(result));self.assertNotIn('old-payment',repr(result))
        self.assertNotIn('FB-2026-000004',repr(result));self.assertNotIn('lunas',repr(result))
        self.assertEqual(source,before)

    def test_explicit_edit_mode_handles_legacy_revision_zero(self):
        source=record();source['revisi']=0
        initial=form.initial(ACTIVE,REQUEST_OBJ,source)
        self.assertEqual(initial['mode_aksi'],'ubah')
        self.assertEqual(initial['revisi'],'0')
        self.assertEqual(initial['alasan_koreksi'],'')
        created=form.initial(ACTIVE,REQUEST_OBJ)
        duplicated=form.initial(ACTIVE,REQUEST_OBJ,source,duplicate=True)
        self.assertEqual(created['mode_aksi'],'buat')
        self.assertEqual(duplicated['mode_aksi'],'buat')
        self.assertEqual(duplicated['alasan_koreksi'],'')

    def test_edit_mode_and_reason_are_controls_not_business_payload(self):
        data=payload();data.update(mode_aksi='ubah',alasan_koreksi='Akun penjualan salah pilih')
        result=form.parse(FormData(data))
        self.assertEqual(result['mode_aksi'],'ubah')
        self.assertEqual(result['revisi'],'0')
        self.assertEqual(result['alasan_koreksi'],data['alasan_koreksi'])
        self.assertNotIn('mode_aksi',result['raw'])
        self.assertNotIn('alasan_koreksi',result['raw'])
        self.assertEqual(set(result['raw']),domain.INVOICE_FIELDS)
        self.assertEqual(form.parse(FormData(payload()))['mode_aksi'],'buat')

    def test_invalid_action_mode_or_edit_reason_rejected(self):
        for mode,reason in [('hapus','alasan'),('unknown','alasan'),('ubah',''),('ubah','   '),
                            ('ubah','x'*1001),('ubah','alasan\x00'),('buat','Ini bukan koreksi')]:
            data=payload();data.update(mode_aksi=mode,alasan_koreksi=reason)
            with self.subTest(mode=mode,reason=reason),self.assertRaises(domain.Invalid):form.parse(FormData(data))
        data=payload();data.update(mode_aksi='ubah',alasan_koreksi='Baris pertama\nBaris kedua')
        self.assertEqual(form.parse(FormData(data))['alasan_koreksi'],data['alasan_koreksi'])

    def test_duplicate_without_writer_can_be_discarded_without_any_mutation(self):
        source=record();before=deepcopy(source)
        draft=form.initial(ACTIVE,REQUEST_OBJ,source,duplicate=True)
        draft['raw']['item'][0]['harga']='1'
        del draft
        self.assertEqual(source,before)


if __name__=='__main__':unittest.main()
