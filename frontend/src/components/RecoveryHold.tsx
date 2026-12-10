import type {InvalidPending} from './exactRecovery';
/** Corrupt bookkeeping never proves a failed transaction; no write/retry action. */
export function RecoveryHold({value}:{value:InvalidPending}){
 return <section role="alert" className="receiving-error"><h2>Hasil Simpan belum dapat dipastikan</h2><p>{value.message}</p>{value.request_id&&<p>Nomor permintaan: {value.request_id}</p>}<p>Jangan membuat transaksi pengganti. Cocokkan riwayat transaksi dan nomor permintaan sebelum melanjutkan.</p></section>;
}
export const missingRecovery=():InvalidPending=>({invalid:true,message:'Catatan permintaan tidak ditemukan setelah pengiriman. Transaksi baru ditahan; hasil server belum dapat dipastikan.'});
