// @vitest-environment jsdom
import {it,expect,afterEach} from 'vitest';
import {render,screen,cleanup} from '@testing-library/react';
import {PurchaseEntry} from './PurchaseEntry';
import {entryModel} from './model';
const actor_id='11111111-1111-4111-8111-111111111111',company_id='22222222-2222-4222-8222-222222222222';
afterEach(cleanup);
it('removes the expense shortcut while retaining genuine stock and asset destinations',()=>{
 const config={actor_id,company_id,choices:[{id:'inventory',read:true,href:'/pembelian?tab=penawaran'},{id:'fixed_asset',read:true,href:'/pembelian-aset'},{id:'expense',read:true,href:'/biaya'}]};
 render(<PurchaseEntry config={config}/>);
 expect(screen.getByRole('link',{name:/Barang Persediaan/}).getAttribute('href')).toBe('/pembelian?tab=penawaran');
 expect(screen.getByRole('link',{name:/Aset Tetap/}).getAttribute('href')).toBe('/pembelian-aset');
 expect(screen.queryByRole('link',{name:/Biaya/})).toBeNull();
});
it('removal of expense never removes inventory when assets are disabled',()=>{
 const value=entryModel({actor_id,company_id,choices:[{id:'inventory',read:true,href:'/pembelian?tab=penawaran'},{id:'fixed_asset',read:false,href:'/pembelian-aset'},{id:'expense',read:true,href:'/biaya'}]});
 expect(value.ok).toBe(true);if(value.ok)expect(value.choices.map(x=>x.id)).toEqual(['inventory']);
});
