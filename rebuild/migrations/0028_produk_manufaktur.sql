-- Standalone manufacturing MASTER. No stock, valuation, period or journal event.
CREATE TABLE lajur.produk_manufaktur (
 perusahaan_id uuid NOT NULL, produk_id uuid NOT NULL, revisi integer NOT NULL CHECK(revisi>0),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,produk_id), FOREIGN KEY(perusahaan_id,produk_id) REFERENCES lajur.produk(perusahaan_id,id)
);
CREATE TABLE lajur.audit_produk_manufaktur (
 perusahaan_id uuid NOT NULL, permintaan_id uuid NOT NULL, produk_id uuid NOT NULL,
 revisi integer NOT NULL CHECK(revisi>0), revisi_produk integer NOT NULL CHECK(revisi_produk>0),
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id), waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'), snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,permintaan_id), UNIQUE(perusahaan_id,produk_id,revisi),
 FOREIGN KEY(perusahaan_id,produk_id) REFERENCES lajur.produk_manufaktur(perusahaan_id,produk_id)
);
DO $rls$
DECLARE tab text;
BEGIN
 FOREACH tab IN ARRAY ARRAY['produk_manufaktur','audit_produk_manufaktur'] LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',tab);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',tab);
  EXECUTE format('CREATE POLICY batas_perusahaan ON lajur.%I USING (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',tab);
 END LOOP;
END $rls$;
CREATE TRIGGER audit_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.audit_produk_manufaktur
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE TRIGGER master_tetap BEFORE DELETE OR TRUNCATE ON lajur.produk_manufaktur
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.produk_manufaktur,lajur.audit_produk_manufaktur FROM PUBLIC;

-- FORCE RLS also applies inside the owner-definer proof. Only that non-login
-- owner may read its bound actor/company's old product audit; tenant ACLs stay closed.
CREATE POLICY baca_bukti_manufaktur28 ON lajur.audit_produk FOR SELECT TO lajur_pilot_owner
 USING((pengguna_id,perusahaan_id) IN(SELECT * FROM lajur.konteks()));

-- Internal-only manufacturing goods need not pretend to be bought or sold.
-- The deferred product proof below requires their manufacturing master at COMMIT.
DO $internal$
DECLARE constraint_name text;
BEGIN
 SELECT conname INTO STRICT constraint_name FROM pg_constraint WHERE conrelid='lajur.produk'::regclass AND contype='c'
 AND lower(regexp_replace(pg_get_expr(conbin,conrelid),'[[:space:]]','','g')) IN('(dijualordibeli)','dijualordibeli');
 EXECUTE format('ALTER TABLE lajur.produk DROP CONSTRAINT %I',constraint_name);
 ALTER TABLE lajur.produk ADD CONSTRAINT produk_internal_manufaktur CHECK(dijual OR dibeli OR jenis='barang');
END $internal$;

CREATE FUNCTION lajur.awal_manufaktur28() RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off'
 OR pg_current_xact_id_if_assigned() IS NOT NULL OR EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted AND mode='ExclusiveLock') THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Simpan memerlukan satu permintaan dalam transaksi READ COMMITTED baru';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur.awal_manufaktur28() FROM PUBLIC;

CREATE FUNCTION lajur.produk_input_manufaktur28(p jsonb) RETURNS jsonb LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE prices text;k text;r jsonb;ratios jsonb;
BEGIN
 IF jsonb_typeof(p) IS DISTINCT FROM 'object' OR NOT(p?&ARRAY['sku','nama','kategori','deskripsi','dasar','dijual','dibeli','jual','beli','akun_jual','akun_beli','aktif','konversi'])
 OR p-ARRAY['sku','nama','kategori','deskripsi','dasar','dijual','dibeli','jual','beli','akun_jual','akun_beli','aktif','konversi']::text[]<>'{}' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian produk manufaktur tidak lengkap';END IF;
 FOREACH k IN ARRAY ARRAY['sku','nama','kategori','deskripsi','dasar'] LOOP
  IF jsonb_typeof(p->k) IS DISTINCT FROM 'string' OR p->>k<>btrim(p->>k) OR p->>k~'[[:cntrl:]]' OR p->>k~U&'[\007F-\009F]' THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Teks produk tidak valid';END IF;
 END LOOP;
 FOREACH k IN ARRAY ARRAY['dijual','dibeli','aktif'] LOOP
  IF jsonb_typeof(p->k) IS DISTINCT FROM 'boolean' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilihan produk tidak valid';END IF;
 END LOOP;
 FOREACH k IN ARRAY ARRAY['jual','beli'] LOOP
  IF p->k<>'null'::jsonb AND (jsonb_typeof(p->k) IS DISTINCT FROM 'string' OR p->>k!~'^[0-9]{1,16}([.][0-9]{1,2})?$') THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Harga acuan tidak valid';END IF;
 END LOOP;
 FOREACH k IN ARRAY ARRAY['akun_jual','akun_beli'] LOOP
  IF p->k<>'null'::jsonb AND (jsonb_typeof(p->k) IS DISTINCT FROM 'string' OR p->>k!~'^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$') THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun acuan tidak valid';END IF;
 END LOOP;
 IF jsonb_typeof(p->'konversi') IS DISTINCT FROM 'array' OR jsonb_array_length(p->'konversi')>20 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Konversi satuan tidak valid';END IF;
 ratios:='[]';
 FOR r IN SELECT value FROM jsonb_array_elements(p->'konversi') LOOP
  IF jsonb_typeof(r) IS DISTINCT FROM 'object' OR NOT(r?&ARRAY['satuan','qty_satuan','qty_dasar']) OR r-ARRAY['satuan','qty_satuan','qty_dasar']::text[]<>'{}'
  OR r->>'satuan'!~'^[a-z0-9][a-z0-9_-]{0,23}$' OR r->>'qty_satuan'!~'^[0-9]{1,10}([.][0-9]{1,6})?$' OR r->>'qty_dasar'!~'^[0-9]{1,10}([.][0-9]{1,6})?$' THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Rasio satuan tidak valid';END IF;
  ratios:=ratios||jsonb_build_array(jsonb_build_object('satuan',r->>'satuan','qty_satuan',trim_scale((r->>'qty_satuan')::numeric)::text,'qty_dasar',trim_scale((r->>'qty_dasar')::numeric)::text));
 END LOOP;
 SELECT coalesce(jsonb_agg(value ORDER BY value->>'satuan'),'[]') INTO ratios FROM jsonb_array_elements(ratios);
 RETURN p||jsonb_build_object('jual',CASE WHEN p->'jual'='null' THEN NULL ELSE trim_scale((p->>'jual')::numeric)::text END,
 'beli',CASE WHEN p->'beli'='null' THEN NULL ELSE trim_scale((p->>'beli')::numeric)::text END,'konversi',ratios);
END $$;
REVOKE ALL ON FUNCTION lajur.produk_input_manufaktur28(jsonb) FROM PUBLIC;

CREATE FUNCTION lajur.produk_aktual_manufaktur28(p_t uuid,p_id uuid) RETURNS jsonb LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('sku',p.sku,'nama',p.nama,'kategori',p.kategori,'deskripsi',p.deskripsi,'dasar',p.dasar,'dijual',p.dijual,'dibeli',p.dibeli,
 'jual',CASE WHEN p.jual IS NULL THEN NULL ELSE trim_scale(p.jual)::text END,'beli',CASE WHEN p.beli IS NULL THEN NULL ELSE trim_scale(p.beli)::text END,
 'akun_jual',p.akun_jual,'akun_beli',p.akun_beli,'aktif',p.aktif,
 'konversi',(SELECT coalesce(jsonb_agg(jsonb_build_object('satuan',k.satuan,'qty_satuan',trim_scale(k.qty_satuan)::text,'qty_dasar',trim_scale(k.qty_dasar)::text) ORDER BY k.satuan),'[]') FROM lajur.konversi_satuan k WHERE(k.perusahaan_id,k.produk_id)=(p_t,p_id)))
 FROM lajur.produk p WHERE(p.perusahaan_id,p.id)=(p_t,p_id)
$$;
REVOKE ALL ON FUNCTION lajur.produk_aktual_manufaktur28(uuid,uuid) FROM PUBLIC;

CREATE FUNCTION lajur.baris_manufaktur28(p_t uuid,p_id uuid,p_unit text,p_jumlah text,p_utama uuid,p_versi integer,p_inaktif boolean)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE p lajur.produk%ROWTYPE;u lajur.satuan%ROWTYPE;rs numeric;rd numeric;q numeric;qb numeric;versi integer;
BEGIN
 SELECT * INTO p FROM lajur.produk WHERE(perusahaan_id,id)=(p_t,p_id) AND jenis='barang';
 SELECT * INTO u FROM lajur.satuan WHERE(perusahaan_id,kode)=(p_t,p_unit);
 IF p.id IS NULL OR u.kode IS NULL OR(NOT p_inaktif AND NOT p.aktif) THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih Barang dan satuan milik perusahaan yang sesuai statusnya';END IF;
 IF p_unit=p.dasar THEN rs:=1;rd:=1;
 ELSE SELECT qty_satuan,qty_dasar INTO rs,rd FROM lajur.konversi_satuan WHERE(perusahaan_id,produk_id,satuan)=(p_t,p_id,p_unit);
 END IF;
 IF rs IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Satuan bukan milik barang ini';END IF;
 IF p_jumlah IS NULL THEN q:=NULL;qb:=NULL;
 ELSE
  IF p_jumlah!~'^[0-9]{1,10}([.][0-9]{1,6})?$' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah rencana maksimal enam desimal';END IF;
  q:=p_jumlah::numeric;
  IF q>1000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah rencana melebihi batas';END IF;
  qb:=CASE WHEN q=0 THEN 0 ELSE lajur.konversi_jumlah_stok26(q,rs,rd) END;
 END IF;
 IF p_id=p_utama THEN versi:=p_versi;
 ELSE SELECT revisi INTO versi FROM lajur.produk_manufaktur WHERE(perusahaan_id,produk_id)=(p_t,p_id);
 END IF;
 RETURN jsonb_build_object('produk',p.id,'sku',p.sku,'nama',p.nama,'produk_revisi',p.revisi,'dasar',p.dasar,'satuan',u.kode,'nama_satuan',u.nama,
  'rasio_satuan',trim_scale(rs)::text,'rasio_dasar',trim_scale(rd)::text,'jumlah',CASE WHEN q IS NULL THEN NULL ELSE trim_scale(q)::text END,
  'jumlah_dasar',CASE WHEN qb IS NULL THEN NULL ELSE trim_scale(qb)::text END,'versi_formula',versi);
END $$;
REVOKE ALL ON FUNCTION lajur.baris_manufaktur28(uuid,uuid,text,text,uuid,integer,boolean) FROM PUBLIC;

CREATE FUNCTION lajur.snapshot_formula_manufaktur28(p_t uuid,p_id uuid,p_versi integer,p_raw jsonb)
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
 IF (utama->>'jumlah')::numeric IS NULL OR(utama->>'jumlah')::numeric<=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah hasil utama harus positif';END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(p_raw->'bahan') LOOP
  IF jsonb_typeof(item) IS DISTINCT FROM 'object' OR NOT(item?&ARRAY['produk','satuan','jumlah']) OR item-ARRAY['produk','satuan','jumlah']::text[]<>'{}' OR item->>'jumlah' IS NULL THEN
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


CREATE FUNCTION lajur.simpan_produk_manufaktur(p_id uuid,p_key uuid,p_rev_produk integer,p_rev_formula integer,p_produk jsonb,p_formula jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;body jsonb;canon jsonb;known lajur.audit_produk_manufaktur%ROWTYPE;
 lama lajur.produk_manufaktur%ROWTYPE;current_product lajur.produk%ROWTYPE;ids uuid[];lockkey bigint;snap jsonb;v integer;
BEGIN
 PERFORM lajur.awal_manufaktur28();
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF p_id IS NULL OR p_key IS NULL OR p_rev_produk IS NULL OR p_rev_formula IS NULL
 OR p_rev_produk<0 OR p_rev_formula<0 OR p_rev_produk>=2147483647 OR p_rev_formula>=2147483647 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau versi produk manufaktur tidak valid';END IF;
 canon:=lajur.produk_input_manufaktur28(p_produk);
 body:=jsonb_build_object('id',p_id,'revisi_produk',p_rev_produk,'revisi_formula',p_rev_formula,'produk',canon,'formula',p_formula);
 PERFORM pg_advisory_xact_lock(hashtextextended(t::text||p_key::text,2841));
 SELECT * INTO known FROM lajur.audit_produk_manufaktur WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF known.permintaan_id IS NOT NULL THEN
  IF known.pengguna_id IS DISTINCT FROM a OR known.payload IS DISTINCT FROM body THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah dipakai untuk isian lain';END IF;
  RETURN known.produk_id;
 END IF;
 -- Collect every product first. Circular recipes are valid; never lock parent then child.
 SELECT array_agg(DISTINCT x) INTO ids FROM(
  SELECT p_id x UNION ALL SELECT(value->>'produk')::uuid FROM jsonb_array_elements(p_formula->'bahan')
  UNION ALL SELECT(value->>'produk')::uuid FROM jsonb_array_elements(p_formula->'hasil_samping'))u;
 FOR lockkey IN SELECT DISTINCT hashtextextended(t::text||x::text,5) n FROM unnest(ids)x WHERE x IS NOT NULL ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(lockkey);
 END LOOP;
 SELECT * INTO current_product FROM lajur.produk WHERE(perusahaan_id,id)=(t,p_id) FOR UPDATE;
 SELECT * INTO lama FROM lajur.produk_manufaktur WHERE(perusahaan_id,produk_id)=(t,p_id) FOR UPDATE;
 IF current_product.id IS NOT NULL AND lama.produk_id IS NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Produk biasa tidak diubah menjadi manufaktur; gunakan Tambah Produk Manufaktur';END IF;
 IF coalesce(current_product.revisi,0)<>p_rev_produk OR coalesce(lama.revisi,0)<>p_rev_formula THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Produk atau formula sudah berubah';END IF;
 PERFORM lajur.simpan_produk(p_id,p_rev_produk,canon->>'sku',canon->>'nama','barang',canon->>'kategori',canon->>'deskripsi',canon->>'dasar',
  (canon->>'dijual')::boolean,(canon->>'dibeli')::boolean,(canon->>'jual')::numeric,(canon->>'beli')::numeric,
  canon->>'akun_jual',canon->>'akun_beli',(canon->>'aktif')::boolean,canon->'konversi');
 v:=p_rev_formula+1;
 snap:=lajur.snapshot_formula_manufaktur28(t,p_id,v,p_formula);
 IF lama.produk_id IS NULL THEN INSERT INTO lajur.produk_manufaktur VALUES(t,p_id,v,snap);
 ELSE UPDATE lajur.produk_manufaktur SET revisi=v,snapshot=snap WHERE(perusahaan_id,produk_id)=(t,p_id);
 END IF;
 INSERT INTO lajur.audit_produk_manufaktur VALUES(t,p_key,p_id,v,p_rev_produk+1,a,CURRENT_TIMESTAMP,body,snap);
 RETURN p_id;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_produk_manufaktur(uuid,uuid,integer,integer,jsonb,jsonb) FROM PUBLIC;

CREATE FUNCTION lajur.jaga_jenis_manufaktur28() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF NEW.jenis<>'barang' AND EXISTS(SELECT FROM lajur.produk_manufaktur WHERE(perusahaan_id,produk_id)=(OLD.perusahaan_id,OLD.id)) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Produk manufaktur harus tetap Barang, termasuk setelah diarsipkan';END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_jenis_manufaktur28() FROM PUBLIC;
CREATE TRIGGER jenis_manufaktur_tetap BEFORE UPDATE OF jenis ON lajur.produk FOR EACH ROW EXECUTE FUNCTION lajur.jaga_jenis_manufaktur28();

CREATE FUNCTION lajur.jaga_versi_manufaktur28() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF TG_OP='INSERT' AND NEW.revisi<>1 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Versi formula pertama harus satu';END IF;
 IF TG_OP='UPDATE' AND ((NEW.perusahaan_id,NEW.produk_id) IS DISTINCT FROM(OLD.perusahaan_id,OLD.produk_id) OR NEW.revisi<>OLD.revisi+1) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas formula dan urutan versinya tetap';END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_versi_manufaktur28() FROM PUBLIC;
CREATE TRIGGER versi_manufaktur BEFORE INSERT OR UPDATE ON lajur.produk_manufaktur FOR EACH ROW EXECUTE FUNCTION lajur.jaga_versi_manufaktur28();

CREATE FUNCTION lajur.bukti_manufaktur28() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;master lajur.produk_manufaktur%ROWTYPE;parent lajur.produk%ROWTYPE;want jsonb;canonical_product jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF TG_TABLE_NAME='produk' THEN
  IF NOT NEW.dijual AND NOT NEW.dibeli AND NOT EXISTS(SELECT FROM lajur.produk_manufaktur WHERE(perusahaan_id,produk_id)=(NEW.perusahaan_id,NEW.id)) THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Barang internal harus mempunyai master manufaktur dalam transaksi yang sama';END IF;
  RETURN NULL;
 END IF;
 IF NEW.perusahaan_id IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Perusahaan formula tidak sesuai';END IF;
 IF TG_TABLE_NAME='produk_manufaktur' THEN
  IF NOT EXISTS(SELECT FROM lajur.audit_produk_manufaktur h WHERE(h.perusahaan_id,h.produk_id,h.revisi)=(t,NEW.produk_id,NEW.revisi)
   AND h.pengguna_id=a AND h.waktu=CURRENT_TIMESTAMP AND h.snapshot=NEW.snapshot) THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Formula memerlukan riwayat yang tepat';END IF;
  RETURN NULL;
 END IF;
 SELECT * INTO master FROM lajur.produk_manufaktur WHERE(perusahaan_id,produk_id)=(t,NEW.produk_id);
 SELECT * INTO parent FROM lajur.produk WHERE(perusahaan_id,id)=(t,NEW.produk_id);
 IF master.produk_id IS NULL OR parent.id IS NULL OR parent.jenis<>'barang' OR master.revisi<>NEW.revisi
 OR parent.revisi<>NEW.revisi_produk OR NEW.pengguna_id IS DISTINCT FROM a OR NEW.waktu IS DISTINCT FROM CURRENT_TIMESTAMP
 OR NEW.snapshot IS DISTINCT FROM master.snapshot OR jsonb_typeof(NEW.payload) IS DISTINCT FROM 'object'
 OR NEW.payload-ARRAY['id','revisi_produk','revisi_formula','produk','formula']::text[]<>'{}'
 OR NOT(NEW.payload?&ARRAY['id','revisi_produk','revisi_formula','produk','formula'])
 OR NEW.payload->>'id' IS DISTINCT FROM NEW.produk_id::text
 OR (NEW.payload->>'revisi_produk')::integer IS DISTINCT FROM NEW.revisi_produk-1
 OR (NEW.payload->>'revisi_formula')::integer IS DISTINCT FROM NEW.revisi-1 THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti identitas, versi, aktor atau waktu formula tidak sesuai';END IF;
 canonical_product:=lajur.produk_input_manufaktur28(NEW.payload->'produk');
 IF NEW.payload->'produk' IS DISTINCT FROM canonical_product OR canonical_product IS DISTINCT FROM lajur.produk_aktual_manufaktur28(t,NEW.produk_id) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Isian produk berbeda dari katalog yang disimpan';END IF;
 want:=lajur.snapshot_formula_manufaktur28(t,NEW.produk_id,NEW.revisi,NEW.payload->'formula');
 IF NEW.snapshot IS DISTINCT FROM want THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Komposisi dan snapshot formula tidak sesuai';END IF;
 IF NOT EXISTS(SELECT FROM lajur.audit_produk h WHERE(h.perusahaan_id,h.objek,h.kunci,h.revisi)=(t,'produk',NEW.produk_id::text,NEW.revisi_produk)
  AND h.pengguna_id=a AND h.waktu=CURRENT_TIMESTAMP AND(h.tindakan='tambah')=(NEW.revisi=1)) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Produk dan formula harus disimpan atomik oleh operasi yang sama';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.bukti_manufaktur28() FROM PUBLIC;
CREATE CONSTRAINT TRIGGER internal_manufaktur AFTER INSERT OR UPDATE ON lajur.produk DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.bukti_manufaktur28();
CREATE CONSTRAINT TRIGGER bukti_manufaktur AFTER INSERT OR UPDATE ON lajur.produk_manufaktur DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.bukti_manufaktur28();
CREATE CONSTRAINT TRIGGER bukti_audit_manufaktur AFTER INSERT ON lajur.audit_produk_manufaktur DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.bukti_manufaktur28();
GRANT SELECT ON lajur.produk_manufaktur,lajur.audit_produk_manufaktur TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.simpan_produk_manufaktur(uuid,uuid,integer,integer,jsonb,jsonb) TO lajur_pilot_a,lajur_pilot_b;
