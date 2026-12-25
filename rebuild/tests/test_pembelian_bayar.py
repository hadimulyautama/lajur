"""Payment boundary, recovery controls and paused-reader contracts (no database)."""
import sys,unittest
from pathlib import Path
from uuid import uuid4
from datetime import date
from unittest.mock import patch
from html.parser import HTMLParser
from contextlib import nullcontext
from types import SimpleNamespace
from fastapi import HTTPException
from fastapi.responses import HTMLResponse
from starlette.datastructures import FormData
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import pembelian_bayar as d,pembelian_bayar_web as ui
from app import pembelian_bayar_gate as gate,pembelian_gate,persediaan_forms

def values(mode='bayar'):
    v=dict(csrf='fixture',company=str(uuid4()),permintaan=str(uuid4()),tagihan=str(uuid4()),fingerprint='a'*64,referensi='QA')
    if mode=='bayar':v.update(tanggal='29-11-2026',akun_kas='1101',jumlah='20000,01')
    else:v['sumber']=str(uuid4())
    return v

class Controls(HTMLParser):
    def __init__(self):super().__init__();self.disabled=0;self.controls=[];self.forms=0
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='form':self.forms+=1
        if tag=='fieldset' and 'disabled' in a:self.disabled+=1
        if tag in ('input','select','button') and 'name'in a and not self.disabled and 'disabled'not in a:self.controls.append((a['name'],a.get('value','')))
    def handle_endtag(self,tag):
        if tag=='fieldset' and self.disabled:self.disabled-=1

class Cursor:
    def __init__(self,row=None,rows=None):self.row=row;self.rows=rows or []
    def fetchone(self):return self.row
    def fetchall(self):return self.rows

class Connection:
    def __init__(self,row=None,rows=None):self.row=row;self.rows=rows or [];self.calls=[]
    def execute(self,sql,args=None):
        self.calls.append((sql,args))
        # This legacy27 fixture has no supplier-money71 footprint. Do not use
        # a payment aggregate tuple as a metadata boolean response.
        from app.supplier_money_startup71 import FOOTPRINT
        if sql==FOOTPRINT:return Cursor((False,))
        return Cursor(self.row,self.rows)

class PaymentContract(unittest.TestCase):
    def test_amount_is_minor_integer_and_date_is_explicit(self):
        v=d.parse(FormData(values()));p=d.parameters(v,'bayar')
        self.assertEqual(p[1],date(2026,11,29));self.assertEqual(p[3],2000001)
        v['jumlah']='0,01';self.assertEqual(d.parameters(v,'bayar')[3],1)
    def test_zero_negative_precision_grouped_and_overcap_rejected(self):
        for raw in ('0','-1','0.001','20.000,01','1e3','1000000000000,01'):
            v=values();v['jumlah']=raw
            with self.subTest(raw=raw),self.assertRaises(d.IsianTidakValid):d.parameters(v,'bayar')
    def test_duplicate_headers_are_not_accepted(self):
        v=values()
        for name in d.FIELDS:
            with self.subTest(name=name),self.assertRaises(d.IsianTidakValid):d.parse(FormData([*v.items(),(name,v[name])]))
    def test_unknown_fields_action_and_mode_rejected(self):
        for addition in ({'perusahaan_id':'forged'},{'jurnal_id':'forged'},{'aksi':'delete'},{'jumlah_ppn':'100'}):
            with self.subTest(addition=addition),self.assertRaises(d.IsianTidakValid):d.parse(FormData(values()|addition))
        with self.assertRaises(d.IsianTidakValid):d.parse(FormData(values()),'other')
    def test_cancel_cannot_supply_new_date_account_or_amount(self):
        v=values('hapus')
        for field in ('tanggal','akun_kas','jumlah'):
            with self.subTest(field=field),self.assertRaises(d.IsianTidakValid):d.parse(FormData(v|{field:'1'}),'hapus')
        p=d.parameters(d.parse(FormData(v),'hapus'),'hapus')
        self.assertEqual(p[1:4],(None,None,None));self.assertEqual(str(p[-1]),v['sumber'])
    def test_date_references_and_identifiers_are_validated(self):
        for field,value in (('tanggal','2026-11-29'),('tanggal','31-11-2026'),('akun_kas','1101;DROP'),('referensi','x\nY'),('tagihan','other')):
            v=values();v[field]=value
            with self.subTest(field=field),self.assertRaises(d.IsianTidakValid):d.parameters(v,'bayar')
    def test_known_receipt_requires_actor_and_entire_payload(self):
        v=d.parse(FormData(values()));ident=uuid4();actor=uuid4();receipt=uuid4();expected=d.payload(ident,v,'bayar')
        conn=Connection((receipt,actor,expected))
        self.assertEqual(d.known(conn,actor,ident,v,'bayar'),receipt)
        with self.assertRaises(d.IsianTidakValid):d.known(conn,uuid4(),ident,v,'bayar')
        for key,value in (('jumlah','20001'),('tagihan',str(uuid4())),('fingerprint','b'*64)):
            with self.subTest(key=key),self.assertRaises(d.IsianTidakValid):d.known(conn,actor,ident,v|{key:value},'bayar')
    def test_new_receipt_has_no_known_result(self):
        v=d.parse(FormData(values()));self.assertIsNone(d.known(Connection(),uuid4(),uuid4(),v,'bayar'))
    def test_status_is_real_paid_capacity(self):
        self.assertEqual(d.status(0,6500000),'Belum dibayar');self.assertEqual(d.status(2000000,6500000),'Dibayar sebagian');self.assertEqual(d.status(6500000,6500000),'Lunas')
    def test_paused_reader_still_uses_receipts_and_nonlatest_cancel(self):
        rows=[(uuid4(),None,'bayar',date(2026,11,29),2000000,'1101','A',uuid4(),'',None),(uuid4(),None,'bayar',date(2026,11,29),1500000,'1102','B',uuid4(),'',None),(uuid4(),uuid4(),'balik',date(2026,11,29),2000000,'1101','A',uuid4(),'',None)]
        with patch.object(gate,'installed',return_value=True),patch.dict('os.environ',{'LAJUR_PEMBAYARAN_PEMBELIAN_ENABLED':'0'}):
            st=d.state(Connection(row=(1500000,3,2),rows=rows),dict(id=uuid4(),total=6500000))
        self.assertEqual((st['paid'],st['remaining'],st['has_history']),(1500000,5000000,True))
    def test_schema26_reader_retains_unpaid_fallback(self):
        with patch.object(gate,'installed',return_value=False):
            st=d.state(Connection(),dict(id=uuid4(),total=6500000))
        self.assertEqual(st['paid'],0);self.assertFalse(st['installed'])
    def test_readiness_uses_footprint_not_flag(self):
        with patch.object(gate,'installed',return_value=True),patch.object(gate,'ready',return_value=True),patch.dict('os.environ',{'LAJUR_PEMBAYARAN_PEMBELIAN_ENABLED':'0'}):
            self.assertTrue(pembelian_gate.ready(Connection()))
        with patch.object(gate,'installed',return_value=True),patch.object(gate,'ready',return_value=False):
            self.assertFalse(pembelian_gate.ready(Connection()))

class PaymentUI(unittest.TestCase):
    def test_typed_invoice_links_and_unknown_ack_use_read_only_resolver(self):
        ident=uuid4();url='/pembelian/penyelesaian/dokumen/'+str(ident)
        self.assertEqual(d.invoice_url({'detail_url':url},ident),url)
        self.assertEqual(d.invoice_url({},ident),'/pembelian/pembayaran/tagihan/'+str(ident))
        self.assertEqual(d.invoice_url({'id':ident},ident),'/pembelian/tagihan/'+str(ident))
        v=values();v['tagihan']=str(ident)
        source=dict(id=ident,nomor='TP-TEST',jenis='masuk',pengganti=None,pembalik=None,total=100,snapshot={'pemasok':{'nama':'Contoh'}},detail_url=url)
        with patch.object(gate,'writable',return_value=True):html=ui.editor(uuid4(),v,invoice=source)
        self.assertIn('href="'+url+'"',html)

    def test_remaining_debt_is_offered_as_typed_text_not_prefilled(self):
        ident=uuid4();v=values();v.update(tagihan=str(ident),jumlah='')
        source=dict(id=ident,nomor='TP-TEST',jenis='masuk',pengganti=None,pembalik=None,total=100000,snapshot={'pemasok':{'nama':'Contoh'}},detail_url='/pembelian/tagihan/'+str(ident))
        for remaining,typed in((35050,'350,50'),(60000,'600')):
            with patch.object(gate,'writable',return_value=True):html=ui.editor(uuid4(),v,invoice=source,state=dict(remaining=remaining))
            self.assertIn('data-fill="'+typed+'"',html);self.assertIn('name="jumlah" value=""',html)

    def test_payment_result_does_not_query_document_after_commit(self):
        class Conn(Connection):
            def transaction(self):return nullcontext()
        for known in (None,uuid4()):
            v=values();active=(uuid4(),uuid4(),'csrfhash')
            with patch.object(ui.base,'authorize',return_value=active),patch.object(ui.web,'_principal',return_value=nullcontext(Conn())),patch.object(ui,'available',return_value=True),patch.object(gate,'writable',return_value=True),patch.object(d,'known',return_value=known),patch.object(d,'store')as store,patch.object(d,'invoice_source',side_effect=AssertionError('no lookup after ACK')):
                response=ui.save(SimpleNamespace(),'bayar',uuid4(),FormData(v))
            self.assertEqual(response.status_code,303)
            self.assertEqual(response.headers['location'],'/pembelian/pembayaran/tagihan/'+v['tagihan'])
            self.assertEqual(store.call_count,0 if known else 1)

    def test_uncertain_successful_controls_are_unique(self):
        for mode in ('bayar','hapus'):
            v=values(mode)
            with patch.object(gate,'writable',return_value=True):html=ui.editor(uuid4(),v,mode=mode,uncertain=True)
            controls=Controls();controls.feed(html)
            parsed=d.parse(FormData(controls.controls),mode)
            self.assertEqual(parsed['permintaan'],v['permintaan']);self.assertEqual(parsed['referensi'],v['referensi'])
            self.assertEqual(controls.forms,1);self.assertIn('Periksa hasil',html)
    def test_loading_scaffold_and_shared_recovery_are_present(self):
        with patch.object(gate,'writable',return_value=True):html=ui.editor(uuid4(),values(),loading=True)
        self.assertIn('data-loading="1"',html);self.assertIn('<fieldset disabled>',html)
        self.assertIn('function initializeStockForm',html);self.assertIn('</form><script>',html)
    def test_inputs_escape_reflected_text_and_have_accessible_labels(self):
        v=values();v['referensi']='<img src=x onerror=alert(1)>'
        with patch.object(gate,'writable',return_value=True):html=ui.editor(uuid4(),v,error='<script>bad</script>')
        self.assertNotIn('<img src=x',html);self.assertIn('&lt;img',html)
        self.assertIn('role="alert"',html);self.assertIn('Tanggal pembayaran (DD-MM-YYYY)',html)
    def test_impact_shows_account_and_remaining_without_stock_movement(self):
        snap=dict(sisa_sebelum=6500000,sisa_sesudah=4500000,jumlah=2000000,akun_kas=dict(kode='1101',nama='Bank QA'))
        html=ui.impact(snap)
        for expected in ('65.000','45.000','20.000','Bank QA','Stok dan nilai persediaan tetap'):self.assertIn(expected,html)
        self.assertIn('tanggal pembayaran asal',ui.impact(snap,'hapus'))
    def test_503_before_store_retains_input_even_if_optional_reload_503(self):
        for mode in ('bayar','hapus'):
            v=values(mode);active=(uuid4(),uuid4(),'csrfhash')
            with patch.object(ui.base,'authorize',return_value=active),patch.object(ui.web,'_principal',return_value=nullcontext(Connection())),patch.object(ui,'available',side_effect=[HTTPException(503,'not ready'),HTTPException(503,'not ready')]),patch.object(persediaan_forms,'check_response_context'),patch.object(ui.web,'_page',side_effect=lambda title,body,active:HTMLResponse(body)):
                response=ui.save(SimpleNamespace(),mode,uuid4(),FormData(v))
            html=response.body.decode()
            self.assertEqual(response.status_code,503);self.assertIn('Tidak ada perubahan disimpan',html)
            self.assertIn('data-uncertain="0"',html);self.assertIn(v['permintaan'],html)
            self.assertNotIn('Hasil penyimpanan belum dapat dipastikan',html)
            if mode=='bayar':self.assertIn('20000,01',html)

    def test_ssr_rejects_company_change_before_publishing_html(self):
        old=(uuid4(),uuid4(),'csrfhash');new=(old[0],uuid4(),'csrfhash')
        with patch.object(ui.web,'_session',return_value=new),self.assertRaises(HTTPException) as caught:
            persediaan_forms.response_page('title','sensitiveoldcontext',old,request=SimpleNamespace())
        self.assertEqual(caught.exception.status_code,409)

    def test_ssr_frame_failure_after_context_guard_does_not_return_old_body(self):
        with patch.object(persediaan_forms,'check_response_context'),patch.object(ui.web,'_page',side_effect=ui.psycopg.OperationalError('frame unavailable')):
            response=persediaan_forms.response_page('title','sensitiveoldcontext',(uuid4(),uuid4(),'x'),request=SimpleNamespace())
        self.assertEqual(response.status_code,503);self.assertNotIn('sensitiveoldcontext',response.body.decode())
        self.assertIn('no-store',response.headers['Cache-Control'])

    def test_conflict_reload_historical_invoice_does_not_show_current_payable(self):
        source=dict(id=uuid4(),nomor='PB-QA',jenis='masuk',pengganti=uuid4(),pembalik=uuid4(),asal=None,total=6500000,snapshot=dict(pemasok=dict(nama='QA')))
        with patch.object(gate,'writable',return_value=True):html=ui.editor(uuid4(),values(),invoice=source,state=dict(remaining=6500000),error='stale')
        self.assertIn('histori',html);self.assertNotIn('Sisa seluruh pembayaran tercatat:',html)

    def test_history_balance_is_global_while_cards_are_bounded(self):
        from app import list_paging as paging
        self.assertEqual(paging.DEFAULT_SIZE,20)
        for count in paging.SIZES:
            with self.subTest(per_page=count):
                token=paging._current.set(paging.Preferences(size=count))
                try:
                    conn=Connection(row=(6500000,106,105),rows=[])
                    with patch.object(gate,'installed',return_value=True):
                        result=d.state(conn,dict(id=uuid4(),total=6500000),page=2)
                    self.assertEqual((result['paid'],result['remaining'],result['has_history']),(6500000,0,True))
                    self.assertEqual(result['more'],count<100) # 105 payment roots: page2 at100 is the last page.
                    sql,args=conn.calls[-1];self.assertIn('LIMIT '+str(count)+' OFFSET',sql);self.assertEqual(args[-1],count)
                    self.assertIn('p.asal_id IN',sql)
                    with patch.object(gate,'installed',return_value=True):
                        with self.assertRaises(d.IsianTidakValid):d.state(conn,dict(id=uuid4(),total=6500000),page=0)
                finally:paging._current.reset(token)

    def test_historical_invoice_is_not_current_payable(self):
        invoice=dict(total=6500000,pengganti=uuid4(),pembalik=uuid4())
        html=ui.summary_html(invoice,dict(paid=0,remaining=6500000))
        self.assertIn('histori',html);self.assertNotIn('Sisa utang',html)

if __name__=='__main__':unittest.main()
