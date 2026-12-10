-- Private pure planner. `basis` and raw material rows are server-resolved
-- snapshots, never accepted as authoritative values from the HTTP request.
-- No table mutation, accounting allocation policy or stock writer here.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._jumlah_lot72(v text,zero_ok boolean DEFAULT false)RETURNS numeric
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$DECLARE n numeric;BEGIN
 IF v IS NULL OR v!~'^[0-9]{1,10}([.][0-9]{1,6})?$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah lot maksimal enam desimal';END IF;
 n:=v::numeric;IF n>1000000000 OR n<0 OR(n=0 AND NOT zero_ok)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah lot di luar batas';END IF;RETURN n;
END $$;
CREATE FUNCTION lajur._nilai_lot72(v jsonb)RETURNS bigint
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$BEGIN
 IF v IS NULL OR v='null'::jsonb THEN RETURN NULL;END IF;
 IF jsonb_typeof(v)IS DISTINCT FROM'string'OR v#>>'{}'!~'^(0|[1-9][0-9]{0,14})$'OR(v#>>'{}')::numeric>100000000000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai lot tidak sah';END IF;RETURN(v#>>'{}')::bigint;
END $$;
CREATE FUNCTION lajur._rencana_bahan_lot72(server_rows jsonb,requested_rows jsonb,basis jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE state jsonb:='{}';lots jsonb;materials jsonb:='[]';raw record;row_in jsonb;r jsonb;allocation jsonb;b jsonb;prior jsonb;
 id uuid;product uuid;n integer:=0;count_all integer:=0;rev integer;q numeric;needed numeric;used numeric;remaining numeric;
 part bigint;cost bigint;row_cost numeric;total numeric:=0;known boolean:=true;row_known boolean;seen uuid[];out_lot jsonb;
BEGIN
 IF jsonb_typeof(server_rows)IS DISTINCT FROM'array'OR jsonb_typeof(requested_rows)IS DISTINCT FROM'array'OR jsonb_typeof(basis)IS DISTINCT FROM'array'
 OR jsonb_array_length(server_rows)NOT BETWEEN 1 AND 20 OR jsonb_array_length(server_rows)<>jsonb_array_length(requested_rows)
 OR jsonb_array_length(basis)>10000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bentuk bahan atau saldo lot tidak sesuai';END IF;
 FOR b IN SELECT value FROM jsonb_array_elements(basis)LOOP
  id:=lajur._id_penerimaan68(b->>'lot_id');PERFORM lajur._id_penerimaan68(b->>'product_id');PERFORM lajur._id_penerimaan68(b->>'warehouse_id');
  IF state?id::text OR jsonb_typeof(b->'revision')IS DISTINCT FROM'number'OR b->>'revision'!~'^[1-9][0-9]{0,6}$'OR(b->>'revision')::integer>1000000 THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas atau revisi saldo lot tidak sesuai';END IF;
  q:=lajur._jumlah_lot72(b->>'available_quantity_base');cost:=lajur._nilai_lot72(b->'operational_cost_minor');
  state:=state||jsonb_build_object(id::text,b||jsonb_build_object('available_quantity_base',trim_scale(q)::text,'operational_cost_minor',cost::text));
 END LOOP;
 FOR raw IN SELECT value,ordinality::integer i FROM jsonb_array_elements(server_rows)WITH ORDINALITY LOOP
  n:=raw.i;r:=raw.value;row_in:=requested_rows->(n-1);product:=lajur._id_penerimaan68(r->>'product_id');
  needed:=lajur._jumlah_lot72(r->>'quantity_base',true);
  IF jsonb_typeof(row_in)IS DISTINCT FROM'object'OR(r->>'ordinal')::integer IS DISTINCT FROM n
  OR(row_in->>'product_id',row_in->>'unit')IS DISTINCT FROM(r->>'product_id',r->>'unit')
  OR lajur._jumlah_lot72(row_in->>'quantity',true)IS DISTINCT FROM lajur._jumlah_lot72(r->>'quantity',true)
  OR jsonb_typeof(row_in->'lots')IS DISTINCT FROM'array'OR(needed=0)IS DISTINCT FROM(jsonb_array_length(row_in->'lots')=0)THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bahan, satuan atau jumlah lot tidak cocok dengan snapshot bahan';END IF;
  lots:='[]';seen:=ARRAY[]::uuid[];used:=0;row_cost:=0;row_known:=true;
  FOR allocation IN SELECT value FROM jsonb_array_elements(row_in->'lots')LOOP
   count_all:=count_all+1;IF count_all>100 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Maksimal 100 alokasi lot';END IF;
   IF jsonb_typeof(allocation)IS DISTINCT FROM'object'OR NOT(allocation?&ARRAY['lot_id','revision','quantity_base'])OR allocation-ARRAY['lot_id','revision','quantity_base']::text[]<>'{}'::jsonb THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian alokasi lot tidak sesuai';END IF;
   id:=lajur._id_penerimaan68(allocation->>'lot_id');
   IF id=ANY(seen)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Lot berulang dalam baris bahan yang sama';END IF;seen:=array_append(seen,id);
   b:=state->id::text;
   IF b IS NULL OR(b->>'product_id',b->>'warehouse_id')IS DISTINCT FROM(r->>'product_id',r->>'warehouse_id')THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Lot tidak tersedia untuk bahan dan gudang ini';END IF;
   IF jsonb_typeof(allocation->'revision')IS DISTINCT FROM'number'OR allocation->>'revision'!~'^[1-9][0-9]{0,6}$'OR(allocation->>'revision')::integer IS DISTINCT FROM(b->>'revision')::integer THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo lot berubah; periksa pilihan dan dampak terbaru';END IF;
   q:=lajur._jumlah_lot72(allocation->>'quantity_base');remaining:=lajur._jumlah_lot72(b->>'available_quantity_base',true);cost:=lajur._nilai_lot72(b->'operational_cost_minor');
   IF q>remaining THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah yang dipilih melebihi sisa lot';END IF;
   part:=lajur._biaya_bagian_lot72(remaining,cost,q);used:=used+q;
   IF part IS NULL THEN row_known:=false;ELSE row_cost:=row_cost+part;END IF;
   IF used>needed OR row_cost>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alokasi lot melebihi bahan atau batas nilai';END IF;
   lots:=lots||jsonb_build_array(jsonb_build_object('lot_id',id,'revision',(b->>'revision')::integer,'label',b->>'label','quantity_base',trim_scale(q)::text,
    'available_before_quantity_base',trim_scale(remaining)::text,'available_after_quantity_base',trim_scale(remaining-q)::text,'operational_cost_minor',part::text));
   state:=jsonb_set(state,ARRAY[id::text],b||jsonb_build_object('available_quantity_base',trim_scale(remaining-q)::text,'operational_cost_minor',(cost-part)::text));
  END LOOP;
  IF used<>needed THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah lot harus sama dengan kebutuhan bahan dalam satuan dasar';END IF;
  IF NOT row_known THEN known:=false;ELSE total:=total+row_cost;END IF;
  IF total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Biaya bahan melebihi batas';END IF;
  materials:=materials||jsonb_build_array(r||jsonb_build_object('lots',lots,'operational_cost_minor',CASE WHEN row_known THEN row_cost::bigint::text END));
 END LOOP;
 RETURN jsonb_build_object('materials',materials,'material_operational_cost_minor',CASE WHEN known THEN total::bigint::text END,'remaining',state);
END $$;

CREATE FUNCTION lajur._rencana_hasil_lot72(outputs jsonb,material_cost bigint,process_cost bigint,allocation jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE total numeric;positive_count integer;main_id uuid;row jsonb;v jsonb;values_by_id jsonb:='{}';seen uuid[]:=ARRAY[]::uuid[];side_sum numeric:=0;amount bigint;id uuid;q numeric;answer jsonb:='[]';known boolean;explicit_basis text;
BEGIN
 IF jsonb_typeof(outputs)IS DISTINCT FROM'array'OR jsonb_array_length(outputs)NOT BETWEEN 1 AND 21
 OR process_cost IS NULL OR process_cost<0 OR process_cost>100000000000000 OR(material_cost IS NOT NULL AND(material_cost<0 OR material_cost>100000000000000))THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Dasar biaya hasil konversi tidak sesuai';END IF;
 total:=material_cost::numeric+process_cost;
 IF total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Biaya produksi melebihi batas';END IF;
 FOR row IN SELECT value FROM jsonb_array_elements(outputs)LOOP
  id:=lajur._id_penerimaan68(row->>'product_id');q:=lajur._jumlah_lot72(row->>'quantity_base',true);
  IF id=ANY(seen)OR row->>'role'NOT IN('main','byproduct')THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas hasil konversi tidak sesuai';END IF;seen:=array_append(seen,id);
  IF row->>'role'='main'THEN IF main_id IS NOT NULL OR q=0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hasil utama harus satu dan positif';END IF;main_id:=id;END IF;
 END LOOP;
 IF main_id IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hasil utama belum ada';END IF;
 SELECT count(*)INTO positive_count FROM jsonb_array_elements(outputs)x WHERE(x->>'quantity_base')::numeric>0;
 known:=total IS NOT NULL AND positive_count=1;
 IF allocation IS NOT NULL AND allocation<>'null'::jsonb THEN
  IF total IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Biaya lot belum diketahui; alokasi biaya produksi belum dapat ditetapkan';END IF;
  IF jsonb_typeof(allocation)IS DISTINCT FROM'object'OR allocation-ARRAY['basis','side_values']::text[]<>'{}'::jsonb
  OR jsonb_typeof(allocation->'basis')IS DISTINCT FROM'string'OR jsonb_typeof(allocation->'side_values')IS DISTINCT FROM'array'
  OR jsonb_array_length(allocation->'side_values')<>jsonb_array_length(outputs)-1 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Dasar alokasi biaya produksi belum lengkap';END IF;
  explicit_basis:=lajur._teks_penerimaan68(allocation->>'basis',480,true);seen:=ARRAY[]::uuid[];
  FOR v IN SELECT value FROM jsonb_array_elements(allocation->'side_values')LOOP
   id:=lajur._id_penerimaan68(v->>'product_id');amount:=lajur._nilai_lot72(v->'amount_minor');
   SELECT value INTO row FROM jsonb_array_elements(outputs)WHERE value->>'product_id'=id::text AND value->>'role'='byproduct';
   IF id=ANY(seen)OR row IS NULL OR amount IS NULL OR((row->>'quantity_base')::numeric=0 AND amount<>0)
   OR v-ARRAY['product_id','amount_minor']::text[]<>'{}'::jsonb THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai hasil samping operasional tidak sesuai';END IF;
   seen:=array_append(seen,id);side_sum:=side_sum+amount;values_by_id:=values_by_id||jsonb_build_object(id::text,amount::text);
  END LOOP;
  IF side_sum>total THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alokasi operasional hasil samping melebihi biaya produksi';END IF;known:=true;
 END IF;
 FOR row IN SELECT value FROM jsonb_array_elements(outputs)LOOP
  id:=(row->>'product_id')::uuid;q:=(row->>'quantity_base')::numeric;
  amount:=CASE WHEN NOT known THEN NULL WHEN q=0 THEN 0 WHEN id=main_id THEN(total-side_sum)::bigint ELSE(values_by_id->>id::text)::bigint END;
  answer:=answer||jsonb_build_array(row||jsonb_build_object('operational_cost_minor',amount::text));
 END LOOP;
 RETURN jsonb_build_object('outputs',answer,'operational_cost_minor',total::bigint::text,'operational_allocation_basis',explicit_basis,'output_cost_known',known);
END $$;
DO $acl$DECLARE r record;BEGIN
 FOR r IN SELECT oid::regprocedure signature FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname IN('_jumlah_lot72','_nilai_lot72','_rencana_bahan_lot72','_rencana_hasil_lot72')LOOP
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',r.signature);
 END LOOP;
END $acl$;
