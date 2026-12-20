import {describe,it,expect} from 'vitest';
import {entryModel} from './model';
const actor_id='11111111-1111-4111-8111-111111111111',company_id='22222222-2222-4222-8222-222222222222';
const config=(href:string)=>({actor_id,company_id,choices:[{id:'inventory',read:true,href}]});
describe('New actual route target delta',()=>{
 it('accepts only the existing stock route targets and preserves the old preview target',()=>{
  for(const href of ['/pembelian','/pembelian?tab=penawaran','/pembelian/penyelesaian/tagihan','/pembelian/tagihan']){
   const model=entryModel(config(href));expect(model.ok).toBe(true);
   if(model.ok)expect(model.choices[0].href).toBe(href);
  }
 });
 it('rejects smuggled or mismatched targets on the changed validation branch',()=>{
  for(const href of ['/pembelian?tab=penawaran&next=https://other.invalid','//other.invalid/pembelian','/pembelian?tab=pesanan','/pembelian#asset'])expect(entryModel(config(href)).ok).toBe(false);
  expect(entryModel({...config('/pembelian'),choices:[{id:'fixed_asset',read:true,href:'/pembelian?tab=penawaran'}]}).ok).toBe(false);
 });
});
