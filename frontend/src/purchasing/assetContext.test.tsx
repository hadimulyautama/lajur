import {afterEach,expect,test} from 'vitest';
import {cleanup,render} from '@testing-library/react';
import {assetStage} from './assetContext';
import {usePurchaseNavigation} from './usePurchaseNavigation';
const id='11111111-1111-4111-8111-111111111111',doc='/pembelian-aset/dokumen/'+id,goods='/pembelian/penyelesaian/dokumen/'+id,path='/uangsupplier/dokumen/'+id;
const paid=(...sources:string[])=>({summary:{document_id:id,kind:'single_payment'},sources:sources.map(source_path=>({source_path}))});
afterEach(()=>{cleanup();document.body.replaceChildren();});
test('the payment names its own source; the origin only fills in until then',()=>{
 expect(assetStage(path,undefined,paid(doc))).toBe('tagihan');
 expect(assetStage(path,doc+'?per_page=50#riwayat-pembayaran')).toBe('tagihan');
 expect(assetStage(path,undefined)).toBeNull();
 expect(assetStage(path,doc,paid(goods))).toBeNull();
 expect(assetStage(path,doc,paid(goods,doc))).toBe('tagihan');
 expect(assetStage(path,'/tagihan',paid(goods,doc))).toBeNull();
 expect(assetStage('/uangsupplier/baru/batch_payment',doc)).toBe('tagihan');
 expect(assetStage('/baru/asset_receipt/'+id,undefined)).toBe('penerimaan');
 expect(assetStage('/tagihan',undefined)).toBeNull();
});
function frame(asset=true){document.body.innerHTML='<main id="main-content"><section data-purchase-shell><ol id="page-breadcrumb"></ol><a id="page-back" href="/pembelian">Kembali</a><nav class="purchase-sections"><a href="/pembelian?tab=penawaran" aria-current="page">Barang Persediaan</a><a href="/pembelian-aset">Aset Tetap</a></nav><nav data-purchase-navigation><a data-purchase-stage="tagihan" href="/x">Tagihan</a></nav>'+(asset?'<nav data-asset-navigation hidden><a data-asset-stage="penerimaan" href="/a">Penerimaan</a><a data-asset-stage="tagihan" href="/b">Tagihan &amp; Pembayaran</a></nav>':'')+'<p data-purchase-context></p></section></main>';}
const shown=()=>[...document.querySelectorAll('nav')].filter(v=>!v.hidden).flatMap(v=>[...v.querySelectorAll('[aria-current="page"]')].map(a=>a.textContent));
function Probe({asset,pathname=path}:{asset:'tagihan'|null;pathname?:string}){usePurchaseNavigation({family:'purchasing',pathname,identity:{actor_id:'a',company_id:'c'},back:doc,asset});return null;}
test('an asset payment keeps the asset tabs, and leaving it restores the goods tabs',()=>{
 frame();const view=render(<Probe asset="tagihan"/>);
 expect(shown()).toEqual(['Aset Tetap','Tagihan & Pembayaran']);
 expect([...document.querySelectorAll('#page-breadcrumb li')].map(v=>v.textContent)).toEqual(['Pembelian','Aset Tetap','Pembayaran pemasok / Detail dokumen']);
 expect(document.querySelector('#page-back')).toHaveAttribute('href',doc);
 view.rerender(<Probe asset={null} pathname="/tagihan"/>);expect(shown()).toEqual(['Barang Persediaan','Tagihan']);
});
test('without asset tabs from the server nothing is invented',()=>{frame(false);render(<Probe asset="tagihan"/>);expect(shown()).toEqual(['Barang Persediaan','Tagihan']);});
