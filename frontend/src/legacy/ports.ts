import { ChoiceAccessChanged,type Choice,type ChoicePage } from '../components/SearchSelect';
export type RawChoice={value:string;label:string;[key:string]:unknown};
export type RawPage={items:RawChoice[];page?:number;more:boolean};
export type LegacyPort={load:(q:string,page:number,signal:AbortSignal)=>Promise<RawPage>;selected:()=>RawChoice|null;commit:(value:RawChoice|null)=>void;context?:()=>string};
export type PortElement=HTMLElement&{lajurChoicePort?:LegacyPort};
export function asChoice(item:RawChoice):Choice {return {value:item.value,label:item.label,data:item};}
export async function pageFromPort(port:LegacyPort,q:string,page:number,signal:AbortSignal):Promise<ChoicePage>{
 try{
  const raw=await port.load(q,page,signal);if(signal.aborted)throw new DOMException('Lookup cancelled','AbortError');
  if(!raw||!Array.isArray(raw.items)||typeof raw.more!=='boolean')throw new Error('Bentuk pilihan belum sesuai.');
  let rows=raw.items;const selected=port.selected();
  // Some legacy read helpers prepend one retained selection to a full20 window.
  // Remove that explicit extra only; never drop the twentieth main result.
  if(rows.length===21&&selected&&rows[0].value===selected.value)rows=rows.slice(1);
  if(rows.length>20||rows.some(x=>typeof x.value!=='string'||typeof x.label!=='string'))throw new Error('Batas pilihan belum sesuai.');
  return {items:rows.map(asChoice),page:raw.page??page,more:raw.more};
 }catch(error){if(error&&typeof error==='object'&&'status'in error&&[401,403,409].includes(Number(error.status)))throw new ChoiceAccessChanged('Akses atau perusahaan berubah.');throw error;}
}
