"""Real PG18 private planner oracle, entirely in a rolled-back transaction.
No source stock or journal event and no app/private privilege change.
"""
import json,hashlib
from native_setup import ROOT,call
from native_client import literal
F=ROOT/'docs/qa/paket-pemasok-lot71';m=json.loads((F/'NATIVE-FIXTURE-SETUP.json').read_text());parts=[ROOT/'backend/migrations'/x for x in['0072_physical_lots_core.sql','0072_physical_lots_plan.sql']];raw='\n'.join(p.read_text()for p in parts);sha=hashlib.sha256(raw.encode()).hexdigest();out=F/('LOT72-PLAN-ROLLBACK-'+sha[:12]+'.json');assert not out.exists()
assert m['container']=='186805c9d82a'and m['module'][1]=='e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6'
probe="SELECT jsonb_build_object('module',lajur.registri_uang_pemasok71(),'tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'),'journals',(SELECT count(*)FROM lajur.jurnal),'stock',(SELECT md5(coalesce(jsonb_agg(to_jsonb(s)ORDER BY to_jsonb(s)::text),'[]')::text)FROM lajur.peristiwa_stok s));"
def pg(s):
 r=call(m['database'],s)
 if r.returncode:raise RuntimeError(r.stderr[-3500:])
 return r
before=json.loads(pg(probe).stdout);assert before['tables']==205 and before['journals']==72
state={'status':'INTENT_PRIVATE_PLAN_ROLLBACK','source_sha256':sha,'source_paths':[str(p.relative_to(ROOT))for p in parts],'database':m['database'],'before':before,'financial_writes':False,'beta_changes':False}
def save():out.write_text(json.dumps(state,indent=2)+'\n')
save()
def uid(n):return f'{n:08x}-1111-4111-8111-111111111111'
p,g,A,B,O,S=map(uid,[10,11,20,21,30,31])
def js(x):return literal(json.dumps(x))+'::jsonb'
def material(q):return {'ordinal':1,'product_id':p,'warehouse_id':g,'unit':'kg','quantity':str(q),'quantity_base':str(q),'book_value_minor':'1200000'}
def req(q,alloc):return {'product_id':p,'unit':'kg','quantity':str(q),'lots':[{'lot_id':i,'revision':1,'quantity_base':str(t)}for i,t in alloc]}
basis=[dict(lot_id=A,revision=1,product_id=p,warehouse_id=g,label='Gabah A',available_quantity_base='5',operational_cost_minor='3000000'),dict(lot_id=B,revision=1,product_id=p,warehouse_id=g,label='Gabah B',available_quantity_base='5',operational_cost_minor='3250000')]
def plan(rows,requests,base=basis):return 'lajur._rencana_bahan_lot72('+','.join(map(js,[rows,requests,base]))+')'
tests=[]
def check(name,expr):tests.append((name,"IF NOT coalesce(("+expr+"),false)THEN RAISE EXCEPTION "+literal(name)+";END IF;"))
def reject(name,expr,sqlstate):tests.append((name,"BEGIN PERFORM "+expr+";RAISE EXCEPTION "+literal('UNEXPECTED_ACCEPT_'+name)+";EXCEPTION WHEN SQLSTATE '"+sqlstate+"'THEN NULL;END;"))
x=plan([material(2)],[req(2,[(B,2)])]);check('B_actual_operational_13000',x+"->>'material_operational_cost_minor'='1300000'");check('B_residual_3kg_19500',x+"->'remaining'->"+literal(B)+"->>'available_quantity_base'='3'AND "+x+"->'remaining'->"+literal(B)+"->>'operational_cost_minor'='1950000'")
check('A_or_B_mixed',plan([material(2)],[req(2,[(A,1),(B,1)])])+"->>'material_operational_cost_minor'='1250000'")
rows=[material(2),material(3)|{'ordinal':2}];requests=[req(2,[(B,2)]),req(3,[(B,3)])];x=plan(rows,requests);check('same_lot_two_rows_residual_final',x+"->>'material_operational_cost_minor'='3250000'AND "+x+"->'remaining'->"+literal(B)+"->>'available_quantity_base'='0'AND "+x+"->'remaining'->"+literal(B)+"->>'operational_cost_minor'='0'")
reject('cannot_overdraw_across_rows',plan([material(3),material(3)|{'ordinal':2}],[req(3,[(B,3)]),req(3,[(B,3)])]),'P0003')
reject('duplicate_lot_same_row',plan([material(2)],[req(2,[(A,1),(A,1)])]),'22023')
bad=req(2,[(A,2)]);bad['lots'][0]['revision']=2;reject('stale_revision',plan([material(2)],[bad]),'P0003')
reject('wrong_warehouse',plan([material(2)|{'warehouse_id':uid(99)}],[req(2,[(A,2)])]),'P0003')
reject('underallocated',plan([material(2)],[req(2,[(A,1)])]),'22023')
reject('precision_seven',plan([material(2)],[req(2,[(A,'2.0000001')])]),'22023')
check('optional_zero',plan([material(0)],[req(0,[])])+"->>'material_operational_cost_minor'='0'")
check('unknown_stays_null',plan([material(2)],[req(2,[(A,2)])],[basis[0]|{'operational_cost_minor':None}])+"->'material_operational_cost_minor'='null'::jsonb")
check('real_zero_is_zero',plan([material(2)],[req(2,[(A,2)])],[basis[0]|{'operational_cost_minor':'0'}])+"->>'material_operational_cost_minor'='0'")
check('rounding_carry_final',"lajur._biaya_bagian_lot72(7,2,2)=1 AND lajur._biaya_bagian_lot72(5,1,1)=0 AND lajur._biaya_bagian_lot72(4,1,4)=1")
outputs=[{'product_id':O,'role':'main','quantity_base':'1','book_value_minor':'1200000'}]
def output(outs,mat='1300000',proc='5000',allocation=None):return 'lajur._rencana_hasil_lot72('+js(outs)+','+mat+'::bigint,'+proc+'::bigint,'+('NULL::jsonb'if allocation is None else js(allocation))+')'
check('single_output_separate_book_and_operational',output(outputs)+"->'outputs'->0->>'operational_cost_minor'='1305000'AND "+output(outputs)+"->'outputs'->0->>'book_value_minor'='1200000'")
multi=outputs+[{'product_id':S,'role':'byproduct','quantity_base':'0.1','book_value_minor':'100000'}]
check('multi_output_no_assumed_operational_allocation',output(multi)+"->>'output_cost_known'='false'AND "+output(multi)+"->'outputs'->0->'operational_cost_minor'='null'::jsonb")
a={'basis':'Nilai operasional disetujui di fixture','side_values':[{'product_id':S,'amount_minor':'50000'}]};check('explicit_side_allocation_separate_from_book',output(multi,allocation=a)+"->'outputs'->0->>'operational_cost_minor'='1255000'AND "+output(multi,allocation=a)+"->'outputs'->1->>'operational_cost_minor'='50000'")
reject('unknown_cannot_claim_side_cost',output(multi,mat='NULL',allocation=a),'22023');reject('side_over_total',output(multi,allocation=a|{'side_values':[{'product_id':S,'amount_minor':'1305001'}]}),'22023')
proof="SELECT jsonb_build_object('private_helpers_denied',NOT has_function_privilege('lajur_pilot_a','lajur._rencana_bahan_lot72(jsonb,jsonb,jsonb)','EXECUTE'),'new_tables',(SELECT count(*)FROM pg_tables WHERE schemaname='lajur'AND tablename IN('kebijakan_lot72','peristiwa_lot72','lot_fisik72','baris_lot72')));"
try:
 sql='BEGIN;\n'+raw+'\nDO $oracle$BEGIN\n'+'\n'.join(v for _,v in tests)+'\nEND $oracle$;\n'+proof+'\nROLLBACK;'
 r=pg(sql);proofs=[json.loads(x)for x in r.stdout.splitlines()if x.startswith('{')];assert proofs==[{'private_helpers_denied':True,'new_tables':4}]
 after=json.loads(pg(probe).stdout);assert before==after
 state.update(status='PASS_PRIVATE_LOT_PLANNER_ROLLED_BACK',cases=[n for n,_ in tests],case_count=len(tests),proof=proofs[0],after=after,limits=['No activation','No posting or source adapter proof','No browser/hosted claim']);save();print(json.dumps({'status':state['status'],'cases':len(tests),'source':sha}))
except Exception as e:
 state.update(status='FAIL_ROLLED_BACK_CHECK_RECEIPT',error=str(e));save();print(json.dumps(state));raise
