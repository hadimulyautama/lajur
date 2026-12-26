import {beforeEach,expect,it} from 'vitest';
import {rememberListOrigin} from './listOrigin';
const key='lajur.navigation.v1:a:c';
const link=(href:string)=>Object.assign(document.createElement('a'),{href});
beforeEach(()=>{sessionStorage.clear();document.body.innerHTML='<main data-actor="a" data-company="c"></main>';history.replaceState(null,'','/pembelian?tab=penawaran&status=dipesan&per_page=50');});
it('records the filtered list for the opened page and keeps other records',()=>{
 sessionStorage.setItem(key,JSON.stringify({at:1,restore:{path:'/x'},links:{'/lain':{url:'/lain?q=1',at:2}}}));
 rememberListOrigin(link('/pembelian/baru?jenis=penawaran'));
 const saved=JSON.parse(sessionStorage.getItem(key)!);
 expect(saved.links['/pembelian/baru'].url).toBe('/pembelian?tab=penawaran&status=dipesan&per_page=50');
 expect(saved.links['/lain'].url).toBe('/lain?q=1');expect(saved.restore).toBeNull();
});
it('ignores other sites, the list itself, and a page without a company',()=>{
 rememberListOrigin(link('https://evil.invalid/pembelian/baru'));rememberListOrigin(link('/pembelian?tab=pemesanan'));
 document.body.innerHTML='<main></main>';rememberListOrigin(link('/pembelian/baru'));expect(sessionStorage.getItem(key)).toBeNull();
});
