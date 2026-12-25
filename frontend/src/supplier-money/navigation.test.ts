import {describe,it,expect} from 'vitest';
import {originHref,returnTarget,sourceReturn,withOrigin} from './navigation';
const id='11111111-1111-4111-8111-111111111111';
describe('payment source return',()=>{
 it('preserves validated native invoice history and pagination',()=>{
  const path='/pembelian-aset/dokumen/'+id+'?bayar_page=2&per_page=10#riwayat-pembayaran';
  expect(returnTarget(path)).toEqual({path,outsideWorkspace:true});
  expect(returnTarget('/pembelian/tagihan/'+id)?.outsideWorkspace).toBe(true);
 });
 it('normalizes receipt route for the existing React basename',()=>{
  expect(returnTarget('/pembelian/penyelesaian/dokumen/'+id+'?pay_page=2&pay_per_page=50#riwayat-pembayaran')).toEqual({path:'/dokumen/'+id+'?pay_page=2&pay_per_page=50#riwayat-pembayaran',outsideWorkspace:false});
 });
 it('rejects external, malformed, duplicate and unsupported return destinations',()=>{
  for(const path of ['https://evil.invalid','//evil.invalid','/logout','/dokumen/no-id','/dokumen/'+id+'?per_page=999','/dokumen/'+id+'?pay_page=0','/dokumen/'+id+'?page=2&page=3','/dokumen/'+id+'?redirect=x','/dokumen/'+id+'#unexpected','/dokumen/'+id+'?q=%0A'])expect(returnTarget(path)).toBeNull();
 });
 it('keeps fallback same origin and never trusts browser history',()=>{
  expect(sourceReturn('//evil.invalid','/pembelian/dokumen/'+id)).toEqual({path:'/pembelian/dokumen/'+id,outsideWorkspace:true});
  expect(sourceReturn({},'bad')).toEqual({path:'/uangsupplier',outsideWorkspace:false});
 });
 it('keeps the DP trail of a bill as origin between money documents only',()=>{
  const bill='/pembelian/tagihan/'+id+'#jejak-dp',doc='/uangsupplier/dokumen/'+id;
  expect(originHref(bill)).toBe(bill);expect(originHref('/dokumen/'+id+'#jejak-dp')).toBe('/pembelian/penyelesaian/dokumen/'+id+'#jejak-dp');
  expect(new URL(withOrigin(doc,bill),'https://x.invalid').searchParams.get('from')).toBe(bill);
  expect(withOrigin('/pembelian/tagihan/'+id,bill)).toBe('/pembelian/tagihan/'+id);
  for(const bad of ['//evil.invalid','https://evil.invalid/','/logout','javascript:alert(1)',null]){expect(originHref(bad)).toBeNull();expect(withOrigin(doc,bad)).toBe(doc);}
 });
});
