-- Pure valuation/journal planning for the existing settlement69 writer.
-- No posting, stop event, money ledger or inventory effect is written here.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._valuasi_retur_aset74(t uuid,day date,rows jsonb,
 vendor_credit text,gain_account text,action text)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $plan_asset74$
DECLARE item jsonb;book jsonb;result jsonb:='[]';lines jsonb:='[]';gain_profile lajur.rekening%ROWTYPE;
 c bigint;v bigint;g bigint;a bigint;nbv bigint;profit bigint;total numeric:=0;total_cost numeric:=0;
 total_accum numeric:=0;total_nbv numeric:=0;total_tax numeric:=0;total_profit numeric:=0;keys uuid[]:='{}';
BEGIN
 IF t IS NULL OR day IS NULL OR NOT isfinite(day)OR jsonb_typeof(rows)IS DISTINCT FROM'array'
 OR jsonb_array_length(rows)NOT BETWEEN 1 AND 200 OR vendor_credit IS NULL OR vendor_credit=''
 OR action IS NULL OR action NOT IN('create','update','delete')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Rencana retur aset tidak sesuai';END IF;
 gain_account:=nullif(btrim(gain_account),'');
 FOR item IN SELECT value FROM jsonb_array_elements(rows)LOOP
  IF item->>'asset_unit_id'IS NULL OR(item->>'asset_unit_id')::uuid=ANY(keys)
   OR(item->>'order_item_id')::uuid IS DISTINCT FROM(item->>'asset_unit_id')::uuid
   OR(item->>'quantity')::numeric IS DISTINCT FROM 1::numeric
   OR(item->>'base_quantity')::numeric IS DISTINCT FROM 1::numeric THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Retur aset memakai satu identitas unit utuh tepat sekali';END IF;
  keys:=array_append(keys,(item->>'asset_unit_id')::uuid);
  c:=(item->>'value_minor')::bigint;v:=(item->>'input_vat_minor')::bigint;g:=(item->>'credit_minor')::bigint;
  -- Only the original unit's FULL agreed supplier credit is supported.
  -- Fees or repricing must not silently change carrying cost or gain.
  IF c IS NULL OR v IS NULL OR g IS NULL OR c<0 OR v<0 OR g IS DISTINCT FROM c+v
   OR c>100000000000000 OR g>100000000000000
   OR item->>'asset_account'IS NULL OR(v>0 AND item->>'input_vat_account'IS NULL)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kredit pemasok berbeda dari basis unit asal; selisih harga atau biaya memerlukan penanganan terpisah';END IF;
  book:=lajur._nilai_buku_retur_aset74(t,item,day);
  a:=(book->>'accumulated_minor')::bigint;nbv:=(book->>'carrying_minor')::bigint;profit:=g-v-nbv;
  IF(c,a,nbv)IS DISTINCT FROM((book->>'cost_minor')::bigint,a,c-a)
   OR a<0 OR a>c OR profit IS DISTINCT FROM a THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nilai buku dan kredit unit tidak dapat direkonsiliasi';END IF;
  IF action<>'create'AND book->>'plan_id'IS NOT NULL THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Retur dengan rencana penyusutan belum mendukung pemulihan otomatis; jurnal dan penghentian lama tidak diubah';END IF;
  IF vendor_credit=ANY(ARRAY[item->>'asset_account',item->>'input_vat_account',book->>'accumulation_account'])THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun kredit pemasok harus terpisah dari aset, akumulasi dan PPN';END IF;
  IF profit>0 THEN
   SELECT * INTO gain_profile FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,gain_account)
    AND r.aktif AND r.kategori='pendapatan'AND r.saldo_normal='kredit'
    AND NOT EXISTS(SELECT FROM lajur.rekening child WHERE(child.perusahaan_id,child.induk_kode)=(t,r.kode)AND child.aktif);
   IF gain_profile.kode IS NULL OR gain_profile.kode=ANY(ARRAY[vendor_credit,item->>'asset_account',item->>'input_vat_account',book->>'accumulation_account'])
    OR EXISTS(SELECT FROM lajur.akun_kontrol_pemasok68 WHERE(perusahaan_id,kode)=(t,gain_profile.kode))THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun laba pelepasan aktif yang terpisah dari akun kontrol';END IF;
  END IF;
  IF g>0 THEN lines:=lines||jsonb_build_array(jsonb_build_object('account',vendor_credit,'debit_minor',g::text,'credit_minor','0'));END IF;
  IF a>0 THEN lines:=lines||jsonb_build_array(jsonb_build_object('account',book->>'accumulation_account','debit_minor',a::text,'credit_minor','0'));END IF;
  IF c>0 THEN lines:=lines||jsonb_build_array(jsonb_build_object('account',item->>'asset_account','debit_minor','0','credit_minor',c::text));END IF;
  IF v>0 THEN lines:=lines||jsonb_build_array(jsonb_build_object('account',item->>'input_vat_account','debit_minor','0','credit_minor',v::text));END IF;
  IF profit>0 THEN lines:=lines||jsonb_build_array(jsonb_build_object('account',gain_profile.kode,'debit_minor','0','credit_minor',profit::text));END IF;
  result:=result||jsonb_build_array(item||jsonb_build_object('book_value',book,'carrying_minor',nbv::text,
   'accumulated_minor',a::text,'gain_minor',profit::text,'gain_account',CASE WHEN profit>0 THEN gain_profile.kode END));
  total:=total+g;total_cost:=total_cost+c;total_accum:=total_accum+a;total_nbv:=total_nbv+nbv;total_tax:=total_tax+v;total_profit:=total_profit+profit;
 END LOOP;
 IF total>100000000000000 OR total_cost>100000000000000 OR total_accum>100000000000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total retur melampaui batas jurnal';END IF;
 SELECT coalesce(jsonb_agg(jsonb_build_object('account',grouped.account_code,'debit_minor',grouped.debit::text,'credit_minor',grouped.credit::text)
  ORDER BY grouped.account_code),'[]')INTO lines FROM(
  SELECT x->>'account'account_code,sum((x->>'debit_minor')::bigint)::bigint debit,sum((x->>'credit_minor')::bigint)::bigint credit
  FROM jsonb_array_elements(lines)x GROUP BY x->>'account')grouped;
 IF EXISTS(SELECT FROM jsonb_array_elements(lines)x WHERE(x->>'debit_minor')::bigint>0 AND(x->>'credit_minor')::bigint>0)
 OR(SELECT coalesce(sum((x->>'debit_minor')::bigint-(x->>'credit_minor')::bigint),0)FROM jsonb_array_elements(lines)x)<>0 THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Komponen jurnal retur aset tidak seimbang atau akun saling menutup';END IF;
 RETURN jsonb_build_object('effect_kind','asset','items',result,'journal',lines,'total_minor',total::text,
  'asset_cost_minor',total_cost::text,'accumulated_minor',total_accum::text,'carrying_minor',total_nbv::text,
  'input_vat_minor',total_tax::text,'gain_minor',total_profit::text);
END $plan_asset74$;
REVOKE ALL ON FUNCTION lajur._valuasi_retur_aset74(uuid,date,jsonb,text,text,text)FROM PUBLIC;
