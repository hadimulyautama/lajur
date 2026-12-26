import {date} from '../receiving/api';
import type {Input,Schema} from './api';
type Book=Schema['Book'];type Component=Schema['Component'];
/** Guidance from the state the API returned. The server still decides every action. */
export const componentName=(c:{id:string;name:string},b:Book)=>c.id===b.asset_id?'Seluruh aset':c.name;
/** Why an action cannot apply to this asset as it stands. Absent means it may be tried. */
export function blocked(b:Book):Record<string,string>{
 const cs=b.components,out:Record<string,string>={};
 if(cs.every(c=>c.stop))out.renovasi='Semua komponen sudah dihentikan.';
 if(cs.length<2)out.ganti_komponen='Pisahkan aset menjadi komponen lebih dahulu.';
 if(cs.length>1)out.pisah_komponen='Aset sudah dipisah menjadi komponen.';else if(cs[0].stop)out.pisah_komponen='Aset sudah dihentikan.';
 const schedule=b.mode==='tanpa'?'Aset ini Tanpa Penyusutan.':b.revision===0?'Aset belum memiliki komponen; gunakan halaman Penyusutan dan otomasi.':'';
 if(schedule||!cs.some(c=>!componentBlocked('mulai_komponen',c)))out.mulai_komponen=schedule||'Semua komponen sudah dimulai atau dihentikan.';
 if(schedule||!cs.some(c=>!componentBlocked('hentikan_permanen',c)))out.hentikan_permanen=schedule||'Tidak ada komponen yang penyusutannya sedang berjalan.';
 return out;
}
export function componentBlocked(kind:string,c:Component):string|undefined{
 if(c.stop&&kind!=='ganti_komponen')return 'Sudah dihentikan '+date(c.stop);
 if(kind==='mulai_komponen'&&c.start)return 'Sudah dimulai '+date(c.start);
 if(kind==='hentikan_permanen'&&!c.start)return 'Penyusutan belum dimulai';
}
/** A running schedule needs its successor's day; starting one always does. */
export function needsStart(kind:string,b:Book,target?:Component):boolean{
 if(kind==='mulai_komponen')return true;
 const c=kind==='renovasi'?target??(b.components.length===1?b.components[0]:undefined):kind==='pisah_komponen'?b.components[0]:undefined;
 return !!c&&b.mode==='dengan'&&!!c.start&&!c.stop&&BigInt(c.accumulated_minor)<BigInt(c.cost_minor)-BigInt(c.residual_minor);
}
const iso=/^\d{4}-\d{2}-\d{2}$/,money=/^(0|[1-9]\d{0,12})([.,]\d{1,2})?$/,months=/^[1-9]\d{0,3}$/;
/** Field by field, in the order of the form. Empty when the server may be asked. */
export function problems(v:Input,b:Book):Record<string,string>{
 const out:Record<string,string>={},kind=v.jenis,target=b.components.find(c=>c.id===v.komponen);
 const start=(k:string)=>{if(!v[k]){if(needsStart(kind,b,target))out[k]=kind==='mulai_komponen'?'Isi tanggal mulai penyusutan.':'Penyusutan sedang berjalan. Isi tanggal mulai berikutnya.';}else if(!iso.test(v[k]))out[k]='Gunakan tanggal-bulan-tahun, contoh 26-12-2026.';else if(iso.test(v.efektif)&&v[k]<v.efektif)out[k]='Tanggal mulai tidak boleh sebelum tanggal efektif.';};
 const amount=(k:string,what:string,positive=false)=>{if(!v[k])out[k]='Isi '+what+'.';else if(!money.test(v[k])||positive&&!/[1-9]/.test(v[k]))out[k]='Isi angka Rupiah tanpa pemisah ribuan, contoh 1000000.';};
 const plan=(p:string)=>{if(b.mode==='tanpa')return;if(!v[p+'umur'])out[p+'umur']='Isi sisa umur dalam bulan.';else if(!months.test(v[p+'umur'])||Number(v[p+'umur'])>1200)out[p+'umur']='Isi 1 sampai 1200 bulan.';amount(p+'residu','nilai residu; tulis 0 jika tidak ada');start(p+'mulai');};
 if(!iso.test(v.efektif))out.efektif='Isi tanggal efektif.';
 else if(kind==='hentikan_permanen'&&target?.start&&v.efektif<=target.start)out.efektif='Tanggal henti harus setelah '+date(target.start)+', saat penyusutan komponen dimulai.';
 if(!v.alasan)out.alasan='Isi alasan.';if(!v.referensi)out.referensi='Isi referensi bukti.';
 if(kind==='pisah_komponen'){for(let i=0;i<Number(v.jumlah_komponen);i++){const p=`c${i}_`;if(!v[p+'nama'].trim())out[p+'nama']='Isi nama komponen.';amount(p+'biaya','nilai perolehan');amount(p+'akumulasi','akumulasi penyusutan; tulis 0 jika tidak ada');plan(p);}return out;}
 // One undivided asset is its own component; the contract accepts it unnamed.
 if(!v.komponen&&!(kind==='renovasi'&&b.components.length===1))out.komponen='Pilih komponen.';
 if(kind==='mulai_komponen')start('mulai');
 if(kind==='renovasi'||kind==='ganti_komponen'){
  if(!v.sumber)out.sumber='Pilih sumber biaya Pembelian.';
  if(kind==='ganti_komponen'){if(!v.akun_rugi)out.akun_rugi='Pilih akun kerugian pelepasan.';if(!v.nama.trim())out.nama='Isi nama komponen baru.';amount('hasil_pelepasan','hasil pelepasan; tulis 0 jika tidak ada');}
  amount('jumlah','nilai yang dipakai',true);plan('');
 }
 return out;
}
