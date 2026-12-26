import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {act,cleanup,render,screen} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {SalesDocumentsRoot} from './App';
import type {components} from '../api/sales-documents.generated';

type Row=components['schemas']['SalesDocument'];
const id=(n:number)=>n.toString(16).padStart(8,'0')+'-1111-4111-8111-111111111111';
const reply=(value:unknown)=>new Response(JSON.stringify(value),{status:200,headers:{'Content-Type':'application/json'}});
const base:Row={id:id(3),number:'PN-1',date:'2026-12-25',due_date:'2026-12-31',customer:'Budi',status:'draf',total_minor:'60000',remaining_minor:null,credit_minor:null,delivery:null};
const ROWS:Record<string,Row>={
 penawaran:base,
 pemesanan:{...base,number:'SO-1',status:'open'},
 pengiriman:{...base,number:'SJ-1',status:'tercatat',due_date:null,total_minor:null,delivery:{order_number:'SO-1',item:'Beras',quantity:'2.5',unit:'kg'}},
 jasa:{...base,number:'FJ-1',total_minor:'0'},
 barang:{...base,number:'FB-1',status:'sebagian',due_date:null,remaining_minor:'40000',credit_minor:'0'},
};
let calls:string[],small:boolean;
beforeEach(()=>{
 calls=[];small=false;sessionStorage.clear();
 vi.stubGlobal('matchMedia',vi.fn(()=>({matches:small,addEventListener:vi.fn(),removeEventListener:vi.fn()})));
 vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL)=>{
  const url=new URL(String(input),'https://fixture.invalid');
  if(url.pathname.endsWith('/bootstrap'))return reply({api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Fixture',csrf_token:'c'.repeat(43),today:'2026-12-25',capabilities:{read:true,write:false}});
  calls.push(url.pathname+url.search);
  const status=url.searchParams.get('status');
  return reply({items:[ROWS[url.searchParams.get('stage')!]],pagination:{page:1,per_page:20,more:false,total:status==='semua'?1:null}});
 }));
});
afterEach(()=>{cleanup();document.body.replaceChildren();history.replaceState(null,'','/');vi.unstubAllGlobals();});
function mount(path:string){
 history.replaceState(null,'',path);
 const links=(entries:string[][])=>entries.map(([href,label])=>'<a href="'+href+'"'+(label==='Tagihan'?' data-tab-current="/penjualan /penjualan/barang"':'')+'>'+label+'</a>').join('');
 document.body.innerHTML='<main id="main-content" tabindex="-1"><ol id="page-breadcrumb"></ol><h1 class="page-route-label">Penjualan</h1><div data-sales-nav><nav id="utama">'+links([['/penjualan/penawaran','Penawaran'],['/penjualan/pemesanan','Pemesanan'],['/penjualan/pengiriman','Pengiriman'],['/penjualan','Tagihan'],['/penjualan/retur','Retur']])+'</nav><div id="jenis" data-tab-paths="/penjualan /penjualan/barang">'+links([['/penjualan','Faktur Jasa'],['/penjualan/barang','Faktur Barang']])+'</div></div><div id="lajur-sales-documents"></div></main>';
 render(<SalesDocumentsRoot/>,{container:document.getElementById('lajur-sales-documents')!});
}
const tab=(name:string)=>screen.getByText(name,{selector:'[data-sales-nav] a'});
const marked=()=>[...document.querySelectorAll('[data-sales-nav] [aria-current]')].map(a=>a.textContent);

it('reads only the opened list and marks the right tabs',async()=>{
 mount('/penjualan/penawaran');await screen.findByText('PN-1');
 expect(calls).toEqual(['/api/v1/sales/documents?stage=penawaran&q=&status=semua&page=1&per_page=20']);
 expect(document.getElementById('jenis')!.hidden).toBe(true);expect(marked()).toEqual(['Penawaran']);
 calls.length=0;await userEvent.click(tab('Pengiriman'));await screen.findByText('SJ-1');
 expect(calls).toHaveLength(1);expect(screen.getByText('2,5 kg')).toBeTruthy();expect(screen.queryByRole('link',{name:/Tambah/})).toBeNull();
 await userEvent.click(tab('Tagihan'));await screen.findByText('FJ-1');
 expect(document.getElementById('jenis')!.hidden).toBe(false);expect(marked()).toEqual(['Tagihan','Faktur Jasa']);
 await userEvent.click(tab('Faktur Barang'));await screen.findByText('FB-1');
 expect(marked()).toEqual(['Tagihan','Faktur Barang']);expect(document.getElementById('page-breadcrumb')!.textContent).toBe('PenjualanFaktur Barang');
 expect(screen.getByRole('link',{name:'FB-1'}).getAttribute('href')).toBe('/penjualan/barang/'+id(3));
 act(()=>history.back());await screen.findByText('FJ-1');expect(marked()).toEqual(['Tagihan','Faktur Jasa']);
 expect(document.querySelector('h1')!.textContent).toBe('Penjualan');
});
it('keeps status addresses, drops a status another list does not have and hides an unknown total',async()=>{
 mount('/penjualan/barang?status=lunas');await screen.findByText('FB-1');
 expect(calls.at(-1)).toContain('stage=barang&q=&status=lunas');expect(screen.queryByText(/^\d+ faktur$/)).toBeNull();
 cleanup();mount('/penjualan/pemesanan?status=lunas');await screen.findByText('SO-1');
 expect(calls.at(-1)).toContain('stage=pemesanan&q=&status=semua');expect(screen.getByText('1 pemesanan')).toBeTruthy();
});
it('does not present a draft invoice as zero and leaves Retur to its own page',async()=>{
 mount('/penjualan');await screen.findByText('FJ-1');
 expect([...screen.getByText('FJ-1').closest('tr')!.cells].at(-1)!.textContent).toBe('—');
 expect(screen.getByRole('link',{name:'Riwayat faktur jasa dihapus'})).toBeTruthy();
 const click=new MouseEvent('click',{bubbles:true,cancelable:true});document.addEventListener('click',e=>{expect(e.defaultPrevented).toBe(false);e.preventDefault();},{once:true});
 tab('Retur').dispatchEvent(click);expect(location.pathname).toBe('/penjualan');
 cleanup();small=true;mount('/penjualan');await screen.findByText('Belum diposting');
});
