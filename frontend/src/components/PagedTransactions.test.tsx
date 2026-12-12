import {beforeEach,it,expect,vi} from 'vitest';
import {render,screen,waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {createMemoryRouter,RouterProvider,useLocation,Link} from 'react-router-dom';
import {PagedTransactions,type TransactionRow} from './PagedTransactions';
let mobile=true;
const rows:TransactionRow[]=Array.from({length:12},(_,i)=>({id:String(i+1),date:i<11?'2026-12-09':'2026-11-30',name:'Pemasok contoh dengan nama panjang '+(i+1),number:'TP-'+(i+1),amount:'987654321012345',status:'Belum dibayar',to:'/detail/'+(i+1)}));
beforeEach(()=>{sessionStorage.clear();vi.stubGlobal('matchMedia',vi.fn(()=>({matches:mobile,addEventListener:vi.fn(),removeEventListener:vi.fn()})));vi.stubGlobal('requestAnimationFrame',(cb:FrameRequestCallback)=>window.setTimeout(()=>cb(performance.now()),0));vi.stubGlobal('cancelAnimationFrame',(id:number)=>clearTimeout(id));Element.prototype.scrollTo=vi.fn();Element.prototype.scrollIntoView=vi.fn();});
function setup({fail=false,entry='/?per_page=10&q=contoh'}={}){
 const load=vi.fn(async(q:string,page:number,size:number,_signal:AbortSignal)=>{if(fail){fail=false;throw new Error('Gangguan contoh');}const data=rows.filter(r=>r.name.includes(q));return {items:data.slice((page-1)*size,page*size),pagination:{page,per_page:size,more:page*size<data.length,total:data.length}};});
 function Detail(){const l=useLocation();return <><h1>Detail transaksi</h1><Link to={l.state?.returnTo??'/'}>Kembali</Link></>;}
 const cache=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0}}});
 const router=createMemoryRouter([{path:'/',element:<PagedTransactions identity={['actor','tenant','invoices']} title="Tagihan" description="Contoh sintetis" empty="Belum ada" load={load} row={v=>v} onAccessLost={vi.fn()}/>},{path:'/detail/:id',element:<Detail/>}],{initialEntries:[entry]});
 render(<QueryClientProvider client={cache}><RouterProvider router={router}/></QueryClientProvider>);return {load,router,user:userEvent.setup()};
}
it('mobile appends 12 unique cards, groups month once across page boundary and keeps server filter on Back',async()=>{
 mobile=true;const{load,user,router}=setup();await screen.findByText('TP-10');expect(screen.queryByText('TP-11')).not.toBeInTheDocument();
 await user.click(screen.getByRole('button',{name:'Muat berikutnya'}));await screen.findByText('TP-12');expect(document.querySelectorAll('[data-transaction-id]')).toHaveLength(12);
 expect(screen.getAllByRole('heading',{name:'Desember 2026'})).toHaveLength(1);expect(screen.getAllByRole('heading',{name:'November 2026'})).toHaveLength(1);
 expect(load.mock.calls.map(c=>c.slice(0,3))).toEqual([['contoh',1,10],['contoh',2,10]]);
 await user.click(screen.getByText('TP-11'));await screen.findByRole('heading',{name:'Detail transaksi'});await user.click(screen.getByRole('link',{name:'Kembali'}));
 await screen.findByText('TP-12');expect(router.state.location.search).toBe('?per_page=10&q=contoh');expect(document.querySelectorAll('[data-transaction-id]')).toHaveLength(12);await waitFor(()=>expect(screen.getByText('TP-11').closest('a')).toHaveFocus());
});
it('desktop requests only selected server page size and never appends',async()=>{
 mobile=false;const{load,user}=setup();await screen.findByText('TP-10');await user.click(screen.getByRole('button',{name:'Berikutnya'}));await screen.findByText('TP-12');expect(screen.queryByText('TP-1')).not.toBeInTheDocument();
 expect(load.mock.calls.at(-1)?.slice(0,3)).toEqual(['contoh',2,10]);await user.selectOptions(screen.getByRole('combobox',{name:'Jumlah per halaman'}),'20');await screen.findByText('TP-1');expect(load.mock.calls.at(-1)?.slice(0,3)).toEqual(['contoh',1,20]);
});
it('failure can be retried without losing filter; empty search does not reuse previous cards',async()=>{
 mobile=true;const{user,load}=setup({fail:true});await screen.findByRole('alert');await user.click(screen.getByRole('button',{name:'Coba lagi'}));await screen.findByText('TP-1');
 const search=screen.getByRole('textbox',{name:'Cari nomor atau pemasok'});await user.clear(search);await user.type(search,'tidak ada');await user.click(screen.getByRole('button',{name:'Cari'}));await screen.findByText('Belum ada');expect(screen.queryByText('TP-1')).not.toBeInTheDocument();expect(load.mock.calls.at(-1)?.slice(0,3)).toEqual(['tidak ada',1,10]);
});
it('tampered restore state cannot download unbounded history',async()=>{
 mobile=true;const key='lajur-list-position:actor:tenant:invoices?per_page=10&q=contoh';
 sessionStorage.setItem(key,JSON.stringify({y:0,top:0,anchor:'12',pages:10000}));
 const{load}=setup();sessionStorage.setItem(key,JSON.stringify({y:0,top:0,anchor:'12',pages:10000}));await screen.findByText('TP-10');await waitFor(()=>expect(load).toHaveBeenCalledTimes(1));expect(screen.queryByText('TP-11')).not.toBeInTheDocument();
});

it('shows the page action and named filters before data arrives; section headings remain visible by default',async()=>{
 mobile=false;
 const load=vi.fn(()=>new Promise<never>(()=>{}));
 const router=createMemoryRouter([{path:'/',element:<PagedTransactions identity={['pending']} title="Tagihan" titleRole="page" description="Daftar sintetis" action={<Link to="/baru">Tambah tagihan</Link>} filters={<label>Jenis<select defaultValue="all"><option value="all">Semua</option></select></label>} empty="Belum ada" load={load} row={(v:TransactionRow)=>v} onAccessLost={vi.fn()}/>},{path:'/baru',element:<h2>Formulir tagihan</h2>}]);
 const cache=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:0}}});
 render(<QueryClientProvider client={cache}><RouterProvider router={router}/></QueryClientProvider>);
 expect(screen.getByRole('region',{name:'Tagihan'})).toContainElement(screen.getByRole('link',{name:'Tambah tagihan'}));
 expect(screen.getByRole('heading',{name:'Tagihan'})).toHaveClass('transaction-page-title');
 expect(screen.getByRole('combobox',{name:'Jenis'})).toBeEnabled();
 expect(screen.getByRole('status')).toHaveTextContent('Memuat data');
 const user=userEvent.setup();await user.tab();expect(screen.getByRole('link',{name:'Tambah tagihan'})).toHaveFocus();await user.keyboard('{Enter}');expect(await screen.findByRole('heading',{name:'Formulir tagihan'})).toBeVisible();
});
it('keeps contextual section headings and omits an empty action area',async()=>{
 mobile=false;setup();await screen.findByText('TP-1');
 expect(screen.getByRole('heading',{name:'Tagihan'})).not.toHaveClass('transaction-page-title');
 expect(document.querySelector('.transaction-heading-actions')).toBeNull();
});
