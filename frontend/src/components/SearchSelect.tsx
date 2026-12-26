import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { useInfiniteQuery, useQueryClient } from '@tanstack/react-query';
import Form from 'react-bootstrap/Form';
import Button from 'react-bootstrap/Button';
import './search-select.scss';

export type Choice = { value: string; label: string; description?: string; disabled?: boolean; data?: unknown };
export type ChoiceReason = 'edit' | 'select' | 'restore' | 'clear' | 'scope';
export type ChoicePage = { items: Choice[]; page: number; more: boolean };
export type LoadChoices = (query: string, page: number, signal: AbortSignal) => Promise<ChoicePage>;
export class ChoiceAccessChanged extends Error {}
type Props = {
  label: string; value: Choice | null; onChange: (value: Choice | null, reason: ChoiceReason) => void;
  load: LoadChoices; scope: string; required?: boolean; disabled?: boolean;
  onAccessChanged?: () => void; id?: string; hint?: string; error?: string;
};

export function SearchSelect({label,value,onChange,load,scope,required=false,disabled=false,onAccessChanged,id,hint='Ketik nama atau kode untuk mencari.',error}: Props) {
  const generated=useId(); const inputId=id ?? 'choice-'+generated; const listId=inputId+'-list'; const noteId=inputId+'-note';
  const input=useRef<HTMLInputElement>(null); const root=useRef<HTMLDivElement>(null);
  const committed=useRef<Choice|null>(value); const [previousScope,setPreviousScope]=useState(scope);
  const [text,setText]=useState(value?.label ?? ''); const [editing,setEditing]=useState(false);
  const [query,setQuery]=useState(''); const [open,setOpen]=useState(false); const [activeId,setActiveId]=useState<string|null>(null);
  const [accessLost,setAccessLost]=useState(false); const [composing,setComposing]=useState(false); const cache=useQueryClient();
  const scopeChanged=previousScope!==scope;
  useEffect(()=>{ if(!editing){setText(value?.label ?? '');committed.current=value;} },[value,editing]);
  useEffect(()=>{if(composing)return;const timer=setTimeout(()=>setQuery(editing ? text.trim() : ''),200);return()=>clearTimeout(timer);},[text,editing,composing]);
  useEffect(()=>{if(previousScope!==scope){const old=previousScope;setPreviousScope(scope);void cache.cancelQueries({queryKey:['lajur-choice',old]});cache.removeQueries({queryKey:['lajur-choice',old]});committed.current=null;setText('');setEditing(false);setQuery('');setOpen(false);setAccessLost(false);onChange(null,'scope');}},[scope,previousScope,cache,onChange]);
  const result=useInfiniteQuery({queryKey:['lajur-choice',scope,query],initialPageParam:1,
    queryFn:async({pageParam,signal})=>{const page=await load(query,pageParam,signal);if(page.page!==pageParam||!Array.isArray(page.items)||page.items.length>20||page.items.some(x=>typeof x.value!=='string'||typeof x.label!=='string'))throw new Error('Kontrak pilihan tidak sesuai.');return page;},
    getNextPageParam:last=>last.more ? last.page+1 : undefined,enabled:open&&!disabled&&!accessLost&&!scopeChanged,retry:false,staleTime:0,gcTime:0});
  const items=useMemo(()=>{const map=new Map<string,Choice>();for(const page of result.data?.pages ?? [])for(const item of page.items)if(!map.has(item.value))map.set(item.value,item);return [...map.values()];},[result.data]);
  const retained=value&&!items.some(x=>x.value===value.value) ? value : null;
  const searchPending=query!==(editing ? text.trim() : '');
  const rows=searchPending||scopeChanged ? [] : retained ? [retained,...items] : items;
  const active=rows.findIndex(item=>item.value===activeId);
  const invalid=accessLost||editing||required&&!value;
  useEffect(()=>{input.current?.setCustomValidity(accessLost ? 'Akses atau perusahaan berubah. Buka kembali halaman.' : editing ? 'Pilih hasil pencarian untuk menetapkan '+label.toLowerCase()+'.' : required&&!value ? 'Pilih '+label.toLowerCase()+'.' : '');},[editing,required,value,label,accessLost]);
  useEffect(()=>{setActiveId(null);},[query]);
  useEffect(()=>{if(open&&active>=0)document.getElementById(listId+'-'+active)?.scrollIntoView?.({block:'nearest'});},[active,open,listId]);
  useEffect(()=>{if(result.error instanceof ChoiceAccessChanged){setAccessLost(true);setOpen(false);setText('');committed.current=null;setEditing(false);onChange(null,'scope');cache.removeQueries({queryKey:['lajur-choice',scope]});onAccessChanged?.();}},[result.error,cache,scope,onChange,onAccessChanged]);
  const choose=(next:Choice)=>{if(next.disabled)return;committed.current=next;setEditing(false);setText(next.label);setQuery('');setOpen(false);setActiveId(null);onChange(next,'select');input.current?.focus();};
  const restore=()=>{setEditing(false);setText(committed.current?.label ?? '');setQuery('');setOpen(false);setActiveId(null);onChange(committed.current,'restore');};
  return <div className="lajur-search-select" ref={root}>
    <Form.Label htmlFor={inputId}>{label}{required&&<span aria-hidden="true"> *</span>}</Form.Label>
    <div className="lajur-choice-field">
      <Form.Control ref={input} id={inputId} type="text" role="combobox" value={scopeChanged?'':text} disabled={disabled||scopeChanged} aria-disabled={accessLost||undefined} required={required}
        autoComplete="off" maxLength={160} aria-autocomplete="list" aria-expanded={open} aria-controls={listId}
        aria-activedescendant={open&&active>=0 ? listId+'-'+active : undefined} aria-describedby={noteId} aria-invalid={editing||accessLost||error ? true : undefined}
        placeholder={'Ketik atau pilih '+label.toLowerCase()}
        onCompositionStart={()=>setComposing(true)} onCompositionEnd={()=>setComposing(false)} onFocus={()=>{if(!accessLost)setOpen(true);}} onClick={()=>{if(!accessLost)setOpen(true);}} onChange={event=>{if(accessLost)return;if(!editing)committed.current=value;setEditing(true);setText(event.target.value);setOpen(true);setActiveId(null);onChange(null,'edit');}}
        onBlur={event=>{if(!root.current?.contains(event.relatedTarget as Node))setOpen(false);}}
        onKeyDown={event=>{if(accessLost){if(event.key==='Enter')event.preventDefault();return;}if(event.nativeEvent.isComposing)return;
          if(event.key==='ArrowDown'||event.key==='ArrowUp'){event.preventDefault();setOpen(true);const next=rows.length ? Math.max(0,Math.min(rows.length-1,active+(event.key==='ArrowDown'?1:-1))) : -1;setActiveId(next>=0?rows[next].value:null);}
          else if(event.key==='Enter'){event.preventDefault();if(open&&active>=0&&rows[active])choose(rows[active]);else setOpen(true);}
          else if(event.key==='Escape'){event.preventDefault();restore();}}}/>
      {(text||value)&&!disabled&&!accessLost&&<Button type="button" variant="link" className="lajur-choice-clear" aria-label={'Kosongkan '+label.toLowerCase()} onMouseDown={e=>e.preventDefault()} onClick={()=>{committed.current=null;setText('');setEditing(false);setQuery('');onChange(null,'clear');input.current?.focus();}}>×</Button>}
    </div>
    <div id={noteId} className="lajur-choice-note" role="status">{accessLost ? 'Akses atau perusahaan berubah. Buka kembali halaman.' : editing ? 'Pilih hasil untuk menetapkan pilihan.' : error ? <span className="field-error">{error}</span> : value ? '' : hint}</div>
    {open&&!disabled&&!accessLost&&<div className="lajur-choice-popup">
      {result.isError&&!result.data ? <div role="alert">Pilihan belum dapat dimuat. Isian lain tetap.<Button type="button" variant="link" onMouseDown={e=>e.preventDefault()} onClick={()=>void result.refetch()}>Coba lagi</Button></div>
      : <><ul id={listId} role="listbox" aria-label={label} aria-busy={result.isFetching||searchPending}>
        {rows.map((item,index)=><li id={listId+'-'+index} key={item.value} role="option" aria-selected={activeId===item.value} aria-disabled={item.disabled||undefined}
          className={activeId===item.value?'active':''} onMouseDown={e=>e.preventDefault()} onMouseEnter={()=>setActiveId(item.value)} onClick={()=>choose(item)}>
          <span>{item.label}</span>{retained?.value===item.value&&<small>Pilihan tersimpan</small>}{item.description&&<small>{item.description}</small>}</li>)}
      </ul>{(result.isFetching||searchPending)&&<p role="status">Mencari…</p>}{!result.isFetching&&!searchPending&&!rows.length&&<p role="status">Tidak ada pilihan yang cocok.</p>}
      {result.isFetchNextPageError&&<div role="alert">Pilihan berikutnya belum dapat dimuat. Hasil sebelumnya tetap.<Button type="button" variant="link" disabled={result.isFetchingNextPage} onMouseDown={e=>e.preventDefault()} onClick={()=>void result.fetchNextPage()}>Coba muat berikutnya lagi</Button></div>}
      {result.hasNextPage&&!result.isFetchNextPageError&&<Button type="button" variant="link" disabled={result.isFetchingNextPage} onMouseDown={e=>e.preventDefault()} onClick={()=>void result.fetchNextPage()}>Muat pilihan berikutnya</Button>}</>}
    </div>}
    <span className="lajur-choice-validity" data-choice-invalid={invalid?'1':'0'} hidden />
  </div>;
}
