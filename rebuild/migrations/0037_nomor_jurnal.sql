-- Journal identities are append-only metadata. Existing business numbers and ledger rows stay intact.
CREATE TABLE lajur.urut_nomor_jurnal37(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),mesin text NOT NULL CHECK(mesin~'^[A-Z]{2,8}$'),
 tahun smallint NOT NULL CHECK(tahun BETWEEN 1 AND 9999),terakhir bigint NOT NULL CHECK(terakhir>0),
 PRIMARY KEY(perusahaan_id,mesin,tahun)
);
CREATE TABLE lajur.nomor_jurnal37(
 perusahaan_id uuid NOT NULL,jurnal_id uuid NOT NULL,nomor text NOT NULL,
 mesin text NOT NULL CHECK(mesin~'^[A-Z]{2,8}$'),tahun smallint NOT NULL CHECK(tahun BETWEEN 1 AND 9999),
 urutan bigint NOT NULL CHECK(urutan>0),peristiwa_id uuid NOT NULL,kaki text NOT NULL CHECK(length(kaki) BETWEEN 1 AND 32),
 asal_jurnal uuid,backfill boolean NOT NULL,diberi_pada timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,jurnal_id),UNIQUE(perusahaan_id,nomor),UNIQUE(perusahaan_id,mesin,tahun,urutan),
 FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),
 FOREIGN KEY(asal_jurnal,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK(nomor='LJ-'||mesin||'-'||tahun::text||'-'||lpad(urutan::text,greatest(6,length(urutan::text)),'0')),
 CHECK(asal_jurnal IS NULL OR asal_jurnal<>jurnal_id)
);
CREATE TABLE lajur.antrean_nomor_jurnal37(
 perusahaan_id uuid NOT NULL,jurnal_id uuid NOT NULL,transaksi xid8 NOT NULL DEFAULT pg_current_xact_id(),
 PRIMARY KEY(perusahaan_id,jurnal_id,transaksi),
 FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id)
);
DO $scope$
DECLARE n text;
BEGIN
 FOREACH n IN ARRAY ARRAY['urut_nomor_jurnal37','nomor_jurnal37','antrean_nomor_jurnal37'] LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity',n);
 END LOOP;
END $scope$;
GRANT SELECT ON lajur.nomor_jurnal37 TO lajur_pilot_a,lajur_pilot_b;
CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.nomor_jurnal37
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();

CREATE FUNCTION lajur._sumber_nomor_jurnal37(p_perusahaan uuid,p_jurnal uuid)
RETURNS TABLE(mesin text,peristiwa_id uuid,kaki text,asal_jurnal uuid)
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE n integer;
BEGIN
 SELECT count(*) INTO n FROM (
 SELECT 'BT'::text mesin,b.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.biaya_terutang b  WHERE b.perusahaan_id=p_perusahaan AND b.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BBT'::text mesin,p.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.pembayaran_biaya_terutang p  WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BT'::text mesin,p.biaya_id peristiwa_id,'balik' kaki,b.jurnal_id asal_jurnal FROM lajur.pembalikan_biaya_terutang p JOIN lajur.biaya_terutang b ON(b.perusahaan_id,b.id)=(p.perusahaan_id,p.biaya_id) WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BY'::text mesin,p.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.posting_dokumen_biaya p  WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BY'::text mesin,k.id peristiwa_id,'koreksi' kaki,p.jurnal_id asal_jurnal FROM lajur.koreksi_dokumen_biaya k JOIN lajur.posting_dokumen_biaya p ON(p.perusahaan_id,p.id)=(k.perusahaan_id,k.asal_id) WHERE k.perusahaan_id=p_perusahaan AND k.jurnal_pembalik=p_jurnal AND (true)
 UNION ALL
 SELECT 'BBY'::text mesin,p.jurnal_id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.pembayaran_item_biaya p  WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BBY'::text mesin,k.jurnal_id peristiwa_id,'balik' kaki,k.pembayaran_id asal_jurnal FROM lajur.koreksi_pembayaran_item k  WHERE k.perusahaan_id=p_perusahaan AND k.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'HBY'::text mesin,x.penghapusan_id peristiwa_id,'hapus-'||x.jenis kaki,x.asal_id asal_jurnal FROM lajur.jurnal_penghapusan_biaya x  WHERE x.perusahaan_id=p_perusahaan AND x.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FJ'::text mesin,f.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.faktur_jasa f  WHERE f.perusahaan_id=p_perusahaan AND f.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'TFJ'::text mesin,r.jurnal_id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.terima_faktur_jasa r  WHERE r.perusahaan_id=p_perusahaan AND r.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'TFJ'::text mesin,k.id peristiwa_id,'koreksi' kaki,k.asal_id asal_jurnal FROM lajur.koreksi_penerimaan_jasa k  WHERE k.perusahaan_id=p_perusahaan AND k.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FJ'::text mesin,k.id peristiwa_id,'koreksi' kaki,f.jurnal_id asal_jurnal FROM lajur.koreksi_faktur_jasa k JOIN lajur.faktur_jasa f ON(f.perusahaan_id,f.id)=(k.perusahaan_id,k.asal_id) WHERE k.perusahaan_id=p_perusahaan AND k.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FJ'::text mesin,h.id peristiwa_id,'hapus' kaki,f.jurnal_id asal_jurnal FROM lajur.penghapusan_faktur_jasa h JOIN lajur.faktur_jasa f ON(f.perusahaan_id,f.id)=(h.perusahaan_id,h.asal_id) WHERE h.perusahaan_id=p_perusahaan AND h.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'SA'::text mesin,s.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.saldo_awal_stok s  WHERE s.perusahaan_id=p_perusahaan AND s.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'SA'::text mesin,s.id peristiwa_id,'koreksi' kaki,p.jurnal_id asal_jurnal FROM lajur.saldo_awal_stok s JOIN lajur.saldo_awal_stok p ON(p.perusahaan_id,p.id)=(s.perusahaan_id,s.asal_id) WHERE s.perusahaan_id=p_perusahaan AND s.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'PB'::text mesin,p.id peristiwa_id,CASE WHEN p.jenis='balik' THEN 'balik' ELSE 'catat' END kaki,b.jurnal_id asal_jurnal FROM lajur.pembelian_barang_stok p LEFT JOIN lajur.pembelian_barang_stok b ON(b.perusahaan_id,b.id)=(p.perusahaan_id,p.asal_id) WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BPB'::text mesin,p.id peristiwa_id,CASE WHEN p.jenis='balik' THEN 'balik' ELSE 'catat' END kaki,b.jurnal_id asal_jurnal FROM lajur.pembayaran_pembelian p LEFT JOIN lajur.pembayaran_pembelian b ON(b.perusahaan_id,b.id)=(p.perusahaan_id,p.asal_id) WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'KP'::text mesin,k.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.konversi_produk k  WHERE k.perusahaan_id=p_perusahaan AND k.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'KP'::text mesin,x.id peristiwa_id,x.jenis kaki,k.jurnal_id asal_jurnal FROM lajur.koreksi_konversi_produk x JOIN lajur.konversi_produk k ON(k.perusahaan_id,k.id)=(x.perusahaan_id,x.asal_id) WHERE x.perusahaan_id=p_perusahaan AND x.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FB'::text mesin,f.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.faktur_barang_stok f  WHERE f.perusahaan_id=p_perusahaan AND f.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'JUB'::text mesin,m.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.jurnal_manual m  WHERE m.perusahaan_id=p_perusahaan AND m.jurnal_id=p_jurnal AND (EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')))
 UNION ALL
 SELECT 'JUB'::text mesin,m.id peristiwa_id,CASE WHEN m.aksi='hapus' THEN 'hapus' ELSE 'koreksi' END kaki,p.jurnal_id asal_jurnal FROM lajur.jurnal_manual m JOIN lajur.jurnal_manual p ON(p.perusahaan_id,p.id)=(m.perusahaan_id,m.asal_id) WHERE m.perusahaan_id=p_perusahaan AND m.pembalik_id=p_jurnal AND (EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')))
 UNION ALL
 SELECT 'JU'::text mesin,m.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.jurnal_manual m  WHERE m.perusahaan_id=p_perusahaan AND m.jurnal_id=p_jurnal AND (NOT EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')))
 UNION ALL
 SELECT 'JU'::text mesin,m.id peristiwa_id,CASE WHEN m.aksi='hapus' THEN 'hapus' ELSE 'koreksi' END kaki,p.jurnal_id asal_jurnal FROM lajur.jurnal_manual m JOIN lajur.jurnal_manual p ON(p.perusahaan_id,p.id)=(m.perusahaan_id,m.asal_id) WHERE m.perusahaan_id=p_perusahaan AND m.pembalik_id=p_jurnal AND (NOT EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')))
 ) s;
 IF n>1 THEN RAISE EXCEPTION 'Satu jurnal terhubung pada beberapa peristiwa yang tidak konsisten';END IF;
 IF n=0 THEN RETURN QUERY SELECT 'LAMA'::text,p_jurnal,'catat'::text,NULL::uuid;ELSE
 RETURN QUERY
 SELECT 'BT'::text mesin,b.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.biaya_terutang b  WHERE b.perusahaan_id=p_perusahaan AND b.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BBT'::text mesin,p.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.pembayaran_biaya_terutang p  WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BT'::text mesin,p.biaya_id peristiwa_id,'balik' kaki,b.jurnal_id asal_jurnal FROM lajur.pembalikan_biaya_terutang p JOIN lajur.biaya_terutang b ON(b.perusahaan_id,b.id)=(p.perusahaan_id,p.biaya_id) WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BY'::text mesin,p.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.posting_dokumen_biaya p  WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BY'::text mesin,k.id peristiwa_id,'koreksi' kaki,p.jurnal_id asal_jurnal FROM lajur.koreksi_dokumen_biaya k JOIN lajur.posting_dokumen_biaya p ON(p.perusahaan_id,p.id)=(k.perusahaan_id,k.asal_id) WHERE k.perusahaan_id=p_perusahaan AND k.jurnal_pembalik=p_jurnal AND (true)
 UNION ALL
 SELECT 'BBY'::text mesin,p.jurnal_id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.pembayaran_item_biaya p  WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BBY'::text mesin,k.jurnal_id peristiwa_id,'balik' kaki,k.pembayaran_id asal_jurnal FROM lajur.koreksi_pembayaran_item k  WHERE k.perusahaan_id=p_perusahaan AND k.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'HBY'::text mesin,x.penghapusan_id peristiwa_id,'hapus-'||x.jenis kaki,x.asal_id asal_jurnal FROM lajur.jurnal_penghapusan_biaya x  WHERE x.perusahaan_id=p_perusahaan AND x.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FJ'::text mesin,f.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.faktur_jasa f  WHERE f.perusahaan_id=p_perusahaan AND f.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'TFJ'::text mesin,r.jurnal_id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.terima_faktur_jasa r  WHERE r.perusahaan_id=p_perusahaan AND r.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'TFJ'::text mesin,k.id peristiwa_id,'koreksi' kaki,k.asal_id asal_jurnal FROM lajur.koreksi_penerimaan_jasa k  WHERE k.perusahaan_id=p_perusahaan AND k.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FJ'::text mesin,k.id peristiwa_id,'koreksi' kaki,f.jurnal_id asal_jurnal FROM lajur.koreksi_faktur_jasa k JOIN lajur.faktur_jasa f ON(f.perusahaan_id,f.id)=(k.perusahaan_id,k.asal_id) WHERE k.perusahaan_id=p_perusahaan AND k.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FJ'::text mesin,h.id peristiwa_id,'hapus' kaki,f.jurnal_id asal_jurnal FROM lajur.penghapusan_faktur_jasa h JOIN lajur.faktur_jasa f ON(f.perusahaan_id,f.id)=(h.perusahaan_id,h.asal_id) WHERE h.perusahaan_id=p_perusahaan AND h.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'SA'::text mesin,s.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.saldo_awal_stok s  WHERE s.perusahaan_id=p_perusahaan AND s.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'SA'::text mesin,s.id peristiwa_id,'koreksi' kaki,p.jurnal_id asal_jurnal FROM lajur.saldo_awal_stok s JOIN lajur.saldo_awal_stok p ON(p.perusahaan_id,p.id)=(s.perusahaan_id,s.asal_id) WHERE s.perusahaan_id=p_perusahaan AND s.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'PB'::text mesin,p.id peristiwa_id,CASE WHEN p.jenis='balik' THEN 'balik' ELSE 'catat' END kaki,b.jurnal_id asal_jurnal FROM lajur.pembelian_barang_stok p LEFT JOIN lajur.pembelian_barang_stok b ON(b.perusahaan_id,b.id)=(p.perusahaan_id,p.asal_id) WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BPB'::text mesin,p.id peristiwa_id,CASE WHEN p.jenis='balik' THEN 'balik' ELSE 'catat' END kaki,b.jurnal_id asal_jurnal FROM lajur.pembayaran_pembelian p LEFT JOIN lajur.pembayaran_pembelian b ON(b.perusahaan_id,b.id)=(p.perusahaan_id,p.asal_id) WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'KP'::text mesin,k.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.konversi_produk k  WHERE k.perusahaan_id=p_perusahaan AND k.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'KP'::text mesin,x.id peristiwa_id,x.jenis kaki,k.jurnal_id asal_jurnal FROM lajur.koreksi_konversi_produk x JOIN lajur.konversi_produk k ON(k.perusahaan_id,k.id)=(x.perusahaan_id,x.asal_id) WHERE x.perusahaan_id=p_perusahaan AND x.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FB'::text mesin,f.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.faktur_barang_stok f  WHERE f.perusahaan_id=p_perusahaan AND f.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'JUB'::text mesin,m.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.jurnal_manual m  WHERE m.perusahaan_id=p_perusahaan AND m.jurnal_id=p_jurnal AND (EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')))
 UNION ALL
 SELECT 'JUB'::text mesin,m.id peristiwa_id,CASE WHEN m.aksi='hapus' THEN 'hapus' ELSE 'koreksi' END kaki,p.jurnal_id asal_jurnal FROM lajur.jurnal_manual m JOIN lajur.jurnal_manual p ON(p.perusahaan_id,p.id)=(m.perusahaan_id,m.asal_id) WHERE m.perusahaan_id=p_perusahaan AND m.pembalik_id=p_jurnal AND (EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')))
 UNION ALL
 SELECT 'JU'::text mesin,m.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.jurnal_manual m  WHERE m.perusahaan_id=p_perusahaan AND m.jurnal_id=p_jurnal AND (NOT EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')))
 UNION ALL
 SELECT 'JU'::text mesin,m.id peristiwa_id,CASE WHEN m.aksi='hapus' THEN 'hapus' ELSE 'koreksi' END kaki,p.jurnal_id asal_jurnal FROM lajur.jurnal_manual m JOIN lajur.jurnal_manual p ON(p.perusahaan_id,p.id)=(m.perusahaan_id,m.asal_id) WHERE m.perusahaan_id=p_perusahaan AND m.pembalik_id=p_jurnal AND (NOT EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')));
 END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._sumber_nomor_jurnal37(uuid,uuid) FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;

CREATE FUNCTION lajur._alokasi_nomor_jurnal37(p_perusahaan uuid,p_jurnal uuid,p_backfill boolean)
RETURNS text LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE s record;j lajur.jurnal%ROWTYPE;e lajur.nomor_jurnal37%ROWTYPE;n bigint;yr smallint;result text;
BEGIN
 SELECT * INTO STRICT j FROM lajur.jurnal WHERE(perusahaan_id,id)=(p_perusahaan,p_jurnal);
 SELECT * INTO STRICT s FROM lajur._sumber_nomor_jurnal37(p_perusahaan,p_jurnal);
 SELECT * INTO e FROM lajur.nomor_jurnal37 WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal);
 IF FOUND THEN
  IF(e.mesin,e.peristiwa_id,e.kaki,e.asal_jurnal) IS DISTINCT FROM(s.mesin,s.peristiwa_id,s.kaki,s.asal_jurnal) THEN
   RAISE EXCEPTION 'Hubungan sumber nomor jurnal yang telah diberikan tidak boleh berubah';END IF;
  RETURN e.nomor;
 END IF;
 yr:=extract(year FROM j.tanggal)::smallint;
 -- Serialize journal identities per company; source business locks are never acquired here.
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/nomor-jurnal37/'||p_perusahaan::text,0));
 SELECT * INTO e FROM lajur.nomor_jurnal37 WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal);
 IF FOUND THEN
  IF(e.mesin,e.peristiwa_id,e.kaki,e.asal_jurnal) IS DISTINCT FROM(s.mesin,s.peristiwa_id,s.kaki,s.asal_jurnal) THEN
   RAISE EXCEPTION 'Hubungan sumber nomor jurnal yang telah diberikan tidak boleh berubah';END IF;
  RETURN e.nomor;
 END IF;
 INSERT INTO lajur.urut_nomor_jurnal37 AS c(perusahaan_id,mesin,tahun,terakhir) VALUES(p_perusahaan,s.mesin,yr,1)
 ON CONFLICT(perusahaan_id,mesin,tahun) DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO n;
 result:='LJ-'||s.mesin||'-'||yr::text||'-'||lpad(n::text,greatest(6,length(n::text)),'0');
 INSERT INTO lajur.nomor_jurnal37(perusahaan_id,jurnal_id,nomor,mesin,tahun,urutan,peristiwa_id,kaki,asal_jurnal,backfill)
 VALUES(p_perusahaan,p_jurnal,result,s.mesin,yr,n,s.peristiwa_id,s.kaki,s.asal_jurnal,p_backfill);
 RETURN result;
END $$;
REVOKE ALL ON FUNCTION lajur._alokasi_nomor_jurnal37(uuid,uuid,boolean) FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;

CREATE FUNCTION lajur._antre_nomor_jurnal37(p_jurnal uuid) RETURNS void
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE t uuid;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 IF p_jurnal IS NULL OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id)=(t,p_jurnal)) THEN
 RAISE EXCEPTION 'Jurnal tidak tersedia untuk penomoran';END IF;
 -- A caller may have SET ALL or this named constraint IMMEDIATE before a public writer.
 -- Restore deferral inside the server call, before headers are appended by its source module.
 SET CONSTRAINTS lajur.nomor_jurnal37_selesai DEFERRED;
 INSERT INTO lajur.antrean_nomor_jurnal37(perusahaan_id,jurnal_id) VALUES(t,p_jurnal) ON CONFLICT DO NOTHING;
END $$;
REVOKE ALL ON FUNCTION lajur._antre_nomor_jurnal37(uuid) FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;

CREATE FUNCTION lajur._selesaikan_nomor_jurnal37() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER VOLATILE SET search_path=pg_catalog AS $$
BEGIN
 IF NEW.transaksi<>pg_current_xact_id() THEN RAISE EXCEPTION 'Antrean nomor berasal dari transaksi lain';END IF;
 PERFORM lajur._alokasi_nomor_jurnal37(NEW.perusahaan_id,NEW.jurnal_id,false);
 DELETE FROM lajur.antrean_nomor_jurnal37 WHERE(perusahaan_id,jurnal_id,transaksi)=(NEW.perusahaan_id,NEW.jurnal_id,NEW.transaksi);
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur._selesaikan_nomor_jurnal37() FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;
CREATE CONSTRAINT TRIGGER nomor_jurnal37_selesai AFTER INSERT ON lajur.antrean_nomor_jurnal37
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._selesaikan_nomor_jurnal37();

-- Preserve the exact proven body and public OID/ACL, rather than renaming a dependency.
DO $clone$
DECLARE def text;
BEGIN
 def:=pg_get_functiondef('lajur.posting_draf(uuid,integer,date,uuid)'::regprocedure);
 IF strpos(def,'CREATE OR REPLACE FUNCTION lajur.posting_draf(')<>1 THEN RAISE EXCEPTION 'Signature inti posting berbeda';END IF;
 EXECUTE replace(def,'CREATE OR REPLACE FUNCTION lajur.posting_draf(','CREATE FUNCTION lajur._posting_draf_inti16_37(');
 def:=pg_get_functiondef('lajur.jalankan_jurnal_berulang36(uuid,integer,integer,uuid)'::regprocedure);
 IF strpos(def,'CREATE OR REPLACE FUNCTION lajur.jalankan_jurnal_berulang36(')<>1 THEN RAISE EXCEPTION 'Signature pelaksanaan berbeda';END IF;
 EXECUTE replace(def,'CREATE OR REPLACE FUNCTION lajur.jalankan_jurnal_berulang36(','CREATE FUNCTION lajur._jalankan_berulang_inti36_37(');
END $clone$;
REVOKE ALL ON FUNCTION lajur._posting_draf_inti16_37(uuid,integer,date,uuid),lajur._jalankan_berulang_inti36_37(uuid,integer,integer,uuid)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;
CREATE OR REPLACE FUNCTION lajur.posting_draf(p_draf uuid,p_revisi integer,p_tanggal date,p_kunci uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER VOLATILE SET search_path=pg_catalog AS $$
DECLARE j uuid;
BEGIN
 j:=lajur._posting_draf_inti16_37(p_draf,p_revisi,p_tanggal,p_kunci);
 PERFORM lajur._antre_nomor_jurnal37(j);
 RETURN j;
END $$;
CREATE OR REPLACE FUNCTION lajur.jalankan_jurnal_berulang36(p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER VOLATILE SET search_path=pg_catalog AS $$
DECLARE result jsonb;root uuid;j record;t uuid;
BEGIN
 result:=lajur._jalankan_berulang_inti36_37(p_akar,p_versi,p_ordinal,p_key);
 IF result->>'jenis'='berhasil' AND result->>'jurnal' IS NOT NULL THEN
  root:=(result->>'jurnal')::uuid;SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
  FOR j IN SELECT m.jurnal_id id FROM lajur.jurnal_manual m WHERE(m.perusahaan_id,m.akar_id)=(t,root) AND m.jurnal_id IS NOT NULL
   UNION SELECT m.pembalik_id FROM lajur.jurnal_manual m WHERE(m.perusahaan_id,m.akar_id)=(t,root) AND m.pembalik_id IS NOT NULL
   ORDER BY 1 LOOP
   PERFORM lajur._antre_nomor_jurnal37(j.id);
  END LOOP;
 END IF;
 RETURN result;
END $$;
-- Public permissions/OIDs intentionally survive CREATE OR REPLACE unchanged.

CREATE FUNCTION lajur.registri_nomor_jurnal37() RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0037_nomor_jurnal'
$$;
REVOKE ALL ON FUNCTION lajur.registri_nomor_jurnal37() FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.registri_nomor_jurnal37() TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
