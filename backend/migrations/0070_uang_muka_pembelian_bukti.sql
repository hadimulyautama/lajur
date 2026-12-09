-- Deferred lineage proof: metadata is an immutable bridge, never another
-- financial source. The underlying event65 and canonical journal stay primary.
CREATE FUNCTION lajur.jaga_bukti_uang70()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;actor uuid;po uuid;v lajur.versi_uang_muka70%ROWTYPE;h lajur.dokumen_uang_muka70%ROWTYPE;
 prior lajur.versi_uang_muka70%ROWTYPE;dp lajur.versi_uang_muka70%ROWTYPE;dp_h lajur.dokumen_uang_muka70%ROWTYPE;
 posting lajur.peristiwa_pembelian_aset65%ROWTYPE;inverse lajur.peristiwa_pembelian_aset65%ROWTYPE;
 p jsonb;expected_kind text;incoming uuid;back uuid;expected_business text;facts jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,actor FROM lajur.konteks();
 IF NEW.perusahaan_id IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan bukti DP tidak sesuai';END IF;
 IF TG_TABLE_NAME='pembayaran_pembelian'THEN
  SELECT r.pesanan_id INTO po FROM lajur.dokumen_penyelesaian69 d JOIN lajur.penerimaan_barang68 r
   ON(r.perusahaan_id,r.id)=(d.perusahaan_id,d.penerimaan_id)WHERE(d.perusahaan_id,d.id,d.jenis)=(t,NEW.tagihan_id,'invoice');
  IF po IS NOT NULL THEN PERFORM lajur._saldo_barang_uang70(t,po);END IF;RETURN NEW;
 ELSIF TG_TABLE_NAME='versi_penyelesaian69' THEN
  IF NEW.revisi>1 AND EXISTS(SELECT FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,tagihan_id)=(t,NEW.dokumen_id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan dengan riwayat alokasi DP tidak dapat diubah atau dihapus';END IF;
  RETURN NEW;
 ELSIF TG_TABLE_NAME='peristiwa_pembelian_aset65'THEN
  IF NEW.snapshot->>'lingkup_pengadaan'IS DISTINCT FROM'dokumen_barang'THEN RETURN NEW;END IF;
  SELECT *INTO STRICT v FROM lajur.versi_uang_muka70 WHERE perusahaan_id=t AND(NEW.id=posting_event OR NEW.id=pembalik_event);
 ELSE SELECT NEW.*INTO v;END IF;
 SELECT *INTO STRICT h FROM lajur.dokumen_uang_muka70 WHERE(perusahaan_id,id)=(t,v.dokumen_id);
 p:=lajur._perintah_uang70(v.payload);
 IF(v.id,v.revisi,v.jenis,v.aksi,v.pengguna_id,v.prinsipal,v.prinsipal_oid)
 IS DISTINCT FROM((p->>'event_id')::uuid,(p->>'revision')::integer+1,p->>'kind',p->>'action',actor,session_user::name,(SELECT oid FROM pg_roles WHERE rolname=session_user))
 OR v.snapshot->'command'IS DISTINCT FROM(p-'fingerprint')OR v.snapshot->>'actor_id'IS DISTINCT FROM actor::text
 OR encode(sha256(convert_to(v.snapshot::text,'UTF8')),'hex')IS DISTINCT FROM p->>'fingerprint'
 OR(h.pesanan_id,h.pesanan_versi,h.pesanan_revisi)IS DISTINCT FROM((p->'source'->'order'->>'document_id')::uuid,
  (p->'source'->'order'->>'version_id')::uuid,(p->'source'->'order'->>'revision')::integer)
 OR(h.jenis,v.tanggal,v.jumlah)IS DISTINCT FROM(v.jenis,(v.snapshot->>'date')::date,(v.snapshot->>'amount_minor')::bigint)
 OR v.revisi<>(SELECT max(revisi)FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,dokumen_id)=(t,h.id))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti permintaan, aktor, versi atau pratinjau DP tidak sesuai';END IF;
 IF v.revisi>1 THEN
  SELECT *INTO STRICT prior FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,dokumen_id,revisi)=(t,h.id,v.revisi-1);
  IF prior.id<>v.asal_id OR prior.status<>'aktif'OR prior.payload->'source'IS DISTINCT FROM p->'source'THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rantai koreksi DP tidak sesuai';END IF;
 END IF;
 incoming:=lajur._kunci_anak_pembelian65(v.id,h.id,'posting70');back:=lajur._kunci_anak_pembelian65(v.id,h.id,'inverse70');
 IF v.posting_event IS NOT NULL THEN
  SELECT *INTO STRICT posting FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,id)=(t,v.posting_event);
  expected_kind:=CASE v.jenis WHEN'advance'THEN'dp'ELSE'alokasi'END;
  expected_business:='ump70/'||h.id::text||'/v'||v.revisi::text||'/'||expected_kind;
  IF(posting.id,posting.dokumen_id,posting.jenis,posting.tanggal,posting.jumlah,posting.pengguna_id,posting.jurnal_id,posting.permintaan_id,posting.bisnis)
  IS DISTINCT FROM(incoming,h.pesanan_id,expected_kind,v.tanggal,v.jumlah,v.pengguna_id,incoming,
   lajur._kunci_anak_pembelian65(v.permintaan_id,v.id,'posting70'),expected_business)
  OR posting.snapshot->>'lingkup_pengadaan'IS DISTINCT FROM'dokumen_barang'
  OR posting.snapshot->>'debit'IS DISTINCT FROM v.snapshot->>'debit'OR posting.snapshot->>'kredit'IS DISTINCT FROM v.snapshot->>'credit'
  OR posting.snapshot->'data'IS DISTINCT FROM(v.snapshot->'legacy_data'||jsonb_build_object('bukti',expected_business))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Posting DP tidak cocok dengan bukti dokumen';END IF;
 END IF;
 IF v.pembalik_event IS NOT NULL THEN
  SELECT *INTO STRICT inverse FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,id)=(t,v.pembalik_event);
  IF(inverse.id,inverse.dokumen_id,inverse.jenis,inverse.asal_id,inverse.tanggal,inverse.jumlah,inverse.pengguna_id,inverse.jurnal_id,inverse.permintaan_id)
  IS DISTINCT FROM(back,h.pesanan_id,'balik'::text,prior.posting_event,prior.tanggal,prior.jumlah,v.pengguna_id,back,
   lajur._kunci_anak_pembelian65(v.permintaan_id,v.id,'inverse70'))
  OR inverse.snapshot->>'lingkup_pengadaan'IS DISTINCT FROM'dokumen_barang'THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik DP tidak menunjuk posting versi sebelumnya';END IF;
 END IF;
 IF v.jenis='allocation'THEN
  SELECT *INTO STRICT dp FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,dokumen_id,revisi,id)=(t,v.dp_dokumen,v.dp_revisi,v.dp_versi);
  SELECT *INTO STRICT dp_h FROM lajur.dokumen_uang_muka70 WHERE(perusahaan_id,id)=(t,dp.dokumen_id);
  IF dp.jenis<>'advance'OR(dp_h.pesanan_id,dp_h.pesanan_versi)IS DISTINCT FROM(h.pesanan_id,h.pesanan_versi)
  OR(v.posting_event IS NOT NULL AND posting.dp_id IS DISTINCT FROM dp.posting_event)
  OR(v.dp_dokumen,v.dp_versi,v.dp_revisi,v.tagihan_id,v.tagihan_versi,v.tagihan_revisi)
  IS DISTINCT FROM((p->'source'->'advance'->>'document_id')::uuid,(p->'source'->'advance'->>'version_id')::uuid,(p->'source'->'advance'->>'revision')::integer,
   (p->'source'->'invoice'->>'document_id')::uuid,(p->'source'->'invoice'->>'version_id')::uuid,(p->'source'->'invoice'->>'revision')::integer)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hubungan alokasi, sumber DP dan tagihan tidak sesuai';END IF;
  facts:=lajur._sumber_invoice_uang70(t,v.tagihan_id,v.tagihan_versi);
  IF(facts->>'order_id')::uuid<>h.pesanan_id OR(facts->>'order_version_id')::uuid<>h.pesanan_versi THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi menunjuk Pesanan tagihan yang berbeda';END IF;
 END IF;
 PERFORM lajur._saldo_barang_uang70(t,h.pesanan_id);
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_bukti_uang70()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER bukti_uang70 AFTER INSERT ON lajur.versi_uang_muka70
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_bukti_uang70();
CREATE CONSTRAINT TRIGGER bukti_uang70 AFTER INSERT ON lajur.peristiwa_pembelian_aset65
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_bukti_uang70();
CREATE CONSTRAINT TRIGGER bukti_uang70 AFTER INSERT ON lajur.pembayaran_pembelian
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_bukti_uang70();
CREATE CONSTRAINT TRIGGER bukti_uang70 AFTER INSERT ON lajur.versi_penyelesaian69
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_bukti_uang70();
