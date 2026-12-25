import {beforeEach,afterEach,describe,it,expect,vi} from 'vitest';
import {remember,pending,type Session,type WriteCommand} from './api';
const id=(n:number)=>n.toString(16).padStart(8,'0')+'-1111-4111-8111-111111111111';
const session:Session={api_version:'1',actor_id:id(1),company_id:id(2),company_name:'Uji frontend sintetis',csrf_token:'c'.repeat(43),today:'2026-12-23',capabilities:{read:true,write:true}};
const common={company_id:session.company_id,request_id:id(3),event_id:id(4),document_id:id(5),revision:0 as const,action:'create' as const,reason:'',fingerprint:'a'.repeat(64)};
const advance:WriteCommand={...common,kind:'direct_goods_advance',input:{supplier_id:id(20),date:session.today,amount_minor:'200',cash_account:'1110',reference:'Uang muka sintetis',default_revision:1}};
const allocation:WriteCommand={...common,kind:'direct_goods_allocation',input:{advance:{document_id:id(21),version_id:id(22),revision:1},invoice:{scope:'direct_goods',document_id:id(23),version_id:id(23),revision:1},date:session.today,amount_minor:'200',reference:'Alokasi sintetis'}};
const display=(c:WriteCommand)=>({label:'Pemasok sintetis',date:c.input!.date,amount_minor:c.input!.amount_minor,reference:c.input!.reference});
const key='lajur-supplier-money-pending:'+session.actor_id+':'+session.company_id;
beforeEach(()=>sessionStorage.clear());afterEach(()=>vi.restoreAllMocks());
describe('New direct Goods recovery401 only',()=>{
 it.each([advance,allocation])('keeps exact $kind body and source versions on reload, without network',command=>{
  const fetch=vi.spyOn(globalThis,'fetch');
  const saved=remember(session,command,display(command));
  expect(pending(session)).toEqual(saved);
  expect(JSON.parse(sessionStorage.getItem(key)!)).toEqual(saved);
  expect(saved.command).toEqual(command);
  expect(fetch).not.toHaveBeenCalled();
 });
 it.each([
  {...advance,input:{...advance.input,advance_account:'akun-manual'}},
  {...allocation,input:{...allocation.input,cash_account:'1110'}},
  {...allocation,input:{...allocation.input,invoice:{scope:'goods_order',document_id:id(23),version_id:id(23),revision:1}}},
  {...allocation,input:{...allocation.input,advance:{document_id:id(21),version_id:common.event_id,revision:1}}},
 ])('holds incompatible source/body without deleting the pending record or sending',command=>{
  const fetch=vi.spyOn(globalThis,'fetch');
  const value={version:1,actor_id:session.actor_id,company_id:session.company_id,request_id:command.request_id,event_id:command.event_id,document_id:command.document_id,command,display:{label:'Pemasok sintetis',date:command.input.date,amount_minor:command.input.amount_minor,reference:command.input.reference}};
  const raw=JSON.stringify(value);sessionStorage.setItem(key,raw);
  expect(pending(session)).toMatchObject({invalid:true});
  expect(sessionStorage.getItem(key)).toBe(raw);
  expect(fetch).not.toHaveBeenCalled();
 });
});
