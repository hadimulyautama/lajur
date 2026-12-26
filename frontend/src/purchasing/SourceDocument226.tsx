import {uuid} from '../components/exactRecovery';
import type {Schema} from './api';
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
export function SourceDocument226({source}:{source:Identity}){
 const path=sourceDocumentPath(source);
 if(!path)return <span role="status">Dokumen sumber belum dapat dipetakan.</span>;
 return <a href={path}>{source.number}</a>;
}
