-- Shared nonposting procurement67 preview. No mutation, row/advisory lock,
-- register, posting, stock, request claim or number allocation is permitted here.
-- The release owner assembles this fragment after the canonical goods helpers.

CREATE FUNCTION lajur._tujuan_dokumen_pengadaan67(t uuid,p_doc uuid)
RETURNS text LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE first_snapshot jsonb;
BEGIN
 IF t IS NULL OR p_doc IS NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas perusahaan dan dokumen wajib';
 END IF;
 SELECT v.snapshot INTO first_snapshot
 FROM lajur.dokumen_pembelian65 d
 JOIN lajur.versi_dokumen_pembelian65 v
  ON(v.perusahaan_id,v.dokumen_id,v.revisi)=(d.perusahaan_id,d.id,1)
 WHERE(d.perusahaan_id,d.id)=(t,p_doc);
 IF NOT FOUND OR jsonb_typeof(first_snapshot)IS DISTINCT FROM'object'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen atau versi awal tidak tersedia';
 END IF;
 -- Absence alone denotes the unchanged legacy asset contract. JSON null,
 -- an explicit alternative value or a malformed marker must never default.
 IF NOT(first_snapshot?'tujuan')THEN RETURN'aset';END IF;
 IF jsonb_typeof(first_snapshot->'tujuan')IS DISTINCT FROM'string'
 OR first_snapshot->>'tujuan'IS DISTINCT FROM'stok'THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Tujuan versi awal dokumen tidak sah';
 END IF;
 RETURN'stok';
END $$;
REVOKE ALL ON FUNCTION lajur._tujuan_dokumen_pengadaan67(uuid,uuid)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_dokumen_pengadaan67(p_id uuid,p_rev integer,p_jenis text,p_raw jsonb,p_sumber uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;root lajur.dokumen_pembelian65%ROWTYPE;
 prior lajur.versi_dokumen_pembelian65%ROWTYPE;src lajur.versi_dokumen_pembelian65%ROWTYPE;
 isi jsonb;snap jsonb;
BEGIN
 -- The same human/admin context as document65; automation cannot use this
 -- entry point. Preview deliberately omits the write-transaction/lock gate.
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_id IS NULL OR p_rev IS NULL OR p_rev NOT BETWEEN 0 AND 2147483646
 OR p_jenis IS NULL OR p_jenis NOT IN('penawaran','pesanan')
 OR jsonb_typeof(p_raw)IS DISTINCT FROM'object'
 OR(p_sumber IS NOT NULL AND(p_rev<>0 OR p_jenis<>'pesanan'))THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa jenis, revisi dan sumber dokumen barang';
 END IF;
 IF p_raw?'_pratinjau'THEN
  IF jsonb_typeof(p_raw->'_pratinjau')IS DISTINCT FROM'string'
  OR p_raw->>'_pratinjau'!~'^[0-9a-f]{64}$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pratinjau tidak sah';
  END IF;
  p_raw:=p_raw-'_pratinjau';
 END IF;

 SELECT * INTO root FROM lajur.dokumen_pembelian65
 WHERE(perusahaan_id,id)=(t,p_id);
 IF FOUND THEN
  IF root.jenis<>p_jenis OR lajur._tujuan_dokumen_pengadaan67(t,p_id)<>'stok'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jenis atau tujuan dokumen berbeda';
  END IF;
 END IF;
 SELECT * INTO prior FROM lajur.versi_dokumen_pembelian65
 WHERE(perusahaan_id,dokumen_id)=(t,p_id)ORDER BY revisi DESC LIMIT 1;
 IF coalesce(prior.revisi,0)<>p_rev
 OR(root.id IS NOT NULL AND prior.id IS NULL)
 OR prior.status IN('dihapus','dibatalkan')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sudah berubah atau ditutup; buka versi terbaru';
 END IF;
 IF p_rev>0 AND(
  EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_id))
  OR EXISTS(SELECT FROM lajur.penerimaan_pembelian65 x
   WHERE(x.perusahaan_id,x.dokumen_id)=(t,p_id)AND x.status='diterima'
   AND x.revisi=(SELECT max(z.revisi)FROM lajur.penerimaan_pembelian65 z
    WHERE(z.perusahaan_id,z.dokumen_id)=(t,p_id)))
  OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 x
   WHERE(x.perusahaan_id,x.dokumen_id)=(t,p_id)AND x.jenis<>'balik'
   AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 z
    WHERE(z.perusahaan_id,z.asal_id)=(t,x.id))))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen memiliki aktivitas lanjutan; koreksi sumber terlebih dahulu';
 END IF;
 IF EXISTS(SELECT FROM lajur.asal_pesanan_pembelian65
  WHERE(perusahaan_id,penawaran_id)=(t,p_id))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan sudah dibuat; sumber Penawaran tetap. Buka Pesanan terkait';
 END IF;

 IF p_sumber IS NOT NULL THEN
  IF p_raw?'item'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemesanan sebagian belum tersedia; konversi hanya seluruh baris Penawaran';
  END IF;
  IF NOT(p_raw?&ARRAY['tujuan','tanggal','referensi'])
  OR p_raw-ARRAY['tujuan','tanggal','referensi']::text[]<>'{}'::jsonb
  OR p_raw->>'tujuan'IS DISTINCT FROM'stok'
  OR EXISTS(SELECT FROM jsonb_each(p_raw)x WHERE jsonb_typeof(x.value)<>'string')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tujuan, tanggal dan referensi Pesanan';
  END IF;
  SELECT * INTO STRICT src FROM lajur.versi_dokumen_pembelian65
  WHERE(perusahaan_id,id)=(t,p_sumber);
  IF src.dokumen_id=p_id OR src.status<>'disetujui'
  OR lajur._tujuan_dokumen_pengadaan67(t,src.dokumen_id)<>'stok'
  OR NOT EXISTS(SELECT FROM lajur.dokumen_pembelian65
   WHERE(perusahaan_id,id,jenis)=(t,src.dokumen_id,'penawaran'))
  OR src.revisi<>(SELECT max(revisi)FROM lajur.versi_dokumen_pembelian65
   WHERE(perusahaan_id,dokumen_id)=(t,src.dokumen_id))
  OR EXISTS(SELECT FROM lajur.asal_pesanan_pembelian65
   WHERE(perusahaan_id,penawaran_id)=(t,src.dokumen_id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber belum disetujui, sudah berubah atau sudah dipesan';
  END IF;
  isi:=lajur._isian_barang_pengadaan67(src.snapshot->'isian'||jsonb_build_object(
   'tanggal',p_raw->>'tanggal','referensi',p_raw->>'referensi','berlaku_sampai',''));
  IF(isi->>'tanggal')::date<src.tanggal
  OR(nullif(src.snapshot->'isian'->>'berlaku_sampai','')IS NOT NULL
   AND(isi->>'tanggal')::date>(src.snapshot->'isian'->>'berlaku_sampai')::date)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal Pesanan di luar tanggal dan masa berlaku Penawaran';
  END IF;
  IF NOT EXISTS(SELECT FROM lajur.kontak
   WHERE(perusahaan_id,id)=(t,src.pemasok_id)AND aktif AND'pemasok'=ANY(tipe))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok sumber tidak lagi aktif untuk Pesanan';
  END IF;
  IF EXISTS(SELECT FROM jsonb_array_elements(src.snapshot->'isian'->'item')x
   WHERE NOT EXISTS(SELECT FROM lajur.produk p
    WHERE(p.perusahaan_id,p.id)=(t,(x->>'produk')::uuid)
    AND p.aktif AND p.jenis='barang'AND p.dibeli))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Produk sumber harus tetap aktif dan boleh dibeli pada perusahaan ini';
  END IF;
  -- Copy the approved commercial/physical/tax snapshot without resolving
  -- current product revision, conversion ratio or tax version again.
  RETURN src.snapshot||jsonb_build_object('isian',isi,'asal_penawaran',jsonb_build_object(
   'id',src.dokumen_id,'versi',src.id,'revisi',src.revisi,'snapshot',src.snapshot));
 END IF;

 isi:=lajur._isian_barang_pengadaan67(p_raw);
 snap:=lajur._snapshot_barang_pengadaan67(t,isi,CASE WHEN prior.snapshot?'asal_penawaran'THEN prior.snapshot ELSE NULL END);
 IF prior.snapshot?'asal_penawaran'THEN
  IF isi->>'pemasok'IS DISTINCT FROM prior.snapshot->'asal_penawaran'->'snapshot'->'isian'->>'pemasok'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok Pesanan bersumber harus sama dengan Penawaran yang disetujui';
  END IF;
  snap:=snap||jsonb_build_object('asal_penawaran',prior.snapshot->'asal_penawaran');
 END IF;
 RETURN snap;
END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_dokumen_pengadaan67(uuid,integer,text,jsonb,uuid)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.pratinjau_dokumen_pengadaan67(uuid,integer,text,jsonb,uuid)
 TO lajur_pilot_a,lajur_pilot_b;
