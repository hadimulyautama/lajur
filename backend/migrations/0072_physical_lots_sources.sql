-- PRIVATE / INACTIVE candidate. Read-only bindings, not a stock or journal writer.
-- No activation, backfill, grant, canonical-writer wrapper, registry marker or trigger.
-- Integrator must seal expected catalogue hashes AFTER final source composition;
-- never accept the expected-pins argument from a browser or untrusted request.
SET LOCAL ROLE lajur_pilot_owner;

CREATE FUNCTION lajur._hash_sumber_lot72(p jsonb)RETURNS text
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT encode(sha256(convert_to(p::text,'UTF8')),'hex')
$$;

-- Hash typed relation definitions, constraints, RLS and trigger definitions, plus
-- complete definitions of the named canonical writers/proofs. No view is a FK.
-- This is a composition-time measurement, NOT self-authorization of a new hash.
CREATE FUNCTION lajur._pin_sumber_lot72(p_module text)RETURNS text
LANGUAGE plpgsql STABLE SET search_path=pg_catalog SET DateStyle='ISO,YMD' AS $$
DECLARE names text[];functions text[];n text;rel oid;relations jsonb:='[]';procs jsonb:='[]';v jsonb;
BEGIN
 CASE p_module
 WHEN'opening'THEN names:=ARRAY['saldo_awal_stok','item_saldo_awal_stok'];functions:=ARRAY['simpan_saldo_awal','jaga_saldo_awal'];
 WHEN'purchase'THEN names:=ARRAY['pembelian_barang_stok','item_pembelian_barang_stok'];functions:=ARRAY['_catat_pembelian26','_catat_balik_pembelian26','jaga_pembelian_barang26'];
 WHEN'receiving'THEN names:=ARRAY['penerimaan_barang68','versi_penerimaan_barang68','item_penerimaan_barang68','leg_penerimaan_barang68','item_leg_penerimaan68'];functions:=ARRAY['_catat_leg_penerimaan68','jaga_leg_penerimaan68'];
 WHEN'transfer'THEN names:=ARRAY['transfer_stok'];functions:=ARRAY['_catat_transfer25','jaga_transfer_stok'];
 WHEN'conversion'THEN names:=ARRAY['konversi_produk','item_konversi_produk','koreksi_konversi_produk'];functions:=ARRAY['simpan_konversi30','_catat_konversi33','_bukti_konversi30','_snapshot_aksi_konversi33','_dampak_konversi33','simpan_aksi_konversi33','jaga_koreksi_konversi33'];
 WHEN'sale'THEN names:=ARRAY['faktur_barang_stok','item_faktur_barang_stok','peristiwa_penjualan47','gerakan_penjualan47','item_tagihan_barang47'];functions:=ARRAY['simpan_faktur_barang31','jaga_faktur_barang31','_catat_tagihan_fisik47','_catat_koreksi_tagihan_fisik47','_vektor_tagihan_fisik47','_dokumen_tagihan_fisik47'];
 WHEN'shipment'THEN names:=ARRAY['versi_pengiriman46'];functions:=ARRAY['simpan_pengiriman46','jaga_pengiriman46'];
 WHEN'sales_return'THEN names:=ARRAY['peristiwa_penjualan47','gerakan_penjualan47','item_retur_penjualan47'];functions:=ARRAY['_catat_retur_fisik47','_catat_balik_retur_fisik47','_vektor_retur_fisik47'];
 WHEN'purchase_return'THEN names:=ARRAY['dokumen_penyelesaian69','versi_penyelesaian69','item_penyelesaian69','leg_penyelesaian69'];functions:=ARRAY['simpan_penyelesaian_pembelian69','jaga_bukti_penyelesaian69','_valuasi_retur69'];
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Modul sumber lot tidak didukung';END CASE;
 FOREACH n IN ARRAY names LOOP
  rel:=to_regclass('lajur.'||n);
  IF rel IS NULL OR NOT EXISTS(SELECT FROM pg_class WHERE oid=rel AND relkind='r'AND relrowsecurity AND relforcerowsecurity)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Tabel kanonis/RLS sumber lot tidak lengkap';END IF;
  SELECT jsonb_build_object('name',n,
   'attributes',(SELECT jsonb_agg(jsonb_build_array(a.attname,format_type(a.atttypid,a.atttypmod),a.attnotnull,a.attgenerated,a.attidentity)ORDER BY a.attnum)FROM pg_attribute a WHERE a.attrelid=rel AND a.attnum>0 AND NOT a.attisdropped),
   'constraints',(SELECT coalesce(jsonb_agg(jsonb_build_array(c.conname,pg_get_constraintdef(c.oid,true),c.condeferrable,c.condeferred,c.convalidated)ORDER BY c.conname),'[]')FROM pg_constraint c WHERE c.conrelid=rel),
   'policies',(SELECT coalesce(jsonb_agg(jsonb_build_array(p.polname,p.polcmd,p.polpermissive,
    (SELECT jsonb_agg(CASE WHEN r=0 THEN'PUBLIC'ELSE pg_get_userbyid(r)END ORDER BY CASE WHEN r=0 THEN'PUBLIC'ELSE pg_get_userbyid(r)END)FROM unnest(p.polroles)r),
    pg_get_expr(p.polqual,p.polrelid),pg_get_expr(p.polwithcheck,p.polrelid))ORDER BY p.polname),'[]')FROM pg_policy p WHERE p.polrelid=rel),
   'triggers',(SELECT coalesce(jsonb_agg(jsonb_build_array(t.tgname,pg_get_triggerdef(t.oid,true),t.tgenabled,pg_get_functiondef(t.tgfoid))ORDER BY t.tgname),'[]')FROM pg_trigger t WHERE t.tgrelid=rel AND NOT t.tgisinternal))INTO v;
  relations:=relations||jsonb_build_array(v);
 END LOOP;
 FOREACH n IN ARRAY functions LOOP
  SELECT jsonb_agg(jsonb_build_array(p.oid::regprocedure::text,pg_get_functiondef(p.oid),p.prosecdef,p.provolatile,p.proconfig)ORDER BY p.oid::regprocedure::text)INTO v
   FROM pg_proc p WHERE p.pronamespace='lajur'::regnamespace AND p.proname=n;
  IF v IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Writer/proof kanonis sumber lot tidak tersedia';END IF;
  procs:=procs||v;
 END LOOP;
 RETURN lajur._hash_sumber_lot72(jsonb_build_object('contract','physical-source-catalogue72-v1','module',p_module,'relations',relations,'functions',procs));
END $$;

CREATE FUNCTION lajur._cek_pin_sumber_lot72(p_module text,p_expected jsonb)RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$BEGIN
 IF jsonb_typeof(p_expected)IS DISTINCT FROM'object'OR jsonb_typeof(p_expected->p_module)IS DISTINCT FROM'string'
 OR(p_expected->>p_module)!~'^[0-9a-f]{64}$'OR(p_expected->>p_module)IS DISTINCT FROM lajur._pin_sumber_lot72(p_module)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pin sumber lot belum disegel atau sumber kanonis berubah';END IF;
END $$;

CREATE FUNCTION lajur._item_sumber_lot72(k text,p uuid,g uuid,d text,q numeric,v bigint,origin jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$BEGIN
 IF k IS NULL OR length(k)NOT BETWEEN 1 AND 160 OR k<>btrim(k)OR k~'[[:cntrl:]]'OR p IS NULL OR g IS NULL
 OR d IS NULL OR d NOT IN('in','out')OR q IS NULL OR q<=0 OR q>1000000000 OR scale(q)>6
 OR(v IS NOT NULL AND(v<0 OR v>100000000000000))OR jsonb_typeof(origin)IS DISTINCT FROM'object'THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Baris sumber kanonis lot tidak lengkap';END IF;
 RETURN jsonb_build_object('source_item_key',k,'product_id',p,'warehouse_id',g,'direction',d,
  'quantity_base',trim_scale(q)::text,'book_minor',CASE WHEN v IS NULL THEN NULL ELSE v::text END,'origin',origin);
END $$;

CREATE FUNCTION lajur._id_event_kanonis_lot72(t uuid,m text,e uuid,k text)RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur/physical-source72/'||t::text||'/'||m||'/'||e::text||'/'||k)::uuid
$$;

-- Canonical leg names are explicit: opening masuk/balik; purchase masuk/balik;
-- receiving masuk/balik; transfer pindah/batal (one envelope, two directions);
-- conversion masuk/balik; sale keluar/balik; shipment keluar/balik;
-- sales_return retur/retur_balik; purchase_return posting/balik.
-- Envelope book_groups is authoritative for conversion's aggregated book costs.
-- Its raw material rows have book_minor NULL: no invented split of book cost.
CREATE FUNCTION lajur._sumber_kanonis_lot72(t uuid,m text,event uuid,k text,p_expected jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE h jsonb;src jsonb;parent jsonb;items jsonb:='[]';groups jsonb:='[]';r record;v_source_item72 jsonb;
 doc uuid;day date;n bigint;recorded timestamptz;g uuid;direction text;event_kind text;inverse uuid;inverse_kind text;
 source_id uuid;version_id uuid;revision integer;original uuid;result jsonb;idx integer;value_minor bigint;
BEGIN
 IF t IS NULL OR event IS NULL OR t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Sumber lot harus milik konteks perusahaan aktif';END IF;
 IF m IS NULL OR k IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Modul dan kaki kanonis wajib eksplisit';END IF;
 PERFORM lajur._cek_pin_sumber_lot72(m,p_expected);
 CASE m
 WHEN'opening'THEN
  IF k NOT IN('masuk','balik')OR k IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kaki saldo awal tidak didukung';END IF;
  SELECT to_jsonb(z)INTO STRICT h FROM lajur.saldo_awal_stok z WHERE(z.perusahaan_id,z.id)=(t,event);
  src:=h;
  IF k='balik'THEN
   SELECT to_jsonb(z)INTO STRICT src FROM lajur.saldo_awal_stok z WHERE(z.perusahaan_id,z.id)=(t,(h->>'asal_id')::uuid);
   inverse:=(h->>'asal_id')::uuid;inverse_kind:='masuk';
  END IF;
  doc:=(h->>'akar_id')::uuid;day:=(h->>'tanggal')::date;n:=0;recorded:=(h->>'waktu')::timestamptz;
  g:=(src->>'gudang_id')::uuid;direction:=CASE k WHEN'balik'THEN'out'ELSE'in'END;event_kind:=CASE k WHEN'balik'THEN'inverse'ELSE'incoming'END;
  FOR r IN SELECT i.* FROM lajur.item_saldo_awal_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(t,(src->>'id')::uuid)ORDER BY i.urutan LOOP
   items:=items||jsonb_build_array(lajur._item_sumber_lot72('opening:'||r.urutan,r.produk_id,g,direction,r.jumlah_dasar,r.nilai,
    jsonb_build_object('source_document_id',src->>'id','root_document_id',doc,'revision',src->'versi','raw_item_ordinal',r.urutan,
     'input_quantity',r.jumlah_input::text,'input_unit',r.satuan_input,'ratio_source',r.rasio_satuan::text,'ratio_base',r.rasio_dasar::text,
     'effective_order',(h->>'versi')::integer*2-CASE k WHEN'balik'THEN 2 ELSE 1 END,'snapshot',r.snapshot)));
  END LOOP;
 WHEN'purchase'THEN
  SELECT to_jsonb(z)INTO STRICT h FROM lajur.pembelian_barang_stok z WHERE(z.perusahaan_id,z.id,z.jenis)=(t,event,k);
  IF k NOT IN('masuk','balik')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kaki pembelian tidak didukung';END IF;
  doc:=(h->>'akar_id')::uuid;day:=(h->>'tanggal')::date;n:=(h->>'ordinal')::bigint;g:=(h->>'gudang_id')::uuid;recorded:=(h->>'waktu')::timestamptz;
  inverse:=(h->>'asal_id')::uuid;inverse_kind:='masuk';direction:=CASE k WHEN'balik'THEN'out'ELSE'in'END;event_kind:=CASE k WHEN'balik'THEN'inverse'ELSE'incoming'END;
  FOR r IN SELECT i.* FROM lajur.item_pembelian_barang_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(t,event)ORDER BY i.urutan LOOP
   items:=items||jsonb_build_array(lajur._item_sumber_lot72('purchase:'||r.urutan,r.produk_id,g,direction,r.jumlah_dasar,r.nilai,
    jsonb_build_object('source_document_id',coalesce(inverse,event),'invoice_date',h->'tanggal_faktur','raw_item_ordinal',r.urutan,
     'input_quantity',r.jumlah_input::text,'input_unit',r.satuan_input,'ratio_source',r.rasio_satuan::text,'ratio_base',r.rasio_dasar::text,'snapshot',r.snapshot)));
  END LOOP;
 WHEN'receiving'THEN
  SELECT to_jsonb(z)INTO STRICT h FROM lajur.leg_penerimaan_barang68 z WHERE(z.perusahaan_id,z.id,z.jenis)=(t,event,k);
  IF k NOT IN('masuk','balik')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kaki penerimaan tidak didukung';END IF;
  src:=h;
  IF k='balik'THEN SELECT to_jsonb(z)INTO STRICT src FROM lajur.leg_penerimaan_barang68 z WHERE(z.perusahaan_id,z.id,z.jenis)=(t,(h->>'asal_id')::uuid,'masuk');inverse:=(src->>'id')::uuid;inverse_kind:='masuk';END IF;
  SELECT to_jsonb(z)INTO STRICT parent FROM lajur.versi_penerimaan_barang68 z WHERE(z.perusahaan_id,z.id,z.status)=(t,(src->>'versi_id')::uuid,'diakui');
  IF parent->>'dokumen_id'IS DISTINCT FROM src->>'dokumen_id'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Versi penerimaan bukan milik kaki sumber';END IF;
  doc:=(h->>'dokumen_id')::uuid;day:=(h->>'tanggal')::date;n:=(h->>'ordinal')::bigint;g:=(h->>'gudang_id')::uuid;recorded:=(h->>'waktu')::timestamptz;
  direction:=CASE k WHEN'balik'THEN'out'ELSE'in'END;event_kind:=CASE k WHEN'balik'THEN'inverse'ELSE'incoming'END;
  -- Typed raw receipt rows, NOT item_leg_penerimaan68's per-SKU aggregate.
  FOR r IN SELECT i.* FROM lajur.item_penerimaan_barang68 i WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,doc,(parent->>'revisi')::integer)ORDER BY i.urutan LOOP
   IF r.nilai_minor IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Penerimaan fisik tanpa pengakuan bukan sumber stok lot';END IF;
   items:=items||jsonb_build_array(lajur._item_sumber_lot72('receiving:'||r.baris_pesanan::text,r.produk_id,g,direction,r.jumlah_dasar,r.nilai_minor,
    jsonb_build_object('source_document_id',doc,'source_leg_id',src->'id','source_version_id',parent->'id','source_revision',r.revisi,
     'order_item_id',r.baris_pesanan,'raw_item_ordinal',r.urutan,'source_stock_ordinal',src->'ordinal','physical_date',parent->'tanggal_fisik','control_date',src->'tanggal',
     'input_quantity',r.jumlah::text,'input_unit',r.satuan_input,'base_unit',r.satuan_dasar,
     'ratio_source',r.rasio_satuan::text,'ratio_base',r.rasio_dasar::text,'snapshot',r.snapshot)));
  END LOOP;
  -- Exact raw-to-canonical grouped proof; two same-SKU PO rows remain two items.
  IF EXISTS(WITH raw AS(SELECT i.produk_id p,sum(i.jumlah_dasar)q,sum(i.nilai_minor::numeric)v FROM lajur.item_penerimaan_barang68 i
    WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,doc,(parent->>'revisi')::integer)GROUP BY i.produk_id),
   canonical AS(SELECT i.produk_id p,i.jumlah_dasar q,i.nilai_minor::numeric v FROM lajur.item_leg_penerimaan68 i WHERE(i.perusahaan_id,i.dokumen_id)=(t,(src->>'id')::uuid))
   SELECT FROM raw a FULL JOIN canonical b USING(p)WHERE(a.q,a.v)IS DISTINCT FROM(b.q,b.v))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Baris mentah penerimaan tidak cocok dengan kaki stok kanonis';END IF;
 WHEN'transfer'THEN
  SELECT to_jsonb(z)INTO STRICT h FROM lajur.transfer_stok z WHERE(z.perusahaan_id,z.id,z.jenis)=(t,event,k);
  IF k NOT IN('pindah','batal')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kaki transfer tidak didukung';END IF;
  doc:=event;day:=(h->>'tanggal')::date;n:=(h->>'ordinal')::bigint;recorded:=(h->>'waktu')::timestamptz;
  inverse:=(h->>'asal_id')::uuid;inverse_kind:='pindah';event_kind:=CASE k WHEN'batal'THEN'inverse'ELSE'transfer'END;
  FOR idx IN 1..2 LOOP
   g:=(h->>CASE idx WHEN 1 THEN'gudang_asal_id'ELSE'gudang_tujuan_id'END)::uuid;
   direction:=CASE WHEN(idx=1)=(k='pindah')THEN'out'ELSE'in'END;
   items:=items||jsonb_build_array(lajur._item_sumber_lot72('transfer:'||idx,(h->>'produk_id')::uuid,g,direction,(h->>'jumlah_dasar')::numeric,(h->>'nilai')::bigint,
    jsonb_build_object('source_document_id',coalesce(inverse,event),'warehouse_leg',idx,'snapshot',h->'snapshot')));
  END LOOP;
 WHEN'conversion'THEN
  IF k NOT IN('masuk','balik')OR k IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kaki konversi tidak didukung';END IF;
  IF k='balik'THEN
   SELECT to_jsonb(z)INTO STRICT parent FROM lajur.koreksi_konversi_produk z WHERE(z.perusahaan_id,z.id)=(t,event);
   source_id:=(parent->>'asal_id')::uuid;n:=(parent->>'ordinal')::bigint;recorded:=(parent->>'waktu')::timestamptz;inverse:=source_id;inverse_kind:='masuk';
  ELSE source_id:=event;END IF;
  SELECT to_jsonb(z)INTO STRICT h FROM lajur.konversi_produk z WHERE(z.perusahaan_id,z.id)=(t,source_id);
  IF k='masuk'THEN n:=(h->>'ordinal')::bigint;recorded:=(h->>'waktu')::timestamptz;END IF;
  doc:=source_id;day:=(h->>'tanggal')::date;g:=(h->>'gudang_id')::uuid;event_kind:=CASE k WHEN'balik'THEN'inverse'ELSE'conversion'END;
  IF jsonb_typeof(h->'snapshot'->'rincian_bahan')IS DISTINCT FROM'array'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Konversi lama tidak menyimpan rincian bahan mentah; tidak direkonstruksi';END IF;
  FOR r IN SELECT value x,ordinality ord FROM jsonb_array_elements(h->'snapshot'->'rincian_bahan')WITH ORDINALITY LOOP
   v_source_item72:=r.x;
   IF(v_source_item72->>'jumlah_dasar')::numeric=0 THEN CONTINUE;END IF;
   IF(v_source_item72->>'urutan')::integer IS DISTINCT FROM r.ord::integer THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Urutan bahan mentah konversi tidak sah';END IF;
   items:=items||jsonb_build_array(lajur._item_sumber_lot72('material:'||r.ord,(v_source_item72->>'produk')::uuid,g,CASE k WHEN'balik'THEN'in'ELSE'out'END,(v_source_item72->>'jumlah_dasar')::numeric,NULL,
    jsonb_build_object('source_document_id',source_id,'source_stock_ordinal',h->'ordinal','raw_item_ordinal',r.ord,'book_group_key','material:'||(v_source_item72->>'produk'),
     'input_quantity',v_source_item72->'jumlah','input_unit',v_source_item72->'satuan','ratio_source',v_source_item72->'rasio_satuan','ratio_base',v_source_item72->'rasio_dasar','snapshot',v_source_item72)));
  END LOOP;
  IF EXISTS(WITH raw AS(SELECT(x->>'produk')::uuid p,sum((x->>'jumlah_dasar')::numeric)q FROM jsonb_array_elements(h->'snapshot'->'rincian_bahan')x WHERE(x->>'jumlah_dasar')::numeric>0 GROUP BY 1),
   canonical AS(SELECT i.produk_id p,sum(i.jumlah_dasar)q FROM lajur.item_konversi_produk i WHERE(i.perusahaan_id,i.dokumen_id,i.jenis)=(t,source_id,'bahan')GROUP BY 1)
   SELECT FROM raw a FULL JOIN canonical b USING(p)WHERE a.q IS DISTINCT FROM b.q)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bahan mentah konversi tidak cocok dengan agregat stok kanonis';END IF;
  FOR r IN SELECT i.* FROM lajur.item_konversi_produk i WHERE(i.perusahaan_id,i.dokumen_id)=(t,source_id)ORDER BY i.urutan LOOP
   groups:=groups||jsonb_build_array(jsonb_build_object('book_group_key',CASE r.jenis WHEN'bahan'THEN'material:'||r.produk_id::text ELSE'output:'||r.urutan END,
    'canonical_item_ordinal',r.urutan,'product_id',r.produk_id,'warehouse_id',g,'direction',CASE WHEN(r.jenis='bahan')=(k='masuk')THEN'out'ELSE'in'END,
    'quantity_base',trim_scale(r.jumlah_dasar)::text,'book_minor',r.nilai::text));
   IF r.jenis='hasil'THEN
    items:=items||jsonb_build_array(lajur._item_sumber_lot72('output:'||r.urutan,r.produk_id,g,CASE k WHEN'balik'THEN'out'ELSE'in'END,r.jumlah_dasar,r.nilai,
     jsonb_build_object('source_document_id',source_id,'source_stock_ordinal',h->'ordinal','canonical_item_ordinal',r.urutan,'book_group_key','output:'||r.urutan,'snapshot',r.snapshot)));
   END IF;
  END LOOP;
 WHEN'shipment'THEN
  SELECT to_jsonb(z)INTO STRICT h FROM lajur.versi_pengiriman46 z WHERE(z.perusahaan_id,z.id)=(t,event);
  IF k='balik'THEN
   IF h->>'ordinal_balik'IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pengiriman tidak memiliki kaki pembalik stok';END IF;
   SELECT to_jsonb(z)INTO STRICT src FROM lajur.versi_pengiriman46 z WHERE(z.perusahaan_id,z.id)=(t,(h->>'asal_id')::uuid);
   inverse:=(src->>'id')::uuid;inverse_kind:='keluar';n:=(h->>'ordinal_balik')::bigint;
  ELSIF k='keluar'THEN src:=h;n:=(h->>'ordinal_keluar')::bigint;
  ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kaki pengiriman tidak didukung';END IF;
  doc:=(h->>'akar_id')::uuid;day:=(h->>'tanggal')::date;recorded:=(h->>'waktu')::timestamptz;event_kind:=CASE k WHEN'balik'THEN'inverse'ELSE'outgoing'END;
  items:=jsonb_build_array(lajur._item_sumber_lot72('shipment:'||(src->>'item_id'),(src->>'produk_id')::uuid,(src->>'gudang_id')::uuid,
   CASE k WHEN'balik'THEN'in'ELSE'out'END,(src->>'jumlah_dasar')::numeric,(src->>'hpp')::bigint,
   jsonb_build_object('source_document_id',src->'id','order_item_id',src->'item_id','input_quantity',src->'jumlah','input_unit',src->'satuan',
    'ratio_source',src->'rasio_satuan','ratio_base',src->'rasio_dasar','snapshot',src->'snapshot')));
 WHEN'sale','sales_return'THEN
  -- Legacy31 has no gerakan47. New physical51 legs (including inverse) are
  -- read from the typed immutable movement, never a monetary-version reader.
  SELECT to_jsonb(z)INTO h FROM lajur.gerakan_penjualan47 z WHERE(z.perusahaan_id,z.peristiwa_id,z.kaki)=(t,event,k);
  IF h IS NULL THEN
   IF m<>'sale'OR k<>'keluar'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kaki fisik penjualan/retur tidak tersedia';END IF;
   SELECT to_jsonb(z)INTO STRICT h FROM lajur.faktur_barang_stok z WHERE(z.perusahaan_id,z.id)=(t,event);
   doc:=event;day:=(h->>'tanggal')::date;n:=(h->>'ordinal')::bigint;recorded:=(h->>'waktu')::timestamptz;event_kind:='outgoing';
   FOR r IN SELECT i.* FROM lajur.item_faktur_barang_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(t,event)ORDER BY i.urutan LOOP
    items:=items||jsonb_build_array(lajur._item_sumber_lot72('sale31:'||r.urutan,r.produk_id,(h->>'gudang_id')::uuid,'out',r.jumlah_dasar,r.hpp,
     jsonb_build_object('source_document_id',event,'raw_item_ordinal',r.urutan,'input_quantity',r.jumlah::text,'input_unit',r.satuan,
      'ratio_source',r.rasio_satuan::text,'ratio_base',r.rasio_dasar::text,'snapshot',r.snapshot)));
   END LOOP;
  ELSE
   IF(m='sale'AND k NOT IN('keluar','balik'))OR(m='sales_return'AND k NOT IN('retur','retur_balik'))THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Modul dan kaki fisik penjualan berbeda';END IF;
   SELECT to_jsonb(z)INTO STRICT parent FROM lajur.peristiwa_penjualan47 z WHERE(z.perusahaan_id,z.id)=(t,event);
   IF parent->>'jenis'IS DISTINCT FROM(CASE m WHEN'sale'THEN'tagihan'ELSE'retur'END)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jenis peristiwa penjualan tidak sesuai kaki stok';END IF;
   doc:=(parent->>'akar_id')::uuid;day:=(parent->>'tanggal')::date;n:=(h->>'ordinal')::bigint;recorded:=(parent->>'waktu')::timestamptz;
   inverse:=(h->'snapshot'->>'sumber_fisik')::uuid;inverse_kind:=CASE m WHEN'sale'THEN'keluar'ELSE'retur'END;
   direction:=CASE WHEN k IN('keluar','retur_balik')THEN'out'ELSE'in'END;
   event_kind:=CASE WHEN k IN('balik','retur_balik')THEN'inverse'WHEN k='retur'THEN'incoming'ELSE'outgoing'END;
   IF jsonb_typeof(h->'snapshot'->'item')IS DISTINCT FROM'array'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Vektor fisik penjualan tidak lengkap';END IF;
   FOR r IN SELECT value x,ordinality ord FROM jsonb_array_elements(h->'snapshot'->'item')WITH ORDINALITY LOOP
    v_source_item72:=r.x;
    items:=items||jsonb_build_array(lajur._item_sumber_lot72('physical51:'||(v_source_item72->>'id'),(v_source_item72->>'produk')::uuid,(v_source_item72->>'gudang_id')::uuid,direction,
     (v_source_item72->>'jumlah_dasar')::numeric,(v_source_item72->>'hpp_minor')::bigint,jsonb_build_object('source_document_id',coalesce(inverse,event),'raw_item_id',v_source_item72->'id','raw_item_ordinal',r.ord,'snapshot',v_source_item72)));
   END LOOP;
  END IF;
 WHEN'purchase_return'THEN
  SELECT to_jsonb(z)INTO STRICT h FROM lajur.leg_penyelesaian69 z JOIN lajur.dokumen_penyelesaian69 d ON(d.perusahaan_id,d.id)=(z.perusahaan_id,z.dokumen_id)
   WHERE(z.perusahaan_id,z.id,z.jenis,d.jenis)=(t,event,k,'return');
  IF k NOT IN('posting','balik')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kaki retur pembelian tidak didukung';END IF;
  src:=h;
  IF k='balik'THEN SELECT to_jsonb(z)INTO STRICT src FROM lajur.leg_penyelesaian69 z WHERE(z.perusahaan_id,z.id,z.jenis)=(t,(h->>'asal_id')::uuid,'posting');inverse:=(src->>'id')::uuid;inverse_kind:='posting';END IF;
  SELECT to_jsonb(z)INTO STRICT parent FROM lajur.versi_penyelesaian69 z WHERE(z.perusahaan_id,z.id)=(t,(src->>'versi_id')::uuid);
  doc:=(h->>'dokumen_id')::uuid;day:=(h->>'tanggal')::date;n:=(h->>'ordinal_stok')::bigint;recorded:=(h->>'waktu')::timestamptz;
  IF parent->>'dokumen_id'IS DISTINCT FROM doc::text THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Versi retur bukan milik kaki sumber';END IF;
  direction:=CASE k WHEN'balik'THEN'in'ELSE'out'END;event_kind:=CASE k WHEN'balik'THEN'inverse'ELSE'outgoing'END;
  FOR r IN SELECT i.* FROM lajur.item_penyelesaian69 i WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,doc,(parent->>'revisi')::integer)ORDER BY i.urutan LOOP
   items:=items||jsonb_build_array(lajur._item_sumber_lot72('purchase_return:'||r.baris_pesanan::text,r.produk_id,r.gudang_id,direction,r.jumlah_dasar,r.nilai_minor,
    jsonb_build_object('source_document_id',doc,'source_leg_id',src->'id','source_version_id',parent->'id','source_revision',r.revisi,
     'order_item_id',r.baris_pesanan,'raw_item_ordinal',r.urutan,'input_quantity',r.jumlah::text,'input_unit',r.satuan,'base_unit',r.satuan_dasar,'snapshot',r.snapshot)));
  END LOOP;
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Modul sumber lot tidak didukung';END CASE;
 IF doc IS NULL OR day IS NULL OR NOT isfinite(day)OR day NOT BETWEEN '0001-01-01'::date AND'9999-12-31'::date
 OR n IS NULL OR n<0 OR(m<>'opening'AND n=0)OR recorded IS NULL OR jsonb_array_length(items)NOT BETWEEN 1 AND 100
 OR(event_kind='inverse')IS DISTINCT FROM(inverse IS NOT NULL)
 OR jsonb_array_length(items)<>(SELECT count(DISTINCT x->>'source_item_key')FROM jsonb_array_elements(items)x)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber fisik kanonis tidak lengkap, tidak unik atau bukan kaki stok';END IF;
 result:=jsonb_build_object('contract','physical-source72-v1','company_id',t,'module',m,'canonical_leg_id',event,'kind',k,
  'document_id',doc,'date',day,'stock_ordinal',n,'recorded_at',recorded,'event_kind',event_kind,
  'original_leg_id',inverse,'original_kind',CASE WHEN inverse IS NULL THEN NULL ELSE inverse_kind END,'items',items,'book_groups',groups);
 RETURN result||jsonb_build_object('source_hash',lajur._hash_sumber_lot72(result));
END $$;

-- Callable proof only. Root must attach it within a complete atomic adapter and
-- prove activation/frontier, lot origin quantities/values, inverse allocations,
-- available balances under locks, genealogy and all outbound gates separately.
CREATE FUNCTION lajur._bukti_sumber_kanonis_lot72(p_event uuid,p_expected jsonb)RETURNS void
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE t uuid;e lajur.peristiwa_lot72%ROWTYPE;s jsonb;old_source jsonb;expected_kind text;policy lajur.kebijakan_lot72%ROWTYPE;original lajur.peristiwa_lot72%ROWTYPE;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 SELECT *INTO STRICT e FROM lajur.peristiwa_lot72 WHERE(perusahaan_id,id)=(t,p_event);
 IF e.jenis='activation'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Aktivasi memerlukan proof frontier tersendiri, bukan sumber kanonis fiktif';END IF;
 s:=lajur._sumber_kanonis_lot72(t,e.modul_kanonis,e.event_kanonis,e.jenis_kaki,p_expected);
 expected_kind:=s->>'event_kind';
 IF e.jenis='historical_inverse'THEN
  IF expected_kind<>'inverse'OR e.asal_id IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kompensasi histori harus terikat pembalik kanonis yang benar';END IF;
  SELECT *INTO STRICT policy FROM lajur.kebijakan_lot72 WHERE(perusahaan_id,id)=(t,e.kebijakan_id);
  old_source:=lajur._sumber_kanonis_lot72(t,e.modul_kanonis,(s->>'original_leg_id')::uuid,s->>'original_kind',p_expected);
  IF EXISTS(SELECT FROM lajur.peristiwa_lot72 WHERE perusahaan_id=t AND modul_kanonis=e.modul_kanonis
    AND event_kanonis=(s->>'original_leg_id')::uuid AND jenis_kaki=s->>'original_kind')
   OR (CASE WHEN e.modul_kanonis='opening'THEN
      jsonb_typeof(policy.manifest->'opening_source_ids')IS DISTINCT FROM'array'OR NOT(policy.manifest->'opening_source_ids'?(s->>'original_leg_id'))
     ELSE(old_source->>'stock_ordinal')::bigint>policy.frontier END) THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Asal bukan histori sebelum aktivasi; pembalik tracked wajib tepat';END IF;
  expected_kind:='historical_inverse';
 END IF;
 IF e.id IS DISTINCT FROM lajur._id_event_kanonis_lot72(t,e.modul_kanonis,e.event_kanonis,e.jenis_kaki)
 OR(e.dokumen_id,e.tanggal,e.ordinal_stok,e.jenis,e.sumber)IS DISTINCT FROM
 ((s->>'document_id')::uuid,(s->>'date')::date,(s->>'stock_ordinal')::bigint,expected_kind,s->'items')THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti lot berbeda dari identitas atau baris mentah sumber kanonis';END IF;
 IF e.jenis='inverse'THEN
  SELECT *INTO STRICT original FROM lajur.peristiwa_lot72 WHERE(perusahaan_id,id)=(t,e.asal_id);
  IF(original.modul_kanonis,original.event_kanonis,original.jenis_kaki)IS DISTINCT FROM(e.modul_kanonis,(s->>'original_leg_id')::uuid,s->>'original_kind')THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik lot harus merujuk tepat kaki stok asal';END IF;
 END IF;
END $$;

REVOKE ALL ON FUNCTION lajur._hash_sumber_lot72(jsonb),lajur._pin_sumber_lot72(text),lajur._cek_pin_sumber_lot72(text,jsonb),
 lajur._item_sumber_lot72(text,uuid,uuid,text,numeric,bigint,jsonb),lajur._id_event_kanonis_lot72(uuid,text,uuid,text),
 lajur._sumber_kanonis_lot72(uuid,text,uuid,text,jsonb),lajur._bukti_sumber_kanonis_lot72(uuid,jsonb)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
