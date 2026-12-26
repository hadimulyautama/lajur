const format=new Intl.DateTimeFormat('id-ID',{day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit',hour12:false,timeZone:'Asia/Jakarta'});
/** DD-MM-YYYY HH:mm WIB, the same moment on every history. */
export function waktu(value:string){
 const p=Object.fromEntries(format.formatToParts(new Date(value)).map(x=>[x.type,x.value]));
 return p.day+'-'+p.month+'-'+p.year+' '+p.hour+':'+p.minute+' WIB';
}
