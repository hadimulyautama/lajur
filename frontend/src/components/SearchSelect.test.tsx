import { useState } from 'react';
import { describe,it,expect,vi } from 'vitest';
import { render,screen,waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient,QueryClientProvider } from '@tanstack/react-query';
import { SearchSelect,ChoiceAccessChanged,type Choice,type LoadChoices } from './SearchSelect';
const old={value:'old-id',label:'Pemasok Lama'};
function Harness({load,scope='actor-a:company-a:pemasok',initial=old,onSave=vi.fn()}:{load:LoadChoices;scope?:string;initial?:Choice|null;onSave?:()=>void}){
 const [value,setValue]=useState<Choice|null>(initial);
 return <form onSubmit={e=>{e.preventDefault();onSave();}}><SearchSelect label="Pemasok" value={value} onChange={setValue} load={load} scope={scope} required/><input type="hidden" name="pemasok" value={value?.value??''}/><button type="submit">Simpan</button><output aria-label="ID terpilih">{value?.value??''}</output></form>;
}
function setup(load:LoadChoices,props:Partial<Parameters<typeof Harness>[0]>={}){
 const client=new QueryClient({defaultOptions:{queries:{retry:false,refetchOnWindowFocus:false}}});
 const view=render(<QueryClientProvider client={client}><Harness load={load} {...props}/></QueryClientProvider>);return {user:userEvent.setup(),client,...view};
}
const page=(query:string,page=1)=>({items:[{value:'new-id',label:query?'Pemasok Baru':'Pilihan Awal'}],page,more:false});
describe('SearchSelect satu field',()=>{
 it('uses one named combobox and keeps a selected ID separately from its label',async()=>{
  const load=vi.fn(async(q:string,n:number)=>page(q,n));const{user}=setup(load);
  const input=screen.getByRole('combobox',{name:'Pemasok'});expect(input).toHaveValue(old.label);expect(screen.queryAllByRole('textbox')).toHaveLength(0);
  await user.click(input);await screen.findByRole('option',{name:/Pilihan Awal/});expect(screen.getByRole('option',{name:/Pemasok Lama/})).toHaveTextContent('Pilihan tersimpan');expect(screen.getByLabelText('ID terpilih')).toHaveTextContent('old-id');
 });
 it('clears the submitted old ID immediately when text is changed and blocks free-text Save',async()=>{
  const save=vi.fn();const{user,container}=setup(async(q,n)=>page(q,n),{onSave:save});const input=screen.getByRole('combobox');
  await user.clear(input);await user.type(input,'Baru');expect(container.querySelector('input[name=pemasok]')).toHaveValue('');expect(input).toBeInvalid();
  await user.click(screen.getByRole('button',{name:'Simpan'}));expect(save).not.toHaveBeenCalled();expect(input).toHaveValue('Baru');
 });
 it('filters after typing and submits the chosen ID, never the query text',async()=>{
  const save=vi.fn();const{user,container}=setup(async(q,n)=>page(q,n),{onSave:save});const input=screen.getByRole('combobox');
  await user.clear(input);await user.type(input,'Baru');await user.click(await screen.findByRole('option',{name:'Pemasok Baru'}));
  expect(input).toHaveValue('Pemasok Baru');expect(input).toBeValid();expect(container.querySelector('input[name=pemasok]')).toHaveValue('new-id');
  await user.click(screen.getByRole('button',{name:'Simpan'}));expect(save).toHaveBeenCalledOnce();
 });
 it('supports ArrowDown/Enter selection without implicit form Save',async()=>{
  const save=vi.fn();const{user}=setup(async(q,n)=>page(q,n),{onSave:save});const input=screen.getByRole('combobox');await user.click(input);await screen.findByRole('option',{name:'Pilihan Awal'});
  await user.keyboard('{ArrowDown}{ArrowDown}{Enter}');expect(input).toHaveValue('Pilihan Awal');expect(save).not.toHaveBeenCalled();expect(input).toHaveAttribute('aria-expanded','false');
 });
 it('Escape restores the previously chosen ID after an uncommitted query',async()=>{
  const{user,container}=setup(async(q,n)=>page(q,n));const input=screen.getByRole('combobox');await user.clear(input);await user.type(input,'Tidak dipilih');await user.keyboard('{Escape}');
  expect(input).toHaveValue(old.label);expect(container.querySelector('input[name=pemasok]')).toHaveValue(old.value);expect(input).toBeValid();
 });
 it('appends 20/20/1 bounded pages and keeps the selected extra without dropping result20',async()=>{
  const load=vi.fn(async(_q:string,n:number)=>({page:n,more:n<3,items:Array.from({length:n===3?1:20},(_,i)=>({value:'id-'+((n-1)*20+i+1),label:'Nama '+((n-1)*20+i+1)}))}));const{user}=setup(load);await user.click(screen.getByRole('combobox'));await screen.findByRole('option',{name:'Nama 20'});
  expect(screen.getAllByRole('option')).toHaveLength(21);await user.click(screen.getByRole('button',{name:'Muat pilihan berikutnya'}));await screen.findByRole('option',{name:'Nama 40'});expect(screen.getAllByRole('option')).toHaveLength(41);
  await user.click(screen.getByRole('button',{name:'Muat pilihan berikutnya'}));await screen.findByRole('option',{name:'Nama 41'});expect(screen.getAllByRole('option')).toHaveLength(42);expect(screen.queryByRole('button',{name:'Muat pilihan berikutnya'})).not.toBeInTheDocument();expect(load.mock.calls.map(x=>x[1])).toEqual([1,2,3]);
 });
 it('does not publish an older query after a newer query is visible',async()=>{
  let resolveOld:((x:Awaited<ReturnType<LoadChoices>>)=>void)|undefined;
  const load:LoadChoices=async(q,n)=>q==='Lama' ? new Promise(resolve=>{resolveOld=resolve;}) : {items:[{value:'new',label:q==='Baru'?'Hasil Baru':'Awal'}],page:n,more:false};
  const{user}=setup(load);const input=screen.getByRole('combobox');await user.clear(input);await user.type(input,'Lama');await waitFor(()=>expect(resolveOld).toBeDefined());
  await user.clear(input);await user.type(input,'Baru');await screen.findByRole('option',{name:'Hasil Baru'});resolveOld?.({items:[{value:'stale',label:'Hasil Lama'}],page:1,more:false});
  await waitFor(()=>expect(screen.queryByRole('option',{name:'Hasil Lama'})).not.toBeInTheDocument());expect(screen.getByRole('option',{name:'Hasil Baru'})).toBeInTheDocument();
 });
 it('keeps the highlighted identity when a retained item enters an appended page',async()=>{
  const chosen={value:'id-41',label:'Nama 41'};const load:LoadChoices=async(_q,n)=>({page:n,more:n<3,items:Array.from({length:n===3?1:20},(_,i)=>({value:'id-'+((n-1)*20+i+1),label:'Nama '+((n-1)*20+i+1)}))});
  const{user,container}=setup(load,{initial:chosen});const input=screen.getByRole('combobox');await user.click(input);await screen.findByRole('option',{name:'Nama 20'});await user.keyboard('{ArrowDown}');
  await user.click(screen.getByRole('button',{name:'Muat pilihan berikutnya'}));await screen.findByRole('option',{name:'Nama 40'});await user.click(screen.getByRole('button',{name:'Muat pilihan berikutnya'}));
  await waitFor(()=>expect(screen.getAllByRole('option')).toHaveLength(41));await user.keyboard('{Enter}');expect(container.querySelector('input[name=pemasok]')).toHaveValue('id-41');
 });
 it('keeps successful pages and retries only the failed next page',async()=>{
  const calls:number[]=[];let fail=true;const load:LoadChoices=async(_q,n)=>{calls.push(n);if(n===2&&fail){fail=false;throw new Error('next page offline');}return {page:n,more:n===1,items:Array.from({length:20},(_,i)=>({value:String((n-1)*20+i+1),label:'Nomor '+((n-1)*20+i+1)}))};};
  const{user}=setup(load);await user.click(screen.getByRole('combobox'));await screen.findByRole('option',{name:'Nomor 20'});await user.click(screen.getByRole('button',{name:'Muat pilihan berikutnya'}));
  await screen.findByRole('button',{name:'Coba muat berikutnya lagi'});expect(screen.getByRole('option',{name:'Nomor 20'})).toBeInTheDocument();
  await user.click(screen.getByRole('button',{name:'Coba muat berikutnya lagi'}));await screen.findByRole('option',{name:'Nomor 40'});expect(calls).toEqual([1,2,2]);expect(screen.getAllByRole('option')).toHaveLength(41);
 });
 it('rejects an oversized server window rather than silently dropping data',async()=>{
  const{user}=setup(async(_q,n)=>({page:n,more:false,items:Array.from({length:21},(_,i)=>({value:String(i),label:'Nama'+i}))}));await user.click(screen.getByRole('combobox'));expect(await screen.findByRole('alert')).toHaveTextContent('Pilihan belum dapat dimuat');expect(screen.queryByRole('option')).not.toBeInTheDocument();
 });
 it('offers a read-only retry when the catalogue fails and preserves the selected value',async()=>{
  let attempt=0;const load=vi.fn(async(q:string,n:number)=>{if(!attempt++)throw new Error('offline');return page(q,n);});const{user}=setup(load);await user.click(screen.getByRole('combobox'));await screen.findByRole('alert');expect(screen.getByLabelText('ID terpilih')).toHaveTextContent(old.value);
  await user.click(screen.getByRole('button',{name:'Coba lagi'}));await screen.findByRole('option',{name:'Pilihan Awal'});expect(screen.getByRole('combobox')).toHaveValue(old.label);
 });
 it('removes old tenant choice on a changed scope and aborts its request',async()=>{
  let signal:AbortSignal|undefined;const load:LoadChoices=async(_q,n,s)=>{signal=s;return new Promise(()=>{});};const{user,rerender,client,container}=setup(load);await user.click(screen.getByRole('combobox'));await waitFor(()=>expect(signal).toBeDefined());
  const oldSignal=signal;rerender(<QueryClientProvider client={client}><Harness load={load} scope="actor-a:company-b:pemasok"/></QueryClientProvider>);await waitFor(()=>expect(container.querySelector('input[name=pemasok]')).toHaveValue(''));expect(oldSignal?.aborted).toBe(true);expect(screen.getByRole('combobox')).toHaveValue('');
 });
 it('allows keyboard focus to leave a chooser after access loss while Save remains invalid',async()=>{
  const {user}=setup(async()=>{throw new ChoiceAccessChanged('changed');});const input=screen.getByRole('combobox');await user.click(input);
  await waitFor(()=>expect(input).toHaveAttribute('aria-disabled','true'));await user.tab();expect(screen.getByRole('button',{name:'Simpan'})).toHaveFocus();expect(input).toBeInvalid();
 });
 it('clears choices and requires reload when server reports a changed company/access',async()=>{
  const save=vi.fn();const{user,container}=setup(async()=>{throw new ChoiceAccessChanged('changed');},{onSave:save});await user.click(screen.getByRole('combobox'));await waitFor(()=>expect(screen.getByRole('combobox')).toHaveAttribute('aria-disabled','true'));expect(container.querySelector('input[name=pemasok]')).toHaveValue('');expect(screen.getByText('Akses atau perusahaan berubah. Buka kembali halaman.')).toBeInTheDocument();await user.click(screen.getByRole('button',{name:'Simpan'}));expect(save).not.toHaveBeenCalled();expect(screen.getByRole('combobox')).toBeInvalid();
 });
});

describe('SearchSelect scope and repeated use regressions',()=>{
 it('keeps an empty chooser enabled after a scope change with no other state change',async()=>{
  const load=vi.fn(async(_q:string,n:number)=>({items:[{value:'new-company-item',label:'Pilihan perusahaan baru'}],page:n,more:false}));
  const {user,client,rerender}=setup(load,{initial:null});
  rerender(<QueryClientProvider client={client}><Harness load={load} initial={null} scope="actor-a:company-b:empty"/></QueryClientProvider>);
  await waitFor(()=>expect(screen.getByRole('combobox')).toBeEnabled());await user.click(screen.getByRole('combobox'));
  expect(await screen.findByRole('option',{name:'Pilihan perusahaan baru'})).toBeInTheDocument();
 });
 it('reopens a selected focused chooser on click without requiring a blur or typing',async()=>{
  const {user}=setup(async(q,n)=>page(q,n));const input=screen.getByRole('combobox');
  await user.click(input);await user.click(await screen.findByRole('option',{name:'Pilihan Awal'}));expect(input).toHaveFocus();expect(input).toHaveAttribute('aria-expanded','false');
  await user.click(input);expect(input).toHaveAttribute('aria-expanded','true');expect(await screen.findByRole('option',{name:/Pilihan Awal/})).toBeInTheDocument();
 });
});
