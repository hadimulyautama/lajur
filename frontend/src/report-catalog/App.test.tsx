import {afterEach,beforeEach,expect,it,vi} from 'vitest';
import {cleanup,render,screen,waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {ReportCatalog,type CatalogConfig} from './App';
import {parseConfig} from './main';
const base:CatalogConfig={actor:'operator-synthetic',company:'company-a',reports:[
 {id:'laba-rugi',title:'Laba Rugi',category:'Keuangan',description:'Ringkasan pendapatan dan beban.',href:'/laporan/laba-rugi'},
 {id:'jurnal-umum',title:'Jurnal Umum',category:'Akuntansi',description:'Daftar jurnal terposting.',href:'/jurnal-umum'},
 {id:'buku-besar',title:'Buku Besar',category:'Akuntansi',description:'Mutasi dan saldo akun.',href:'/buku-besar?akun=1130&awal=2026-12-01'},
 {id:'kas-bank',title:'Ringkasan Kas & Bank',category:'Kas & Bank',description:'Saldo dan mutasi rekening.',href:'/kas-bank'},
]};
beforeEach(()=>{history.replaceState(null,'','/laporan');sessionStorage.clear();vi.stubGlobal('fetch',vi.fn());vi.stubGlobal('scrollTo',vi.fn());vi.stubGlobal('requestAnimationFrame',(fn:FrameRequestCallback)=>{fn(0);return 1;});Object.defineProperty(HTMLElement.prototype,'scrollIntoView',{configurable:true,value:vi.fn()});});
afterEach(()=>{cleanup();vi.unstubAllGlobals();vi.restoreAllMocks();});
it('shows provided categories and exact existing destinations without fetching reports or input links',()=>{
 render(<ReportCatalog {...base}/>);expect(screen.getByRole('heading',{level:1,name:'Laporan'})).toHaveClass('catalog-sr-only');expect(screen.getByRole('heading',{level:2,name:'Akuntansi'})).toBeInTheDocument();expect(screen.getByRole('link',{name:/Buku Besar/})).toHaveAttribute('href','/buku-besar?akun=1130&awal=2026-12-01');expect(screen.queryByRole('link',{name:'Jurnal Manual'})).not.toBeInTheDocument();expect(screen.queryByRole('link',{name:/^Neraca/})).not.toBeInTheDocument();expect(fetch).not.toHaveBeenCalled();
});
it('filters locally, keeps the query in the URL, and resets the empty state without a request',async()=>{
 const user=userEvent.setup();render(<ReportCatalog {...base}/>);await user.selectOptions(screen.getByRole('combobox',{name:'Kategori'}),'Akuntansi');await user.type(screen.getByRole('searchbox',{name:'Cari laporan'}),'besar');expect(screen.getAllByRole('link')).toHaveLength(1);expect(location.search).toContain('kategori=Akuntansi');expect(location.search).toContain('q=besar');await user.clear(screen.getByRole('searchbox',{name:'Cari laporan'}));await user.type(screen.getByRole('searchbox',{name:'Cari laporan'}),'tidak ada');expect(screen.getByRole('heading',{name:'Tidak ada laporan yang cocok'})).toBeInTheDocument();await user.click(screen.getByRole('button',{name:'Tampilkan semua laporan'}));expect(screen.getAllByRole('link')).toHaveLength(4);expect(location.search).toBe('');expect(fetch).not.toHaveBeenCalled();
});
it('restores filter, the selected link focus and its position on return for the same actor and company',async()=>{
 history.replaceState(null,'','/laporan?kategori=Akuntansi&q=besar');const view=render(<ReportCatalog {...base}/>);const a=screen.getByRole('link',{name:/Buku Besar/});a.addEventListener('click',e=>e.preventDefault());await userEvent.click(a);view.unmount();render(<ReportCatalog {...base}/>);await waitFor(()=>expect(screen.getByRole('link',{name:/Buku Besar/})).toHaveFocus());expect(screen.getByRole('searchbox',{name:'Cari laporan'})).toHaveValue('besar');expect(HTMLElement.prototype.scrollIntoView).toHaveBeenCalled();expect(fetch).not.toHaveBeenCalled();
});
it('does not restore another company context or display destinations absent from current availability',()=>{
 sessionStorage.setItem('lajur.report-catalog.v1:operator-synthetic:company-a',JSON.stringify({id:'kas-bank',url:'/laporan',y:300,at:Date.now()}));render(<ReportCatalog {...base} company="company-b" reports={base.reports.slice(0,1)}/>);expect(screen.queryByRole('link',{name:/Kas/})).not.toBeInTheDocument();expect(HTMLElement.prototype.scrollIntoView).not.toHaveBeenCalled();expect(screen.getAllByRole('link')).toHaveLength(1);
});
it('preserves a semantic empty catalogue and keyboard search/filter controls',async()=>{
 render(<ReportCatalog {...base} reports={[]}/>);expect(screen.getByRole('heading',{name:'Belum ada laporan yang tersedia'})).toBeInTheDocument();const user=userEvent.setup();await user.tab();expect(screen.getByRole('searchbox',{name:'Cari laporan'})).toHaveFocus();await user.tab();expect(screen.getByRole('combobox',{name:'Kategori'})).toHaveFocus();expect(fetch).not.toHaveBeenCalled();
});
it('rejects unsafe, duplicate, input and unready destinations from the frontend configuration',()=>{
 const reports=[...base.reports,base.reports[0],...['https://outside.invalid/buku-besar','//outside.invalid/buku-besar','/jurnal-manual','/laporan/tidak-tersedia','/api/v1/reports','javascript:alert(1)'].map((href,i)=>({...base.reports[0],id:'bad-'+String.fromCharCode(97+i),href}))];const parsed=parseConfig(JSON.stringify({...base,reports}));expect(parsed.reports).toEqual(base.reports);
});

it('keeps existing Neraca and Arus Kas destinations only when supplied by the authenticated catalogue',()=>{
 const reports=[{id:'neraca',title:'Neraca',category:'Keuangan',description:'Posisi keuangan.',href:'/laporan/neraca'},{id:'arus-kas',title:'Arus Kas',category:'Keuangan',description:'Arus kas.',href:'/laporan/arus-kas'}];
 const parsed=parseConfig(JSON.stringify({...base,reports}));expect(parsed.reports).toEqual(reports);
 render(<ReportCatalog {...parsed}/>);expect(screen.getByRole('link',{name:'Neraca'})).toHaveAttribute('href','/laporan/neraca');expect(screen.getByRole('link',{name:/^Arus Kas/})).toHaveAttribute('href','/laporan/arus-kas');expect(fetch).not.toHaveBeenCalled();
});
