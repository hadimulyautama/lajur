-- ADDITIVE READ ONLY draft. Integrator assigns the formal migration number.
-- No existing lot72 function/registry/table is replaced. No business writes.
-- Install in one transaction after exact schema 0074 and reviewed calibration.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur.baca_kesiapan_konversi(p_kind text,p jsonb) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;g uuid;product uuid;selected uuid;day date;revision integer;formula jsonb;ctx jsonb;
 book lajur.kebijakan_biaya_stok%ROWTYPE;physical lajur.kebijakan_lot72%ROWTYPE;
 policy jsonb;virtual boolean;state jsonb;basis jsonb;bs jsonb;item jsonb;cached jsonb:='{}';row_result jsonb;
 result jsonb:='[]';global_reason text;reason text;q numeric;cost_q numeric;cost_v numeric;lot_q numeric;
 ordinal integer:=0;search text;pattern text;page_no integer;size_no integer;offset_no bigint;n bigint;rows jsonb;
BEGIN
 PERFORM lajur._kontrak_lot72();
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_pemesanan44() k;
 IF NOT EXISTS(SELECT FROM lajur.keanggotaan WHERE(perusahaan_id,pengguna_id)=(t,a)AND aktif AND peran='admin')THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Kesiapan konversi memerlukan admin perusahaan aktif';END IF;
 IF p_kind IS NULL OR p_kind NOT IN('summary','lots')OR jsonb_typeof(p)IS DISTINCT FROM'object'
 OR NOT(p?&ARRAY['company_id','warehouse_id','date','manufactured_product_id','formula_revision','product_id','q','page','per_page'])
 OR p-ARRAY['company_id','warehouse_id','date','manufactured_product_id','formula_revision','product_id','q','page','per_page']::text[]<>'{}'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter kesiapan tidak sesuai';END IF;
 IF lajur._id_penerimaan68(p->>'company_id')IS DISTINCT FROM t THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Kesiapan bukan milik perusahaan aktif';END IF;
 g:=lajur._id_penerimaan68(p->>'warehouse_id');product:=lajur._id_penerimaan68(p->>'manufactured_product_id');
 IF jsonb_typeof(p->'date')IS DISTINCT FROM'string'OR p->>'date'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
 OR jsonb_typeof(p->'formula_revision')IS DISTINCT FROM'number'OR p->>'formula_revision'!~'^[1-9][0-9]{0,6}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau versi formula tidak sah';END IF;
 day:=(p->>'date')::date;revision:=(p->>'formula_revision')::integer;
 IF revision>1000000 OR day<'0001-01-01'OR day>'9999-12-31'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau versi formula melampaui batas';END IF;
 IF NOT EXISTS(SELECT FROM lajur.gudang WHERE(perusahaan_id,id)=(t,g)AND aktif)THEN RAISE NO_DATA_FOUND;END IF;
 formula:=lajur._pilihan_konversi_lot72(t,'formula',jsonb_build_object('company_id',t,'id',product));
 IF(formula->>'revision')::integer IS DISTINCT FROM revision THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Formula berubah; pilih versi terbaru';END IF;
 IF jsonb_typeof(p->'q')IS DISTINCT FROM'string'OR jsonb_typeof(p->'page')IS DISTINCT FROM'number'
 OR jsonb_typeof(p->'per_page')IS DISTINCT FROM'number'OR p->>'page'!~'^[1-9][0-9]{0,5}$'OR p->>'per_page'NOT IN('10','20','50','100')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pencarian atau halaman tidak sah';END IF;
 search:=lajur._teks_penerimaan68(p->>'q',120,false);page_no:=(p->>'page')::integer;size_no:=(p->>'per_page')::integer;
 IF page_no>100000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Halaman melampaui batas';END IF;
 IF p_kind='summary'THEN
  IF p->'product_id'<>'null'::jsonb OR search<>''OR page_no<>1 OR size_no<>20 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Ringkasan tidak dipaginasi';END IF;
 ELSE
  selected:=lajur._id_penerimaan68(p->>'product_id');
  IF NOT EXISTS(SELECT FROM jsonb_array_elements(formula->'materials')m WHERE m->'product'->>'value'=selected::text)THEN RAISE NO_DATA_FOUND;END IF;
 END IF;
 ctx:=jsonb_build_object('company_id',t,'warehouse_id',g,'date',day,'manufactured_product_id',product,'formula_revision',revision);
 SELECT *INTO book FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;
 IF book.id IS NULL OR book.metode NOT IN('FIFO','AVERAGE')THEN global_reason:='Metode biaya persediaan belum aktif.';
 ELSIF day<book.tanggal THEN global_reason:='Tanggal mendahului aktivasi biaya persediaan.';
 ELSIF day>(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date THEN global_reason:='Tanggal konversi tidak boleh di masa depan.';
 ELSIF(SELECT count(*)FROM lajur.periode WHERE perusahaan_id=t AND day BETWEEN awal AND akhir)<>1
 OR NOT EXISTS(SELECT FROM lajur.periode WHERE perusahaan_id=t AND day BETWEEN awal AND akhir AND terbuka)THEN global_reason:='Tanggal konversi harus dalam tepat satu periode terbuka.';
 END IF;
 IF global_reason IS NULL THEN
  -- Exact canonical helper, once per request; no alternative costing engine.
  PERFORM lajur._batas_biaya29(t,day,NULL,'konversi');
  state:=lajur._state_biaya29(t);
  SELECT *INTO physical FROM lajur.kebijakan_lot72 WHERE perusahaan_id=t ORDER BY versi DESC LIMIT 1;virtual:=NOT FOUND;
  IF virtual THEN policy:=lajur._basis_aktivasi_lot72(t);
  ELSE
   policy:=physical.manifest;
   IF policy->>'book_policy_id'IS DISTINCT FROM book.id::text OR policy->>'book_method'IS DISTINCT FROM book.metode
   OR policy->>'contract'IS DISTINCT FROM'physical-lots72-v1'OR policy->>'scope'IS DISTINCT FROM'company'
   OR policy->>'default_outgoing'IS DISTINCT FROM'physical_fifo_origin'THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kebijakan fisik dan biaya tidak cocok';END IF;
  END IF;
  IF policy IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Basis lot belum tersedia';END IF;
 END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(formula->'materials')LOOP
  ordinal:=ordinal+1;
  IF p_kind='lots'AND item->'product'->>'value'<>selected::text THEN CONTINUE;END IF;
  IF NOT cached?(item->'product'->>'value')THEN
   reason:=global_reason;q:=NULL;basis:='[]';
   IF reason IS NULL THEN
    -- Same no-backdate and quantity/value reconciliation as canonical30.
    bs:=lajur._saldo_transfer25(t,g,(item->'product'->>'value')::uuid,NULL,NULL);
    IF(bs->>'terakhir')::date>day THEN reason:='Ada aktivitas stok lebih baru; periksa tanggal konversi.';
    ELSE
     SELECT coalesce(sum((v->>'jumlah')::numeric),0),coalesce(sum((v->>'nilai')::numeric),0)INTO cost_q,cost_v
      FROM jsonb_array_elements(state)v WHERE(v->>'gudang',v->>'produk')=(g::text,item->'product'->>'value');
     IF((bs->>'jumlah')::numeric,(bs->>'nilai')::numeric)IS DISTINCT FROM(cost_q,cost_v)THEN reason:='Saldo dan biaya persediaan perlu direkonsiliasi.';
     ELSE
      basis:=lajur._basis_preview_lot72(t,g,(item->'product'->>'value')::uuid,day,policy,virtual,NULL);
      SELECT coalesce(sum((v->>'available_quantity_base')::numeric),0)INTO lot_q FROM jsonb_array_elements(basis)v;
      IF lot_q IS DISTINCT FROM(bs->>'jumlah')::numeric THEN reason:='Saldo lot belum cocok dengan persediaan; periksa rekonsiliasi.';
      ELSE q:=lot_q;END IF;
     END IF;
    END IF;
   END IF;
   cached:=cached||jsonb_build_object(item->'product'->>'value',jsonb_build_object('quantity',CASE WHEN q IS NOT NULL THEN trim_scale(q)::text END,'reason',reason,'basis',basis));
  END IF;
  row_result:=cached->(item->'product'->>'value');
  IF p_kind='summary'THEN
   result:=result||jsonb_build_array(jsonb_build_object('ordinal',ordinal,'product_id',item->'product'->>'value','unit',item->>'unit',
    'base_unit',item->>'base_unit','ratio_source',item->>'ratio_source','ratio_base',item->>'ratio_base',
    'available_quantity_base',row_result->'quantity','state',CASE WHEN row_result->>'reason'IS NULL THEN'ready'ELSE'blocked'END,'reason',row_result->'reason'));
  ELSE
   IF row_result->>'reason'IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bahan belum siap pada tanggal ini; periksa ringkasan stok';END IF;
   basis:=row_result->'basis';EXIT;
  END IF;
 END LOOP;
 IF p_kind='summary'THEN
  RETURN jsonb_build_object('context',ctx,'checked_at',CURRENT_TIMESTAMP,'materials',result,
   'fingerprint',encode(sha256(convert_to(jsonb_build_object('context',ctx,'materials',result,'sources',cached)::text,'UTF8')),'hex'));
 END IF;
 offset_no:=(page_no::bigint-1)*size_no;
 pattern:='%'||replace(replace(replace(search,E'\\',E'\\\\'),'%',E'\\%'),'_',E'\\_')||'%';
 WITH filtered AS MATERIALIZED(SELECT b FROM jsonb_array_elements(basis)b WHERE b->>'label'ILIKE pattern ESCAPE E'\\'),
 paged AS(SELECT b FROM filtered ORDER BY(b->>'origin_stock_ordinal')::bigint,b->>'lot_id'LIMIT size_no OFFSET offset_no)
 SELECT(SELECT count(*)FROM filtered),coalesce((SELECT jsonb_agg(lajur._pilihan_lot_dto72(t,g,selected,b,virtual)ORDER BY(b->>'origin_stock_ordinal')::bigint,b->>'lot_id')FROM paged),'[]')INTO n,rows;
 RETURN jsonb_build_object('items',rows,'pagination',jsonb_build_object('page',page_no,'per_page',size_no,'total',n,'more',offset_no+jsonb_array_length(rows)<n));
END $$;
REVOKE ALL ON FUNCTION lajur.baca_kesiapan_konversi(text,jsonb) FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.baca_kesiapan_konversi(text,jsonb) TO lajur_pilot_a,lajur_pilot_b;
-- Seal only this additive facade, its owner/ACL and the canonical registry it
-- depends on. Hardcode native calibration in Rust; never accept an env digest.
CREATE FUNCTION lajur.registri_kesiapan_konversi() RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT encode(sha256(convert_to(lajur.registri_lot_fisik72()||coalesce(string_agg(
  p.oid::regprocedure::text||'|'||pg_get_userbyid(p.proowner)||'|'||coalesce(p.proacl::text,'')||'|'||pg_get_functiondef(p.oid),E'\n' ORDER BY p.oid::regprocedure::text),''),'UTF8')),'hex')
 FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
 WHERE n.nspname='lajur'AND p.proname IN('baca_kesiapan_konversi','registri_kesiapan_konversi')
$$;
REVOKE ALL ON FUNCTION lajur.registri_kesiapan_konversi()FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.registri_kesiapan_konversi()TO lajur_pilot_a,lajur_pilot_b;
