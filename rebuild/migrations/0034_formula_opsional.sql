-- Optional planned quantities only. Actual conversion controls remain unchanged.
CREATE OR REPLACE FUNCTION lajur.snapshot_formula_manufaktur28(p_t uuid,p_id uuid,p_versi integer,p_raw jsonb)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE item jsonb;rec jsonb;bahan jsonb:='[]';samping jsonb:='[]';biaya jsonb:='[]';utama jsonb;account lajur.rekening%ROWTYPE;
 total numeric:=0;v numeric;inaktif boolean;p lajur.produk%ROWTYPE;
BEGIN
 IF jsonb_typeof(p_raw) IS DISTINCT FROM 'object' OR NOT(p_raw?&ARRAY['jumlah_hasil','satuan_hasil','bahan','hasil_samping','biaya','catatan'])
 OR p_raw-ARRAY['jumlah_hasil','satuan_hasil','bahan','hasil_samping','biaya','catatan']::text[]<>'{}'
 OR jsonb_typeof(p_raw->'catatan') IS DISTINCT FROM 'string' OR length(p_raw->>'catatan')>500 OR p_raw->>'catatan'<>btrim(p_raw->>'catatan')
 OR p_raw->>'catatan'~'[[:cntrl:]]' OR p_raw->>'catatan'~U&'[\007F-\009F]' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Formula produksi tidak valid';END IF;
 IF jsonb_typeof(p_raw->'bahan') IS DISTINCT FROM 'array' OR jsonb_array_length(p_raw->'bahan') NOT BETWEEN 1 AND 20
 OR jsonb_typeof(p_raw->'hasil_samping') IS DISTINCT FROM 'array' OR jsonb_array_length(p_raw->'hasil_samping')>20
 OR jsonb_typeof(p_raw->'biaya') IS DISTINCT FROM 'array' OR jsonb_array_length(p_raw->'biaya')>20 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa jumlah baris bahan, hasil samping dan biaya (maksimal20)';END IF;
 SELECT * INTO STRICT p FROM lajur.produk WHERE(perusahaan_id,id)=(p_t,p_id);inaktif:=NOT p.aktif;
 utama:=lajur.baris_manufaktur28(p_t,p_id,p_raw->>'satuan_hasil',p_raw->>'jumlah_hasil',p_id,p_versi,inaktif);
 IF (utama->>'jumlah')::numeric<=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah hasil utama rencana harus positif; kosongkan jika belum ditetapkan';END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(p_raw->'bahan') LOOP
  IF jsonb_typeof(item) IS DISTINCT FROM 'object' OR NOT(item?&ARRAY['produk','satuan','jumlah']) OR item-ARRAY['produk','satuan','jumlah']::text[]<>'{}' THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Baris bahan tidak lengkap';END IF;
  rec:=lajur.baris_manufaktur28(p_t,(item->>'produk')::uuid,item->>'satuan',item->>'jumlah',p_id,p_versi,inaktif);
  bahan:=bahan||jsonb_build_array(rec);
 END LOOP;
 FOR item IN SELECT value FROM jsonb_array_elements(p_raw->'hasil_samping') LOOP
  IF jsonb_typeof(item) IS DISTINCT FROM 'object' OR NOT(item?&ARRAY['produk','satuan','jumlah']) OR item-ARRAY['produk','satuan','jumlah']::text[]<>'{}' THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Baris hasil samping tidak lengkap';END IF;
  rec:=lajur.baris_manufaktur28(p_t,(item->>'produk')::uuid,item->>'satuan',item->>'jumlah',p_id,p_versi,inaktif);
  samping:=samping||jsonb_build_array(rec);
 END LOOP;
 FOR item IN SELECT value FROM jsonb_array_elements(p_raw->'biaya') LOOP
  IF jsonb_typeof(item) IS DISTINCT FROM 'object' OR NOT(item?&ARRAY['akun','nilai']) OR item-ARRAY['akun','nilai']::text[]<>'{}'
   OR jsonb_typeof(item->'nilai') IS DISTINCT FROM 'number' OR(item->>'nilai')!~'^[0-9]{1,15}$' THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Biaya produksi rencana tidak valid';END IF;
  v:=(item->>'nilai')::numeric;
  SELECT * INTO account FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(p_t,item->>'akun');
  IF account.kode IS NULL OR account.kategori<>'beban' OR account.saldo_normal<>'debit'
   OR EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(p_t,account.kode) AND c.aktif)
   OR(NOT inaktif AND NOT account.aktif) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun biaya produksi yang dapat diposting';END IF;
  total:=total+v;
  biaya:=biaya||jsonb_build_array(jsonb_build_object('akun',account.kode,'nama',account.nama,'nilai',v));
 END LOOP;
 IF total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total biaya produksi rencana melebihi batas';END IF;
 RETURN jsonb_build_object('mode','standar','kontrak','manufaktur-master28-v1','produk',to_jsonb(p),
  'hasil_utama',utama,'bahan',bahan,'hasil_samping',samping,'biaya',biaya,'total_biaya_produksi',total,'catatan',p_raw->>'catatan');
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_formula_manufaktur28(uuid,uuid,integer,jsonb) FROM PUBLIC;

ALTER FUNCTION lajur.snapshot_formula_manufaktur28(uuid,uuid,integer,jsonb) SET lajur.formula_opsional_reader_required='1';

-- Bounded release metadata only; application roles keep registry table access closed.
CREATE FUNCTION lajur.registri_formula34() RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0034_formula_opsional'
$$;
REVOKE ALL ON FUNCTION lajur.registri_formula34() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_formula34() TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
