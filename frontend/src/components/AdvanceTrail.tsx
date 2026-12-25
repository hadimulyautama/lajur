import {useEffect,useRef} from 'react';
import {rupiah} from './money';
export type TrailRow={id:string;date:string;amount:string;allocation:{number:string;href:string};advance:{number:string;href:string}|null};
/** Which advance paid part of this bill, and through which allocation. Only
 * relations the official readers state by identity are listed; what they do not
 * return is said so, never inferred. */
export function AdvanceTrail({rows,allocated}:{rows:TrailRow[]|undefined;allocated:string}){
 const section=useRef<HTMLDivElement>(null),ready=!!rows;
 // The trail arrives after the page, so Kembali to #jejak-dp is honoured here.
 useEffect(()=>{if(ready&&window.location.hash==='#jejak-dp')section.current?.scrollIntoView?.({block:'center',behavior:'instant'});},[ready]);
 if(!rows)return <p className="receiving-note" role="status">Memuat jejak DP…</p>;
 const missing=BigInt(allocated)-rows.reduce((sum,row)=>sum+BigInt(row.amount),0n);
 return <div className="advance-trail" id="jejak-dp" ref={section}><h4>Jejak DP</h4>
  {!!rows.length&&<ul className="receiving-history">{rows.map(row=><li key={row.id}><strong>{rupiah(row.amount)}</strong><span>{row.date.split('-').reverse().join('-')} · {row.advance?<>DP sumber <a href={row.advance.href}>{row.advance.number}</a></>:'DP sumber belum dapat dibaca'} · alokasi <a href={row.allocation.href}>{row.allocation.number}</a></span></li>)}</ul>}
  {missing>0n&&<p className="receiving-note">{rupiah(missing.toString())} dari DP yang dialokasikan belum dapat ditautkan ke dokumennya di sini.</p>}
 </div>;
}
