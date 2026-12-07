"""Transaction list adapter/pagination presentation, synthetic inputs and Node only."""
from contextlib import nullcontext
from datetime import date,datetime,timezone
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
from uuid import UUID
import json,shutil,subprocess,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import daftar_transaksi_mobile as mobile,biaya69_tampilan as expense
from app import dokumen_biaya_draf_web as expense_web,tagihan47_detail as invoice
from app import faktur_jasa_web as service,penawaran_tampilan as quote,pemesanan_tampilan as order,pengiriman_tampilan as shipping,list_paging as paging
from app import list_paging_client

ROOT=str(UUID(int=7001))

def record(i,day=date(2026,12,20),total=11100000,remaining=8100000,recurring=False):
    return(str(UUID(int=7000+i)),'BY-2026-'+str(i),day,'REF',2,total,True,'Penerima contoh '+str(i),total-remaining,remaining,*((str(UUID(int=9000)),str(UUID(int=9001)),i)if recurring else(None,None,None)))

class Node:
    def __init__(self,tag,attrs=None,parent=None):self.tag=tag;self.attrs=attrs or{};self.parent=parent;self.children=[];self.text=''
    def find(self,tag=None,attr=None):
        return[n for n in self.walk()if(tag is None or n.tag==tag)and(attr is None or attr in n.attrs)]
    def walk(self):return[self,*[n for child in self.children for n in child.walk()]]
class HTML(HTMLParser):
    def __init__(self,source):super().__init__();self.root=Node('root');self.stack=[self.root];self.feed(source)
    def handle_starttag(self,tag,attrs):
        node=Node(tag,dict(attrs),self.stack[-1]);self.stack[-1].children.append(node)
        if tag not in('input','br','hr','meta','link','img','source','wbr'):self.stack.append(node)
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,0,-1):
            if self.stack[i].tag==tag:self.stack=self.stack[:i];break
    def handle_data(self,data):self.stack[-1].text+=data

class MobileTransactions70(unittest.TestCase):
    def node(self,source):
        node=shutil.which('node')
        if not node:self.skipTest('Node unavailable')
        result=subprocess.run([node],input=source,text=True,capture_output=True,timeout=10)
        self.assertEqual(result.returncode,0,result.stderr);return json.loads(result.stdout)

    def test_calendar_month_keys_include_year_and_match_jakarta_display(self):
        self.assertEqual(mobile.month('2026-12-31'),('2026-12','Desember 2026'))
        self.assertEqual(mobile.month('2027-01-01'),('2027-01','Januari 2027'))
        self.assertNotEqual(mobile.month('2027-01-01')[0],mobile.month('2026-01-01')[0])
        self.assertEqual(mobile.month(datetime(2026,12,31,18,tzinfo=timezone.utc)),('2027-01','Januari 2027'))
        self.assertEqual(mobile.month(None),('unknown','Tanggal belum tersedia'))

    def test_native_card_has_exact_detail_stable_key_and_no_nested_links(self):
        path='/biaya/dokumen/'+ROOT
        source=mobile.row(['<a href="'+path+'">BY-1</a>','other'],day='2026-12-07',url=path,number='BY-1',party='Penerima <contoh>',amount='Rp1.000.000.000.000,00',status='Dibayar sebagian',marker='Berulang')
        tree=HTML(source).root;rows=tree.find('tr',attr='data-row-key');self.assertEqual(rows[0].attrs['data-row-key'],path)
        anchors=tree.find('a');self.assertEqual(len(anchors),2)
        card=next(a for a in anchors if a.attrs.get('class')=='transaction-mobile-card')
        self.assertEqual(card.attrs['href'],path);self.assertIn('Penerima <contoh>',card.attrs['aria-label'])
        self.assertFalse(any(n.tag=='a'for child in card.children for n in child.walk()))
        self.assertNotIn('onclick',source);self.assertNotIn('tabindex="-1"',source)
        self.assertIn('Rp1.000.000.000.000,00',source);self.assertIn('&lt;contoh&gt;',source)
        self.assertIn('white-space:normal',mobile.STYLE);self.assertIn('overflow-wrap:anywhere',mobile.STYLE)
        self.assertNotIn('text-overflow:ellipsis',mobile.STYLE)

    def test_nonfinancial_master_omits_missing_facts_and_keeps_original_actions_once(self):
        source=mobile.row([('<input name="selected" type="checkbox" value="ABC">',{'data-mobile-actions':'1'}),'Satuan'],party='Kilogram',row_key='satuan:kg')
        tree=HTML(source).root
        self.assertEqual(tree.find('tr')[0].attrs['data-row-key'],'satuan:kg')
        self.assertEqual(len(tree.find('input')),1);self.assertEqual(len(tree.find('a')),0)
        self.assertNotIn('class="transaction-date"',source);self.assertNotIn('class="transaction-amount"',source)
        self.assertNotIn('Tanggal belum tersedia',source);self.assertNotIn('Rp0',source)
        self.assertIn('transaction-shared-actions',source)
        self.assertEqual(mobile._url('/jurnal-manual/draf/'+ROOT),'/jurnal-manual/draf/'+ROOT)

    def test_invalid_or_external_detail_never_becomes_a_link(self):
        for url in('https://evil.invalid/'+ROOT,'/biaya/dokumen/../hapus','/biaya/dokumen/'+ROOT+'/hapus','javascript:alert(1)','/produk/not-uuid'):
            source=mobile.row(['number'],url=url,number='BY-1',party='Penerima')
            self.assertFalse(HTML(source).root.find('a'))
        with self.assertRaises(ValueError):mobile.row([('x',{'onclick':'bad'})])

    def test_expense_server_window_one_primary_list_and_month_grouping(self):
        rows=[record(i)for i in range(1,12)]+[record(12,date(2026,11,30))]
        first=HTML(expense.transaction_table(rows,limit=10)).root
        self.assertEqual(len(first.find('table',attr='data-list-primary')),1)
        self.assertEqual(len(first.find('tr',attr='data-transaction-row')),10)
        self.assertEqual(len(first.find('tr',attr='data-list-decoration')),1)
        second=HTML(expense.transaction_table(rows[10:],limit=10)).root
        self.assertEqual(len(second.find('tr',attr='data-transaction-row')),2)
        self.assertEqual([n.attrs['data-transaction-month']for n in second.find('tr',attr='data-list-decoration')],['2026-12','2026-11'])
        self.assertEqual(len(first.find('tr',attr='data-transaction-row')[0].children),8)

    def test_amount_or_number_sort_stays_in_server_order_without_month_headings(self):
        rows=[record(2,date(2026,11,1),total=90000),record(1,date(2026,12,1),total=100)]
        tree=HTML(expense.transaction_table(rows,limit=10,group_months=False)).root
        self.assertFalse(tree.find('tr',attr='data-list-decoration'))
        self.assertEqual([n.attrs['data-row-key']for n in tree.find('tr',attr='data-transaction-row')],['/biaya/dokumen/'+rows[0][0],'/biaya/dokumen/'+rows[1][0]])

    def test_loading_and_empty_are_distinct_and_markers_remain_visible(self):
        self.assertIn('Memuat biaya…',expense.transaction_table())
        self.assertNotIn('Tidak ada biaya',expense.transaction_table())
        self.assertIn('Tidak ada biaya yang sesuai filter',expense.transaction_table([]))
        tree=HTML(expense.transaction_table([record(1,recurring=True),record(2)],limit=10)).root
        cards=[a for a in tree.find('a')if a.attrs.get('class')=='transaction-mobile-card']
        self.assertEqual(len(cards),2)
        html=expense.transaction_table([record(1,recurring=True),record(2)],limit=10)
        self.assertIn('transaction-marker">Berulang',html);self.assertIn('transaction-marker">Sekali',html)
        self.assertNotIn('position:fixed',mobile.STYLE)

    def test_ten_then_two_append_has_twelve_unique_records_two_months_and_correct_count(self):
        script=mobile.SCRIPT.split('<script>')[1].split('</script>')[0]
        harness=r'''
const handlers={};const status={textContent:''};const footer={dataset:{infiniteReady:'1'},querySelector:()=>status};
const panel={querySelector:()=>footer};const body={children:[],closest:()=>panel,querySelectorAll:()=>body.children.filter(r=>r.kind==='record')};
function row(kind,month,key){return {kind,hidden:false,dataset:{transactionMonth:month,rowKey:key},matches:s=>s==='[data-transaction-row]'?kind==='record':s==='[data-list-decoration="month"]'?kind==='month':false,remove(){body.children=body.children.filter(r=>r!==this)}};}
const document={documentElement:{dataset:{}},querySelectorAll:()=>[body],addEventListener:(n,fn)=>handlers[n]=fn,dispatchEvent:e=>handlers[e.type]?.()};
const matchMedia=()=>({matches:true,addEventListener(){}}),queueMicrotask=fn=>fn();class CustomEvent{constructor(type){this.type=type;}}
body.children.push(row('month','2026-12'));for(let i=1;i<=10;i++)body.children.push(row('record','2026-12','id'+i));
'''
        after=r'''
const append=()=>body.children.push(row('month','2026-12'),row('record','2026-12','id11'),row('month','2026-11'),row('record','2026-11','id12'));
append();handlers['lajur:tables-updated']();append();handlers['lajur:tables-updated']();
console.log(JSON.stringify({keys:body.children.filter(r=>r.kind==='record').map(r=>r.dataset.rowKey),headings:body.children.filter(r=>r.kind==='month'&&!r.hidden).map(r=>r.dataset.transactionMonth),count:status.textContent}));
'''
        out=self.node(harness+script+after)
        self.assertEqual(out['keys'],['id'+str(i)for i in range(1,13)])
        self.assertEqual(out['headings'],['2026-12','2026-11']);self.assertEqual(out['count'],'12 baris ditampilkan')

    def test_late_previous_filter_append_is_rejected_by_existing_generation_guard(self):
        source=list_paging_client.SCRIPT
        load=source[source.index(' async function load(s){'):source.index(' for(const footer of main.querySelectorAll')]
        stop=source[source.index(' function stop(){'):source.index(" document.addEventListener('submit'")]
        harness=r'''
let generation=0,active=null,resolveFetch,appends=0;const narrow={matches:true},next=()=>'/biaya?page=2',allowed=()=>true,pump=()=>{};
class AbortController{constructor(){this.signal={aborted:false};}abort(){this.signal.aborted=true;}}
const setTimeout=()=>1,clearTimeout=()=>{};const fetch=()=>new Promise(r=>resolveFetch=r);
const s={busy:false,footer:{dataset:{listPage:'1',listKey:'page',listSize:'10'},setAttribute(){},removeAttribute(){}},button:{disabled:false},status:{},items:{append(){appends++}}};const states=new Set([s]);
'''
        out=self.node(harness+load+stop+"(async()=>{const pending=load(s);stop();resolveFetch({ok:true,text:async()=>'<old-filter/>'});await pending;console.log(JSON.stringify({appends,generation,aborted:s.controller.signal.aborted}));})();")
        self.assertEqual(out,dict(appends=0,generation=1,aborted=True))

    def test_actual_pager_deduplicates_transaction_keys_before_counting_but_keeps_page_metadata(self):
        script=list_paging_client.SCRIPT
        block=script[script.index('   const rows=realRows(source.node);'):script.index('   if(token!==generation||main.dataset.company')]
        append=script[script.index('   s.items.append(fragment);'):script.index('   const keepFocus=')]
        harness=r'''
function row(key,decoration=false){return{dataset:{rowKey:key},matches:s=>s==='[data-list-decoration]'&&decoration};}
const existing=[row('id1'),row('id2')],incoming=[row('',true),row('id2'),row('id3'),row('id3'),row('id4')];
const fresh={dataset:{listPage:'2'}},key='page',source={node:{children:incoming}};
const realRows=node=>node.children.filter(row=>!row.matches('[data-list-decoration]'));
const document={createDocumentFragment:()=>({children:[],append(row){this.children.push(row)}}),importNode:row=>({dataset:{...row.dataset},matches:row.matches})};
const s={footer:{dataset:{listSize:'10'}},loaded:2,items:{children:existing,closest:()=>({}),append(fragment){this.children.push(...fragment.children);}}};
'''
        out=self.node(harness+block+append+"console.log(JSON.stringify({loaded:s.loaded,keys:realRows(s.items).map(row=>row.dataset.rowKey),newPages:realRows(s.items).slice(2).map(row=>row.dataset.navigationListPage),decoration:s.items.children.filter(r=>r.matches('[data-list-decoration]')).length}));")
        self.assertEqual(out,dict(loaded=4,keys=['id1','id2','id3','id4'],newPages=['2','2'],decoration=1))
        out=self.node(harness+"s.items.closest=()=>null;"+block+append+"console.log(JSON.stringify({loaded:s.loaded,rows:realRows(s.items).length}));")
        self.assertEqual(out,dict(loaded=6,rows=6))

    def test_filter_form_precedes_cards_and_pager_keeps_server_filter_and_size(self):
        request=SimpleNamespace(query_params={'jenis':'berulang','status':'sebagian','urut':'jumlah_desc'})
        conn=Mock();conn.execute.return_value.fetchall.return_value=[]
        captured={}
        def stream(title,session,request,load,scaffold,**kwargs):captured.update(html=load(),scaffold=scaffold);return captured
        token=paging._current.set(paging.Preferences(size=10,path='/biaya'))
        try:
            with patch.object(expense_web.web,'_principal',return_value=nullcontext(conn)),patch.object(expense_web.web,'_stream_page',side_effect=stream),patch.object(expense_web.daftar69,'load',return_value=[record(i)for i in range(1,12)])as reader:
                expense_web.daftar_dokumen(request,('actor','company','hash'),q='Sewa')
            html=captured['html'];self.assertLess(html.index('aria-label="Cari dan filter biaya"'),html.index('data-transaction-list'))
            self.assertIn('name="q"',html);self.assertIn('value="Sewa"',html);self.assertFalse(HTML(html).root.find('tr',attr='data-list-decoration'))
            self.assertEqual(reader.call_args.kwargs['jenis'],'berulang');self.assertEqual(reader.call_args.kwargs['urut'],'jumlah_desc')
            links=[a.attrs.get('href')for a in HTML(html).root.find('a')]
            next_url=next(url for url in links if url and'page=2'in url)
            for part in('per_page=10','jenis=berulang','status=sebagian','urut=jumlah_desc','q=Sewa'):self.assertIn(part,next_url)
        finally:paging._current.reset(token)

    def test_sales_invoice_service_commercial_and_delivery_have_one_primary_tbody(self):
        r=dict(id=ROOT,nomor='TB-1',tanggal='2026-12-07',pelanggan_label='Pelanggan contoh',aksi='buat',total_minor=11100000,sisa_minor=1000000,kredit_minor=0)
        quote_record=dict(id=ROOT,nomor='PN-1',status='draf',snapshot=dict(isian=dict(tanggal='2026-12-07',jatuh_tempo='2027-01-07'),pelanggan=dict(nama='Pelanggan contoh'),total_minor=11100000))
        delivery=dict(id=ROOT,nomor='PG-1',aksi='buat',tanggal='2026-12-07',jumlah='60',snapshot=dict(pesanan=dict(nomor='PS-1',pelanggan=dict(nama='Pelanggan contoh')),item=dict(nama='Beras',jumlah='60',satuan='karung')))
        screens=[invoice.listing([r],filters_html='<form id="filters"></form>'),service.list_html([(ROOT,'FJ-1','Pelanggan contoh',date(2026,12,7),date(2027,1,7),True,11100000)]),quote.listing([quote_record],1,False),order.listing([dict(quote_record,status='open')],1,False),shipping.listing([delivery],1,False)]
        for html in screens:
            tree=HTML(html).root;self.assertEqual(len(tree.find('table',attr='data-list-primary')),1)
            self.assertEqual(len(tree.find('tbody')),1);self.assertEqual(len(tree.find('tr',attr='data-transaction-row')),1)
            cards=[a for a in tree.find('a')if a.attrs.get('class')=='transaction-mobile-card'];self.assertEqual(len(cards),1)
        self.assertIn('60 karung',screens[-1]);self.assertNotIn('Rp60',screens[-1])
        self.assertIn('Sisa piutang',screens[0]);self.assertIn('Kredit pelanggan',screens[0])

if __name__=='__main__':unittest.main()
