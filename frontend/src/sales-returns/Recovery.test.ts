import {beforeEach,describe,expect,it,vi} from 'vitest';
import {acknowledge,checkedBody,pending,remember,type ApplyCommand,type Session} from './api';
const id=(n:number)=>'00000000-0000-4000-8000-'+n.toString(16).padStart(12,'0');
const session={actor_id:id(1),company_id:id(2)}as Session;
const command=():ApplyCommand=>({company_id:id(2),request_id:id(3),document_id:id(4),revision:0,action:'create',source:{kind:'unbilled_delivery',document_id:id(5),version_id:id(6),revision:1},reason:'Barang kembali',fingerprint:'a'.repeat(64),input:{returned_on:'2026-12-10',items:[{source_id:id(7),quantity:'4',destination_warehouse_id:id(8)}],fiscal_evidence:null}});
const ack=()=>({request_id:id(3),document_id:id(4),event_id:id(9),revision:1,number:'RT-2026-001'});
beforeEach(()=>{sessionStorage.clear();vi.restoreAllMocks();});
describe('exact shipment-return recovery with server assigned event',()=>{
 it('keeps the exact submitted body; checking pending never retries a write',()=>{
  const fetch=vi.spyOn(globalThis,'fetch');const c=command(),saved=remember(session,c);
  expect(saved.body).toBe(JSON.stringify(c));expect(pending(session)).toEqual(saved);expect(saved).not.toHaveProperty('event_id');expect(fetch).not.toHaveBeenCalled();
 });
 it('rejects a moved tenant/actor record instead of binding it to a new context',()=>{
  const saved=remember(session,command());const other={...session,company_id:id(10)};
  sessionStorage.setItem('lajur-sales-return-pending:v1:'+other.actor_id+':'+other.company_id,JSON.stringify(saved));
  expect(pending(other)).toMatchObject({invalid:true});expect(pending(session)).toEqual(saved);
 });
 it('does not clear an unmatched or incomplete server receipt',()=>{
  const value=remember(session,command());
  for(const bad of [{...ack(),request_id:id(10)},{...ack(),document_id:id(10)},{...ack(),revision:2},{...ack(),number:''}]){
   expect(()=>acknowledge(session,value,bad)).toThrow();expect(pending(session)).toEqual(value);
  }
 });
 it('only an exact acknowledged request clears recovery',()=>{
  const value=remember(session,command());expect(acknowledge(session,value,ack())).toEqual(ack());expect(pending(session)).toBeNull();
 });
 it('holds corrupted or money-bearing payloads',()=>{
  const c=command();expect(checkedBody(c,session.company_id)).toBe(true);
  expect(checkedBody({...c,total_minor:'1'},session.company_id)).toBe(false);
  expect(checkedBody({...c,input:{...c.input,items:[{...c.input.items[0],quantity:'0'}]}},session.company_id)).toBe(false);
  expect(checkedBody({...c,input:{...c.input,returned_on:'2026-02-30'}},session.company_id)).toBe(false);
  expect(checkedBody({...c,input:{...c.input,items:[{...c.input.items[0],quantity:'1,5'}]}},session.company_id)).toBe(false);
 });
 it('preserves a confirmed save if browser cleanup fails',()=>{
  const value=remember(session,command());vi.spyOn(Storage.prototype,'removeItem').mockImplementation(()=>{throw new Error('unavailable');});
  expect(()=>acknowledge(session,value,ack())).toThrow('Simpan telah terkonfirmasi');expect(pending(session)).toEqual(value);
 });
 it('counts source reason characters consistently with the Unicode server boundary',()=>{
  expect(checkedBody({...command(),reason:'🌾'.repeat(1000)},session.company_id)).toBe(true);
  expect(checkedBody({...command(),reason:'🌾'.repeat(1001)},session.company_id)).toBe(false);
 });
 it('does not send if durable browser recovery cannot be prepared',()=>{
  const fetch=vi.spyOn(globalThis,'fetch');vi.spyOn(Storage.prototype,'setItem').mockImplementation(()=>{throw new Error('quota');});
  expect(()=>remember(session,command())).toThrow(/tidak ada pengiriman baru/i);expect(fetch).not.toHaveBeenCalled();
 });
});
