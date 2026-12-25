import {afterEach,describe,expect,it} from 'vitest';
import {cleanup,render,screen} from '@testing-library/react';
import {SupplierMoneyCashFacts} from './CashFacts';
afterEach(cleanup);
describe('Cash facts delta401 only',()=>{
 it('renders a no-cash allocation without reading a null account',()=>{
  render(<dl><SupplierMoneyCashFacts kind="direct_goods_allocation" cash={null}/></dl>);
  expect(screen.getByText('Perpindahan kas')).toBeTruthy();
  expect(screen.getByText(/Alokasi memakai DP yang sudah dibayar/)).toBeTruthy();
  expect(screen.queryByText(/Rekening pembayaran/)).toBeNull();
 });
 it('shows the actual account for a paid direct advance',()=>{
  render(<dl><SupplierMoneyCashFacts kind="direct_goods_advance" cash={{value:'1110',label:'Kas uji'}}/></dl>);
  expect(screen.getByText('Kas uji · 1110')).toBeTruthy();
  expect(screen.queryByText(/Tidak ada/)).toBeNull();
 });
 it('shows unavailable account information instead of inventing zero or cash',()=>{
  render(<dl><SupplierMoneyCashFacts kind="batch_payment" cash={null}/></dl>);
  expect(screen.getByRole('status').textContent).toBe('Rekening sumber belum tersedia.');
  expect(screen.queryByText(/Tidak ada/)).toBeNull();
 });
});
