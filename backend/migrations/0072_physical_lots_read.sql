-- DRAFT private read model/public facade. No stock, GL, activation, request or
-- source mutation, dynamic SQL, installation marker or GRANT.
SET LOCAL ROLE lajur_pilot_owner;

-- Exact immutable lot origin. Baseline unknown is not its last stock date.
-- Only native paths verified in the existing repository are emitted.
CREATE FUNCTION lajur._asal_pilihan_lot72(t uuid,lot uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE l lajur.lot_fisik72%ROWTYPE;e lajur.peristiwa_lot72%ROWTYPE;r record;doc uuid;owner_doc uuid;number text;document_day date;stock_day date;path text;batch text;
BEGIN
 SELECT *INTO STRICT l FROM lajur.lot_fisik72 WHERE(perusahaan_id,id)=(t,lot);
 SELECT *INTO STRICT e FROM lajur.peristiwa_lot72 WHERE(perusahaan_id,id)=(t,l.sumber_event);
 IF l.jenis<>'unidentified'AND e.jenis_kaki='masuk'AND e.jenis IN('incoming','conversion')THEN
  CASE e.modul_kanonis
  WHEN'opening'THEN
   SELECT h.id,h.nomor,h.tanggal INTO r FROM lajur.saldo_awal_stok h WHERE(h.perusahaan_id,h.id)=(t,e.event_kanonis);
   IF FOUND THEN doc:=r.id;number:=r.nomor;document_day:=r.tanggal;stock_day:=r.tanggal;path:='/persediaan/saldo-awal/'||r.id::text;END IF;
  WHEN'purchase'THEN
   SELECT h.id,h.nomor,h.tanggal_faktur,h.tanggal INTO r FROM lajur.pembelian_barang_stok h WHERE(h.perusahaan_id,h.id,h.jenis)=(t,e.event_kanonis,'masuk');
   IF FOUND THEN doc:=r.id;number:=r.nomor;document_day:=r.tanggal_faktur;stock_day:=r.tanggal;path:='/pembelian/tagihan/'||r.id::text;END IF;
  WHEN'receiving'THEN
   SELECT h.dokumen_id,h.tanggal,v.tanggal_fisik,d.nomor INTO r FROM lajur.leg_penerimaan_barang68 h
    JOIN lajur.versi_penerimaan_barang68 v ON(v.perusahaan_id,v.id)=(h.perusahaan_id,h.versi_id)
    JOIN lajur.penerimaan_barang68 d ON(d.perusahaan_id,d.id)=(h.perusahaan_id,h.dokumen_id)
    WHERE(h.perusahaan_id,h.id,h.jenis)=(t,e.event_kanonis,'masuk');
   IF FOUND THEN doc:=r.dokumen_id;number:=r.nomor;document_day:=r.tanggal_fisik;stock_day:=r.tanggal;path:='/pembelian/penerimaan/'||r.dokumen_id::text;END IF;
  WHEN'conversion'THEN
   SELECT h.id,h.nomor,h.tanggal INTO r FROM lajur.konversi_produk h WHERE(h.perusahaan_id,h.id)=(t,e.event_kanonis);
   IF FOUND THEN
    doc:=r.id;number:=r.nomor;document_day:=r.tanggal;stock_day:=r.tanggal;
    SELECT dokumen_id INTO owner_doc FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,canonical_id)=(t,r.id);
    path:=CASE WHEN FOUND THEN'/manufaktur/konversi/dokumen/'||owner_doc::text ELSE'/manufaktur/konversi/'||r.id::text END;
   END IF;
  ELSE NULL;
  END CASE;
  batch:=l.batch_pemasok;
 END IF;
 RETURN jsonb_build_object('kind',l.jenis,'document_id',doc,'number',number,'document_date',document_day,
  'stock_recognized_on',stock_day,'detail_path',path,'supplier_batch',batch);
END $$;

CREATE FUNCTION lajur._pilihan_lot_dto72(t uuid,g uuid,product uuid,b jsonb,is_virtual boolean DEFAULT false)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE x lajur.produk%ROWTYPE;w lajur.gudang%ROWTYPE;l lajur.lot_fisik72%ROWTYPE;origin jsonb;origin_q numeric;origin_cost bigint;q numeric;cost bigint;revision integer;lot_id uuid;
BEGIN
 IF t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Lot bukan milik perusahaan aktif';END IF;
 lot_id:=lajur._id_penerimaan68(b->>'lot_id');q:=lajur._jumlah_lot72(b->>'available_quantity_base');cost:=lajur._nilai_lot72(b->'operational_cost_minor');
 IF(b->>'product_id',b->>'warehouse_id')IS DISTINCT FROM(product::text,g::text)
 OR jsonb_typeof(b->'revision')IS DISTINCT FROM'number'OR b->>'revision'!~'^[1-9][0-9]{0,6}$'THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot identitas atau revisi lot tidak sesuai';END IF;
 revision:=(b->>'revision')::integer;IF revision>1000000 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Revisi lot melampaui batas';END IF;
 SELECT *INTO STRICT x FROM lajur.produk WHERE(perusahaan_id,id)=(t,product);
 SELECT *INTO STRICT w FROM lajur.gudang WHERE(perusahaan_id,id)=(t,g);
 IF is_virtual THEN
  origin:=jsonb_build_object('kind','unidentified','document_id',NULL,'number',NULL,'document_date',NULL,'stock_recognized_on',NULL,'detail_path',NULL,'supplier_batch',NULL);
  origin_q:=q;origin_cost:=NULL;
 ELSE
  SELECT *INTO STRICT l FROM lajur.lot_fisik72 z WHERE(z.perusahaan_id,z.id,z.produk_id)=(t,lot_id,product);
  origin:=lajur._asal_pilihan_lot72(t,l.id);origin_q:=l.jumlah_asal;origin_cost:=l.biaya_batch_asal;
 END IF;
 RETURN jsonb_build_object('lot_id',lot_id,'revision',revision,'product',jsonb_build_object('value',product,'label',x.sku||' · '||x.nama),
  'warehouse',jsonb_build_object('value',g,'label',w.kode||' · '||w.nama),'label',b->>'label','base_unit',x.dasar,
  'available_quantity_base',trim_scale(q)::text,'operational_cost_minor',cost::text,'origin',origin,
  'origin_quantity_base',trim_scale(origin_q)::text,'origin_operational_cost_minor',origin_cost::text);
END $$;

CREATE FUNCTION lajur._konteks_editor_konversi_lot72(t uuid,doc uuid,revision integer)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE v lajur.versi_konversi_lot72%ROWTYPE;h lajur.konversi_produk%ROWTYPE;aux lajur.peristiwa_lot72%ROWTYPE;
 physical lajur.kebijakan_lot72%ROWTYPE;book lajur.kebijakan_biaya_stok%ROWTYPE;probe uuid;ignored jsonb;
BEGIN
 SELECT *INTO v FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
 IF v.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF v.revisi IS DISTINCT FROM revision OR v.aksi='delete'OR v.canonical_id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi dokumen berubah atau sudah dihapus';END IF;
 SELECT *INTO STRICT h FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(t,v.canonical_id);
 -- Hapus checks common canonical period/account/dependency/cost guards. An
 -- unchanged Ubah probe would incorrectly disable all legitimate corrections.
 probe:=lajur._id_adaptor_lot72(v.id,'readonly-action-probe');
 -- Readonly guard uses the private six-argument snapshot directly. The old
 -- five-argument wrapper enforces a pending owner sidecar for real mutations.
 ignored:=lajur._snapshot_aksi_konversi33(probe,h.id,'hapus','{}'::jsonb,NULL,false);
 SELECT *INTO aux FROM lajur.peristiwa_lot72 WHERE(perusahaan_id,id,event_kanonis,jenis)=(t,lajur._id_event_kanonis_lot72(t,'conversion',h.id,'masuk'),h.id,'conversion');
 IF aux.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber lot asal belum tersedia untuk koreksi yang aman';END IF;
 IF jsonb_typeof(v.snapshot->'effective_allocations')IS DISTINCT FROM'array'OR jsonb_typeof(aux.payload->'allocations')IS DISTINCT FROM'array'
 OR aux.payload->'allocations'IS DISTINCT FROM v.snapshot->'effective_allocations'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti pilihan lot asal tidak cocok dengan versi dokumen';END IF;
 PERFORM lajur._bukti_sumber_kanonis_lot72(aux.id,lajur._pin_instalasi_lot72());
 SELECT *INTO physical FROM lajur.kebijakan_lot72 WHERE perusahaan_id=t ORDER BY versi DESC LIMIT 1;
 SELECT *INTO book FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;
 IF physical.id IS NULL OR book.id IS NULL OR physical.manifest->>'book_policy_id'IS DISTINCT FROM book.id::text OR physical.manifest->>'book_method'IS DISTINCT FROM book.metode
 OR physical.manifest->>'contract'IS DISTINCT FROM'physical-lots72-v1'OR physical.manifest->>'scope'IS DISTINCT FROM'company'THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kebijakan lot dan metode buku tidak cocok';END IF;
 RETURN jsonb_build_object('version_id',v.id,'canonical_id',h.id,'ordinal',h.ordinal,'warehouse_id',h.gudang_id,'date',h.tanggal,
  'original_aux',aux.id,'physical_policy',physical.manifest);
END $$;

CREATE FUNCTION lajur._basis_editor_konversi_lot72(t uuid,ctx jsonb,product uuid)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE g uuid:=(ctx->>'warehouse_id')::uuid;canonical uuid:=(ctx->>'canonical_id')::uuid;meta jsonb;bs jsonb;basis jsonb;h lajur.konversi_produk%ROWTYPE;
BEGIN
 SELECT *INTO STRICT h FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(t,canonical);
 IF NOT EXISTS(SELECT FROM lajur.gudang WHERE(perusahaan_id,id)=(t,g)AND aktif)
 OR NOT EXISTS(SELECT FROM lajur.produk_manufaktur WHERE(perusahaan_id,produk_id,revisi)=(t,h.produk_id,h.revisi_formula))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gudang tidak aktif atau revisi formula sudah berubah; Ubah memakai sumber asal yang sah';END IF;
 PERFORM lajur.snapshot_barang_stok26(t,h.produk_id,h.payload->>'satuan');
 SELECT lajur.snapshot_barang_stok26(t,x.id,x.dasar)INTO meta FROM lajur.produk x WHERE(x.perusahaan_id,x.id)=(t,product);
 IF meta IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF NOT EXISTS(SELECT FROM lajur.item_konversi_produk WHERE(perusahaan_id,dokumen_id,produk_id)=(t,canonical,product))THEN
  bs:=lajur._saldo_transfer25(t,g,product,NULL,NULL);
  IF(bs->>'ordinal')::bigint>=(ctx->>'ordinal')::bigint THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Barang tambahan mempunyai aktivitas setelah konversi asal';END IF;
 END IF;
 basis:=lajur._basis_preview_lot72(t,g,product,(ctx->>'date')::date,ctx->'physical_policy',false,(ctx->>'ordinal')::bigint);
 SELECT coalesce(jsonb_agg(b ORDER BY(b->>'origin_stock_ordinal')::bigint,b->>'lot_id'),'[]')INTO basis FROM jsonb_array_elements(basis)b
  WHERE NOT EXISTS(SELECT FROM lajur.lot_fisik72 l WHERE(l.perusahaan_id,l.id,l.sumber_event)=(t,(b->>'lot_id')::uuid,(ctx->>'original_aux')::uuid));
 RETURN basis;
END $$;

-- Only the selected IDs are seeded; new choices use the bounded correction
-- endpoint. No all-history/all-lot response or arbitrary 100-option truncation.
CREATE FUNCTION lajur._benih_editor_konversi_lot72(t uuid,ctx jsonb,input jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE h lajur.konversi_produk%ROWTYPE;r record;raw jsonb;lot jsonb;b jsonb;product uuid;g uuid:=(ctx->>'warehouse_id')::uuid;
 cache jsonb:='{}';needed jsonb:='{}';basis jsonb;selected jsonb;outrow jsonb;editor jsonb:='[]';request_rows jsonb:='[]';server_rows jsonb:='[]';proof jsonb;allocations integer:=0;
BEGIN
 SELECT *INTO STRICT h FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(t,(ctx->>'canonical_id')::uuid);
 IF jsonb_typeof(input->'materials')IS DISTINCT FROM'array'OR jsonb_array_length(input->'materials')<>jsonb_array_length(h.snapshot->'rincian_bahan')THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rincian bahan asal belum dapat dibuktikan untuk koreksi';END IF;
 FOR r IN SELECT value x,ordinality::integer n FROM jsonb_array_elements(input->'materials')WITH ORDINALITY LOOP
  product:=(r.x->>'product_id')::uuid;raw:=h.snapshot->'rincian_bahan'->(r.n-1);outrow:='[]';selected:='[]';
  IF(raw->>'urutan')::integer IS DISTINCT FROM r.n THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Urutan bahan asal tidak cocok';END IF;
  PERFORM lajur.baris_manufaktur28(t,(raw->>'produk')::uuid,raw->>'satuan',raw->>'jumlah',h.produk_id,h.revisi_formula,false);
  IF(raw->>'jumlah_dasar')::numeric>0 THEN
   IF NOT cache?product::text THEN cache:=cache||jsonb_build_object(product::text,lajur._basis_editor_konversi_lot72(t,ctx,product));END IF;
   basis:=cache->product::text;
   FOR lot IN SELECT value FROM jsonb_array_elements(r.x->'lots')LOOP
    allocations:=allocations+1;IF allocations>100 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti pilihan lot asal melampaui batas';END IF;
    SELECT value INTO b FROM jsonb_array_elements(basis)WHERE value->>'lot_id'=lot->>'lot_id';
    IF b IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Lot asal belum mempunyai kapasitas koreksi yang terbukti';END IF;
    selected:=selected||jsonb_build_array(lot||jsonb_build_object('revision',b->'revision'));
    needed:=needed||jsonb_build_object(b->>'lot_id',b);
    outrow:=outrow||jsonb_build_array(lajur._pilihan_lot_dto72(t,g,product,b,false));
   END LOOP;
  END IF;
  editor:=editor||jsonb_build_array(outrow);request_rows:=request_rows||jsonb_build_array(r.x||jsonb_build_object('lots',selected));
  server_rows:=server_rows||jsonb_build_array(jsonb_build_object('ordinal',r.n,'product_id',raw->>'produk','warehouse_id',g,'unit',raw->>'satuan',
   'quantity',raw->>'jumlah','quantity_base',raw->>'jumlah_dasar'));
 END LOOP;
 SELECT coalesce(jsonb_agg(value ORDER BY key),'[]')INTO basis FROM jsonb_each(needed);
 -- Pure shared planner proves aggregate selected capacity even when one SKU
 -- or one physical lot occurs in several raw input ordinals.
 proof:=lajur._rencana_bahan_lot72(server_rows,request_rows,basis);
 RETURN editor;
END $$;

CREATE FUNCTION lajur._ringkasan_dokumen_lot72(t uuid,doc uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE h lajur.dokumen_konversi_lot72%ROWTYPE;v lajur.versi_konversi_lot72%ROWTYPE;input jsonb;x record;
BEGIN
 SELECT *INTO STRICT h FROM lajur.dokumen_konversi_lot72 WHERE(perusahaan_id,id)=(t,doc);
 SELECT *INTO STRICT v FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
 SELECT payload->'input'INTO STRICT input FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,dokumen_id)=(t,doc)AND aksi<>'delete'ORDER BY revisi DESC LIMIT 1;
 SELECT p.sku,p.nama,g.kode,g.nama warehouse_name INTO STRICT x FROM lajur.produk p JOIN lajur.gudang g ON g.perusahaan_id=p.perusahaan_id
  WHERE(p.perusahaan_id,p.id,g.id)=(t,(input->>'manufactured_product_id')::uuid,(input->>'warehouse_id')::uuid);
 RETURN jsonb_build_object('document_id',doc,'event_id',v.id,'revision',v.revisi,'number',h.nomor,'date',v.tanggal,
  'warehouse',jsonb_build_object('value',input->>'warehouse_id','label',x.kode||' · '||x.warehouse_name),
  'product',jsonb_build_object('value',input->>'manufactured_product_id','label',x.sku||' · '||x.nama),
  'quantity',input->'output'->>'quantity','unit',input->'output'->>'unit','status',CASE WHEN v.aksi='delete'THEN'deleted'ELSE'active'END,
  'reference',input->>'reference','detail_path','/manufaktur/konversi/dokumen/'||doc::text);
END $$;

CREATE FUNCTION lajur.baca_konversi_lot72(p_kind text,p jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;k text;doc uuid;g uuid;product uuid;revision integer;q text:='';page_no integer:=1;size_no integer:=20;offset_no bigint;n bigint;
 rows jsonb;basis jsonb;ctx jsonb;policy jsonb;is_virtual boolean;pattern text;ignored jsonb;input jsonb;editor jsonb:='[]';actions jsonb;up_reason text;delete_reason text;update_ok boolean:=false;delete_ok boolean:=false;
 physical lajur.kebijakan_lot72%ROWTYPE;book lajur.kebijakan_biaya_stok%ROWTYPE;v lajur.versi_konversi_lot72%ROWTYPE;h lajur.konversi_produk%ROWTYPE;
BEGIN
 PERFORM lajur._kontrak_lot72();SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF p_kind IS NULL OR p_kind NOT IN('lots','warehouses','products','accounts','formulas','formula','documents','detail','history','request','canonical_owner')
 OR jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?'company_id')
 OR p-ARRAY['company_id','id','document_revision','warehouse_id','product_id','q','page','per_page']::text[]<>'{}'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Operasi atau filter konversi lot tidak sesuai';END IF;
 IF jsonb_typeof(p->'company_id')IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas perusahaan harus berupa teks';END IF;
 IF lajur._id_penerimaan68(p->>'company_id')IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Dokumen bukan milik perusahaan aktif';END IF;
 FOREACH k IN ARRAY ARRAY['id','warehouse_id','product_id']LOOP
  IF p?k AND jsonb_typeof(p->k)NOT IN('string','null')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas filter harus berupa teks atau kosong';END IF;
 END LOOP;
 doc:=CASE WHEN p->>'id'IS NOT NULL THEN lajur._id_penerimaan68(p->>'id')END;
 g:=CASE WHEN p->>'warehouse_id'IS NOT NULL THEN lajur._id_penerimaan68(p->>'warehouse_id')END;
 product:=CASE WHEN p->>'product_id'IS NOT NULL THEN lajur._id_penerimaan68(p->>'product_id')END;
 IF p?'document_revision'AND p->'document_revision'<>'null'::jsonb THEN
  IF jsonb_typeof(p->'document_revision')IS DISTINCT FROM'number'OR p->>'document_revision'!~'^[1-9][0-9]{0,6}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Revisi dokumen harus berupa bilangan bulat positif';END IF;
  revision:=(p->>'document_revision')::integer;IF revision>1000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Revisi dokumen melampaui batas';END IF;
 END IF;
 IF p?'q'THEN IF jsonb_typeof(p->'q')IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pencarian harus berupa teks';END IF;q:=lajur._teks_penerimaan68(p->>'q',120,false);END IF;
 IF p?'page'THEN
  IF jsonb_typeof(p->'page')IS DISTINCT FROM'number'OR p->>'page'!~'^[1-9][0-9]{0,5}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nomor halaman tidak sah';END IF;
  page_no:=(p->>'page')::integer;IF page_no>100000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nomor halaman melampaui batas';END IF;
 END IF;
 IF p?'per_page'THEN
  IF jsonb_typeof(p->'per_page')IS DISTINCT FROM'number'OR p->>'per_page'NOT IN('10','20','50','100')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih 10, 20, 50 atau 100 per halaman';END IF;
  size_no:=(p->>'per_page')::integer;
 END IF;
 IF(p_kind<>'lots'AND((p_kind IN('formula','detail','history','request','canonical_owner'))IS DISTINCT FROM(doc IS NOT NULL)))
 OR((p_kind='lots'AND doc IS NOT NULL)IS DISTINCT FROM(revision IS NOT NULL))
 OR(p_kind='lots'AND(g IS NULL OR product IS NULL))
 OR(p_kind NOT IN('lots','documents')AND(g IS NOT NULL OR product IS NOT NULL))
 OR(p_kind IN('formula','detail','history','request','canonical_owner')AND q<>'')
 OR(p_kind IN('formula','detail','request','canonical_owner')AND(page_no<>1 OR size_no<>20))THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter tidak sesuai dengan operasi baca';END IF;
 IF p_kind IN('warehouses','products','accounts','formulas','formula')THEN
  RETURN lajur._pilihan_konversi_lot72(t,p_kind,p-ARRAY['document_revision','warehouse_id','product_id']::text[]);
 ELSIF p_kind='request'THEN
  rows:=lajur._status_permintaan_lot72(t,a,role_id,doc);IF rows IS NULL THEN RAISE NO_DATA_FOUND;END IF;RETURN rows;
 ELSIF p_kind='canonical_owner'THEN
  -- Compatibility metadata for the already-authorized legacy ingress only.
  -- No Rust HTTP route exposes this selector and no write privilege is added.
  SELECT *INTO v FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,canonical_id)=(t,doc);
  IF v.id IS NULL THEN RETURN 'null'::jsonb;END IF;
  SELECT to_jsonb(z)INTO rows FROM(SELECT revisi,canonical_id,aksi FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,dokumen_id)=(t,v.dokumen_id)ORDER BY revisi DESC LIMIT 1)z;
  RETURN jsonb_build_object('document_id',v.dokumen_id,'detail_path','/manufaktur/konversi/dokumen/'||v.dokumen_id::text,
   'current_revision',(rows->>'revisi')::integer,'current',rows->>'aksi'<>'delete'AND(rows->>'canonical_id')::uuid=doc
    AND NOT EXISTS(SELECT FROM lajur.koreksi_konversi_produk WHERE(perusahaan_id,asal_id)=(t,doc)));
 END IF;
 offset_no:=(page_no::bigint-1)*size_no;pattern:='%'||replace(replace(replace(q,E'\\',E'\\\\'),'%',E'\\%'),'_',E'\\_')||'%';
 IF p_kind='lots'THEN
  IF NOT EXISTS(SELECT FROM lajur.gudang WHERE(perusahaan_id,id)=(t,g)AND aktif)THEN RAISE NO_DATA_FOUND;END IF;
  SELECT lajur.snapshot_barang_stok26(t,x.id,x.dasar)INTO ignored FROM lajur.produk x WHERE(x.perusahaan_id,x.id)=(t,product);
  IF ignored IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF doc IS NOT NULL THEN
   ctx:=lajur._konteks_editor_konversi_lot72(t,doc,revision);
   IF(ctx->>'warehouse_id')::uuid IS DISTINCT FROM g THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilihan lot koreksi mempertahankan gudang asal';END IF;
   basis:=lajur._basis_editor_konversi_lot72(t,ctx,product);is_virtual:=false;
  ELSE
   SELECT *INTO book FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;
   IF NOT FOUND OR book.metode NOT IN('FIFO','AVERAGE')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aktifkan metode biaya buku sebelum memilih lot';END IF;
   SELECT *INTO physical FROM lajur.kebijakan_lot72 WHERE perusahaan_id=t ORDER BY versi DESC LIMIT 1;is_virtual:=NOT FOUND;
   IF is_virtual THEN policy:=lajur._basis_aktivasi_lot72(t);
   ELSE
    policy:=physical.manifest;
    IF policy->>'book_policy_id'IS DISTINCT FROM book.id::text OR policy->>'book_method'IS DISTINCT FROM book.metode OR policy->>'contract'IS DISTINCT FROM'physical-lots72-v1'THEN
     RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kebijakan lot tidak cocok dengan metode buku';END IF;
   END IF;
   IF policy IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Basis pilihan lot belum tersedia';END IF;
   basis:=lajur._basis_preview_lot72(t,g,product,(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date,policy,is_virtual,NULL);
  END IF;
  WITH filtered AS MATERIALIZED(SELECT b FROM jsonb_array_elements(basis)b WHERE b->>'label'ILIKE pattern ESCAPE E'\\'),
  paged AS(SELECT b FROM filtered ORDER BY(b->>'origin_stock_ordinal')::bigint,b->>'lot_id'LIMIT size_no OFFSET offset_no)
  SELECT(SELECT count(*)FROM filtered),coalesce((SELECT jsonb_agg(lajur._pilihan_lot_dto72(t,g,product,b,is_virtual)ORDER BY(b->>'origin_stock_ordinal')::bigint,b->>'lot_id')FROM paged),'[]')INTO n,rows;
 ELSIF p_kind='documents'THEN
  WITH tracked AS(
   SELECT d.id,current_doc.id event_id,current_doc.revisi,d.nomor,current_doc.tanggal,(x.input->>'warehouse_id')::uuid warehouse_id,(x.input->>'manufactured_product_id')::uuid product_id,
    x.input->'output'->>'quantity'quantity,x.input->'output'->>'unit'unit,x.input->>'reference'reference,CASE WHEN current_doc.aksi='delete'THEN'deleted'ELSE'active'END status,
    '/manufaktur/konversi/dokumen/'||d.id::text path
   FROM lajur.dokumen_konversi_lot72 d JOIN LATERAL(SELECT *FROM lajur.versi_konversi_lot72 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,d.id)ORDER BY revisi DESC LIMIT 1)current_doc ON true
   JOIN LATERAL(SELECT z.payload->'input'input FROM lajur.versi_konversi_lot72 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,d.id)AND z.aksi<>'delete'ORDER BY revisi DESC LIMIT 1)x ON true
   WHERE d.perusahaan_id=t
  ),legacy AS(
   SELECT x.id,x.id event_id,1 revisi,x.nomor,x.tanggal,x.gudang_id warehouse_id,x.produk_id product_id,
    x.payload->>'jumlah'quantity,x.payload->>'satuan'unit,x.referensi reference,
    CASE WHEN c.jenis='hapus'THEN'deleted'WHEN c.jenis='ubah'THEN'replaced'ELSE'active'END status,'/manufaktur/konversi/'||x.id::text path
   FROM lajur.konversi_produk x LEFT JOIN lajur.koreksi_konversi_produk c ON(c.perusahaan_id,c.asal_id)=(x.perusahaan_id,x.id)
   WHERE x.perusahaan_id=t AND NOT EXISTS(SELECT FROM lajur.versi_konversi_lot72 z WHERE(z.perusahaan_id,z.canonical_id)=(t,x.id))
  ),all_docs AS(SELECT *FROM tracked UNION ALL SELECT *FROM legacy),filtered AS MATERIALIZED(
   SELECT d.*,w.kode warehouse_code,w.nama warehouse_name,x.sku product_sku,x.nama product_name FROM all_docs d
   JOIN lajur.gudang w ON(w.perusahaan_id,w.id)=(t,d.warehouse_id)JOIN lajur.produk x ON(x.perusahaan_id,x.id)=(t,d.product_id)
   WHERE(g IS NULL OR d.warehouse_id=g)AND(product IS NULL OR d.product_id=product)
    AND(d.nomor ILIKE pattern ESCAPE E'\\'OR d.reference ILIKE pattern ESCAPE E'\\'OR x.sku ILIKE pattern ESCAPE E'\\'OR x.nama ILIKE pattern ESCAPE E'\\')
  ),paged AS(SELECT *FROM filtered ORDER BY tanggal DESC,id DESC LIMIT size_no OFFSET offset_no)
  SELECT(SELECT count(*)FROM filtered),coalesce((SELECT jsonb_agg(jsonb_build_object('document_id',id,'event_id',event_id,'revision',revisi,'number',nomor,'date',tanggal,
   'warehouse',jsonb_build_object('value',warehouse_id,'label',warehouse_code||' · '||warehouse_name),'product',jsonb_build_object('value',product_id,'label',product_sku||' · '||product_name),
   'quantity',quantity,'unit',unit,'status',status,'reference',reference,'detail_path',path)ORDER BY tanggal DESC,id DESC)FROM paged),'[]')INTO n,rows;
 ELSIF p_kind='detail'THEN
  SELECT *INTO v FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
  IF v.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  SELECT payload->'input'INTO STRICT input FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,dokumen_id)=(t,doc)AND aksi<>'delete'ORDER BY revisi DESC LIMIT 1;
  up_reason:='Dokumen sudah dihapus; riwayat tetap tersedia.';delete_reason:=up_reason;
  IF v.aksi<>'delete'THEN
   BEGIN
    ctx:=lajur._konteks_editor_konversi_lot72(t,doc,v.revisi);delete_ok:=true;delete_reason:=NULL;
    editor:=lajur._benih_editor_konversi_lot72(t,ctx,input);update_ok:=true;up_reason:=NULL;
   EXCEPTION WHEN SQLSTATE'P0002'OR SQLSTATE'P0003'OR SQLSTATE'22023'OR SQLSTATE'23514'THEN
    GET STACKED DIAGNOSTICS up_reason=MESSAGE_TEXT;
    IF NOT delete_ok THEN delete_reason:=up_reason;END IF;
    SELECT coalesce(jsonb_agg('[]'::jsonb),'[]')INTO editor FROM jsonb_array_elements(input->'materials');
   END;
  ELSE SELECT coalesce(jsonb_agg('[]'::jsonb),'[]')INTO editor FROM jsonb_array_elements(input->'materials');END IF;
  actions:=jsonb_build_object('update',jsonb_build_object('allowed',update_ok,'reason',up_reason),'delete',jsonb_build_object('allowed',delete_ok,'reason',delete_reason));
  RETURN jsonb_build_object('summary',lajur._ringkasan_dokumen_lot72(t,doc),'input',input,'preview',v.snapshot->'preview','actions',actions,'editor_lots',editor);
 ELSIF p_kind='history'THEN
  IF NOT EXISTS(SELECT FROM lajur.dokumen_konversi_lot72 WHERE(perusahaan_id,id)=(t,doc))THEN RAISE NO_DATA_FOUND;END IF;
  SELECT count(*)INTO n FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,dokumen_id)=(t,doc);
  SELECT coalesce(jsonb_agg(jsonb_build_object('event_id',z.id,'revision',z.revisi,'action',z.aksi,'actor_id',z.pengguna_id,
   'actor_label',CASE WHEN u.jenis_subjek='sistem'THEN'Sistem perusahaan'ELSE u.email END,'recorded_at',z.waktu,'reason',z.payload->>'reason',
   'journal_ids',array_remove(ARRAY[c.jurnal_id,x.jurnal_id],NULL),'stock_document_ids',array_remove(ARRAY[z.inverse_id,z.canonical_id],NULL))ORDER BY z.revisi DESC),'[]')INTO rows
   FROM(SELECT *FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT size_no OFFSET offset_no)z
   JOIN lajur.pengguna u ON u.id=z.pengguna_id LEFT JOIN lajur.konversi_produk x ON(x.perusahaan_id,x.id)=(t,z.canonical_id)
   LEFT JOIN lajur.koreksi_konversi_produk c ON(c.perusahaan_id,c.id)=(t,z.inverse_id);
 END IF;
 RETURN jsonb_build_object('items',rows,'pagination',jsonb_build_object('page',page_no,'per_page',size_no,'total',n,'more',offset_no+jsonb_array_length(rows)<n));
END $$;

REVOKE ALL ON FUNCTION lajur._asal_pilihan_lot72(uuid,uuid),lajur._pilihan_lot_dto72(uuid,uuid,uuid,jsonb,boolean),
 lajur._konteks_editor_konversi_lot72(uuid,uuid,integer),lajur._basis_editor_konversi_lot72(uuid,jsonb,uuid),
 lajur._benih_editor_konversi_lot72(uuid,jsonb,jsonb),lajur._ringkasan_dokumen_lot72(uuid,uuid),lajur.baca_konversi_lot72(text,jsonb)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
