// @vitest-environment jsdom
import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {render,screen,fireEvent,waitFor,cleanup,act} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {PurchasePolicyWorkspace} from './PurchasePolicy';
import {rememberPolicy,pendingPolicy,type Policy,type Receipt,type Pending} from './policyApi';
import type {Session} from '../supplier-money/api';
const mocks=vi.hoisted(()=>({read:vi.fn(),save:vi.fn(),status:vi.fn()}));
vi.mock('./policyApi',async original=>({...await original<typeof import('./policyApi')>(),readPolicy:mocks.read,savePolicy:mocks.save,policyStatus:mocks.status}));
const s:Session={api_version:'1',actor_id:'11111111-1111-4111-8111-111111111111',company_id:'22222222-2222-4222-8222-222222222222',company_name:'Perusahaan Uji',csrf_token:'x'.repeat(43),today:'2026-12-23',capabilities:{read:true,write:true}};
const initial:Policy={company_id:s.company_id,revision:2,order_required:false,can_edit:true,applies_to:'new_purchases_and_postings'};
const command={company_id:s.company_id,request_id:'33333333-3333-4333-8333-333333333333',kind:'purchase_policy' as const,base_revision:2,order_required:true,reason:'Standarkan persetujuan pembelian'};
let client:QueryClient;
beforeEach(()=>{sessionStorage.clear();vi.clearAllMocks();mocks.read.mockResolvedValue({...initial});client=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:Infinity}}});});
afterEach(()=>{cleanup();client.clear();vi.restoreAllMocks();});
const mount=()=>render(<QueryClientProvider client={client}><PurchasePolicyWorkspace session={s}/></QueryClientProvider>);
const edit=async()=>{await screen.findByRole('radio',{name:/^Wajib/});fireEvent.click(screen.getByRole('radio',{name:/^Wajib/}));fireEvent.change(screen.getByLabelText('Alasan perubahan'),{target:{value:command.reason}});};
const receipt=(p:Pending):Receipt=>({...initial,revision:3,order_required:true,request_id:p.request_id,committed_revision:3,replayed:false});
it('saves one metadata change from the real server selection and keeps financial IDs absent',async()=>{
 mocks.save.mockImplementation(async(_s,p:Pending)=>{mocks.read.mockResolvedValue({...initial,revision:3,order_required:true});return receipt(p);});mount();
 await screen.findByRole('radio',{name:/^Opsional/});expect((screen.getByRole('radio',{name:/^Opsional/}) as HTMLInputElement).checked).toBe(true);
 await edit();fireEvent.click(screen.getByRole('button',{name:'Simpan pengaturan'}));
 await screen.findByText('Pengaturan Pembelian tersimpan.');expect(mocks.save).toHaveBeenCalledTimes(1);
 expect(mocks.save.mock.calls[0][1].command).toMatchObject({kind:'purchase_policy',base_revision:2,order_required:true});expect(pendingPolicy(s)).toBeNull();
});
it('keeps an uncertain save immutable and retries the exact same request and body',async()=>{
 mocks.save.mockRejectedValueOnce(new Error('Koneksi terputus')).mockImplementationOnce(async(_s,p:Pending)=>{mocks.read.mockResolvedValue({...initial,revision:3,order_required:true});return receipt(p);});mount();await edit();
 fireEvent.click(screen.getByRole('button',{name:'Simpan pengaturan'}));await screen.findByText('Koneksi terputus');
 expect(screen.queryByRole('radio')).toBeNull();const first=JSON.parse(JSON.stringify(mocks.save.mock.calls[0][1]));
 fireEvent.click(screen.getByRole('button',{name:'Kirim ulang isian yang sama'}));await screen.findByText('Pengaturan Pembelian tersimpan.');
 expect(mocks.save.mock.calls[1][1]).toEqual(first);
});
it('does not abandon not_found at the same revision, but allows repair after atomic head advancement',async()=>{
 rememberPolicy(s,command);mocks.status.mockResolvedValueOnce({status:'not_found',policy:initial}).mockResolvedValueOnce({status:'not_found',policy:{...initial,revision:3,order_required:true}});mount();
 fireEvent.click(await screen.findByRole('button',{name:'Periksa hasil Simpan'}));await screen.findByText(/Belum ada bukti Simpan/);expect(screen.queryByRole('button',{name:'Perbaiki isian'})).toBeNull();expect(pendingPolicy(s)).not.toBeNull();
 fireEvent.click(screen.getByRole('button',{name:'Periksa hasil Simpan'}));const repair=await screen.findByRole('button',{name:'Perbaiki isian'});mocks.read.mockResolvedValue({...initial,revision:3,order_required:true});fireEvent.click(repair);
 await screen.findByRole('radio',{name:/^Wajib/});expect(pendingPolicy(s)).toBeNull();expect(mocks.save).not.toHaveBeenCalled();
});
it('shows unavailable instead of an invented Optional default',async()=>{
 mocks.read.mockRejectedValue(new Error('Pengaturan belum tersedia'));mount();await screen.findByRole('alert');expect(screen.queryByRole('radio')).toBeNull();expect(mocks.save).not.toHaveBeenCalled();
});
it('does not send when browser recovery cannot be persisted',async()=>{
 mount();await edit();vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new Error('quota');});
 fireEvent.click(screen.getByRole('button',{name:'Simpan pengaturan'}));await screen.findByText(/Pemulihan browser belum dapat disimpan/);expect(mocks.save).not.toHaveBeenCalled();
});
it('holds a stale draft until the user adopts the latest policy',async()=>{
 mount();await edit();await act(async()=>{client.setQueryData(['purchase-policy',s.actor_id,s.company_id],{...initial,revision:3});});
 await screen.findByRole('button',{name:'Gunakan pengaturan terbaru'});expect((screen.getByRole('button',{name:'Simpan pengaturan'}) as HTMLButtonElement).disabled).toBe(true);
 fireEvent.click(screen.getByRole('button',{name:'Gunakan pengaturan terbaru'}));await waitFor(()=>expect((screen.getByLabelText('Alasan perubahan') as HTMLTextAreaElement).value).toBe(''));expect(mocks.save).not.toHaveBeenCalled();
});
