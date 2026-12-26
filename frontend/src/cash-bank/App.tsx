import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {RouterProvider} from 'react-router-dom';
import type {components} from '../api/cash-bank.generated';
import type {components as MoneyComponents} from '../api/supplier-money-generated';
import {PagedTransactions,type Column} from '../components/PagedTransactions';
import {labelOf,Select,TabWorkspace,useFilter,type TabPage} from '../components/TabWorkspace';
import {date,request,rupiah,scope,type Session} from '../receiving/api';
import {useWorkspaceRouter} from '../purchasing/workspace-router';
import '../receiving/receiving.scss';

type Schema=components['schemas'];
type Account=Schema['CashAccount'];
type Movement=Schema['CashMovement'];
type Payment=MoneyComponents['schemas']['SupplierMoneySummary'];
type PaymentPage=MoneyComponents['schemas']['SupplierMoneySummaryPage'];
type ListProps={session:Session;onLost:()=>void};
const call=<T,>(path:string,session:Session|null,signal?:AbortSignal,prefix='/api/v1/cash-bank')=>request<T>(path,session,signal,undefined,false,prefix);
const client=new QueryClient({defaultOptions:{queries:{retry:false,staleTime:0,gcTime:300000,refetchOnWindowFocus:true}}});
const PAYMENTS='/kas-bank/pembayaran-pemasok';
const HOME=[['Kas & Bank','/kas-bank']] as const;
const PAGES:Record<string,TabPage>={'/kas-bank':{title:'Kas & Bank'},'/kas-bank/mutasi':{title:'Mutasi Kas & Bank',trail:HOME},[PAYMENTS]:{title:'Pembayaran Pemasok',trail:HOME}};
const query=(q:string,page:number,size:number)=>new URLSearchParams({q,page:String(page),per_page:String(size)});

const accountPath=(code:string)=>'/kas-bank/'+encodeURIComponent(code)+'/rekonsiliasi';
const settings=(code:string)=>'/akun/'+encodeURIComponent(code)+'/ubah';
const accountName=(r:Account)=>r.name+(r.active?'':' (nonaktif)');
function Accounts({session,onLost,ledger}:ListProps&{ledger:boolean}){
 const columns:Column<Account>[]=[
  {label:'Kode',cell:r=><strong>{r.code}</strong>},
  {label:'Rekening',cell:accountName},
  {label:'Saldo buku',amount:true,cell:r=>rupiah(r.balance_minor)},
  {label:'Rincian',cell:r=><>{ledger&&<><a href={'/buku-besar?'+new URLSearchParams({akun:r.code,mode:'expanded',kosong:'1'})}>Buku Besar</a> · </>}<a href={settings(r.code)}>Atur akun</a></>},
 ];
 return <PagedTransactions<Account> key="rekening" identity={[...scope(session),'cash-accounts']} title="Rekening" titleRole="page" description="Saldo buku dari jurnal yang sudah diposting. Buka rekening untuk mencocokkannya dengan rekening koran." searchLabel="Cari kode atau nama rekening" unit="rekening" empty="Tidak ada rekening pada kelompok Kas dan Bank (1100)." onAccessLost={onLost} columns={columns} monthly={false}
  load={(q,page,size,signal)=>call<Schema['CashAccountPage']>('/accounts?'+query(q,page,size),session,signal)}
  row={r=>({id:r.code,date:'',name:accountName(r),number:r.code,amount:r.balance_minor,status:'Saldo buku',href:r.reconcilable?accountPath(r.code):settings(r.code)})}/>;
}

const RECONCILIATION:Record<Schema['ReconciliationStatus'],string>={belum_diverifikasi:'Belum diverifikasi',belum_cocok:'Belum cocok',sebagian:'Sebagian cocok',cocok:'Sudah cocok',perlu_tinjau:'Perlu tinjau sumber'};
const reconciliation=(r:Movement)=>RECONCILIATION[r.reconciliation??'belum_diverifikasi'];
const MOVEMENTS:Column<Movement>[]=[
 {label:'Jurnal',cell:r=>r.description},
 {label:'Tanggal',cell:r=>date(r.date)},
 {label:'Rekening',cell:r=>r.account_code+' '+r.account_name},
 {label:'Masuk',amount:true,cell:r=>rupiah(r.in_minor)},
 {label:'Keluar',amount:true,cell:r=>rupiah(r.out_minor)},
 {label:'Rekonsiliasi',cell:r=>r.reconciliation===null?reconciliation(r):<a href={accountPath(r.account_code)+'?sisi=jurnal'}>{reconciliation(r)}</a>},
];
function Movements({session,onLost}:ListProps){
 return <PagedTransactions<Movement> key="mutasi" identity={[...scope(session),'cash-movements']} title="Mutasi" titleRole="page" description="Uang masuk dan keluar dari jurnal yang sudah diposting. Posting belum membuktikan rekonsiliasi." searchLabel="Cari keterangan atau rekening" unit="mutasi" empty="Tidak ada mutasi yang sesuai." onAccessLost={onLost} columns={MOVEMENTS}
  load={(q,page,size,signal)=>call<Schema['CashMovementPage']>('/movements?'+query(q,page,size),session,signal)}
  row={r=>{const out=r.out_minor!=='0';return{id:r.journal_id+':'+r.line,date:r.date,name:r.description,number:r.account_code+' '+r.account_name,amount:out?r.out_minor:r.in_minor,status:out?'Keluar':'Masuk',hint:reconciliation(r),href:'/jurnal/'+r.journal_id};}}/>;
}

const KIND:Record<Payment['kind'],string>={advance_refund:'Pengembalian sisa DP',batch_payment:'Pembayaran beberapa tagihan',single_payment:'Pembayaran tagihan',direct_goods_advance:'Uang muka langsung',direct_goods_allocation:'Alokasi uang muka langsung'};
const FILTERS={advance_refund:KIND.advance_refund,batch_payment:KIND.batch_payment};
const paymentStatus=(r:Payment)=>r.status==='deleted'?'Dihapus':r.status==='replaced'?'Diganti':'Aktif';
const SUPPLIER:Column<Payment>[]=[
 {label:'Nomor',cell:r=><strong>{r.number}</strong>},
 {label:'Tanggal',cell:r=>date(r.date)},
 {label:'Pemasok',cell:r=>r.supplier.label},
 {label:'Jenis',cell:r=>KIND[r.kind]},
 {label:'Status',cell:paymentStatus},
 {label:'Jumlah',amount:true,cell:r=>rupiah(r.amount_minor)},
];
function SupplierPayments({session,onLost}:ListProps){
 const{params,set}=useFilter();const kind=labelOf(FILTERS,params.get('jenis'));
 return <PagedTransactions<Payment> key="pemasok" identity={[...scope(session),'cash-supplier-payments',kind]} title="Pembayaran pemasok" titleRole="page" description="Pembayaran beberapa tagihan, DP pembelian langsung dan pengembalian DP. Transaksi baru dicatat dari detail Pemesanan atau Tagihan." searchLabel="Cari nomor, pemasok atau referensi" unit="transaksi" empty="Belum ada transaksi yang sesuai." onAccessLost={onLost} columns={SUPPLIER}
  filters={<Select label="Jenis transaksi" value={kind} options={[['semua','Semua'],...Object.entries(FILTERS)]} onChange={value=>set('jenis',value==='semua'?'':value)}/>}
  load={(q,page,size,signal)=>{const wanted=query(q,page,size);if(kind!=='semua')wanted.set('kind',kind);return call<PaymentPage>('/documents?'+wanted,session,signal,'/api/v1/purchasing/supplier-money');}}
  row={r=>({id:r.document_id,date:r.date,name:r.supplier.label,number:r.number,amount:r.amount_minor,status:paymentStatus(r),hint:KIND[r.kind]+' · '+r.reference,href:'/pembelian/penyelesaian/uangsupplier/dokumen/'+r.document_id+'?from='+PAYMENTS})}/>;
}
const LOAD=(signal:AbortSignal)=>call<Session>('/bootstrap',null,signal);
function Workspace({ledger}:{ledger:boolean}){return <TabWorkspace name="cash-bank" pages={PAGES} nav="[data-cash-nav]" bootstrap={LOAD}>{(path,session,onLost)=>path==='/kas-bank/mutasi'?<Movements session={session} onLost={onLost}/>:path===PAYMENTS?<SupplierPayments session={session} onLost={onLost}/>:<Accounts session={session} onLost={onLost} ledger={ledger}/>}</TabWorkspace>;}
export function CashBankRoot({ledger}:{ledger:boolean}){const router=useWorkspaceRouter(<Workspace ledger={ledger}/>,'/');return <QueryClientProvider client={client}><RouterProvider router={router}/></QueryClientProvider>;}
