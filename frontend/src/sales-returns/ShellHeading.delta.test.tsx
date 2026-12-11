import {afterEach,it,expect,vi} from 'vitest';
import {render,screen,cleanup,act} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {SalesReturnsBootstrap} from './main';
vi.mock('./App',()=>({SalesReturnsApplication:()=> <section data-testid="workspace">Daftar sintetis</section>}));
const company='11111111-1111-4111-8111-111111111111';
const session={api_version:'1',actor_id:'22222222-2222-4222-8222-222222222222',company_id:company,company_name:'Sintetis',csrf_token:'synthetic-only',today:'2026-12-11',capabilities:{read:true,write:false}};
function mount(shell=true){return render(<QueryClientProvider client={new QueryClient({defaultOptions:{queries:{retry:false}}})}>{shell&&<header><h1>Retur Penjualan</h1></header>}<SalesReturnsBootstrap companyHint={company} headingInShell={shell}/></QueryClientProvider>);}
afterEach(()=>{cleanup();vi.unstubAllGlobals();vi.restoreAllMocks();});
it('retains one title before during and after bootstrap with a server heading',async()=>{
 let resolve!:(r:Response)=>void;vi.stubGlobal('fetch',vi.fn(()=>new Promise<Response>(r=>{resolve=r;})));
 mount();expect(screen.getAllByRole('heading',{level:1,name:'Retur Penjualan'})).toHaveLength(1);
 expect(screen.getByRole('status')).toHaveTextContent('Memuat akses');
 await act(async()=>resolve(new Response(JSON.stringify(session),{status:200})));
 expect(await screen.findByTestId('workspace')).toBeInTheDocument();
 expect(screen.getAllByRole('heading',{level:1,name:'Retur Penjualan'})).toHaveLength(1);
});
it('retains the server title and retry on a bootstrap failure',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify({code:'unavailable',message:'Fixture gagal',fields:[],request_id:null}),{status:503})));
 mount();expect(await screen.findByRole('alert')).toBeInTheDocument();expect(screen.getByRole('button',{name:'Coba lagi'})).toBeEnabled();
 expect(screen.getAllByRole('heading',{level:1,name:'Retur Penjualan'})).toHaveLength(1);expect(screen.queryByTestId('workspace')).not.toBeInTheDocument();
});
it('standalone compatibility keeps its own heading when the server flag is absent',async()=>{
 vi.stubGlobal('fetch',vi.fn(async()=>new Response(JSON.stringify(session),{status:200})));
 mount(false);expect(await screen.findByTestId('workspace')).toBeInTheDocument();
 expect(screen.getAllByRole('heading',{level:1,name:'Retur Penjualan'})).toHaveLength(1);
});
