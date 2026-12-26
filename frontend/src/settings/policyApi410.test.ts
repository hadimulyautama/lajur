// @vitest-environment jsdom
import {afterEach,beforeEach,describe,expect,it,vi} from 'vitest';
import {readPolicy,savePolicy,rememberPolicy,pendingPolicy,policyStatus,type Policy,type Receipt} from './policyApi';
import type {Session} from '../supplier-money/api';
const s:Session={api_version:'1',actor_id:'11111111-1111-4111-8111-111111111111',company_id:'22222222-2222-4222-8222-222222222222',company_name:'Perusahaan Uji',csrf_token:'x'.repeat(43),today:'2026-12-23',capabilities:{read:true,write:true}};
const policy:Policy={company_id:s.company_id,revision:2,order_required:false,can_edit:true,applies_to:'new_purchases_and_postings'};
const command={company_id:s.company_id,request_id:'33333333-3333-4333-8333-333333333333',kind:'purchase_policy' as const,base_revision:2,order_required:true,reason:'Standarkan persetujuan pembelian'};
const receipt:Receipt={...policy,order_required:true,revision:3,request_id:command.request_id,committed_revision:3,replayed:false};
const response=(v:unknown)=>new Response(JSON.stringify(v),{status:200,headers:{'Content-Type':'application/json'}});
beforeEach(()=>sessionStorage.clear());afterEach(()=>{vi.restoreAllMocks();vi.unstubAllGlobals();});
describe('Purchase policy exact metadata wire410',()=>{
 it('rejects HTTP200 policy from another company instead of selecting a default',async()=>{
  const fetch=vi.fn().mockResolvedValue(response({...policy,company_id:'44444444-4444-4444-8444-444444444444'}));vi.stubGlobal('fetch',fetch);
  await expect(readPolicy(s)).rejects.toThrow('perusahaan ini');expect(fetch.mock.calls[0][1].headers['X-Lajur-Company']).toBe(s.company_id);
 });
 it('sends the existing signed metadata command with scoped CSRF and no financial document',async()=>{
  const fetch=vi.fn().mockResolvedValue(response(receipt));vi.stubGlobal('fetch',fetch);
  const held=rememberPolicy(s,command);await savePolicy(s,held);
  expect(fetch).toHaveBeenCalledTimes(1);const [url,options]=fetch.mock.calls[0];expect(url).toBe('/api/v1/purchasing/supplier-money/commands');
  expect(options.credentials).toBe('same-origin');expect(options.headers['X-CSRF-Token']).toBe(s.csrf_token);expect(JSON.parse(options.body)).toEqual(command);
  expect(Object.keys(JSON.parse(options.body)).sort()).toEqual(['base_revision','company_id','kind','order_required','reason','request_id']);
 });
 it('holds malformed or cross-company recovery without inventing a replacement request',()=>{
  rememberPolicy(s,command);expect(pendingPolicy({...s,company_id:'44444444-4444-4444-8444-444444444444'})).toBeNull();
  const k=sessionStorage.key(0)!;const bad=JSON.parse(sessionStorage.getItem(k)!);bad.command.base_revision=-1;sessionStorage.setItem(k,JSON.stringify(bad));
  expect(pendingPolicy(s)).toMatchObject({invalid:true});expect(sessionStorage.getItem(k)).not.toBeNull();
 });
 it('requires an atomic policy with not_found and a matching receipt for committed status',async()=>{
  const fetch=vi.fn().mockResolvedValueOnce(response({status:'not_found'})).mockResolvedValueOnce(response({status:'committed',receipt:{...receipt,request_id:'55555555-5555-4555-8555-555555555555'}})).mockResolvedValueOnce(response({status:'not_found',policy:{...policy,revision:3}}));vi.stubGlobal('fetch',fetch);
  await expect(policyStatus(s,command.request_id)).rejects.toThrow('Status');await expect(policyStatus(s,command.request_id)).rejects.toThrow('Bukti');
  await expect(policyStatus(s,command.request_id)).resolves.toMatchObject({status:'not_found',policy:{revision:3}});
 });
});
