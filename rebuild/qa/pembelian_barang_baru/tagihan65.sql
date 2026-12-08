-- Typed source registry for the EXISTING payment27 engine. No second payment table/writer.
-- Every old stock invoice keeps its ID; this adds referential metadata only.
CREATE TABLE lajur.tagihan_pembelian65(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,jenis text NOT NULL CHECK(jenis IN('stok','aset')),
 stok_id uuid,aset_dokumen_id uuid,
 PRIMARY KEY(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,stok_id)REFERENCES lajur.pembelian_barang_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,aset_dokumen_id)REFERENCES lajur.dokumen_pembelian65(perusahaan_id,id),
 CHECK((jenis='stok'AND stok_id IS NOT NULL AND stok_id=id AND aset_dokumen_id IS NULL)
 OR(jenis='aset'AND aset_dokumen_id IS NOT NULL AND aset_dokumen_id=id AND stok_id IS NULL))
);
ALTER TABLE lajur.tagihan_pembelian65 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.tagihan_pembelian65 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.tagihan_pembelian65 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
REVOKE ALL ON lajur.tagihan_pembelian65 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
GRANT SELECT ON lajur.tagihan_pembelian65 TO lajur_pilot_a,lajur_pilot_b;
CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.tagihan_pembelian65
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
-- Install-only reference backfill must cover all tenants, never the caller's RLS subset.
SET LOCAL ROLE postgres;
INSERT INTO lajur.tagihan_pembelian65 SELECT perusahaan_id,id,'stok',id,NULL FROM lajur.pembelian_barang_stok;
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur.daftarkan_tagihan_pembelian65()RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF TG_TABLE_NAME='pembelian_barang_stok'THEN
  INSERT INTO lajur.tagihan_pembelian65 VALUES(NEW.perusahaan_id,NEW.id,'stok',NEW.id,NULL);
 ELSIF TG_TABLE_NAME='peristiwa_pembelian_aset65'AND NEW.jenis='akui'THEN
  INSERT INTO lajur.tagihan_pembelian65 VALUES(NEW.perusahaan_id,NEW.dokumen_id,'aset',NULL,NEW.dokumen_id)ON CONFLICT(perusahaan_id,id)DO NOTHING;
  IF NOT EXISTS(SELECT FROM lajur.tagihan_pembelian65 WHERE(perusahaan_id,id,jenis,aset_dokumen_id)=(NEW.perusahaan_id,NEW.dokumen_id,'aset',NEW.dokumen_id))THEN
   RAISE EXCEPTION USING ERRCODE='23505',MESSAGE='Identitas sumber tagihan telah digunakan sumber lain';END IF;
 ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber pendaftaran tagihan tidak dikenal';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.daftarkan_tagihan_pembelian65()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE TRIGGER sumber_tagihan65 AFTER INSERT ON lajur.pembelian_barang_stok FOR EACH ROW EXECUTE FUNCTION lajur.daftarkan_tagihan_pembelian65();
CREATE TRIGGER sumber_tagihan65 AFTER INSERT ON lajur.peristiwa_pembelian_aset65 FOR EACH ROW WHEN(NEW.jenis='akui')EXECUTE FUNCTION lajur.daftarkan_tagihan_pembelian65();
DO $fk65$DECLARE n text;BEGIN
 SELECT conname INTO STRICT n FROM pg_constraint WHERE conrelid='lajur.pembayaran_pembelian'::regclass
 AND confrelid='lajur.pembelian_barang_stok'::regclass AND contype='f'
 AND pg_get_constraintdef(oid,true)='FOREIGN KEY (perusahaan_id, tagihan_id) REFERENCES lajur.pembelian_barang_stok(perusahaan_id, id)';
 EXECUTE format('ALTER TABLE lajur.pembayaran_pembelian DROP CONSTRAINT %I',n);
END $fk65$;
ALTER TABLE lajur.pembayaran_pembelian ADD CONSTRAINT sumber_tagihan65 FOREIGN KEY(perusahaan_id,tagihan_id)REFERENCES lajur.tagihan_pembelian65(perusahaan_id,id);

CREATE FUNCTION lajur._saldo_pembayaran_pembelian65(p_t uuid,p_tagihan uuid,p_kecuali uuid DEFAULT NULL)
RETURNS TABLE(dibayar numeric,histori text,jumlah_histori bigint)
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT coalesce(sum(CASE WHEN jenis='bayar'THEN jumlah::numeric ELSE-jumlah::numeric END),0),
 encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(id,jenis,asal_id,tanggal,akun_kas,jumlah)ORDER BY tanggal,id),'[]')::text,'UTF8')),'hex'),count(*)
 FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,tagihan_id)=(p_t,p_tagihan)AND(p_kecuali IS NULL OR id<>p_kecuali)
$$;
REVOKE ALL ON FUNCTION lajur._saldo_pembayaran_pembelian65(uuid,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._sumber_tagihan_pembelian65(p_t uuid,p_tagihan uuid)
RETURNS TABLE(id uuid,akar_id uuid,nomor text,total bigint,tanggal date,akun_utang text,snapshot jsonb,alokasi_dp bigint)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE r lajur.tagihan_pembelian65%ROWTYPE;h lajur.pembelian_barang_stok%ROWTYPE;v lajur.versi_dokumen_pembelian65%ROWTYPE;
 e lajur.peristiwa_pembelian_aset65%ROWTYPE;ds lajur.dokumen_pembelian65%ROWTYPE;allocated numeric;allocation_hash text;
BEGIN
 SELECT * INTO r FROM lajur.tagihan_pembelian65 x WHERE(x.perusahaan_id,x.id)=(p_t,p_tagihan);
 IF r.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF r.jenis='stok'THEN
  SELECT * INTO STRICT h FROM lajur.pembelian_barang_stok x WHERE(x.perusahaan_id,x.id)=(p_t,r.stok_id);
  IF h.jenis<>'masuk'OR EXISTS(SELECT FROM lajur.pembelian_barang_stok x WHERE(x.perusahaan_id,x.asal_id)=(p_t,h.id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan tagihan aktif; tagihan sudah dikoreksi atau dihapus';END IF;
  RETURN QUERY SELECT h.id,h.akar_id,h.nomor,h.total,h.tanggal,h.akun_utang,h.snapshot,0::bigint;
 ELSIF r.jenis='aset'THEN
  PERFORM lajur._kontrak_aset62();
  IF NOT EXISTS(SELECT FROM lajur._konteks_nonstok_kandidat()k WHERE k.perusahaan_id=p_t)THEN RAISE NO_DATA_FOUND;END IF;
  SELECT * INTO STRICT ds FROM lajur.dokumen_pembelian65 x WHERE(x.perusahaan_id,x.id)=(p_t,r.aset_dokumen_id);
  SELECT * INTO STRICT v FROM lajur.versi_dokumen_pembelian65 x WHERE(x.perusahaan_id,x.dokumen_id)=(p_t,ds.id)ORDER BY x.revisi DESC LIMIT 1;
  SELECT * INTO STRICT e FROM lajur.peristiwa_pembelian_aset65 x WHERE(x.perusahaan_id,x.dokumen_id,x.jenis)=(p_t,ds.id,'akui')
   AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(p_t,x.id));
  IF v.status<>'disetujui'OR e.jumlah<>(SELECT coalesce(sum(x.basis),0)FROM lajur.pengakuan_unit_pembelian65 x WHERE(x.perusahaan_id,x.peristiwa_id)=(p_t,e.id))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber pengakuan dan basis unit tagihan tidak sesuai';END IF;
  SELECT coalesce(sum(x.jumlah),0),encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(x.id,x.jumlah,x.dp_id)ORDER BY x.id),'[]')::text,'UTF8')),'hex')INTO allocated,allocation_hash
   FROM lajur.peristiwa_pembelian_aset65 x WHERE(x.perusahaan_id,x.dokumen_id,x.jenis)=(p_t,ds.id,'alokasi')
   AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(p_t,x.id));
  IF allocated<0 OR allocated>e.jumlah THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi DP tidak sesuai nilai tagihan';END IF;
  RETURN QUERY SELECT ds.id,ds.id,ds.nomor,e.jumlah,e.tanggal,e.snapshot->>'kredit',
   jsonb_build_object('pemasok',v.snapshot->'pemasok','sumber_tagihan65',jsonb_build_object('jenis','aset','versi',v.id,'pengakuan',e.id,
    'invoice_asli',e.snapshot->'data'->>'nomor_tagihan','tanggal_invoice',e.snapshot->'data'->>'tanggal_tagihan','alokasi_dp',allocated,'histori_alokasi',allocation_hash)),allocated::bigint;
 ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jenis sumber tagihan tidak didukung';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._sumber_tagihan_pembelian65(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._kunci_sumber_tagihan_pembelian65(p_t uuid,p_tagihan uuid)RETURNS void
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$DECLARE r lajur.tagihan_pembelian65%ROWTYPE;BEGIN
 SELECT * INTO STRICT r FROM lajur.tagihan_pembelian65 WHERE(perusahaan_id,id)=(p_t,p_tagihan);
 IF r.jenis='aset'THEN
  -- Allocation, recognition/reversal and payment share this exact document lock.
  PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||p_t::text||'/'||p_tagihan::text,0));
 END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_sumber_tagihan_pembelian65(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
