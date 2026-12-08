import { afterEach,describe,it,expect,vi } from 'vitest';
import { act,screen,waitFor,fireEvent,within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { initializeLegacyChoices } from './bridge';
import { type PortElement,type RawChoice } from './ports';

let dispose:(()=>void)|undefined;
afterEach(()=>{act(()=>dispose?.());dispose=undefined;document.body.replaceChildren();});
function fixture(){
 document.body.innerHTML='<main data-company="a" data-actor="user-a"><form action="/pembelian/simpan"><div data-commercial-picker data-kind="pemasok"><label>Pemasok<select name="pemasok" required><option value="">Pilih pemasok</option><option value="old" selected>Pemasok Lama</option></select></label><details><summary>Cari pemasok</summary><input data-commercial-query><button type="button">Cari</button></details><p data-picked-note>Lokasi fisik gudang contoh</p></div><input name="referensi" value="Tetap"><button>Simpan</button></form></main>';
 const box=document.querySelector<PortElement>('[data-commercial-picker]')!,select=box.querySelector('select')!,form=document.querySelector('form')!;
 const old={value:'old',label:'Pemasok Lama'},next={value:'new',label:'Pemasok Baru',units:[{code:'karung',ratio:'25'}],revision:7};
 const cache=new Map<string,RawChoice>([[old.value,old]]);
 const change=vi.fn();
 select.addEventListener('change',()=>change(cache.get(select.value)??null));
 const load=vi.fn(async(_q:string,n:number)=>({items:[next],page:n,more:false}));
 box.lajurChoicePort={load,selected:()=>cache.get(select.value)??null,commit:item=>{if(item){cache.set(item.value,item);if(![...select.options].some(x=>x.value===item.value))select.append(new Option(item.label,item.value));}select.value=item?.value??'';}};
 act(()=>{dispose=initializeLegacyChoices();});
 return {box,select,form,change,load,next,user:userEvent.setup()};
}
describe('bridge formulir lama',()=>{
 it('shows one editable chooser and preserves native payload, metadata hooks and other fields',async()=>{
  const {form,select,user,change,next}=fixture();
  expect(screen.queryByRole('combobox',{name:'Pemasok'})).toHaveValue('Pemasok Lama');
  expect(screen.queryByText('Cari pemasok')).not.toBeVisible();expect(screen.getByText('Lokasi fisik gudang contoh')).toBeVisible();
  const input=screen.getByRole('combobox');await user.clear(input);await user.type(input,'Baru');
  expect(new FormData(form).get('pemasok')).toBe('');expect(form.checkValidity()).toBe(false);
  await user.click(await screen.findByRole('option',{name:'Pemasok Baru'}));
  expect(select.value).toBe('new');expect(change).toHaveBeenLastCalledWith(next);
  const data=new FormData(form);expect([...data.entries()]).toEqual([['pemasok','new'],['referensi','Tetap']]);expect(form.checkValidity()).toBe(true);
 });
 it('preserves edited dependent values while querying or cancelling; applies defaults only on an explicit choice',async()=>{
  const {form,select,user}=fixture();const price=document.createElement('input');price.name='harga';price.value='12345';form.append(price);
  select.addEventListener('change',event=>{const reason=(event as CustomEvent).detail?.lajurChoiceReason;if(!['edit','restore','scope'].includes(reason))price.value='default';});
  const input=screen.getByRole('combobox');await user.clear(input);await user.type(input,'Cari');expect(select.value).toBe('');expect(price.value).toBe('12345');
  await user.keyboard('{Escape}');expect(select.value).toBe('old');expect(price.value).toBe('12345');
  await user.clear(input);await user.type(input,'Baru');await user.click(await screen.findByRole('option',{name:'Pemasok Baru'}));expect(price.value).toBe('default');
 });
 it('forwards native focus and restores the unenhanced controls on disposal',async()=>{
  const {select,box}=fixture();act(()=>select.focus());expect(screen.getByRole('combobox')).toHaveFocus();
  act(()=>dispose?.());dispose=undefined;
  expect(box.querySelector('[data-lajur-choice-root]')).toBeNull();
  expect(box.querySelector('label select')).toBe(select);expect(select).not.toHaveAttribute('aria-hidden');expect(select).not.toHaveClass('lajur-native-choice');
  expect(box.querySelector('details')).not.toHaveAttribute('hidden');expect(box.querySelector('[data-lajur-retained-note-anchor]')).toBeNull();expect(box.querySelector('[data-picked-note]')).toHaveTextContent('Lokasi fisik gudang contoh');
 });
 it('clears a previous-company ID and cancels the old request after a company switch',async()=>{
  const {box,select,user}=fixture();let signal:AbortSignal|undefined;
  box.lajurChoicePort!.load=async(_q,n,s)=>{signal=s;return new Promise(()=>{});};
  await user.click(screen.getByRole('combobox'));await waitFor(()=>expect(signal).toBeDefined());const previous=signal;
  act(()=>{document.querySelector<HTMLElement>('main')!.dataset.company='b';});
  await waitFor(()=>expect(select.value).toBe(''));expect(previous?.aborted).toBe(true);expect(screen.getByRole('combobox')).toHaveValue('');
 });
 it('remounts a cloned row once without inheriting a stale React tree or duplicate named fields',async()=>{
  const {box,form}=fixture();const clone=box.cloneNode(true) as PortElement;
  clone.lajurChoicePort={load:async(_q,n)=>({items:[],page:n,more:false}),selected:()=>null,commit:()=>{}};
  act(()=>{form.append(clone);clone.querySelector('select')!.focus();});await waitFor(()=>expect(screen.getAllByRole('combobox')).toHaveLength(2));
  expect(within(clone).getByRole('combobox')).toHaveFocus();expect(clone.querySelectorAll('[data-lajur-choice-root]')).toHaveLength(1);expect(clone.querySelectorAll('select[name=pemasok]')).toHaveLength(1);
  act(()=>clone.remove());await waitFor(()=>expect(screen.getAllByRole('combobox')).toHaveLength(1));
 });
 it('resumes one chooser after BFCache Back without duplicate listeners or lost selection',async()=>{
  const {select}=fixture();
  act(()=>window.dispatchEvent(new PageTransitionEvent('pagehide',{persisted:true})));
  expect(document.querySelectorAll('[data-lajur-choice-root]')).toHaveLength(1);expect(select.value).toBe('old');
  act(()=>window.dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true})));
  expect(screen.getByRole('combobox',{name:'Pemasok'})).toHaveValue('Pemasok Lama');expect(document.querySelectorAll('[data-lajur-choice-root]')).toHaveLength(1);
  act(()=>window.dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true})));
  expect(document.querySelectorAll('[data-lajur-choice-root]')).toHaveLength(1);
 });
 it('keeps a pending query invalid across BFCache without restoring a hidden old ID',async()=>{
  const {select,user}=fixture();const input=screen.getByRole('combobox');await user.clear(input);await user.type(input,'Belum dipilih');
  act(()=>window.dispatchEvent(new PageTransitionEvent('pagehide',{persisted:true})));act(()=>window.dispatchEvent(new PageTransitionEvent('pageshow',{persisted:true})));
  expect(screen.getByRole('combobox')).toHaveValue('Belum dipilih');expect(select.value).toBe('');expect(screen.getByRole('combobox')).toBeInvalid();
  await user.keyboard('{Escape}');expect(select.value).toBe('old');expect(input).toHaveValue('Pemasok Lama');
 });
 it('syncs a dependent native selection changed by another field without submitting an invisible old label',async()=>{
  const {select,form}=fixture();const input=screen.getByRole('combobox');
  act(()=>{select.append(new Option('Akun otomatis B','b'));select.value='b';});
  // The native port owns selected metadata; simulate a form's dependency hook by replacing it.
  const box=select.closest<PortElement>('[data-commercial-picker]')!;
  box.lajurChoicePort!.selected=()=>select.value?{value:select.value,label:select.selectedOptions[0].textContent!}:null;
  act(()=>form.dispatchEvent(new Event('change',{bubbles:true})));
  await waitFor(()=>expect(input).toHaveValue('Akun otomatis B'));expect(new FormData(form).get('pemasok')).toBe('b');
 });
 it('mirrors disabled/required changes and keeps native invalid handling on the visible field',async()=>{
  const {select,user,form}=fixture();act(()=>{select.disabled=true;});await waitFor(()=>expect(screen.getByRole('combobox')).toBeDisabled());
  act(()=>{select.disabled=false;});await waitFor(()=>expect(screen.getByRole('combobox')).not.toBeDisabled());
  await user.click(screen.getByRole('button',{name:'Kosongkan pemasok'}));expect(form.checkValidity()).toBe(false);
  fireEvent.invalid(select);expect(screen.getByRole('combobox')).toHaveFocus();expect(screen.getByRole('combobox')).toBeInvalid();
 });
});
