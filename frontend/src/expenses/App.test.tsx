import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {act,cleanup,render,screen} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {ExpensesRoot} from './App';
import {nextRun,prepaidStatus,workerWarning,type Schema} from './api';

const id=(n:number)=>n.toString(16).padStart(8,'0')+'-1111-4111-8111-111111111111';
const reply=(value:unknown)=>new Response(JSON.stringify(value),{status:200,headers:{'Content-Type':'application/json'}});
const schedule:Schema['Schedule']={id:id(4),number:'BB-1',reference:'Sewa kantor',interval_months:1,amount_minor:'70000',next_date:'2026-12-31',due:false,last_run:{date:'2026-11-30',succeeded:true,reason:null,document:{value:id(3),label:'B-9'}},status:'aktif',worker:'siap'};
const prepaid:Schema['Prepaid']={id:id(5),number:'DM-1',reference:'Asuransi',date:'2026-12-01',amount_minor:'120000',recognized_minor:'10000',remaining_minor:'110000',next_date:'2027-01-01',overdue:false,status:'aktif',failure_reason:null,retry_at:null};
let calls:string[],small:boolean;
beforeEach(()=>{
 calls=[];small=false;sessionStorage.clear();
 vi.stubGlobal('matchMedia',vi.fn(()=>({matches:small,addEventListener:vi.fn(),removeEventListener:vi.fn()})));
 vi.stubGlobal('fetch',vi.fn(async(input:RequestInfo|URL)=>{
  const url=new URL(String(input),'https://fixture.invalid'),path=url.pathname.replace('/api/v1/expenses','');
  if(path==='/bootstrap')return reply({api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Fixture',csrf_token:'c'.repeat(43),today:'2026-12-25',capabilities:{read:true,write:false}});
  calls.push(path+url.search);
  if(path==='/payees')return reply({company_id:id(2),items:[{value:id(8),label:'Budi'}]});
  const expense={id:id(3),number:'B-1',date:'2026-12-25',reference:'Listrik',payees:'Budi',item_count:2,recurring:false,status:'sebagian',total_minor:'60000',paid_minor:'20000',remaining_minor:'40000'};
  const items=path==='/documents'?[expense,{...expense,id:id(6),number:'B-2',status:'draf',total_minor:'0',paid_minor:'0',remaining_minor:'0'}]:path==='/schedules'?[schedule]:[prepaid];
  return reply({items,pagination:{page:1,per_page:20,more:false,total:items.length}});
 }));
});
afterEach(()=>{cleanup();document.body.replaceChildren();history.replaceState(null,'','/');vi.unstubAllGlobals();});
function mount(path:string){
 history.replaceState(null,'',path);
 document.body.innerHTML='<main id="main-content" tabindex="-1"><div class="page-location"><ol id="page-breadcrumb"><li><span aria-current="page">Biaya</span></li></ol><h1 class="page-route-label">Biaya</h1></div><nav class="biaya-module-nav"><a href="/biaya" aria-current="page">Biaya</a><a href="/biaya/berulang">Biaya Berulang</a><a href="/biaya-dibayar-di-muka">Dibayar di Muka</a></nav><p data-expense-notice>Biaya berhasil dihapus.</p><div id="lajur-expenses"></div></main>';
 render(<ExpensesRoot/>,{container:document.getElementById('lajur-expenses')!});
 return document.querySelector('.biaya-module-nav');
}
const tab=(name:string)=>screen.getByText(name,{selector:'.biaya-module-nav a'});

it('moves across the three tabs reading only the next list, including Back',async()=>{
 const nav=mount('/biaya');await screen.findByText('B-1');
 expect(calls).toEqual(['/documents?q=&status=semua&kind=semua&order=tanggal_desc&page=1&per_page=20']);
 expect(screen.getByText('Biaya berhasil dihapus.')).toBeTruthy();
 calls.length=0;await userEvent.click(tab('Biaya Berulang'));await screen.findByText('BB-1');
 expect(calls).toEqual(['/schedules?q=&status=semua&page=1&per_page=20']);
 expect(location.pathname).toBe('/biaya/berulang');expect(tab('Biaya Berulang').getAttribute('aria-current')).toBe('page');expect(tab('Biaya').hasAttribute('aria-current')).toBe(false);
 expect(document.querySelector('h1')!.textContent).toBe('Biaya Berulang');expect(document.getElementById('page-breadcrumb')!.textContent).toBe('BiayaBiaya Berulang');
 expect(screen.queryByText('Biaya berhasil dihapus.')).toBeNull();expect(screen.getByRole('link',{name:'B-9'}).getAttribute('href')).toBe('/biaya/dokumen/'+id(3));
 await userEvent.click(tab('Dibayar di Muka'));await screen.findByText('DM-1');
 expect(screen.getByRole('link',{name:/DM-1/}).getAttribute('href')).toBe('/biaya-dibayar-di-muka/'+id(5));
 act(()=>history.back());await screen.findByText('BB-1');act(()=>history.back());await screen.findByText('B-1');
 expect(document.querySelector('h1')!.textContent).toBe('Biaya');expect(document.querySelector('.biaya-module-nav')).toBe(nav);
});
it('keeps existing filter addresses and loads payees only when needed',async()=>{
 mount('/biaya?status=belum&jenis=berulang&mulai=2026-12-01&penerima='+id(8)+'&urut=jumlah_desc&status_lain=x');await screen.findByText('B-1');
 expect(calls).toContain('/documents?q=&status=belum&kind=berulang&order=jumlah_desc&page=1&per_page=20&from=2026-12-01&payee='+id(8));
 expect(calls).toContain('/payees?selected='+id(8));
 await userEvent.click(screen.getByRole('button',{name:'Reset filter'}));await screen.findByText('B-1');
 expect(location.search).toBe('');expect(calls.filter(c=>c.startsWith('/documents')).at(-1)).toContain('status=semua&kind=semua&order=tanggal_desc');
});
it('never shows a draft as a zero amount',async()=>{
 mount('/biaya');await screen.findByText('B-2');
 const draft=screen.getByText('B-2').closest('tr')!;expect([...draft.cells].slice(4).map(c=>c.textContent)).toEqual(['—','—','—','Draf']);
 cleanup();small=true;mount('/biaya');await screen.findByText('Belum diposting');expect(screen.getByText(/Sisa Rp/)).toBeTruthy();
});
it('explains schedule and prepaid states',()=>{
 expect(workerWarning(schedule)).toBeUndefined();
 expect(workerWarning({...schedule,worker:'transport'})).toContain('gangguan');expect(workerWarning({...schedule,worker:'transport',status:'dijeda'})).toBeUndefined();
 expect(nextRun({...schedule,due:true})).toEqual({text:'31-12-2026',note:'Menunggu pemrosesan'});expect(nextRun({...schedule,status:'dihentikan'}).text).toBe('Tidak dijalankan');
 expect(prepaidStatus(prepaid)).toBe('Terjadwal');
 expect(prepaidStatus({...prepaid,status:'tertahan',failure_reason:'akun',retry_at:'2026-12-25T03:05:00Z'})).toBe('Menunggu coba ulang sampai 25-12-2026 10:05 WIB — Periksa akun aset/beban yang aktif dan sesuai.');
 expect(prepaidStatus({...prepaid,status:'dihapus',failure_reason:'akun'})).toBe('Dihapus');
});
