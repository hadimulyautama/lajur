import {describe,it,expect} from 'vitest';
import {returnTarget,sourceReturn} from './navigation';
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
});
