"""Exact private budget assertions over existing DP graphs; no new money writer."""
from pathlib import Path
import json,subprocess,hashlib
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';m=json.loads((Q/'FIXTURE74-SOURCE73-integrated2.json').read_text());assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74'
o=Q/'DP74-BUDGET-SOURCES.json';assert not o.exists(),'Reuse captured exact predecessor; never overwrite evidence'
d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
query="""BEGIN READ ONLY;SELECT jsonb_agg(jsonb_build_object('signature',p.oid::regprocedure::text,'old',p.prosrc,'old_sha256',encode(sha256(convert_to(p.prosrc,'UTF8')),'hex'),'owner',pg_get_userbyid(p.proowner),'language',l.lanname,'result',pg_get_function_result(p.oid),'semantic_attributes',(to_jsonb(p)-ARRAY['oid','pronamespace','proowner','prolang','prorettype','proargtypes','proallargtypes','proacl','prosrc'])||jsonb_build_object('proacl',ARRAY(SELECT a::text FROM unnest(coalesce(p.proacl,acldefault('f',p.proowner)))a ORDER BY a::text)))ORDER BY p.proname)FROM pg_proc p JOIN pg_language l ON l.oid=p.prolang WHERE p.pronamespace='lajur'::regnamespace AND p.proname IN('_dana_penjualan49','_sumber_refund71');ROLLBACK;"""
x=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input=query,text=True,capture_output=True,check=True,timeout=20);rows=json.loads(x.stdout);assert len(rows)==2
for r in rows:
 assert r['owner']=='lajur_pilot_owner'and r['language']=='plpgsql'and r['result']=='jsonb'
 if r['signature'].startswith('lajur._dana_penjualan49('):
  anchor="   IF dp_part.total_minor-used_g-refund_g<0 OR dp_part.ppn_minor-used_v-refund_v<0 OR dp_part.neto_minor-used_n-refund_n<0 OR cover_g>dp_part.total_minor THEN"
  replacement="   -- Reconcile the existing attribution/coverage graph; no parallel tax ledger.\n   -- cover_v is full source coverage, never remaining coverage plus used VAT.\n   -- Uncovered taxable refunds remain held by _rencana_refund49.\n   PERFORM lajur._anggaran_pajak_dp74(dp_part.total_minor,used_g,refund_g,dp_part.ppn_minor,cover_v,0,0);\n"+anchor
 else:
  anchor=" remaining:=dp.jumlah-used-refunded.jumlah;"
  replacement=" -- Supplier DP65/70 has no separately posted DP VAT; invoice VAT is distinct.\n -- Current canonical allocation/refund facts share the existing source lock.\n PERFORM lajur._anggaran_pajak_dp74(dp.jumlah,used,refunded.jumlah,0,0,0,0);\n"+anchor
 assert r['old'].count(anchor)==1,r['signature'];r['new']=r['old'].replace(anchor,replacement)
 assert r['new'].count('_anggaran_pajak_dp74(')==1
s=(W/'backend/migrations/0074_sales_return_entry.sql').read_text();a,_,b=s.split('$payload_return74$')
a='-- Exact source checks over existing supplier/Sales DP graphs. No new claims, ledger, locks or journal writes.\n'+a[a.index('SET LOCAL ROLE'):]
p=W/'backend/migrations/0074_dp_budget_bridge.sql';assert not p.exists();p.write_text(a+'$payload_return74$'+json.dumps(rows,ensure_ascii=False)+'$payload_return74$'+b)
o.write_text(json.dumps(dict(status='EXACT73_READ_ONLY_CAPTURE_AND_SOURCE_TRANSFORM_ONLY',operation=m['operation'],fragments={p.name:hashlib.sha256(p.read_bytes()).hexdigest()},functions=rows,not_applied=True,full_ci=False,beta_touched=False),indent=2)+'\n')
print(json.dumps(dict(status='SOURCE_ONLY_DP_BUDGET_BRIDGE',functions=[r['signature']for r in rows],source_sha256=hashlib.sha256(p.read_bytes()).hexdigest())))
