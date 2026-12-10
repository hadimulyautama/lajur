-- Private readonly catalogs. No lot balance, document, stock or journal writer.
-- Public facade/registry and exact schema installation are owned by integrator.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._pilihan_konversi_lot72(t uuid,kind text,p jsonb) RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE ctx uuid;k text;doc uuid;q text:='';pattern text;page_no integer:=1;size_no integer:=20;
 offset_no bigint;n bigint;rows jsonb;f record;raw jsonb;item jsonb;meta jsonb;ident uuid;
 output_quantity numeric;reference_quantity numeric;quantity_base numeric;prior jsonb;side_state jsonb:='{}';
 materials jsonb:='[]';sides jsonb:='[]';side_ids uuid[]:=ARRAY[]::uuid[];main_meta jsonb;
BEGIN
 SELECT x.perusahaan_id INTO STRICT ctx FROM lajur._konteks_pemesanan44()x;
 IF t IS NULL OR t IS DISTINCT FROM ctx THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Katalog bukan milik perusahaan aktif';END IF;
 IF kind IS NULL OR kind NOT IN('warehouses','products','accounts','formulas','formula')
 OR jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?'company_id')
 OR p-ARRAY['company_id','id','warehouse_id','product_id','q','page','per_page']::text[]<>'{}'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Operasi atau filter katalog konversi tidak sesuai';END IF;
 IF jsonb_typeof(p->'company_id')IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas perusahaan harus berupa teks';END IF;
 IF lajur._id_penerimaan68(p->>'company_id')IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Katalog bukan milik perusahaan aktif';END IF;
 FOREACH k IN ARRAY ARRAY['id','warehouse_id','product_id']LOOP
  IF p?k AND jsonb_typeof(p->k)NOT IN('string','null')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tipe identitas filter katalog tidak sesuai';END IF;
 END LOOP;
 IF p?'q'THEN
  IF jsonb_typeof(p->'q')IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pencarian harus berupa teks';END IF;
  q:=lajur._teks_penerimaan68(p->>'q',120,false);
 END IF;
 IF p?'page'THEN
  IF jsonb_typeof(p->'page')IS DISTINCT FROM'number'OR p->>'page'!~'^[1-9][0-9]{0,5}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nomor halaman harus berupa bilangan bulat positif';END IF;
  page_no:=(p->>'page')::integer;
  IF page_no>100000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nomor halaman melampaui batas';END IF;
 END IF;
 IF p?'per_page'THEN
  IF jsonb_typeof(p->'per_page')IS DISTINCT FROM'number'OR p->>'per_page'NOT IN('10','20','50','100')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih 10, 20, 50 atau 100 per halaman';END IF;
  size_no:=(p->>'per_page')::integer;
 END IF;
 doc:=CASE WHEN p->>'id'IS NOT NULL THEN lajur._id_penerimaan68(p->>'id')END;
 IF(kind='formula')IS DISTINCT FROM(doc IS NOT NULL)OR p->>'warehouse_id'IS NOT NULL OR p->>'product_id'IS NOT NULL
 OR(kind='formula'AND(q<>''OR page_no<>1 OR size_no<>20))THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter tidak sesuai dengan jenis katalog';END IF;
 IF kind='formula'THEN
  SELECT m.revisi,m.snapshot,a.payload,a.snapshot audit_snapshot,x.sku,x.nama INTO f
   FROM lajur.produk_manufaktur m
   JOIN lajur.audit_produk_manufaktur a ON(a.perusahaan_id,a.produk_id,a.revisi)=(m.perusahaan_id,m.produk_id,m.revisi)
   JOIN lajur.produk x ON(x.perusahaan_id,x.id)=(m.perusahaan_id,m.produk_id)
   JOIN lajur.profil_persediaan profile ON(profile.perusahaan_id,profile.produk_id)=(x.perusahaan_id,x.id)AND profile.aktif
   WHERE(m.perusahaan_id,m.produk_id)=(t,doc)AND x.aktif AND x.jenis='barang';
  IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
  raw:=f.payload->'formula';
  IF f.snapshot IS DISTINCT FROM f.audit_snapshot OR jsonb_typeof(raw)IS DISTINCT FROM'object'
  OR NOT(raw?&ARRAY['satuan_hasil','jumlah_hasil','bahan','hasil_samping'])
  OR jsonb_typeof(raw->'satuan_hasil')IS DISTINCT FROM'string'
  OR jsonb_typeof(raw->'jumlah_hasil')NOT IN('string','null')
  OR jsonb_typeof(raw->'bahan')IS DISTINCT FROM'array'OR jsonb_typeof(raw->'hasil_samping')IS DISTINCT FROM'array'THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot formula tidak cocok dengan revisi audit';END IF;
  IF jsonb_array_length(raw->'bahan')NOT BETWEEN 1 AND 20 OR jsonb_array_length(raw->'hasil_samping')>20 THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah baris snapshot formula di luar kontrak';END IF;
  main_meta:=lajur.snapshot_barang_stok26(t,doc,raw->>'satuan_hasil');
  output_quantity:=CASE WHEN raw->>'jumlah_hasil'IS NOT NULL THEN lajur._jumlah_lot72(raw->>'jumlah_hasil',false)END;
  -- Keep original material ordinals and reference quantities, including NULL.
  -- The current master supplies validated unit ratios, not browser labels.
  FOR item IN SELECT value FROM jsonb_array_elements(raw->'bahan')LOOP
   IF jsonb_typeof(item)IS DISTINCT FROM'object'OR NOT(item?&ARRAY['produk','satuan','jumlah'])
   OR jsonb_typeof(item->'produk')IS DISTINCT FROM'string'OR jsonb_typeof(item->'satuan')IS DISTINCT FROM'string'
   OR jsonb_typeof(item->'jumlah')NOT IN('string','null')THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Referensi bahan formula tidak lengkap';END IF;
   ident:=lajur._id_penerimaan68(item->>'produk');meta:=lajur.snapshot_barang_stok26(t,ident,item->>'satuan');
   reference_quantity:=CASE WHEN item->>'jumlah'IS NOT NULL THEN lajur._jumlah_lot72(item->>'jumlah',true)END;
   materials:=materials||jsonb_build_array(jsonb_build_object('product',jsonb_build_object('value',ident,'label',meta->>'sku'||' · '||(meta->>'nama')),
    'unit',meta->>'satuan','quantity',CASE WHEN reference_quantity IS NOT NULL THEN trim_scale(reference_quantity)::text END,
    'base_unit',meta->>'dasar','ratio_source',meta->>'rasio_satuan','ratio_base',meta->>'rasio_dasar'));
  END LOOP;
  -- Legacy formula editor can contain repeated side SKU rows. Canonical30
  -- needs one output per SKU: aggregate only reference quantities in base unit,
  -- retaining first occurrence order. Any unknown reference keeps it NULL.
  FOR item IN SELECT value FROM jsonb_array_elements(raw->'hasil_samping')LOOP
   IF jsonb_typeof(item)IS DISTINCT FROM'object'OR NOT(item?&ARRAY['produk','satuan','jumlah'])
   OR jsonb_typeof(item->'produk')IS DISTINCT FROM'string'OR jsonb_typeof(item->'satuan')IS DISTINCT FROM'string'
   OR jsonb_typeof(item->'jumlah')NOT IN('string','null')THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Referensi hasil samping formula tidak lengkap';END IF;
   ident:=lajur._id_penerimaan68(item->>'produk');meta:=lajur.snapshot_barang_stok26(t,ident,item->>'satuan');
   IF ident=doc THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hasil samping tidak boleh mengulangi hasil utama';END IF;
   reference_quantity:=CASE WHEN item->>'jumlah'IS NOT NULL THEN lajur._jumlah_lot72(item->>'jumlah',true)END;
   quantity_base:=CASE WHEN reference_quantity IS NULL THEN NULL WHEN reference_quantity=0 THEN 0
    ELSE lajur.konversi_jumlah_stok26(reference_quantity,(meta->>'rasio_satuan')::numeric,(meta->>'rasio_dasar')::numeric)END;
   prior:=side_state->ident::text;
   IF prior IS NULL THEN side_ids:=array_append(side_ids,ident);
   ELSE quantity_base:=quantity_base+(prior->>'quantity')::numeric;END IF;
   IF quantity_base>1000000000 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah acuan hasil samping melampaui batas';END IF;
   side_state:=side_state||jsonb_build_object(ident::text,jsonb_build_object('product',jsonb_build_object('value',ident,'label',meta->>'sku'||' · '||(meta->>'nama')),
    'unit',meta->>'dasar','quantity',CASE WHEN quantity_base IS NOT NULL THEN trim_scale(quantity_base)::text END,
    'base_unit',meta->>'dasar','ratio_source','1','ratio_base','1'));
  END LOOP;
  FOREACH ident IN ARRAY side_ids LOOP sides:=sides||jsonb_build_array(side_state->ident::text);END LOOP;
  RETURN jsonb_build_object('product',jsonb_build_object('value',doc,'label',f.sku||' · '||f.nama),'revision',f.revisi,
   'output',jsonb_build_object('quantity',CASE WHEN output_quantity IS NOT NULL THEN trim_scale(output_quantity)::text END,'unit',main_meta->>'satuan'),
   'materials',materials,'byproducts',sides);
 END IF;
 offset_no:=(page_no::bigint-1)*size_no;
 -- Literal substring search: wildcard characters in q are escaped, never SQL.
 pattern:='%'||replace(replace(replace(q,E'\\',E'\\\\'),'%',E'\\%'),'_',E'\\_')||'%';
 WITH choices AS MATERIALIZED(
  SELECT g.id::text value,g.kode||' · '||g.nama label,lower(g.nama) sort_name
   FROM lajur.gudang g WHERE kind='warehouses'AND g.perusahaan_id=t AND g.aktif
  UNION ALL
  SELECT x.id::text,x.sku||' · '||x.nama,lower(x.nama)
   FROM lajur.produk x JOIN lajur.profil_persediaan profile ON(profile.perusahaan_id,profile.produk_id)=(x.perusahaan_id,x.id)AND profile.aktif
   WHERE kind IN('products','formulas')AND x.perusahaan_id=t AND x.aktif AND x.jenis='barang'
   AND(kind='products'OR EXISTS(SELECT FROM lajur.produk_manufaktur m WHERE(m.perusahaan_id,m.produk_id)=(t,x.id)))
   AND EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,profile.akun_persediaan)AND r.aktif AND r.kategori='aset'AND r.saldo_normal='debit'
    AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(t,r.kode)AND c.aktif))
   AND EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,profile.akun_hpp)AND r.aktif AND r.kategori='beban'AND r.saldo_normal='debit'
    AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(t,r.kode)AND c.aktif))
  UNION ALL
  SELECT r.kode,r.kode||' · '||r.nama,lower(r.nama)FROM lajur.rekening r
   WHERE kind='accounts'AND r.perusahaan_id=t AND r.aktif AND r.kategori='beban'AND r.saldo_normal='debit'
   AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(t,r.kode)AND c.aktif)
 ),filtered AS MATERIALIZED(SELECT *FROM choices WHERE label ILIKE pattern ESCAPE E'\\'),
 paged AS(SELECT *FROM filtered ORDER BY sort_name,value LIMIT size_no OFFSET offset_no)
 SELECT(SELECT count(*)FROM filtered),coalesce((SELECT jsonb_agg(jsonb_build_object('value',value,'label',label)ORDER BY sort_name,value)FROM paged),'[]'::jsonb)INTO n,rows;
 RETURN jsonb_build_object('items',rows,'pagination',jsonb_build_object('page',page_no,'per_page',size_no,'total',n,'more',offset_no+jsonb_array_length(rows)<n));
END $$;
REVOKE ALL ON FUNCTION lajur._pilihan_konversi_lot72(uuid,text,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
