"""Successor-aware shipping UI boundaries; mocks/JS helpers, no database/browser."""
from contextlib import contextmanager
from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
from uuid import UUID
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pengiriman as domain,pengiriman_read as reads,pengiriman_web as screen
from app import pengiriman_tampilan as view,pengiriman_client as client,penjualan47_gate as package
from test_pengiriman_tampilan import order,values,options,snapshot,SHIPMENT,ORDER,COMPANY,ACTOR


def commercial_order(tax=False):
    record=order();record['snapshot']['isian']['harga_termasuk_pajak']=False
    record['snapshot']['ppn_minor']=11000000 if tax else 0
    record['snapshot']['isian']['item'][0]['versi_ppn']=str(SHIPMENT)if tax else''
    record['snapshot']['item'][0]['pajak']=dict(versi_id=str(SHIPMENT),perlakuan='terutang')if tax else None
    return record


def actual54():
    value=snapshot();value['pajak47']=dict(kontrak='pengiriman-pajak54-v1',neto_minor=100000000,ppn_minor=11000000,
        total_minor=111000000,ppn_tambahan_minor=7700000,ppn_dp_tercakup_minor=3300000,tanggal_pajak='2026-12-06')
    value['item']['nilai']=111000000;value['total']=111000000
    return value


class SuccessorTaxBoundary(unittest.TestCase):
    def test_baseline46_tax_block_is_not_removed_by_document_flag(self):
        record=commercial_order(True);record['shipping_tax_supported']=True
        self.assertTrue(domain.tax_blocked(record))
        self.assertTrue(domain.tax_blocked(record,successor_ready='1'))
        self.assertFalse(domain.tax_blocked(commercial_order(False)))
        self.assertFalse(domain.tax_blocked(record,successor_ready=True))

    def test_verified_package_does_not_admit_missing_or_mismatched_source(self):
        for record in (None,{},dict(snapshot={}),commercial_order(True)):
            if record and record.get('snapshot',{}).get('item'):
                record['snapshot']['item'][0]['id']='wrong-source'
            with self.subTest(record=record):self.assertTrue(domain.tax_blocked(record,successor_ready=True))
        record=commercial_order(True);record['snapshot']['item'][0]['pajak']=None
        self.assertTrue(domain.tax_blocked(record,successor_ready=True))

    def test_exact_ready_and_config_and_install_all_required(self):
        for configured,installed,ready,expected in[(False,True,True,False),(True,False,True,False),
                                                  (True,True,False,False),(True,True,True,True)]:
            with self.subTest(configured=configured,installed=installed,ready=ready),patch.object(package,'configured',return_value=configured),patch.object(package,'installed',return_value=installed)as present,patch.object(package,'ready',return_value=ready)as pinned:
                self.assertEqual(reads.tax_successor_ready(Mock()),expected)
                if not configured:present.assert_not_called();pinned.assert_not_called()
                elif not installed:pinned.assert_not_called()

    def test_post_uses_exact_order_version_and_ignores_copied_ui_support(self):
        value=values();source=commercial_order(True);source['shipping_tax_supported']=True
        with patch.object(screen.orders.reads,'version',return_value=source)as source_read,patch.object(reads,'tax_successor_ready',return_value=False):
            with self.assertRaises(screen.HTTPException)as error:screen.tax_source_available(Mock(),value)
            self.assertEqual(error.exception.status_code,409)
            self.assertEqual(source_read.call_args.args[1:],(UUID(value['pesanan']),int(value['order_revisi'])))
        with patch.object(screen.orders.reads,'version',return_value=source),patch.object(reads,'tax_successor_ready',return_value=True):
            screen.tax_source_available(Mock(),value)

    def test_preview_and_save_stop_before_sql_when_vat_gate_closed(self):
        value=values();value['raw']['serah_terima']='ya';value['fingerprint']='a'*64
        original=deepcopy(value);connection=Mock();connection.penjualan_preview=False
        @contextmanager
        def principal(*args,**kwargs):yield connection
        for operation in(screen.preview_values,screen.save_values):
            with self.subTest(operation=operation.__name__),patch.object(screen.gate,'enabled',return_value=True),patch.object(screen.web,'_principal',side_effect=principal),patch.object(screen.preview_tx,'connection',side_effect=principal),patch.object(screen,'available'),patch.object(screen,'tax_source_available',side_effect=screen.HTTPException(409,'PPN belum aktif')):
                with self.assertRaises(screen.HTTPException):operation((ACTOR,COMPANY,'hash'),SHIPMENT,value)
                connection.execute.assert_not_called();self.assertEqual(value,original)

    def test_order_create_link_follows_verified_successor_only(self):
        connection=Mock();connection.execute.side_effect=lambda query,params=None:Mock(fetchone=Mock(return_value=(False,)),fetchall=Mock(return_value=[]))
        for ready in(False,True):
            source=commercial_order(True)
            with self.subTest(ready=ready),patch.object(reads,'fulfilment',return_value={}),patch.object(reads,'position',return_value=dict(available=False)),patch.object(reads,'tax_successor_ready',return_value=ready),patch('app.pengiriman_gate.enabled',return_value=True):
                reads.decorate_order(connection,source)
                self.assertIs(source['shipping_tax_supported'],ready)
                self.assertIs(source['can_ship'],ready)

    def test_taxed_edit_delete_actions_pause_without_running_preview_when_package_off(self):
        connection=Mock();saved=dict(aksi='buat',snapshot=actual54())
        saved['snapshot']['pajak47']['pajak']=dict(perlakuan='nol',versi_id=str(SHIPMENT))
        with patch.object(reads,'tax_successor_ready',return_value=False):
            reason=reads.editable(connection,saved)
            self.assertIn('berpajak dijeda',reason)
            connection.execute.assert_not_called()

    def test_modern_position_never_uses_incomplete_legacy_sums_even_when_paused(self):
        connection=Mock()
        with patch.object(package,'installed',return_value=True):
            result=reads.position(connection,ORDER)
            self.assertIs(result['available'],False)
            self.assertNotIn('dp_minor',result);self.assertNotIn('neto_minor',result)
            connection.execute.assert_not_called()
        html=view.position(result,current=True)
        self.assertIn('angka lama tidak ditampilkan',html)
        self.assertNotIn('Rp 0,00',html)


class TaxPresentation(unittest.TestCase):
    def test_new_handover_label_and_scope_are_successor_specific(self):
        legacy=view.editor(order(),SHIPMENT,values(),options())
        current=order();current['shipping_tax_supported']=True
        modern=view.editor(current,SHIPMENT,values(),options())
        self.assertIn('tanpa instruksi PPN pada seluruh baris',legacy)
        self.assertNotIn('tanpa instruksi PPN pada seluruh baris',modern)
        self.assertIn('kejadian PPN penyerahan juga harus pada tanggal ini',modern)
        self.assertIn('kejadian PPN penyerahannya juga pada tanggal yang sama',modern)
        self.assertIn('pengangkut sebelum kendali berpindah',modern)
        self.assertNotIn('required checked',modern)

    def test_server_impact_uses_actual_net_vat_and_covered_advance_separately(self):
        html=view.impact(actual54())
        self.assertIn('Pendapatan (neto)</dt><dd>Rp 1.000.000,00',html)
        self.assertIn('Hak tagih bruto</dt><dd>Rp 1.110.000,00',html)
        self.assertIn('PPN tambahan saat penyerahan</dt><dd>Rp 77.000,00',html)
        self.assertIn('PPN DP yang sudah tercakup</dt><dd>Rp 33.000,00',html)
        self.assertIn('06-12-2026',html)
        self.assertIn('alokasi finansial dicatat terpisah',html)
        self.assertNotIn('Pendapatan (neto)</dt><dd>Rp 1.110.000,00',html)

    def test_legacy_impact_has_no_invented_vat_or_zero_tax_fields(self):
        html=view.impact(snapshot())
        self.assertIn('Pendapatan</dt><dd>Rp 15.000.000,00',html)
        self.assertNotIn('PPN DP yang sudah tercakup',html)

    def test_actual_client_render_matches_server_facts_without_computing_tax(self):
        node=shutil.which('node')
        if not node:self.skipTest('Node unavailable')
        script=client.SCRIPT
        helpers=script[script.index('const node='):script.index('const main=')]
        meta=script[script.index('function meta('):script.index("for(const form of document.querySelectorAll('form[data-delivery-delete]')")]
        renderer=script[script.index(' function stockPairs('):script.index(' function invalidate(')]
        dom="""class Element{constructor(tag){this.tag=tag;this.children=[];this.textContent='';}setAttribute(){}append(...children){this.children.push(...children);}replaceChildren(...children){this.children=children;}}
const document={createElement:tag=>new Element(tag)};const form={dataset:{revision:'0'}};const impact=new Element('section');
const collect=node=>[node.textContent,...node.children.flatMap(collect)].filter(Boolean);
const pairs=node=>[...(node.tag==='dl'?node.children.map(child=>child.children.map(cell=>collect(cell).join(' '))):[]),...node.children.flatMap(pairs)];
"""
        source=dom+helpers+meta+renderer+'\nrender('+json.dumps(actual54())+');console.log(JSON.stringify({text:collect(impact),pairs:pairs(impact)}));'
        result=subprocess.run([node,'--input-type=commonjs'],input=source,text=True,capture_output=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr)
        rendered=json.loads(result.stdout)
        self.assertIn(['Pendapatan (neto)','Rp 1.000.000,00'],rendered['pairs'])
        self.assertIn(['Hak tagih bruto','Rp 1.110.000,00'],rendered['pairs'])
        self.assertIn(['PPN tambahan saat penyerahan','Rp 77.000,00'],rendered['pairs'])
        self.assertIn(['PPN DP yang sudah tercakup','Rp 33.000,00'],rendered['pairs'])
        self.assertIn('06-12-2026',' '.join(rendered['text']))


if __name__=='__main__':unittest.main()
