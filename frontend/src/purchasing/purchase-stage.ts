/** Presentation only. URLs, visibility and grants belong to the server registry.
 * Document evidence must come from the existing exact, actor/company-scoped
 * detail query and its returned ID, never from URL hints or guessed UUIDs.
 */
export type PurchaseStage = 'penawaran' | 'pemesanan' | 'penerimaan' | 'tagihan' | 'retur' | 'pembayaran' | 'utang';
export type PurchaseFamily = 'receiving' | 'purchasing' | 'documents';
export type NavigationIdentity = {actor_id: string; company_id: string};
export type DocumentEvidence = NavigationIdentity & {document_id: string; kind: unknown};
const uuid = '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}';
const documentPath = new RegExp('^/dokumen/(' + uuid + ')(?:/(?:ubah|hapus|duplikat))?$');
const sourcePath = new RegExp('^/(?:sumber/(invoice|return|refund)|baru/(invoice|return|refund)/' + uuid + ')$');
const advancePath = new RegExp('^/dp/(?:pesanan/' + uuid + '(?:/baru/(?:advance|allocation))?|dokumen/' + uuid + '(?:/(?:ubah|hapus))?)$');
const moneyPath = new RegExp('^/uangsupplier(?:/baru/(?:advance_refund|batch_payment)|/dokumen/' + uuid + '(?:/(?:ubah|hapus))?)?$');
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
  if (advancePath.test(pathname) || moneyPath.test(pathname)) return 'pembayaran';
  const source = sourcePath.exec(pathname);
  if (source) return documentStage(source[1] || source[2]);
  const target = documentPath.exec(pathname);
  if (!target || !identity || !document || !identity.actor_id || !identity.company_id) return null;
  if (document.document_id !== target[1] || document.actor_id !== identity.actor_id || document.company_id !== identity.company_id) return null;
  return documentStage(document.kind);
}

/** DP has its own gate (70), separate from supplier-money (71). If the money
 * destination is unavailable, retain the authorized order parent. With no such
 * parent, the shell must show the DP breadcrumb without inventing a link.
 */
export function visiblePurchaseStage(family: PurchaseFamily, pathname: string, allowed: ReadonlySet<PurchaseStage>, identity?: NavigationIdentity, document?: DocumentEvidence): PurchaseStage | null {
  const stage = purchaseStage(family, pathname, identity, document);
  if (stage && allowed.has(stage)) return stage;
  if (family === 'purchasing' && advancePath.test(pathname) && allowed.has('pemesanan')) return 'pemesanan';
  return null;
}

/** Canonical safe parent for direct entry; existing validated return state wins.
 * No browser history guess and no document/source ID inferred from unrelated data.
 */
export function purchaseParent(pathname:string,kind?:unknown):string{
  const base='/pembelian/penyelesaian';
  if(new RegExp('^/baru/asset_receipt/'+uuid+'$').test(pathname))return '/pembelian-aset';
  const list=(value:unknown)=>value==='return'?'/retur':value==='refund'?'/refund':'/tagihan';
  if(['/', '/tagihan','/retur','/refund','/uangsupplier'].includes(pathname))return '/pembelian';
  const document=documentPath.exec(pathname);
  if(document){
    if(/\/(?:ubah|hapus|duplikat)$/.test(pathname))return base+'/dokumen/'+document[1];
    return documentStage(kind)?base+list(kind):'/pembelian';
  }
  const source=sourcePath.exec(pathname);
  if(source)return base+list(source[1]||source[2]);
  if(advancePath.test(pathname)){
    if(pathname.includes('/pesanan/'))return pathname.includes('/baru/')?base+pathname.replace(/\/baru\/(advance|allocation)$/,''):'/pembelian?tab=pemesanan';
    if(/\/(ubah|hapus)$/.test(pathname))return base+pathname.replace(/\/(ubah|hapus)$/,'');
    return '/pembelian?tab=pemesanan';
  }
  if(moneyPath.test(pathname))return base+(/\/(ubah|hapus)$/.test(pathname)?pathname.replace(/\/(ubah|hapus)$/,''):'/uangsupplier');
  return '/pembelian';
}
