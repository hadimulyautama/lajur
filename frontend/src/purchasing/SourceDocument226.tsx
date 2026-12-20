import {uuid} from '../components/exactRecovery';
import type {Schema,Kind} from './api';
type Identity=Pick<Schema['PurchaseSource'],'kind'|'document_id'|'number'>;
export function sourceDocumentPath(source:Identity):string|null{
 if(!uuid(source.document_id))return null;
 switch(source.kind){
  case 'receipt':return '/pembelian/penerimaan/'+source.document_id;
  case 'direct_invoice':return '/pembelian/tagihan/'+source.document_id;
  case 'asset_invoice':return '/pembelian-aset/dokumen/'+source.document_id+'?tab=tagihan';
  case 'invoice':case 'return':return '/pembelian/penyelesaian/dokumen/'+source.document_id;
  default:return null;
 }
}
export function SourceDocument226({source,kind}:{source:Identity;kind:Kind}){
 const path=sourceDocumentPath(source);
 if(!path)return <span role="status">Dokumen sumber belum dapat dipetakan.</span>;
 const purchase=kind==='return'&&['invoice','direct_invoice','asset_invoice'].includes(source.kind);
 return <a href={path}>{purchase?'Buka Pembelian sumber: ':'Dokumen sumber: '}{source.number}</a>;
}
