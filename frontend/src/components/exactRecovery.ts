/** Per-tab exact-body recovery shared by financial modules. This never sends,
 * retries or cancels a transaction. Only a known server ACK may clear a record. */
export type RecoveryScope={actor_id:string;company_id:string};
export type InvalidPending={invalid:true;message:string;request_id?:string};
export const uuid=(v:unknown):v is string=>typeof v==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(v)&&v!=='00000000-0000-0000-0000-000000000000';
export function recoveryStore<T>(namespace:string,valid:(value:unknown,scope:RecoveryScope)=>value is T){
 const key=(s:RecoveryScope)=>namespace+':'+s.actor_id+':'+s.company_id;
 return {
  remember(s:RecoveryScope,value:T):T {
   if(!valid(value,s))throw new Error('Catatan pemulihan tidak dapat disiapkan. Tidak ada pengiriman baru.');
   try{sessionStorage.setItem(key(s),JSON.stringify(value));}catch{throw new Error('Pemulihan browser belum dapat disimpan. Isian tetap; tidak ada pengiriman baru.');}
   return value;
  },
  forget(s:RecoveryScope){try{sessionStorage.removeItem(key(s));return true;}catch{return false;}},
  pending(s:RecoveryScope):T|InvalidPending|null {
   try{const raw=sessionStorage.getItem(key(s));if(raw===null)return null;const p:unknown=JSON.parse(raw);if(valid(p,s))return p;
    const request_id=p&&typeof p==='object'&&'request_id'in p&&uuid(p.request_id)?p.request_id:undefined;
    return {invalid:true,message:'Catatan pemulihan tidak dapat diverifikasi. Pengiriman baru ditahan agar tidak menggandakan transaksi.',request_id};
   }catch{return {invalid:true,message:'Catatan pemulihan browser belum dapat dibaca. Pengiriman baru ditahan; data server tidak diubah.'};}
  }
 };
}
