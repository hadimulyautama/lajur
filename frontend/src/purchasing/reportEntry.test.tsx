import {afterEach,expect,test} from 'vitest';
import {cleanup,render} from '@testing-library/react';
import {keepsReport,reportEntry} from './reportEntry';
import {usePurchaseNavigation} from './usePurchaseNavigation';
const o='https://lajur.invalid';
afterEach(()=>{cleanup();document.body.replaceChildren();});
test('only a list opened from Laporan returns there, with its search',()=>{
 expect(reportEntry(o+'/laporan?kategori=Pembelian',o,'/retur')).toEqual({list:'/retur',href:'/laporan?kategori=Pembelian'});
 expect(reportEntry(o+'/laporan',o,'/refund')).toEqual({list:'/refund',href:'/laporan'});
 for(const [from,path] of [[o+'/laporan','/tagihan'],[o+'/laporan/neraca','/retur'],['https://luar.invalid/laporan','/retur'],['','/retur']])expect(reportEntry(from,o,path)).toBeUndefined();
 expect(['/retur','/refund','/dokumen/x','/baru/refund/x'].every(keepsReport)).toBe(true);expect(keepsReport('/tagihan')).toBe(false);
});
function Probe({back}:{back:string}){usePurchaseNavigation({family:'purchasing',pathname:'/retur',identity:{actor_id:'a',company_id:'c'},back});return null;}
test('the return list shows one Kembali to Laporan, and none as an ordinary tab',()=>{
 document.body.innerHTML='<main id="main-content"><section data-purchase-shell><ol id="page-breadcrumb"></ol><a id="page-back" href="/pembelian" hidden>Kembali</a><nav data-purchase-navigation><a data-purchase-stage="retur" href="/x">Retur</a></nav></section></main>';
 const crumbs=()=>[...document.querySelectorAll('#page-breadcrumb li')].map(v=>v.textContent),link=()=>document.querySelector<HTMLAnchorElement>('#page-back')!;
 const view=render(<Probe back="/laporan?kategori=Pembelian"/>);expect(link().hidden).toBe(false);expect(link()).toHaveAttribute('href','/laporan?kategori=Pembelian');expect(crumbs()).toEqual(['Laporan','Retur']);
 view.rerender(<Probe back="/pembelian"/>);expect(link().hidden).toBe(true);expect(crumbs()).toEqual(['Retur']);
});
