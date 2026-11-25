-- Kandidat pengakuan satu dokumen, tanpa jalur instalasi di Beta.
CREATE TABLE lajur.posting_dokumen_biaya (
    perusahaan_id uuid NOT NULL, id uuid NOT NULL, jurnal_id uuid NOT NULL,
    pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id), permintaan_id uuid NOT NULL,
    revisi integer NOT NULL CHECK(revisi>0),
    PRIMARY KEY(perusahaan_id,id), UNIQUE(perusahaan_id,jurnal_id), UNIQUE(perusahaan_id,permintaan_id),
    FOREIGN KEY(perusahaan_id,id) REFERENCES lajur.draf_dokumen_biaya(perusahaan_id,id),
    FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id)
);
CREATE TABLE lajur.item_dokumen_biaya (
    perusahaan_id uuid NOT NULL, dokumen_id uuid NOT NULL, urutan smallint NOT NULL CHECK(urutan BETWEEN 1 AND 40),
    penerima_id uuid NOT NULL, nama_penerima text NOT NULL, uraian text NOT NULL,
    akun_beban text NOT NULL, akun_lawan text NOT NULL,
    jumlah bigint NOT NULL CHECK(jumlah BETWEEN 1 AND 100000000000000),
    mode_bayar text NOT NULL CHECK(mode_bayar IN ('langsung','terutang')),
    jatuh_tempo date, tag jsonb NOT NULL,
    dasar bigint NOT NULL CHECK(dasar>0), ppn bigint NOT NULL CHECK(ppn>=0),
    data_pajak jsonb, akun_pajak text,
    CHECK(dasar+ppn=jumlah), CHECK(ppn=0 OR data_pajak IS NOT NULL),
    FOREIGN KEY(perusahaan_id,akun_pajak) REFERENCES lajur.rekening(perusahaan_id,kode),
    PRIMARY KEY(perusahaan_id,dokumen_id,urutan),
    FOREIGN KEY(perusahaan_id,dokumen_id) REFERENCES lajur.posting_dokumen_biaya(perusahaan_id,id),
    FOREIGN KEY(perusahaan_id,penerima_id) REFERENCES lajur.kontak(perusahaan_id,id),
    FOREIGN KEY(perusahaan_id,akun_beban) REFERENCES lajur.rekening(perusahaan_id,kode),
    FOREIGN KEY(perusahaan_id,akun_lawan) REFERENCES lajur.rekening(perusahaan_id,kode),
    CHECK ((mode_bayar='terutang')=(jatuh_tempo IS NOT NULL))
);
CREATE INDEX item_dokumen_utang_per_penerima ON lajur.item_dokumen_biaya (
    perusahaan_id,penerima_id,jatuh_tempo,dokumen_id,urutan) WHERE mode_bayar='terutang';
ALTER TABLE lajur.posting_dokumen_biaya ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.posting_dokumen_biaya FORCE ROW LEVEL SECURITY;
ALTER TABLE lajur.item_dokumen_biaya ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.item_dokumen_biaya FORCE ROW LEVEL SECURITY;
CREATE POLICY posting_dokumen_biaya_scope ON lajur.posting_dokumen_biaya
    USING(perusahaan_id=(SELECT k.perusahaan_id FROM lajur.konteks() k))
    WITH CHECK((pengguna_id,perusahaan_id) IN (SELECT * FROM lajur.konteks()));
CREATE POLICY item_dokumen_biaya_scope ON lajur.item_dokumen_biaya
    USING(perusahaan_id=(SELECT k.perusahaan_id FROM lajur.konteks() k));
CREATE TRIGGER posting_dokumen_biaya_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.posting_dokumen_biaya
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE TRIGGER item_dokumen_biaya_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.item_dokumen_biaya
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();

CREATE FUNCTION lajur.jaga_draf_dokumen_biaya() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF EXISTS (SELECT FROM lajur.posting_dokumen_biaya p
               WHERE (p.perusahaan_id,p.id)=(OLD.perusahaan_id,OLD.id)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sudah diposting dan tidak dapat diedit';
    END IF;
    IF TG_OP='DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER draf_dokumen_biaya_jaga BEFORE UPDATE OR DELETE ON lajur.draf_dokumen_biaya
    FOR EACH ROW EXECUTE FUNCTION lajur.jaga_draf_dokumen_biaya();

CREATE FUNCTION lajur.jaga_kunci_draf_dokumen_biaya() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF EXISTS (SELECT FROM lajur.posting_dokumen_biaya p
        WHERE (p.perusahaan_id,p.permintaan_id)=(NEW.perusahaan_id,NEW.permintaan_id)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan untuk posting';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER audit_draf_dokumen_biaya_jaga_kunci BEFORE INSERT ON lajur.audit_draf_dokumen_biaya
    FOR EACH ROW EXECUTE FUNCTION lajur.jaga_kunci_draf_dokumen_biaya();

CREATE FUNCTION lajur.posting_multibaris_biaya(p_id uuid,p_revisi integer,p_kunci uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE aktor uuid; tenant uuid; jurnal uuid; draf_buku uuid:=gen_random_uuid();
        d lajur.draf_dokumen_biaya%ROWTYPE; p lajur.posting_dokumen_biaya%ROWTYPE;
        penerima lajur.kontak%ROWTYPE; item jsonb; item_nomor smallint:=0;
        akun_beban text; akun_lawan text; mode_bayar text; uraian text; tanggal_tempo date;
        jumlah bigint; total numeric:=0; daftar_item jsonb:='[]'; baris_buku jsonb;
        masuk bigint; dasar_item bigint; ppn_item bigint; mode_ppn text; kredit_ppn text;
        pajak_master uuid; pajak_akhir date; versi lajur.versi_pajak%ROWTYPE;
        pajak_data jsonb; pajak_akun text;
BEGIN
    SELECT k.pengguna_id,k.perusahaan_id INTO STRICT aktor,tenant
    FROM lajur.kunci_biaya_terutang(p_id,p_kunci) k;
    IF p_revisi IS NULL OR p_revisi<=0 THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Revisi posting tidak valid';
    END IF;
    SELECT * INTO p FROM lajur.posting_dokumen_biaya WHERE perusahaan_id=tenant AND permintaan_id=p_kunci;
    IF FOUND THEN
        IF (p.id,p.pengguna_id,p.revisi) IS DISTINCT FROM (p_id,aktor,p_revisi) THEN
            RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci posting sudah digunakan';
        END IF;
        RETURN p.jurnal_id;
    END IF;
    IF EXISTS (SELECT FROM lajur.audit_draf_dokumen_biaya WHERE perusahaan_id=tenant AND permintaan_id=p_kunci) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan untuk menyimpan draf';
    END IF;
    SELECT * INTO d FROM lajur.draf_dokumen_biaya WHERE perusahaan_id=tenant AND id=p_id FOR UPDATE;
    IF NOT FOUND OR d.revisi<>p_revisi OR EXISTS (
        SELECT FROM lajur.posting_dokumen_biaya x WHERE x.perusahaan_id=tenant AND x.id=p_id) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Draf tidak tersedia, sudah berubah, atau sudah diposting';
    END IF;

    FOR item IN SELECT value FROM jsonb_array_elements(d.item) WITH ORDINALITY j(value,n) ORDER BY j.n
    LOOP
        item_nomor:=item_nomor+1;
        IF coalesce(item->>'jumlah','') !~ '^[0-9]{1,13}([.][0-9]{1,2})?$'
           OR coalesce(item->>'penerima','')=''
           OR char_length(btrim(coalesce(item->>'uraian',''))) NOT BETWEEN 1 AND 420
           THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Penerima, uraian, atau nominal item tidak valid';
        END IF;
        masuk:=((item->>'jumlah')::numeric*100)::bigint;
        dasar_item:=masuk; ppn_item:=0; pajak_data:=NULL; pajak_akun:=NULL;
        mode_ppn:=item->>'mode_pajak'; kredit_ppn:=coalesce(item->>'kredit_ppn','');
        IF mode_ppn='tanpa_pajak' THEN
           IF item->>'versi_pajak' IS DISTINCT FROM '' OR kredit_ppn<>'' THEN
               RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kosongkan pengaturan PPN untuk item tanpa pajak';
           END IF;
        ELSIF mode_ppn IN ('termasuk','belum_termasuk') THEN
           IF kredit_ppn NOT IN ('beban','masukan') OR d.referensi='' THEN
              RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi referensi bukti dan perlakuan PPN item';
           END IF;
           BEGIN
              SELECT v.pajak_id INTO STRICT pajak_master FROM lajur.versi_pajak v
                WHERE v.perusahaan_id=tenant AND v.id=(item->>'versi_pajak')::uuid;
           EXCEPTION WHEN no_data_found OR too_many_rows OR invalid_text_representation THEN
              RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi PPN pembelian tidak tersedia atau ambigu';
           END;
           -- Penerbitan/pengarsipan menggunakan baris master yang sama; baca ulang setelah kunci.
           PERFORM 1 FROM lajur.pajak m
             WHERE (m.perusahaan_id,m.id)=(tenant,pajak_master) AND m.aktif AND m.arah='beli' FOR SHARE;
           IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Katalog PPN pembelian tidak aktif'; END IF;
           SELECT v.* INTO versi FROM lajur.versi_pajak v
             WHERE (v.perusahaan_id,v.pajak_id,v.id)=(tenant,pajak_master,(item->>'versi_pajak')::uuid);
           SELECT coalesce(versi.sampai,min(next_v.mulai)-1) INTO pajak_akhir FROM lajur.versi_pajak next_v
             WHERE (next_v.perusahaan_id,next_v.pajak_id)=(tenant,pajak_master) AND next_v.mulai>versi.mulai;
           IF versi.perlakuan NOT IN ('terutang','nol') OR versi.metode<>'umum'
              OR versi.tarif IS NULL OR d.tanggal<versi.mulai
              OR (pajak_akhir IS NOT NULL AND d.tanggal>pajak_akhir) THEN
              RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi PPN umum tidak efektif atau tidak didukung pada tanggal ini';
           END IF;
           IF mode_ppn='termasuk' THEN
              ppn_item:=round(masuk::numeric*versi.tarif/(100+versi.tarif));
              dasar_item:=masuk-ppn_item;
           ELSE
              ppn_item:=round(masuk::numeric*versi.tarif/100);
           END IF;
           IF kredit_ppn='masukan' THEN
              IF NOT lajur.akun_pajak_sesuai(tenant,'beli',versi.akun) THEN
                 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun PPN Masukan tidak tersedia';
              END IF;
              pajak_akun:=versi.akun;
           END IF;
           pajak_data:=jsonb_build_object('id_versi',versi.id,'mulai',versi.mulai,'sampai',pajak_akhir,
              'tarif',versi.tarif,'metode',versi.metode,'perlakuan',versi.perlakuan,'dasar_hukum',versi.referensi,
              'pasal',versi.pasal,'referensi_bukti',d.referensi,'mode',mode_ppn,'pencatatan',kredit_ppn);
        ELSE
           RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih perlakuan PPN item';
        END IF;
        jumlah:=dasar_item+ppn_item;
        total:=total+jumlah;
        IF dasar_item<1 OR jumlah<1 OR total>100000000000000 THEN
           RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nominal item atau jumlah dokumen tidak valid';
        END IF;
        SELECT * INTO penerima FROM lajur.kontak c
           WHERE c.perusahaan_id=tenant AND c.id=(item->>'penerima')::uuid AND c.aktif FOR SHARE;
        IF NOT FOUND THEN
           RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Penerima item tidak tersedia';
        END IF;
        akun_beban:=item->>'akun_beban'; mode_bayar:=item->>'mode_bayar'; uraian:=btrim(item->>'uraian');
        tanggal_tempo:=NULL;
        IF NOT lajur.akun_biaya_terutang_sesuai(tenant,akun_beban,'beban') THEN
           RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun beban item tidak tersedia';
        END IF;
        IF mode_bayar='langsung' THEN
           akun_lawan:=item->>'akun_kas';
           IF item->>'jatuh_tempo' IS DISTINCT FROM '' OR NOT lajur.akun_biaya_terutang_sesuai(tenant,akun_lawan,'kas') THEN
              RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Rekening pembayaran item tidak valid';
           END IF;
        ELSIF mode_bayar='terutang' THEN
           akun_lawan:=coalesce(nullif(penerima.detail->>'akun_utang',''),'2100');
           IF item->>'akun_kas' IS DISTINCT FROM '' OR NOT 'pemasok'=ANY(penerima.tipe) OR
               NOT lajur.akun_biaya_terutang_sesuai(tenant,akun_lawan,'utang') OR
               coalesce(item->>'jatuh_tempo','') !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN
              RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pemasok, utang atau jatuh tempo item tidak valid';
           END IF;
           tanggal_tempo:=(item->>'jatuh_tempo')::date;
           IF tanggal_tempo<d.tanggal THEN
              RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jatuh tempo item mendahului tanggal transaksi';
           END IF;
        ELSE
           RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Cara bayar item tidak valid';
        END IF;
        daftar_item:=daftar_item || jsonb_build_array(jsonb_build_object(
           'urutan',item_nomor,'penerima_id',penerima.id,'nama_penerima',penerima.nama,'uraian',uraian,
           'akun_beban',akun_beban,'akun_lawan',akun_lawan,'jumlah',jumlah,
           'mode_bayar',mode_bayar,'jatuh_tempo',tanggal_tempo,'tag',item->'tag',
           'dasar',dasar_item,'ppn',ppn_item,'data_pajak',pajak_data,'akun_pajak',pajak_akun));
    END LOOP;

    WITH item_buku AS (
        SELECT * FROM jsonb_to_recordset(daftar_item) AS t(akun_beban text,akun_lawan text,jumlah bigint,
            dasar bigint,ppn bigint,akun_pajak text)
    ), posisi_debit AS (
        SELECT i.akun_beban AS akun, CASE WHEN i.akun_pajak IS NULL THEN i.jumlah ELSE i.dasar END AS nilai
        FROM item_buku i
        UNION ALL
        SELECT i.akun_pajak AS akun,i.ppn AS nilai FROM item_buku i WHERE i.akun_pajak IS NOT NULL AND i.ppn>0
    ), gabung AS (
        SELECT debit_item.akun, sum(debit_item.nilai) AS debit, 0::numeric AS kredit FROM posisi_debit debit_item GROUP BY debit_item.akun
        UNION ALL
        SELECT i.akun_lawan AS akun, 0::numeric AS debit, sum(i.jumlah) AS kredit FROM item_buku i GROUP BY i.akun_lawan
    )
    SELECT jsonb_agg(jsonb_build_object('akun',x.akun,'debit',x.debit,'kredit',x.kredit)
                     ORDER BY (x.debit=0),x.akun) INTO baris_buku FROM gabung x;
    INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
    VALUES(draf_buku,tenant,aktor,'Biaya · '||d.nomor,baris_buku);
    jurnal:=lajur.posting_draf(draf_buku,1,d.tanggal,p_kunci);
    INSERT INTO lajur.posting_dokumen_biaya(perusahaan_id,id,jurnal_id,pengguna_id,permintaan_id,revisi)
    VALUES(tenant,p_id,jurnal,aktor,p_kunci,p_revisi);
    INSERT INTO lajur.item_dokumen_biaya(perusahaan_id,dokumen_id,urutan,penerima_id,nama_penerima,uraian,
        akun_beban,akun_lawan,jumlah,mode_bayar,jatuh_tempo,tag,dasar,ppn,data_pajak,akun_pajak)
    SELECT tenant,p_id,i.urutan,i.penerima_id,i.nama_penerima,i.uraian,
        i.akun_beban,i.akun_lawan,i.jumlah,i.mode_bayar,i.jatuh_tempo,i.tag,
        i.dasar,i.ppn,i.data_pajak,i.akun_pajak
    FROM jsonb_to_recordset(daftar_item) AS i(urutan smallint,penerima_id uuid,nama_penerima text,uraian text,
        akun_beban text,akun_lawan text,jumlah bigint,mode_bayar text,jatuh_tempo date,tag jsonb,
        dasar bigint,ppn bigint,data_pajak jsonb,akun_pajak text);
    RETURN jurnal;
END $$;

REVOKE ALL ON lajur.posting_dokumen_biaya,lajur.item_dokumen_biaya FROM PUBLIC;
REVOKE ALL ON FUNCTION lajur.jaga_draf_dokumen_biaya(),lajur.jaga_kunci_draf_dokumen_biaya(),lajur.posting_multibaris_biaya(uuid,integer,uuid) FROM PUBLIC;
GRANT SELECT ON lajur.posting_dokumen_biaya,lajur.item_dokumen_biaya TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.posting_multibaris_biaya(uuid,integer,uuid) TO lajur_pilot_a,lajur_pilot_b;
