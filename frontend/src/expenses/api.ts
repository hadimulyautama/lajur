import type {components} from '../api/expenses.generated';
import {date,request,type Session} from '../receiving/api';
export type Schema=components['schemas'];
export const call=<T>(path:string,session:Session|null,signal?:AbortSignal)=>request<T>(path,session,signal,undefined,false,'/api/v1/expenses');
export const EXPENSE:Record<Schema['ExpenseStatus'],string>={belum:'Belum dibayar',sebagian:'Dibayar sebagian',lunas:'Lunas',draf:'Draf'};
export const KIND={sekali:'Sekali',berulang:'Berulang'} as const;
export const ORDER:Record<Schema['ExpenseOrder'],string>={tanggal_desc:'Terbaru',tanggal_asc:'Terlama',jumlah_desc:'Jumlah terbesar',jumlah_asc:'Jumlah terkecil',nomor_asc:'Nomor biaya'};
export const SCHEDULE:Record<Schema['ScheduleStatus'],string>={aktif:'Aktif',dijeda:'Dijeda',selesai:'Selesai',tertahan:'Tertahan',dihentikan:'Dihentikan'};
const known=(labels:Record<string,string>,key:string|null|undefined,other:string)=>key&&Object.hasOwn(labels,key)?labels[key]!:other;
const RUN={periode:'Periode pembukuan tertutup atau tanggal belum dapat dibukukan.',akun:'Akun biaya perlu diperiksa.',penerima:'Penerima biaya perlu diperiksa.',pajak:'Pengaturan pajak belum sesuai untuk tanggal kejadian. Buka Ubah jadwal untuk memeriksa pajak pembelian dan perlakuan PPN.',data:'Isian jadwal atau item biaya perlu diperiksa.',identitas:'Konfigurasi Sistem perusahaan perlu diperiksa.'};
const WORKER={belum_terkonfirmasi:'Pelaksana otomatis belum terkonfirmasi baru-baru ini.',transport:'Koneksi pelaksana otomatis mengalami gangguan.',konfigurasi:'Konfigurasi pelaksana otomatis perlu diperiksa.',metadata:'Versi pelaksana otomatis perlu diperiksa.'};
const PREPAID={aktif:'Terjadwal',tertahan:'Tertahan',akses_dijeda:'Akses dijeda',sistem_belum_siap:'Sistem belum siap',worker_belum_dikonfirmasi:'Menunggu pemrosesan',selesai:'Selesai',dihapus:'Dihapus'};
const PREPAID_REASON={periode:'Periode tanggal pengakuan terkunci atau belum tersedia.',akun:'Periksa akun aset/beban yang aktif dan sesuai.',identitas:'Identitas kejadian sudah digunakan; perlu pemeriksaan admin.'};
export const runReason=(reason:string|null)=>known(RUN,reason,'Penyebab perlu diperiksa.');
/** Only a schedule that should still run needs the executor. */
export const workerWarning=(r:Schema['Schedule'])=>r.worker==='siap'||r.status!=='aktif'&&r.status!=='tertahan'?undefined:known(WORKER,r.worker,'Kesiapan pelaksana otomatis perlu diperiksa.');
export function nextRun(r:Schema['Schedule']):{text:string;note?:string}{
 if(r.status==='dijeda'||r.status==='dihentikan')return {text:'Tidak dijalankan',note:'Jadwal '+r.status+'.'};
 if(r.status==='selesai')return {text:'Tidak ada',note:'Jadwal selesai.'};
 if(!r.next_date)return {text:'Belum tersedia'};
 return {text:date(r.next_date),note:r.status==='tertahan'?'Belum terbentuk · perlu diperiksa':r.due?'Menunggu pemrosesan':'Menunggu tanggal pelaksanaan'};
}
const moment=(value:string)=>{
 const parts=Object.fromEntries(new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Jakarta',day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(new Date(value)).map(p=>[p.type,p.value]));
 return parts.day+'-'+parts.month+'-'+parts.year+' '+parts.hour+':'+parts.minute+' WIB';
};
export function prepaidStatus(r:Schema['Prepaid']):string{
 if(r.failure_reason&&r.status!=='dihapus'&&r.status!=='selesai')return (r.retry_at?'Menunggu coba ulang sampai '+moment(r.retry_at):'Menunggu pemrosesan')+' — '+known(PREPAID_REASON,r.failure_reason,'Periksa penyebabnya pada riwayat.');
 return known(PREPAID,r.status,'Belum diketahui');
}
