/** Presentation only. URLs, visibility and grants belong to the server registry.
 * Document evidence must come from the existing exact, actor/company-scoped
 * detail query and its returned ID, never from URL hints or guessed UUIDs.
 */
export type PurchaseStage = 'penawaran' | 'pemesanan' | 'penerimaan' | 'tagihan' | 'retur' | 'utang';
export type PurchaseFamily = 'receiving' | 'purchasing' | 'documents';
export type NavigationIdentity = {actor_id: string; company_id: string};
export type DocumentEvidence = NavigationIdentity & {document_id: string; kind: unknown};
const uuid = '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}';
const documentPath = new RegExp('^/dokumen/(' + uuid + ')(?:/(?:ubah|hapus|duplikat))?$');
const sourcePath = new RegExp('^/(?:sumber/(invoice|return|refund)|baru/(invoice|return|refund)/' + uuid + ')$');
const advancePath = new RegExp('^/dp/(?:pesanan/' + uuid + '(?:/baru/(?:advance|allocation))?|dokumen/' + uuid + '(?:/(?:ubah|hapus))?)$');
const moneyPath = new RegExp('^/uangsupplier(?:/baru/(?:advance_refund|batch_payment|direct_goods_advance|direct_goods_allocation)|/dokumen/' + uuid + '(?:/(?:ubah|hapus))?)?$');
const receiptPath = new RegExp('^(?:/|/orders|/new/' + uuid + '|/' + uuid + '(?:/edit)?)$');

export function documentStage(kind: unknown): PurchaseStage | null {
  if (kind === 'invoice') return 'tagihan';
  if (kind === 'return' || kind === 'refund') return 'retur';
  return null;
}

export function purchaseStage(family: PurchaseFamily, pathname: string, identity?: NavigationIdentity, document?: DocumentEvidence): PurchaseStage | null {
  if (family === 'receiving') return receiptPath.test(pathname) ? 'penerimaan' : null;
  if (family === 'documents') return pathname === '/penawaran' ? 'penawaran' : pathname === '/pemesanan' ? 'pemesanan' : null;
  if (family !== 'purchasing') return null;
  if (new RegExp('^/baru/asset_receipt/'+uuid+'$').test(pathname)) return 'penerimaan';
  if (pathname === '/' || pathname === '/tagihan') return 'tagihan';
  if (pathname === '/retur' || pathname === '/refund') return 'retur';
  // Payments belong to the document that owes them; there is no tab of their own.
  if (advancePath.test(pathname)) return 'pemesanan';
  if (moneyPath.test(pathname)) return pathname === '/uangsupplier' ? null : 'tagihan';
  const source = sourcePath.exec(pathname);
  if (source) return documentStage(source[1] || source[2]);
  const target = documentPath.exec(pathname);
  if (!target || !identity || !document || !identity.actor_id || !identity.company_id) return null;
  if (document.document_id !== target[1] || document.actor_id !== identity.actor_id || document.company_id !== identity.company_id) return null;
  return documentStage(document.kind);
}

/** Only a stage the server offered is marked. Without one, the shell shows the
 * breadcrumb and does not invent a link.
 */
export function visiblePurchaseStage(family: PurchaseFamily, pathname: string, allowed: ReadonlySet<PurchaseStage>, identity?: NavigationIdentity, document?: DocumentEvidence): PurchaseStage | null {
  const stage = purchaseStage(family, pathname, identity, document);
  return stage && allowed.has(stage) ? stage : null;
}

/** The bill a return form was opened from, when that page lives outside this workspace. */
export function returnOrigin(pathname:string,search:string):string|undefined{
  if(!new RegExp('^/baru/return/'+uuid+'$').test(pathname))return undefined;
  const from=new URLSearchParams(search).get('from')??'';
  return new RegExp('^(?:/pembelian/tagihan/'+uuid+'|/pembelian-aset/dokumen/'+uuid+'\\?tab=tagihan)$').test(from)?from:undefined;
}

/** Canonical safe parent for direct entry; existing validated return state wins.
 * No browser history guess and no document/source ID inferred from unrelated data.
 */
export function purchaseParent(pathname:string,kind?:unknown):string{
  const base='/pembelian/penyelesaian';
  if(new RegExp('^/baru/asset_receipt/'+uuid+'$').test(pathname))return '/pembelian-aset';
  const list=(value:unknown)=>value==='return'?'/retur':value==='refund'?'/refund':'/tagihan';
  if(['/', '/tagihan','/retur'].includes(pathname))return '/pembelian';
  // Refunds are money received for a return; their list sits below Retur.
  if(pathname==='/refund')return base+'/retur';
  if(pathname==='/uangsupplier')return '/kas-bank/pembayaran-pemasok';
  const document=documentPath.exec(pathname);
  if(document){
    if(/\/(?:ubah|hapus|duplikat)$/.test(pathname))return base+'/dokumen/'+document[1];
    return documentStage(kind)?base+list(kind):'/pembelian';
  }
  const source=sourcePath.exec(pathname);
  // A form sits below its source picker, exactly where its Batal leads.
  if(source)return source[2]?base+'/sumber/'+source[2]:base+list(source[1]);
  if(advancePath.test(pathname)){
    if(pathname.includes('/pesanan/'))return '/pembelian/dokumen/'+pathname.split('/')[3];
    if(/\/(ubah|hapus)$/.test(pathname))return base+pathname.replace(/\/(ubah|hapus)$/,'');
    return '/pembelian?tab=pemesanan';
  }
  if(moneyPath.test(pathname))return base+(/\/(ubah|hapus)$/.test(pathname)?pathname.replace(/\/(ubah|hapus)$/,''):pathname.includes('/baru/')?'/tagihan':'/uangsupplier');
  return '/pembelian';
}
