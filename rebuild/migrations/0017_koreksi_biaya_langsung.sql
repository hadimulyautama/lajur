-- Additive capability: all-cash corrections. Earlier applied migrations remain immutable.
-- This private guard runs as the existing owner writer, with session_user still bound to the tenant.
CREATE FUNCTION lajur.cek_koreksi_biaya_langsung(p_asal uuid,p_target uuid) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE tenant uuid; root uuid;
BEGIN
    SELECT perusahaan_id INTO STRICT tenant FROM lajur.konteks();
    root:=lajur.akar_biaya(tenant,p_asal);
    IF NOT EXISTS(SELECT FROM lajur.item_dokumen_biaya WHERE (perusahaan_id,dokumen_id)=(tenant,p_asal))
       OR NOT EXISTS(SELECT FROM lajur.item_dokumen_biaya WHERE (perusahaan_id,dokumen_id)=(tenant,p_target))
       OR EXISTS(SELECT FROM lajur.item_dokumen_biaya WHERE (perusahaan_id,dokumen_id)=(tenant,p_target) AND mode_bayar<>'langsung')
       OR EXISTS(SELECT FROM lajur.jangkar_item_biaya m JOIN lajur.item_dokumen_biaya i
         ON (i.perusahaan_id,i.dokumen_id,i.urutan)=(m.perusahaan_id,m.dokumen_id,m.urutan)
         WHERE (m.perusahaan_id,m.akar_id)=(tenant,root) AND i.mode_bayar<>'langsung')
       OR EXISTS(SELECT FROM lajur.jangkar_item_biaya m JOIN lajur.pembayaran_item_biaya x
         ON (x.perusahaan_id,x.dokumen_id,x.urutan)=(m.perusahaan_id,m.jangkar_dokumen_id,m.jangkar_urutan)
         WHERE (m.perusahaan_id,m.akar_id)=(tenant,root)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi bayar langsung hanya untuk seluruh histori dan pengganti yang langsung, tanpa alokasi pembayaran utang';
    END IF;
END $$;
REVOKE ALL ON FUNCTION lajur.cek_koreksi_biaya_langsung(uuid,uuid) FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;

CREATE OR REPLACE FUNCTION lajur.ubah_dokumen_biaya(p_asal uuid,p_revisi integer,p_kunci uuid,
    p_referensi text,p_item jsonb,p_alasan text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE aktor uuid; tenant uuid; keys uuid[]; h integer; isi jsonb;
    e lajur.koreksi_dokumen_biaya%ROWTYPE; prev lajur.koreksi_dokumen_biaya%ROWTYPE;
    d lajur.draf_dokumen_biaya%ROWTYPE; p lajur.posting_dokumen_biaya%ROWTYPE;
    akar uuid; nomor_akar text; versi_baru integer; target uuid; event_id uuid; balik_draf uuid;
    balik uuid; pengganti_jurnal uuid; revisi_baru integer; baris jsonb; docs uuid[]; a record; cash_only boolean;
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
    -- Completed replay is checked before any new request-lock wait below.
    isi:=jsonb_build_object('revisi',p_revisi,'referensi',p_referensi,'item',p_item,'alasan',p_alasan);
    SELECT * INTO e FROM lajur.koreksi_dokumen_biaya k WHERE (k.perusahaan_id,k.permintaan_id)=(tenant,p_kunci);
    IF FOUND THEN
        IF (e.asal_id,e.pengguna_id,e.payload) IS DISTINCT FROM (p_asal,aktor,isi) THEN
            RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci koreksi sudah digunakan untuk tindakan lain';
        END IF;
        PERFORM lajur.cek_konteks_bayar_biaya();
        RETURN lajur.hasil_koreksi_dokumen_biaya(tenant,e.id);
    END IF;
    PERFORM lajur.kunci_request_biaya(tenant,keys);
    SELECT * INTO e FROM lajur.koreksi_dokumen_biaya k WHERE (k.perusahaan_id,k.permintaan_id)=(tenant,p_kunci);
    IF FOUND THEN
        IF (e.asal_id,e.pengguna_id,e.payload) IS DISTINCT FROM (p_asal,aktor,isi) THEN
            RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci koreksi sudah digunakan untuk tindakan lain';
        END IF;
        PERFORM lajur.cek_konteks_bayar_biaya();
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
    target:=gen_random_uuid();
    akar:=lajur.akar_biaya(tenant,p_asal);
    SELECT array_agg(DISTINCT x) INTO docs FROM (SELECT p_asal x UNION SELECT akar UNION SELECT target
      UNION SELECT jangkar_dokumen_id FROM lajur.jangkar_item_biaya WHERE (perusahaan_id,dokumen_id)=(tenant,p_asal)) q;
    PERFORM lajur.kunci_akar_biaya(tenant,akar,docs);
    PERFORM lajur.cek_konteks_bayar_biaya();
    SELECT * INTO d FROM lajur.draf_dokumen_biaya x WHERE (x.perusahaan_id,x.id)=(tenant,p_asal) FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen tidak tersedia'; END IF;
    SELECT * INTO p FROM lajur.posting_dokumen_biaya x WHERE (x.perusahaan_id,x.id)=(tenant,p_asal);
    IF NOT FOUND OR d.revisi<>p_revisi OR p.revisi<>p_revisi
       OR EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya x WHERE (x.perusahaan_id,x.asal_id)=(tenant,p_asal)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi asal sudah berubah atau telah digantikan';
    END IF;
    -- Classify only committed source history under ROOT/DOC locks. A zero AP balance is not a cash document.
    cash_only:=EXISTS(SELECT FROM lajur.item_dokumen_biaya WHERE (perusahaan_id,dokumen_id)=(tenant,p_asal))
      AND NOT EXISTS(SELECT FROM lajur.jangkar_item_biaya m JOIN lajur.item_dokumen_biaya i
        ON (i.perusahaan_id,i.dokumen_id,i.urutan)=(m.perusahaan_id,m.dokumen_id,m.urutan)
        WHERE (m.perusahaan_id,m.akar_id)=(tenant,akar) AND i.mode_bayar<>'langsung')
      AND NOT EXISTS(SELECT FROM lajur.jangkar_item_biaya m JOIN lajur.pembayaran_item_biaya x
        ON (x.perusahaan_id,x.dokumen_id,x.urutan)=(m.perusahaan_id,m.jangkar_dokumen_id,m.jangkar_urutan)
        WHERE (m.perusahaan_id,m.akar_id)=(tenant,akar));
    IF NOT cash_only THEN
    IF NOT EXISTS(SELECT FROM lajur.item_dokumen_biaya x WHERE (x.perusahaan_id,x.dokumen_id)=(tenant,p_asal) AND x.mode_bayar='terutang')
 THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ubah memerlukan sedikitnya satu item terutang';
    END IF;
    IF NOT EXISTS(SELECT FROM lajur.item_dokumen_biaya i JOIN lajur.jangkar_item_biaya m
      ON (m.perusahaan_id,m.dokumen_id,m.urutan)=(i.perusahaan_id,i.dokumen_id,i.urutan)
      WHERE (i.perusahaan_id,i.dokumen_id)=(tenant,p_asal) AND i.mode_bayar='terutang'
      AND i.jumlah>coalesce((SELECT sum(x.jumlah) FILTER(WHERE k.pembayaran_id IS NULL) FROM lajur.pembayaran_item_biaya x
        LEFT JOIN lajur.koreksi_pembayaran_item k ON (k.perusahaan_id,k.pembayaran_id)=(x.perusahaan_id,x.jurnal_id)
        WHERE (x.perusahaan_id,x.dokumen_id,x.urutan)=(tenant,m.jangkar_dokumen_id,m.jangkar_urutan)),0))
    THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ubah dokumen yang seluruh utangnya lunas belum didukung; koreksi pembayaran melalui versi terbaru'; END IF;
    END IF;
    IF jsonb_typeof(p_item) IS DISTINCT FROM 'array' THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Format item pengganti tidak valid';
    END IF;
    IF cash_only THEN
        IF jsonb_array_length(p_item) NOT BETWEEN 1 AND 40 OR EXISTS(
            SELECT FROM jsonb_array_elements(p_item) x WHERE x->>'mode_bayar' IS DISTINCT FROM 'langsung') THEN
            RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Biaya bayar langsung memerlukan 1 sampai 40 item yang tetap dibayar langsung';
        END IF;
    ELSE
    IF jsonb_array_length(p_item) NOT BETWEEN 1 AND 40 OR NOT EXISTS(
        SELECT FROM jsonb_array_elements(p_item) x WHERE x->>'mode_bayar'='terutang')
       OR EXISTS(SELECT FROM jsonb_array_elements(p_item) x WHERE x->>'mode_bayar' IS NULL OR x->>'mode_bayar' NOT IN ('terutang','langsung')) THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pertahankan sedikitnya satu item terutang dan cara bayar yang sah';
    END IF;
    END IF;
    IF jsonb_array_length(p_item)<(SELECT count(*) FROM lajur.item_dokumen_biaya WHERE (perusahaan_id,dokumen_id)=(tenant,p_asal))
      AND EXISTS(SELECT FROM lajur.jangkar_item_biaya m JOIN lajur.pembayaran_item_biaya x
        ON (x.perusahaan_id,x.dokumen_id,x.urutan)=(m.perusahaan_id,m.jangkar_dokumen_id,m.jangkar_urutan)
        WHERE (m.perusahaan_id,m.dokumen_id)=(tenant,p_asal))
    THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Item asal dokumen berbayar dipertahankan; tambahkan item terutang di akhir'; END IF;
    IF (SELECT count(*)=1 AND bool_and(x.terbuka) FROM lajur.periode x
        WHERE x.perusahaan_id=tenant AND d.tanggal BETWEEN x.awal AND x.akhir) IS DISTINCT FROM true THEN
        RAISE EXCEPTION USING ERRCODE='P0001',MESSAGE='Periode tanggal asal tidak terbuka';
    END IF;
    SELECT * INTO prev FROM lajur.koreksi_dokumen_biaya x WHERE (x.perusahaan_id,x.pengganti_id)=(tenant,p_asal);
    IF FOUND THEN akar:=prev.akar_id; versi_baru:=prev.versi+1;
    ELSE akar:=p_asal; versi_baru:=2; END IF;
    SELECT x.nomor INTO STRICT nomor_akar FROM lajur.draf_dokumen_biaya x WHERE (x.perusahaan_id,x.id)=(tenant,akar);
    event_id:=gen_random_uuid(); balik_draf:=gen_random_uuid();
    IF EXISTS(SELECT FROM lajur.draf_dokumen_biaya x WHERE (x.perusahaan_id,x.id)=(tenant,target)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas pengganti tidak baru';
    END IF;
    SELECT jsonb_agg(jsonb_build_object('akun',b.akun,'debit',b.kredit,'kredit',b.debit) ORDER BY b.urutan)
      INTO baris FROM lajur.baris_jurnal b WHERE (b.perusahaan_id,b.jurnal_id)=(tenant,p.jurnal_id);
    INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
      VALUES(balik_draf,tenant,aktor,'Koreksi Biaya · '||nomor_akar||' · balik '||d.nomor,baris);
    balik:=lajur.posting_draf(balik_draf,1,d.tanggal,keys[4]);
    revisi_baru:=lajur.simpan_draf_biaya_dasar(target,0,keys[2],'',d.tanggal,p_referensi,p_item);
    pengganti_jurnal:=lajur.posting_biaya_dasar(target,revisi_baru,keys[3]);
    IF cash_only THEN
        PERFORM lajur.cek_koreksi_biaya_langsung(p_asal,target);
    ELSE
    PERFORM lajur.cek_kas_koreksi_dokumen_biaya(p_asal,target);
    END IF;
    -- Paid anchors retain ordinal, recipient, AP snapshot and historical capacity.
    FOR a IN SELECT i.*,m.jangkar_dokumen_id,m.jangkar_urutan FROM lajur.item_dokumen_biaya i
      JOIN lajur.jangkar_item_biaya m ON (m.perusahaan_id,m.dokumen_id,m.urutan)=(i.perusahaan_id,i.dokumen_id,i.urutan)
      WHERE (i.perusahaan_id,i.dokumen_id)=(tenant,p_asal) AND EXISTS(SELECT FROM lajur.pembayaran_item_biaya x
       WHERE (x.perusahaan_id,x.dokumen_id,x.urutan)=(tenant,m.jangkar_dokumen_id,m.jangkar_urutan)) LOOP
      IF NOT EXISTS(SELECT FROM lajur.item_dokumen_biaya n WHERE (n.perusahaan_id,n.dokumen_id,n.urutan)=(tenant,target,a.urutan)
       AND (n.penerima_id,n.akun_lawan,n.mode_bayar)=(a.penerima_id,a.akun_lawan,a.mode_bayar)
       AND n.jumlah>=lajur.puncak_bayar_biaya(a.jangkar_dokumen_id,a.jangkar_urutan))
      THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Item yang pernah dibayar harus tetap pada posisi, penerima dan akun asal; bruto tidak boleh di bawah puncak pembayaran historis'; END IF;
    END LOOP;
    INSERT INTO lajur.jangkar_item_biaya
     SELECT n.perusahaan_id,n.dokumen_id,n.urutan,akar,
       CASE WHEN EXISTS(SELECT FROM lajur.pembayaran_item_biaya x WHERE (x.perusahaan_id,x.dokumen_id,x.urutan)=(tenant,m.jangkar_dokumen_id,m.jangkar_urutan)) THEN m.jangkar_dokumen_id ELSE n.dokumen_id END,
       CASE WHEN EXISTS(SELECT FROM lajur.pembayaran_item_biaya x WHERE (x.perusahaan_id,x.dokumen_id,x.urutan)=(tenant,m.jangkar_dokumen_id,m.jangkar_urutan)) THEN m.jangkar_urutan ELSE n.urutan END
     FROM lajur.item_dokumen_biaya n LEFT JOIN lajur.jangkar_item_biaya m
      ON (m.perusahaan_id,m.dokumen_id,m.urutan)=(tenant,p_asal,n.urutan)
     WHERE (n.perusahaan_id,n.dokumen_id)=(tenant,target);

    INSERT INTO lajur.koreksi_dokumen_biaya(perusahaan_id,id,akar_id,asal_id,pengganti_id,jurnal_pembalik,
        revisi_asal,versi,tanggal,pengguna_id,permintaan_id,alasan,payload)
      VALUES(tenant,event_id,akar,p_asal,target,balik,p_revisi,versi_baru,d.tanggal,aktor,p_kunci,p_alasan,isi);
    INSERT INTO lajur.reservasi_koreksi_dokumen_biaya(perusahaan_id,permintaan_id,koreksi_id,tahap)
      VALUES(tenant,keys[1],event_id,'parent'),(tenant,keys[2],event_id,'save'),
            (tenant,keys[3],event_id,'post'),(tenant,keys[4],event_id,'reverse');
    PERFORM lajur.cek_konteks_bayar_biaya();
    RETURN lajur.hasil_koreksi_dokumen_biaya(tenant,event_id);
END $$;
