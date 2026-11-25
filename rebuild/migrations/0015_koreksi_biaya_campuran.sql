-- Extend correction to mixed expenses with NO AP payment history. No payment/anchor changes.
-- The existing source, lineage and request receipts remain immutable;0014 checksum stays intact.
CREATE FUNCTION lajur.cek_kas_koreksi_dokumen_biaya(p_asal uuid,p_target uuid) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE tenant uuid;
BEGIN
    SELECT k.perusahaan_id INTO STRICT tenant FROM lajur.konteks() k;
    IF p_asal IS NULL OR p_target IS NULL OR p_asal=p_target OR
       (SELECT count(*) FROM lajur.posting_dokumen_biaya p WHERE p.perusahaan_id=tenant AND p.id IN (p_asal,p_target))<>2 THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sumber dan pengganti kas tidak tersedia';
    END IF;
    IF EXISTS(SELECT FROM lajur.item_dokumen_biaya WHERE (perusahaan_id,dokumen_id)=(tenant,p_asal) AND mode_bayar='langsung')
       AND (SELECT count(*) FROM lajur.item_dokumen_biaya WHERE (perusahaan_id,dokumen_id)=(tenant,p_target)) <
           (SELECT count(*) FROM lajur.item_dokumen_biaya WHERE (perusahaan_id,dokumen_id)=(tenant,p_asal)) THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Item asal biaya campuran harus dipertahankan; tambahkan item terutang di akhir';
    END IF;
    -- Compare ACTUAL posted gross/recipient/account at each existing cash position.
    IF EXISTS(WITH old_cash AS (
        SELECT urutan,penerima_id,akun_lawan,jumlah FROM lajur.item_dokumen_biaya
        WHERE (perusahaan_id,dokumen_id)=(tenant,p_asal) AND mode_bayar='langsung'
    ), new_cash AS (
        SELECT urutan,penerima_id,akun_lawan,jumlah FROM lajur.item_dokumen_biaya
        WHERE (perusahaan_id,dokumen_id)=(tenant,p_target) AND mode_bayar='langsung'
    ) SELECT FROM old_cash a FULL JOIN new_cash n USING(urutan)
      WHERE a.urutan IS NULL OR n.urutan IS NULL OR
       (a.penerima_id,a.akun_lawan,a.jumlah) IS DISTINCT FROM (n.penerima_id,n.akun_lawan,n.jumlah)) THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Penerima, posisi, rekening dan bruto setiap item kas harus tetap; item kas baru belum didukung';
    END IF;
    -- Also prove cash/bank GL unchanged, including any tax/accounting effects.
    IF EXISTS(WITH RECURSIVE kas(kode) AS (
        SELECT kode FROM lajur.rekening WHERE perusahaan_id=tenant AND kode='1100' AND kategori='aset'
        UNION SELECT r.kode FROM lajur.rekening r JOIN kas k ON r.induk_kode=k.kode
          WHERE r.perusahaan_id=tenant AND r.kategori='aset'
    ), old_gl AS (
        SELECT b.akun,sum(b.debit) debit,sum(b.kredit) kredit FROM lajur.baris_jurnal b
        JOIN lajur.posting_dokumen_biaya p ON (p.perusahaan_id,p.jurnal_id)=(b.perusahaan_id,b.jurnal_id)
        JOIN kas k ON k.kode=b.akun WHERE (p.perusahaan_id,p.id)=(tenant,p_asal) GROUP BY b.akun
    ), new_gl AS (
        SELECT b.akun,sum(b.debit) debit,sum(b.kredit) kredit FROM lajur.baris_jurnal b
        JOIN lajur.posting_dokumen_biaya p ON (p.perusahaan_id,p.jurnal_id)=(b.perusahaan_id,b.jurnal_id)
        JOIN kas k ON k.kode=b.akun WHERE (p.perusahaan_id,p.id)=(tenant,p_target) GROUP BY b.akun
    ) SELECT FROM old_gl o FULL JOIN new_gl n USING(akun)
      WHERE (coalesce(o.debit,0),coalesce(o.kredit,0)) IS DISTINCT FROM (coalesce(n.debit,0),coalesce(n.kredit,0))) THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi harus mempertahankan seluruh kaki jurnal kas dan bank';
    END IF;
END $$;
REVOKE ALL ON FUNCTION lajur.cek_kas_koreksi_dokumen_biaya(uuid,uuid) FROM PUBLIC;

CREATE OR REPLACE FUNCTION lajur.ubah_dokumen_biaya(p_asal uuid,p_revisi integer,p_kunci uuid,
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
    IF NOT EXISTS(SELECT FROM lajur.item_dokumen_biaya x WHERE (x.perusahaan_id,x.dokumen_id)=(tenant,p_asal) AND x.mode_bayar='terutang')
       OR EXISTS(SELECT FROM lajur.pembayaran_item_biaya x WHERE (x.perusahaan_id,x.dokumen_id)=(tenant,p_asal)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ubah memerlukan item terutang tanpa riwayat pembayaran';
    END IF;
    IF jsonb_typeof(p_item) IS DISTINCT FROM 'array' THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Format item pengganti tidak valid';
    END IF;
    IF jsonb_array_length(p_item) NOT BETWEEN 1 AND 40 OR NOT EXISTS(
        SELECT FROM jsonb_array_elements(p_item) x WHERE x->>'mode_bayar'='terutang')
       OR EXISTS(SELECT FROM jsonb_array_elements(p_item) x WHERE x->>'mode_bayar' IS NULL OR x->>'mode_bayar' NOT IN ('terutang','langsung')) THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pertahankan sedikitnya satu item terutang dan cara bayar yang sah';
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
    PERFORM lajur.cek_kas_koreksi_dokumen_biaya(p_asal,target);
    INSERT INTO lajur.koreksi_dokumen_biaya(perusahaan_id,id,akar_id,asal_id,pengganti_id,jurnal_pembalik,
        revisi_asal,versi,tanggal,pengguna_id,permintaan_id,alasan,payload)
      VALUES(tenant,event_id,akar,p_asal,target,balik,p_revisi,versi_baru,d.tanggal,aktor,p_kunci,p_alasan,isi);
    INSERT INTO lajur.reservasi_koreksi_dokumen_biaya(perusahaan_id,permintaan_id,koreksi_id,tahap)
      VALUES(tenant,keys[1],event_id,'parent'),(tenant,keys[2],event_id,'save'),
            (tenant,keys[3],event_id,'post'),(tenant,keys[4],event_id,'reverse');
    RETURN lajur.hasil_koreksi_dokumen_biaya(tenant,event_id);
END $$;
