import {describe,it,expect} from 'vitest';
import {rupiah as shared} from './money';
import {rupiah as receiving} from '../receiving/api';
import {rupiah as purchasing} from '../purchasing/api';

describe('one minor formatter across transaction adapters',()=>{
 it.each([
  [null,'Belum dinilai'],['0','Rp0,00'],['1','Rp0,01'],['125','Rp1,25'],
  ['123456789','Rp1.234.567,89'],['100000000000000','Rp1.000.000.000.000,00'],
  ['-125','−Rp1,25'],['-1','−Rp0,01']
 ])('formats %s identically without floating point',(input,expected)=>{
  expect(shared(input)).toBe(expected);expect(receiving(input)).toBe(expected);expect(purchasing(input)).toBe(expected);
 });
});
