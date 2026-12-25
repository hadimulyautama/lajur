import {expect,it} from 'vitest';
import {purchaseParent,returnOrigin} from './purchase-stage';
const id='11111111-1111-4111-8111-111111111111',form='/baru/return/'+id;
const from=(path:string)=>returnOrigin(form,'?'+new URLSearchParams({from:path}));
it('a return opened from a bill goes back to exactly that bill',()=>{
 expect(from('/pembelian/tagihan/'+id)).toBe('/pembelian/tagihan/'+id);
 expect(from('/pembelian-aset/dokumen/'+id+'?tab=tagihan')).toBe('/pembelian-aset/dokumen/'+id+'?tab=tagihan');
 for(const bad of ['https://lain.test/pembelian/tagihan/'+id,'//lain.test','/pembelian/tagihan/'+id+'/hapus','javascript:alert(1)',''])expect(from(bad)).toBeUndefined();
 expect(returnOrigin('/baru/refund/'+id,'?from=/pembelian/tagihan/'+id)).toBeUndefined();
});
it('the refund list sits below Retur',()=>expect(purchaseParent('/refund')).toBe('/pembelian/penyelesaian/retur'));
