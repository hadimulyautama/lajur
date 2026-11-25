-- Koreksi hanya tagihan seluruhnya terutang tanpa riwayat pembayaran.
-- Source GL immutable; reversal, replacement and receipt commit together.
CREATE TABLE lajur.koreksi_dokumen_biaya (
    perusahaan_id uuid NOT NULL, id uuid NOT NULL,
    akar_id uuid NOT NULL, asal_id uuid NOT NULL, pengganti_id uuid NOT NULL,
    jurnal_pembalik uuid NOT NULL, revisi_asal integer NOT NULL CHECK(revisi_asal>0),
    versi integer NOT NULL CHECK(versi>=2), tanggal date NOT NULL,
    pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id), permintaan_id uuid NOT NULL,
    alasan text NOT NULL CHECK(char_length(alasan) BETWEEN 6 AND 240 AND alasan=btrim(alasan) AND alasan !~ '[[:cntrl:]]'),
    payload jsonb NOT NULL, waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY(perusahaan_id,id), UNIQUE(perusahaan_id,asal_id), UNIQUE(perusahaan_id,pengganti_id),
    UNIQUE(perusahaan_id,jurnal_pembalik), UNIQUE(perusahaan_id,permintaan_id), UNIQUE(perusahaan_id,akar_id,versi),
    CHECK(asal_id<>pengganti_id AND akar_id<>pengganti_id),
    FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.posting_dokumen_biaya(perusahaan_id,id),
    FOREIGN KEY(perusahaan_id,asal_id) REFERENCES lajur.posting_dokumen_biaya(perusahaan_id,id),
    FOREIGN KEY(perusahaan_id,pengganti_id) REFERENCES lajur.posting_dokumen_biaya(perusahaan_id,id),
    FOREIGN KEY(jurnal_pembalik,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id)
);
CREATE TABLE lajur.reservasi_koreksi_dokumen_biaya (
    perusahaan_id uuid NOT NULL, permintaan_id uuid NOT NULL, koreksi_id uuid NOT NULL,
    tahap text NOT NULL CHECK(tahap IN ('parent','save','post','reverse')),
    PRIMARY KEY(perusahaan_id,permintaan_id), UNIQUE(perusahaan_id,koreksi_id,tahap),
    FOREIGN KEY(perusahaan_id,koreksi_id) REFERENCES lajur.koreksi_dokumen_biaya(perusahaan_id,id)
);
ALTER TABLE lajur.koreksi_dokumen_biaya ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.koreksi_dokumen_biaya FORCE ROW LEVEL SECURITY;
ALTER TABLE lajur.reservasi_koreksi_dokumen_biaya ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.reservasi_koreksi_dokumen_biaya FORCE ROW LEVEL SECURITY;
CREATE POLICY koreksi_dokumen_scope ON lajur.koreksi_dokumen_biaya
    USING(perusahaan_id=(SELECT k.perusahaan_id FROM lajur.konteks() k))
    WITH CHECK((pengguna_id,perusahaan_id) IN (SELECT * FROM lajur.konteks()));
CREATE POLICY reservasi_koreksi_dokumen_scope ON lajur.reservasi_koreksi_dokumen_biaya
    USING(perusahaan_id=(SELECT k.perusahaan_id FROM lajur.konteks() k));
CREATE TRIGGER koreksi_dokumen_biaya_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.koreksi_dokumen_biaya
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE TRIGGER reservasi_koreksi_dokumen_biaya_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.reservasi_koreksi_dokumen_biaya
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();

-- Expose only the caller's document eligibility, never direct access to all periods.
CREATE FUNCTION lajur.periode_dokumen_biaya_terbuka(p_id uuid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT (SELECT count(*)=1 AND bool_and(x.terbuka) FROM lajur.periode x
        WHERE x.perusahaan_id=d.perusahaan_id AND d.tanggal BETWEEN x.awal AND x.akhir)
    FROM lajur.draf_dokumen_biaya d JOIN lajur.konteks() k ON k.perusahaan_id=d.perusahaan_id
    WHERE d.id=p_id
$$;

-- A deterministic identifier, not a secret or an authorization credential.
CREATE FUNCTION lajur.kunci_turunan_koreksi_biaya(p_kunci uuid,p_tahap text) RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
    SELECT CASE WHEN p_kunci IS NOT NULL AND p_tahap IN ('save','post','reverse') THEN
       substr(encode(sha256(convert_to('lajur/biaya/koreksi/v1/'||p_tahap||'/'||p_kunci::text,'UTF8')),'hex'),1,32)::uuid END
$$;
CREATE FUNCTION lajur.hasil_koreksi_dokumen_biaya(p_tenant uuid,p_id uuid) RETURNS jsonb
LANGUAGE sql SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('id',k.id,'akar',k.akar_id,'pengganti',k.pengganti_id,
        'pembalik',k.jurnal_pembalik,'jurnal',p.jurnal_id,'versi',k.versi)
    FROM lajur.koreksi_dokumen_biaya k JOIN lajur.posting_dokumen_biaya p
      ON (p.perusahaan_id,p.id)=(k.perusahaan_id,k.pengganti_id)
    WHERE (k.perusahaan_id,k.id)=(p_tenant,p_id)
$$;

CREATE FUNCTION lajur.ubah_dokumen_biaya(p_asal uuid,p_revisi integer,p_kunci uuid,
    p_referensi text,p_item jsonb,p_alasan text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE aktor uuid; tenant uuid; keys uuid[]; h integer; isi jsonb;
    e lajur.koreksi_dokumen_biaya%ROWTYPE; prev lajur.koreksi_dokumen_biaya%ROWTYPE;
    d lajur.draf_dokumen_biaya%ROWTYPE; p lajur.posting_dokumen_biaya%ROWTYPE;
    akar uuid; nomor_akar text; versi_baru integer; target uuid; event_id uuid; balik_draf uuid;
    balik uuid; pengganti_jurnal uuid; revisi_baru integer; baris jsonb;
BEGIN
    IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off' THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi memerlukan transaksi READ COMMITTED yang dapat menulis';
    END IF;
    IF p_asal IS NULL OR p_kunci IS NULL OR p_revisi IS NULL OR p_revisi<1 THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas dan revisi koreksi tidak valid';
    END IF;
    p_alasan:=btrim(p_alasan); p_referensi:=btrim(p_referensi);
    IF p_alasan IS NULL OR char_length(p_alasan) NOT BETWEEN 6 AND 240 OR p_alasan~'[[:cntrl:]]'
       OR p_referensi IS NULL OR char_length(p_referensi)>160 OR p_referensi~'[[:cntrl:]]' THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi alasan koreksi dan referensi yang sah';
    END IF;
    PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
    SELECT k.pengguna_id,k.perusahaan_id INTO STRICT aktor,tenant FROM lajur.konteks() k;
    keys:=ARRAY[p_kunci,lajur.kunci_turunan_koreksi_biaya(p_kunci,'save'),
                        lajur.kunci_turunan_koreksi_biaya(p_kunci,'post'),
                        lajur.kunci_turunan_koreksi_biaya(p_kunci,'reverse')];
    IF (SELECT count(DISTINCT x) FROM unnest(keys) x)<>4 THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci fase koreksi tidak berbeda';
    END IF;
    FOR h IN SELECT DISTINCT hashtext(tenant::text||'/'||x::text) AS n FROM unnest(keys) x ORDER BY n LOOP
        PERFORM pg_advisory_xact_lock(7146071,h);
    END LOOP;
    isi:=jsonb_build_object('revisi',p_revisi,'referensi',p_referensi,'item',p_item,'alasan',p_alasan);
    SELECT * INTO e FROM lajur.koreksi_dokumen_biaya k WHERE (k.perusahaan_id,k.permintaan_id)=(tenant,p_kunci);
    IF FOUND THEN
        IF (e.asal_id,e.pengguna_id,e.payload) IS DISTINCT FROM (p_asal,aktor,isi) THEN
            RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci koreksi sudah digunakan untuk tindakan lain';
        END IF;
        RETURN lajur.hasil_koreksi_dokumen_biaya(tenant,e.id);
    END IF;
    IF EXISTS(SELECT FROM lajur.reservasi_koreksi_dokumen_biaya x WHERE x.perusahaan_id=tenant AND x.permintaan_id=ANY(keys))
       OR EXISTS(SELECT FROM lajur.audit_draf_dokumen_biaya x WHERE x.perusahaan_id=tenant AND x.permintaan_id=ANY(keys))
       OR EXISTS(SELECT FROM lajur.posting_dokumen_biaya x WHERE x.perusahaan_id=tenant AND x.permintaan_id=ANY(keys))
       OR EXISTS(SELECT FROM lajur.pembayaran_item_biaya x WHERE x.perusahaan_id=tenant AND x.permintaan_id=ANY(keys))
       OR EXISTS(SELECT FROM lajur.koreksi_pembayaran_item x WHERE x.perusahaan_id=tenant AND x.permintaan_id=ANY(keys))
       OR EXISTS(SELECT FROM lajur.jurnal x WHERE x.perusahaan_id=tenant AND x.permintaan_id=ANY(keys)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci fase koreksi sudah digunakan';
    END IF;
    -- ALL request keys are held before any document lock, including nested writers.
    PERFORM 1 FROM lajur.kunci_biaya_terutang(p_asal,p_kunci);
    SELECT * INTO d FROM lajur.draf_dokumen_biaya x WHERE (x.perusahaan_id,x.id)=(tenant,p_asal) FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen tidak tersedia'; END IF;
    SELECT * INTO p FROM lajur.posting_dokumen_biaya x WHERE (x.perusahaan_id,x.id)=(tenant,p_asal);
    IF NOT FOUND OR d.revisi<>p_revisi OR p.revisi<>p_revisi
       OR EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya x WHERE (x.perusahaan_id,x.asal_id)=(tenant,p_asal)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi asal sudah berubah atau telah digantikan';
    END IF;
    IF NOT EXISTS(SELECT FROM lajur.item_dokumen_biaya x WHERE (x.perusahaan_id,x.dokumen_id)=(tenant,p_asal))
       OR EXISTS(SELECT FROM lajur.item_dokumen_biaya x WHERE (x.perusahaan_id,x.dokumen_id)=(tenant,p_asal) AND x.mode_bayar<>'terutang')
       OR EXISTS(SELECT FROM lajur.pembayaran_item_biaya x WHERE (x.perusahaan_id,x.dokumen_id)=(tenant,p_asal)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ubah hanya untuk seluruh item terutang tanpa riwayat pembayaran';
    END IF;
    IF jsonb_typeof(p_item) IS DISTINCT FROM 'array' THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Format item pengganti tidak valid';
    END IF;
    IF jsonb_array_length(p_item) NOT BETWEEN 1 AND 40 OR EXISTS(
        SELECT FROM jsonb_array_elements(p_item) x
        WHERE x->>'mode_bayar' IS DISTINCT FROM 'terutang' OR x->>'akun_kas' IS DISTINCT FROM '') THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Seluruh item pengganti harus tetap terutang';
    END IF;
    IF (SELECT count(*)=1 AND bool_and(x.terbuka) FROM lajur.periode x
        WHERE x.perusahaan_id=tenant AND d.tanggal BETWEEN x.awal AND x.akhir) IS DISTINCT FROM true THEN
        RAISE EXCEPTION USING ERRCODE='P0001',MESSAGE='Periode tanggal asal tidak terbuka';
    END IF;
    SELECT * INTO prev FROM lajur.koreksi_dokumen_biaya x WHERE (x.perusahaan_id,x.pengganti_id)=(tenant,p_asal);
    IF FOUND THEN akar:=prev.akar_id; versi_baru:=prev.versi+1;
    ELSE akar:=p_asal; versi_baru:=2; END IF;
    SELECT x.nomor INTO STRICT nomor_akar FROM lajur.draf_dokumen_biaya x WHERE (x.perusahaan_id,x.id)=(tenant,akar);
    target:=gen_random_uuid(); event_id:=gen_random_uuid(); balik_draf:=gen_random_uuid();
    IF EXISTS(SELECT FROM lajur.draf_dokumen_biaya x WHERE (x.perusahaan_id,x.id)=(tenant,target)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas pengganti tidak baru';
    END IF;
    SELECT jsonb_agg(jsonb_build_object('akun',b.akun,'debit',b.kredit,'kredit',b.debit) ORDER BY b.urutan)
      INTO baris FROM lajur.baris_jurnal b WHERE (b.perusahaan_id,b.jurnal_id)=(tenant,p.jurnal_id);
    INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
      VALUES(balik_draf,tenant,aktor,'Koreksi Biaya · '||nomor_akar||' · balik '||d.nomor,baris);
    balik:=lajur.posting_draf(balik_draf,1,d.tanggal,keys[4]);
    revisi_baru:=lajur.simpan_draf_dokumen_biaya(target,0,keys[2],'',d.tanggal,p_referensi,p_item);
    pengganti_jurnal:=lajur.posting_multibaris_biaya(target,revisi_baru,keys[3]);
    INSERT INTO lajur.koreksi_dokumen_biaya(perusahaan_id,id,akar_id,asal_id,pengganti_id,jurnal_pembalik,
        revisi_asal,versi,tanggal,pengguna_id,permintaan_id,alasan,payload)
      VALUES(tenant,event_id,akar,p_asal,target,balik,p_revisi,versi_baru,d.tanggal,aktor,p_kunci,p_alasan,isi);
    INSERT INTO lajur.reservasi_koreksi_dokumen_biaya(perusahaan_id,permintaan_id,koreksi_id,tahap)
      VALUES(tenant,keys[1],event_id,'parent'),(tenant,keys[2],event_id,'save'),
            (tenant,keys[3],event_id,'post'),(tenant,keys[4],event_id,'reverse');
    RETURN lajur.hasil_koreksi_dokumen_biaya(tenant,event_id);
END $$;

-- Reciprocal receipt guards. READ COMMITTED is necessary after waiting on advisory locks.
CREATE FUNCTION lajur.jaga_reservasi_koreksi_dokumen_biaya() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF current_setting('transaction_isolation')<>'read committed' THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Penulisan receipt Biaya memerlukan READ COMMITTED';
    END IF;
    IF EXISTS(SELECT FROM lajur.reservasi_koreksi_dokumen_biaya x
        WHERE (x.perusahaan_id,x.permintaan_id)=(NEW.perusahaan_id,NEW.permintaan_id)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh koreksi dokumen Biaya';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER audit_draf_biaya_reservasi_koreksi BEFORE INSERT ON lajur.audit_draf_dokumen_biaya
    FOR EACH ROW EXECUTE FUNCTION lajur.jaga_reservasi_koreksi_dokumen_biaya();
CREATE TRIGGER posting_biaya_reservasi_koreksi BEFORE INSERT ON lajur.posting_dokumen_biaya
    FOR EACH ROW EXECUTE FUNCTION lajur.jaga_reservasi_koreksi_dokumen_biaya();
CREATE TRIGGER pembayaran_biaya_reservasi_koreksi BEFORE INSERT ON lajur.pembayaran_item_biaya
    FOR EACH ROW EXECUTE FUNCTION lajur.jaga_reservasi_koreksi_dokumen_biaya();
CREATE TRIGGER koreksi_pembayaran_biaya_reservasi_koreksi BEFORE INSERT ON lajur.koreksi_pembayaran_item
    FOR EACH ROW EXECUTE FUNCTION lajur.jaga_reservasi_koreksi_dokumen_biaya();
REVOKE ALL ON lajur.koreksi_dokumen_biaya,lajur.reservasi_koreksi_dokumen_biaya FROM PUBLIC;
GRANT SELECT ON lajur.koreksi_dokumen_biaya,lajur.reservasi_koreksi_dokumen_biaya TO lajur_pilot_a,lajur_pilot_b;
REVOKE ALL ON FUNCTION lajur.kunci_turunan_koreksi_biaya(uuid,text),lajur.hasil_koreksi_dokumen_biaya(uuid,uuid),
    lajur.jaga_reservasi_koreksi_dokumen_biaya(),lajur.ubah_dokumen_biaya(uuid,integer,uuid,text,jsonb,text),
    lajur.periode_dokumen_biaya_terbuka(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.ubah_dokumen_biaya(uuid,integer,uuid,text,jsonb,text),lajur.periode_dokumen_biaya_terbuka(uuid) TO lajur_pilot_a,lajur_pilot_b;

-- Keep successful legacy replay before the superseded-document guard.
CREATE OR REPLACE FUNCTION lajur.bayar_item_biaya(p_id uuid,p_urutan smallint,p_kunci uuid,
    p_tanggal date,p_kas text,p_jumlah bigint)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE aktor uuid; tenant uuid; jurnal uuid; dibayar numeric; minimum_date date;
        i lajur.item_dokumen_biaya%ROWTYPE; p lajur.pembayaran_item_biaya%ROWTYPE;
        tanggal_asal date; nomor_asal text;
BEGIN
    SELECT k.pengguna_id,k.perusahaan_id INTO STRICT aktor,tenant
      FROM lajur.kunci_biaya_terutang(p_id,p_kunci) k;
    IF p_urutan IS NULL OR p_urutan NOT BETWEEN 1 AND 40 OR p_jumlah IS NULL
          OR p_jumlah NOT BETWEEN 1 AND 100000000000000 OR p_tanggal IS NULL OR NOT isfinite(p_tanggal) THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Item, tanggal atau jumlah pembayaran tidak valid';
    END IF;
    SELECT * INTO p FROM lajur.pembayaran_item_biaya WHERE perusahaan_id=tenant AND permintaan_id=p_kunci;
    IF FOUND THEN
        IF (p.dokumen_id,p.urutan,p.pengguna_id,p.tanggal,p.akun_kas,p.jumlah)
          IS DISTINCT FROM (p_id,p_urutan,aktor,p_tanggal,p_kas,p_jumlah) THEN
            RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci pembayaran sudah digunakan untuk tindakan lain';
        END IF;
        RETURN p.jurnal_id;
    END IF;
    IF EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya k WHERE (k.perusahaan_id,k.asal_id)=(tenant,p_id)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen telah diganti. Gunakan versi terbaru untuk pembayaran';
    END IF;
    IF EXISTS (SELECT FROM lajur.audit_draf_dokumen_biaya WHERE perusahaan_id=tenant AND permintaan_id=p_kunci)
       OR EXISTS (SELECT FROM lajur.posting_dokumen_biaya WHERE perusahaan_id=tenant AND permintaan_id=p_kunci) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan untuk tindakan lain';
    END IF;
    SELECT x.* INTO i FROM lajur.item_dokumen_biaya x
      WHERE (x.perusahaan_id,x.dokumen_id,x.urutan)=(tenant,p_id,p_urutan) AND x.mode_bayar='terutang';
    IF NOT FOUND THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Item terutang tidak tersedia';
    END IF;
    SELECT d.tanggal,d.nomor INTO STRICT tanggal_asal,nomor_asal FROM lajur.draf_dokumen_biaya d
      WHERE (d.perusahaan_id,d.id)=(tenant,p_id);
    IF p_tanggal<tanggal_asal OR NOT lajur.akun_biaya_terutang_sesuai(tenant,p_kas,'kas')
       OR NOT lajur.akun_biaya_terutang_sesuai(tenant,i.akun_lawan,'utang') THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau rekening pembayaran tidak valid';
    END IF;
    -- A backdated replacement could overpay an earlier cutoff if it predates
    -- the reversal. Require subsequent payments to follow the last reversal.
    SELECT coalesce(sum(x.jumlah) FILTER(WHERE k.pembayaran_id IS NULL),0),max(k.tanggal)
      INTO dibayar,minimum_date FROM lajur.pembayaran_item_biaya x
      LEFT JOIN lajur.koreksi_pembayaran_item k
        ON (k.perusahaan_id,k.pembayaran_id)=(x.perusahaan_id,x.jurnal_id)
      WHERE (x.perusahaan_id,x.dokumen_id,x.urutan)=(tenant,p_id,p_urutan);
    IF minimum_date IS NOT NULL AND p_tanggal<minimum_date THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pembayaran baru tidak boleh mendahului koreksi terakhir item';
    END IF;
    IF dibayar+p_jumlah>i.jumlah THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran melebihi sisa utang item';
    END IF;
    jurnal:=lajur.jurnal_biaya_terutang(tenant,aktor,p_kunci,p_tanggal,
       'Pembayaran biaya · '||nomor_asal||' · item '||p_urutan::text,i.akun_lawan,p_kas,p_jumlah);
    INSERT INTO lajur.pembayaran_item_biaya(perusahaan_id,dokumen_id,urutan,jurnal_id,pengguna_id,
        permintaan_id,tanggal,akun_kas,jumlah)
      VALUES(tenant,p_id,p_urutan,jurnal,aktor,p_kunci,p_tanggal,p_kas,p_jumlah);
    RETURN jurnal;
END $$;

-- Canonical writer shares the request lock BEFORE its row lock, never in a late INSERT trigger.
CREATE OR REPLACE FUNCTION lajur.posting_draf(p_draf uuid, p_revisi integer, p_tanggal date, p_kunci uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
    actor uuid; tenant uuid; d lajur.draf%ROWTYPE; existing lajur.jurnal%ROWTYPE;
    item record; debit_value bigint; kredit_value bigint; debit_total numeric := 0;
    kredit_total numeric := 0; period_count integer; period_open boolean;
BEGIN
    IF p_draf IS NULL OR p_revisi IS NULL OR p_tanggal IS NULL OR p_kunci IS NULL THEN
        RAISE EXCEPTION 'Permintaan posting tidak lengkap';
    END IF;
    PERFORM pg_catalog.pg_advisory_xact_lock_shared(714602983771::bigint);
    SELECT pengguna_id,perusahaan_id INTO STRICT actor,tenant FROM lajur.konteks();
    PERFORM pg_catalog.pg_advisory_xact_lock(7146071,hashtext(tenant::text||'/'||p_kunci::text));
    SELECT * INTO d FROM lajur.draf WHERE id=p_draf AND perusahaan_id=tenant FOR UPDATE;
    IF NOT FOUND OR d.diarsipkan_pada IS NOT NULL THEN
        RAISE EXCEPTION 'Draf tidak tersedia';
    END IF;
    SELECT * INTO existing FROM lajur.jurnal WHERE perusahaan_id=tenant AND permintaan_id=p_kunci;
    IF FOUND THEN
        IF existing.draf_id=p_draf AND existing.revisi_draf=p_revisi AND existing.tanggal=p_tanggal THEN
            RETURN existing.id;
        END IF;
        RAISE EXCEPTION 'Kunci permintaan sudah digunakan';
    END IF;
    IF current_setting('transaction_isolation')<>'read committed' THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Posting baru memerlukan READ COMMITTED';
    END IF;
    IF EXISTS(SELECT FROM lajur.reservasi_koreksi_dokumen_biaya x
        WHERE (x.perusahaan_id,x.permintaan_id)=(tenant,p_kunci)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh koreksi dokumen Biaya';
    END IF;
    IF d.revisi <> p_revisi THEN RAISE EXCEPTION 'Revisi draf berubah'; END IF;
    IF EXISTS (SELECT 1 FROM lajur.jurnal WHERE perusahaan_id=tenant AND draf_id=p_draf) THEN
        RAISE EXCEPTION 'Draf sudah diposting dengan kunci lain';
    END IF;
    SELECT count(*),bool_and(terbuka) INTO period_count,period_open FROM lajur.periode
        WHERE perusahaan_id=tenant AND p_tanggal BETWEEN awal AND akhir;
    IF period_count <> 1 OR period_open IS DISTINCT FROM true THEN
        RAISE EXCEPTION 'Periode tidak tersedia';
    END IF;
    IF jsonb_typeof(d.baris) <> 'array' OR jsonb_array_length(d.baris) NOT BETWEEN 2 AND 50 THEN
        RAISE EXCEPTION 'Baris jurnal tidak valid';
    END IF;
    FOR item IN SELECT value,ordinality FROM jsonb_array_elements(d.baris) WITH ORDINALITY AS x(value,ordinality)
    LOOP
        IF jsonb_typeof(item.value) <> 'object'
           OR (SELECT count(*) FROM jsonb_object_keys(item.value)) <> 3
           OR NOT (item.value ?& ARRAY['akun','debit','kredit'])
           OR jsonb_typeof(item.value->'akun') <> 'string'
           OR jsonb_typeof(item.value->'debit') <> 'number'
           OR jsonb_typeof(item.value->'kredit') <> 'number'
           OR (item.value->>'debit') !~ '^[0-9]{1,15}$'
           OR (item.value->>'kredit') !~ '^[0-9]{1,15}$' THEN
            RAISE EXCEPTION 'Baris jurnal tidak valid';
        END IF;
        debit_value := (item.value->>'debit')::bigint;
        kredit_value := (item.value->>'kredit')::bigint;
        IF debit_value > 100000000000000 OR kredit_value > 100000000000000
           OR (debit_value > 0) = (kredit_value > 0)
           OR NOT EXISTS (SELECT 1 FROM lajur.rekening WHERE perusahaan_id=tenant
                          AND kode=item.value->>'akun' AND aktif
                          AND NOT EXISTS (SELECT 1 FROM lajur.rekening child WHERE child.perusahaan_id=tenant
                                          AND child.induk_kode=lajur.rekening.kode AND child.aktif)) THEN
            RAISE EXCEPTION 'Akun atau nilai jurnal tidak valid';
        END IF;
        debit_total := debit_total + debit_value;
        kredit_total := kredit_total + kredit_value;
    END LOOP;
    IF debit_total < 1 OR debit_total > 100000000000000 OR debit_total <> kredit_total THEN
        RAISE EXCEPTION 'Jurnal tidak seimbang';
    END IF;
    INSERT INTO lajur.jurnal(id,perusahaan_id,draf_id,revisi_draf,permintaan_id,tanggal,keterangan,diposting_oleh)
        VALUES (d.id,tenant,d.id,d.revisi,p_kunci,p_tanggal,d.keterangan,actor);
    INSERT INTO lajur.baris_jurnal(jurnal_id,perusahaan_id,urutan,akun,debit,kredit)
        SELECT d.id,tenant,ordinality::integer,value->>'akun',
               (value->>'debit')::bigint,(value->>'kredit')::bigint
        FROM jsonb_array_elements(d.baris) WITH ORDINALITY AS x(value,ordinality);
    INSERT INTO lajur.audit_posting(jurnal_id,perusahaan_id,pengguna_id) VALUES(d.id,tenant,actor);
    RETURN d.id;
END $$;
