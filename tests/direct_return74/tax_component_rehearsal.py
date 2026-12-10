"""Pure SQL component/oracle QA, not integration of any DP writer."""
from pathlib import Path
import json,subprocess,hashlib
W=Path(__file__).resolve().parents[2];Q=W/'docs/qa/direct_return74';o=Q/'TAX74-COMPONENT-REHEARSAL.json';assert not o.exists()
m=json.loads((Q/'FIXTURE74-SOURCE73-source1.json').read_text());assert m['status']=='PASS_FRESH_SYNTHETIC73_READY_FOR74'
p=W/'backend/migrations/0074_tax_components.sql';d=['/usr/local/bin/docker','--context','desktop-linux'];meta=json.loads(subprocess.check_output(d+['inspect',m['container']]))[0];assert meta['Config']['Labels']['lajur.operation']==m['operation']and meta['HostConfig']['NetworkMode']=='none'
tests="""
SET LOCAL ROLE postgres;
DO $test$
DECLARE x jsonb;v numeric;n integer:=0;q numeric:=3;cost numeric:=101;vat numeric:=11;out_cost bigint[]:='{}';out_vat bigint[]:='{}';i integer;got bigint;
BEGIN
 x:=lajur._komponen_pajak74(100,11,111,100,'separate','1201');IF x->>'separate_tax_minor'<>'11'OR x->>'carrying_minor'<>'100'THEN RAISE EXCEPTION 'Separate tax mismatch';END IF;
 x:=lajur._komponen_pajak74(100,11,111,111,'capitalized',NULL);IF x->>'separate_tax_minor'<>'0'OR x->>'carrying_minor'<>'111'THEN RAISE EXCEPTION 'Capitalized tax mismatch';END IF;
 PERFORM lajur._komponen_pajak74(0,0,0,0,'none',NULL);
 FOREACH v IN ARRAY ARRAY[-1::numeric,'NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric,1.5::numeric,100000000000001::numeric,NULL::numeric]LOOP
  BEGIN PERFORM lajur._komponen_pajak74(v,0,v,v,'none',NULL);RAISE EXCEPTION 'Invalid component accepted';EXCEPTION WHEN SQLSTATE '23514'THEN n:=n+1;END;
 END LOOP;
 BEGIN PERFORM lajur._komponen_pajak74(100,11,112,100,'separate','1201');RAISE EXCEPTION 'Mismatch accepted';EXCEPTION WHEN SQLSTATE '23514'THEN n:=n+1;END;
 BEGIN PERFORM lajur._komponen_pajak74(100,11,111,111,'separate','1201');RAISE EXCEPTION 'Cost mismatch accepted';EXCEPTION WHEN SQLSTATE '23514'THEN n:=n+1;END;
 BEGIN PERFORM lajur._komponen_pajak74(100,11,111,100,'separate',NULL);RAISE EXCEPTION 'Missing account accepted';EXCEPTION WHEN SQLSTATE '23514'THEN n:=n+1;END;
 BEGIN PERFORM lajur._komponen_pajak74(100,11,111,111,'none',NULL);RAISE EXCEPTION 'Tax lost accepted';EXCEPTION WHEN SQLSTATE '23514'THEN n:=n+1;END;
 IF n<>11 THEN RAISE EXCEPTION 'Missing negative test';END IF;
 -- Full invoice coverage, partial cash allocation, and later refund.
 x:=lajur._anggaran_pajak_dp74(333,0,0,33,0,0,0);IF(x->>'cash_budget_minor',x->>'carrying_minor',x->>'uncovered_vat_minor')IS DISTINCT FROM('333','300','33')THEN RAISE EXCEPTION 'Initial DP mismatch';END IF;
 x:=lajur._anggaran_pajak_dp74(333,0,0,33,33,0,0);IF x->>'carrying_minor'<>'333'THEN RAISE EXCEPTION 'Coverage not separate from cash';END IF;
 x:=lajur._anggaran_pajak_dp74(333,200,0,33,33,0,0);IF x->>'carrying_minor'<>'133'THEN RAISE EXCEPTION 'Partial allocation mismatch';END IF;
 x:=lajur._anggaran_pajak_dp74(333,200,133,33,33,0,0);IF(x->>'cash_budget_minor',x->>'carrying_minor')IS DISTINCT FROM('0','0')THEN RAISE EXCEPTION 'Refund after coverage mismatch';END IF;
 -- Partial invoice: tax cancellation before cash, and cash before tax.
 x:=lajur._anggaran_pajak_dp74(333,111,0,33,11,0,0);IF(x->>'cash_budget_minor',x->>'carrying_minor',x->>'uncovered_vat_minor')IS DISTINCT FROM('222','200','22')THEN RAISE EXCEPTION 'Partial invoice mismatch';END IF;
 x:=lajur._anggaran_pajak_dp74(333,111,0,33,11,22,0);IF x->>'carrying_minor'<>'222'THEN RAISE EXCEPTION 'Tax first mismatch';END IF;
 x:=lajur._anggaran_pajak_dp74(333,111,222,33,11,0,22);IF(x->>'carrying_minor',x->>'pending_cash_tax_minor')IS DISTINCT FROM('0','22')THEN RAISE EXCEPTION 'Cash first mismatch';END IF;
 x:=lajur._anggaran_pajak_dp74(333,111,222,33,11,22,0);IF x->>'carrying_minor'<>'0'THEN RAISE EXCEPTION 'Tax resolved mismatch';END IF;
 BEGIN PERFORM lajur._anggaran_pajak_dp74(333,111,222,33,11,0,0);RAISE EXCEPTION 'Tax gap hidden';EXCEPTION WHEN SQLSTATE 'P0003'THEN NULL;END;
 BEGIN PERFORM lajur._anggaran_pajak_dp74(333,334,0,33,33,0,0);RAISE EXCEPTION 'Over allocation';EXCEPTION WHEN SQLSTATE 'P0003'THEN NULL;END;
 BEGIN PERFORM lajur._anggaran_pajak_dp74(333,0,0,33,34,0,0);RAISE EXCEPTION 'Over coverage';EXCEPTION WHEN SQLSTATE 'P0003'THEN NULL;END;
 -- Canonical29 remaining-pool, independent stock and VAT components.
 FOR i IN 1..3 LOOP
  got:=lajur._alokasi_biaya29(q,cost,1);out_cost:=array_append(out_cost,got);cost:=cost-got;
  got:=lajur._alokasi_biaya29(q,vat,1);out_vat:=array_append(out_vat,got);vat:=vat-got;q:=q-1;
 END LOOP;
 IF out_cost IS DISTINCT FROM ARRAY[34,34,33]::bigint[]OR out_vat IS DISTINCT FROM ARRAY[4,4,3]::bigint[]OR cost<>0 OR vat<>0 THEN RAISE EXCEPTION 'Remaining pool differs';END IF;
END $test$;
SELECT jsonb_build_object('status','PASS_PURE_COMPONENT_AND_FINANCE_ORACLES','component_positive',3,'component_negative',11,'dp_positive',8,'dp_negative',3,'canonical_rounding_sequence',true,'posting_tested',false);
"""
r=subprocess.run(d+['exec','-i','-u','postgres',m['container'],'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-d','postgres'],input='BEGIN;\n'+p.read_text()+tests+'ROLLBACK;',text=True,capture_output=True,timeout=25)
(Q/'TAX74-COMPONENT.stdout.log').write_text(r.stdout);(Q/'TAX74-COMPONENT.stderr.log').write_text(r.stderr);proof=dict(status='PASS_PURE_TAX_AND_DP_ORACLES'if r.returncode==0 else'FAIL_ROLLED_BACK',exit=r.returncode,source_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),full_ci=False,beta_touched=False)
if r.returncode==0:proof['result']=json.loads(r.stdout)
o.write_text(json.dumps(proof,indent=2)+'\n');print(json.dumps(proof));print(r.stderr[:2000]);raise SystemExit(r.returncode)
