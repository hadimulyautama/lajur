// @vitest-environment jsdom
import {beforeEach,afterEach,it,expect,vi} from 'vitest';
import {render,screen,fireEvent,cleanup} from '@testing-library/react';
import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {DefaultAccountsWorkspace} from './DefaultAccounts';
import {pendingDefaults,type Pending} from './defaultsApi';
import type {Session} from '../supplier-money/api';
const mocks=vi.hoisted(()=>({read:vi.fn(),save:vi.fn()}));
vi.mock('./defaultsApi',async original=>({...await original<typeof import('./defaultsApi')>(),readDefaults:mocks.read,saveDefaults:mocks.save}));
const s:Session={api_version:'1',actor_id:'11111111-1111-4111-8111-111111111111',company_id:'22222222-2222-4222-8222-222222222222',company_name:'Perusahaan Uji',csrf_token:'x'.repeat(43),today:'2026-12-24',capabilities:{read:true,write:true}};
let cache:QueryClient;
const empty={purchase_defaults:null,purchase_defaults_issue:'setup_required' as const};
const mapped={purchase_defaults:{company_id:s.company_id,revision:1,advance_account:{value:'1410',label:'1410 · Uang muka pemasok'},payable_account:{value:'2100',label:'2100 · Utang usaha'}},purchase_defaults_issue:null};
beforeEach(()=>{sessionStorage.clear();vi.clearAllMocks();mocks.read.mockResolvedValue(empty);cache=new QueryClient({defaultOptions:{queries:{retry:false,gcTime:Infinity}}});});
afterEach(()=>{cleanup();cache.clear();vi.restoreAllMocks();});
const mount=()=>render(<QueryClientProvider client={cache}><DefaultAccountsWorkspace session={s}/></QueryClientProvider>);
async function edit(){await screen.findByLabelText('Kode akun uang muka pemasok');fireEvent.change(screen.getByLabelText('Kode akun uang muka pemasok'),{target:{value:'1410'}});fireEvent.change(screen.getByLabelText('Kode akun utang pemasok'),{target:{value:'2100'}});fireEvent.change(screen.getByLabelText('Alasan pemetaan'),{target:{value:'Pemetaan contoh untuk uji aplikasi'}});}
const receipt=(p:Pending)=>({company_id:s.company_id,request_id:p.request_id,revision:1});
it('empty mapping never invents an account and a confirmed save rereads the canonical mapping',async()=>{
 mocks.save.mockImplementation(async(_s,p:Pending)=>{mocks.read.mockResolvedValue(mapped);return receipt(p);});mount();
 const advance=await screen.findByLabelText('Kode akun uang muka pemasok');expect((advance as HTMLInputElement).value).toBe('');expect((screen.getByRole('button',{name:'Simpan pemetaan akun'})as HTMLButtonElement).disabled).toBe(true);
 await edit();fireEvent.click(screen.getByRole('button',{name:'Simpan pemetaan akun'}));
 await screen.findByText(/Pemetaan akun Pembelian tersimpan/);expect(mocks.save).toHaveBeenCalledTimes(1);expect(mocks.save.mock.calls[0][1].command).toMatchObject({kind:'purchase_defaults',base_revision:0,advance_account:'1410',payable_account:'2100'});expect(pendingDefaults(s)).toBeNull();
});
it('uncertain result keeps exact nonce and body immutable across retry',async()=>{
 mocks.save.mockRejectedValueOnce(new Error('Hasil belum pasti')).mockImplementationOnce(async(_s,p:Pending)=>{mocks.read.mockResolvedValue(mapped);return receipt(p);});mount();await edit();fireEvent.click(screen.getByRole('button',{name:'Simpan pemetaan akun'}));await screen.findByText('Hasil belum pasti');
 const sent=JSON.parse(JSON.stringify(mocks.save.mock.calls[0][1]));expect(screen.queryByLabelText('Kode akun uang muka pemasok')).toBeNull();expect(screen.queryByRole('button',{name:'Perbaiki isian pemetaan'})).toBeNull();
 fireEvent.click(screen.getByRole('button',{name:'Periksa / kirim ulang pemetaan yang sama'}));await screen.findByText(/Pemetaan akun Pembelian tersimpan/);expect(mocks.save.mock.calls[1][1]).toEqual(sent);
});
it('invalid historical mapping is held instead of treated as revision zero',async()=>{mocks.read.mockResolvedValue({purchase_defaults:null,purchase_defaults_issue:'invalid'});mount();await screen.findByRole('alert');expect(screen.queryByLabelText('Kode akun uang muka pemasok')).toBeNull();expect(mocks.save).not.toHaveBeenCalled();});
it('failure to store browser recovery prevents sending the administrative write',async()=>{mount();await edit();vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw Error('quota');});fireEvent.click(screen.getByRole('button',{name:'Simpan pemetaan akun'}));await screen.findByText(/Pemulihan browser belum dapat disimpan/);expect(mocks.save).not.toHaveBeenCalled();});
