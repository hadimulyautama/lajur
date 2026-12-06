"""Receipt/return native-form contracts and safe action presentation only."""
from copy import deepcopy
from pathlib import Path
from decimal import Decimal
import shutil
import subprocess
import sys
import unittest
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import tagihan47_aksi as actions,penjualan_kontrak47 as domain
from test_tagihan47_tampilan import Controls
from test_tagihan47_detail import record,ROOT,ITEM_A,ITEM_B,SHIPMENT

COMPANY='40000000-0000-0000-0000-000000000001'
REQUEST='40000000-0000-0000-0000-000000000002'
ACTION='40000000-0000-0000-0000-000000000003'
WAREHOUSE='50000000-0000-0000-0000-000000000001'
BASE='/penjualan/barang/'+ROOT


def controls():
    return dict(csrf='csrf-token',company=COMPANY,permintaan=REQUEST,revisi='0',fingerprint='',aksi='simpan')


def receipt():
    values=controls();values.update(tanggal='15-12-2026',rekening='1101',jumlah='30000',referensi='R-1',
        **{'alokasi.0.item':ITEM_B,'alokasi.0.jumlah':'30000'})
    return values


def returned(tax=False):
    values=controls();values.update(tanggal='15-12-2026',alasan='Barang benar-benar kembali',akun_kredit='2106',
        referensi_pajak='Nota retur eksternal'if tax else'',tanggal_pajak='15-12-2026'if tax else'',
        **{'item.0.sumber':SHIPMENT,'item.0.jumlah':'1.000000','item.0.gudang':WAREHOUSE,'item.0.kondisi':'layak_jual'})
    if tax:values['dokumen_pajak_sah']='1'
    return values


def model(payload,kind):
    values=(actions.parse_receipt if kind=='receipt'else actions.parse_return)(FormData(payload))
    values.update(action_url=BASE+'/'+kind+'/'+ACTION+'/simpan',preview_url=BASE+'/'+kind+'/'+ACTION+'/pratinjau',
                  cancel_url=BASE,status_url=BASE+'/status/'+REQUEST)
    return values


def options():
    return dict(rekening=[dict(value='1101',label='Bank A')],kredit=[dict(value='2106',label='Kredit Pelanggan')],
                sumber=[dict(value=SHIPMENT,label='Penyerahan SJ-2026-1 / Barang B')],
                gudang=[dict(value=WAREHOUSE,label='Gudang penerima')])


class ActionForms(unittest.TestCase):
    def test_receipt_roundtrip_keeps_explicit_target_item_amount_and_request(self):
        value=model(receipt(),'receipt')
        html=actions.receipt_editor(ACTION,value,record(),options(),writable=True)
        parsed=actions.parse_receipt(FormData(Controls(html).pairs))
        self.assertEqual(domain.normalize_receipt(parsed['raw']),domain.normalize_receipt(value['raw']))
        self.assertEqual(parsed['permintaan'],REQUEST)
        self.assertEqual(parsed['raw']['alokasi_item'],[dict(item=ITEM_B,jumlah='30000')])

    def test_return_roundtrip_includes_fiscal_statement_boolean(self):
        for tax in(False,True):
            value=model(returned(tax),'return')
            html=actions.return_editor(ACTION,value,record(),options(),writable=True)
            parsed=actions.parse_return(FormData(Controls(html).pairs))
            self.assertEqual(domain.normalize_return(parsed['raw']),domain.normalize_return(value['raw']))
            self.assertIs(parsed['raw']['dokumen_pajak_sah'],tax)
            self.assertIn('Pengembalian uang',html)

    def test_corrupt_paired_arrays_and_untrusted_financial_keys_rejected(self):
        for kind,original,parser in [('receipt',receipt(),actions.parse_receipt),('return',returned(),actions.parse_return)]:
            prefix='alokasi.0.'if kind=='receipt'else'item.0.'
            key=prefix+'jumlah';missing=original.copy();del missing[key]
            duplicate=list(original.items())+[(key,'10')]
            shifted={name.replace(prefix,prefix.replace('.0.','.1.')):value for name,value in original.items()}
            for pairs in(missing,duplicate,shifted):
                with self.subTest(kind=kind,pairs=pairs),self.assertRaises(domain.Invalid):parser(FormData(pairs))
            for name in('jurnal','hpp','ppn_minor','pelaku','sisa_minor'):
                bad=original.copy();bad[name]='1'
                with self.subTest(kind=kind,name=name),self.assertRaises(domain.Invalid):parser(FormData(bad))

    def test_malformed_controls_or_nonboolean_tax_choice_rejected(self):
        for key,value in [('company','wrong'),('permintaan','wrong'),('csrf',''),('revisi','01'),
                          ('revisi','2147483647'),('aksi','hapus'),('fingerprint','A'*64)]:
            raw=receipt();raw[key]=value
            with self.subTest(key=key),self.assertRaises(domain.Invalid):actions.parse_receipt(FormData(raw))
        raw=returned();raw['dokumen_pajak_sah']='true'
        with self.assertRaises(domain.Invalid):actions.parse_return(FormData(raw))

    def test_invalid_input_text_is_preserved_until_domain_validation(self):
        raw=receipt();raw['jumlah']='salah';raw['fingerprint']='a'*64
        parsed=actions.parse_receipt(FormData(raw))
        self.assertEqual(parsed['raw']['jumlah'],'salah')
        self.assertEqual(parsed['fingerprint'],'a'*64)
        with self.assertRaises(domain.Invalid):domain.normalize_receipt(parsed['raw'])

    def test_ordered_proposal_only_offered_on_new_multiitem_receipt(self):
        value=model(receipt(),'receipt');doc=record()
        new=Controls(actions.receipt_editor(ACTION,value,doc,options(),writable=True))
        self.assertTrue(any('data-action47-fill'in button for button in new.buttons))
        value['revisi']='1'
        edited=actions.receipt_editor(ACTION,value,doc,options(),writable=True)
        self.assertFalse(any('data-action47-fill'in button for button in Controls(edited).buttons))
        self.assertIn('type="hidden" name="tanggal" value="15-12-2026"',edited)
        self.assertEqual(actions.parse_receipt(FormData(Controls(edited).pairs))['raw']['alokasi_item'],value['raw']['alokasi_item'])
        doc['item']=doc['item'][1:];value['revisi']='0'
        single=Controls(actions.receipt_editor(ACTION,value,doc,options(),writable=True))
        self.assertFalse(any('data-action47-fill'in button for button in single.buttons))

    def test_missing_unsafe_urls_or_write_gate_leave_save_disabled(self):
        for change in(dict(action_url='https://outside.test/save'),dict(preview_url='javascript:alert(1)'),
                      dict(action_url=''),dict(writable=False)):
            value=model(receipt(),'receipt');value['fingerprint']='a'*64
            writable=change.get('writable',True);value.update({k:v for k,v in change.items()if k!='writable'})
            html=actions.receipt_editor(ACTION,value,record(),options(),snapshot={'total_minor':3000000},writable=writable)
            save=next(button for button in Controls(html).buttons if'data-action47-save'in button)
            self.assertIn('disabled',save)
            self.assertIn('data-ready="0"',html)

    def test_skeleton_never_owns_names_form_or_client_script(self):
        for renderer,kind,payload in[(actions.receipt_editor,'receipt',receipt()),(actions.return_editor,'return',returned())]:
            html=renderer(ACTION,model(payload,kind),loading=True)
            self.assertIn('aria-busy="true"',html)
            self.assertNotIn('name=',html);self.assertNotIn('<form',html);self.assertNotIn('<script',html)

    def test_uncertain_result_keeps_nonce_and_recovery_link(self):
        value=model(receipt(),'receipt');value['fingerprint']='a'*64
        html=actions.receipt_editor(ACTION,value,record(),options(),writable=True,uncertain=True)
        self.assertIn('data-uncertain="1"',html)
        self.assertIn('type="hidden" name="permintaan" value="'+REQUEST+'"',html)
        self.assertIn('href="'+value['status_url']+'"',html)
        self.assertIn('<fieldset disabled>',html)

    def test_credit_and_ar_not_netted_or_unknown_values_filled_with_zero(self):
        snap=dict(total_minor=3000000,rekening=dict(nama='Bank A'),
                  sebelum=dict(sisa_minor=11100000,kredit_minor=3000000),
                  sesudah=dict(sisa_minor=8100000,kredit_minor=3000000))
        html=actions.receipt_impact(snap)
        self.assertIn('Rp 111.000,00',html);self.assertIn('Rp 30.000,00',html)
        self.assertIn('Kredit pelanggan setelah',html)
        self.assertIn('Belum tersedia',actions.receipt_impact(dict(total_minor=1)))
        returned_html=actions.return_impact(dict(total_minor=11100000,ppn_minor=0,total_hpp_minor=7000000,
                                                kurang_piutang_minor=8100000,kredit_pelanggan_minor=3000000))
        self.assertIn('Rp 70.000,00',returned_html)
        self.assertIn('Rp 81.000,00',returned_html);self.assertIn('Rp 30.000,00',returned_html)
        self.assertIn('tidak mengubah kas/bank',returned_html)

    def test_render_escapes_messages_and_does_not_mutate_values(self):
        value=model(returned(),'return');value['raw']['alasan']='</textarea><script>alert(1)</script>'
        doc=record();doc['item'][0]['sisa_minor']=Decimal('123.00')
        before=deepcopy((value,doc))
        html=actions.return_editor(ACTION,value,doc,options(),writable=True,error='<img src=x>')
        self.assertNotIn('<script>alert(1)</script>',html)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;',html)
        self.assertIn('&lt;img src=x&gt;',html)
        self.assertEqual((value,doc),before)

    def test_allocation_raw_is_not_a_new_cash_receipt(self):
        data=controls();data.update(tanggal='15-12-2026',referensi='Diperhitungkan',
            sumber_dana=SHIPMENT,versi_dana=ACTION,
            **{'alokasi.0.item':ITEM_B,'alokasi.0.jumlah':'30000'})
        value=actions.parse_allocation(FormData(data))
        self.assertEqual(set(value['raw']),{'tanggal','referensi','alokasi_item'})
        self.assertEqual(value['sumber_dana'],SHIPMENT);self.assertEqual(value['versi_dana'],ACTION)
        self.assertEqual(value['raw']['alokasi_item'],[dict(item=ITEM_B,jumlah='30000')])
        for key in('rekening','jumlah'):
            bad=data.copy();bad[key]='1'
            with self.subTest(key=key),self.assertRaises(domain.Invalid):actions.parse_allocation(FormData(bad))
        with self.assertRaises(domain.Invalid):actions.parse_allocation(FormData(list(data.items())+[('sumber_dana',ROOT)]))

    def test_allocation_editor_preserves_registry_source_and_exact_version(self):
        data=controls();data.update(tanggal='15-12-2026',referensi='',sumber_dana=SHIPMENT,versi_dana=ACTION,
            **{'alokasi.0.item':ITEM_B,'alokasi.0.jumlah':'30000'})
        value=actions.parse_allocation(FormData(data));value.update(action_url=BASE+'/alokasi/'+ACTION+'/simpan',
            preview_url=BASE+'/alokasi/'+ACTION+'/pratinjau',cancel_url=BASE)
        opts=options();opts['dp']=[dict(value=SHIPMENT,label='DPJ-2026-1',data=dict(versi=ACTION,tersedia_minor=3000000))]
        html=actions.allocation_editor(ACTION,value,record(),opts,writable=True)
        parsed=actions.parse_allocation(FormData(Controls(html).pairs))
        self.assertEqual(parsed['raw'],value['raw']);self.assertEqual(parsed['sumber_dana'],SHIPMENT)
        self.assertEqual(parsed['versi_dana'],ACTION)
        self.assertNotIn('rekening',dict(Controls(html).pairs))
        self.assertIn('Tidak menerima kas baru',html)

    def test_refund_raw_has_typed_liability_source_and_no_free_account(self):
        data=controls();data.update(tanggal='15-12-2026',referensi='Refund',sumber=SHIPMENT,versi=ACTION,
            jenis_sumber='retur',rekening='1101',jumlah='30000')
        value=actions.parse_refund(FormData(data))
        self.assertEqual(domain.normalize_refund(value['raw'])['jumlah'],'30000')
        self.assertEqual(value['jenis_sumber'],'retur')
        data['jenis_sumber']='saldo_bebas'
        with self.assertRaises(domain.Invalid):actions.parse_refund(FormData(data))
        data['jenis_sumber']='dp';data['akun_debit']='2106'
        with self.assertRaises(domain.Invalid):actions.parse_refund(FormData(data))

    def test_refund_editor_roundtrip_does_not_create_return_or_move_item_payment(self):
        data=controls();data.update(tanggal='15-12-2026',referensi='Refund',sumber=SHIPMENT,versi=ACTION,
            jenis_sumber='retur',rekening='1101',jumlah='30000')
        value=actions.parse_refund(FormData(data));value.update(action_url=BASE+'/refund/'+ACTION+'/simpan',
            preview_url=BASE+'/refund/'+ACTION+'/pratinjau',cancel_url=BASE,source_label='RJ-2026-1')
        html=actions.refund_editor(ACTION,value,record(),options(),writable=True)
        parsed=actions.parse_refund(FormData(Controls(html).pairs))
        self.assertEqual(domain.normalize_refund(parsed['raw']),domain.normalize_refund(value['raw']))
        self.assertEqual(parsed['jenis_sumber'],'retur')
        self.assertIn('Kredit dari retur barang',html)
        self.assertFalse(any('data-action47-add'in button for button in Controls(html).buttons))
        self.assertIn('Penerimaan uang dan retur sebelumnya tetap tercatat',html)

    def test_allocation_and_refund_impacts_leave_unknown_remaining_as_unknown(self):
        html=actions.allocation_impact(dict(sumber=dict(tersedia_minor=5000000),total_minor=3000000,
              sesudah=dict(tersedia_minor=2000000,sisa_minor=8100000)))
        self.assertIn('Rp 50.000,00',html);self.assertIn('Rp 30.000,00',html)
        self.assertIn('Rp 20.000,00',html);self.assertIn('bukan penerimaan uang baru',html)
        html=actions.refund_impact(dict(total_minor=3000000,sebelum=dict(tersedia_minor=5000000),sesudah=dict(tersedia_minor=2000000)))
        self.assertIn('Rp 30.000,00',html);self.assertIn('tidak menerima stok',html.lower())
        self.assertIn('Belum tersedia',actions.refund_impact(dict(total_minor=1)))

    def test_advance_transport_uses_order_items_and_raw_advance_contract(self):
        data=receipt();data.update(pesanan=SHIPMENT,order_revisi='2',akun_uang_muka='2105')
        parsed=actions.parse_advance(FormData(data))
        self.assertEqual(set(parsed['raw']),domain.ADVANCE_FIELDS)
        self.assertEqual(parsed['pesanan'],SHIPMENT);self.assertEqual(parsed['order_revisi'],'2')
        self.assertEqual(parsed['raw']['alokasi_item'],[dict(item=ITEM_B,jumlah='30000')])
        self.assertEqual(domain.normalize_advance(parsed['raw'])['akun_uang_muka'],'2105')
        self.assertNotIn('pesanan',parsed['raw'])
        for key,value in [('order_revisi','0'),('order_revisi','2147483647'),('pesanan','wrong')]:
            invalid=data.copy();invalid[key]=value
            with self.subTest(key=key),self.assertRaises(domain.Invalid):actions.parse_advance(FormData(invalid))
        with self.assertRaises(domain.Invalid):actions.parse_advance(FormData(list(data.items())+[('pesanan',ROOT)]))

    def test_advance_editor_binds_order_capacity_without_inventing_receivable(self):
        data=receipt();data.update(pesanan=SHIPMENT,order_revisi='2',akun_uang_muka='2105')
        value=actions.parse_advance(FormData(data));value.update(action_url='/penjualan/pemesanan/'+SHIPMENT+'/dp/'+ACTION+'/simpan',
            preview_url='/penjualan/pemesanan/'+SHIPMENT+'/dp/'+ACTION+'/pratinjau',cancel_url='/penjualan/pemesanan/'+SHIPMENT)
        order_record=dict(order=dict(id=SHIPMENT,revisi=2,nomor='PS-2026-1',pelanggan_label='Pelanggan A'),
            item=[dict(id=ITEM_A,nama='Item pesanan A',sisa_minor=0),dict(id=ITEM_B,nama='Item pesanan B',sisa_minor=3000000)])
        opts=options();opts['uang_muka']=[dict(value='2105',label='Uang Muka Pelanggan')]
        before=deepcopy((value,order_record))
        html=actions.advance_editor(ACTION,value,order_record,opts,writable=True)
        parsed=actions.parse_advance(FormData(Controls(html).pairs))
        self.assertEqual(domain.normalize_advance(parsed['raw']),domain.normalize_advance(value['raw']))
        self.assertEqual(parsed['pesanan'],SHIPMENT)
        self.assertIn('Terima Uang Muka',html);self.assertIn('Pemesanan PS-2026-1',html)
        self.assertIn('Item pesanan',html);self.assertIn('Pembagian DP per item pesanan',html)
        self.assertIn('data-ready="1"',html)
        self.assertEqual((value,order_record),before)
        self.assertIn('kapasitas DP tiap item pesanan',html)
        self.assertNotIn('Sisa piutang</dt>',html)

    def test_advance_impact_uses_server_vat_split_and_is_not_invoice_receipt(self):
        snap=dict(total_minor=33300000,neto_minor=30000000,ppn_minor=3300000,akun_kas='1101',akun_uang_muka='2105',
                  atribusi=[dict(item=ITEM_B,total_minor=33300000,neto_minor=30000000,ppn_minor=3300000)])
        html=actions.advance_impact(snap,dict(item=[dict(id=ITEM_B,nama='Item pesanan B',sisa_minor=33300000)]))
        self.assertIn('Rp 333.000,00',html);self.assertIn('Rp 300.000,00',html);self.assertIn('Rp 33.000,00',html)
        self.assertIn('Item pesanan B',html)
        self.assertIn('belum mengurangi stok atau membentuk pendapatan/piutang',html)

    def test_advance_url_guard_only_accepts_supplied_sales_routes(self):
        data=receipt();data.update(pesanan=SHIPMENT,order_revisi='2',akun_uang_muka='2105')
        value=actions.parse_advance(FormData(data));value.update(action_url='/jurnal/'+ROOT,preview_url='/jurnal/'+ROOT)
        html=actions.advance_editor(ACTION,value,dict(order=dict(nomor='PS-2026-1')),options(),writable=True)
        self.assertIn('data-ready="0"',html)
        self.assertNotIn('action="/jurnal/',html)

    def test_client_javascript_parses_without_execution_or_network(self):
        node=shutil.which('node')
        if not node:self.skipTest('Node runtime unavailable')
        result=subprocess.run([node,'--check'],input=actions.SCRIPT.removeprefix('<script>').removesuffix('</script>'),
                              text=True,capture_output=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)


if __name__=='__main__':unittest.main()
