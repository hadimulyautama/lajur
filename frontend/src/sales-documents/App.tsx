import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {RouterProvider} from 'react-router-dom';
import type {components} from '../api/sales-documents.generated';
import {PagedTransactions,type Column} from '../components/PagedTransactions';
import {labelOf,Select,TabWorkspace,useFilter,type TabPage} from '../components/TabWorkspace';
import {date,request,rupiah,scope,type Session} from '../receiving/api';
import {useWorkspaceRouter} from '../purchasing/workspace-router';
import '../receiving/receiving.scss';

type Schema=components['schemas'];
type Row=Schema['SalesDocument'];
type Stage=Schema['SalesStage'];
type Labels=Partial<Record<Schema['SalesStatus'],string>>;
type List={path:string;title:string;description:string;search:string;unit:string;statusLabel:string;all:string;statuses:Labels;columns:Column<Row>[];add?:string;empty:string;hint:(row:Row)=>string};
const call=<T,>(path:string,session:Session|null,signal?:AbortSignal)=>request<T>(path,session,signal,undefined,false,'/api/v1/sales/documents');
const client=new QueryClient({defaultOptions:{queries:{retry:false,staleTime:0,gcTime:300000,refetchOnWindowFocus:true}}});

const money=(value:string|null)=>value===null?'—':rupiah(value);
const quantity=(row:Row)=>row.delivery?row.delivery.quantity.replace('.',',')+' '+row.delivery.unit:'—';
const due=(row:Row)=>row.due_date?date(row.due_date):'—';
const number:Column<Row>={label:'Nomor',cell:row=><strong>{row.number}</strong>};
const customer:Column<Row>={label:'Pelanggan',cell:row=>row.customer||'—'};
const day:Column<Row>={label:'Tanggal',cell:row=>date(row.date)};
const dueDay:Column<Row>={label:'Jatuh tempo',cell:due};
const status=(labels:Labels,label='Status'):Column<Row>=>({label,cell:row=>labels[row.status]??row.status});
const commercial=(labels:Labels):Column<Row>[]=>[number,customer,day,dueDay,status(labels),{label:'Jumlah',amount:true,cell:row=>money(row.total_minor)}];
const dueHint=(row:Row)=>'Jatuh tempo '+due(row);

const QUOTE:Labels={draf:'Draf',terkirim:'Terkirim',diterima:'Diterima pelanggan',ditolak:'Ditolak pelanggan',dihapus:'Dihapus'};
const ORDER:Labels={open:'Open',dihapus:'Dihapus'};
const DELIVERY:Labels={tercatat:'Tercatat',dihapus:'Dihapus'};
const SERVICE:Labels={draf:'Draf',diposting:'Diposting'};
const INVOICE:Labels={belum_dibayar:'Belum dibayar',sebagian:'Sebagian dibayar',lunas:'Lunas',kredit_pelanggan:'Kredit pelanggan',dihapus:'Dihapus'};
const LISTS:Record<Stage,List>={
 penawaran:{path:'/penjualan/penawaran',title:'Penawaran',description:'Penawaran harga kepada pelanggan. Tidak ada perubahan stok, piutang, atau jurnal.',search:'Cari nomor, pelanggan, atau referensi',unit:'penawaran',statusLabel:'Status',all:'Semua penawaran aktif',statuses:QUOTE,columns:commercial(QUOTE),add:'Tambah Penawaran',empty:'Belum ada Penawaran. Pilih Tambah Penawaran untuk membuat penawaran pertama.',hint:dueHint},
 pemesanan:{path:'/penjualan/pemesanan',title:'Pemesanan',description:'Pemesanan mencatat kesepakatan penjualan kepada pelanggan. Pesanan belum mengubah stok, piutang, atau jurnal.',search:'Cari nomor, pelanggan, atau referensi',unit:'pemesanan',statusLabel:'Status',all:'Semua pemesanan aktif',statuses:ORDER,columns:commercial(ORDER),add:'Tambah Pemesanan',empty:'Belum ada Pemesanan. Pilih Tambah Pemesanan untuk membuat pemesanan pertama.',hint:dueHint},
 pengiriman:{path:'/penjualan/pengiriman',title:'Pengiriman',description:'Daftar ini mencatat penyerahan terkonfirmasi kepada pelanggan. Pembuatan pengiriman dimulai dari Pemesanan.',search:'Cari nomor, pesanan, pelanggan, atau referensi',unit:'pengiriman',statusLabel:'Status',all:'Semua pengiriman aktif',statuses:DELIVERY,columns:[number,{label:'Pemesanan',cell:row=>row.delivery?.order_number||'—'},customer,day,{label:'Barang',cell:row=>row.delivery?.item||'—'},{label:'Jumlah',amount:true,cell:quantity},status(DELIVERY)],empty:'Belum ada Pengiriman. Buat Pengiriman dari detail Pemesanan.',hint:row=>(row.delivery?.item||'Barang belum tersedia')+' · Pesanan '+(row.delivery?.order_number||'—')},
 jasa:{path:'/penjualan',title:'Faktur Jasa',description:'Tagihan jasa kepada pelanggan.',search:'Cari nomor atau pelanggan',unit:'faktur',statusLabel:'Status pembukuan',all:'Semua status',statuses:SERVICE,columns:[number,customer,day,dueDay,status(SERVICE,'Status pembukuan'),{label:'Total',amount:true,cell:row=>row.status==='draf'?'—':money(row.total_minor)}],add:'Tambah Faktur Jasa',empty:'Belum ada Faktur Jasa.',hint:dueHint},
 barang:{path:'/penjualan/barang',title:'Faktur Barang',description:'Sisa piutang dan kredit pelanggan ditampilkan terpisah. Kredit tidak otomatis digunakan untuk melunasi item atau tagihan lain.',search:'Cari nomor, pelanggan, atau referensi',unit:'faktur',statusLabel:'Status',all:'Semua status',statuses:INVOICE,columns:[number,day,customer,status(INVOICE),{label:'Total tagihan',amount:true,cell:row=>money(row.total_minor)},{label:'Sisa piutang',amount:true,cell:row=>money(row.remaining_minor)},{label:'Kredit pelanggan',amount:true,cell:row=>money(row.credit_minor)}],add:'Tambah Faktur Barang',empty:'Belum ada Faktur Barang.',hint:row=>'Sisa piutang '+money(row.remaining_minor)+' · Kredit pelanggan '+money(row.credit_minor)},
};
const STAGES=Object.keys(LISTS) as Stage[];
const SALES=[['Penjualan','/penjualan']] as const;
const PAGES:Record<string,TabPage>=Object.fromEntries(STAGES.map(stage=>{
 const{path,title}=LISTS[stage];
 if(stage==='jasa')return[path,{title:'Penjualan'}];
 return[path,{title,trail:SALES}];
}));

function SalesList({stage,session,onLost}:{stage:Stage;session:Session;onLost:()=>void}){
 const list=LISTS[stage],{params,set}=useFilter();
 const chosen=labelOf(list.statuses as Record<string,string>,params.get('status'));
 return <><PagedTransactions<Row> key={stage} identity={[...scope(session),'sales',stage,chosen]} title={list.title} titleRole="page" description={list.description} searchLabel={list.search} unit={list.unit}
  action={list.add&&<a className="btn btn-primary" href={list.path+'/baru'}>{list.add}</a>}
  filters={<Select label={list.statusLabel} value={chosen} options={[['semua',list.all],...Object.entries(list.statuses)]} onChange={value=>set('status',value==='semua'?'':value)}/>}
  empty={params.get('q')||chosen!=='semua'?'Tidak ada '+list.title+' yang sesuai dengan pencarian atau status ini.':list.empty} onAccessLost={onLost} columns={list.columns}
  load={(q,page,size,signal)=>call<Schema['SalesPage']>('?'+new URLSearchParams({stage,q,status:chosen,page:String(page),per_page:String(size)}),session,signal)}
  row={row=>({id:row.id,date:row.date,name:row.customer||'—',number:row.number,amount:row.total_minor??'0',amountText:stage==='pengiriman'?quantity(row):stage==='jasa'&&row.status==='draf'?'Belum diposting':undefined,status:list.statuses[row.status]??row.status,hint:list.hint(row),href:list.path+'/'+row.id})}/>
  {stage==='jasa'&&<p className="receiving-actions"><a className="btn btn-outline-secondary" href="/penjualan/riwayat-dihapus">Riwayat faktur jasa dihapus</a></p>}</>;
}
const LOAD=(signal:AbortSignal)=>call<Session>('/bootstrap',null,signal);
function Workspace(){return <TabWorkspace name="sales-documents" pages={PAGES} nav="[data-sales-nav]" bootstrap={LOAD}>{(path,session,onLost)=><SalesList stage={STAGES.find(stage=>LISTS[stage].path===path)??'jasa'} session={session} onLost={onLost}/>}</TabWorkspace>;}
export function SalesDocumentsRoot(){const router=useWorkspaceRouter(<Workspace/>,'/');return <QueryClientProvider client={client}><RouterProvider router={router}/></QueryClientProvider>;}
