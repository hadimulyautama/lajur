import {afterEach,expect,it,vi} from 'vitest';import {cleanup,render,screen} from '@testing-library/react';import userEvent from '@testing-library/user-event';import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {AdjustmentHistory} from './History';import type {Schema,Session} from './api';
const id=(n:number)=>`${String(n).padStart(8,'0')}-1111-4111-8111-111111111111`;
const session:Session={api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Sintetis',csrf_token:'x'.repeat(48),today:'2026-12-26',capabilities:{read:true,write:true}};
const item=(over:Partial<Schema['HistoryItem']>):Schema['HistoryItem']=>({revision:1,current:false,kind:'pisah_komponen',effective:'2026-12-21',recorded_at:'2026-12-26T13:33:29+00:00',reason:'Pemisahan',reference:'BA-1',start:null,component:null,created:[{name:'Rangka',cost_minor:'8000000000'},{name:'Motor',cost_minor:'4000000000'}],used_minor:null,source:null,journal:null,book_before_minor:'12000000000',book_after_minor:'12000000000',...over});
const page=(items:Schema['HistoryItem'][],total=items.length,p=1,size=10):Schema['History']=>({company_id:id(2),acquisition_id:id(3),asset_id:id(4),items,pagination:{page:p,per_page:size as 10,total,more:p*size<total}});
function show(reply:(url:string)=>unknown,status=200){const f=vi.fn(async(url:string)=>new Response(JSON.stringify(url.endsWith('/bootstrap')?session:reply(url)),{status:url.endsWith('/bootstrap')?200:status}));vi.stubGlobal('fetch',f);render(<QueryClientProvider client={new QueryClient()}><AdjustmentHistory expectedCompany={id(2)} acquisitionId={id(3)}/></QueryClientProvider>);return f;}
afterEach(()=>{cleanup();vi.unstubAllGlobals();});
it('names each recorded adjustment, its purchase and its effect without offering a change',async()=>{
 show(()=>page([item({revision:2,current:true,kind:'renovasi',component:'Motor',created:[],used_minor:'1200000000',source:{document_id:id(7),number:'PA-2026-000004'},book_after_minor:'13200000000'}),item({})]));
 await screen.findByText('Renovasi');expect(screen.getByRole('link',{name:'PA-2026-000004'})).toHaveAttribute('href','/pembelian-aset/dokumen/'+id(7)+'?tab=tagihan');
 expect(screen.getByText('Berlaku 21-12-2026 · Revisi 2 · Terbaru')).toBeInTheDocument();expect(screen.getByText('Rp120.000.000,00 menjadi Rp132.000.000,00')).toBeInTheDocument();expect(screen.getByText('Tetap Rp120.000.000,00')).toBeInTheDocument();expect(screen.queryByRole('button',{name:/Simpan|Tinjau/})).not.toBeInTheDocument();
});
it('pages from the server and starts over when the size changes',async()=>{
 const f=show(u=>{const q=new URL(u,'http://x').searchParams;return page([item({revision:Number(q.get('page'))})],12,Number(q.get('page')),Number(q.get('per_page')));});
 await userEvent.click(await screen.findByRole('button',{name:'Berikutnya'}));await screen.findByText('Halaman 2');expect(f.mock.calls.at(-1)![0]).toContain('page=2&per_page=10');
 await userEvent.selectOptions(screen.getByLabelText('Jumlah per halaman'),'20');await screen.findByText('Halaman 1');expect(f.mock.calls.at(-1)![0]).toContain('page=1&per_page=20');
});
it('a failed read never looks like an empty history',async()=>{
 show(()=>({code:'unavailable',message:'Layanan belum tersedia.',fields:[],request_id:null}),503);await screen.findByRole('alert');expect(screen.queryByText('Belum ada penyesuaian.')).not.toBeInTheDocument();expect(screen.getByRole('button',{name:'Coba lagi'})).toBeInTheDocument();
});
