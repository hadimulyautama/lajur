/** Lists the Laporan catalogue opens directly. Presentation only. */
const lists=['/retur','/refund'];
const family=/^\/(?:retur|refund|sumber\/(?:return|refund)|baru\/(?:return|refund)\/|dokumen\/)/;
export type ReportEntry={list:string;href:string};

/** The catalogue view a list was opened from, with its own search and category. */
export function reportEntry(referrer:string,origin:string,pathname:string):ReportEntry|undefined{
 if(!lists.includes(pathname))return undefined;
 try{const u=new URL(referrer);return u.origin===origin&&u.pathname==='/laporan'?{list:pathname,href:'/laporan'+u.search}:undefined;}catch{return undefined;}
}
/** Leaving returns and refunds for another section also leaves the report. */
export const keepsReport=(pathname:string)=>family.test(pathname);
