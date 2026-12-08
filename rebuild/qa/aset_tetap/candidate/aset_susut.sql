-- Fresh disposable candidate only. Metadata plan/audit, NO depreciation entries/GL.
CREATE TABLE lajur.rencana_susut_aset_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,id uuid NOT NULL,pengakuan_id uuid NOT NULL,
 perolehan_id uuid NOT NULL,basis bigint NOT NULL CHECK(basis>0),tanggal_pengakuan date NOT NULL,
 tanggal_siap date NOT NULL,tanggal_mulai date NOT NULL,konfigurasi jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,aset_id),UNIQUE(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pengakuan_id)REFERENCES lajur.event_nonstok_kandidat(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,perolehan_id)REFERENCES lajur.perolehan_nonstok_kandidat(perusahaan_id,id)
);
CREATE TABLE lajur.audit_rencana_susut_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,id uuid NOT NULL,permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),aksi text NOT NULL CHECK(aksi IN('mulai','hentikan')),
 payload jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,aset_id,aksi),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.rencana_susut_aset_kandidat(perusahaan_id,aset_id)
);
DO $$DECLARE n text;BEGIN FOREACH n IN ARRAY ARRAY['rencana_susut_aset_kandidat','audit_rencana_susut_kandidat']LOOP
 EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
 EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
 EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
 EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
 EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC',n);
END LOOP;END $$;

CREATE FUNCTION lajur.simpan_rencana_susut_kandidat(p_asset uuid,p_event uuid,p_key uuid,p_action text,p_data jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;receipt lajur.audit_rencana_susut_kandidat%ROWTYPE;
 asset lajur.aset_register%ROWTYPE;source lajur.event_nonstok_kandidat%ROWTYPE;
 plan lajur.rencana_susut_aset_kandidat%ROWTYPE;allowed text[];k text;start_day date;effective date;life int;residual bigint;blocked boolean;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_asset IS NULL OR p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_action IS NULL OR p_action NOT IN('mulai','hentikan')OR p_data IS NULL OR jsonb_typeof(p_data)<>'object'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas rencana tidak sah';END IF;
 payload:=jsonb_build_object('aset',p_asset,'aksi',p_action,'data',p_data);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'penyusutan',payload,p_event);
 SELECT * INTO receipt FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.id,receipt.pengguna_id,receipt.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request rencana berbeda';END IF;
  RETURN receipt.id;
 END IF;
 allowed:=CASE WHEN p_action='mulai'THEN ARRAY['pengakuan_id','mulai','metode','umur_bulan','residu','prorata','kebijakan','alasan']ELSE ARRAY['efektif','kejadian','referensi','alasan','prorata']END;
 IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field rencana berbeda';END IF;
 FOREACH k IN ARRAY allowed LOOP
  IF jsonb_typeof(p_data->k)<>'string'OR length(p_data->>k)>240 OR(p_data->>k)~'[[:cntrl:]]'OR(p_data->>k)~U&'[\007F-\009F]'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian rencana wajib teks sah';END IF;
 END LOOP;
 IF length(btrim(p_data->>'alasan'))=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alasan wajib';END IF;
 -- Discover source, then take the same acquisition lock as recognition/reversal.
 IF p_action='mulai'THEN
  SELECT * INTO STRICT source FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,(p_data->>'pengakuan_id')::uuid);
 ELSE
  SELECT * INTO STRICT plan FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
  SELECT * INTO STRICT source FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,plan.pengakuan_id);
 END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||source.perolehan_id::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id,aset_id)=(t,source.perolehan_id,p_asset)FOR UPDATE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 SELECT * INTO STRICT asset FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;
 IF asset.mode<>'dengan'OR asset.tanggal_siap IS NULL OR source.jenis<>'akui'OR source.penerimaan_id IS NULL OR source.penerimaan_audit_id IS NULL
 OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,asal_id)=(t,source.id))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perlu pilihan Dengan, siap faktual dan pengakuan aktif berjejak';END IF;
 IF p_action='mulai'THEN
  IF EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Mulai sudah ditetapkan; koreksi memerlukan jalur audit baru';END IF;
  IF p_data->>'mulai'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p_data->>'umur_bulan'!~'^[0-9]{1,4}$'OR p_data->>'residu'!~'^[0-9]{1,15}$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal, umur dan residu eksplisit wajib';END IF;
  start_day:=(p_data->>'mulai')::date;life:=(p_data->>'umur_bulan')::int;residual:=(p_data->>'residu')::bigint;
  IF p_data->>'metode'<>'garis_lurus'OR p_data->>'prorata'<>'bulan_penuh'OR p_data->>'kebijakan'<>'fixture_buku_eksplisit'
  OR life NOT BETWEEN 1 AND 1200 OR residual<0 OR residual>=source.jumlah OR NOT isfinite(start_day)OR extract(day FROM start_day)<>1
  OR start_day<source.tanggal OR start_day<asset.tanggal_siap OR extract(year FROM start_day+make_interval(months=>life))>9999 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kombinasi fixture atau tanggal belum didukung; tanpa default HMU';END IF;
  IF(SELECT count(*)=1 AND bool_and(terbuka)FROM lajur.periode WHERE perusahaan_id=t AND awal<=start_day AND akhir>=start_day)IS NOT TRUE THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode mulai tertutup atau belum dibuat; jangan geser tanggal';END IF;
  INSERT INTO lajur.rencana_susut_aset_kandidat VALUES(t,p_asset,p_event,source.id,source.perolehan_id,source.jumlah,source.tanggal,asset.tanggal_siap,start_day,p_data);
 ELSE
  IF EXISTS(SELECT FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,aset_id,aksi)=(t,p_asset,'hentikan'))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penghentian permanen sudah ada; tidak ada lanjut/jeda';END IF;
  IF p_data->>'efektif'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal efektif eksplisit wajib';END IF;
  effective:=(p_data->>'efektif')::date;life:=(plan.konfigurasi->>'umur_bulan')::int;
  IF NOT isfinite(effective)OR effective>current_date OR effective<=plan.tanggal_mulai OR extract(day FROM effective)<>1 OR p_data->>'prorata'<>'batas_bulan'
  OR p_data->>'kejadian'<>'pelepasan_terverifikasi_fixture'OR length(btrim(p_data->>'referensi'))=0 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kejadian penghentian fixture tidak sah; perlu review Finance';END IF;
  IF to_regclass('lajur.entry_susut_kandidat')IS NOT NULL THEN
   EXECUTE 'SELECT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE perusahaan_id=$1 AND aset_id=$2 AND periode>=$3)'INTO blocked USING t,p_asset,effective;
   IF blocked THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penghentian melintasi entry; perlu koreksi berotorisasi, jurnal asli tetap';END IF;
  END IF;
  IF(SELECT count(*)=1 AND bool_and(terbuka)FROM lajur.periode WHERE perusahaan_id=t AND awal<=effective AND akhir>=effective)IS NOT TRUE THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode penghentian tertutup; jangan backdate';END IF;
 END IF;
 INSERT INTO lajur.audit_rencana_susut_kandidat VALUES(t,p_asset,p_event,p_key,a,p_action,payload,current_timestamp);
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_rencana_susut_kandidat(uuid,uuid,uuid,text,jsonb)FROM PUBLIC;
