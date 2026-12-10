-- PRIVATE READ-ONLY preview. No policy activation, request claim, stock/lot/
-- journal mutation, public facade, grant or installation marker.
SET LOCAL ROLE lajur_pilot_owner;

-- A physical-change key excludes stale/revalidated revision numbers, labels and
-- ordering within one lot picker. Changing only those is not a physical change.
CREATE FUNCTION lajur._pilihan_aktual_preview_lot72(p jsonb)RETURNS jsonb
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('materials',
  (SELECT coalesce(jsonb_agg(jsonb_build_object('ordinal',r.ordinality,'lots',
    (SELECT coalesce(jsonb_agg(jsonb_build_object('lot_id',l->>'lot_id','quantity_base',trim_scale((l->>'quantity_base')::numeric)::text)ORDER BY l->>'lot_id'),'[]')
      FROM jsonb_array_elements(r.value->'lots')l))ORDER BY r.ordinality),'[]')FROM jsonb_array_elements(p->'materials')WITH ORDINALITY r),
  'operational_basis',p->'operational_allocation'->>'basis',
  'operational_values',CASE WHEN coalesce(p->'operational_allocation','null'::jsonb)='null'::jsonb THEN NULL ELSE
   (SELECT coalesce(jsonb_agg(jsonb_build_object('product_id',v->>'product_id','amount_minor',v->>'amount_minor')ORDER BY v->>'product_id'),'[]')
    FROM jsonb_array_elements(p->'operational_allocation'->'side_values')v)END)
$$;

-- Absent policy is represented by EXACTLY the future activation's virtual IDs,
-- split sizes and quantities. This function does not persist that activation.
-- For correction, quantity/cost is before the active original event, while the
-- revision is the CURRENT count of aux events for the warehouse+lot pair.
CREATE FUNCTION lajur._basis_preview_lot72(t uuid,g uuid,p uuid,d date,p_policy jsonb,p_virtual boolean,p_before bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE result jsonb:='[]';pair jsonb;b jsonb;q numeric;part numeric;idx integer;eid uuid;lot uuid;rev bigint;
BEGIN
 IF t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Saldo pratinjau di luar perusahaan aktif';END IF;
 IF p_virtual THEN
  IF p_before IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Koreksi memerlukan catatan lot asal; basis virtual bukan alokasi histori';END IF;
  SELECT value INTO pair FROM jsonb_array_elements(p_policy->'pairs')WHERE(value->>'warehouse_id',value->>'product_id')=(g::text,p::text);
  IF pair IS NULL THEN RETURN result;END IF;
  IF(pair->>'last_stock_date')::date>d THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada aktivitas stok lebih baru; tanggal tidak digeser otomatis';END IF;
  q:=(pair->>'quantity_base')::numeric;idx:=0;
  WHILE q>0 LOOP
   idx:=idx+1;part:=least(q,1000000000);
   eid:=md5('lajur/physical-genesis72/'||(p_policy->>'policy_id')||'/'||g::text||'/'||p::text||'/'||idx)::uuid;
   lot:=md5('lajur/physical-genesis-lot72/'||eid::text)::uuid;
   result:=result||jsonb_build_array(jsonb_build_object('lot_id',lot,'product_id',p,'warehouse_id',g,'revision',1,
    'label','Saldo sebelum pencatatan lot','available_quantity_base',trim_scale(part)::text,'operational_cost_minor',NULL,'origin_stock_ordinal',0));
   q:=q-part;
  END LOOP;
  SELECT coalesce(jsonb_agg(value ORDER BY(value->>'origin_stock_ordinal')::bigint,value->>'lot_id'),'[]')INTO result FROM jsonb_array_elements(result);
 ELSE
  result:=lajur._basis_cermin_lot72(t,g,p,d,p_before);
  IF p_before IS NOT NULL THEN
   b:='[]';
   FOR pair IN SELECT value FROM jsonb_array_elements(result)LOOP
    SELECT count(DISTINCT event_id)INTO rev FROM lajur.baris_lot72 WHERE(perusahaan_id,gudang_id,lot_id)=(t,g,(pair->>'lot_id')::uuid);
    IF rev NOT BETWEEN 1 AND 1000000 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Revisi lot untuk koreksi tidak tersedia';END IF;
    b:=b||jsonb_build_array(pair||jsonb_build_object('revision',rev));
   END LOOP;
   result:=b;
  END IF;
 END IF;
 RETURN result;
END $$;

CREATE FUNCTION lajur._rencana_perintah_lot72(p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE command jsonb;input jsonb;mapped jsonb;replacement_input jsonb;book_snapshot jsonb;full_book jsonb;book_fp text;
 t uuid;a uuid;canonical_id uuid;correction_id uuid;original_aux uuid;before_ordinal bigint;cost_before bigint;
 prior lajur.versi_konversi_lot72%ROWTYPE;actual lajur.konversi_produk%ROWTYPE;book lajur.kebijakan_biaya_stok%ROWTYPE;physical lajur.kebijakan_lot72%ROWTYPE;
 source_policy jsonb;policy_body jsonb;virtual boolean;physical_change boolean:=false;day date;action text;
 basis jsonb:='[]';rows jsonb:='[]';requested jsonb;plan jsonb;output_plan jsonb;all_outputs jsonb:='[]';materials jsonb:='[]';outputs jsonb:='[]';journal jsonb:='[]';inverse jsonb:='[]';preview jsonb;
 v_preview_row72 record;allocation record;pair jsonb;v_preview_item72 jsonb;y jsonb;row_plan jsonb;lots jsonb;lot_snapshot jsonb;state jsonb:='{}';state_key text;v_preview_lot72 uuid;
 p uuid;g uuid;raw_book bigint;raw_operational bigint;process bigint;material_book bigint;book_total bigint;operational_total bigint;difference numeric;
 known boolean;material_total numeric:=0;lot_cost bigint;current_q numeric;part_q numeric;restored_q numeric;current_cost bigint;restored_cost bigint;revision bigint;fp text;
 sku text;product_name text;warehouse_choice jsonb;book_choice jsonb;message text;original_rows jsonb;
BEGIN
 command:=lajur._perintah_konversi_lot72(p_raw);
 SELECT perusahaan_id,pengguna_id INTO t,a FROM lajur._konteks_nonstok_kandidat();
 IF t IS NULL OR a IS NULL OR(command->>'company_id')::uuid IS DISTINCT FROM t
  OR NOT EXISTS(SELECT FROM lajur.keanggotaan k WHERE(k.perusahaan_id,k.pengguna_id)=(t,a)AND k.aktif AND k.peran='admin')THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Pratinjau memerlukan admin manusia pada perusahaan aktif';END IF;
 action:=command->>'action';
 SELECT *INTO book FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;
 IF NOT FOUND OR book.metode NOT IN('FIFO','AVERAGE')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aktifkan metode biaya buku FIFO atau rata-rata terlebih dahulu';END IF;
 SELECT *INTO physical FROM lajur.kebijakan_lot72 WHERE perusahaan_id=t ORDER BY versi DESC LIMIT 1;virtual:=NOT FOUND;
 IF virtual THEN
  policy_body:=lajur._basis_aktivasi_lot72(t);
  IF policy_body IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Basis aktivasi virtual lot tidak tersedia';END IF;
  source_policy:=jsonb_build_object('virtual',true,'physical_policy_id',policy_body->'policy_id','physical_policy_revision',1,'physical',policy_body);
 ELSE
  IF physical.manifest->>'contract'IS DISTINCT FROM'physical-lots72-v1'OR physical.manifest->>'scope'IS DISTINCT FROM'company'
   OR physical.manifest->>'book_policy_id'IS DISTINCT FROM book.id::text OR physical.manifest->>'book_method'IS DISTINCT FROM book.metode
   OR physical.manifest->>'default_outgoing'IS DISTINCT FROM'physical_fifo_origin'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kebijakan fisik dan biaya buku tidak kompatibel';END IF;
  policy_body:=physical.manifest;
  source_policy:=jsonb_build_object('virtual',false,'physical_policy_id',physical.id,'physical_policy_revision',physical.versi,'physical',physical.manifest);
 END IF;
 source_policy:=source_policy||jsonb_build_object('book',jsonb_build_object('id',book.id,'revision',1,'method',book.metode,'effective_date',book.tanggal));
 book_choice:=jsonb_build_object('id',book.id,'revision',1,'method',book.metode);
 IF EXISTS(SELECT FROM lajur.versi_konversi_lot72 v WHERE v.perusahaan_id=t AND(v.id=(command->>'event_id')::uuid OR v.permintaan_id=(command->>'request_id')::uuid))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah memiliki hasil; buka status pemulihan dan jangan membuat posting baru';END IF;
 IF action='create'THEN
  IF EXISTS(SELECT FROM lajur.dokumen_konversi_lot72 WHERE(perusahaan_id,id)=(t,(command->>'document_id')::uuid))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sudah ada; buka detail atau koreksi versi terakhir';END IF;
  canonical_id:=lajur._id_adaptor_lot72((command->>'event_id')::uuid,'create');
 ELSE
  SELECT *INTO prior FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,dokumen_id)=(t,(command->>'document_id')::uuid)ORDER BY revisi DESC LIMIT 1;
  IF NOT FOUND OR prior.revisi IS DISTINCT FROM(command->>'revision')::integer OR prior.aksi='delete'OR prior.canonical_id IS NULL THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi dokumen berubah atau sudah dihapus; buka detail terbaru';END IF;
  IF virtual THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Dokumen koreksi tidak mempunyai kebijakan lot asal; basis histori tidak dibuat dari pratinjau';END IF;
  SELECT *INTO STRICT actual FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(t,prior.canonical_id);
  correction_id:=lajur._id_adaptor_lot72((command->>'event_id')::uuid,'correction');
  IF action='update'THEN canonical_id:=lajur._id_koreksi_konversi33(correction_id,'pengganti');END IF;
  before_ordinal:=actual.ordinal;
  SELECT ordinal INTO STRICT cost_before FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg)=(t,'konversi',actual.id,'masuk');
  original_aux:=lajur._id_event_kanonis_lot72(t,'conversion',actual.id,'masuk');
  IF NOT EXISTS(SELECT FROM lajur.peristiwa_lot72 WHERE(perusahaan_id,id,event_kanonis,jenis)=(t,original_aux,actual.id,'conversion'))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi lot asal belum tersedia untuk koreksi yang aman';END IF;
 END IF;
 IF action='delete'THEN
  day:=actual.tanggal;g:=actual.gudang_id;
  PERFORM lajur.cek_identitas_stok26(t,ARRAY[correction_id],true);
  book_snapshot:=lajur._snapshot_aksi_konversi33(correction_id,actual.id,'hapus','{}'::jsonb,NULL,false);
  full_book:=actual.snapshot;
 ELSE
  input:=command->'input';mapped:=lajur._isian_konversi_lot72(input);day:=(mapped->>'tanggal')::date;g:=(mapped->>'gudang')::uuid;
  IF day>(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal konversi tidak boleh melewati hari ini di WIB';END IF;
  PERFORM lajur.cek_identitas_stok26(t,ARRAY[canonical_id],true);
  IF action='create'THEN
   full_book:=lajur.snapshot_konversi30(canonical_id,g,day,(mapped->>'produk')::uuid,(mapped->>'revisi')::integer,mapped->>'referensi',
    (mapped->>'jumlah')::numeric,mapped->>'satuan',mapped->'bahan',mapped->'biaya',mapped->'samping',mapped->>'dasar');
   book_snapshot:=full_book;
  ELSE
   IF(day,g,(mapped->>'produk')::uuid,(mapped->>'revisi')::integer)IS DISTINCT FROM(actual.tanggal,actual.gudang_id,actual.produk_id,actual.revisi_formula)THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi mempertahankan tanggal, gudang, produk dan versi formula asal';END IF;
   PERFORM lajur.cek_identitas_stok26(t,ARRAY[correction_id],true);
   PERFORM lajur._isian_konversi_lot72(prior.payload->'input');
   physical_change:=lajur._pilihan_aktual_preview_lot72(input)IS DISTINCT FROM lajur._pilihan_aktual_preview_lot72(prior.payload->'input');
   replacement_input:=jsonb_build_object('jumlah',mapped->'jumlah','satuan',mapped->'satuan','bahan',mapped->'bahan','biaya',mapped->'biaya',
    'samping',mapped->'samping','dasar',mapped->'dasar','referensi',mapped->'referensi');
   -- Six-argument PRIVATE canonical overload is supplied by root. Only this
   -- server comparison with the trusted prior sidecar can permit lot-only edits.
   book_snapshot:=lajur._snapshot_aksi_konversi33(correction_id,actual.id,'ubah',replacement_input,NULL,physical_change);
   full_book:=lajur._snapshot_konversi30(canonical_id,g,day,actual.produk_id,actual.revisi_formula,mapped->>'referensi',
    (mapped->>'jumlah')::numeric,mapped->>'satuan',mapped->'bahan',mapped->'biaya',mapped->'samping',mapped->>'dasar',before_ordinal,cost_before);
   IF lajur._dampak_konversi33(full_book)IS DISTINCT FROM book_snapshot->'pengganti'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot pengganti tidak cocok dengan kontrak koreksi kanonis';END IF;
  END IF;
 END IF;
 book_fp:=lajur._hash_sumber_lot72(book_snapshot);
 warehouse_choice:=jsonb_build_object('value',g,'label',(full_book->'gudang'->>'kode')||' · '||(full_book->'gudang'->>'nama'));
 IF warehouse_choice->>'label'IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot gudang tidak tersedia';END IF;
 material_book:=(full_book->>'total_bahan')::bigint;process:=(full_book->>'total_biaya')::bigint;book_total:=(full_book->>'total_hasil')::bigint;
 IF material_book IS NULL OR process IS NULL OR book_total IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Ringkasan biaya buku kanonis tidak lengkap';END IF;
 IF action<>'create'AND actual.jurnal_id IS NOT NULL THEN
  SELECT coalesce(jsonb_agg(jsonb_build_object('account',b.akun,'label',r.nama,'debit_minor',b.kredit::text,'credit_minor',b.debit::text)ORDER BY b.urutan),'[]')INTO inverse
   FROM lajur.baris_jurnal b JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)WHERE(b.perusahaan_id,b.jurnal_id)=(t,actual.jurnal_id);
 END IF;
 IF action<>'delete'THEN
  -- Both raw rows and aggregate book costs are canonical server snapshots.
  FOR v_preview_row72 IN SELECT value x,ordinality::integer n FROM jsonb_array_elements(full_book->'rincian_bahan')WITH ORDINALITY LOOP
   v_preview_item72:=v_preview_row72.x;
   IF(v_preview_item72->>'urutan')::integer IS DISTINCT FROM v_preview_row72.n THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Urutan bahan mentah kanonis tidak sesuai';END IF;
   rows:=rows||jsonb_build_array(jsonb_build_object('ordinal',v_preview_row72.n,'product_id',v_preview_item72->>'produk','warehouse_id',g,'unit',v_preview_item72->>'satuan',
    'quantity',v_preview_item72->>'jumlah','quantity_base',v_preview_item72->>'jumlah_dasar','ratio_source',v_preview_item72->>'rasio_satuan','ratio_base',v_preview_item72->>'rasio_dasar','snapshot',v_preview_item72));
  END LOOP;
  requested:=input->'materials';
  FOR pair IN SELECT DISTINCT jsonb_build_object('warehouse_id',g,'product_id',x->>'product_id')FROM jsonb_array_elements(rows)x WHERE(x->>'quantity_base')::numeric>0 LOOP
   basis:=basis||lajur._basis_preview_lot72(t,g,(pair->>'product_id')::uuid,day,policy_body,virtual,before_ordinal);
  END LOOP;
  plan:=lajur._rencana_bahan_lot72(rows,requested,basis);
  FOR v_preview_item72 IN SELECT value FROM jsonb_array_elements(plan->'materials')LOOP
   y:=v_preview_item72->'snapshot';
   SELECT CASE WHEN(v_preview_item72->>'quantity_base')::numeric=0 THEN 0
    WHEN(SELECT count(*)FROM jsonb_array_elements(rows)z WHERE z->>'product_id'=v_preview_item72->>'product_id'AND(z->>'quantity_base')::numeric>0)=1
    THEN(value->>'nilai')::bigint ELSE NULL END INTO raw_book FROM jsonb_array_elements(full_book->'bahan')WHERE value->>'produk'=v_preview_item72->>'product_id';
   IF(v_preview_item72->>'quantity_base')::numeric=0 THEN raw_book:=0;END IF;
   SELECT coalesce(jsonb_agg(jsonb_build_object('lot_id',l->>'lot_id','revision',l->'revision','label',l->>'label','quantity_base',l->>'quantity_base',
    'available_before_quantity_base',l->>'available_before_quantity_base','available_after_quantity_base',l->>'available_after_quantity_base','operational_cost_minor',l->>'operational_cost_minor')ORDER BY ord),'[]')INTO lots
    FROM jsonb_array_elements(v_preview_item72->'lots')WITH ORDINALITY z(l,ord);
   materials:=materials||jsonb_build_array(jsonb_build_object('ordinal',(v_preview_item72->>'ordinal')::integer,'product',jsonb_build_object('value',v_preview_item72->>'product_id','label',(y->>'sku')||' · '||(y->>'nama')),
    'unit',v_preview_item72->>'unit','quantity',v_preview_item72->>'quantity','base_unit',y->>'dasar','quantity_base',v_preview_item72->>'quantity_base','ratio_source',v_preview_item72->>'ratio_source','ratio_base',v_preview_item72->>'ratio_base',
    'lots',lots,'operational_cost_minor',v_preview_item72->>'operational_cost_minor','book_value_minor',raw_book::text));
  END LOOP;
  FOR v_preview_row72 IN SELECT value x,ordinality::integer n FROM jsonb_array_elements(full_book->'semua_hasil')WITH ORDINALITY LOOP
   all_outputs:=all_outputs||jsonb_build_array(jsonb_build_object('product_id',v_preview_row72.x->>'produk','quantity_base',v_preview_row72.x->>'jumlah_dasar',
    'role',CASE v_preview_row72.n WHEN 1 THEN'main'ELSE'byproduct'END,'snapshot',v_preview_row72.x));
  END LOOP;
  output_plan:=lajur._rencana_hasil_lot72(all_outputs,(plan->>'material_operational_cost_minor')::bigint,process,
   CASE WHEN input->'operational_allocation'='null'::jsonb THEN NULL ELSE input->'operational_allocation'END);
  FOR v_preview_item72 IN SELECT value FROM jsonb_array_elements(output_plan->'outputs')LOOP
   y:=v_preview_item72->'snapshot';outputs:=outputs||jsonb_build_array(jsonb_build_object('product',jsonb_build_object('value',v_preview_item72->>'product_id','label',(y->>'sku')||' · '||(y->>'nama')),
    'unit',y->>'satuan','quantity',y->>'jumlah','base_unit',y->>'dasar','quantity_base',y->>'jumlah_dasar','book_value_minor',(y->>'nilai')::bigint::text,'operational_cost_minor',v_preview_item72->>'operational_cost_minor'));
  END LOOP;
  operational_total:=(output_plan->>'operational_cost_minor')::bigint;
  SELECT coalesce(jsonb_agg(jsonb_build_object('account',j->>'akun','label',j->>'nama','debit_minor',(j->>'debit')::bigint::text,'credit_minor',(j->>'kredit')::bigint::text)ORDER BY ord),'[]')INTO journal
   FROM jsonb_array_elements(full_book->'jurnal')WITH ORDINALITY z(j,ord);
 ELSE
  -- Delete is a reversal of ORIGINAL nominal effects, not a zero-value preview.
  -- Current capacities are used only to show restoration/removal; exact source
  -- allocations/costs come from the immutable original auxiliary rows.
  IF jsonb_typeof(full_book->'rincian_bahan')IS DISTINCT FROM'array'OR jsonb_typeof(full_book->'semua_hasil')IS DISTINCT FROM'array'THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kontrak Hapus: rincian aktual asal belum tersedia; dampak tidak direka';END IF;
  known:=true;
  FOR v_preview_row72 IN SELECT value x,ordinality::integer n FROM jsonb_array_elements(full_book->'rincian_bahan')WITH ORDINALITY LOOP
   v_preview_item72:=v_preview_row72.x;lots:='[]';raw_operational:=0;
   FOR allocation IN SELECT b.*,l.label FROM lajur.baris_lot72 b JOIN lajur.lot_fisik72 l ON(l.perusahaan_id,l.id)=(b.perusahaan_id,b.lot_id)
    JOIN lajur.peristiwa_lot72 e ON(e.perusahaan_id,e.id)=(b.perusahaan_id,b.event_id)
    WHERE(b.perusahaan_id,b.event_id)=(t,original_aux)AND e.sumber->(b.sumber_ordinal-1)->>'source_item_key'='material:'||v_preview_row72.n AND b.perubahan_jumlah<0 ORDER BY b.ordinal LOOP
    v_preview_lot72:=allocation.lot_id;state_key:=v_preview_lot72::text;
    IF NOT state?state_key THEN
     SELECT sum(b.perubahan_jumlah),CASE WHEN bool_and(b.perubahan_biaya_batch IS NOT NULL)THEN sum(b.perubahan_biaya_batch::numeric)::bigint END,count(DISTINCT b.event_id)
      INTO current_q,current_cost,revision FROM lajur.baris_lot72 b WHERE(b.perusahaan_id,b.lot_id,b.gudang_id)=(t,v_preview_lot72,g);
     IF current_q IS NULL OR revision NOT BETWEEN 1 AND 1000000 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kontrak Hapus: saldo lot asal tidak tersedia';END IF;
     state:=state||jsonb_build_object(state_key,jsonb_build_object('quantity',current_q::text,'cost',current_cost::text,'revision',revision));
    END IF;
    current_q:=(state->state_key->>'quantity')::numeric;current_cost:=(state->state_key->>'cost')::bigint;revision:=(state->state_key->>'revision')::bigint;
    part_q:=-allocation.perubahan_jumlah;lot_cost:=-allocation.perubahan_biaya_batch;restored_q:=current_q+part_q;restored_cost:=current_cost+lot_cost;
    lots:=lots||jsonb_build_array(jsonb_build_object('lot_id',v_preview_lot72,'revision',revision,'label',allocation.label,'quantity_base',trim_scale(part_q)::text,
     'available_before_quantity_base',trim_scale(current_q)::text,'available_after_quantity_base',trim_scale(restored_q)::text,'operational_cost_minor',lot_cost::text));
    state:=jsonb_set(state,ARRAY[state_key],jsonb_build_object('quantity',restored_q::text,'cost',restored_cost::text,'revision',revision));
    IF lot_cost IS NULL THEN raw_operational:=NULL;ELSE raw_operational:=raw_operational+lot_cost;END IF;
   END LOOP;
   IF(v_preview_item72->>'jumlah_dasar')::numeric<>coalesce((SELECT sum((z->>'quantity_base')::numeric)FROM jsonb_array_elements(lots)z),0)THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kontrak Hapus: alokasi bahan asal tidak cocok dengan jumlah aktual';END IF;
   IF raw_operational IS NULL THEN known:=false;ELSE material_total:=material_total+raw_operational;END IF;
   SELECT CASE WHEN(SELECT count(*)FROM jsonb_array_elements(full_book->'rincian_bahan')z WHERE z->>'produk'=v_preview_item72->>'produk'AND(z->>'jumlah_dasar')::numeric>0)=1 THEN(value->>'nilai')::bigint END
    INTO raw_book FROM jsonb_array_elements(full_book->'bahan')WHERE value->>'produk'=v_preview_item72->>'produk';
   IF(v_preview_item72->>'jumlah_dasar')::numeric=0 THEN raw_book:=0;END IF;
   materials:=materials||jsonb_build_array(jsonb_build_object('ordinal',v_preview_row72.n,'product',jsonb_build_object('value',v_preview_item72->>'produk','label',(v_preview_item72->>'sku')||' · '||(v_preview_item72->>'nama')),
    'unit',v_preview_item72->>'satuan','quantity',v_preview_item72->>'jumlah','base_unit',v_preview_item72->>'dasar','quantity_base',v_preview_item72->>'jumlah_dasar','ratio_source',v_preview_item72->>'rasio_satuan','ratio_base',v_preview_item72->>'rasio_dasar',
    'lots',lots,'operational_cost_minor',raw_operational::text,'book_value_minor',raw_book::text));
  END LOOP;
  FOR v_preview_row72 IN SELECT value x,ordinality::integer n FROM jsonb_array_elements(full_book->'semua_hasil')WITH ORDINALITY LOOP
   v_preview_item72:=v_preview_row72.x;raw_operational:=NULL;
   IF(v_preview_item72->>'jumlah_dasar')::numeric=0 THEN raw_operational:=0;
   ELSE
    SELECT sum(b.perubahan_jumlah),CASE WHEN bool_and(b.perubahan_biaya_batch IS NOT NULL)THEN sum(b.perubahan_biaya_batch::numeric)::bigint END INTO current_q,raw_operational
     FROM lajur.baris_lot72 b JOIN lajur.peristiwa_lot72 e ON(e.perusahaan_id,e.id)=(b.perusahaan_id,b.event_id)
     WHERE(b.perusahaan_id,b.event_id)=(t,original_aux)AND e.sumber->(b.sumber_ordinal-1)->>'source_item_key'='output:'||(20+v_preview_row72.n)AND b.perubahan_jumlah>0;
    IF current_q IS DISTINCT FROM(v_preview_item72->>'jumlah_dasar')::numeric THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kontrak Hapus: lot hasil asal belum dapat dibuktikan';END IF;
   END IF;
   outputs:=outputs||jsonb_build_array(jsonb_build_object('product',jsonb_build_object('value',v_preview_item72->>'produk','label',(v_preview_item72->>'sku')||' · '||(v_preview_item72->>'nama')),
    'unit',v_preview_item72->>'satuan','quantity',v_preview_item72->>'jumlah','base_unit',v_preview_item72->>'dasar','quantity_base',v_preview_item72->>'jumlah_dasar','book_value_minor',(v_preview_item72->>'nilai')::bigint::text,'operational_cost_minor',raw_operational::text));
  END LOOP;
  operational_total:=CASE WHEN known THEN(material_total+process)::bigint END;
  plan:=jsonb_build_object('materials',materials,'material_operational_cost_minor',CASE WHEN known THEN material_total::bigint::text END,'original_aux_event_id',original_aux,'effect','restore_original_allocations');
  output_plan:=jsonb_build_object('outputs',outputs,'operational_cost_minor',operational_total::text,'effect','remove_original_outputs');
 END IF;
 difference:=CASE WHEN operational_total IS NULL THEN NULL ELSE operational_total::numeric-book_total END;
 message:=CASE action WHEN'delete'THEN'Jurnal asal tetap tersimpan. Hapus membalik jurnal dan mengembalikan alokasi bahan asal serta mengeluarkan hasil; nominal yang ditampilkan adalah dampak asal, bukan nol.'
  WHEN'update'THEN'Satu Simpan membalik sumber lama dan mencatat pengganti secara atomik. Biaya buku mengikuti metode perusahaan; biaya batch operasional ditampilkan terpisah.'
  ELSE'Satu Simpan mencatat konversi. Biaya buku mengikuti metode perusahaan; biaya batch operasional ditampilkan terpisah dan biaya yang belum diketahui tetap kosong.'END;
 preview:=jsonb_build_object('fingerprint','pending','action',action,'date',day,'warehouse',warehouse_choice,'policy',book_choice,'materials',materials,'outputs',outputs,
  'material_book_value_minor',material_book::text,'process_cost_minor',process::text,'book_total_minor',book_total::text,'operational_cost_minor',operational_total::text,
  'difference_minor',difference::text,'journal',journal,'reversal_journal',inverse,'blockers','[]'::jsonb,'message',message);
 -- Virtual is informational only: lazy activation persists the exact same
 -- manifest/IDs/basis, so it must not invalidate its own already-checked plan.
 fp:=lajur._hash_sumber_lot72(jsonb_build_object('contract','conversion-lot-preview72-v1','company_id',t,'actor_id',a,'principal',session_user,
  'principal_oid',(SELECT oid FROM pg_roles WHERE rolname=session_user),
  'command',command-'fingerprint','canonical_book',book_snapshot,'replacement_book',CASE WHEN action='update'THEN full_book END,
  'physical_basis',basis,'lot_plan',plan,'output_plan',output_plan,'source_policy',source_policy-'virtual'));
 preview:=jsonb_set(preview,'{fingerprint}',to_jsonb(fp));
 RETURN jsonb_build_object('preview',preview,'book_snapshot',book_snapshot,'book_fingerprint',book_fp,'mapped_input',mapped,'canonical_id',canonical_id,
  'correction_id',correction_id,'lot_plan',plan,'output_plan',output_plan,'source_policy',source_policy);
END $$;
REVOKE ALL ON FUNCTION lajur._pilihan_aktual_preview_lot72(jsonb),lajur._basis_preview_lot72(uuid,uuid,uuid,date,jsonb,boolean,bigint),
 lajur._rencana_perintah_lot72(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
