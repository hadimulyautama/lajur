"""Shipment detail-to-invoice action over canonical53 quota, no database/browser."""
from contextlib import contextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import Mock,patch
from uuid import uuid4,UUID
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pengiriman_read as reads,pengiriman_web as screen,pengiriman_tampilan as view
from app import penjualan47_api as api
from test_pengiriman_tampilan import record,order


class Connection:
    def __init__(self):self.entered=0;self.exits=[];self.calls=[]
    @contextmanager
    def transaction(self):
        self.entered+=1
        try:yield
        except Exception as error:self.exits.append(type(error));raise
        else:self.exits.append(None)
    def execute(self,query,params=None):
        self.calls.append((query,params))
        raise AssertionError('No manual query or write should be made by the CTA helper')


def saved():
    value=record();value['versi_id']=uuid4();value['pesanan_id']=order()['id']
    return value


def details(value,quantity='40'):
    return dict(pengiriman=[dict(id=str(value['versi_id']),akar=str(value['id']),jumlah_tersisa=quantity)])


class AlreadyBilled(reads.psycopg.errors.TooManyRows):
    @property
    def diag(self):return SimpleNamespace(message_primary='Pengiriman yang dipilih sudah ditagih seluruhnya')


class ShippingInvoiceCTA(unittest.TestCase):
    def test_reader_selects_actual_version_separate_from_root_identity(self):
        self.assertTrue(reads.FIELDS.endswith(',v.id'))
        self.assertEqual(reads.KEYS[-1],'versi_id')
        row=[None]*len(reads.KEYS);row[0]=uuid4();row[-1]=uuid4()
        value=reads._record(row)
        self.assertNotEqual(value['id'],value['versi_id'])
        self.assertEqual(value['versi_id'],row[-1])

    def test_current_available_quota_uses_exact_version_official_read_in_savepoint(self):
        value=saved();connection=Connection()
        with patch.object(reads,'tax_successor_ready',return_value=True),patch.object(api,'request',return_value=details(value,'40.5'))as request:
            reads.invoice_action(connection,value)
        self.assertIs(value['can_create_invoice'],True)
        self.assertEqual(value['create_invoice_version'],str(value['versi_id']))
        self.assertNotEqual(value['create_invoice_version'],str(value['id']))
        self.assertEqual(value['invoice_quantity_remaining'],'40.5')
        request.assert_called_once_with(connection,'rincian_sumber_tagihan53',dict(ids=[value['versi_id']]))
        self.assertEqual(connection.entered,1);self.assertEqual(connection.exits,[None]);self.assertEqual(connection.calls,[])

    def test_historical_deleted_or_gate_closed_do_not_call_source_api(self):
        for change,ready in[(dict(historical=True),True),(dict(aksi='hapus'),True),({},False)]:
            value=saved();value.update(change)
            with self.subTest(change=change,ready=ready),patch.object(reads,'tax_successor_ready',return_value=ready),patch.object(api,'request')as request:
                reads.invoice_action(Connection(),value)
                self.assertIs(value['can_create_invoice'],False)
                self.assertTrue(value['create_invoice_blocked_reason'])
                self.assertIsNone(value['create_invoice_version'])
                request.assert_not_called()

    def test_fully_billed_rejection_is_contained_and_has_clear_reason(self):
        value=saved();connection=Connection()
        with patch.object(reads,'tax_successor_ready',return_value=True),patch.object(api,'request',side_effect=AlreadyBilled()):
            reads.invoice_action(connection,value)
        self.assertIs(value['can_create_invoice'],False)
        self.assertIn('ditagih seluruhnya',value['create_invoice_blocked_reason'])
        self.assertEqual(connection.exits,[AlreadyBilled])
        self.assertEqual(connection.calls,[])

    def test_bad_or_missing_version_never_falls_back_to_root_or_unbounded_quota(self):
        value=saved();value.pop('versi_id')
        with patch.object(reads,'tax_successor_ready',return_value=True),patch.object(api,'request')as request:
            reads.invoice_action(Connection(),value)
            self.assertFalse(value['can_create_invoice']);request.assert_not_called()
        for quantity in('0','-1','NaN'):
            value=saved()
            with self.subTest(quantity=quantity),patch.object(reads,'tax_successor_ready',return_value=True),patch.object(api,'request',return_value=details(value,quantity)):
                reads.invoice_action(Connection(),value)
                self.assertFalse(value['can_create_invoice'])
        value=saved();source=details(value);source['pengiriman'][0]['id']=str(value['id'])
        with patch.object(reads,'tax_successor_ready',return_value=True),patch.object(api,'request',return_value=source):
            reads.invoice_action(Connection(),value)
            self.assertFalse(value['can_create_invoice'])
            self.assertIn('tidak cocok',value['create_invoice_blocked_reason'])

    def test_permission_failure_is_not_a_widened_read_or_database_write(self):
        value=saved();connection=Connection()
        with patch.object(reads,'tax_successor_ready',return_value=True),patch.object(api,'request',side_effect=reads.psycopg.errors.InsufficientPrivilege('private sql must not escape')):
            reads.invoice_action(connection,value)
        self.assertIs(value['can_create_invoice'],False)
        self.assertIn('belum dapat diperiksa',value['create_invoice_blocked_reason'])
        self.assertNotIn('private sql',value['create_invoice_blocked_reason'])
        self.assertEqual(connection.exits,[reads.psycopg.errors.InsufficientPrivilege])

    def test_visible_detail_cta_uses_exact_version_and_is_independent_of_edit_guard(self):
        value=saved();value.update(can_create_invoice=True,create_invoice_version=str(value['versi_id']),
            can_edit=False,blocked_reason='Penyerahan sudah memiliki tagihan sebagian')
        html=view.detail(order(),value,[])
        expected='/penjualan/barang/baru?sumber='+str(value['versi_id'])
        self.assertIn('data-create-invoice href="'+expected+'"',html)
        self.assertEqual(html.count('data-create-invoice '),1)
        self.assertIn('Buat Tagihan',html)
        self.assertNotIn('/penjualan/barang/baru?sumber='+str(value['id']),html)
        self.assertNotIn('Ubah Pengiriman</a>',html)
        self.assertLess(html.index('data-create-invoice '),html.index('Tanggal penyerahan'))

    def test_readonly_and_failed_states_never_render_live_cta(self):
        for change in(dict(historical=True),dict(aksi='hapus'),dict(can_create_invoice=False)):
            value=saved();value.update(can_create_invoice=True,create_invoice_version=str(value['versi_id']))
            value.update(change);value['create_invoice_blocked_reason']='Tagihan belum dapat dibuat <script>bad</script>'
            html=view.detail(order(),value,[])
            self.assertNotIn('data-create-invoice href=',html)
            self.assertIn('data-create-invoice-blocked',html)
            self.assertIn('&lt;script&gt;bad&lt;/script&gt;',html)

    def test_normal_detail_reader_calls_action_decorator_before_return(self):
        value=saved();connection=Connection()
        with patch.object(reads,'source',return_value=value),patch.object(reads,'editable',return_value=''),patch.object(reads,'position',return_value=dict(available=False)),patch.object(reads,'invoice_action',side_effect=lambda conn,record:record.update(can_create_invoice=True))as decorate,patch.object(screen.gate,'enabled',return_value=True):
            result=screen.get_record(connection,value['id'])
        decorate.assert_called_once_with(connection,value)
        self.assertIs(result['can_create_invoice'],True)


if __name__=='__main__':unittest.main()
