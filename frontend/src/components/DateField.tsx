import {useEffect,useId,useRef,useState} from 'react';
const human=(iso:string)=>{const m=/^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);return m?m[3]+'-'+m[2]+'-'+m[1]:iso;};
function isoOf(text:string){
 const m=/^(\d{2})-(\d{2})-(\d{4})$/.exec(text.trim());if(!m)return '';
 const iso=m[3]+'-'+m[2]+'-'+m[1],day=new Date(iso+'T00:00:00Z');
 return !Number.isNaN(day.getTime())&&day.toISOString().slice(0,10)===iso?iso:'';
}
/** DD-MM-YYYY on every device. A bare date input follows the browser's language
 * instead, so the same day would read differently here than on server forms. */
export function DateField({label,value,onChange,min,max,readOnly=false,optional=false,id:given,error}:{label:string;value:string;onChange:(iso:string)=>void;min?:string;max?:string;readOnly?:boolean;/** Empty is allowed; an unreadable date is passed on as typed, so the caller cannot mistake it for empty. */optional?:boolean;id?:string;/** A caller's reason, shown when the date itself is readable. */error?:string}){
 const generated=useId(),id=given??generated,native=useRef<HTMLInputElement>(null);const[text,setText]=useState(human(value));
 useEffect(()=>{if(value&&isoOf(text)!==value)setText(human(value));},[value]);
 const iso=isoOf(text);
 const own=optional&&!text.trim()?'':!iso?'Gunakan tanggal-bulan-tahun, contoh 26-12-2026.':min&&iso<min?'Tidak boleh sebelum '+human(min)+'.':max&&iso>max?'Tidak boleh sesudah '+human(max)+'.':'';
 const problem=own||error;
 const change=(next:string)=>{setText(next);const day=isoOf(next);onChange(day&&(!min||day>=min)&&(!max||day<=max)?day:optional?next.trim():'');};
 return <div className="field"><label htmlFor={id}>{label}</label><span className="date-field">
  <input id={id} type="text" inputMode="numeric" autoComplete="off" maxLength={10} placeholder="DD-MM-YYYY" value={text} readOnly={readOnly} onChange={e=>change(e.target.value)} aria-invalid={!!problem} aria-describedby={problem?id+'-error':undefined}/>
  {!readOnly&&<><button type="button" className="btn btn-outline-secondary" aria-label={'Pilih '+label.toLowerCase()} onClick={()=>{const input=native.current;if(!input)return;input.value=iso;try{input.showPicker();}catch{input.focus();}}}>
   <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/></svg></button>
  <input ref={native} type="date" tabIndex={-1} aria-hidden="true" min={min} max={max} onChange={e=>{if(e.target.value)change(human(e.target.value));}}/></>}
 </span>{problem&&<span id={id+'-error'} role="alert" className="field-error">{problem}</span>}</div>;
}
