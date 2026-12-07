"""Source-C record preservation and scoped append tests; no DB/browser claims."""
from contextlib import nullcontext
from datetime import date,datetime,timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch,Mock
from uuid import UUID
import json,shutil,subprocess,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import daftar_transaksi_mobile as mobile,list_paging_client as pager
from app import tagihan47_detail as invoice,tagihan47_aksi_web as settlement,dokumen_biaya_draf_web as expense
from app import penawaran_tampilan as quotation,pengiriman_tampilan as shipment
import test_tagihan47_detail as invoice_fixture
import test_penawaran_form as quote_fixture
import test_pengiriman_tampilan as shipment_fixture
from test_daftar_transaksi_mobile70 import HTML
ROOT=str(UUID(int=70));EVENT=str(UUID(int=71));JOURNAL=str(UUID(int=72));ITEM=str(UUID(int=73))

class RecordPresentation70(unittest.TestCase):
    def test_all_original_fields_and_controls_render_once_without_primary_link_invention(self):
        fields=['<a href="/jurnal/'+JOURNAL+'">JU-1</a>','Dr 100 / Cr 200','<form method="post"><input name="csrf" value="token"><button>Ubah</button></form>','<details><summary>Rujukan</summary>Master asli</details>']
        html=mobile.record_row(fields,labels=['Nomor','Kedua sisi','Aksi','Sumber'],row_key='jurnal:'+JOURNAL+':3')
        tree=HTML(html).root
        self.assertEqual(len(tree.find('td')),4);self.assertEqual(len(tree.find('a')),1)
        self.assertEqual(len(tree.find('form')),1);self.assertEqual(len(tree.find('input')),1);self.assertEqual(len(tree.find('details')),1)
        self.assertEqual([n.attrs['data-record-label']for n in tree.find('td')],['Nomor','Kedua sisi','Aksi','Sumber'])
        self.assertNotIn('transaction-mobile-card',html)
        self.assertNotIn('<a href',mobile.record_row(['Akun A','2'],labels=['Akun','Jumlah'],row_key='akun:A'))
        with self.assertRaises(ValueError):mobile.record_row(['x'],labels=['X'],row_key='')
        with self.assertRaises(ValueError):mobile.record_row(['x'],labels=[],row_key='id')
        with self.assertRaises(ValueError):mobile.record_cells([('x',{'onclick':'x'})],labels=['X'])
        self.assertIn('&lt;x&gt;',mobile.record_row(['x'],labels=['<x>'],row_key='"key'))

    def test_explicit_identity_wins_over_same_document_link(self):
        url='/biaya/dokumen/'+ROOT
        for key in ('item:'+ROOT+':1','item:'+ROOT+':2'):
            html=mobile.row(['doc','item'],url=url,row_key=key)
            self.assertEqual(HTML(html).root.find('tr')[0].attrs['data-row-key'],key)

    def test_record_dedup_retains_distinct_same_document_items_and_only_removes_identical_key(self):
        node=shutil.which('node')
        if not node:self.skipTest('Node unavailable')
        harness=r'''
const handlers={};const body={children:[],closest:()=>null,querySelectorAll:()=>body.children};
function row(key){return{dataset:{rowKey:key},matches:s=>s==='[data-record-row]',remove(){body.children=body.children.filter(x=>x!==this)}};}
body.children=[row('doc:item:1'),row('doc:item:2'),row('doc:item:1')];
const document={documentElement:{dataset:{}},querySelectorAll:s=>{if(!s.includes('[data-record-items]'))throw Error('missing lists');return[body]},addEventListener:(k,fn)=>handlers[k]=fn};
const matchMedia=()=>({matches:true,addEventListener(){}});
'''
        script=mobile.SCRIPT.split('<script>')[1].split('</script>')[0]
        result=subprocess.run([node],input=harness+script+"console.log(JSON.stringify(body.children.map(r=>r.dataset.rowKey)))",text=True,capture_output=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr);self.assertEqual(json.loads(result.stdout),['doc:item:1','doc:item:2'])
        self.assertIn("closest('table[data-transaction-list],table[data-record-list],[data-record-items]')",pager.SCRIPT)
        self.assertLess(pager.SCRIPT.index('acceptedRows=rows.filter'),pager.SCRIPT.index('s.loaded+=acceptedRows.length'))

    def test_record_css_preserves_tfoot_hidden_rows_and_print_desktop(self):
        self.assertIn('@media screen and (max-width:760px)',mobile.STYLE)
        self.assertIn('tr[data-record-row]>td{display:block!important',mobile.STYLE)
        self.assertIn('tr[data-record-row][hidden]{display:none!important}',mobile.STYLE)
        self.assertNotIn('table[data-record-list] tfoot',mobile.STYLE)
        self.assertIn('main [data-record-items]>:is(li,article)',mobile.STYLE)
        self.assertIn('td:not(:first-child):not([data-mobile-actions]){display:none!important}',mobile.STYLE)
        self.assertIn('.transaction-party{grid-column:1/-1',mobile.STYLE)
        self.assertIn('text-align:right;white-space:nowrap;overflow-wrap:normal;word-break:normal',mobile.STYLE)
        self.assertIn('max-width:389px',mobile.STYLE)

    def test_invoice_history_preserves_version_meaning_actions_and_adjacent_pagers(self):
        value=invoice_fixture.record();value['history']=[dict(id=EVENT,jenis='penerimaan',revisi=2,aksi='ubah',efektif=True,nomor='PM-1',tanggal='2026-12-07',waktu='2026-12-07T01:00:00Z',jumlah_minor=20000,referensi='REF-X',tag='TAG-X',source_label='Sumber-X',can_edit=True,actions={'edit':invoice_fixture.BASE+'/penerimaan/'+EVENT+'/ubah'})]
        value['journals_paging_html']='<nav data-journal-pager>Jurnal berikutnya</nav>';value['versions_paging_html']='<nav data-version-pager>Versi berikutnya</nav>'
        html=invoice.detail(value);tree=HTML(html).root
        self.assertIn('penyelesaian:'+EVENT,html);self.assertEqual(html.count('REF-X'),1);self.assertEqual(html.count('TAG-X'),1)
        self.assertIn('Nilai versi efektif.',html)
        row=next(n for n in tree.find('tr',attr='data-record-row')if n.attrs.get('data-row-key')=='penyelesaian:'+EVENT)
        self.assertEqual(len(row.find('td')),9);self.assertEqual(len(row.find('a')),1)
        self.assertEqual(html.count('data-journal-pager'),1);self.assertLess(html.index('data-journal-pager'),html.index('<caption>Riwayat versi'))
        self.assertLess(html.index('<caption>Riwayat versi'),html.index('data-version-pager'))
        value['history'][0].pop('id');fallback=invoice._history(value)
        self.assertIn('REF-X',fallback);self.assertNotIn('data-row-key=',fallback)

    def test_settlement_versions_journals_and_item_attribution_preserve_named_fields(self):
        record=dict(id=ROOT,revisi=2,aksi='ubah',tanggal='2026-12-07',waktu=None,nomor='PM-1',historical=False,can_edit=True,can_delete=True,isian={},snapshot={'atribusi':[dict(item=ITEM,jumlah='1',neto_minor=100,ppn_minor=11,total_minor=111)]})
        model=dict(kind='penerimaan',context=dict(tagihan=ROOT),record={'item':[dict(id=ITEM,deskripsi='Barang contoh')]})
        versions=[dict(revisi=1,aksi='buat',tanggal='2026-12-06',waktu=None,pengguna_label='Operator contoh')]
        journals=[dict(id=JOURNAL,kaki='pengganti',nomor='JU-1',tanggal='2026-12-07')]
        html=settlement._detail_html(model,record,versions,journals,'<nav data-version-pager>V</nav>','<nav data-journal-pager>J</nav>');tree=HTML(html).root
        self.assertEqual(len(tree.find('table',attr='data-record-list')),3)
        self.assertEqual([len(row.find('td'))for row in tree.find('tr',attr='data-record-row')],[5,4,3])
        self.assertEqual(html.count('>Barang contoh<'),1);self.assertEqual(html.count('>JU-1<'),1)
        self.assertEqual(len([a for a in tree.find('a')if a.attrs.get('href','').endswith('/ubah')]),1)
        self.assertEqual(len([a for a in tree.find('a')if a.attrs.get('href','').endswith('/hapus')]),1)

    def test_commercial_and_shipment_history_keep_original_actions_and_journal_links(self):
        record=quote_fixture.record();history=[dict(revisi=1,aksi='buat',status=record['status'],pengguna_nama='Operator asli',waktu=None)]
        html=quotation.detail(record,history,'csrf','company');tree=HTML(html).root
        self.assertEqual(len(tree.find('tr',attr='data-record-row')),1);self.assertEqual(len(tree.find('td',attr='data-record-label')),5)
        self.assertIn('Operator asli',html);self.assertEqual(len(tree.find('form')),1)
        record=shipment_fixture.record();record['pengguna_nama']='Operator asli';record['jurnal_id_nomor']='JU-SJ'
        html=shipment.detail(shipment_fixture.order(),record,[record]);tree=HTML(html).root
        row=tree.find('tr',attr='data-record-row')[0]
        self.assertEqual(len(row.find('td')),6);self.assertEqual(len(row.find('a')),1);self.assertIn('JU-SJ',html)

    def test_expense_report_keeps_separate_items_same_document_and_all_eight_fields(self):
        rows=[(ROOT,'Penerima contoh',EVENT,'BY-1',i,date(2026,12,20),'2101',111000,ROOT,30000,81000)for i in(1,2)]
        captured={}
        def stream(title,session,request,load,scaffold,**kw):captured.update(html=load(),scaffold=scaffold);return captured
        with patch.object(expense,'_ref',return_value=('actor','company','hash')),patch.object(expense.web,'_principal',return_value=nullcontext(Mock())),patch.object(expense.dokumen_biaya_laporan,'pengakuan',return_value=(rows,[])),patch.object(expense.web,'_stream_page',side_effect=stream):
            expense.laporan(SimpleNamespace(),'2026-12-20',1)
        tree=HTML(captured['html']).root;records=tree.find('tr',attr='data-record-row')
        self.assertEqual([r.attrs['data-row-key']for r in records],['biaya-item:'+EVENT+':1','biaya-item:'+EVENT+':2'])
        self.assertEqual([len(r.find('td'))for r in records],[8,8]);self.assertFalse(records[0].find('a'))
        self.assertIn('Memuat rincian utang',captured['scaffold'])

    def test_expense_payment_timeline_has_one_journal_action_and_actual_payment_key(self):
        row=('BY-1',date(2026,12,7),'REF',[],1,JOURNAL)
        items=[(1,'Penerima contoh','Biaya contoh','2101',111000,0,111000,'terutang',81000,'5101',[],None)]
        history=[(EVENT,1,date(2026,12,7),'1101',30000,None,None,'')]
        with patch.object(expense.koreksi_item_gate,'enabled',return_value=True),patch.object(expense.removal,'enabled',return_value=False):
            html=expense._posted(row,ROOT,items,history)
        tree=HTML(html).root;timeline=tree.find('ul',attr='data-record-items')
        self.assertEqual(len(timeline),1);entry=timeline[0].find('li')[0]
        self.assertEqual(entry.attrs['data-row-key'],'biaya-bayar:'+EVENT)
        self.assertEqual(len(entry.find('a')),2);self.assertIn('Batalkan catatan pembayaran item 1',html)
        self.assertIn('data-record-items',html);self.assertIn(mobile.STYLE,html)

    def test_journal_legacy_card_still_links_and_credit_status_is_human_readable(self):
        url='/jurnal-manual/draf/'+ROOT
        html=mobile.row(['<a href="'+url+'">Lama</a>'],url=url,number='JM-1',party='Jurnal manual')
        cards=[a for a in HTML(html).root.find('a')if a.attrs.get('class')=='transaction-mobile-card']
        self.assertEqual(cards[0].attrs['href'],url)
        value=invoice_fixture.record();value['status']='kredit_pelanggan'
        self.assertIn('Kredit pelanggan',invoice._state(value));self.assertNotIn('kredit_pelanggan',invoice._state(value))

    def test_compact_ledger_caption_fills_mobile_width_without_changing_desktop_or_inner_detail(self):
        from app import buku_besar_tampilan as ledger
        selector='.ledger-report .ledger-compact>caption'
        rule='@media screen and (max-width:760px){'+selector+'{display:block;width:100%;box-sizing:border-box;max-width:100%;text-align:left;white-space:normal}}'
        self.assertEqual(ledger.STYLE.count(selector),1)
        self.assertIn(rule,ledger.STYLE)
        self.assertNotIn(selector,ledger.STYLE.replace(rule,''))
        self.assertIn('.ledger-report caption{text-align:left;',ledger.STYLE)
        self.assertIn('.ledger-detail-row[hidden]{display:none}',ledger.STYLE)
        self.assertIn('.ledger-compact{min-width:600px;table-layout:fixed}',ledger.STYLE)

    def test_ledger_helper_copy_uses_current_theme_muted_token_with_legible_dark_palette(self):
        from app import buku_besar_tampilan as ledger,header_navigasi
        self.assertNotIn('color:#53665b',ledger.STYLE)
        self.assertNotIn('color:#607167',ledger.STYLE)
        for selector in ('.ledger-note{','.ledger-report caption{','.ledger-code{','.ledger-balances dt{'):
            declaration=ledger.STYLE.split(selector,1)[1].split('}',1)[0]
            self.assertIn('color:var(--muted,',declaration)
        source=Path(header_navigasi.__file__).read_text()
        self.assertIn('--muted:#bacbc0',source);self.assertIn('--surface:#192b25',source);self.assertIn('--canvas:#101d18',source)
        def luminance(color):
            channels=[int(color[i:i+2],16)/255 for i in (0,2,4)]
            linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in channels]
            return sum(v*w for v,w in zip(linear,(.2126,.7152,.0722)))
        for background in ('192b25','101d18'):
            self.assertGreater((luminance('bacbc0')+.05)/(luminance(background)+.05),4.5)

    def test_expense_desktop_guards_preserve_complete_amounts_status_and_escaped_text(self):
        from app import biaya69_tampilan as view
        from test_daftar_transaksi_mobile70 import record
        css=view.STYLES.split('@media screen and (min-width:761px){',1)[1].split('\n}',1)[0]
        self.assertIn('.biaya-list-panel table.biaya-table[data-transaction-list]{min-width:1320px',css)
        self.assertIn('nth-child(2){min-width:120px;white-space:nowrap}',css)
        self.assertIn('nth-child(n+5){min-width:160px;white-space:nowrap}',css)
        self.assertIn('overflow-wrap:normal;word-break:normal',css)
        self.assertNotIn('overflow:hidden',css);self.assertNotIn('text-overflow',css)
        value=list(record(1,total=99999999999999,remaining=99999999999999));value[1]='BY-2026-000001';value[3]='Referensi <aman>'
        html=view.transaction_table([tuple(value)]);tree=HTML(html).root
        self.assertEqual(len(tree.find('tr',attr='data-transaction-row')),1)
        self.assertEqual(len(tree.find('tr',attr='data-transaction-row')[0].find('td')),8)
        self.assertIn('Rp999.999.999.999,99',html);self.assertIn('Belum dibayar',html)
        self.assertIn('Referensi &lt;aman&gt;',html);self.assertNotIn('Referensi <aman>',html)

    def test_recurring_desktop_interval_cannot_shrink_to_character_width(self):
        from app import biaya_berulang58_tampilan as view
        from test_biaya_berulang58_tampilan import state
        css=view.STYLES.rsplit('@media screen and (min-width:761px){',1)[1].split('\n}',1)[0]
        self.assertIn('table.berulang-table{min-width:1125px;table-layout:auto}',css)
        self.assertIn('nth-child(3){min-width:105px;white-space:nowrap}',css)
        self.assertIn('nth-child(1){min-width:220px}',css)
        self.assertIn('nth-child(6){min-width:210px}',css)
        self.assertNotIn('text-overflow',css);self.assertNotIn('max-width:760',css)
        html=view._table([state()]);tree=HTML(html).root
        self.assertEqual(len(tree.find('tr',attr='data-transaction-row')),1)
        self.assertEqual(len(tree.find('tr',attr='data-transaction-row')[0].find('td')),6)
        self.assertIn('Ulang setiap',html);self.assertIn('1 bulan',html)

    def test_expense_versions_keep_original_journal_actions_and_stable_version_key(self):
        meta=dict(versi=2,pengganti=None,akar=ROOT,nomor_fisik='BY-v2')
        versions=[(2,ROOT,EVENT,JOURNAL,date(2026,12,7),'Nilai diperbaiki',datetime(2026,12,7,tzinfo=timezone.utc),ROOT,'PHYS',ITEM)]
        html=expense._version_markup(meta,versions);tree=HTML(html).root
        self.assertEqual(len(tree.find('ol',attr='data-record-items')),1)
        self.assertEqual(tree.find('li')[0].attrs['data-row-key'],'biaya-versi:'+EVENT)
        self.assertEqual(len(tree.find('li')[0].find('a')),3)
        self.assertIn('Nilai diperbaiki',html);self.assertIn('WIB',html)

if __name__=='__main__':unittest.main()
