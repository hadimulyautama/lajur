import {QueryClient,QueryClientProvider} from '@tanstack/react-query';
import {RouterProvider} from 'react-router-dom';
import type {components} from '../api/asset-register.generated';
import {PagedTransactions,type Column} from '../components/PagedTransactions';
import {labelOf,Select,TabWorkspace,useFilter,type TabPage} from '../components/TabWorkspace';
import {request,rupiah,scope,type Session} from '../receiving/api';
import {useWorkspaceRouter} from '../purchasing/workspace-router';
import '../receiving/receiving.scss';

type Schema=components['schemas'];
type Asset=Schema['RegisteredAsset'];
const call=<T,>(path:string,session:Session|null,signal?:AbortSignal)=>request<T>(path,session,signal,undefined,false,'/api/v1/assets/register');
const client=new QueryClient({defaultOptions:{queries:{retry:false,staleTime:0,gcTime:300000,refetchOnWindowFocus:true}}});
const PAGES:Record<string,TabPage>={'/aset-tetap':{title:'Aset Tetap'}};
const RECEIVING:Record<Asset['receiving'],string>={belum_tiba:'Belum tiba',belum_siap:'Belum siap digunakan',siap:'Siap digunakan',diretur:'Diretur'};
const DEPRECIATION:Record<Asset['depreciation'],string>={belum_ditentukan:'Penyusutan belum ditentukan',tanpa:'Tanpa Penyusutan',komponen:'Jadwal per komponen',perlu_rekonsiliasi:'Sumber perbaikan perlu direkonsiliasi',diretur:'Aset telah diretur',belum_aktif:'Belum diaktifkan',aktif:'Jadwal aktif',tertahan:'Periode tertahan',selesai:'Penyusutan selesai',dihentikan:'Dihentikan permanen',perlu_koreksi:'Perlu penyelesaian koreksi',belum_diketahui:'Status otomasi belum tersedia'};
const acquisition=(r:Asset)=>r.acquisition==='belum_diakui'?'Belum diakui':r.acquisition==='perlu_diperiksa'?'Sumber perolehan perlu diperiksa':'Perolehan diakui'+(r.recognized_minor===null?'':' '+rupiah(r.recognized_minor));
const book=(r:Asset)=>r.book_minor!==null?rupiah(r.book_minor):r.acquisition==='belum_diakui'?'Belum ada saldo buku':'Perlu rekonsiliasi buku';
const posted=(r:Asset)=>r.depreciated_minor===null?'':'Terbukukan '+rupiah(r.depreciated_minor);
const COLUMNS:Column<Asset>[]=[
 {label:'Aset',cell:r=><><strong>{r.name}</strong><small>{r.number}</small></>},
 {label:'Kategori',cell:r=>r.category||'—'},
 {label:'Kesiapan penggunaan',cell:r=>RECEIVING[r.receiving]},
 {label:'Penyusutan',cell:r=><>{DEPRECIATION[r.depreciation]}{posted(r)&&<small>{posted(r)}</small>}</>},
 {label:'Perolehan',cell:acquisition},
 {label:'Nilai buku',amount:true,cell:book},
];
function Assets({session,onLost}:{session:Session;onLost:()=>void}){
 const{params,set}=useFilter();const status=labelOf(RECEIVING,params.get('status'));
 return <PagedTransactions<Asset> identity={[...scope(session),'asset-register',status]} title="Aset Tetap" titleRole="page" description="Kesiapan penggunaan, penyusutan dan nilai buku setiap aset." searchLabel="Cari nama, nomor atau kategori" unit="aset" onAccessLost={onLost} columns={COLUMNS} monthly={false}
  action={<a className="btn btn-primary" href="/aset-tetap/baru">Tambah aset</a>}
  filters={<Select label="Status aset" value={status} options={[['semua','Semua'],...Object.entries(RECEIVING)]} onChange={value=>set('status',value==='semua'?'':value)}/>}
  empty={params.get('q')||status!=='semua'?'Tidak ada aset yang sesuai filter.':'Belum ada aset tetap.'}
  load={(q,page,size,signal)=>call<Schema['RegisteredAssetPage']>('?'+new URLSearchParams({q,status,page:String(page),per_page:String(size)}),session,signal)}
  row={r=>({id:r.id,date:'',name:r.name,number:r.number,amount:r.book_minor??'0',amountText:book(r),status:RECEIVING[r.receiving],hint:DEPRECIATION[r.depreciation]+' · '+acquisition(r)+(posted(r)?' · '+posted(r):''),href:'/aset-tetap/'+r.id})}/>;
}
const LOAD=(signal:AbortSignal)=>call<Session>('/bootstrap',null,signal);
function Workspace(){return <TabWorkspace name="asset-register" pages={PAGES} nav="[data-asset-nav]" bootstrap={LOAD}>{(_path,session,onLost)=><Assets session={session} onLost={onLost}/>}</TabWorkspace>;}
export function AssetRegisterRoot(){const router=useWorkspaceRouter(<Workspace/>,'/');return <QueryClientProvider client={client}><RouterProvider router={router}/></QueryClientProvider>;}
