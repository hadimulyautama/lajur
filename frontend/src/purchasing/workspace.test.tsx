import {readFileSync} from 'node:fs';
import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {act,cleanup,render,screen,waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {PurchaseWorkspaces,familyOf} from './workspace';

const shell=(JSON.parse(readFileSync('src/purchasing/fixtures/server-shell.json','utf8')) as Record<string,string>).purchasing;
const id=(n:number)=>n.toString(16).padStart(8,'0')+'-1111-4111-8111-111111111111';
const reply=(value:unknown)=>new Response(JSON.stringify(value),{status:200,headers:{'Content-Type':'application/json'}});
let calls:string[];
beforeEach(()=>{
 calls=[];sessionStorage.clear();
 vi.stubGlobal('matchMedia',vi.fn(()=>({matches:false,addEventListener:vi.fn(),removeEventListener:vi.fn()})));
 vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL)=>{
  const url=new URL(String(input),'https://fixture.invalid');calls.push(url.pathname+url.search);
  if(url.pathname.endsWith('/bootstrap'))return reply({api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Fixture',csrf_token:'c'.repeat(43),today:'2026-12-25',capabilities:{read:true,write:true}});
  const kind=url.searchParams.get('kind');
  if(url.pathname.endsWith('/assets')){const stage=url.searchParams.get('stage');return reply({items:[{id:id(6),kind:'pembelian',number:'PA-'+stage,date:'2026-12-25',supplier:{value:id(5),label:'Pemasok aset'},amount_minor:'66600',status:stage==='tagihan'?'lunas':'disetujui'}],pagination:{page:1,per_page:20,more:false,total:1}});}
  const items=url.pathname==='/api/v1/purchasing/documents'?[{id:id(kind==='pesanan'?4:3),kind,number:kind==='pesanan'?'PO-1':'PP-1',revision:1,date:'2026-12-25',supplier:{value:id(5),label:'Pemasok fixture'},total_minor:'60000',tax_undetermined:kind==='pesanan',status:'tercatat'}]:[];
  return reply({items,pagination:{page:1,per_page:20,more:false,total:items.length}});
 }));
});
afterEach(()=>{cleanup();document.body.replaceChildren();history.replaceState(null,'','/');vi.unstubAllGlobals();});
function mount(path:string){
 history.replaceState(null,'',path);
 document.body.innerHTML='<main id="main-content" tabindex="-1">'+shell+'<div id="lajur-purchase-documents"></div></main>';
 const node=document.getElementById('lajur-purchase-documents')!;
 render(<PurchaseWorkspaces node={node} initial={familyOf(location.pathname)!}/>,{container:node});
 return document.querySelector('[data-purchase-shell]');
}
const tab=(stage:string)=>document.querySelector<HTMLAnchorElement>('[data-purchase-stage="'+stage+'"]')!;
const selected=()=>[...document.querySelectorAll<HTMLElement>('[data-purchase-stage][aria-current]')].map(a=>a.dataset.purchaseStage);

it('switches between quotes and orders by reading only the next list',async()=>{
 const before=mount('/pembelian?tab=penawaran');
 await screen.findByText('PP-1');expect(selected()).toEqual(['penawaran']);
 expect(screen.getByRole('link',{name:/PP-1/}).getAttribute('href')).toBe('/pembelian/dokumen/'+id(3));
 calls.length=0;await userEvent.click(tab('pemesanan'));
 await screen.findByText('PO-1');
 expect(calls).toEqual(['/api/v1/purchasing/documents?kind=pesanan&q=&status=semua&page=1&per_page=20']);
 expect(location.pathname+location.search).toBe('/pembelian?tab=pemesanan');
 expect(screen.getByText('Total sementara · PPN belum ditetapkan')).toBeTruthy();
 expect(screen.getByRole('link',{name:'Tambah Pemesanan'}).getAttribute('href')).toBe('/pembelian/baru?jenis=pesanan');
 expect(selected()).toEqual(['pemesanan']);expect(document.querySelector('[data-purchase-shell]')).toBe(before);
});
it('keeps the page while moving across every tab family, including browser Back',async()=>{
 const before=mount('/pembelian?tab=penawaran');await screen.findByText('PP-1');
 await userEvent.click(tab('penerimaan'));await screen.findByText('Belum ada penerimaan yang cocok.');
 expect(selected()).toEqual(['penerimaan']);expect(document.getElementById('lajur-receiving')?.dataset.settlements).toBe('1');
 await userEvent.click(tab('retur'));await screen.findByText('Retur Pembelian',{selector:'h2'});
 expect(location.pathname).toBe('/pembelian/penyelesaian/retur');expect(selected()).toEqual(['retur']);
 await userEvent.click(tab('tagihan'));await screen.findByText('Tagihan Pembelian',{selector:'h2'});
 act(()=>history.back());await screen.findByText('Retur Pembelian',{selector:'h2'});
 act(()=>history.back());await waitFor(()=>expect(document.getElementById('lajur-receiving')).toBeTruthy());
 act(()=>history.back());await screen.findByText('PP-1');
 expect(selected()).toEqual(['penawaran']);expect(document.querySelector('[data-purchase-shell]')).toBe(before);
});
it('leaves forms, modified clicks and other pages to the browser',async()=>{
 mount('/pembelian?tab=penawaran');await screen.findByText('PP-1');
 // Reports whether the workspace took the click; jsdom never follows the link.
 const click=(link:HTMLElement,init={})=>{let taken=false;window.addEventListener('click',e=>{taken=e.defaultPrevented;e.preventDefault();},{once:true});link.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,...init}));return taken;};
 expect(click(tab('pemesanan'),{metaKey:true})).toBe(false);expect(click(tab('utang'))).toBe(false);
 history.replaceState(null,'','/pembelian/penyelesaian/baru/invoice/'+id(9));
 expect(click(tab('pemesanan'))).toBe(false);
});
it('filters by status in the address and drops an unknown value',async()=>{
 mount('/pembelian?tab=pemesanan&status=lunas&page=2');await screen.findByText('PO-1');
 const lists=()=>calls.filter(path=>path.includes('kind='));expect(lists().at(-1)).toContain('status=semua&page=2');
 await userEvent.selectOptions(screen.getByLabelText('Status'),'belum_diterima');
 await waitFor(()=>expect(lists().at(-1)).toContain('kind=pesanan&q=&status=belum_diterima&page=1'));
 expect(location.search).toBe('?tab=pemesanan&status=belum_diterima');
});

const sections='<nav class="purchase-sections"><a href="/pembelian?tab=penawaran" aria-current="page">Barang Persediaan</a><a href="/pembelian-aset">Aset Tetap</a></nav>';
const assetTabs='<nav data-asset-navigation hidden>'+['penawaran','pemesanan','penerimaan','tagihan'].map(stage=>'<a href="/pembelian-aset?tab='+stage+'" data-asset-stage="'+stage+'">'+stage+'</a>').join('')+'</nav>';
const assetTab=(stage:string)=>document.querySelector<HTMLAnchorElement>('[data-asset-stage="'+stage+'"]')!;
it('moves to fixed assets and back inside the same page',async()=>{
 const before=mount('/pembelian?tab=penawaran');before!.insertAdjacentHTML('beforeend',sections+assetTabs);await screen.findByText('PP-1');
 await userEvent.click(screen.getByText('Aset Tetap'));await screen.findByText('PA-penawaran');
 const goods=document.querySelector<HTMLElement>('[data-purchase-navigation]')!,assets=document.querySelector<HTMLElement>('[data-asset-navigation]')!;
 expect([goods.hidden,assets.hidden]).toEqual([true,false]);expect(assetTab('penawaran').getAttribute('aria-current')).toBe('page');
 expect(screen.getByText('Aset Tetap',{selector:'.purchase-sections a'}).getAttribute('aria-current')).toBe('page');
 calls.length=0;await userEvent.click(assetTab('tagihan'));await screen.findByText('PA-tagihan');
 expect(calls).toEqual(['/api/v1/purchasing/documents/assets?stage=tagihan&q=&status=semua&page=1&per_page=20']);
 expect(screen.getByText('Lunas',{selector:'td'})).toBeTruthy();expect(screen.getByRole('link',{name:/PA-tagihan/}).getAttribute('href')).toBe('/pembelian-aset/dokumen/'+id(6)+'?tab=tagihan');
 expect(screen.getByRole('link',{name:'Pembelian Langsung'})).toBeTruthy();expect(screen.getByRole('link',{name:'Pembelian Aset terdahulu'})).toBeTruthy();
 await userEvent.click(assetTab('penerimaan'));await screen.findByText('PA-penerimaan');expect(screen.queryByRole('link',{name:/^Tambah|Pembelian Langsung$/})).toBeNull();
 act(()=>history.back());await screen.findByText('PA-tagihan');
 act(()=>history.back());await screen.findByText('PA-penawaran');
 act(()=>history.back());await waitFor(()=>expect(location.pathname+location.search).toBe('/pembelian?tab=penawaran'));await screen.findByText('PP-1');
 expect([goods.hidden,assets.hidden]).toEqual([false,true]);expect(document.querySelector('[data-purchase-shell]')).toBe(before);
});
it('opens the other category as a page when its tabs are not in the shell',async()=>{
 const before=mount('/pembelian?tab=penawaran');before!.insertAdjacentHTML('beforeend',sections);await screen.findByText('PP-1');
 let taken=true;window.addEventListener('click',e=>{taken=e.defaultPrevented;e.preventDefault();},{once:true});
 screen.getByText('Aset Tetap').click();expect(taken).toBe(false);
});
