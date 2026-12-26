import { execFileSync } from 'node:child_process';
import { afterEach,describe,it,expect,vi } from 'vitest';
import { act,screen,waitFor,within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { initializeLegacyChoices } from './bridge';
const python=process.env.LAJUR_TEST_PYTHON||'python3';
const data=JSON.parse(execFileSync(python,['-B','-c',`import json,sys
from uuid import uuid4
sys.path[:0]=['../rebuild','../rebuild/tests']
from test_pengadaan67_ui import fixture,snapshot
from app import pengadaan67_ui as ui
v,o=fixture(mode='belum_termasuk')
print(json.dumps(dict(body=ui.editor(uuid4(),v,o),script=ui.SCRIPT,options=o,snapshot=snapshot(v),company=v['company'])))
`],{encoding:'utf8'}));
let dispose:(()=>void)|undefined;
afterEach(()=>{act(()=>dispose?.());dispose=undefined;window.dispatchEvent(new Event('pagehide'));document.body.replaceChildren();vi.unstubAllGlobals();});
async function setup(last:Record<string,unknown>={}){
 document.body.innerHTML='<main data-company="'+data.company+'" data-actor="qa-user">'+data.body+'</main>';
 const product={...data.options.produk.items[0],value:'00000000-0000-4000-8000-000000000041',label:'GAB-41 · Gabah baru',name:'Gabah baru',revision:9,default_price:'12000'};
 const tax={...data.options.pajak.items[0],value:'00000000-0000-4000-8000-000000000042',label:'Pajak baru',version:'00000000-0000-4000-8000-000000000043'};
 const calls:string[]=[];
 const fetcher=vi.fn(async(input:string|URL,init?:RequestInit)=>{
  const url=new URL(String(input),'http://localhost');calls.push((init?.method??'GET')+' '+url.pathname);
  if(init?.method==='POST'){if(!url.pathname.endsWith('/pratinjau'))throw Error('Unexpected document write');return {ok:true,status:200,json:async()=>({snapshot:data.snapshot,fingerprint:'a'.repeat(64)})};}
  if(url.pathname.endsWith('/harga-terakhir'))return {ok:true,status:200,json:async()=>({items:last})};
  const kind=url.searchParams.get('jenis');
  return {ok:true,status:200,json:async()=>({items:kind==='produk'?[product]:kind==='pajak'?[tax]:[{value:'new-supplier',label:'Pemasok Baru'}],page:Number(url.searchParams.get('page')),more:false})};
 });
 vi.stubGlobal('fetch',fetcher);
 new Function(data.script.replace('<script>','').replace('</script>',''))();
 act(()=>{dispose=initializeLegacyChoices();});
 return {form:document.querySelector('form')!,product,tax,calls,fetcher,user:userEvent.setup()};
}
describe('form Pembelian nyata melalui adaptor',()=>{
 it('filters and selects the supplier using the existing bounded endpoint and native transaction field',async()=>{
  const {form,user,calls}=await setup();
  const box=form.querySelector<HTMLElement>('[data-commercial-picker][data-kind=pemasok]')!;
  const input=within(box).getByRole('combobox');await user.clear(input);await user.type(input,'Baru');
  expect((form.elements.namedItem('pemasok') as HTMLSelectElement).value).toBe('');
  await user.click(await within(box).findByRole('option',{name:'Pemasok Baru'}));
  expect(new FormData(form).get('pemasok')).toBe('new-supplier');
  expect(within(box).queryByRole('button',{name:'Cari'})).not.toBeInTheDocument();
  expect(calls).toContain('GET /pembelian/pilihan');expect(calls.every(x=>!x.includes('/simpan')||x.endsWith('/pratinjau'))).toBe(true);
 });
 it('does not let an unfinished tax search block Save after the operator chooses Tanpa PPN',async()=>{
  const {form,user}=await setup();const box=form.querySelector<HTMLElement>('[data-commercial-picker][data-kind=pajak]')!;
  const input=within(box).getByRole('combobox');await user.clear(input);await user.type(input,'Belum dipilih');expect(form.checkValidity()).toBe(false);
  const mode=form.elements.namedItem('item.0.mode_pajak') as HTMLSelectElement;await user.selectOptions(mode,'tanpa_pajak');
  await waitFor(()=>expect(input).toBeDisabled());expect((form.elements.namedItem('item.0.pajak_id') as HTMLSelectElement).value).toBe('');expect((form.elements.namedItem('item.0.versi_pajak') as HTMLInputElement).value).toBe('');
  expect(form.checkValidity()).toBe(true);
 });
 it('keeps edited unit/price while searching and Escape; explicit product/tax choices apply their metadata',async()=>{
  const {form,user,product,tax}=await setup();
  const unit=form.elements.namedItem('item.0.satuan') as HTMLSelectElement,price=form.elements.namedItem('item.0.harga') as HTMLInputElement;
  const originalUnit=unit.value;price.value='12345';
  const productBox=form.querySelector<HTMLElement>('[data-commercial-picker][data-kind=produk]')!;
  const input=within(productBox).getByRole('combobox');await user.clear(input);await user.type(input,'Tidak dipilih');
  expect(unit.value).toBe(originalUnit);expect(price.value).toBe('12345');
  await user.keyboard('{Escape}');expect(unit.value).toBe(originalUnit);expect(price.value).toBe('12345');
  await user.clear(input);await user.type(input,'baru');await user.click(await within(productBox).findByRole('option',{name:product.label}));
  expect((form.elements.namedItem('item.0.produk_revisi') as HTMLInputElement).value).toBe('9');
  expect((form.elements.namedItem('item.0.nama') as HTMLInputElement).value).toBe('Gabah baru');expect(unit.value).toBe('kg');
  const taxBox=form.querySelector<HTMLElement>('[data-commercial-picker][data-kind=pajak]')!;
  const taxInput=within(taxBox).getByRole('combobox');await user.clear(taxInput);await user.type(taxInput,'baru');await user.click(await within(taxBox).findByRole('option',{name:tax.label}));
  expect((form.elements.namedItem('item.0.versi_pajak') as HTMLInputElement).value).toBe(tax.version);
  expect(new FormData(form).getAll('item.0.produk')).toEqual([product.value]);
  expect(screen.getAllByRole('combobox').filter(x=>x.tagName==='INPUT')).toHaveLength(3);
 });
 it('fills the last supplier price once and never over a typed price',async()=>{
  const key='00000000-0000-4000-8000-000000000041',base=data.options.produk.items[0].base;
  const {form,user,product}=await setup({[key]:{unit:base,price:'11500',mode:'tanpa_pajak',tax:null,number:'PB-1',date:'01-12-2026'}});
  const field=(name:string)=>form.elements.namedItem('item.0.'+name) as HTMLInputElement;field('harga').value='';
  const box=form.querySelector<HTMLElement>('[data-commercial-picker][data-kind=produk]')!,input=within(box).getByRole('combobox');
  await user.clear(input);await user.type(input,'baru');await user.click(await within(box).findByRole('option',{name:product.label}));
  await waitFor(()=>expect(field('harga').value).toBe('11500'));expect(form.textContent).toContain('Harga terakhir dari pemasok ini: PB-1, 01-12-2026');
  await user.clear(field('jumlah'));await user.type(field('jumlah'),'2');expect(form.querySelector('[data-commercial-subtotal]')!.textContent).toBe('Rp23.000');
  await user.clear(field('harga'));await user.type(field('harga'),'9000');
  const supplier=form.querySelector<HTMLElement>('[data-commercial-picker][data-kind=pemasok]')!,pick=within(supplier).getByRole('combobox');
  await user.clear(pick);await user.type(pick,'Baru');await user.click(await within(supplier).findByRole('option',{name:'Pemasok Baru'}));
  expect(field('harga').value).toBe('9000');
 });
 it('Enter in a field, Tambah barang and Hapus barang never submit; values and row numbers stay exact',async()=>{
  Object.defineProperty(HTMLElement.prototype,'scrollIntoView',{configurable:true,value:vi.fn()});
  const {form,user,calls}=await setup();const sent=vi.fn((e:Event)=>{if(!e.defaultPrevented)calls.push('SUBMIT');e.preventDefault();});document.addEventListener('submit',sent);
  try{
   const field=(name:string)=>form.elements.namedItem(name) as HTMLInputElement,rows=()=>[...form.querySelectorAll<HTMLElement>('[data-commercial-row]')];
   const before=field('item.0.harga').value;await user.clear(field('item.0.jumlah'));await user.type(field('item.0.jumlah'),'7{Enter}');expect(calls).not.toContain('SUBMIT');expect(rows()).toHaveLength(1);
   for(const count of [2,3]){screen.getByRole('button',{name:'Tambah barang'}).focus();await user.keyboard('{Enter}');expect(rows()).toHaveLength(count);await waitFor(()=>expect(rows().at(-1)!.querySelector('[data-kind=produk]')!.contains(document.activeElement)).toBe(true));expect(document.activeElement).toHaveAttribute('role','combobox');}
   expect(field('item.0.jumlah').value).toBe('7');expect(field('item.0.harga').value).toBe(before);
   await user.type(field('item.2.harga'),'999');const kept=field('item.2.id').value;expect(new Set([0,1,2].map(n=>field('item.'+n+'.id').value)).size).toBe(3);
   await user.click(screen.getByRole('button',{name:'Hapus barang 2'}));expect(rows().map(r=>r.dataset.rowIndex)).toEqual(['0','1']);expect(field('item.1.id').value).toBe(kept);expect(field('item.1.harga').value).toBe('999');
   const names=[...new FormData(form).keys()];expect(names.some(n=>/\.2\.|baris-baru/.test(n))).toBe(false);expect(new Set(names).size).toBe(names.length);
   await user.click(screen.getByRole('button',{name:'Hapus barang 2'}));expect(screen.queryByRole('button',{name:/Hapus barang/})).toBeNull();expect(field('item.0.jumlah').value).toBe('7');expect(calls).not.toContain('SUBMIT');
   screen.getByRole('button',{name:/^Simpan/}).click();expect(calls).toContain('SUBMIT');
  }finally{document.removeEventListener('submit',sent);}
 });
});
