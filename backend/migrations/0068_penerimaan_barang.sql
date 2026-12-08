-- Candidate source only. Not a production installer or calibrated registry.
-- One goods receipt adapter over canonical stock29 / posting37. No invoice/tax/AP.
-- Applied only by the sealed successor68 after exact67 and restore gates pass.
SET LOCAL ROLE postgres;
DO $before68$BEGIN
 IF lajur.registri_pengadaan67()IS DISTINCT FROM'7cd342ac6a1b841d76ab4f4663e04669e3c94696ca168d943ce047929455e103'
 OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi LIKE'0068%')
 OR to_regclass('lajur.penerimaan_barang68')IS NOT NULL
 OR to_regprocedure('lajur.registri_penerimaan68()')IS NOT NULL
 THEN RAISE EXCEPTION 'Exact67 and absent68 required';END IF;
END $before68$;
SET LOCAL ROLE lajur_pilot_owner;

CREATE TABLE lajur.nomor_penerimaan_barang68(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),
 terakhir bigint NOT NULL CHECK(terakhir>0),PRIMARY KEY(perusahaan_id,tahun)
);
CREATE TABLE lajur.penerimaan_barang68(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,pesanan_id uuid NOT NULL,
 revisi_pesanan integer NOT NULL,versi_pesanan uuid NOT NULL,tahun integer NOT NULL,urutan bigint NOT NULL,
 nomor text NOT NULL CHECK(nomor~'^TRM-[0-9]{4}-[0-9]{6,}$'),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,nomor),UNIQUE(perusahaan_id,tahun,urutan),
 FOREIGN KEY(perusahaan_id,pesanan_id,revisi_pesanan,versi_pesanan)
 REFERENCES lajur.versi_dokumen_pembelian65(perusahaan_id,dokumen_id,revisi,id),
 CHECK(tahun BETWEEN 1 AND 9999 AND urutan>0)
);
CREATE TABLE lajur.versi_penerimaan_barang68(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi BETWEEN 1 AND 1000000),
 id uuid NOT NULL,asal_id uuid,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 aksi text NOT NULL CHECK(aksi IN('receive','update','recognize','delete')),
 status text NOT NULL CHECK(status IN('fisik','diakui','dihapus')),
 gudang_id uuid NOT NULL,tanggal_fisik date NOT NULL,tanggal_kendali date,akun_grni text,total_minor bigint,
 alasan text NOT NULL,payload jsonb NOT NULL,snapshot jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),
 UNIQUE(perusahaan_id,dokumen_id,revisi,id),
 FOREIGN KEY(perusahaan_id,dokumen_id)REFERENCES lajur.penerimaan_barang68(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.versi_penerimaan_barang68(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,gudang_id)REFERENCES lajur.gudang(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_grni)REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK((aksi='receive')=(revisi=1)),CHECK((aksi='delete')=(status='dihapus')),
 CONSTRAINT versi_penerimaan68_recognition CHECK(aksi<>'recognize'OR status='diakui'),
 CHECK(tanggal_fisik BETWEEN '0001-01-01'::date AND '9999-12-31'::date),
 CHECK(tanggal_kendali IS NULL OR tanggal_kendali BETWEEN tanggal_fisik AND '9999-12-31'::date),
 CHECK((num_nonnulls(tanggal_kendali,akun_grni,total_minor)=0)
    OR(num_nonnulls(tanggal_kendali,akun_grni,total_minor)=3 AND total_minor BETWEEN 0 AND 100000000000000)),
 CHECK(status='dihapus' OR (status='diakui')=(tanggal_kendali IS NOT NULL)),
 CHECK(length(alasan)<=240 AND alasan=btrim(alasan) AND alasan!~'[[:cntrl:]]'),
 CHECK(jsonb_typeof(payload)='object' AND jsonb_typeof(snapshot)='object')
);
CREATE TABLE lajur.item_penerimaan_barang68(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,revisi integer NOT NULL,baris_pesanan uuid NOT NULL,urutan integer NOT NULL,
 produk_id uuid NOT NULL,satuan_input text NOT NULL,satuan_dasar text NOT NULL,
 rasio_satuan numeric NOT NULL,rasio_dasar numeric NOT NULL,jumlah numeric NOT NULL,jumlah_dasar numeric NOT NULL,
 harga_satuan_minor bigint,nilai_minor bigint,akun_persediaan text,akun_hpp text,snapshot jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi,baris_pesanan),UNIQUE(perusahaan_id,dokumen_id,revisi,urutan),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi)REFERENCES lajur.versi_penerimaan_barang68(perusahaan_id,dokumen_id,revisi),
 FOREIGN KEY(perusahaan_id,produk_id)REFERENCES lajur.produk(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_persediaan)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_hpp)REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(urutan BETWEEN 1 AND 40),
 CHECK(jumlah>0 AND jumlah<=1000000000 AND scale(jumlah)<=6),
 CHECK(jumlah_dasar>0 AND jumlah_dasar<=1000000000 AND scale(jumlah_dasar)<=6),
 CHECK(rasio_satuan>0 AND rasio_satuan<=1000000000 AND scale(rasio_satuan)<=6),
 CHECK(rasio_dasar>0 AND rasio_dasar<=1000000000 AND scale(rasio_dasar)<=6),
 CHECK(jumlah*rasio_dasar=jumlah_dasar*rasio_satuan),
 CHECK(num_nonnulls(harga_satuan_minor,nilai_minor,akun_persediaan,akun_hpp)=0
 OR(num_nonnulls(harga_satuan_minor,nilai_minor,akun_persediaan,akun_hpp)=4
 AND harga_satuan_minor BETWEEN 1 AND 999999999999999 AND nilai_minor BETWEEN 0 AND 100000000000000)),
 CHECK(jsonb_typeof(snapshot)='object')
);
-- A leg is a typed source for the existing stock/cost ledgers, not another
-- balance or posting engine. Positive quantity with derived zero minor value
-- is valid; unknown valuation never creates a leg or zero-value fake journal.
CREATE TABLE lajur.leg_penerimaan_barang68(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,dokumen_id uuid NOT NULL,versi_id uuid NOT NULL,asal_id uuid,
 jenis text NOT NULL CHECK(jenis IN('masuk','balik')),ordinal bigint NOT NULL CHECK(ordinal>0),
 gudang_id uuid NOT NULL,tanggal date NOT NULL,jurnal_id uuid,permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),nomor text NOT NULL,total_minor bigint NOT NULL,
 snapshot jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,ordinal),UNIQUE(perusahaan_id,asal_id),
 UNIQUE(perusahaan_id,jurnal_id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,dokumen_id)REFERENCES lajur.penerimaan_barang68(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,versi_id)REFERENCES lajur.versi_penerimaan_barang68(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.leg_penerimaan_barang68(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,gudang_id)REFERENCES lajur.gudang(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK((jenis='balik')=(asal_id IS NOT NULL)),CHECK(asal_id IS NULL OR asal_id<>id),
 CHECK(total_minor BETWEEN 0 AND 100000000000000),
 CHECK((jurnal_id IS NULL)=(total_minor=0)),CHECK(jurnal_id IS NULL OR jurnal_id=id),
 CHECK(tanggal BETWEEN '0001-01-01'::date AND '9999-12-31'::date),
 CHECK(jsonb_typeof(snapshot)='object')
);
CREATE TABLE lajur.item_leg_penerimaan68(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,produk_id uuid NOT NULL,jumlah_dasar numeric NOT NULL,
 nilai_minor bigint NOT NULL,akun_persediaan text NOT NULL,snapshot jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,produk_id),
 FOREIGN KEY(perusahaan_id,dokumen_id)REFERENCES lajur.leg_penerimaan_barang68(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,produk_id)REFERENCES lajur.profil_persediaan(perusahaan_id,produk_id),
 FOREIGN KEY(perusahaan_id,akun_persediaan)REFERENCES lajur.rekening(perusahaan_id,kode),
 CONSTRAINT item_leg68_finite_quantity CHECK(jumlah_dasar>0 AND jumlah_dasar NOT IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)AND scale(jumlah_dasar)<=6),
 CHECK(nilai_minor BETWEEN 0 AND 100000000000000),CHECK(jsonb_typeof(snapshot)='object')
);
CREATE INDEX penerimaan_barang68_pesanan ON lajur.penerimaan_barang68(perusahaan_id,pesanan_id,id);
CREATE INDEX penerimaan_barang68_daftar ON lajur.versi_penerimaan_barang68(perusahaan_id,tanggal_fisik DESC,dokumen_id,revisi DESC);
CREATE INDEX penerimaan_barang68_event ON lajur.leg_penerimaan_barang68(perusahaan_id,versi_id,jenis);

DO $scope68$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['nomor_penerimaan_barang68','penerimaan_barang68','versi_penerimaan_barang68',
  'item_penerimaan_barang68','leg_penerimaan_barang68','item_leg_penerimaan68']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
  IF n<>'nomor_penerimaan_barang68'THEN
   EXECUTE format('CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  END IF;
 END LOOP;
END $scope68$;

CREATE FUNCTION lajur._id_penerimaan68(v text)RETURNS uuid
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
BEGIN
 IF v IS NULL OR v!~'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
 OR v='00000000-0000-0000-0000-000000000000'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas penerimaan tidak sah';END IF;
 RETURN v::uuid;
END $$;
REVOKE ALL ON FUNCTION lajur._id_penerimaan68(text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._jumlah_penerimaan68(v text,p_minor boolean DEFAULT false)RETURNS numeric
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE n numeric;
BEGIN
 IF v IS NULL OR v!~(CASE WHEN p_minor THEN'^(0|[1-9][0-9]{0,14})$'ELSE'^(0|[1-9][0-9]{0,9})([.][0-9]{1,6})?$'END)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah maksimal6desimal; nilai uang berupa sen bulat';END IF;
 n:=v::numeric;
 IF n<=0 OR n>(CASE WHEN p_minor THEN 999999999999999 ELSE 1000000000 END)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah atau biaya harus positif dan dalam batas';END IF;
 RETURN n;
END $$;
REVOKE ALL ON FUNCTION lajur._jumlah_penerimaan68(text,boolean)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._teks_penerimaan68(v text,lim integer,wajib boolean DEFAULT false)RETURNS text
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
BEGIN
 IF v IS NULL OR length(v)>lim OR v<>btrim(v)OR v~'[[:cntrl:]]'OR v~U&'[\007F-\009F]'
 OR(wajib AND v='')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa isian teks penerimaan';END IF;
 RETURN v;
END $$;
REVOKE ALL ON FUNCTION lajur._teks_penerimaan68(text,integer,boolean)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._tanggal_penerimaan68(v text)RETURNS date
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE d date;
BEGIN
 IF v IS NULL OR v!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal tidak sah';END IF;
 d:=v::date;
 IF d NOT BETWEEN '0001-01-01'::date AND '9999-12-31'::date OR to_char(d,'YYYY-MM-DD')<>v THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal tidak sah';END IF;
 RETURN d;
END $$;
REVOKE ALL ON FUNCTION lajur._tanggal_penerimaan68(text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._isian_penerimaan68(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE k text;r jsonb;input jsonb;rec jsonb;items jsonb:='[]';costs jsonb:='[]';ids uuid[]:='{}';costids uuid[]:='{}';ident uuid;q numeric;received date;controlled date;
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR octet_length(p::text)>262144
 OR NOT(p?&ARRAY['company_id','request_id','event_id','receipt_id','revision','order_id','order_revision','action','reason','input','fingerprint'])
 OR p-ARRAY['company_id','request_id','event_id','receipt_id','revision','order_id','order_revision','action','reason','input','fingerprint']::text[]<>'{}'::jsonb THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom permintaan penerimaan tidak lengkap';END IF;
 FOREACH k IN ARRAY ARRAY['company_id','request_id','event_id','receipt_id','order_id']LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas harus berupa teks';END IF;
  PERFORM lajur._id_penerimaan68(p->>k);
 END LOOP;
 IF(SELECT count(DISTINCT x)FROM unnest(ARRAY[p->>'request_id',p->>'event_id',p->>'receipt_id',p->>'order_id'])x)<>4
 OR jsonb_typeof(p->'revision')IS DISTINCT FROM'number'OR p->>'revision'!~'^(0|[1-9][0-9]{0,6})$'OR(p->>'revision')::integer>1000000
 OR jsonb_typeof(p->'order_revision')IS DISTINCT FROM'number'OR p->>'order_revision'!~'^[1-9][0-9]{0,9}$'OR(p->>'order_revision')::numeric>2147483646
 OR jsonb_typeof(p->'action')IS DISTINCT FROM'string'OR p->>'action'NOT IN('receive','update','recognize','delete')
 OR((p->>'action'='receive')IS DISTINCT FROM(p->>'revision'='0'))
 OR jsonb_typeof(p->'reason')IS DISTINCT FROM'string'
 OR(NOT(p->'fingerprint'='null'::jsonb)AND(jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR p->>'fingerprint'!~'^[0-9a-f]{64}$'))THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tindakan, revisi atau pratinjau tidak sah';END IF;
 PERFORM lajur._teks_penerimaan68(p->>'reason',240,p->>'action'<>'receive');
 IF p->>'action'='delete'THEN
  IF p->'input'IS DISTINCT FROM'null'::jsonb THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Hapus memakai data tersimpan';END IF;
  RETURN p;
 END IF;
 input:=p->'input';
 IF jsonb_typeof(input)IS DISTINCT FROM'object'
 OR NOT(input?&ARRAY['warehouse_id','received_on','delivery_number','reference','items','recognition'])
 OR input-ARRAY['warehouse_id','received_on','delivery_number','reference','items','recognition']::text[]<>'{}'::jsonb
 OR EXISTS(SELECT FROM jsonb_each(input)x WHERE x.key IN('warehouse_id','received_on','delivery_number','reference')AND jsonb_typeof(x.value)IS DISTINCT FROM'string')
 OR jsonb_typeof(input->'items')IS DISTINCT FROM'array'OR jsonb_array_length(input->'items')NOT BETWEEN 1 AND 40 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi gudang, tanggal dan1sampai40baris penerimaan';END IF;
 PERFORM lajur._id_penerimaan68(input->>'warehouse_id');received:=lajur._tanggal_penerimaan68(input->>'received_on');
 PERFORM lajur._teks_penerimaan68(input->>'delivery_number',120),lajur._teks_penerimaan68(input->>'reference',240);
 FOR r IN SELECT value FROM jsonb_array_elements(input->'items')LOOP
  IF jsonb_typeof(r)IS DISTINCT FROM'object'OR NOT(r?&ARRAY['order_item_id','quantity'])
  OR r-ARRAY['order_item_id','quantity']::text[]<>'{}'::jsonb
  OR EXISTS(SELECT FROM jsonb_each(r)x WHERE jsonb_typeof(x.value)IS DISTINCT FROM'string')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Baris penerimaan tidak sesuai';END IF;
  ident:=lajur._id_penerimaan68(r->>'order_item_id');q:=lajur._jumlah_penerimaan68(r->>'quantity');
  IF ident=ANY(ids)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Baris Pesanan tidak boleh berulang';END IF;
  ids:=array_append(ids,ident);items:=items||jsonb_build_array(jsonb_build_object('order_item_id',ident,'quantity',trim_scale(q)::text));
 END LOOP;
 rec:=input->'recognition';
 IF p->>'action'='recognize'AND rec='null'::jsonb THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Lengkapi pengakuan sebelum mencatat barang milik perusahaan';END IF;
 IF rec IS DISTINCT FROM'null'::jsonb THEN
  IF jsonb_typeof(rec)IS DISTINCT FROM'object'OR NOT(rec?&ARRAY['control_on','grni_account','evidence','costs'])
  OR rec-ARRAY['control_on','grni_account','evidence','costs']::text[]<>'{}'::jsonb
  OR EXISTS(SELECT FROM jsonb_each(rec)x WHERE x.key IN('control_on','grni_account','evidence')AND jsonb_typeof(x.value)IS DISTINCT FROM'string')
  OR jsonb_typeof(rec->'costs')IS DISTINCT FROM'array'OR jsonb_array_length(rec->'costs')<>cardinality(ids)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Lengkapi bukti kendali, akun barang belum ditagih dan biaya per baris';END IF;
  controlled:=lajur._tanggal_penerimaan68(rec->>'control_on');
  IF controlled<received THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal kendali mendahului penerimaan fisik';END IF;
  PERFORM lajur._teks_penerimaan68(rec->>'grni_account',64,true),lajur._teks_penerimaan68(rec->>'evidence',240,true);
  FOR r IN SELECT value FROM jsonb_array_elements(rec->'costs')LOOP
   IF jsonb_typeof(r)IS DISTINCT FROM'object'OR NOT(r?&ARRAY['order_item_id','unit_cost_minor'])
   OR r-ARRAY['order_item_id','unit_cost_minor']::text[]<>'{}'::jsonb
   OR EXISTS(SELECT FROM jsonb_each(r)x WHERE jsonb_typeof(x.value)IS DISTINCT FROM'string')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian biaya per baris tidak sesuai';END IF;
   ident:=lajur._id_penerimaan68(r->>'order_item_id');q:=lajur._jumlah_penerimaan68(r->>'unit_cost_minor',true);
   IF NOT(ident=ANY(ids))OR ident=ANY(costids)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Biaya harus tepat untuk setiap baris yang diterima';END IF;
   costids:=array_append(costids,ident);costs:=costs||jsonb_build_array(jsonb_build_object('order_item_id',ident,'unit_cost_minor',q::text));
  END LOOP;
  rec:=rec||jsonb_build_object('costs',(SELECT jsonb_agg(x ORDER BY x->>'order_item_id')FROM jsonb_array_elements(costs)x));
 END IF;
 input:=input||jsonb_build_object('items',(SELECT jsonb_agg(x ORDER BY x->>'order_item_id')FROM jsonb_array_elements(items)x),'recognition',rec);
 RETURN p||jsonb_build_object('input',input);
END $$;
REVOKE ALL ON FUNCTION lajur._isian_penerimaan68(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Shared PO-item valuation basis uses the locked cumulative quantity/value,
-- regardless of destination warehouse. No per-base-unit rounding occurs.
CREATE FUNCTION lajur._nilai_bertahap68(p_before numeric,p_value bigint,p_qty numeric,p_price bigint)
RETURNS bigint LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE n numeric;prior numeric;
BEGIN
 IF p_before IS NULL OR p_value IS NULL OR p_qty IS NULL OR p_price IS NULL
 OR p_before IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR p_qty IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR p_before<0 OR p_qty<=0 OR p_before+p_qty>1000000000 OR scale(p_before)>6 OR scale(p_qty)>6
 OR p_price NOT BETWEEN 1 AND 999999999999999 OR p_value NOT BETWEEN 0 AND 100000000000000 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Dasar jumlah atau biaya penerimaan tidak sah';END IF;
 prior:=round(p_before*p_price);
 IF prior<>p_value THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nilai kumulatif sumber tidak sesuai; tidak ditambal pada baris berikutnya';END IF;
 n:=round((p_before+p_qty)*p_price)-prior;
 IF n<0 OR n+p_value>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai penerimaan melebihi batas';END IF;
 RETURN n::bigint;
END $$;
REVOKE ALL ON FUNCTION lajur._nilai_bertahap68(numeric,bigint,numeric,bigint)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._periode_penerimaan68(t uuid,d date)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE v jsonb;
BEGIN
 IF d>(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal tidak boleh di masa depan';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO v
 FROM lajur.periode WHERE perusahaan_id=t AND d BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(v,'[]'))<>1 OR(v->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal harus berada dalam tepat satu periode terbuka; tanggal asli tidak digeser';END IF;
 RETURN v;
END $$;
REVOKE ALL ON FUNCTION lajur._periode_penerimaan68(uuid,date)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;


-- Immutable unit-price anchor and chronological frontier cover ALL history of
-- a PO item, including own revisions and deleted receipts in other warehouses.
CREATE FUNCTION lajur._basis_penerimaan68(t uuid,po uuid,line uuid,p_price bigint,p_day date)RETURNS bigint
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE first_price bigint;last_price bigint;frontier date;
BEGIN
 SELECT min(i.harga_satuan_minor),max(i.harga_satuan_minor),max(v.tanggal_kendali)
 INTO first_price,last_price,frontier FROM lajur.penerimaan_barang68 h
 JOIN lajur.versi_penerimaan_barang68 v ON(v.perusahaan_id,v.dokumen_id)=(h.perusahaan_id,h.id)
 JOIN lajur.item_penerimaan_barang68 i ON(i.perusahaan_id,i.dokumen_id,i.revisi)=(v.perusahaan_id,v.dokumen_id,v.revisi)
 WHERE h.perusahaan_id=t AND h.pesanan_id=po AND i.baris_pesanan=line AND i.harga_satuan_minor IS NOT NULL;
 IF first_price IS NOT NULL AND first_price<>last_price THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Histori basis biaya Pesanan tidak konsisten';END IF;
 IF first_price IS NOT NULL AND first_price<>p_price THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Biaya satuan telah terikat ke basis Pesanan. Koreksi harga basis belum tersedia; nilai lama tidak ditimpa';END IF;
 IF frontier IS NOT NULL AND p_day<frontier THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal kendali mendahului histori pengakuan baris Pesanan, termasuk gudang lain. Tidak ada penghitungan ulang histori';END IF;
 RETURN coalesce(first_price,p_price);
END $$;
REVOKE ALL ON FUNCTION lajur._basis_penerimaan68(uuid,uuid,uuid,bigint,date)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;


-- One role spine for GRNI eligibility and the supplier-control reader. All
-- branches remain company scoped, historical and independent of outstanding
-- balance. Tax is a different role and is never reported as supplier AP.
CREATE VIEW lajur.akun_kontrol_pemasok68 WITH(security_barrier=true)AS
 WITH RECURSIVE kelompok(perusahaan_id,kode)AS(
  SELECT perusahaan_id,kode FROM lajur.rekening WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND kode='2100'AND kategori='liabilitas'
  UNION SELECT r.perusahaan_id,r.kode FROM lajur.rekening r JOIN kelompok k ON(r.perusahaan_id,r.induk_kode)=(k.perusahaan_id,k.kode)WHERE r.kategori='liabilitas'
 ),ap(perusahaan_id,kode)AS(
  SELECT perusahaan_id,kode FROM kelompok
  UNION SELECT perusahaan_id,akun_utang FROM lajur.biaya_terutang
  UNION SELECT perusahaan_id,akun_lawan FROM lajur.item_dokumen_biaya WHERE mode_bayar='terutang'
  UNION SELECT perusahaan_id,akun_utang FROM lajur.pembelian_barang_stok
  UNION SELECT perusahaan_id,akun_utang FROM lajur.pembayaran_pembelian
  UNION SELECT perusahaan_id,detail->>'akun_utang'FROM lajur.kontak WHERE'pemasok'=ANY(tipe)
  UNION SELECT perusahaan_id,akun_utang FROM lajur.profil_nonstok_kandidat
  UNION SELECT perusahaan_id,akun_utang FROM lajur.profil_akun_aset62
  UNION SELECT b.perusahaan_id,b.akun FROM lajur.event_nonstok_kandidat e
   JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(e.perusahaan_id,e.jurnal_id)
   JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)WHERE r.kategori='liabilitas'
  UNION SELECT b.perusahaan_id,b.akun FROM lajur.peristiwa_pembelian_aset65 e
   JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(e.perusahaan_id,e.jurnal_id)
   JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)WHERE r.kategori='liabilitas'
 )
 SELECT DISTINCT ap.perusahaan_id,ap.kode,'utang_pemasok'::text AS peran FROM ap JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(ap.perusahaan_id,ap.kode)
 WHERE ap.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND ap.kode IS NOT NULL
 UNION SELECT perusahaan_id,akun,'pajak'::text FROM lajur.versi_pajak
 WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND akun IS NOT NULL;
REVOKE ALL ON lajur.akun_kontrol_pemasok68 FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT SELECT ON lajur.akun_kontrol_pemasok68 TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.jaga_peran_akun_penerimaan68()RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;row_data jsonb:=to_jsonb(NEW);codes text[]:='{}';code text;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 IF(row_data->>'perusahaan_id')::uuid IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan akun tidak sesuai';END IF;
 IF TG_TABLE_NAME='rekening'THEN
  -- Reparenting an ancestor affects the whole subtree, not just NEW.kode.
  SELECT array_agg(DISTINCT akun_grni)INTO codes FROM lajur.versi_penerimaan_barang68 WHERE perusahaan_id=t AND akun_grni IS NOT NULL;
 ELSIF TG_TABLE_NAME='kontak'THEN
  IF'pemasok'=ANY(NEW.tipe)THEN codes:=ARRAY[row_data->'detail'->>'akun_utang'];END IF;
 ELSIF TG_TABLE_NAME='item_dokumen_biaya'THEN
  IF row_data->>'mode_bayar'='terutang'THEN codes:=ARRAY[row_data->>'akun_lawan'];END IF;
 ELSIF TG_TABLE_NAME='versi_pajak'THEN codes:=ARRAY[row_data->>'akun'];
 ELSIF TG_TABLE_NAME='versi_penerimaan_barang68'THEN codes:=ARRAY[row_data->>'akun_grni'];
 ELSIF TG_TABLE_NAME IN('event_nonstok_kandidat','peristiwa_pembelian_aset65')THEN
  SELECT array_agg(DISTINCT b.akun)INTO codes FROM lajur.baris_jurnal b JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)
  WHERE(b.perusahaan_id,b.jurnal_id)=(t,nullif(row_data->>'jurnal_id','')::uuid)AND r.kategori='liabilitas';
 ELSE codes:=ARRAY[row_data->>'akun_utang'];END IF;
 -- This is a VOLATILE trigger: after a lock wait the following statement takes
 -- a fresh RC snapshot. It is safe with constraints IMMEDIATE as well as at
 -- commit, and does not rely on FK trigger order or a STABLE pre-wait view.
 FOR code IN SELECT DISTINCT x FROM unnest(coalesce(codes,'{}'::text[]))x WHERE x IS NOT NULL ORDER BY x LOOP
  PERFORM 1 FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,code)FOR KEY SHARE;
 END LOOP;
 IF EXISTS(SELECT FROM lajur.versi_penerimaan_barang68 g JOIN lajur.akun_kontrol_pemasok68 k
  ON(k.perusahaan_id,k.kode)=(g.perusahaan_id,g.akun_grni)WHERE g.perusahaan_id=t AND g.akun_grni IS NOT NULL)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun barang diterima belum ditagih harus terpisah dari akun kontrol utang pemasok dan pajak, termasuk historinya';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_peran_akun_penerimaan68()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
DO $account_roles68$DECLARE name text;BEGIN
 FOREACH name IN ARRAY ARRAY['rekening','kontak','biaya_terutang','item_dokumen_biaya','pembelian_barang_stok','pembayaran_pembelian',
 'profil_nonstok_kandidat','profil_akun_aset62','event_nonstok_kandidat','peristiwa_pembelian_aset65','versi_pajak','versi_penerimaan_barang68']LOOP
  EXECUTE format('CREATE CONSTRAINT TRIGGER peran_akun_penerimaan68 AFTER INSERT OR UPDATE ON lajur.%I DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_peran_akun_penerimaan68()',name);
 END LOOP;
END $account_roles68$;

CREATE FUNCTION lajur._snapshot_penerimaan68(p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE p jsonb:=lajur._isian_penerimaan68(p_raw);t uuid;a uuid;doc uuid;po uuid;ver integer;
 order_root lajur.dokumen_pembelian65%ROWTYPE;source lajur.versi_dokumen_pembelian65%ROWTYPE;
 receipt lajur.penerimaan_barang68%ROWTYPE;prior lajur.versi_penerimaan_barang68%ROWTYPE;
 oldleg lajur.leg_penerimaan_barang68%ROWTYPE;warehouse lajur.gudang%ROWTYPE;grni lajur.rekening%ROWTYPE;
 input jsonb;recognition jsonb;item jsonb;src jsonb;meta jsonb;oldmeta jsonb;balance jsonb;stored jsonb;
 rows jsonb:='[]';journals jsonb:='[]';inverse jsonb:='[]';periods jsonb;oldperiods jsonb;controlperiods jsonb;
 q numeric;ordered numeric;used numeric;before_q numeric;before_v numeric;min_price bigint;max_price bigint;price bigint;value bigint;
 rs numeric;rd numeric;qb numeric;total numeric:=0;g uuid;prod uuid;line uuid;day date;control_day date;old_id uuid;
 count_items integer:=0;is_delete boolean:=p->>'action'='delete';fingerprint text;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF(p->>'company_id')::uuid<>t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan tidak sesuai sesi';END IF;
 doc:=(p->>'receipt_id')::uuid;po:=(p->>'order_id')::uuid;ver:=(p->>'revision')::integer;
 SELECT * INTO order_root FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,po)AND jenis='pesanan';
 SELECT * INTO source FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,po)ORDER BY revisi DESC LIMIT 1;
 IF order_root.id IS NULL OR source.id IS NULL OR source.revisi<>(p->>'order_revision')::integer
 OR source.status<>'disetujui'OR lajur._tujuan_dokumen_pengadaan67(t,po)<>'stok'THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilih versi Pesanan barang aktif milik perusahaan';END IF;
 SELECT * INTO receipt FROM lajur.penerimaan_barang68 WHERE(perusahaan_id,id)=(t,doc);
 SELECT * INTO prior FROM lajur.versi_penerimaan_barang68 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
 IF coalesce(prior.revisi,0)<>ver OR(ver=0 AND receipt.id IS NOT NULL)
 OR prior.status='dihapus'OR(receipt.id IS NOT NULL AND(receipt.pesanan_id,receipt.revisi_pesanan,receipt.versi_pesanan)IS DISTINCT FROM(po,source.revisi,source.id))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penerimaan atau sumber sudah berubah; buka versi terbaru';END IF;
 IF p->>'action'='recognize'AND prior.status IS DISTINCT FROM'fisik'THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan hanya untuk penerimaan fisik yang belum diakui';END IF;
 input:=CASE WHEN is_delete THEN prior.payload->'input'ELSE p->'input'END;
 IF input IS NULL OR input='null'::jsonb THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Rincian penerimaan asal tidak tersedia';END IF;
 recognition:=input->'recognition';g:=(input->>'warehouse_id')::uuid;day:=(input->>'received_on')::date;
 IF day<source.tanggal THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal penerimaan mendahului Pesanan';END IF;
 periods:=lajur._periode_penerimaan68(t,day);
 IF prior.id IS NOT NULL THEN oldperiods:=lajur._periode_penerimaan68(t,prior.tanggal_fisik);END IF;
 IF p->>'action'='recognize'AND(input-'recognition')IS DISTINCT FROM((prior.payload->'input')-'recognition')THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan memakai rincian fisik tersimpan tanpa menerima ulang barang';END IF;
 IF prior.tanggal_kendali IS NOT NULL AND recognition='null'::jsonb AND NOT is_delete THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan asal tidak dapat dihapus dengan mengosongkan nilai; gunakan Hapus berjejak';END IF;
 SELECT * INTO warehouse FROM lajur.gudang WHERE(perusahaan_id,id)=(t,g);
 IF warehouse.id IS NULL OR NOT warehouse.aktif THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih gudang aktif milik perusahaan';END IF;
 IF recognition<>'null'::jsonb THEN
  control_day:=(recognition->>'control_on')::date;controlperiods:=lajur._periode_penerimaan68(t,control_day);
  IF prior.tanggal_kendali IS NOT NULL AND(control_day,day)IS DISTINCT FROM(prior.tanggal_kendali,prior.tanggal_fisik)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal fisik dan kendali asal tetap pada koreksi pengakuan';END IF;
  SELECT * INTO grni FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,recognition->>'grni_account')
   AND r.aktif AND r.kategori='liabilitas'AND r.saldo_normal='kredit'
   AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE ch.perusahaan_id=t AND ch.induk_kode=r.kode AND ch.aktif);
  IF grni.kode IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun kredit barang diterima belum ditagih yang aktif';END IF;
 END IF;
 IF prior.tanggal_kendali IS NOT NULL THEN
  SELECT * INTO oldleg FROM lajur.leg_penerimaan_barang68 WHERE(perusahaan_id,versi_id,jenis)=(t,prior.id,'masuk');
  IF oldleg.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jejak pengakuan asal tidak lengkap';END IF;
  PERFORM lajur._periode_penerimaan68(t,oldleg.tanggal),lajur._batas_biaya29(t,oldleg.tanggal,oldleg.id,'penerimaan');
  FOR oldmeta IN SELECT to_jsonb(i)FROM lajur.item_leg_penerimaan68 i WHERE(i.perusahaan_id,i.dokumen_id)=(t,oldleg.id)LOOP
   balance:=lajur._saldo_transfer25(t,oldleg.gudang_id,(oldmeta->>'produk_id')::uuid,NULL,NULL);
   IF(balance->>'ordinal')::bigint IS DISTINCT FROM oldleg.ordinal
   OR((balance->>'jumlah')::numeric,(balance->>'nilai')::numeric)IS DISTINCT FROM
    ((oldmeta->'snapshot'->>'sesudah_jumlah')::numeric,(oldmeta->'snapshot'->>'sesudah_nilai')::numeric)THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada pemakaian atau aktivitas stok berikutnya; koreksi berantai belum tersedia';END IF;
  END LOOP;
  IF EXISTS(
   WITH latest AS(SELECT DISTINCT ON(v.dokumen_id)v.* FROM lajur.versi_penerimaan_barang68 v
    JOIN lajur.penerimaan_barang68 h ON(h.perusahaan_id,h.id)=(v.perusahaan_id,v.dokumen_id)
    WHERE h.perusahaan_id=t AND h.pesanan_id=po ORDER BY v.dokumen_id,v.revisi DESC)
   SELECT FROM latest v JOIN lajur.leg_penerimaan_barang68 l ON(l.perusahaan_id,l.versi_id,l.jenis)=(v.perusahaan_id,v.id,'masuk')
   JOIN lajur.item_penerimaan_barang68 i ON(i.perusahaan_id,i.dokumen_id,i.revisi)=(v.perusahaan_id,v.dokumen_id,v.revisi)
   WHERE v.status='diakui'AND l.ordinal>oldleg.ordinal
   AND EXISTS(SELECT FROM lajur.item_penerimaan_barang68 z WHERE(z.perusahaan_id,z.dokumen_id,z.revisi,z.baris_pesanan)=(t,doc,ver,i.baris_pesanan))
  )THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada pengakuan berikutnya pada basis Pesanan ini; koreksi urutan berikut lebih dahulu';END IF;
 END IF;
 FOR item IN SELECT e.value FROM jsonb_array_elements(input->'items')e LOOP
  count_items:=count_items+1;line:=(item->>'order_item_id')::uuid;q:=(item->>'quantity')::numeric;
  SELECT x.value INTO src FROM jsonb_array_elements(source.snapshot->'item')x WHERE x.value->'isian'->>'id'=line::text;
  IF src IS NULL OR jsonb_typeof(src->'produk_referensi')IS DISTINCT FROM'object'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Baris bukan milik snapshot Pesanan yang dipilih';END IF;
  prod:=(src->'isian'->>'produk')::uuid;ordered:=(src->'isian'->>'jumlah')::numeric;
  rs:=(src->'produk_referensi'->>'rasio_satuan')::numeric;rd:=(src->'produk_referensi'->>'rasio_dasar')::numeric;
  IF rs IS NULL OR rd IS NULL OR(src->'produk_referensi'->>'produk')IS DISTINCT FROM prod::text
  OR(src->'produk_referensi'->>'satuan')IS DISTINCT FROM src->'isian'->>'satuan'
  OR lajur.konversi_jumlah_stok26(ordered,rs,rd)IS DISTINCT FROM(src->'produk_referensi'->>'jumlah_dasar')::numeric THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot satuan Pesanan tidak lengkap atau tidak konsisten';END IF;
  -- Current base-unit eligibility/accounts only; the PO owns the conversion.
  meta:=lajur.snapshot_barang_stok26(t,prod,src->'produk_referensi'->>'dasar');
  IF meta->>'dasar'IS DISTINCT FROM src->'produk_referensi'->>'dasar'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Satuan dasar produk berubah; periksa Pesanan';END IF;
  qb:=lajur.konversi_jumlah_stok26(q,rs,rd);
  WITH latest AS(SELECT DISTINCT ON(v.dokumen_id)v.* FROM lajur.versi_penerimaan_barang68 v
   JOIN lajur.penerimaan_barang68 h ON(h.perusahaan_id,h.id)=(v.perusahaan_id,v.dokumen_id)
   WHERE h.perusahaan_id=t AND h.pesanan_id=po AND h.id<>doc ORDER BY v.dokumen_id,v.revisi DESC)
  SELECT coalesce(sum(i.jumlah),0),coalesce(sum(i.jumlah)FILTER(WHERE v.status='diakui'),0),
   coalesce(sum(i.nilai_minor)FILTER(WHERE v.status='diakui'),0),
   min(i.harga_satuan_minor)FILTER(WHERE v.status='diakui'),max(i.harga_satuan_minor)FILTER(WHERE v.status='diakui')
  INTO used,before_q,before_v,min_price,max_price
  FROM latest v JOIN lajur.item_penerimaan_barang68 i ON(i.perusahaan_id,i.dokumen_id,i.revisi)=(v.perusahaan_id,v.dokumen_id,v.revisi)
  WHERE v.status<>'dihapus'AND i.baris_pesanan=line;
  IF NOT is_delete AND used+q>ordered THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah diterima melebihi sisa Pesanan';END IF;
  price:=NULL;value:=NULL;balance:=NULL;
  IF recognition<>'null'::jsonb THEN
   SELECT(x->>'unit_cost_minor')::bigint INTO STRICT price FROM jsonb_array_elements(recognition->'costs')x WHERE x->>'order_item_id'=line::text;
   IF min_price IS NOT NULL AND(min_price<>max_price OR min_price<>price)THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Biaya per satuan harus sama dengan basis pengakuan sebelumnya pada baris Pesanan';END IF;
   price:=lajur._basis_penerimaan68(t,po,line,price,control_day);
   value:=lajur._nilai_bertahap68(before_q,before_v::bigint,q,price);
   IF grni.kode IN(meta->>'akun_persediaan',meta->>'akun_hpp')
    OR EXISTS(SELECT FROM lajur.akun_kontrol_pemasok68 z WHERE(z.perusahaan_id,z.kode)=(t,grni.kode))THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun barang belum ditagih harus terpisah dari persediaan, HPP, kas, pajak dan utang faktur';END IF;
   PERFORM lajur._batas_biaya29(t,control_day,NULL,'penerimaan');
   balance:=lajur._saldo_transfer25(t,g,prod,NULL,NULL);
   IF(balance->>'terakhir')::date>control_day THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal kendali mendahului aktivitas stok berikutnya';END IF;
   IF(balance->>'jumlah')::numeric<0 OR(balance->>'nilai')::numeric<0
   OR((balance->>'jumlah')::numeric=0 AND(balance->>'nilai')::numeric<>0)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo sumber tidak konsisten';END IF;
   total:=total+value;
  END IF;
  rows:=rows||jsonb_build_array(jsonb_build_object('order_item_id',line,'product_id',prod,'label',src->'isian'->>'nama',
   'source_unit',src->'isian'->>'satuan','base_unit',src->'produk_referensi'->>'dasar','quantity',trim_scale(q)::text,
   'base_quantity',trim_scale(qb)::text,'remaining_after',trim_scale(ordered-used-CASE WHEN is_delete THEN 0 ELSE q END)::text,
   'recognized_before',trim_scale(before_q)::text,'value_minor',CASE WHEN value IS NULL THEN NULL ELSE value::text END,
   'unit_cost_minor',CASE WHEN price IS NULL THEN NULL ELSE price::text END,'ratio_source',rs::text,'ratio_base',rd::text,
   'source_snapshot',src,'profile',meta,'stock_before',balance));
 END LOOP;
 IF total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total penerimaan melebihi batas';END IF;
 IF recognition<>'null'::jsonb THEN
  SELECT coalesce(jsonb_agg(jsonb_build_object('account',account,'label',label,'debit_minor',debit::text,'credit_minor',credit::text)ORDER BY account),'[]')INTO journals
  FROM(SELECT code account,min(name)label,sum(debit)::bigint debit,sum(credit)::bigint credit FROM(
   SELECT r->'profile'->>'akun_persediaan'code,r->'profile'->>'nama_aset'name,(r->>'value_minor')::bigint debit,0::bigint credit FROM jsonb_array_elements(rows)r
   UNION ALL SELECT grni.kode,grni.nama,0,total::bigint)x GROUP BY code HAVING sum(debit)<>0 OR sum(credit)<>0)y;
 END IF;
 IF oldleg.jurnal_id IS NOT NULL THEN
  SELECT coalesce(jsonb_agg(jsonb_build_object('account',b.akun,'label','Pembalik · '||r.nama,'debit_minor',b.kredit::text,'credit_minor',b.debit::text)ORDER BY b.urutan),'[]')
  INTO inverse FROM lajur.baris_jurnal b JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)
  WHERE(b.perusahaan_id,b.jurnal_id)=(t,oldleg.jurnal_id);
 END IF;
 journals:=CASE WHEN is_delete THEN inverse ELSE inverse||journals END;
 RETURN jsonb_build_object('contract',68,'actor_id',a,'company_id',t,'command',p-'fingerprint','order_snapshot',to_jsonb(source),
 'input',input,'supplier',source.snapshot->'pemasok','warehouse',to_jsonb(warehouse),'periods',periods,'prior_periods',oldperiods,'control_periods',controlperiods,
 'prior',CASE WHEN prior.id IS NULL THEN NULL ELSE jsonb_build_object('id',prior.id,'revision',prior.revisi,'status',prior.status,'payload',prior.payload)END,
 'old_stock_leg',CASE WHEN oldleg.id IS NULL THEN NULL ELSE jsonb_build_object('id',oldleg.id,'ordinal',oldleg.ordinal,'tanggal',oldleg.tanggal,'jurnal_id',oldleg.jurnal_id,'gudang_id',oldleg.gudang_id,'total_minor',oldleg.total_minor)END,
 'items',rows,'total_minor',CASE WHEN recognition='null'::jsonb THEN NULL ELSE total::text END,'journal',journals);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_penerimaan68(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_penerimaan_barang68(p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE s jsonb;rows jsonb;message text;
BEGIN
 s:=lajur._snapshot_penerimaan68(p);
 SELECT jsonb_agg(r-ARRAY['unit_cost_minor','ratio_source','ratio_base','source_snapshot','profile','stock_before']::text[])INTO rows FROM jsonb_array_elements(s->'items')r;
 message:=CASE WHEN p->>'action'='delete'THEN'Penerimaan dihapus dengan jejak; stok dan jurnal asal yang sah dibalik tepat sekali.'
 WHEN s->'total_minor'='null'::jsonb THEN'Catat kedatangan fisik. Belum menambah stok milik perusahaan, jurnal, PPN atau utang faktur.'
 ELSE'Penguasaan terverifikasi: tambah persediaan dan barang diterima belum ditagih. Belum membuat tagihan pemasok atau PPN.'END;
 RETURN jsonb_build_object('fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'),'items',rows,'total_minor',s->'total_minor','journal',s->'journal','message',message);
END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_penerimaan_barang68(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Preserve canonical algorithms; extend only typed source dispatch and proof.
DO $bridges68$
DECLARE src text;def text;anchor text;replacement text;expr text;
BEGIN
 SELECT pg_get_viewdef('lajur.dokumen_fisik_stok'::regclass,true)INTO src;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.dokumen_fisik_stok WITH(security_barrier=true)AS '||rtrim(src,E';\n ')||$v$
 UNION ALL SELECT h.perusahaan_id,h.ordinal,'penerimaan'::text,h.id,h.tanggal
 FROM lajur.leg_penerimaan_barang68 h WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())$v$;
 SELECT pg_get_viewdef('lajur.peristiwa_stok'::regclass,true)INTO src;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.peristiwa_stok WITH(security_barrier=true)AS '||rtrim(src,E';\n ')||$v$
 UNION ALL SELECT h.perusahaan_id,h.gudang_id,i.produk_id,h.tanggal,0::integer,h.id,h.dokumen_id,h.jurnal_id,h.nomor,v.revisi,
 'penerimaan_'||h.jenis,CASE WHEN h.jenis='balik'THEN-i.jumlah_dasar ELSE i.jumlah_dasar END,
 CASE WHEN h.jenis='balik'THEN-i.nilai_minor::numeric ELSE i.nilai_minor::numeric END,
 i.akun_persediaan,i.snapshot,h.snapshot->'gudang',h.waktu,1::smallint,h.ordinal,'penerimaan'::text
 FROM lajur.leg_penerimaan_barang68 h JOIN lajur.item_leg_penerimaan68 i ON(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id)
 JOIN lajur.versi_penerimaan_barang68 v ON(v.perusahaan_id,v.id)=(h.perusahaan_id,h.versi_id)
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())$v$;
 SELECT pg_get_expr(conbin,conrelid)INTO STRICT expr FROM pg_constraint
 WHERE conrelid='lajur.dokumen_biaya_stok'::regclass AND conname='dokumen_biaya_stok_modul_check';
 ALTER TABLE lajur.dokumen_biaya_stok DROP CONSTRAINT dokumen_biaya_stok_modul_check;
 EXECUTE 'ALTER TABLE lajur.dokumen_biaya_stok ADD CONSTRAINT dokumen_biaya_stok_modul_check CHECK(('||expr||')OR modul=''penerimaan'')';

 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.cek_identitas_stok26(uuid,uuid[],boolean)');
 anchor:=$a$   UNION ALL SELECT id FROM lajur.koreksi_konversi_produk WHERE perusahaan_id=p_t$a$;
 replacement:=anchor||$r$
   UNION ALL SELECT id FROM lajur.penerimaan_barang68 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.versi_penerimaan_barang68 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.leg_penerimaan_barang68 WHERE perusahaan_id=p_t$r$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Identity source67 anchor differs';END IF;
 EXECUTE replace(def,anchor,replacement);

 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.cek_kunci_transfer(uuid,uuid[])');
 anchor:=$a$ IF EXISTS(SELECT FROM lajur.koreksi_konversi_produk$a$;
 replacement:=$r$ IF EXISTS(SELECT FROM lajur.leg_penerimaan_barang68 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.koreksi_konversi_produk$r$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Nonce source67 anchor differs';END IF;
 EXECUTE replace(def,anchor,replacement);

 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.jaga_dokumen_biaya29()');
 anchor:=$a$ IF d.modul='peralihan' THEN$a$;
 replacement:=$r$ IF d.modul='penerimaan' THEN
 SELECT h.tanggal,CASE WHEN h.jenis='balik'THEN lajur._id_biaya29(h.asal_id,'masuk')ELSE NULL END,h.jenis
 INTO STRICT day,parent,leg FROM lajur.leg_penerimaan_barang68 h WHERE(h.perusahaan_id,h.id)=(d.perusahaan_id,d.dokumen_id);
 ELSIF d.modul='peralihan' THEN$r$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Cost proof source67 anchor differs';END IF;
 EXECUTE replace(def,anchor,replacement);

 -- Same PO lock is already held by writer65 before reaching this guard.
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.simpan_dokumen_pembelian65(uuid,uuid,uuid,integer,text,text,jsonb,uuid,text)');
 anchor:=$a$ IF p_rev>0 THEN
  purpose:=lajur._tujuan_dokumen_pengadaan67(t,p_id);$a$;
 replacement:=$r$ IF p_rev>0 AND EXISTS(SELECT FROM lajur.penerimaan_barang68 WHERE(perusahaan_id,pesanan_id)=(t,p_id))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan memiliki riwayat Penerimaan. Sumber dan satuan tetap; buat Pesanan baru untuk kebutuhan berikutnya';END IF;
$r$||anchor;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'PO writer source67 anchor differs';END IF;
 EXECUTE replace(def,anchor,replacement);
END $bridges68$;

ALTER FUNCTION lajur._generasi_biaya29(uuid,text,uuid,text,bigint)RENAME TO _generasi_biaya_inti67_68;
REVOKE ALL ON FUNCTION lajur._generasi_biaya_inti67_68(uuid,text,uuid,text,bigint)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur._generasi_biaya29(p_t uuid,p_mod text,p_doc uuid,p_leg text,p_n bigint)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE h lajur.leg_penerimaan_barang68%ROWTYPE;method text;moves jsonb;
BEGIN
 IF p_mod<>'penerimaan'THEN RETURN lajur._generasi_biaya_inti67_68(p_t,p_mod,p_doc,p_leg,p_n);END IF;
 SELECT * INTO STRICT h FROM lajur.leg_penerimaan_barang68 WHERE(perusahaan_id,id)=(p_t,p_doc);
 IF h.jenis<>p_leg THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kaki biaya Penerimaan tidak sesuai';END IF;
 IF h.jenis='balik'THEN RETURN lajur._rencana_balik_biaya29(p_t,lajur._id_biaya29(h.asal_id,'masuk'),p_n);END IF;
 SELECT metode INTO STRICT method FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=p_t;
 SELECT jsonb_agg(jsonb_build_object('aksi','terima','gudang',h.gudang_id,'produk',i.produk_id,'jumlah',trim_scale(i.jumlah_dasar)::text,'nilai',i.nilai_minor)ORDER BY i.produk_id)
 INTO moves FROM lajur.item_leg_penerimaan68 i WHERE(i.perusahaan_id,i.dokumen_id)=(p_t,p_doc);
 IF moves IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rincian sumber Penerimaan tidak lengkap';END IF;
 RETURN lajur._rencana_biaya29(lajur._id_biaya29(p_doc,p_leg),p_n,h.tanggal,method,lajur._state_biaya29(p_t,p_n),moves);
END $$;
REVOKE ALL ON FUNCTION lajur._generasi_biaya29(uuid,text,uuid,text,bigint)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

ALTER FUNCTION lajur._sumber_nomor_jurnal37(uuid,uuid)RENAME TO _sumber_nomor_jurnal_inti67_68;
REVOKE ALL ON FUNCTION lajur._sumber_nomor_jurnal_inti67_68(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur._sumber_nomor_jurnal37(p_perusahaan uuid,p_jurnal uuid)
RETURNS TABLE(mesin text,peristiwa_id uuid,kaki text,asal_jurnal uuid)
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE old record;h lajur.leg_penerimaan_barang68%ROWTYPE;original uuid;
BEGIN
 SELECT * INTO STRICT old FROM lajur._sumber_nomor_jurnal_inti67_68(p_perusahaan,p_jurnal);
 SELECT * INTO h FROM lajur.leg_penerimaan_barang68 WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal);
 IF NOT FOUND THEN RETURN QUERY SELECT old.mesin,old.peristiwa_id,old.kaki,old.asal_jurnal;RETURN;END IF;
 IF old.mesin<>'LAMA'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal mempunyai lebih dari satu sumber bisnis';END IF;
 IF h.asal_id IS NOT NULL THEN SELECT jurnal_id INTO STRICT original FROM lajur.leg_penerimaan_barang68 WHERE(perusahaan_id,id)=(p_perusahaan,h.asal_id);END IF;
 RETURN QUERY SELECT'TRM'::text,h.versi_id,h.jenis,original;
END $$;
REVOKE ALL ON FUNCTION lajur._sumber_nomor_jurnal37(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._kunci_penerimaan68(t uuid,p jsonb)RETURNS void
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE po uuid:=(p->>'order_id')::uuid;doc uuid:=(p->>'receipt_id')::uuid;event uuid:=(p->>'event_id')::uuid;
 current_input jsonb;source jsonb;warehouses uuid[];products uuid[];ids uuid[];d uuid;n bigint;h integer;account text;
BEGIN
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||po::text,0));
 SELECT snapshot INTO STRICT source FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,po)ORDER BY revisi DESC LIMIT 1;
 SELECT payload->'input'INTO current_input FROM lajur.versi_penerimaan_barang68 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
 SELECT array_agg(DISTINCT x)INTO warehouses FROM unnest(ARRAY[
  nullif(p->'input'->>'warehouse_id','')::uuid,nullif(current_input->>'warehouse_id','')::uuid])x WHERE x IS NOT NULL;
 SELECT array_agg(DISTINCT(x->'isian'->>'produk')::uuid)INTO products FROM jsonb_array_elements(source->'item')x;
 ids:=ARRAY[event,lajur._kunci_anak_pembelian65(event,doc,'stok-masuk68'),lajur._kunci_anak_pembelian65(event,doc,'stok-balik68')];
 IF p->>'revision'='0'THEN ids:=array_prepend(doc,ids);END IF;
 PERFORM lajur.kunci_dokumen_stok26(t,ids,CASE WHEN p->>'revision'='0'THEN ARRAY[]::uuid[]ELSE ARRAY[doc]END);
 FOR n IN SELECT DISTINCT k FROM(
  SELECT hashtextextended(t::text||x::text,22)k FROM unnest(warehouses)x
  UNION ALL SELECT hashtextextended(t::text||x::text,5)FROM unnest(products)x)v ORDER BY k LOOP
  PERFORM pg_advisory_xact_lock(n);
 END LOOP;
 FOR d IN SELECT unnest(warehouses)ORDER BY 1 LOOP PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,d)FOR UPDATE;END LOOP;
 FOR d IN SELECT unnest(products)ORDER BY 1 LOOP
  PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(t,d)FOR UPDATE;
  PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,d)FOR UPDATE;
 END LOOP;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(source->'isian'->>'pemasok')::uuid)FOR UPDATE;
 FOR h IN SELECT DISTINCT hashtext(t::text||'/'||g::text||'/'||z::text)k FROM unnest(warehouses)g CROSS JOIN unnest(products)z ORDER BY k LOOP
  PERFORM pg_advisory_xact_lock(7146092,h);
 END LOOP;
 -- Row locks make active accounts and open periods stable until commit.
 FOR account IN SELECT DISTINCT code FROM(
  SELECT r.kode code FROM lajur.rekening r WHERE r.perusahaan_id=t AND r.kode IN(
   p->'input'->'recognition'->>'grni_account',current_input->'recognition'->>'grni_account')
  UNION ALL SELECT r.kode FROM lajur.rekening r JOIN lajur.profil_persediaan f ON f.perusahaan_id=r.perusahaan_id AND r.kode IN(f.akun_persediaan,f.akun_hpp)
   WHERE f.perusahaan_id=t AND f.produk_id=ANY(products)
 )v ORDER BY code LOOP
  -- Strongest mode first, in one sorted order; never SHARE then upgrade.
  IF account IS NOT DISTINCT FROM p->'input'->'recognition'->>'grni_account'
  OR account IS NOT DISTINCT FROM current_input->'recognition'->>'grni_account'THEN
   PERFORM 1 FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,account)FOR UPDATE;
  ELSE PERFORM 1 FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,account)FOR SHARE;END IF;
 END LOOP;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t AND EXISTS(
  SELECT FROM unnest(ARRAY[
   nullif(p->'input'->>'received_on','')::date,nullif(p->'input'->'recognition'->>'control_on','')::date,
   nullif(current_input->>'received_on','')::date,nullif(current_input->'recognition'->>'control_on','')::date])x
  WHERE x BETWEEN awal AND akhir)ORDER BY id FOR SHARE;
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_penerimaan68(uuid,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Journal operations remain wrappers over the same canonical posting engine.
CREATE FUNCTION lajur._jurnal_penerimaan68(t uuid,a uuid,p_id uuid,p_key uuid,s jsonb,p_original uuid DEFAULT NULL)
RETURNS uuid LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE original lajur.leg_penerimaan_barang68%ROWTYPE;lines jsonb;total bigint;day date;grni text;
BEGIN
 IF p_original IS NOT NULL THEN
  SELECT * INTO STRICT original FROM lajur.leg_penerimaan_barang68 WHERE(perusahaan_id,id)=(t,p_original);
  IF original.total_minor=0 THEN RETURN NULL;END IF;
  RETURN lajur.balik_jurnal_berjejak(original.jurnal_id,p_id,p_key,original.tanggal,'Pembalik Penerimaan · '||original.nomor);
 END IF;
 IF s->'total_minor'='null'::jsonb OR(s->>'total_minor')::bigint=0 THEN RETURN NULL;END IF;
 total:=(s->>'total_minor')::bigint;day:=(s->'input'->'recognition'->>'control_on')::date;grni:=s->'input'->'recognition'->>'grni_account';
 SELECT jsonb_agg(jsonb_build_object('akun',account,'debit',amount,'kredit',0)ORDER BY account)INTO lines
 FROM(SELECT x->'profile'->>'akun_persediaan'account,sum((x->>'value_minor')::bigint)::bigint amount
 FROM jsonb_array_elements(s->'items')x GROUP BY x->'profile'->>'akun_persediaan'HAVING sum((x->>'value_minor')::bigint)>0)v;
 lines:=lines||jsonb_build_array(jsonb_build_object('akun',grni,'debit',0,'kredit',total));
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
 VALUES(p_id,t,a,'Pengakuan Penerimaan barang · '||(s->'order_snapshot'->>'dokumen_id'),lines);
 RETURN lajur.posting_draf(p_id,1,day,p_key);
END $$;
REVOKE ALL ON FUNCTION lajur._jurnal_penerimaan68(uuid,uuid,uuid,uuid,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._catat_leg_penerimaan68(t uuid,a uuid,p_id uuid,p_event uuid,p_doc uuid,p_key uuid,s jsonb,p_journal uuid,p_original uuid DEFAULT NULL)
RETURNS uuid LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE original lajur.leg_penerimaan_barang68%ROWTYPE;h lajur.penerimaan_barang68%ROWTYPE;
 day date;g uuid;total bigint;kind text;number bigint;rows jsonb:='[]';r record;bs jsonb;after_q numeric;after_v numeric;
 snapshot jsonb;warehouse jsonb;product uuid;q numeric;v bigint;account text;source_snapshot jsonb;cost_parent uuid;
BEGIN
 SELECT * INTO STRICT h FROM lajur.penerimaan_barang68 WHERE(perusahaan_id,id)=(t,p_doc);
 IF p_original IS NOT NULL THEN
  SELECT * INTO STRICT original FROM lajur.leg_penerimaan_barang68 WHERE(perusahaan_id,id)=(t,p_original)AND jenis='masuk';
  kind:='balik';g:=original.gudang_id;day:=original.tanggal;total:=original.total_minor;warehouse:=original.snapshot->'gudang';
 ELSE
  kind:='masuk';g:=(s->'input'->>'warehouse_id')::uuid;day:=(s->'input'->'recognition'->>'control_on')::date;
  total:=(s->>'total_minor')::bigint;warehouse:=s->'warehouse';
 END IF;
 IF(p_journal IS NULL)IS DISTINCT FROM(total=0)OR(p_journal IS NOT NULL AND p_journal<>p_id)THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal dan nilai kaki penerimaan tidak sesuai';END IF;
 IF kind='balik'THEN
  FOR r IN SELECT i.produk_id p,i.jumlah_dasar q,i.nilai_minor v,i.akun_persediaan account,i.snapshot src
   FROM lajur.item_leg_penerimaan68 i WHERE(i.perusahaan_id,i.dokumen_id)=(t,p_original)ORDER BY i.produk_id LOOP
   bs:=lajur._saldo_transfer25(t,g,r.p,NULL,NULL);after_q:=(bs->>'jumlah')::numeric-r.q;after_v:=(bs->>'nilai')::numeric-r.v;
   IF(bs->>'ordinal')::bigint IS DISTINCT FROM original.ordinal OR after_q<0 OR after_v<0 OR(after_q=0 AND after_v<>0)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber stok berubah sebelum pembalik Penerimaan';END IF;
   rows:=rows||jsonb_build_array(jsonb_build_object('produk',r.p,'jumlah_dasar',trim_scale(r.q)::text,'nilai',r.v,'akun_persediaan',r.account,
    'source',r.src,'saldo',bs,'sesudah_jumlah',after_q::text,'sesudah_nilai',after_v::text));
  END LOOP;
 ELSE
  FOR r IN SELECT(x->>'product_id')::uuid p,sum((x->>'base_quantity')::numeric)q,sum((x->>'value_minor')::bigint)::bigint v,
   min(x->'profile'->>'akun_persediaan')account,jsonb_agg(x ORDER BY x->>'order_item_id')src
   FROM jsonb_array_elements(s->'items')x GROUP BY x->>'product_id'ORDER BY x->>'product_id'LOOP
   bs:=lajur._saldo_transfer25(t,g,r.p,NULL,NULL);after_q:=(bs->>'jumlah')::numeric+r.q;after_v:=(bs->>'nilai')::numeric+r.v;
   IF(bs->>'terakhir')::date>day THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo atau tanggal berubah sebelum pengakuan Penerimaan';END IF;
   rows:=rows||jsonb_build_array(jsonb_build_object('produk',r.p,'jumlah_dasar',trim_scale(r.q)::text,'nilai',r.v,'akun_persediaan',r.account,
    'source',r.src,'saldo',bs,'sesudah_jumlah',after_q::text,'sesudah_nilai',after_v::text));
  END LOOP;
 END IF;
 INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1)ON CONFLICT(perusahaan_id)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO number;
 snapshot:=jsonb_build_object('gudang',warehouse,'item',rows,'pengguna',a,'perusahaan',t,'tanggal',day,'asal',p_original,'versi',p_event);
 INSERT INTO lajur.leg_penerimaan_barang68(perusahaan_id,id,dokumen_id,versi_id,asal_id,jenis,ordinal,gudang_id,tanggal,jurnal_id,permintaan_id,pengguna_id,nomor,total_minor,snapshot)
 VALUES(t,p_id,p_doc,p_event,p_original,kind,number,g,day,p_journal,p_key,a,h.nomor,total,snapshot);
 FOR source_snapshot IN SELECT value FROM jsonb_array_elements(rows)LOOP
  INSERT INTO lajur.item_leg_penerimaan68 VALUES(t,p_id,(source_snapshot->>'produk')::uuid,(source_snapshot->>'jumlah_dasar')::numeric,
   (source_snapshot->>'nilai')::bigint,source_snapshot->>'akun_persediaan',source_snapshot);
 END LOOP;
 IF p_original IS NOT NULL THEN cost_parent:=lajur._id_biaya29(p_original,'masuk');END IF;
 PERFORM lajur._catat_biaya29(t,'penerimaan',p_id,kind,day,cost_parent);
 RETURN p_id;
END $$;
REVOKE ALL ON FUNCTION lajur._catat_leg_penerimaan68(uuid,uuid,uuid,uuid,uuid,uuid,jsonb,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.simpan_penerimaan_barang68(p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p jsonb:=lajur._isian_penerimaan68(p_raw);t uuid;a uuid;doc uuid;event uuid;key uuid;old_version lajur.versi_penerimaan_barang68%ROWTYPE;
 root lajur.penerimaan_barang68%ROWTYPE;prior lajur.versi_penerimaan_barang68%ROWTYPE;s jsonb;input jsonb;r jsonb;num integer:=0;
 keys uuid[];incoming uuid;inverse uuid;j_in uuid;j_inverse uuid;old_stock uuid;
 verified boolean;deleted boolean;fingerprint text;year integer;seq bigint;number text;state text;fresh boolean;costs boolean;
BEGIN
 PERFORM lajur._kontrak_aset62();PERFORM lajur.awal_manufaktur28();PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF(p->>'company_id')::uuid<>t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan tidak sesuai sesi';END IF;
 IF jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pratinjau terbaru wajib sebelum Simpan';END IF;
 doc:=(p->>'receipt_id')::uuid;event:=(p->>'event_id')::uuid;key:=(p->>'request_id')::uuid;
 -- A byte/intent-identical retry returns its original acknowledged event even
 -- if the receipt has since gained another revision. Current rights still apply.
 SELECT * INTO old_version FROM lajur.versi_penerimaan_barang68 WHERE(perusahaan_id,permintaan_id)=(t,key);
 IF FOUND THEN
  IF(old_version.payload,old_version.pengguna_id,old_version.prinsipal,old_version.prinsipal_oid)
   IS DISTINCT FROM(p,a,session_user::name,(SELECT oid FROM pg_roles WHERE rolname=session_user))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah dipakai dengan isi atau pelaku berbeda';END IF;
  SELECT * INTO STRICT root FROM lajur.penerimaan_barang68 WHERE(perusahaan_id,id)=(t,old_version.dokumen_id);
  RETURN jsonb_build_object('receipt_id',root.id,'event_id',old_version.id,'revision',old_version.revisi,'number',root.nomor,'replayed',true);
 END IF;
 incoming:=lajur._kunci_anak_pembelian65(event,doc,'stok-masuk68');inverse:=lajur._kunci_anak_pembelian65(event,doc,'stok-balik68');
 keys:=ARRAY[key,lajur._kunci_anak_pembelian65(key,event,'jurnal-masuk68'),lajur._kunci_anak_pembelian65(key,event,'jurnal-balik68')];
 IF(SELECT count(DISTINCT x)FROM unnest(keys)x)<>3 OR incoming=inverse OR incoming IN(doc,event)OR inverse IN(doc,event)THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas anak Penerimaan bertabrakan';END IF;
 PERFORM lajur.kunci_request_stok26(t,keys);
 SELECT * INTO old_version FROM lajur.versi_penerimaan_barang68 WHERE(perusahaan_id,permintaan_id)=(t,key);
 IF FOUND THEN
  IF(old_version.payload,old_version.pengguna_id,old_version.prinsipal,old_version.prinsipal_oid)
   IS DISTINCT FROM(p,a,session_user::name,(SELECT oid FROM pg_roles WHERE rolname=session_user))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah dipakai dengan isi atau pelaku berbeda';END IF;
  SELECT * INTO STRICT root FROM lajur.penerimaan_barang68 WHERE(perusahaan_id,id)=(t,old_version.dokumen_id);
  RETURN jsonb_build_object('receipt_id',root.id,'event_id',old_version.id,'revision',old_version.revisi,'number',root.nomor,'replayed',true);
 END IF;
 PERFORM lajur.validasi_request_stok26(t,keys);
 fresh:=lajur.klaim_request_aset_kandidat(key,'penerimaan',p,event);
 IF NOT fresh THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah dipakai jalur lain';END IF;
 PERFORM lajur._kunci_penerimaan68(t,p);
 s:=lajur._snapshot_penerimaan68(p);fingerprint:=encode(sha256(convert_to(s::text,'UTF8')),'hex');
 IF fingerprint IS DISTINCT FROM p->>'fingerprint'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dampak atau sisa berubah. Periksa pratinjau terbaru';END IF;
 input:=s->'input';deleted:=p->>'action'='delete';verified:=input->'recognition'<>'null'::jsonb;
 SELECT * INTO prior FROM lajur.versi_penerimaan_barang68 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
 old_stock:=nullif(s->'old_stock_leg'->>'id','')::uuid;
 IF old_stock IS NOT NULL THEN j_inverse:=lajur._jurnal_penerimaan68(t,a,inverse,keys[3],s,old_stock);END IF;
 IF verified AND NOT deleted THEN j_in:=lajur._jurnal_penerimaan68(t,a,incoming,keys[2],s,NULL);END IF;
 SELECT * INTO root FROM lajur.penerimaan_barang68 WHERE(perusahaan_id,id)=(t,doc);
 IF root.id IS NULL THEN
  year:=extract(year FROM(input->>'received_on')::date)::integer;
  INSERT INTO lajur.nomor_penerimaan_barang68 AS c VALUES(t,year,1)ON CONFLICT(perusahaan_id,tahun)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO seq;
  number:='TRM-'||lpad(year::text,4,'0')||'-'||lpad(seq::text,greatest(6,length(seq::text)),'0');
  INSERT INTO lajur.penerimaan_barang68 VALUES(t,doc,(p->>'order_id')::uuid,(p->>'order_revision')::integer,(s->'order_snapshot'->>'id')::uuid,year,seq,number);
 ELSE number:=root.nomor;END IF;
 state:=CASE WHEN deleted THEN'dihapus'WHEN verified THEN'diakui'ELSE'fisik'END;
 INSERT INTO lajur.versi_penerimaan_barang68(perusahaan_id,dokumen_id,revisi,id,asal_id,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,aksi,status,
  gudang_id,tanggal_fisik,tanggal_kendali,akun_grni,total_minor,alasan,payload,snapshot)
 VALUES(t,doc,(p->>'revision')::integer+1,event,prior.id,key,a,session_user,(SELECT oid FROM pg_roles WHERE rolname=session_user),
 p->>'action',state,(input->>'warehouse_id')::uuid,(input->>'received_on')::date,
 (input->'recognition'->>'control_on')::date,input->'recognition'->>'grni_account',(s->>'total_minor')::bigint,p->>'reason',p,s);
 FOR r IN SELECT value FROM jsonb_array_elements(s->'items')LOOP
  num:=num+1;
  INSERT INTO lajur.item_penerimaan_barang68 VALUES(t,doc,(p->>'revision')::integer+1,(r->>'order_item_id')::uuid,num,
  (r->>'product_id')::uuid,r->>'source_unit',r->>'base_unit',(r->>'ratio_source')::numeric,(r->>'ratio_base')::numeric,
  (r->>'quantity')::numeric,(r->>'base_quantity')::numeric,(r->>'unit_cost_minor')::bigint,(r->>'value_minor')::bigint,
  CASE WHEN verified THEN r->'profile'->>'akun_persediaan'END,CASE WHEN verified THEN r->'profile'->>'akun_hpp'END,r);
 END LOOP;
 IF old_stock IS NOT NULL THEN PERFORM lajur._catat_leg_penerimaan68(t,a,inverse,event,doc,keys[3],s,j_inverse,old_stock);END IF;
 IF verified AND NOT deleted THEN PERFORM lajur._catat_leg_penerimaan68(t,a,incoming,event,doc,keys[2],s,j_in,NULL);END IF;
 RETURN jsonb_build_object('receipt_id',doc,'event_id',event,'revision',(p->>'revision')::integer+1,'number',number,'replayed',false);
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_penerimaan_barang68(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.jaga_penerimaan68()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;version_id uuid;v lajur.versi_penerimaan_barang68%ROWTYPE;h lajur.penerimaan_barang68%ROWTYPE;
 prior lajur.versi_penerimaan_barang68%ROWTYPE;p jsonb;s jsonb;effective jsonb;x jsonb;old_stock uuid;expected_legs integer;n integer;sum_value numeric;
 before_q numeric;before_value numeric;used_q numeric;min_price bigint;max_price bigint;order_qty numeric;expected_value bigint;recognized boolean;deleted boolean;source jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF TG_TABLE_NAME='versi_penerimaan_barang68'THEN version_id:=NEW.id;
 ELSIF TG_TABLE_NAME='item_penerimaan_barang68'THEN
  SELECT id INTO STRICT version_id FROM lajur.versi_penerimaan_barang68 WHERE(perusahaan_id,dokumen_id,revisi)=(NEW.perusahaan_id,NEW.dokumen_id,NEW.revisi);
 ELSIF TG_TABLE_NAME='leg_penerimaan_barang68'THEN version_id:=NEW.versi_id;
 ELSE SELECT versi_id INTO STRICT version_id FROM lajur.leg_penerimaan_barang68 WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.dokumen_id);
 END IF;
 SELECT * INTO STRICT v FROM lajur.versi_penerimaan_barang68 WHERE(perusahaan_id,id)=(t,version_id);
 SELECT * INTO STRICT h FROM lajur.penerimaan_barang68 WHERE(perusahaan_id,id)=(t,v.dokumen_id);
 p:=lajur._isian_penerimaan68(v.payload);s:=v.snapshot;effective:=s->'input';deleted:=v.aksi='delete';recognized:=effective->'recognition'<>'null'::jsonb;
 IF(v.perusahaan_id,v.pengguna_id,v.prinsipal,v.prinsipal_oid,v.waktu)IS DISTINCT FROM
  (t,a,session_user::name,(SELECT oid FROM pg_roles WHERE rolname=session_user),CURRENT_TIMESTAMP)
 OR(p->>'company_id')::uuid<>t OR(p->>'receipt_id')::uuid<>h.id OR(p->>'event_id')::uuid<>v.id
 OR(p->>'request_id')::uuid<>v.permintaan_id OR(p->>'revision')::integer<>v.revisi-1
 OR(p->>'order_id')::uuid<>h.pesanan_id OR(p->>'order_revision')::integer<>h.revisi_pesanan
 OR p->>'action'<>v.aksi OR p->>'reason'<>v.alasan OR s->'command'IS DISTINCT FROM(p-'fingerprint')
 OR s->>'actor_id'<>a::text OR s->>'company_id'<>t::text OR s->>'contract'<>'68'
 OR(p->>'fingerprint')IS DISTINCT FROM encode(sha256(convert_to(s::text,'UTF8')),'hex')
 OR NOT EXISTS(SELECT FROM lajur.request_aset_kandidat r WHERE(r.perusahaan_id,r.permintaan_id,r.pengguna_id,r.jalur,r.payload,r.hasil_id)=(t,v.permintaan_id,a,'penerimaan',p,v.id))THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas, pratinjau atau receipt Penerimaan tidak sesuai';END IF;
 IF v.revisi=1 THEN
  IF v.asal_id IS NOT NULL OR s->'prior'IS DISTINCT FROM'null'::jsonb OR h.tahun<>extract(year FROM v.tanggal_fisik)::integer THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rantai awal Penerimaan tidak sesuai';END IF;
 ELSE
  SELECT * INTO STRICT prior FROM lajur.versi_penerimaan_barang68 WHERE(perusahaan_id,dokumen_id,revisi)=(t,h.id,v.revisi-1);
  IF v.asal_id IS DISTINCT FROM prior.id OR prior.status='dihapus'OR(s->'prior'->>'id')IS DISTINCT FROM prior.id::text THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rantai koreksi Penerimaan tidak sesuai';END IF;
 END IF;
 IF effective IS DISTINCT FROM(CASE WHEN deleted THEN prior.payload->'input'ELSE p->'input'END)
 OR(v.gudang_id,v.tanggal_fisik,v.tanggal_kendali,v.akun_grni,v.total_minor)IS DISTINCT FROM
 ((effective->>'warehouse_id')::uuid,(effective->>'received_on')::date,(effective->'recognition'->>'control_on')::date,
  effective->'recognition'->>'grni_account',(s->>'total_minor')::bigint)
 OR v.status<>(CASE WHEN deleted THEN'dihapus'WHEN recognized THEN'diakui'ELSE'fisik'END)THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Status dan rincian fisik/pengakuan tidak sesuai';END IF;
 PERFORM lajur._periode_penerimaan68(t,v.tanggal_fisik);
 IF v.tanggal_kendali IS NOT NULL THEN PERFORM lajur._periode_penerimaan68(t,v.tanggal_kendali);END IF;
 IF h.nomor<>'TRM-'||lpad(h.tahun::text,4,'0')||'-'||lpad(h.urutan::text,greatest(6,length(h.urutan::text)),'0')
 OR NOT EXISTS(SELECT FROM lajur.nomor_penerimaan_barang68 WHERE(perusahaan_id,tahun)=(t,h.tahun)AND terakhir>=h.urutan)
 OR NOT EXISTS(SELECT FROM lajur.versi_dokumen_pembelian65 z WHERE(z.perusahaan_id,z.dokumen_id,z.revisi,z.id)=(t,h.pesanan_id,h.revisi_pesanan,h.versi_pesanan)AND to_jsonb(z)=s->'order_snapshot')THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nomor atau sumber Pesanan tidak sesuai';END IF;
 PERFORM lajur.cek_identitas_stok26(t,ARRAY[h.id,v.id],false);
 SELECT count(*),sum(nilai_minor)INTO n,sum_value FROM lajur.item_penerimaan_barang68 WHERE(perusahaan_id,dokumen_id,revisi)=(t,h.id,v.revisi);
 IF n<>jsonb_array_length(effective->'items')OR n<>jsonb_array_length(s->'items')
 OR(recognized AND sum_value IS DISTINCT FROM v.total_minor)THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kumpulan atau total rincian Penerimaan tidak sesuai';END IF;
 IF EXISTS(SELECT FROM jsonb_array_elements(s->'items')WITH ORDINALITY x(r,k)
  LEFT JOIN lajur.item_penerimaan_barang68 i ON(i.perusahaan_id,i.dokumen_id,i.revisi,i.baris_pesanan)=(t,h.id,v.revisi,(x.r->>'order_item_id')::uuid)
  WHERE i.baris_pesanan IS NULL OR i.urutan<>x.k OR i.snapshot IS DISTINCT FROM x.r
  OR(i.produk_id,i.satuan_input,i.satuan_dasar,i.rasio_satuan,i.rasio_dasar,i.jumlah,i.jumlah_dasar,i.harga_satuan_minor,i.nilai_minor,i.akun_persediaan,i.akun_hpp)
  IS DISTINCT FROM((x.r->>'product_id')::uuid,x.r->>'source_unit',x.r->>'base_unit',(x.r->>'ratio_source')::numeric,(x.r->>'ratio_base')::numeric,
   (x.r->>'quantity')::numeric,(x.r->>'base_quantity')::numeric,(x.r->>'unit_cost_minor')::bigint,(x.r->>'value_minor')::bigint,
   CASE WHEN recognized THEN x.r->'profile'->>'akun_persediaan'END,CASE WHEN recognized THEN x.r->'profile'->>'akun_hpp'END)
  OR i.jumlah_dasar IS DISTINCT FROM lajur.konversi_jumlah_stok26(i.jumlah,i.rasio_satuan,i.rasio_dasar)
 )THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti tiap rincian Penerimaan tidak sesuai';END IF;
 -- Reconcile the PO-item basis from the other latest receipt facts under the
 -- common PO lock. A fabricated recognized_before cannot justify an amount.
 FOR x IN SELECT value FROM jsonb_array_elements(s->'items')LOOP
  WITH latest AS(SELECT DISTINCT ON(z.dokumen_id)z.* FROM lajur.versi_penerimaan_barang68 z
   JOIN lajur.penerimaan_barang68 r ON(r.perusahaan_id,r.id)=(z.perusahaan_id,z.dokumen_id)
   WHERE r.perusahaan_id=t AND r.pesanan_id=h.pesanan_id AND r.id<>h.id ORDER BY z.dokumen_id,z.revisi DESC)
  SELECT coalesce(sum(i.jumlah),0),coalesce(sum(i.jumlah)FILTER(WHERE z.status='diakui'),0),coalesce(sum(i.nilai_minor)FILTER(WHERE z.status='diakui'),0),
   min(i.harga_satuan_minor)FILTER(WHERE z.status='diakui'),max(i.harga_satuan_minor)FILTER(WHERE z.status='diakui')
  INTO used_q,before_q,before_value,min_price,max_price FROM latest z JOIN lajur.item_penerimaan_barang68 i
  ON(i.perusahaan_id,i.dokumen_id,i.revisi)=(z.perusahaan_id,z.dokumen_id,z.revisi)
  WHERE z.status<>'dihapus'AND i.baris_pesanan=(x->>'order_item_id')::uuid;
  SELECT z INTO STRICT source FROM jsonb_array_elements(s->'order_snapshot'->'snapshot'->'item')z WHERE z->'isian'->>'id'=x->>'order_item_id';
  order_qty:=(source->'isian'->>'jumlah')::numeric;
  IF x->'source_snapshot'IS DISTINCT FROM source OR(x->>'recognized_before')::numeric<>before_q
  OR(x->>'remaining_after')::numeric<>order_qty-used_q-(CASE WHEN deleted THEN 0 ELSE(x->>'quantity')::numeric END)
  OR(x->>'remaining_after')::numeric<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sisa atau snapshot baris Pesanan tidak sesuai';END IF;
  IF recognized THEN
   IF min_price IS NOT NULL AND(min_price<>max_price OR min_price<>(x->>'unit_cost_minor')::bigint)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Basis harga kumulatif tidak konsisten';END IF;
   PERFORM lajur._basis_penerimaan68(t,h.pesanan_id,(x->>'order_item_id')::uuid,(x->>'unit_cost_minor')::bigint,v.tanggal_kendali);
   expected_value:=lajur._nilai_bertahap68(before_q,before_value::bigint,(x->>'quantity')::numeric,(x->>'unit_cost_minor')::bigint);
   IF expected_value IS DISTINCT FROM(x->>'value_minor')::bigint THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nilai kumulatif tidak sesuai';END IF;
  END IF;
 END LOOP;
 old_stock:=nullif(s->'old_stock_leg'->>'id','')::uuid;
 expected_legs:=CASE WHEN old_stock IS NOT NULL THEN 1 ELSE 0 END+CASE WHEN recognized AND NOT deleted THEN 1 ELSE 0 END;
 IF(SELECT count(*)FROM lajur.leg_penerimaan_barang68 WHERE(perusahaan_id,versi_id)=(t,v.id))<>expected_legs
 OR(old_stock IS NOT NULL AND NOT EXISTS(SELECT FROM lajur.leg_penerimaan_barang68 WHERE(perusahaan_id,versi_id,asal_id,jenis,id,permintaan_id)=
 (t,v.id,old_stock,'balik',lajur._kunci_anak_pembelian65(v.id,h.id,'stok-balik68'),lajur._kunci_anak_pembelian65(v.permintaan_id,v.id,'jurnal-balik68'))))
 OR(recognized AND NOT deleted AND NOT EXISTS(SELECT FROM lajur.leg_penerimaan_barang68 WHERE(perusahaan_id,versi_id,jenis,id,permintaan_id)=
 (t,v.id,'masuk',lajur._kunci_anak_pembelian65(v.id,h.id,'stok-masuk68'),lajur._kunci_anak_pembelian65(v.permintaan_id,v.id,'jurnal-masuk68'))))THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kaki pembalik/pengganti tidak lengkap atau ganda';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_penerimaan68()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER bukti_penerimaan68 AFTER INSERT ON lajur.versi_penerimaan_barang68 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_penerimaan68();
CREATE CONSTRAINT TRIGGER bukti_item_penerimaan68 AFTER INSERT ON lajur.item_penerimaan_barang68 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_penerimaan68();
CREATE CONSTRAINT TRIGGER kumpulan_leg_penerimaan68 AFTER INSERT ON lajur.leg_penerimaan_barang68 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_penerimaan68();
CREATE CONSTRAINT TRIGGER kumpulan_item_leg_penerimaan68 AFTER INSERT ON lajur.item_leg_penerimaan68 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_penerimaan68();

CREATE FUNCTION lajur.jaga_leg_penerimaan68()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h lajur.leg_penerimaan_barang68%ROWTYPE;v lajur.versi_penerimaan_barang68%ROWTYPE;original lajur.leg_penerimaan_barang68%ROWTYPE;
 item record;bs jsonb;sign integer;actual jsonb;expected jsonb;total numeric;cnt integer;child jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF TG_TABLE_NAME='leg_penerimaan_barang68'THEN SELECT * INTO STRICT h FROM lajur.leg_penerimaan_barang68 WHERE(perusahaan_id,id)=(t,NEW.id);
 ELSE SELECT * INTO STRICT h FROM lajur.leg_penerimaan_barang68 WHERE(perusahaan_id,id)=(t,NEW.dokumen_id);END IF;
 SELECT * INTO STRICT v FROM lajur.versi_penerimaan_barang68 WHERE(perusahaan_id,id)=(t,h.versi_id);
 IF(h.pengguna_id,h.waktu)IS DISTINCT FROM(a,CURRENT_TIMESTAMP)OR h.dokumen_id<>v.dokumen_id THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pelaku atau dokumen kaki stok tidak sesuai';END IF;
 IF h.jenis='balik'THEN
  SELECT * INTO STRICT original FROM lajur.leg_penerimaan_barang68 WHERE(perusahaan_id,id)=(t,h.asal_id)AND jenis='masuk';
  IF(h.gudang_id,h.tanggal,h.total_minor)IS DISTINCT FROM(original.gudang_id,original.tanggal,original.total_minor)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik tidak sama dengan sumber stok';END IF;
  expected:=(SELECT jsonb_agg(jsonb_build_array(produk_id,jumlah_dasar,nilai_minor,akun_persediaan)ORDER BY produk_id)
   FROM lajur.item_leg_penerimaan68 WHERE(perusahaan_id,dokumen_id)=(t,original.id));
 ELSE
  IF v.status<>'diakui'OR(h.gudang_id,h.tanggal,h.total_minor)IS DISTINCT FROM(v.gudang_id,v.tanggal_kendali,v.total_minor)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pengakuan stok tidak sama dengan versi Penerimaan';END IF;
  expected:=(SELECT jsonb_agg(jsonb_build_array(prod,q,amount,account)ORDER BY prod)FROM(
   SELECT produk_id prod,sum(jumlah_dasar)q,sum(nilai_minor)::bigint amount,min(akun_persediaan)account
   FROM lajur.item_penerimaan_barang68 WHERE(perusahaan_id,dokumen_id,revisi)=(t,v.dokumen_id,v.revisi)GROUP BY produk_id)x);
 END IF;
 SELECT jsonb_agg(jsonb_build_array(produk_id,jumlah_dasar,nilai_minor,akun_persediaan)ORDER BY produk_id),sum(nilai_minor),count(*)
 INTO actual,total,cnt FROM lajur.item_leg_penerimaan68 WHERE(perusahaan_id,dokumen_id)=(t,h.id);
 IF actual IS DISTINCT FROM expected OR total IS DISTINCT FROM h.total_minor OR cnt=0
 OR cnt<>jsonb_array_length(h.snapshot->'item')THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kumpulan stok Penerimaan tidak sama dengan sumber';END IF;
 PERFORM lajur.cek_identitas_stok26(t,ARRAY[h.id],false),lajur.jaga_urutan_fisik26(t,h.ordinal),lajur._periode_penerimaan68(t,h.tanggal);
 sign:=CASE WHEN h.jenis='balik'THEN-1 ELSE 1 END;
 FOR item IN SELECT * FROM lajur.item_leg_penerimaan68 WHERE(perusahaan_id,dokumen_id)=(t,h.id)LOOP
  bs:=lajur._saldo_transfer25(t,h.gudang_id,item.produk_id,h.id,h.ordinal);
  IF item.snapshot->'saldo'IS DISTINCT FROM bs
  OR(item.snapshot->>'sesudah_jumlah')::numeric IS DISTINCT FROM(bs->>'jumlah')::numeric+sign*item.jumlah_dasar
  OR(item.snapshot->>'sesudah_nilai')::numeric IS DISTINCT FROM(bs->>'nilai')::numeric+sign*item.nilai_minor
  OR(item.snapshot->>'sesudah_jumlah')::numeric<0 OR(item.snapshot->>'sesudah_nilai')::numeric<0
  OR((item.snapshot->>'sesudah_jumlah')::numeric=0 AND(item.snapshot->>'sesudah_nilai')::numeric<>0)
  OR(h.jenis='balik'AND(bs->>'ordinal')::bigint IS DISTINCT FROM original.ordinal)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti saldo atau frontier pasangan stok tidak sesuai';END IF;
 END LOOP;
 IF h.total_minor=0 THEN
  IF h.jurnal_id IS NOT NULL OR EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,permintaan_id)=(t,h.permintaan_id))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nilai0turunan tidak membuat jurnal palsu';END IF;
 ELSE
  IF NOT EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.audit_posting ap ON(ap.perusahaan_id,ap.jurnal_id)=(j.perusahaan_id,j.id)
   WHERE(j.perusahaan_id,j.id,j.permintaan_id,j.draf_id,j.revisi_draf,j.tanggal,j.diposting_oleh,ap.pengguna_id)=(t,h.id,h.permintaan_id,h.id,1,h.tanggal,a,a))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal kanonis atau audit kaki stok tidak sesuai';END IF;
  IF h.jenis='balik'THEN
   expected:=(SELECT jsonb_agg(jsonb_build_array(akun,kredit,debit)ORDER BY akun)FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,original.jurnal_id));
  ELSE
   expected:=(SELECT jsonb_agg(jsonb_build_array(account,debit,credit)ORDER BY account)FROM(
    SELECT akun_persediaan account,sum(nilai_minor)::bigint debit,0::bigint credit FROM lajur.item_leg_penerimaan68
     WHERE(perusahaan_id,dokumen_id)=(t,h.id)GROUP BY akun_persediaan HAVING sum(nilai_minor)>0
    UNION ALL SELECT v.akun_grni,0::bigint,h.total_minor)x);
  END IF;
  actual:=(SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit)ORDER BY akun)FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,h.id));
  IF actual IS DISTINCT FROM expected THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rincian jurnal tidak sama dengan sumber Penerimaan';END IF;
 END IF;
 IF EXISTS(SELECT FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t)THEN
  IF NOT EXISTS(SELECT FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,id,modul,dokumen_id,leg,tanggal)=
   (t,lajur._id_biaya29(h.id,h.jenis),'penerimaan',h.id,h.jenis,h.tanggal))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber biaya Penerimaan tidak lengkap';END IF;
  PERFORM lajur._kontrol_biaya29(t);
 END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_leg_penerimaan68()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER bukti_leg_penerimaan68 AFTER INSERT ON lajur.leg_penerimaan_barang68 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_leg_penerimaan68();
CREATE CONSTRAINT TRIGGER bukti_item_leg_penerimaan68 AFTER INSERT ON lajur.item_leg_penerimaan68 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_leg_penerimaan68();

DO $po_proof68$DECLARE src text;def text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.jaga_dokumen_pembelian65()');
 anchor:=$a$ purpose:=lajur._tujuan_dokumen_pengadaan67(t,NEW.dokumen_id);$a$;
 replacement:=$r$ IF EXISTS(SELECT FROM lajur.penerimaan_barang68 h WHERE(h.perusahaan_id,h.pesanan_id)=(t,NEW.dokumen_id)AND h.revisi_pesanan<NEW.revisi)THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Versi Pesanan melampaui sumber Penerimaan yang tetap';END IF;
$r$||anchor;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'PO proof source67 anchor differs';END IF;
 EXECUTE replace(def,anchor,replacement);
END $po_proof68$;

-- Public entry points only. Internal helpers remain private.
GRANT EXECUTE ON FUNCTION lajur.pratinjau_penerimaan_barang68(jsonb),lajur.simpan_penerimaan_barang68(jsonb)TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur._baca_pesanan_penerimaan68(t uuid,po uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE source lajur.versi_dokumen_pembelian65%ROWTYPE;number text;rows jsonb;summary jsonb;can_receive boolean;reason text;
BEGIN
 SELECT d.nomor INTO number FROM lajur.dokumen_pembelian65 d WHERE(d.perusahaan_id,d.id,d.jenis)=(t,po,'pesanan');
 SELECT * INTO source FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,po)ORDER BY revisi DESC LIMIT 1;
 IF number IS NULL OR source.id IS NULL OR source.snapshot->>'tujuan'IS DISTINCT FROM'stok'THEN RAISE NO_DATA_FOUND;END IF;
 WITH latest AS(SELECT DISTINCT ON(v.dokumen_id)v.* FROM lajur.versi_penerimaan_barang68 v
  JOIN lajur.penerimaan_barang68 h ON(h.perusahaan_id,h.id)=(v.perusahaan_id,v.dokumen_id)
  WHERE h.perusahaan_id=t AND h.pesanan_id=po ORDER BY v.dokumen_id,v.revisi DESC),
 quantities AS(SELECT i.baris_pesanan,sum(i.jumlah)received,coalesce(sum(i.jumlah)FILTER(WHERE v.status='diakui'),0)recognized
  FROM latest v JOIN lajur.item_penerimaan_barang68 i ON(i.perusahaan_id,i.dokumen_id,i.revisi)=(v.perusahaan_id,v.dokumen_id,v.revisi)
  WHERE v.status<>'dihapus'GROUP BY i.baris_pesanan)
 SELECT jsonb_agg(jsonb_build_object('id',x.r->'isian'->>'id','product_id',x.r->'isian'->>'produk','label',x.r->'isian'->>'nama',
  'source_unit',x.r->'isian'->>'satuan','base_unit',x.r->'produk_referensi'->>'dasar','ratio_source',x.r->'produk_referensi'->>'rasio_satuan',
  'ratio_base',x.r->'produk_referensi'->>'rasio_dasar','ordered',x.r->'isian'->>'jumlah','received',trim_scale(coalesce(q.received,0))::text,
  'recognized',trim_scale(coalesce(q.recognized,0))::text,'remaining',trim_scale((x.r->'isian'->>'jumlah')::numeric-coalesce(q.received,0))::text)ORDER BY x.n)
 INTO rows FROM jsonb_array_elements(source.snapshot->'item')WITH ORDINALITY x(r,n)
 LEFT JOIN quantities q ON q.baris_pesanan=(x.r->'isian'->>'id')::uuid;
 can_receive:=source.status='disetujui'AND EXISTS(SELECT FROM jsonb_array_elements(rows)r WHERE(r->>'remaining')::numeric>0);
 reason:=CASE WHEN source.status<>'disetujui'THEN'Pesanan tidak aktif untuk penerimaan.'WHEN NOT can_receive THEN'Seluruh jumlah Pesanan sudah diterima.'END;
 summary:=jsonb_build_object('id',po,'revision',source.revisi,'number',number,'date',source.tanggal,
  'supplier',jsonb_build_object('value',source.pemasok_id,'label',source.snapshot->'pemasok'->>'nama'),
  'status',source.status,'can_receive',can_receive,'hold_reason',reason);
 RETURN jsonb_build_object('summary',summary,'items',rows);
END $$;
REVOKE ALL ON FUNCTION lajur._baca_pesanan_penerimaan68(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._ringkasan_penerimaan68(t uuid,doc uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE result jsonb;
BEGIN
 SELECT jsonb_build_object('id',h.id,'event_id',v.id,'revision',v.revisi,'number',h.nomor,'order_id',h.pesanan_id,'order_number',po.nomor,
  'supplier',jsonb_build_object('value',src.pemasok_id,'label',src.snapshot->'pemasok'->>'nama'),
  'warehouse',jsonb_build_object('value',v.gudang_id,'label',v.snapshot->'warehouse'->>'nama'),
  'received_on',v.tanggal_fisik,'control_on',v.tanggal_kendali,'status',CASE v.status WHEN 'fisik' THEN 'physical_only' WHEN 'diakui' THEN 'recognized' WHEN 'dihapus' THEN 'deleted' END,'total_minor',v.total_minor::text)
 INTO result FROM lajur.penerimaan_barang68 h
 JOIN LATERAL(SELECT * FROM lajur.versi_penerimaan_barang68 z WHERE(z.perusahaan_id,z.dokumen_id)=(h.perusahaan_id,h.id)ORDER BY revisi DESC LIMIT 1)v ON true
 JOIN lajur.dokumen_pembelian65 po ON(po.perusahaan_id,po.id)=(h.perusahaan_id,h.pesanan_id)
 JOIN lajur.versi_dokumen_pembelian65 src ON(src.perusahaan_id,src.dokumen_id,src.revisi,src.id)=(h.perusahaan_id,h.pesanan_id,h.revisi_pesanan,h.versi_pesanan)
 WHERE(h.perusahaan_id,h.id)=(t,doc);
 IF result IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 RETURN result;
END $$;
REVOKE ALL ON FUNCTION lajur._ringkasan_penerimaan68(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._riwayat_penerimaan68(t uuid,doc uuid,p_page integer,p_size integer)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE records jsonb;total_count bigint;
BEGIN
 PERFORM lajur._ringkasan_penerimaan68(t,doc);
 SELECT count(*)INTO total_count FROM lajur.versi_penerimaan_barang68 WHERE(perusahaan_id,dokumen_id)=(t,doc);
 SELECT coalesce(jsonb_agg(jsonb_build_object('event_id',v.id,'revision',v.revisi,'action',v.aksi,'actor_id',v.pengguna_id,'actor_label',u.email,
  'recorded_at',to_char(v.waktu AT TIME ZONE'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),'reason',v.alasan,
  'journal_ids',(SELECT coalesce(jsonb_agg(l.jurnal_id ORDER BY l.ordinal)FILTER(WHERE l.jurnal_id IS NOT NULL),'[]')FROM lajur.leg_penerimaan_barang68 l WHERE(l.perusahaan_id,l.versi_id)=(t,v.id)),
  'stock_document_ids',(SELECT coalesce(jsonb_agg(l.id ORDER BY l.ordinal),'[]')FROM lajur.leg_penerimaan_barang68 l WHERE(l.perusahaan_id,l.versi_id)=(t,v.id)))ORDER BY v.revisi DESC),'[]')
 INTO records FROM(SELECT * FROM lajur.versi_penerimaan_barang68 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT p_size OFFSET(p_page-1)*p_size)v
 JOIN lajur.pengguna u ON u.id=v.pengguna_id;
 RETURN jsonb_build_object('items',records,'pagination',jsonb_build_object('page',p_page,'per_page',p_size,'more',p_page::bigint*p_size<total_count,'total',total_count));
END $$;
REVOKE ALL ON FUNCTION lajur._riwayat_penerimaan68(uuid,uuid,integer,integer)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.baca_penerimaan_barang68(p_kind text,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;field text;page_no integer;size_no integer;query_str text;selected_str text;identifier uuid;order_filter uuid;
 records jsonb:='[]';total_count bigint;choice_kind text;selection jsonb;result jsonb;summary jsonb;history jsonb;probe jsonb;ignored jsonb;
 can_update boolean:=false;can_delete boolean:=false;can_recognize boolean:=false;hold text;
 v lajur.versi_penerimaan_barang68%ROWTYPE;root lajur.penerimaan_barang68%ROWTYPE;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_kind IS NULL OR p_kind NOT IN('orders','order','choices','receipts','receipt','history','request')
 OR jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['company_id','id','order_id','q','page','per_page','kind','selected'])
 OR p-ARRAY['company_id','id','order_id','q','page','per_page','kind','selected']::text[]<>'{}'::jsonb
 OR jsonb_typeof(p->'company_id')IS DISTINCT FROM'string'OR jsonb_typeof(p->'q')IS DISTINCT FROM'string'
 OR jsonb_typeof(p->'page')IS DISTINCT FROM'number'OR p->>'page'!~'^[1-9][0-9]{0,4}$'
 OR jsonb_typeof(p->'per_page')IS DISTINCT FROM'number'OR p->>'per_page'NOT IN('10','20','50','100')THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter Penerimaan tidak sesuai';END IF;
 IF lajur._id_penerimaan68(p->>'company_id')<>t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan tidak sesuai sesi';END IF;
 FOREACH field IN ARRAY ARRAY['id','order_id','kind','selected']LOOP
  IF p->field IS DISTINCT FROM'null'::jsonb AND jsonb_typeof(p->field)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter pilihan tidak sesuai';END IF;
 END LOOP;
 page_no:=(p->>'page')::integer;size_no:=(p->>'per_page')::integer;query_str:=lajur._teks_penerimaan68(p->>'q',160);
 IF page_no>10000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nomor halaman melebihi batas';END IF;
 IF p->'id'<>'null'::jsonb THEN identifier:=lajur._id_penerimaan68(p->>'id');END IF;
 IF p->'order_id'<>'null'::jsonb THEN order_filter:=lajur._id_penerimaan68(p->>'order_id');END IF;
 IF p_kind IN('order','receipt','history','request')AND identifier IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih identitas dokumen';END IF;
 IF p_kind='order'THEN RETURN lajur._baca_pesanan_penerimaan68(t,identifier);END IF;
 IF p_kind='request'THEN
  SELECT z.*INTO v FROM lajur.versi_penerimaan_barang68 z WHERE(z.perusahaan_id,z.permintaan_id)=(t,identifier);
  IF v.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  SELECT * INTO STRICT root FROM lajur.penerimaan_barang68 WHERE(perusahaan_id,id)=(t,v.dokumen_id);
  RETURN jsonb_build_object('receipt_id',root.id,'event_id',v.id,'revision',v.revisi,'number',root.nomor,'replayed',true);
 END IF;
 IF p_kind='history'THEN RETURN lajur._riwayat_penerimaan68(t,identifier,page_no,size_no);END IF;
 IF p_kind='receipt'THEN
  summary:=lajur._ringkasan_penerimaan68(t,identifier);
  SELECT * INTO STRICT v FROM lajur.versi_penerimaan_barang68 WHERE(perusahaan_id,id)=(t,(summary->>'event_id')::uuid);
  SELECT * INTO STRICT root FROM lajur.penerimaan_barang68 WHERE(perusahaan_id,id)=(t,identifier);
  IF v.status='dihapus'THEN hold:='Sudah dihapus. Riwayat tetap tersimpan.';
  ELSE
   probe:=jsonb_build_object('company_id',t,'request_id',gen_random_uuid(),'event_id',gen_random_uuid(),'receipt_id',root.id,
    'revision',v.revisi,'order_id',root.pesanan_id,'order_revision',root.revisi_pesanan,'action','update','reason','Pemeriksaan tindakan',
    'input',v.payload->'input','fingerprint',NULL);
   BEGIN
    ignored:=lajur._snapshot_penerimaan68(probe);can_update:=true;can_delete:=true;can_recognize:=v.status='fisik';
   EXCEPTION WHEN SQLSTATE'22023'OR SQLSTATE'P0003'THEN GET STACKED DIAGNOSTICS hold=MESSAGE_TEXT;
    WHEN SQLSTATE'23514'THEN hold:='Bukti sumber perlu diperiksa sebelum koreksi.';
   END;
  END IF;
  history:=lajur._riwayat_penerimaan68(t,identifier,1,20);
  RETURN jsonb_build_object('summary',summary,'input',v.snapshot->'input','actions',jsonb_build_object('update',can_update,'delete',can_delete,'recognize',can_recognize,'hold_reason',hold),
   'history',history->'items','history_page',history->'pagination');
 END IF;
 IF p_kind='orders'THEN
  WITH latest AS(SELECT DISTINCT ON(z.dokumen_id)z.*,d.nomor FROM lajur.versi_dokumen_pembelian65 z
   JOIN lajur.dokumen_pembelian65 d ON(d.perusahaan_id,d.id)=(z.perusahaan_id,z.dokumen_id)
   WHERE d.perusahaan_id=t AND d.jenis='pesanan'ORDER BY z.dokumen_id,z.revisi DESC)
  SELECT count(*)INTO total_count FROM latest z WHERE z.snapshot->>'tujuan'='stok'
   AND position(lower(query_str)IN lower(z.nomor||' '||coalesce(z.snapshot->'pemasok'->>'nama','')))>0;
  WITH latest AS(SELECT DISTINCT ON(z.dokumen_id)z.*,d.nomor FROM lajur.versi_dokumen_pembelian65 z
   JOIN lajur.dokumen_pembelian65 d ON(d.perusahaan_id,d.id)=(z.perusahaan_id,z.dokumen_id)
   WHERE d.perusahaan_id=t AND d.jenis='pesanan'ORDER BY z.dokumen_id,z.revisi DESC)
  SELECT coalesce(jsonb_agg(lajur._baca_pesanan_penerimaan68(t,z.dokumen_id)->'summary'ORDER BY z.tanggal DESC,z.nomor,z.dokumen_id),'[]')INTO records
  FROM(SELECT * FROM latest z WHERE z.snapshot->>'tujuan'='stok'
   AND position(lower(query_str)IN lower(z.nomor||' '||coalesce(z.snapshot->'pemasok'->>'nama','')))>0
   ORDER BY z.tanggal DESC,z.nomor,z.dokumen_id LIMIT size_no OFFSET(page_no-1)*size_no)z;
 ELSIF p_kind='receipts'THEN
  SELECT count(*)INTO total_count FROM lajur.penerimaan_barang68 h
  JOIN LATERAL(SELECT z.*FROM lajur.versi_penerimaan_barang68 z WHERE(z.perusahaan_id,z.dokumen_id)=(h.perusahaan_id,h.id)ORDER BY revisi DESC LIMIT 1)current_rows ON true
  WHERE h.perusahaan_id=t AND(order_filter IS NULL OR h.pesanan_id=order_filter)
   AND position(lower(query_str)IN lower(h.nomor||' '||coalesce(current_rows.snapshot->'supplier'->>'nama','')))>0;
  SELECT coalesce(jsonb_agg(lajur._ringkasan_penerimaan68(t,z.id)ORDER BY z.tanggal_fisik DESC,z.nomor,z.id),'[]')INTO records
  FROM(SELECT h.id,h.nomor,current_rows.tanggal_fisik FROM lajur.penerimaan_barang68 h
   JOIN LATERAL(SELECT x.*FROM lajur.versi_penerimaan_barang68 x WHERE(x.perusahaan_id,x.dokumen_id)=(h.perusahaan_id,h.id)ORDER BY revisi DESC LIMIT 1)current_rows ON true
   WHERE h.perusahaan_id=t AND(order_filter IS NULL OR h.pesanan_id=order_filter)
    AND position(lower(query_str)IN lower(h.nomor||' '||coalesce(current_rows.snapshot->'supplier'->>'nama','')))>0
   ORDER BY current_rows.tanggal_fisik DESC,h.nomor,h.id LIMIT size_no OFFSET(page_no-1)*size_no)z;
 ELSE
  choice_kind:=p->>'kind';selected_str:=p->>'selected';
  IF choice_kind NOT IN('warehouse','grni_account')OR choice_kind IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis pilihan tidak tersedia';END IF;
  IF selected_str IS NOT NULL THEN PERFORM lajur._teks_penerimaan68(selected_str,64);END IF;
  IF choice_kind='warehouse'THEN
   SELECT coalesce(jsonb_agg(jsonb_build_object('value',g.id,'label',g.kode||' · '||g.nama)ORDER BY g.kode,g.id),'[]')INTO records
   FROM(SELECT * FROM lajur.gudang WHERE perusahaan_id=t AND aktif
    AND position(lower(query_str)IN lower(kode||' '||nama))>0 ORDER BY kode,id LIMIT 21 OFFSET(page_no-1)*20)g;
   IF selected_str IS NOT NULL THEN SELECT jsonb_build_object('value',g.id,'label',g.kode||' · '||g.nama)INTO selection FROM lajur.gudang g WHERE(g.perusahaan_id,g.id)=(t,lajur._id_penerimaan68(selected_str))AND g.aktif;END IF;
  ELSE
   SELECT coalesce(jsonb_agg(jsonb_build_object('value',r.kode,'label',r.kode||' · '||r.nama)ORDER BY r.kode),'[]')INTO records
   FROM(SELECT r.*FROM lajur.rekening r WHERE r.perusahaan_id=t AND r.aktif AND r.kategori='liabilitas'AND r.saldo_normal='kredit'
    AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE(ch.perusahaan_id,ch.induk_kode)=(r.perusahaan_id,r.kode)AND ch.aktif)
    AND NOT EXISTS(SELECT FROM lajur.akun_kontrol_pemasok68 k WHERE(k.perusahaan_id,k.kode)=(r.perusahaan_id,r.kode))
    AND position(lower(query_str)IN lower(r.kode||' '||r.nama))>0 ORDER BY r.kode LIMIT 21 OFFSET(page_no-1)*20)r;
   IF selected_str IS NOT NULL THEN
    SELECT jsonb_build_object('value',r.kode,'label',r.kode||' · '||r.nama)INTO selection FROM lajur.rekening r
    WHERE(r.perusahaan_id,r.kode)=(t,selected_str)AND r.aktif AND r.kategori='liabilitas'AND r.saldo_normal='kredit'
    AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE(ch.perusahaan_id,ch.induk_kode)=(r.perusahaan_id,r.kode)AND ch.aktif)
    AND NOT EXISTS(SELECT FROM lajur.akun_kontrol_pemasok68 k WHERE(k.perusahaan_id,k.kode)=(r.perusahaan_id,r.kode));
   END IF;
  END IF;
  result:=jsonb_build_object('page',page_no,'more',jsonb_array_length(records)>20,'selected_extra',selection);
  SELECT coalesce(jsonb_agg(x.r ORDER BY x.n),'[]')INTO records FROM jsonb_array_elements(records)WITH ORDINALITY x(r,n)WHERE x.n<=20;
  IF EXISTS(SELECT FROM jsonb_array_elements(records)r WHERE r->>'value'=selected_str)THEN result:=result||jsonb_build_object('selected_extra',NULL);END IF;
  RETURN result||jsonb_build_object('items',records);
 END IF;
 RETURN jsonb_build_object('items',records,'pagination',jsonb_build_object('page',page_no,'per_page',size_no,'more',page_no::bigint*size_no<total_count,'total',total_count));
END $$;
REVOKE ALL ON FUNCTION lajur.baca_penerimaan_barang68(text,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.baca_penerimaan_barang68(text,jsonb)TO lajur_pilot_a,lajur_pilot_b;

-- The runtime registry follows the existing canonical module chain.
CREATE FUNCTION lajur.registri_penerimaan68()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0068_penerimaan_barang'AND(SELECT count(*)FROM lajur.migrasi_modul)=65
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES ('0004_kontak','615b95504c9a629af69b2881ea84756686838a58037bc33745c37c6dd7d872d4'),('0005_produk','b8b2dec1afcf7e064dfd929aef3dbde0956c1a4c641ddb2826ba1e7d61092448'),('0006_pajak','42f9ad176542865b3cd1f3afc2adb9a8c8e79ced7d6bb1a268528aba5395a4b4'),('0007_biaya_terutang','501d9168382eddd31ba1c37ab73b3417c733252d7f6a848095baa4d4686452ed'),('0008_draf_dokumen_biaya','9c28d05181536fd05f88702153e6397705211367a144bf30d3494ff79dc6fd65'),('0009_posting_dokumen_biaya','5a477fbc72bbac3e5a1822e49720b926c6c60fdb410828445bdd96601fa983fb'),('0010_pelunasan_item_biaya','e2b901d31bd51f8d98855b1fb71ec2f353301c4f580d13e77eeace95c98228b5'),('0011_koreksi_pembayaran_item','74367f96d224104867abbfdd36f1036424db0be14492a179e569a923b9865aaa'),('0012_faktur_jasa','b240860c1ce5016142cff62d05fd7cad15468d26a41f293b4c03cbe4774e5f59'),('0013_ppn_faktur_jasa','e6518ce7d97cddfe91987eee3cd6604db3309cd7589704034350e4d54702c74f'),('0014_koreksi_dokumen_biaya','14626396dc5c847e8a52e8c5e0ef9eeb804220ca629802ef83446ed41070e797'),('0015_koreksi_biaya_campuran','83e39e9c7c9dca37942429215740dcde98d9c04d38a05f46a5ba54fae741885e'),('0016_koreksi_biaya_parsial','627f9d3f1f08b1166cc142de689b832a63acbe4fd757208585af0bff475791c8'),('0017_koreksi_biaya_langsung','b698ff14e7d3aed183894637ee6e40d3b5d69efd3c53c3c1ef358711189da319'),('0018_hapus_biaya','0ea44d0a67ac99ac16095aad9a13e7ce0749dc2564ab9042b33e77fa3ce3e69f'),('0019_koreksi_penerimaan_jasa','eb04f2c85a21970f38e31c1c88feda3efd14082e8ffbf5c72c293708b31f6b40'),('0020_koreksi_faktur_jasa','5b05ba89c8d4e07073c625ee2dab0989748e42087e647399fe3a7d5af4b9f4cb'),('0021_hapus_faktur_jasa','f6e968123c09e6b4fc119a5041c0c1e746c90f64c50d8ef929c9ae4885f22229'),('0022_gudang_profil_persediaan','6c178d6499bc50892b8af60d29aefa910b419109206fcf024f1aab86734686e1'),('0023_saldo_awal_stok','5354fc67feb81ef76d58fb59a7581944d15cf307e21c39bb6ddbefb3fa6e31e6'),('0024_transfer_stok','ac77a90563e7596f267d6edefb185a24b9fa5a737b0da2499f8d4da4885a9ad7'),('0025_transfer_sebagian','c8277d922fb9a6e5bb27253e8c5282fbae516ffd16333aeb7194129b78e6b5fd'),('0026_pembelian_barang','9514af351354e8976effd9a8e2acc8960605ed81f4f8c07a62b6fd39f7bd6ed9'),('0027_pembayaran_pembelian','7532e091a8d9d538182e9a7dec02134aa461b39b62885a465d10bc8403cc2988'),('0028_produk_manufaktur','d0a480e95c81e7d1ee626c985dcfdff5f231b4f0344ff891b0e105a9ae978b29'),('0029_konversi_produk','7c6315cc52932230a8108d9493815c2814be37104cb7bae31bf84fb3474f0abb'),('0030_konversi_hasil_samping','d4af212b038bcd945fb0d585c8bf6b6e6631ecd88be0b24670df3cf66dd24751'),('0031_faktur_barang','ea565b209c12e652eb56c111bd6dd596c24d10acc1d26580d71f2ef1e01fdb08'),('0032_indeks_buku_besar','5ac80c472aa45c2f45f82c892e464bf174401a1893efac629216f56a030be9da'),('0033_koreksi_konversi','622d659b732a6e038ef306c7f593a989034defc5153a5d029bdb6cb1df13484e'),('0034_formula_opsional','6b145f166530ec1fb8b9877d5ef2d17afd7fc38edbe4f5974e5f4f635f5c9f76'),('0035_jurnal_manual','710f251e1fccace5c86eb57ec94f16fb2d32ba7ec8f5b241e0a48daf668b386c'),('0036_jurnal_berulang','c61e2f590da8e3887770a3d71cccf36ca855a89356840f41be21c87b3e5a2bc1'),('0037_nomor_jurnal','dda5ef5faee46859273f2087de08f9586a282149c09be9ed59f55f38b6d3e648'),('0038_biaya_dimuka','8aaa0e5b6f2724f175bb134cc37732f7cbbdd8a79fb9373fdbb6d927991a3593'),('0039_koreksi_biaya_dimuka','92ff72d000f73de60dfa0a592943c6daf217222ad62727b1c06552b4e643965f'),('0040_penanggung_biaya_dimuka','937934d4a6e8df49960cd79b5346e1d3c94d46d5df54ce8e616a52cd65ba7406'),('0041_otomasi_perusahaan','640a701b541a590b2a621027879dec1648b6515c28e4cdaffad56ef233ee7a91'),('0042_berulang_perusahaan','fbfb04cdfc055da3702ecb5172d1fd16a0ce7f18dceeaa5513ccd251924e5b08'),('0043_penawaran','f811ca26743cc793922675a5f8c9dd0ca3ddaa4f1a1d6c6c28a8fb88a08157a0'),('0044_pemesanan','985bd23bed1010a6c264f6312ee111d464a4c982dd0b0d9ae96db9226e1fd70f'),('0045_dp_pemesanan','ea7d72053c3628f9bbac3efa5f6005543747c7c2aab3cc6b65a0422213e8a7da'),('0046_pengiriman','153dd4c07dbb75e576adab07df1e797c527170b8e41cafea9bfdd30162ed74d7'),('0047_penjualan_fondasi','7d03dc005715b0ced60d312ae65c332262db173ff907d864667e85b5c25a0b64'),('0048_tagihan_barang','f1b05082c32dfa52b72a48a5b9529ec2839b1e5ba97e1c9e80a9049217198e48'),('0049_penyelesaian_penjualan','c9dc7eca03a8b6fdb09ab58d75c2e6e260280647d68dcf42eda2b3f466f5754a'),('0050_koreksi_retur_penjualan','679275e2861510fccb99455195c13803a5c8d96a195bc15f86d09b91a9e363e5'),('0051_penjualan_kontrak','f223ff17963a3d807e3cd4bb785de04f0ebf3e8985e34c493409b50ab544be9c'),('0052_penjualan_proof','ba0bc8630d5341a211b01de26253c4831b7e4697c1e45ce9dfdee26ef2da287e'),('0053_penjualan_baca','6e2485334adde95908174dcd0f5f1fceffd1dca4f19137ee87b6837f55b43a8b'),('0054_pengiriman_pajak','f7e9cb975e350b398794038f8c859d3f06a069184b4039b153ab8d9b346394e7'),('0055_penjualan_keuangan_proof','71dd82b70f8537f3abcf7811d00e5605f26ddbdd726a13e0b17aa957484fe8d6'),('0056_penjualan_entrypoint','2c9fcf03e6772fd5eacbc789a7a12889af7931f3e245d84ad0b3435f10edc179'),('0057_biaya_lunas','99262d201def69e4ea532a8e239f344685720f5736520cc9ebe8b5dd31856916'),('0058_biaya_berulang','f278695defeda4bc1709715d104321b901d3baad37381e7090dd340f0ca927fc'),('0059_biaya_berulang_ppn','b79f82daf246f90f5a7c981d2947f3632b0c323781da0861f57e8526a487d9af'),('0060_ppn_pembelian','1420b1c54064729cd54fc8878f8e57020ecf833d87664816db60f84704a3e1fb'),('0061_rekonsiliasi_bank_manual','bae445211c261105015615ede952592bbf7348a3522bb4080f3aef661fbe3a53'),('0062_aset_tetap','0b518db1cb23dbb0c3914c212b1d2cacf7f7c9854b388d44d408863140f767a0'),('0063_otomasi_aset','ff89734cd36af0c3c6198e923aa8d46c9412b6ad3348bcb4779fd65a0210aee6'),('0064_dependensi_pengakuan_aset','64e298c5e9221dc8a862d9dbe93df42cf9938b48c1ec1cea0125a17864e8c874'),('0065_pembelian_aset_berunit','aeba7ec71962376dd95b37dd13c68182683491e860e54f498ad2a87d77988a01'),('0066_ppn_pembelian_aset','80a64a5e09d6597234c2088cc6670d51caf06e67cb75cdfe37f4d4aeef36ebba'),('0067_pengadaan_barang_komersial','7cd342ac6a1b841d76ab4f4663e04669e3c94696ca168d943ce047929455e103')),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0068_penerimaan_barang')
 SELECT FROM expected e FULL JOIN observed o USING(versi)WHERE e.sha256 IS DISTINCT FROM o.sha256)
$$;
REVOKE ALL ON FUNCTION lajur.registri_penerimaan68()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_penerimaan68()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur.registri_pengadaan67()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT '7cd342ac6a1b841d76ab4f4663e04669e3c94696ca168d943ce047929455e103'::text WHERE lajur.registri_penerimaan68()IS NOT NULL
$$;
