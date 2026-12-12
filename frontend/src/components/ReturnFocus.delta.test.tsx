import {beforeEach,expect,it,vi} from 'vitest';
import {act,fireEvent,render,screen,waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {useLayoutEffect,useRef} from 'react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {createMemoryRouter,Link,Outlet,RouterProvider,useLocation} from 'react-router-dom';
import {PagedTransactions,type Page,type TransactionRow} from './PagedTransactions';
const row:TransactionRow={id:'origin',date:'2026-12-12',name:'Pemasok sintetis',number:'FOCUS-001',amount:'10000',status:'Aktif',to:'/detail'};
let frames:Map<number,FrameRequestCallback>,nextFrame:number;
beforeEach(()=>{sessionStorage.clear();frames=new Map();nextFrame=1;
 vi.stubGlobal('requestAnimationFrame',(callback:FrameRequestCallback)=>{const n=nextFrame++;frames.set(n,callback);return n;});vi.stubGlobal('cancelAnimationFrame',(id:number)=>frames.delete(id));
 vi.stubGlobal('matchMedia',()=>({matches:false,addEventListener:vi.fn(),removeEventListener:vi.fn()}));Element.prototype.scrollTo=vi.fn();Element.prototype.scrollIntoView=vi.fn();
});
async function frame(){await act(async()=>{for(const[id,callback]of [...frames]){frames.delete(id);callback(performance.now());}});}
function setup(){
 let returning=false,resolve:((page:Page<TransactionRow>)=>void)|undefined;
 const result=(items:TransactionRow[]):Page<TransactionRow>=>({items,pagination:{page:1,per_page:10,total:items.length,more:false}});
 const load=vi.fn(()=>returning?new Promise<Page<TransactionRow>>(r=>{resolve=r;}):Promise.resolve(result([row])));
 function Frame(){const location=useLocation(),previous=useRef(location.pathname);useLayoutEffect(()=>{if(previous.current!==location.pathname){previous.current=location.pathname;document.getElementById('main-content')?.focus();}},[location.pathname]);return <main id="main-content" tabIndex={-1}><Outlet/></main>;}
 function Detail(){const location=useLocation();return <><h2>Detail sintetis</h2><Link to={location.state?.returnTo??'/'}>Kembali</Link></>;}
 const cache=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:300000}}});
 const router=createMemoryRouter([{element:<Frame/>,children:[{path:'/',element:<PagedTransactions identity={['actor-a','company-a']} title="Pembayaran" description="Uji fokus" empty="Tidak ada baris" load={load} row={v=>v} onAccessLost={vi.fn()}/>},{path:'/detail',element:<Detail/>}]}],{initialEntries:['/?q=Pemasok&kind=advance_refund&per_page=10']});
 render(<QueryClientProvider client={cache}><RouterProvider router={router}/></QueryClientProvider>);const user=userEvent.setup();
 return {router,user,load,async back(){await screen.findByText('FOCUS-001');await user.click(screen.getByText('FOCUS-001'));await screen.findByRole('heading',{name:'Detail sintetis'});returning=true;await user.click(screen.getByRole('link',{name:'Kembali'}));await waitFor(()=>expect(resolve).toBeTypeOf('function'));},async ready(items:TransactionRow[]=[row]){await act(async()=>resolve!(result(items)));await waitFor(()=>expect(screen.queryByText('Memuat data…')).not.toBeInTheDocument());await waitFor(()=>expect(frames.size).toBeGreaterThan(0));}};
}
it('restores the origin link after settled refetch, following generic route focus',async()=>{const ui=setup();await ui.back();expect(document.getElementById('main-content')).toHaveFocus();await ui.ready();await frame();expect(screen.getByText('FOCUS-001').closest('a')).toHaveFocus();expect(ui.router.state.location.search).toBe('?q=Pemasok&kind=advance_refund&per_page=10');});
it.each(['missing','disabled'])('falls back to the named search control when the origin is %s',async state=>{const ui=setup();await ui.back();await ui.ready(state==='missing'?[]:[{...row,to:undefined,disabledReason:'Sumber tidak tersedia.'}]);await frame();expect(screen.getByRole('textbox',{name:'Cari nomor atau pemasok'})).toHaveFocus();});
it.each(['keyboard','pointer','focus'])('does not override %s interaction while return data is pending',async kind=>{const ui=setup();await ui.back();const search=screen.getByRole('textbox',{name:'Cari nomor atau pemasok'});if(kind==='keyboard'){fireEvent.keyDown(document,{key:'Tab'});search.focus();}else if(kind==='pointer'){fireEvent.pointerDown(search);search.focus();}else search.focus();await ui.ready();await frame();expect(search).toHaveFocus();});
it('does not steal focus after a frame is queued and the user moves to search',async()=>{const ui=setup();await ui.back();await ui.ready();const search=screen.getByRole('textbox',{name:'Cari nomor atau pemasok'});await ui.user.click(search);await frame();expect(search).toHaveFocus();});
it('cancels a return frame when the user leaves before it runs',async()=>{const ui=setup();await ui.back();await ui.ready();await act(async()=>{await ui.router.navigate('/detail');});await frame();expect(document.getElementById('main-content')).toHaveFocus();expect(screen.getByRole('heading',{name:'Detail sintetis'})).toBeVisible();});
