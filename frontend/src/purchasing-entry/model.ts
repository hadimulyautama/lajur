/** Presentation contract only. The existing server owns company, grants and routes. */
export type Category = 'inventory' | 'fixed_asset' | 'expense';
export type EntryChoice = {id:Category;label:string;description:string;href:string;note:string;icon:'box'|'building'|'receipt'};
export type EntryModel = {ok:true;actor:string;company:string;choices:readonly EntryChoice[]} | {ok:false};
const definitions:Record<Category,Omit<EntryChoice,'id'>> = {
 inventory:{label:'Barang Persediaan',description:'Pembelian barang yang masuk persediaan.',href:'/pembelian',note:'Dokumen pembelian yang tersedia',icon:'box'},
 fixed_asset:{label:'Aset Tetap',description:'Pembelian peralatan, kendaraan atau aset lainnya.',href:'/pembelian-aset',note:'Alur aset yang sudah tersedia',icon:'building'},
 expense:{label:'Biaya / Jasa',description:'Pengeluaran yang dicatat melalui halaman Biaya.',href:'/biaya',note:'Terpisah dari tagihan pembelian',icon:'receipt'}
};
export const order:readonly Category[]=['inventory','fixed_asset','expense'];
const inventoryTargets=new Set(['/pembelian','/pembelian?tab=penawaran','/pembelian/penyelesaian/tagihan','/pembelian/tagihan']);
const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const record=(x:unknown):x is Record<string,unknown>=>!!x&&typeof x==='object'&&!Array.isArray(x);
/** No fallback grants, URL hints, persistence or requests. Reject unknown/duplicate destinations. */
export function entryModel(raw:unknown):EntryModel {
 if(!record(raw)||typeof raw.actor_id!=='string'||!uuid.test(raw.actor_id)||typeof raw.company_id!=='string'||!uuid.test(raw.company_id)||!Array.isArray(raw.choices)||raw.choices.length>3)return{ok:false};
 const choices=new Map<Category,EntryChoice>();
 for(const item of raw.choices){
  if(!record(item)||typeof item.id!=='string'||!order.includes(item.id as Category)||typeof item.read!=='boolean')return{ok:false};
  const id=item.id as Category,definition=definitions[id];
  if(choices.has(id)||typeof item.href!=='string'||(id==='inventory'?!inventoryTargets.has(item.href):item.href!==definition.href))return{ok:false};
  choices.set(id,{id,...definition,href:item.href});
  if(!item.read)choices.delete(id);
 }
 // Detect duplicate denied choices too; a later entry cannot replace the prior grant.
 if(new Set(raw.choices.map(x=>(x as Record<string,unknown>).id)).size!==raw.choices.length)return{ok:false};
 return{ok:true,actor:raw.actor_id,company:raw.company_id,choices:order.flatMap(id=>choices.has(id)?[choices.get(id)!]:[]).filter(choice=>choice.id!=='expense')};
}
