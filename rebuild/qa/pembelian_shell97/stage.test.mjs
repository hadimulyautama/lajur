import test from 'node:test';
import assert from 'node:assert/strict';
import {purchaseStage,documentStage,visiblePurchaseStage,purchaseParent} from '../../../frontend/src/purchasing/purchase-stage.ts';
const id='00000000-0000-0000-0000-000000000003',other='00000000-0000-0000-0000-000000000004';
const identity={actor_id:'actor-A',company_id:'company-A'};
const proof=(kind,extra={})=>({...identity,document_id:id,kind,...extra});
test('receiving retains its parent through list, source, detail and edit',()=>{
 for(const path of ['/','/orders','/new/'+id,'/'+id,'/'+id+'/edit'])assert.equal(purchaseStage('receiving',path),'penerimaan',path);
});
test('invoice and return/refund retain separate source routes and parent labels',()=>{
 assert.equal(purchaseStage('purchasing','/tagihan'),'tagihan');
 for(const path of ['/retur','/refund'])assert.equal(purchaseStage('purchasing',path),'retur');
 for(const [kind,stage]of [['invoice','tagihan'],['return','retur'],['refund','retur']]){
  assert.equal(purchaseStage('purchasing','/sumber/'+kind),stage);
  assert.equal(purchaseStage('purchasing','/baru/'+kind+'/'+id),stage);
 }
});
test('direct documents and modes require exact detail evidence',()=>{
 for(const mode of ['', '/ubah','/hapus','/duplikat']){
  const path='/dokumen/'+id+mode;
  assert.equal(purchaseStage('purchasing',path,identity,proof('invoice')),'tagihan');
  assert.equal(purchaseStage('purchasing',path,identity,proof('return')),'retur');
  assert.equal(purchaseStage('purchasing',path),null);
 }
});
test('advance and money subflows identify their logical parent',()=>{
 for(const path of ['/dp/pesanan/'+id,'/dp/pesanan/'+id+'/baru/advance','/dp/pesanan/'+id+'/baru/allocation','/dp/dokumen/'+id,'/dp/dokumen/'+id+'/ubah','/uangsupplier','/uangsupplier/baru/batch_payment','/uangsupplier/baru/advance_refund','/uangsupplier/dokumen/'+id+'/ubah'])assert.equal(purchaseStage('purchasing',path),'pembayaran',path);
});
test('invalid routes, IDs, modes and external URLs do not fabricate a stage',()=>{
 for(const path of ['/dokumen/bad','/sumber/bad','/baru/invoice/bad','/uangsupplier/baru/single_payment','https://other.invalid/tagihan','//other.invalid/tagihan','/dokumen/'+id+'/unknown'])assert.equal(purchaseStage('purchasing',path,identity,proof('invoice')),null,path);
 assert.equal(purchaseStage('receiving','/unknown'),null);
});
test('unknown kinds do not classify history; known collection routes remain authoritative',()=>{
 for(const kind of [null,undefined,'delete','retur',{},42])assert.equal(documentStage(kind),null);
 assert.equal(purchaseStage('purchasing','/retur',identity,proof('invoice')),'retur');
 assert.equal(purchaseStage('purchasing','/tagihan',identity,proof('return')),'tagihan');
});
test('DP without supplier-money uses only a legitimate order parent or a nonlinked breadcrumb',()=>{
 const path='/dp/pesanan/'+id;
 assert.equal(visiblePurchaseStage('purchasing',path,new Set(['tagihan','pemesanan'])),'pemesanan');
 assert.equal(visiblePurchaseStage('purchasing',path,new Set(['tagihan'])),null);
 assert.equal(visiblePurchaseStage('purchasing',path,new Set(['tagihan','pembayaran'])),'pembayaran');
 assert.equal(visiblePurchaseStage('purchasing','/uangsupplier',new Set(['tagihan','pemesanan'])),null);
});
test('old document, actor or company evidence cannot label the current detail',()=>{
 const path='/dokumen/'+id;
 for(const p of [proof('invoice',{document_id:other}),proof('invoice',{company_id:'company-B'}),proof('invoice',{actor_id:'actor-B'}),proof('invoice',{kind:'unknown'})])assert.equal(purchaseStage('purchasing',path,identity,p),null);
 assert.equal(purchaseStage('purchasing',path,undefined,proof('invoice')),null);
 assert.equal(purchaseStage('purchasing',path,{actor_id:'',company_id:''},proof('invoice')),null);
});
test('direct source/new links keep the correct invoice, return or refund parent without location state',()=>{
 const base='/pembelian/penyelesaian';
 for(const [kind,list]of [['invoice','/tagihan'],['return','/retur'],['refund','/refund']]){
  for(const path of ['/sumber/'+kind,'/baru/'+kind+'/'+id])assert.equal(purchaseParent(path),base+list);
  assert.equal(purchaseParent('/dokumen/'+id,kind),base+list);
 }
 assert.equal(purchaseParent('/dokumen/'+id),'/pembelian');
 for(const mode of ['ubah','hapus','duplikat'])assert.equal(purchaseParent('/dokumen/'+id+'/'+mode),base+'/dokumen/'+id);
});
test('DP and money direct forms keep their own parents and list roots do not loop',()=>{
 const base='/pembelian/penyelesaian';
 for(const path of ['/','/tagihan','/retur','/refund','/uangsupplier'])assert.equal(purchaseParent(path),'/pembelian');
 for(const kind of ['advance','allocation'])assert.equal(purchaseParent('/dp/pesanan/'+id+'/baru/'+kind),base+'/dp/pesanan/'+id);
 assert.equal(purchaseParent('/dp/dokumen/'+id),'/pembelian?tab=pemesanan');
 for(const mode of ['ubah','hapus']){
  assert.equal(purchaseParent('/dp/dokumen/'+id+'/'+mode),base+'/dp/dokumen/'+id);
  assert.equal(purchaseParent('/uangsupplier/dokumen/'+id+'/'+mode),base+'/uangsupplier/dokumen/'+id);
 }
 assert.equal(purchaseParent('//external.invalid/dokumen/'+id),'/pembelian');
});
