-- PRIVATE / INACTIVE auxiliary mirror. Never a second stock or journal writer.
-- No activation, source wrapper, trigger, grant or installation marker here.
-- Canonical writers must hold their existing locks before calling the mirror.
-- A correction can mirror successive canonical legs with the prefix proof below;
-- root MUST attach deferred final _bukti_saldo_cermin_lot72(...,NULL) after all
-- legs. Prefix parity alone is NOT sufficient for activation or release.
SET LOCAL ROLE lajur_pilot_owner;

CREATE FUNCTION lajur._basis_cermin_lot72(t uuid,g uuid,p uuid,d date,n bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE result jsonb;
BEGIN
 IF t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Saldo lot di luar perusahaan aktif';END IF;
 IF EXISTS(SELECT FROM lajur.baris_lot72 b JOIN lajur.peristiwa_lot72 e ON(e.perusahaan_id,e.id)=(b.perusahaan_id,b.event_id)
  WHERE(b.perusahaan_id,b.gudang_id,b.produk_id)=(t,g,p)AND(e.modul_kanonis='activation'OR e.tanggal<=d)AND(n IS NULL OR e.ordinal_stok<n)
  GROUP BY b.lot_id HAVING sum(b.perubahan_jumlah)<0 OR sum(b.perubahan_jumlah)>1000000000
   OR(sum(b.perubahan_jumlah)=0 AND coalesce(sum(b.perubahan_biaya_batch::numeric),0)<>0)
   OR(bool_and(b.perubahan_biaya_batch IS NOT NULL)AND sum(b.perubahan_biaya_batch::numeric)<0))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo lot atau biaya operasional perlu direkonsiliasi';END IF;
 SELECT coalesce(jsonb_agg(x.v ORDER BY x.origin_ordinal,x.id),'[]')INTO result FROM(
  SELECT l.id,o.ordinal_stok origin_ordinal,jsonb_build_object('lot_id',l.id,'product_id',l.produk_id,'warehouse_id',g,'label',l.label,
   'revision',count(DISTINCT b.event_id),'available_quantity_base',trim_scale(sum(b.perubahan_jumlah))::text,
   'operational_cost_minor',CASE WHEN bool_and(b.perubahan_biaya_batch IS NOT NULL)THEN sum(b.perubahan_biaya_batch::numeric)::bigint::text END,
   'origin_stock_ordinal',o.ordinal_stok) v
  FROM lajur.baris_lot72 b JOIN lajur.peristiwa_lot72 e ON(e.perusahaan_id,e.id)=(b.perusahaan_id,b.event_id)
  JOIN lajur.lot_fisik72 l ON(l.perusahaan_id,l.id)=(b.perusahaan_id,b.lot_id)
  JOIN lajur.peristiwa_lot72 o ON(o.perusahaan_id,o.id)=(l.perusahaan_id,l.sumber_event)
  WHERE(b.perusahaan_id,b.gudang_id,b.produk_id)=(t,g,p)AND(e.modul_kanonis='activation'OR e.tanggal<=d)
   AND(o.modul_kanonis='activation'OR o.tanggal<=d)AND(n IS NULL OR e.ordinal_stok<n)
  GROUP BY l.id,l.produk_id,l.label,o.ordinal_stok HAVING sum(b.perubahan_jumlah)>0)x;
 RETURN result;
END $$;

-- Read parity only. `n` limits BOTH sides to a provable canonical prefix; NULL
-- compares the whole current streams, including every pending canonical leg.
CREATE FUNCTION lajur._bukti_saldo_cermin_lot72(t uuid,p_pairs jsonb,n bigint DEFAULT NULL,p_opening_order integer DEFAULT NULL)RETURNS void
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE pair jsonb;g uuid;p uuid;actual numeric;expected numeric;
BEGIN
 IF t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())OR jsonb_typeof(p_pairs)IS DISTINCT FROM'array'THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Lingkup rekonsiliasi lot tidak sesuai';END IF;
 FOR pair IN SELECT DISTINCT value FROM jsonb_array_elements(p_pairs)LOOP
  g:=lajur._id_penerimaan68(pair->>'warehouse_id');p:=lajur._id_penerimaan68(pair->>'product_id');
  SELECT coalesce(sum(b.perubahan_jumlah),0)INTO actual FROM lajur.baris_lot72 b JOIN lajur.peristiwa_lot72 e ON(e.perusahaan_id,e.id)=(b.perusahaan_id,b.event_id)
   WHERE(b.perusahaan_id,b.gudang_id,b.produk_id)=(t,g,p)AND(n IS NULL OR e.ordinal_stok<=n OR e.modul_kanonis='opening')
    AND(p_opening_order IS NULL OR e.modul_kanonis<>'opening'OR(e.sumber->0->'origin'->>'effective_order')::integer<=p_opening_order);
  SELECT coalesce(sum(s.perubahan_jumlah),0)INTO expected FROM lajur.peristiwa_stok s
   WHERE(s.perusahaan_id,s.gudang_id,s.produk_id)=(t,g,p)AND(n IS NULL OR s.kelas_urutan=0 OR s.ordinal_fisik<=n)
    AND(p_opening_order IS NULL OR s.kelas_urutan<>0 OR s.urutan_efektif<=p_opening_order);
  IF actual IS DISTINCT FROM expected THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah lot tidak cocok dengan stok kanonis; tidak ada writer stok tambahan';END IF;
 END LOOP;
END $$;

-- Outstanding physical issues for one exact original source item. Retur mirrors
-- record source links, and their exact inverses remove those restorations again.
CREATE FUNCTION lajur._sisa_asal_retur_lot72(t uuid,p_event uuid,p_source integer)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE r record;returned_q numeric;returned_v numeric;unknown boolean;answer jsonb:='[]';v_return_quantity72 numeric;v_return_cost72 bigint;
BEGIN
 IF t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Asal retur di luar perusahaan aktif';END IF;
 IF EXISTS(SELECT FROM lajur.peristiwa_lot72 e CROSS JOIN LATERAL jsonb_array_elements(coalesce(e.payload->'return_origins','[]'))x
  WHERE e.perusahaan_id=t AND x->>'origin_event_id'=p_event::text AND(x->>'origin_source_ordinal')::integer=p_source AND x->>'unknown_mapping'='true')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Retur terdahulu tidak mengidentifikasi lot asal; pemulihan lot tertentu tidak boleh direka';END IF;
 FOR r IN SELECT b.lot_id,-sum(b.perubahan_jumlah)q,
   CASE WHEN bool_and(b.perubahan_biaya_batch IS NOT NULL)THEN-sum(b.perubahan_biaya_batch::numeric)END v
  FROM lajur.baris_lot72 b WHERE(b.perusahaan_id,b.event_id,b.sumber_ordinal)=(t,p_event,p_source)
  GROUP BY b.lot_id HAVING sum(b.perubahan_jumlah)<0 ORDER BY b.lot_id LOOP
  WITH links AS(
   SELECT e.id,e.sumber,(x->>'source_ordinal')::integer source_ordinal FROM lajur.peristiwa_lot72 e
   CROSS JOIN LATERAL jsonb_array_elements(coalesce(e.payload->'return_origins','[]'))x
   WHERE e.perusahaan_id=t AND e.modul_kanonis='sales_return'AND e.jenis_kaki='retur'
   AND x->>'origin_event_id'=p_event::text AND(x->>'origin_source_ordinal')::integer=p_source),
  restored AS(
   SELECT b.perubahan_jumlah q,b.perubahan_biaya_batch v FROM links l JOIN lajur.baris_lot72 b
    ON(b.perusahaan_id,b.event_id,b.sumber_ordinal,b.lot_id)=(t,l.id,l.source_ordinal,r.lot_id)
   UNION ALL
   SELECT b.perubahan_jumlah,b.perubahan_biaya_batch FROM links l JOIN lajur.peristiwa_lot72 inverse ON(inverse.perusahaan_id,inverse.asal_id)=(t,l.id)
    JOIN lajur.baris_lot72 b ON(b.perusahaan_id,b.event_id,b.lot_id)=(t,inverse.id,r.lot_id)
    WHERE inverse.sumber->(b.sumber_ordinal-1)->>'source_item_key'=l.sumber->(l.source_ordinal-1)->>'source_item_key')
  SELECT coalesce(sum(q),0),coalesce(sum(v::numeric),0),coalesce(bool_or(v IS NULL),false)INTO returned_q,returned_v,unknown FROM restored;
  v_return_quantity72:=r.q-returned_q;v_return_cost72:=CASE WHEN r.v IS NULL OR unknown THEN NULL ELSE(r.v-returned_v)::bigint END;
  IF v_return_quantity72<0 OR(v_return_quantity72=0 AND coalesce(v_return_cost72,0)<>0)OR(v_return_cost72 IS NOT NULL AND v_return_cost72<0)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Riwayat pemulihan lot retur tidak cocok dengan pengeluaran asal';END IF;
  IF v_return_quantity72>0 THEN answer:=answer||jsonb_build_array(jsonb_build_object('lot_id',r.lot_id,'quantity_base',trim_scale(v_return_quantity72)::text,'operational_cost_minor',v_return_cost72::text));END IF;
 END LOOP;
 RETURN answer;
END $$;

CREATE FUNCTION lajur._cerminkan_lot72(t uuid,m text,event uuid,k text,p_expected jsonb,p_allocations jsonb DEFAULT NULL,p_output_costs jsonb DEFAULT NULL)RETURNS uuid
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE policy lajur.kebijakan_lot72%ROWTYPE;book lajur.kebijakan_biaya_stok%ROWTYPE;known lajur.peristiwa_lot72%ROWTYPE;original lajur.peristiwa_lot72%ROWTYPE;
 s jsonb;old_source jsonb;mirror_kind text;historical boolean:=false;return_unknown boolean;eid uuid;request_id uuid;a uuid;principal_oid oid;payload jsonb;fp text;original_id uuid;pair jsonb;pairs jsonb;lock_key bigint;
 raw record;r record;v_mirror_balance72 jsonb;v_mirror_item72 jsonb;selected jsonb;basis jsonb:='[]';state jsonb:='{}';server_rows jsonb:='[]';requested_rows jsonb:='[]';plan jsonb;
 planned jsonb:='[]';newlots jsonb:='[]';links jsonb:='[]';outputs jsonb:='[]';result_outputs jsonb;output jsonb;conversion_snapshot jsonb;conversion_payload jsonb;conversion_outputs jsonb;v_mirror_output_quantity72 numeric;
 v_mirror_warehouse72 uuid;v_mirror_product72 uuid;lot uuid;source_index integer;material_index integer:=0;row_index integer:=0;positive_index integer;
 needed numeric;v_mirror_take72 numeric;available numeric;cost bigint;part bigint;material_total numeric:=0;material_known boolean:=true;process bigint;
 cache_key text;direction text;counter integer:=0;source_key text;outgoing_event uuid;outgoing_module text;outgoing_key text;outgoing_source integer;remaining jsonb;
 return_item lajur.item_retur_penjualan47%ROWTYPE;delivery lajur.sumber_penyerahan47%ROWTYPE;source_event lajur.peristiwa_lot72%ROWTYPE;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT v_mirror_product72,a FROM lajur.konteks();
 IF t IS NULL OR t IS DISTINCT FROM v_mirror_product72 THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Cermin lot di luar konteks perusahaan';END IF;
 -- Auxiliary-only locks. Canonical caller must acquire its complete stock lock
 -- set first, including both legs of a correction, before entering this helper.
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/lot72/company/'||t::text,72));
 SELECT *INTO STRICT policy FROM lajur.kebijakan_lot72 z WHERE z.perusahaan_id=t ORDER BY z.versi DESC LIMIT 1 FOR SHARE;
 SELECT *INTO STRICT book FROM lajur.kebijakan_biaya_stok z WHERE z.perusahaan_id=t;
 IF policy.manifest->>'contract'IS DISTINCT FROM'physical-lots72-v1'OR policy.manifest->>'scope'IS DISTINCT FROM'company'
 OR policy.manifest->>'book_method'IS DISTINCT FROM book.metode OR policy.manifest->>'book_policy_id'IS DISTINCT FROM book.id::text
 OR policy.manifest->>'default_outgoing'IS DISTINCT FROM'physical_fifo_origin'OR book.metode NOT IN('FIFO','AVERAGE')THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kebijakan lot belum aktif atau tidak kompatibel dengan metode buku';END IF;
 s:=lajur._sumber_kanonis_lot72(t,m,event,k,p_expected);eid:=lajur._id_event_kanonis_lot72(t,m,event,k);
 mirror_kind:=s->>'event_kind';
 request_id:=md5('lajur/lot72/request/'||eid::text)::uuid;
 IF request_id=eid THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas permintaan lot bertabrakan';END IF;
 payload:=jsonb_build_object('contract','physical-mirror72-v1','source_hash',s->>'source_hash','policy_id',policy.id,'policy_version',policy.versi,
  'allocations',p_allocations,'output_costs',p_output_costs,'revision_contract','distinct-events-per-warehouse-lot-v1',
  'allocation_mode',CASE WHEN m='conversion'AND p_allocations IS NULL THEN'legacy_physical_fifo_origin'WHEN m='conversion'THEN'explicit_lots'ELSE'physical_fifo_origin'END);
 SELECT *INTO known FROM lajur.peristiwa_lot72 e WHERE(e.perusahaan_id,e.id)=(t,eid);
 IF FOUND THEN
  IF known.payload-ARRAY['return_origins','material_operational_cost_minor','output_plan','canonical_original_leg_id','canonical_original_kind','historical_reason','source_book_groups']::text[] IS DISTINCT FROM payload
   OR known.sumber IS DISTINCT FROM s->'items'OR known.event_kanonis IS DISTINCT FROM event OR known.jenis_kaki IS DISTINCT FROM k THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Peristiwa lot sudah ada dengan sumber atau pilihan berbeda';END IF;
  PERFORM lajur._bukti_sumber_kanonis_lot72(eid,p_expected);RETURN eid;
 END IF;
 -- CURRENT_TIMESTAMP on old canonical tables can predate a lazily-created
 -- policy's clock_timestamp within this SAME transaction. Use source frontiers,
 -- never a timestamp comparison that rejects that first legitimate insertion.
 -- Activation is not an accounting date cutoff. Existing per-pair canonical
 -- date/period guards and actual known-lot birth dates remain authoritative.
 IF(m<>'opening'AND(s->>'stock_ordinal')::bigint<=policy.frontier)
 OR(m='opening'AND(jsonb_typeof(policy.manifest->'opening_source_ids')IS DISTINCT FROM'array'
  OR policy.manifest->'opening_source_ids'?event::text))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber sebelum aktivasi tidak diberi lot atau harga historis rekaan';END IF;
 SELECT coalesce(jsonb_agg(DISTINCT jsonb_build_object('warehouse_id',x->>'warehouse_id','product_id',x->>'product_id')),'[]')INTO pairs FROM jsonb_array_elements(s->'items')x;
 FOR lock_key IN SELECT DISTINCT hashtextextended('lajur/lot72/pair/'||t::text||'/'||(x->>'warehouse_id')||'/'||(x->>'product_id'),72)
  FROM jsonb_array_elements(pairs)x ORDER BY 1 LOOP PERFORM pg_advisory_xact_lock(lock_key);END LOOP;
 -- Even cancelling movements cannot hide a missing source adapter by netting
 -- quantities to zero. Every post-frontier prior canonical ordinal needs a mirror.
 IF EXISTS(SELECT FROM lajur.peristiwa_stok c JOIN jsonb_array_elements(pairs)x ON(c.gudang_id::text,c.produk_id::text)=(x->>'warehouse_id',x->>'product_id')
  WHERE c.perusahaan_id=t AND c.kelas_urutan=1 AND c.ordinal_fisik>policy.frontier AND c.ordinal_fisik<(s->>'stock_ordinal')::bigint
  AND NOT EXISTS(SELECT FROM lajur.peristiwa_lot72 e WHERE e.perusahaan_id=t AND e.event_kanonis=c.dokumen_id AND e.ordinal_stok=c.ordinal_fisik))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada sumber stok setelah aktivasi yang belum dicerminkan; urutkan adapter terlebih dahulu';END IF;
 IF EXISTS(SELECT FROM lajur.baris_lot72 b JOIN lajur.peristiwa_lot72 e ON(e.perusahaan_id,e.id)=(b.perusahaan_id,b.event_id)
  JOIN jsonb_array_elements(pairs)x ON(b.gudang_id::text,b.produk_id::text)=(x->>'warehouse_id',x->>'product_id')
  WHERE b.perusahaan_id=t AND e.ordinal_stok>(s->>'stock_ordinal')::bigint AND m<>'opening')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Cermin lot harus mengikuti urutan kanonis, bukan menyisip ke histori';END IF;
 IF mirror_kind='inverse'THEN
  IF p_allocations IS NOT NULL OR p_output_costs IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pembalik tidak menerima pilihan lot atau nilai pengganti';END IF;
  original_id:=lajur._id_event_kanonis_lot72(t,m,(s->>'original_leg_id')::uuid,s->>'original_kind');
  SELECT *INTO original FROM lajur.peristiwa_lot72 e WHERE(e.perusahaan_id,e.id)=(t,original_id);
  IF NOT FOUND THEN
   old_source:=lajur._sumber_kanonis_lot72(t,m,(s->>'original_leg_id')::uuid,s->>'original_kind',p_expected);
   IF (CASE WHEN m='opening'THEN jsonb_typeof(policy.manifest->'opening_source_ids')IS DISTINCT FROM'array'
      OR NOT(policy.manifest->'opening_source_ids'?(s->>'original_leg_id'))
     ELSE(old_source->>'stock_ordinal')::bigint>policy.frontier END) THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Asal pascaaktivasi belum dicerminkan; tidak boleh dijadikan histori tidak dikenal';END IF;
   historical:=true;mirror_kind:='historical_inverse';
   payload:=payload||jsonb_build_object('canonical_original_leg_id',s->>'original_leg_id','canonical_original_kind',s->>'original_kind',
    'historical_reason','original_prefrontier_without_physical_allocations','source_book_groups',s->'book_groups');
  END IF;
 END IF;
 IF mirror_kind='inverse'THEN
  IF original.kebijakan_id<>policy.id OR EXISTS(SELECT FROM lajur.peristiwa_lot72 e WHERE(e.perusahaan_id,e.asal_id)=(t,original_id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Asal pembalik lot tidak kompatibel atau sudah dibalik';END IF;
  -- Canonical costing29 guards remain in the pinned canonical writer. This
  -- additional physical guard never replaces or bypasses those book guards.
  IF EXISTS(SELECT FROM lajur.baris_lot72 later JOIN lajur.peristiwa_lot72 e ON(e.perusahaan_id,e.id)=(later.perusahaan_id,later.event_id)
   WHERE later.perusahaan_id=t AND e.ordinal_stok>original.ordinal_stok AND EXISTS(SELECT FROM lajur.baris_lot72 produced
    WHERE(produced.perusahaan_id,produced.event_id,produced.lot_id)=(t,original_id,later.lot_id)AND produced.perubahan_jumlah>0)
   GROUP BY later.lot_id,later.gudang_id HAVING sum(later.perubahan_jumlah)<>0 OR coalesce(sum(later.perubahan_biaya_batch::numeric),0)<>0)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Lot hasil memiliki pemakaian lanjutan; balik turunan dahulu';END IF;
  FOR r IN SELECT b.*,x->>'source_item_key'key FROM lajur.baris_lot72 b CROSS JOIN LATERAL(SELECT original.sumber->(b.sumber_ordinal-1)x)y
   WHERE(b.perusahaan_id,b.event_id)=(t,original_id)ORDER BY b.ordinal LOOP
   SELECT ordinality::integer INTO STRICT source_index FROM jsonb_array_elements(s->'items')WITH ORDINALITY WHERE value->>'source_item_key'=r.key;
   IF r.perubahan_jumlah>0 THEN
    SELECT coalesce(sum(b.perubahan_jumlah),0)INTO available FROM lajur.baris_lot72 b WHERE(b.perusahaan_id,b.lot_id,b.gudang_id)=(t,r.lot_id,r.gudang_id);
    IF available<r.perubahan_jumlah THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo lot hasil tidak cukup untuk pembalik';END IF;
   END IF;
   planned:=planned||jsonb_build_array(jsonb_build_object('source_ordinal',source_index,'lot_id',r.lot_id,'product_id',r.produk_id,'warehouse_id',r.gudang_id,
    'quantity_change',(-r.perubahan_jumlah)::text,'cost_change',(-r.perubahan_biaya_batch)::text));
  END LOOP;
 ELSE
  -- Only legacy canonical callers may omit allocations. The NEW API façade
  -- must require them before reaching this private compatibility helper.
  IF m='conversion'AND NOT historical AND p_allocations IS NOT NULL THEN
   IF jsonb_typeof(p_allocations)IS DISTINCT FROM'array' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Konversi baru memerlukan pilihan lot eksplisit per bahan aktual';END IF;
   FOR raw IN SELECT value x,ordinality::integer i FROM jsonb_array_elements(s->'items')WITH ORDINALITY WHERE value->>'direction'='out' LOOP
    material_index:=material_index+1;v_mirror_item72:=raw.x;
    SELECT value INTO STRICT selected FROM jsonb_array_elements(p_allocations)WHERE value->>'source_item_key'=v_mirror_item72->>'source_item_key';
    IF selected-ARRAY['source_item_key','lots']::text[]<>'{}'::jsonb OR jsonb_typeof(selected->'lots')IS DISTINCT FROM'array'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bentuk pilihan lot bahan tidak sesuai';END IF;
    server_rows:=server_rows||jsonb_build_array(jsonb_build_object('ordinal',material_index,'source_ordinal',raw.i,'source_item_key',v_mirror_item72->>'source_item_key','product_id',v_mirror_item72->>'product_id','warehouse_id',v_mirror_item72->>'warehouse_id','unit','base','quantity',v_mirror_item72->>'quantity_base','quantity_base',v_mirror_item72->>'quantity_base'));
    requested_rows:=requested_rows||jsonb_build_array(jsonb_build_object('product_id',v_mirror_item72->>'product_id','unit','base','quantity',v_mirror_item72->>'quantity_base','lots',selected->'lots'));
   END LOOP;
   IF jsonb_array_length(p_allocations)<>material_index THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah baris pilihan lot berbeda dari bahan aktual';END IF;
   FOR pair IN SELECT DISTINCT jsonb_build_object('warehouse_id',x->>'warehouse_id','product_id',x->>'product_id')FROM jsonb_array_elements(server_rows)x LOOP
    basis:=basis||lajur._basis_cermin_lot72(t,(pair->>'warehouse_id')::uuid,(pair->>'product_id')::uuid,(s->>'date')::date,(s->>'stock_ordinal')::bigint);
   END LOOP;
   plan:=lajur._rencana_bahan_lot72(server_rows,requested_rows,basis);
   material_total:=(plan->>'material_operational_cost_minor')::numeric;material_known:=material_total IS NOT NULL;
   FOR v_mirror_item72 IN SELECT value FROM jsonb_array_elements(plan->'materials')LOOP
    FOR v_mirror_balance72 IN SELECT value FROM jsonb_array_elements(v_mirror_item72->'lots')LOOP
     planned:=planned||jsonb_build_array(jsonb_build_object('source_ordinal',(v_mirror_item72->>'source_ordinal')::integer,'lot_id',v_mirror_balance72->>'lot_id','product_id',v_mirror_item72->>'product_id','warehouse_id',v_mirror_item72->>'warehouse_id',
      'quantity_change',(-(v_mirror_balance72->>'quantity_base')::numeric)::text,'cost_change',(-(v_mirror_balance72->>'operational_cost_minor')::bigint)::text));
    END LOOP;
   END LOOP;
  ELSE
   IF p_allocations IS NOT NULL OR p_output_costs IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilihan bahan/hasil hanya berlaku pada konversi baru dengan alokasi eksplisit';END IF;
   -- Default physical FIFO, independent of FIFO/AVERAGE financial allocation.
   FOR raw IN SELECT value x,ordinality::integer i FROM jsonb_array_elements(s->'items')WITH ORDINALITY WHERE value->>'direction'='out' LOOP
    v_mirror_item72:=raw.x;v_mirror_warehouse72:=(v_mirror_item72->>'warehouse_id')::uuid;v_mirror_product72:=(v_mirror_item72->>'product_id')::uuid;needed:=(v_mirror_item72->>'quantity_base')::numeric;
    basis:=lajur._basis_cermin_lot72(t,v_mirror_warehouse72,v_mirror_product72,(s->>'date')::date,CASE WHEN m='opening'THEN NULL ELSE(s->>'stock_ordinal')::bigint END);
    IF historical THEN
     SELECT coalesce(jsonb_agg(z ORDER BY(z->>'origin_stock_ordinal')::bigint,z->>'lot_id'),'[]')INTO basis FROM jsonb_array_elements(basis)z
      JOIN lajur.lot_fisik72 l ON(l.perusahaan_id,l.id)=(t,(z->>'lot_id')::uuid)
      JOIN lajur.peristiwa_lot72 origin ON(origin.perusahaan_id,origin.id)=(l.perusahaan_id,l.sumber_event)
      WHERE l.jenis='unidentified'AND origin.modul_kanonis='activation'AND origin.kebijakan_id=policy.id;
    END IF;
    FOR v_mirror_balance72 IN SELECT value FROM jsonb_array_elements(basis)LOOP
     cache_key:=v_mirror_warehouse72::text||'/'||(v_mirror_balance72->>'lot_id');
     IF NOT state?cache_key THEN state:=state||jsonb_build_object(cache_key,v_mirror_balance72);END IF;
     selected:=state->cache_key;available:=(selected->>'available_quantity_base')::numeric;
     IF available=0 THEN CONTINUE;END IF;
     v_mirror_take72:=least(needed,available);cost:=(selected->>'operational_cost_minor')::bigint;part:=lajur._biaya_bagian_lot72(available,cost,v_mirror_take72);
     planned:=planned||jsonb_build_array(jsonb_build_object('source_ordinal',raw.i,'lot_id',v_mirror_balance72->>'lot_id','product_id',v_mirror_product72,'warehouse_id',v_mirror_warehouse72,'quantity_change',(-v_mirror_take72)::text,'cost_change',(-part)::text));
     state:=jsonb_set(state,ARRAY[cache_key],selected||jsonb_build_object('available_quantity_base',trim_scale(available-v_mirror_take72)::text,'operational_cost_minor',(cost-part)::text));
     IF m='conversion'AND NOT historical THEN
      IF part IS NULL THEN material_known:=false;ELSE material_total:=material_total+part;END IF;
      IF material_total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Biaya batch bahan legacy melebihi batas';END IF;
     END IF;
     needed:=needed-v_mirror_take72;IF needed=0 THEN EXIT;END IF;
    END LOOP;
    IF needed<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sisa lot fisik tidak cukup; sumber sebelumnya belum dicerminkan atau tanggal tidak cocok';END IF;
   END LOOP;
  END IF;
  IF historical THEN
   FOR raw IN SELECT value x,ordinality::integer i FROM jsonb_array_elements(s->'items')WITH ORDINALITY WHERE value->>'direction'='in' LOOP
    output:=raw.x;cost:=lajur._nilai_lot72(output->'book_minor');
    lot:=md5('lajur/lot72/historical-restore/'||eid::text||'/'||(output->>'source_item_key'))::uuid;
    newlots:=newlots||jsonb_build_array(jsonb_build_object('id',lot,'product_id',output->>'product_id','kind',CASE WHEN cost IS NULL THEN'unidentified'ELSE'incoming'END,
     'quantity_base',output->>'quantity_base','book_minor',cost::text,'operational_cost_minor',NULL,'label','Pemulihan histori · asal lot belum ditentukan'));
    planned:=planned||jsonb_build_array(jsonb_build_object('source_ordinal',raw.i,'lot_id',lot,'product_id',output->>'product_id','warehouse_id',output->>'warehouse_id','quantity_change',output->>'quantity_base','cost_change',NULL));
   END LOOP;
  ELSIF m='transfer'THEN
   SELECT ordinality::integer,value INTO STRICT positive_index,output FROM jsonb_array_elements(s->'items')WITH ORDINALITY WHERE value->>'direction'='in';
   FOR v_mirror_item72 IN SELECT value FROM jsonb_array_elements(planned)WHERE(value->>'quantity_change')::numeric<0 LOOP
    planned:=planned||jsonb_build_array(jsonb_build_object('source_ordinal',positive_index,'lot_id',v_mirror_item72->>'lot_id','product_id',v_mirror_item72->>'product_id','warehouse_id',output->>'warehouse_id',
     'quantity_change',(-(v_mirror_item72->>'quantity_change')::numeric)::text,'cost_change',(-(v_mirror_item72->>'cost_change')::bigint)::text));
   END LOOP;
  ELSIF m='conversion'THEN
   SELECT k72.snapshot,k72.payload,(k72.snapshot->>'total_biaya')::bigint INTO STRICT conversion_snapshot,conversion_payload,process
    FROM lajur.konversi_produk k72 WHERE(k72.perusahaan_id,k72.id)=(t,event);
   IF conversion_snapshot?'semua_hasil'THEN
    conversion_outputs:=conversion_snapshot->'semua_hasil';
   ELSE
    -- The still-public single-output29 writer retains its canonical `hasil`
    -- snapshot. Do not confuse a missing/malformed multi-output set with it.
    IF conversion_payload?'kontrak'OR conversion_snapshot?'hasil_samping'
    OR jsonb_typeof(conversion_snapshot->'hasil')IS DISTINCT FROM'object'THEN
     RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Daftar hasil konversi kanonis tidak lengkap';END IF;
    conversion_outputs:=jsonb_build_array((conversion_snapshot->'hasil')||jsonb_build_object('urutan_hasil',0));
   END IF;
   IF jsonb_typeof(conversion_outputs)IS DISTINCT FROM'array'OR jsonb_array_length(conversion_outputs)NOT BETWEEN 1 AND 21 THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Daftar hasil konversi kanonis tidak sesuai';END IF;
   -- The canonical snapshot retains explicit zero/zero byproducts, while stock
   -- items intentionally omit them. Validate the same complete output set as
   -- preview; a zero output has no canonical source row or physical lot row.
   FOR raw IN SELECT value x,ordinality::integer i FROM jsonb_array_elements(conversion_outputs)WITH ORDINALITY LOOP
    v_mirror_output_quantity72:=lajur._jumlah_lot72(raw.x->>'jumlah_dasar',true);
    IF(raw.x->>'urutan_hasil')::integer IS DISTINCT FROM raw.i-1 THEN
     RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Urutan hasil konversi tidak cocok dengan snapshot kanonis';END IF;
    SELECT value||jsonb_build_object('source_ordinal',ordinality::integer)INTO output
     FROM jsonb_array_elements(s->'items')WITH ORDINALITY
     WHERE value->>'direction'='in'AND(value->'origin'->>'canonical_item_ordinal')::integer=20+raw.i;
    IF v_mirror_output_quantity72=0 THEN
     IF raw.i=1 OR(raw.x->>'nilai')::bigint IS DISTINCT FROM 0 OR output IS NOT NULL THEN
      RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hasil nol harus tanpa nilai atau baris stok kanonis';END IF;
     output:=jsonb_build_object('source_ordinal',NULL,'source_item_key','output:'||(20+raw.i),
      'product_id',raw.x->>'produk','warehouse_id',s->'items'->0->>'warehouse_id','quantity_base','0','book_minor','0');
    ELSE
     IF output IS NULL OR output->>'product_id'IS DISTINCT FROM raw.x->>'produk'
     OR(output->>'quantity_base')::numeric IS DISTINCT FROM v_mirror_output_quantity72
     OR(output->>'book_minor')::bigint IS DISTINCT FROM(raw.x->>'nilai')::bigint THEN
      RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hasil positif tidak cocok dengan baris stok kanonis';END IF;
     output:=jsonb_build_object('source_ordinal',output->'source_ordinal','source_item_key',output->>'source_item_key',
      'product_id',output->>'product_id','warehouse_id',output->>'warehouse_id','quantity_base',output->>'quantity_base','book_minor',output->>'book_minor');
    END IF;
    outputs:=outputs||jsonb_build_array(output||jsonb_build_object('role',CASE raw.i WHEN 1 THEN'main'ELSE'byproduct'END));
   END LOOP;
   result_outputs:=lajur._rencana_hasil_lot72(outputs,CASE WHEN material_known THEN material_total::bigint END,process,p_output_costs);
   FOR output IN SELECT value FROM jsonb_array_elements(result_outputs->'outputs')WHERE(value->>'quantity_base')::numeric>0 LOOP
    lot:=md5('lajur/lot72/lot/'||eid::text||'/'||(output->>'source_item_key'))::uuid;
    newlots:=newlots||jsonb_build_array(jsonb_build_object('id',lot,'product_id',output->>'product_id','kind','conversion','quantity_base',output->>'quantity_base','book_minor',output->>'book_minor','operational_cost_minor',output->>'operational_cost_minor'));
    planned:=planned||jsonb_build_array(jsonb_build_object('source_ordinal',(output->>'source_ordinal')::integer,'lot_id',lot,'product_id',output->>'product_id','warehouse_id',output->>'warehouse_id',
     'quantity_change',output->>'quantity_base','cost_change',output->>'operational_cost_minor'));
   END LOOP;
  ELSIF m='sales_return'THEN
   FOR raw IN SELECT value x,ordinality::integer i FROM jsonb_array_elements(s->'items')WITH ORDINALITY LOOP
    SELECT *INTO STRICT return_item FROM lajur.item_retur_penjualan47 WHERE(perusahaan_id,peristiwa_id,id)=(t,event,(raw.x->'origin'->>'raw_item_id')::uuid);
    SELECT *INTO STRICT delivery FROM lajur.sumber_penyerahan47 WHERE(perusahaan_id,id)=(t,return_item.sumber_penyerahan_id);
    IF delivery.legacy_pengiriman46_id IS NOT NULL THEN
     outgoing_module:='shipment';outgoing_event:=delivery.legacy_pengiriman46_id;
     SELECT'shipment:'||item_id::text INTO STRICT outgoing_key FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(t,outgoing_event);
    ELSIF delivery.legacy_faktur31_id IS NOT NULL THEN outgoing_module:='sale';outgoing_event:=delivery.legacy_faktur31_id;outgoing_key:='sale31:'||delivery.legacy_item31_urutan;
    ELSIF delivery.tagihan_peristiwa_id IS NOT NULL THEN outgoing_module:='sale';outgoing_event:=delivery.tagihan_peristiwa_id;outgoing_key:='physical51:'||delivery.tagihan_item_id::text;
    ELSE RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Asal fisik retur belum mendukung lot; tidak membuat asal rekaan';END IF;
    original_id:=lajur._id_event_kanonis_lot72(t,outgoing_module,outgoing_event,'keluar');
    return_unknown:=false;
    SELECT *INTO source_event FROM lajur.peristiwa_lot72 WHERE(perusahaan_id,id)=(t,original_id);
    IF NOT FOUND THEN
     old_source:=lajur._sumber_kanonis_lot72(t,outgoing_module,outgoing_event,'keluar',p_expected);
     IF(old_source->>'stock_ordinal')::bigint>policy.frontier THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengeluaran pascaaktivasi belum dicerminkan; bukan histori tanpa lot';END IF;
     return_unknown:=true;
     SELECT ordinality::integer INTO STRICT outgoing_source FROM jsonb_array_elements(old_source->'items')WITH ORDINALITY WHERE value->>'source_item_key'=outgoing_key;
    ELSE
     IF source_event.kebijakan_id<>policy.id THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi kebijakan asal retur belum kompatibel';END IF;
     SELECT ordinality::integer INTO STRICT outgoing_source FROM jsonb_array_elements(source_event.sumber)WITH ORDINALITY WHERE value->>'source_item_key'=outgoing_key;
     SELECT EXISTS(SELECT FROM lajur.peristiwa_lot72 e CROSS JOIN LATERAL jsonb_array_elements(coalesce(e.payload->'return_origins','[]'))z
      WHERE e.perusahaan_id=t AND z->>'origin_event_id'=original_id::text AND(z->>'origin_source_ordinal')::integer=outgoing_source AND z->>'unknown_mapping'='true')INTO return_unknown;
    END IF;
    IF NOT EXISTS(SELECT FROM lajur.dokumen_biaya_stok c WHERE(c.perusahaan_id,c.id,c.dokumen_id)=(t,return_item.dokumen_biaya_asal_id,outgoing_event)
     AND c.modul=CASE outgoing_module WHEN'shipment'THEN'pengiriman'ELSE CASE WHEN delivery.legacy_faktur31_id IS NOT NULL THEN'penjualan'ELSE'tagihan47'END END)THEN
     RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Provenance biaya retur tidak terikat pengeluaran kanonis yang dipilih';END IF;
    IF EXISTS(SELECT FROM lajur.peristiwa_lot72 WHERE(perusahaan_id,asal_id)=(t,original_id))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber pengeluaran lot sudah dibalik';END IF;
    needed:=(raw.x->>'quantity_base')::numeric;
    IF NOT return_unknown THEN
     remaining:=lajur._sisa_asal_retur_lot72(t,original_id,outgoing_source);
     IF jsonb_array_length(remaining)>1 AND needed IS DISTINCT FROM(SELECT sum((z->>'quantity_base')::numeric)FROM jsonb_array_elements(remaining)z)THEN return_unknown:=true;END IF;
    END IF;
    links:=links||jsonb_build_array(jsonb_build_object('source_ordinal',raw.i,'origin_event_id',original_id,'origin_source_ordinal',outgoing_source,
     'canonical_original_module',outgoing_module,'canonical_original_leg_id',outgoing_event,'canonical_original_kind','keluar','canonical_original_item_key',outgoing_key,
     'quantity_base',trim_scale(needed)::text,'unknown_mapping',return_unknown));
    IF return_unknown THEN
     cost:=lajur._nilai_lot72(raw.x->'book_minor');
     IF cost IS NULL OR cost IS DISTINCT FROM return_item.hpp_minor THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Retur tanpa asal lot tetap memerlukan nilai buku kanonis yang benar';END IF;
     lot:=md5('lajur/lot72/unidentified-return/'||eid::text||'/'||(raw.x->>'source_item_key'))::uuid;
     newlots:=newlots||jsonb_build_array(jsonb_build_object('id',lot,'product_id',raw.x->>'product_id','kind','incoming','quantity_base',trim_scale(needed)::text,
      'book_minor',cost::text,'operational_cost_minor',NULL,'label','Retur · asal lot belum ditentukan'));
     planned:=planned||jsonb_build_array(jsonb_build_object('source_ordinal',raw.i,'lot_id',lot,'product_id',raw.x->>'product_id','warehouse_id',raw.x->>'warehouse_id','quantity_change',trim_scale(needed)::text,'cost_change',NULL));
     CONTINUE;
    END IF;
    FOR v_mirror_balance72 IN SELECT value FROM jsonb_array_elements(remaining)LOOP
     available:=(v_mirror_balance72->>'quantity_base')::numeric;v_mirror_take72:=least(needed,available);IF v_mirror_take72=0 THEN EXIT;END IF;
     part:=lajur._biaya_bagian_lot72(available,(v_mirror_balance72->>'operational_cost_minor')::bigint,v_mirror_take72);
     planned:=planned||jsonb_build_array(jsonb_build_object('source_ordinal',raw.i,'lot_id',v_mirror_balance72->>'lot_id','product_id',raw.x->>'product_id','warehouse_id',raw.x->>'warehouse_id','quantity_change',v_mirror_take72::text,'cost_change',part::text));needed:=needed-v_mirror_take72;
    END LOOP;
    IF needed<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Retur melebihi sisa alokasi lot asal';END IF;
   END LOOP;
  ELSIF m IN('opening','purchase','receiving')THEN
   FOR raw IN SELECT value x,ordinality::integer i FROM jsonb_array_elements(s->'items')WITH ORDINALITY WHERE value->>'direction'='in' LOOP
    output:=raw.x;cost:=lajur._nilai_lot72(output->'book_minor');
    IF cost IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Lot masuk baru memerlukan biaya kanonis yang diketahui';END IF;
    lot:=md5('lajur/lot72/lot/'||eid::text||'/'||(output->>'source_item_key'))::uuid;
    newlots:=newlots||jsonb_build_array(jsonb_build_object('id',lot,'product_id',output->>'product_id','kind','incoming','quantity_base',output->>'quantity_base','book_minor',cost::text,'operational_cost_minor',cost::text));
    planned:=planned||jsonb_build_array(jsonb_build_object('source_ordinal',raw.i,'lot_id',lot,'product_id',output->>'product_id','warehouse_id',output->>'warehouse_id','quantity_change',output->>'quantity_base','cost_change',cost::text));
   END LOOP;
  ELSIF EXISTS(SELECT FROM jsonb_array_elements(s->'items')x WHERE x->>'direction'='in')THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Adapter lot masuk jenis ini belum tersedia';
  END IF;
 END IF;
 IF jsonb_array_length(planned)NOT BETWEEN 1 AND 1000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah baris cermin lot di luar batas';END IF;
 -- Per-lot availability, not just per-SKU parity: several rows may use the
 -- same lot. Validate their combined effect before appending immutable facts.
 IF EXISTS(WITH changes AS(
  SELECT(x->>'lot_id')::uuid l,(x->>'warehouse_id')::uuid g,sum((x->>'quantity_change')::numeric)q,
   CASE WHEN bool_and(x->>'cost_change'IS NOT NULL)THEN sum((x->>'cost_change')::numeric)END v
  FROM jsonb_array_elements(planned)x GROUP BY 1,2),before AS(
  SELECT c.l,c.g,c.q dq,c.v dv,coalesce(sum(b.perubahan_jumlah),0)q,
   CASE WHEN count(b.event_id)=0 THEN 0 WHEN bool_and(b.perubahan_biaya_batch IS NOT NULL)THEN sum(b.perubahan_biaya_batch::numeric)END v
  FROM changes c LEFT JOIN lajur.baris_lot72 b ON(b.perusahaan_id,b.lot_id,b.gudang_id)=(t,c.l,c.g)GROUP BY c.l,c.g,c.q,c.v)
  SELECT FROM before WHERE q+dq<0 OR q+dq>1000000000 OR(v IS NOT NULL AND dv IS NOT NULL AND(v+dv<0 OR(q+dq=0 AND v+dv<>0))))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah gabungan atau sisa biaya lot tidak cukup untuk seluruh alokasi';END IF;
 payload:=payload||jsonb_build_object('return_origins',links,'material_operational_cost_minor',CASE WHEN m='conversion'AND NOT historical AND material_known THEN material_total::bigint::text END,'output_plan',result_outputs);
 fp:=lajur._hash_sumber_lot72(payload||jsonb_build_object('source',s,'rows',planned,'new_lots',newlots));
 SELECT oid INTO STRICT principal_oid FROM pg_roles WHERE rolname=session_user;
 -- Publish one complete immutable fact batch in ONE SQL statement. When a
 -- legacy source queue is flushed by SET CONSTRAINTS ALL IMMEDIATE, immediate
 -- AFTER constraints must see the parent, new lots and allocation rows together.
 -- No constraint is deferred/disabled here; the same structural proof runs at
 -- statement end in either constraint mode. Canonical stock/journal stay intact.
 WITH parent_event AS(
  INSERT INTO lajur.peristiwa_lot72(perusahaan_id,id,kebijakan_id,permintaan_id,dokumen_id,modul_kanonis,event_kanonis,jenis_kaki,ordinal_stok,jenis,tanggal,asal_id,pengguna_id,prinsipal,prinsipal_oid,fingerprint,payload,sumber)
  VALUES(t,eid,policy.id,request_id,(s->>'document_id')::uuid,m,event,k,(s->>'stock_ordinal')::bigint,mirror_kind,(s->>'date')::date,
   CASE WHEN mirror_kind='inverse'THEN original_id END,a,session_user,principal_oid,fp,payload,s->'items')
  RETURNING id
 ),created_lots AS(
  INSERT INTO lajur.lot_fisik72(perusahaan_id,id,produk_id,sumber_event,jenis,label,batch_pemasok,jumlah_asal,nilai_buku_asal,biaya_batch_asal)
  SELECT t,(x.value->>'id')::uuid,(x.value->>'product_id')::uuid,p.id,x.value->>'kind',coalesce(x.value->>'label','Lot '||left(eid::text,8)||' · '||left(x.value->>'id',8)),NULL,
   (x.value->>'quantity_base')::numeric,(x.value->>'book_minor')::bigint,(x.value->>'operational_cost_minor')::bigint
  FROM parent_event p CROSS JOIN jsonb_array_elements(newlots)x
  RETURNING id
 )
 INSERT INTO lajur.baris_lot72(perusahaan_id,event_id,ordinal,lot_id,produk_id,gudang_id,sumber_ordinal,perubahan_jumlah,perubahan_biaya_batch)
 SELECT t,p.id,x.ordinality::integer,(x.value->>'lot_id')::uuid,(x.value->>'product_id')::uuid,(x.value->>'warehouse_id')::uuid,(x.value->>'source_ordinal')::integer,
  (x.value->>'quantity_change')::numeric,(x.value->>'cost_change')::bigint
 FROM parent_event p CROSS JOIN(SELECT count(*)FROM created_lots)ready CROSS JOIN jsonb_array_elements(planned)WITH ORDINALITY x;
 PERFORM lajur._bukti_sumber_kanonis_lot72(eid,p_expected);
 PERFORM lajur._bukti_saldo_cermin_lot72(t,pairs,CASE WHEN m='opening'THEN NULL ELSE(s->>'stock_ordinal')::bigint END,
  CASE WHEN m='opening'THEN(s->'items'->0->'origin'->>'effective_order')::integer END);
 RETURN eid;
END $$;

REVOKE ALL ON FUNCTION lajur._basis_cermin_lot72(uuid,uuid,uuid,date,bigint),lajur._bukti_saldo_cermin_lot72(uuid,jsonb,bigint,integer),
 lajur._sisa_asal_retur_lot72(uuid,uuid,integer),lajur._cerminkan_lot72(uuid,text,uuid,text,jsonb,jsonb,jsonb)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
