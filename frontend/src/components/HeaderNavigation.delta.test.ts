import {readFileSync} from 'node:fs';
import {afterEach,beforeEach,expect,it,vi} from 'vitest';

// Execute the actual server script in a private jsdom document; no browser or API.
const source=readFileSync('../rebuild/app/header_navigasi.py','utf8');
const script=source.split("SCRIPT = r'''<script>")[1].split("</script>'''")[0];
const id='11111111-1111-4111-8111-111111111111',other='22222222-2222-4222-8222-222222222222';
const key='lajur.navigation.v1:actor-fixture:company-fixture';
type Entry={url:string;y:number;anchor:string;at:number};
const entry=(url:string):Entry=>({url,y:64,anchor:'',at:Date.now()});
let documentListeners:Array<[string,EventListenerOrEventListenerObject,boolean|AddEventListenerOptions|undefined]>,windowListeners:typeof documentListeners,observers:MutationObserver[];
beforeEach(()=>{
 sessionStorage.clear();documentListeners=[];windowListeners=[];observers=[];
 const addDocument=document.addEventListener.bind(document),addWindow=window.addEventListener.bind(window),Observer=window.MutationObserver;
 vi.spyOn(document,'addEventListener').mockImplementation((type,listener,options)=>{documentListeners.push([type,listener,options]);addDocument(type,listener,options);});
 vi.spyOn(window,'addEventListener').mockImplementation((type,listener,options)=>{windowListeners.push([type,listener,options]);addWindow(type,listener,options);});
 vi.stubGlobal('matchMedia',vi.fn(()=>({matches:false,addEventListener:vi.fn(),removeEventListener:vi.fn()})));
 vi.stubGlobal('scrollTo',vi.fn());
 vi.stubGlobal('MutationObserver',class extends Observer{constructor(callback:MutationCallback){super(callback);observers.push(this);}});
});
afterEach(()=>{
 for(const [type,listener,options]of documentListeners)document.removeEventListener(type,listener,options);
 for(const [type,listener,options]of windowListeners)window.removeEventListener(type,listener,options);
 for(const observer of observers)observer.disconnect();document.body.replaceChildren();sessionStorage.clear();vi.restoreAllMocks();vi.unstubAllGlobals();
});
function start(path:string,parent:string,links:Record<string,Entry>={},extras:Record<string,unknown>={}){
 history.replaceState(null,'',path);
 document.body.innerHTML='<header id="app-toolbar"><button id="theme-toggle"><span class="theme-label"></span></button></header><main id="main-content" data-actor="actor-fixture" data-company="company-fixture"><div class="page-location"></div><ol id="page-breadcrumb"></ol><a id="page-back" data-nav-back href="'+parent+'">Kembali</a><p id="navigation-pending" role="alert" hidden></p></main>';
 sessionStorage.setItem(key,JSON.stringify({links,restore:null,at:Date.now(),...extras}));window.eval(script);
}
function click(href:string,attrs=''){
 const a=document.createElement('a');a.setAttribute('href',href);if(attrs)a.setAttribute(attrs,'');document.getElementById('main-content')!.append(a);
 a.addEventListener('click',e=>e.preventDefault(),{once:true});a.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,button:0}));return a;
}
const state=()=>JSON.parse(sessionStorage.getItem(key)!);
it('canonical cancel never creates a reverse origin to an unsaved new form',()=>{
 start('/produk/baru','/produk');click('/produk');expect(state().links['/produk']).toBeUndefined();
});
it('canonical return removes only its exact reverse cycle and keeps unrelated history',()=>{
 start('/produk/baru','/produk',{'/produk':entry('/produk/baru'),'/kontak':entry('/biaya')});click('/produk');expect(state().links['/produk']).toBeUndefined();expect(state().links['/kontak'].url).toBe('/biaya');
});
it('explicit links keep their requested filters even when the destination was a stored origin',()=>{
 start('/persediaan/barang/'+id,'/persediaan/barang',{['/persediaan/barang/'+id]:entry('/persediaan/kartu-stok?barang='+other)});
 const a=click('/persediaan/kartu-stok?barang='+id+'&gudang='+other+'&tanggal=2026-12-11');expect(a.getAttribute('href')).toBe('/persediaan/kartu-stok?barang='+id+'&gudang='+other+'&tanggal=2026-12-11');
});
it('explicit canonical cancel query wins over a previously stored filter',()=>{
 start('/produk/baru','/produk',{'/produk/baru':entry('/produk?q=old&page=2')});const a=click('/produk?q=new&page=1');expect(a.getAttribute('href')).toBe('/produk?q=new&page=1');expect(state().restore).toBeNull();
});
it('header Back recovers its validated prior list filter and scroll context',()=>{
 start('/produk/'+id,'/produk',{['/produk/'+id]:entry('/produk?q=fixture&page=2')});const a=document.getElementById('page-back')!;expect(a.getAttribute('href')).toBe('/produk?q=fixture&page=2');a.addEventListener('click',e=>e.preventDefault(),{once:true});a.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,button:0}));expect(state().restore).toMatchObject({url:'/produk?q=fixture&page=2',path:'/produk',y:64});
});
it('a fresh storage envelope does not revive an expired list origin',()=>{
 const expired={...entry('/produk?q=expired&page=9'),at:Date.now()-31*60*1000};start('/produk/'+id,'/produk',{['/produk/'+id]:expired});
 const a=click('/produk','data-nav-back');expect(a.getAttribute('href')).toBe('/produk');expect(state().restore).toBeNull();expect(state().links['/produk/'+id]).toBeUndefined();
});
it('Back refreshes its own fallback when the open page crosses the entry TTL',()=>{
 let clock=Date.now();vi.spyOn(Date,'now').mockImplementation(()=>clock);start('/produk/'+id,'/produk',{['/produk/'+id]:entry('/produk?q=old&page=2')});
 const a=document.getElementById('page-back')!;expect(a.getAttribute('href')).toBe('/produk?q=old&page=2');clock+=31*60*1000;a.addEventListener('click',e=>e.preventDefault(),{once:true});a.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,button:0}));expect(a.getAttribute('href')).toBe('/produk');expect(state().restore).toBeNull();
});
it('expired scroll restore is cleared even when the enclosing state is fresh',()=>{
 start('/produk','/produk',{}, {restore:{...entry('/produk?q=expired'),at:Date.now()-31*60*1000,path:'/produk'}});
 document.dispatchEvent(new Event('DOMContentLoaded'));expect(state().restore).toBeNull();expect(scrollTo).not.toHaveBeenCalled();
});
it('fresh new-form arrival cannot revive its expired source entry',()=>{
 const path='/biaya/dokumen/'+id;start(path+'?baru=1','/biaya',{}, {arrival:{requested:'/biaya/dokumen/baru',at:Date.now(),entry:{...entry('/biaya?q=expired'),at:Date.now()-31*60*1000}}});
 expect(state().links[path]).toBeUndefined();expect(document.getElementById('page-back')!.getAttribute('href')).toBe('/biaya');
});
it('stock-card context is stored intact with bounded, route-specific new keys',()=>{
 start('/persediaan/kartu-stok?barang='+id+'&gudang='+other+'&tanggal=2026-12-11&qg=Gudang&qb=Barang&secret=removed','/persediaan');click('/buku-besar?akun=fixture');
 expect(state().links['/buku-besar'].url).toBe('/persediaan/kartu-stok?barang='+id+'&gudang='+other+'&tanggal=2026-12-11&qg=Gudang&qb=Barang');
});
it.each(['/pembelian-aset/'+id+'/form/balik','/pembelian-aset/dokumen/'+id+'/keuangan/balik'])('reversal origin survives only on its typed source form: %s',path=>{
 start(path+'?asal='+other,'/pembelian-aset');click('/jurnal/'+other);expect(state().links['/jurnal/'+other].url).toBe(path+'?asal='+other);
});
it('new context fields are stripped from unrelated routes and invalid values',()=>{
 start('/produk/baru?barang='+id+'&qg=x&qb=y&asal='+other,'/produk');click('/kontak');expect(state().links['/kontak'].url).toBe('/produk/baru');
});
it.each(['barang=not-a-uuid','qg='+('x'.repeat(161)),'qb=invalid%00text'])('invalid stock context is not persisted: %s',query=>{
 start('/persediaan/kartu-stok?'+query,'/persediaan');click('/kontak');expect(state().links['/kontak'].url).toBe('/persediaan/kartu-stok');
});
it('invalid reversal identity is not retained as source evidence',()=>{
 start('/pembelian-aset/'+id+'/form/balik?asal=not-an-event','/pembelian-aset');click('/jurnal/'+other);expect(state().links['/jurnal/'+other].url).toBe('/pembelian-aset/'+id+'/form/balik');
});
it('unknown tenant or external origin cannot enter stored navigation',()=>{
 start('/produk?company=another','/produk');click('/kontak');expect(state().links['/kontak']).toBeUndefined();expect(click('https://outside.invalid/produk').getAttribute('href')).toBe('https://outside.invalid/produk');
});
it('existing trial-balance zero-account filter is preserved in return context',()=>{
 start('/laporan/neraca-saldo?awal=01-01-2026&akhir=11-12-2026&nol=1','/laporan/neraca-saldo');click('/buku-besar?akun=fixture');expect(state().links['/buku-besar'].url).toContain('nol=1');
});
it.each(['/pembelian/tagihan/','/pembelian/penyelesaian/dokumen/','/pembelian/pembayaran/tagihan/'])('loaded authorized invoice parent updates Back without another read: %s',async prefix=>{
 start('/pembelian/pembayaran/'+id+'/hapus','/pembelian/tagihan');expect(document.getElementById('page-back')!.getAttribute('href')).toBe('/pembelian/tagihan');
 const hint=document.createElement('div');hint.dataset.navigationParent=prefix+other;document.getElementById('main-content')!.append(hint);await Promise.resolve();expect(document.getElementById('page-back')!.getAttribute('href')).toBe(prefix+other);
});
it('resolved-parent hints cannot point outside a typed invoice route',async()=>{
 start('/pembelian/pembayaran/'+id+'/hapus','/pembelian/tagihan');const hint=document.createElement('div');hint.dataset.navigationParent='https://outside.invalid/pembelian/tagihan/'+other;document.getElementById('main-content')!.append(hint);await Promise.resolve();expect(document.getElementById('page-back')!.getAttribute('href')).toBe('/pembelian/tagihan');
});
it('uncertain-save guard still blocks navigation and explains that Back does not cancel',()=>{
 start('/biaya/dokumen/'+id,'/biaya');const form=document.createElement('form');form.dataset.uncertain='1';document.getElementById('main-content')!.append(form);click('/kontak');expect(document.getElementById('navigation-pending')!.hidden).toBe(false);expect(document.activeElement).toBe(document.getElementById('navigation-pending'));expect(state().links['/kontak']).toBeUndefined();
});
