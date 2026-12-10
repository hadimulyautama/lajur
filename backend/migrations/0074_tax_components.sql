-- Shared arithmetic contract only. Sources supply frozen components; this
-- function does not look up a rate or declare a tax document approved.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._komponen_pajak74(net numeric,vat numeric,gross numeric,cost numeric,
 treatment text,tax_account text) RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SECURITY INVOKER SET search_path=pg_catalog AS $tax74$
BEGIN
 IF net IS NULL OR vat IS NULL OR gross IS NULL OR cost IS NULL OR treatment IS NULL
 OR treatment NOT IN('none','separate','capitalized')
 OR net IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR vat IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR gross IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR cost IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR net NOT BETWEEN 0 AND 100000000000000 OR vat NOT BETWEEN 0 AND 100000000000000
 OR gross NOT BETWEEN 0 AND 100000000000000 OR cost NOT BETWEEN 0 AND 100000000000000
 OR net<>trunc(net)OR vat<>trunc(vat)OR gross<>trunc(gross)OR cost<>trunc(cost)
 OR gross<>net+vat
 OR(treatment='none'AND(vat<>0 OR tax_account IS NOT NULL OR cost<>net))
 OR(treatment='capitalized'AND(tax_account IS NOT NULL OR cost<>gross))
 OR(treatment='separate'AND(tax_account IS NULL OR tax_account=''OR tax_account<>btrim(tax_account)OR length(tax_account)>64 OR cost<>net)) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Komponen neto, PPN, bruto dan nilai buku tidak sesuai sumber';
 END IF;
 RETURN jsonb_build_object('net_minor',net::bigint::text,'vat_minor',vat::bigint::text,
  'gross_minor',gross::bigint::text,'carrying_minor',cost::bigint::text,
  'separate_tax_minor',CASE WHEN treatment='separate'THEN vat::bigint::text ELSE'0'END,
  'treatment',treatment,'tax_account',tax_account);
END $tax74$;
REVOKE ALL ON FUNCTION lajur._komponen_pajak74(numeric,numeric,numeric,numeric,text,text)FROM PUBLIC;

-- Derived budget, never a parallel money ledger. The caller must obtain these
-- effective amounts from locked canonical events and immutable tax coverage.
-- separate_vat is separate_tax_minor, never raw VAT on a capitalized DP.
-- pending_cash_tax is outstanding linked events after resolution, not client input.
CREATE FUNCTION lajur._anggaran_pajak_dp74(paid numeric,allocated numeric,refunded numeric,
 separate_vat numeric,covered_vat numeric,cancelled_vat numeric,pending_cash_tax numeric)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE SECURITY INVOKER SET search_path=pg_catalog AS $dp74$
DECLARE n numeric;remaining numeric;uncovered numeric;carrying numeric;
BEGIN
 FOREACH n IN ARRAY ARRAY[paid,allocated,refunded,separate_vat,covered_vat,cancelled_vat,pending_cash_tax]LOOP
  IF n IS NULL OR n IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
   OR n NOT BETWEEN 0 AND 100000000000000 OR n<>trunc(n)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Komponen anggaran DP tidak sah';END IF;
 END LOOP;
 remaining:=paid-allocated-refunded;uncovered:=separate_vat-covered_vat-cancelled_vat;
 carrying:=remaining-uncovered+pending_cash_tax;
 IF separate_vat>paid OR remaining<0 OR uncovered<0 OR pending_cash_tax>uncovered
 OR pending_cash_tax>refunded OR carrying<0 THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Anggaran kas DP, nilai buku dan cakupan PPN tidak cocok';
 END IF;
 RETURN jsonb_build_object('cash_budget_minor',remaining::bigint::text,
  'uncovered_vat_minor',uncovered::bigint::text,'pending_cash_tax_minor',pending_cash_tax::bigint::text,
  'carrying_minor',carrying::bigint::text);
END $dp74$;
REVOKE ALL ON FUNCTION lajur._anggaran_pajak_dp74(numeric,numeric,numeric,numeric,numeric,numeric,numeric)FROM PUBLIC;
