import {afterEach,expect,it,vi} from 'vitest';
import {cleanup,render,screen,waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {CashBankRoot} from './App';
const id=(n:number)=>n.toString(16).padStart(8,'0')+'-1111-4111-8111-111111111111';
const line={journal_id:id(3),line:1,date:'2026-12-25',description:'Pindah kas',account_code:'1110',account_name:'Kas',in_minor:'0',out_minor:'2500',reconciliation:'cocok'};
const ROWS:Record<string,unknown[]>={
 '/api/v1/cash-bank/accounts':[{code:'1110',name:'Kas',active:true,balance_minor:'-2500',reconcilable:true}],
 '/api/v1/cash-bank/movements':[line,{...line,line:2,account_code:'1120',account_name:'Bank',in_minor:'2500',out_minor:'0',reconciliation:null}],
 '/api/v1/purchasing/supplier-money/documents':[{document_id:id(4),kind:'batch_payment',number:'BP-1',date:'2026-12-25',status:'active',supplier:{value:id(5),label:'Pemasok'},reference:'',amount_minor:'9000'}],
};
afterEach(()=>{cleanup();document.body.replaceChildren();history.replaceState(null,'','/');vi.unstubAllGlobals();});
it('moves between the three tabs in place and links every row to its source',async()=>{
 vi.stubGlobal('matchMedia',()=>({matches:false,addEventListener:()=>{},removeEventListener:()=>{}}));
 vi.stubGlobal('fetch',vi.fn(async(input:string)=>{const path=new URL(input,'https://x.invalid').pathname;return new Response(JSON.stringify(path.endsWith('/bootstrap')?{actor_id:id(1),company_id:id(2),csrf_token:'x',today:'2026-12-25',capabilities:{read:true,write:false}}:{items:ROWS[path],pagination:{page:1,per_page:20,more:false,total:ROWS[path].length}}),{status:200});}));
 history.replaceState(null,'','/kas-bank');
 document.body.innerHTML='<nav data-cash-nav><a href="/kas-bank" aria-current="page">Rekening</a><a href="/kas-bank/mutasi">Mutasi</a><a href="/kas-bank/pembayaran-pemasok">Pemasok</a></nav><div id="root"></div>';
 render(<CashBankRoot ledger/>,{container:document.getElementById('root')!});const user=userEvent.setup();
 expect(await screen.findByText('−Rp25,00')).toBeTruthy();expect(document.querySelector('a[href="/kas-bank/1110/rekonsiliasi"]')).toBeTruthy();expect(screen.getByText('Buku Besar')).toBeTruthy();
 await user.click(screen.getByText('Mutasi'));await screen.findByText('Sudah cocok');
 expect(document.querySelectorAll('tr[data-transaction-id]')).toHaveLength(2);expect(screen.getByText('Belum diverifikasi').closest('a')).toBeNull();
 await user.click(screen.getByText('Pemasok'));await screen.findByText('BP-1');expect(document.title).toBe('Pembayaran Pemasok · Lajur');
 expect(document.querySelector('tr[data-transaction-id] a')?.getAttribute('href')).toContain('/dokumen/'+id(4)+'?from=/kas-bank/pembayaran-pemasok');
 history.back();await waitFor(()=>expect(document.querySelectorAll('tr[data-transaction-id]')).toHaveLength(2));
});
