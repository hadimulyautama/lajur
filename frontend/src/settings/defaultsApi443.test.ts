import {afterEach,it,expect,vi} from 'vitest';
import {checkedDefaults,saveDefaults,type Pending} from './defaultsApi';
import type {Session} from '../supplier-money/api';
const s:Session={api_version:'1',actor_id:'11111111-1111-4111-8111-111111111111',company_id:'22222222-2222-4222-8222-222222222222',company_name:'Demo',csrf_token:'x'.repeat(43),today:'2026-12-24',capabilities:{read:true,write:true}};
const key='33333333-3333-4333-8333-333333333333';
const p:Pending={version:1,actor_id:s.actor_id,company_id:s.company_id,request_id:key,command:{company_id:s.company_id,request_id:key,kind:'purchase_defaults',base_revision:0,advance_account:'1410',payable_account:'2100',reason:'Pemetaan contoh'}};
afterEach(()=>vi.unstubAllGlobals());
it('HTTP200 wrong-company mapping never becomes a valid default',()=>{expect(()=>checkedDefaults({purchase_defaults:{company_id:'44444444-4444-4444-8444-444444444444',revision:1,advance_account:{value:'1410',label:'DP'},payable_account:{value:'2100',label:'AP'}},purchase_defaults_issue:null},s)).toThrow(/perusahaan/);});
it('administrative save requires its own request and exact next revision',async()=>{
 vi.stubGlobal('fetch',vi.fn().mockResolvedValueOnce(new Response(JSON.stringify({company_id:s.company_id,request_id:'44444444-4444-4444-8444-444444444444',revision:1}),{status:200})).mockResolvedValueOnce(new Response(JSON.stringify({company_id:s.company_id,request_id:key,revision:2}),{status:200})).mockResolvedValueOnce(new Response(JSON.stringify({company_id:s.company_id,request_id:key,revision:1}),{status:200})));
 await expect(saveDefaults(s,p)).rejects.toThrow(/Bukti/);await expect(saveDefaults(s,p)).rejects.toThrow(/Bukti/);await expect(saveDefaults(s,p)).resolves.toMatchObject({revision:1});
});
