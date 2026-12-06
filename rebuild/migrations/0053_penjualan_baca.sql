-- Read adapters only: every public call derives the tenant from the principal.
-- No writer grants/activation/marker here. Final release gate owns privileges.
CREATE FUNCTION lajur.posisi_tagihan47(p_akar uuid,p_versi integer DEFAULT NULL,p_cutoff date DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;e lajur.peristiwa_penjualan47%ROWTYPE;lim bigint;v jsonb;old lajur.faktur_barang_stok%ROWTYPE;BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF p_akar IS NULL OR p_versi<0 OR(p_cutoff IS NOT NULL AND p_cutoff NOT BETWEEN DATE'0001-01-01'AND DATE'9999-12-31')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi atau tanggal Tagihan tidak sah';END IF;
 IF p_versi IS NOT NULL AND p_cutoff IS NOT NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih versi historis atau tanggal laporan, bukan keduanya';END IF;
 IF p_versi IS NOT NULL THEN
  IF p_versi=0 THEN
   IF NOT EXISTS(SELECT FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(t,p_akar))THEN
    RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Versi Tagihan tidak tersedia';END IF;
   -- Original FB31 precedes this package's cash/return/correction history.
   lim:=0;
  ELSE
   SELECT * INTO e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id,jenis,revisi)=(t,p_akar,'tagihan',p_versi);
   IF e.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Versi Tagihan tidak tersedia';END IF;
   SELECT greatest(e.ordinal,coalesce(max(c.ordinal),e.ordinal))+1 INTO lim FROM lajur.komposisi_penjualan47 k
    JOIN lajur.peristiwa_penjualan47 c ON(c.perusahaan_id,c.id)=(k.perusahaan_id,k.anak_id)WHERE(k.perusahaan_id,k.induk_id)=(t,e.id);
  END IF;
 END IF;
 v:=lajur._saldo_piutang49(t,p_akar,p_cutoff,NULL,lim);
 IF e.id IS NULL AND p_versi IS NULL THEN
  SELECT * INTO e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id,jenis)=(t,p_akar,'tagihan')
  AND(p_cutoff IS NULL OR tanggal<=p_cutoff)ORDER BY revisi DESC LIMIT 1;
 END IF;
 IF (v->>'legacy')::boolean THEN SELECT * INTO STRICT old FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(t,p_akar);END IF;
 RETURN v||jsonb_build_object('historical',p_versi IS NOT NULL,'waktu',coalesce(e.waktu,old.waktu),'pengguna_id',coalesce(e.pengguna_id,old.pengguna_id),
  'editor_isian',lajur._isian_lama_tagihan50(t,v),'status',CASE WHEN v->>'aksi'IN('hapus','balik')THEN'dihapus'WHEN(v->>'sisa_minor')::numeric>0
   THEN CASE WHEN(v->>'penerimaan_minor')::numeric+(v->>'dp_minor')::numeric>0 THEN'sebagian'ELSE'belum_dibayar'END
   WHEN(v->>'kredit_minor')::numeric>0 THEN'kredit_pelanggan'ELSE'lunas'END);
END $$;
REVOKE ALL ON FUNCTION lajur.posisi_tagihan47(uuid,integer,date)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- A status filter uses one set-based projection of typed current facts. It
-- does not call the full per-document JSON/cost reader for every candidate.
CREATE FUNCTION lajur._status_tagihan53(t uuid)RETURNS TABLE(id uuid,status text,kredit_minor numeric)
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 WITH latest AS MATERIALIZED(
  SELECT e.* FROM lajur.peristiwa_penjualan47 e WHERE e.perusahaan_id=t AND NOT EXISTS(
   SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(e.perusahaan_id,e.akar_id)AND n.revisi>e.revisi)
 ), docs AS(
  SELECT e.akar_id id,e.aksi FROM latest e WHERE e.jenis='tagihan'
  UNION ALL SELECT f.id,'buat'::text FROM lajur.faktur_barang_stok f WHERE f.perusahaan_id=t
   AND NOT EXISTS(SELECT FROM latest e WHERE e.akar_id=f.id AND e.jenis='tagihan')
 ), items AS(
  SELECT e.akar_id doc,i.id item,i.total_minor::numeric total FROM latest e
   JOIN lajur.item_tagihan_barang47 i ON(i.perusahaan_id,i.peristiwa_id)=(e.perusahaan_id,e.id)
   WHERE e.jenis='tagihan'AND e.aksi NOT IN('hapus','balik')
  UNION ALL SELECT f.id,lajur._item_lama_penjualan47(t,f.id,i.urutan),i.nilai::numeric FROM lajur.faktur_barang_stok f
   JOIN lajur.item_faktur_barang_stok i ON(i.perusahaan_id,i.dokumen_id)=(f.perusahaan_id,f.id)
   WHERE f.perusahaan_id=t AND NOT EXISTS(SELECT FROM latest e WHERE e.akar_id=f.id AND e.jenis='tagihan')
 ), cash AS(
  SELECT coalesce(s.tagihan_akar_id,s.legacy_faktur31_id)doc,
   coalesce(x.tagihan_item_id,lajur._item_lama_penjualan47(t,x.legacy_faktur31_id,x.legacy_item31_urutan))item,x.total_minor::numeric amount
  FROM latest e JOIN lajur.penerimaan_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(e.perusahaan_id,e.id)
  JOIN lajur.sasaran_piutang47 s ON(s.perusahaan_id,s.id)=(r.perusahaan_id,r.sasaran_piutang_id)
  JOIN lajur.atribusi_penerimaan47 x ON(x.perusahaan_id,x.peristiwa_id)=(r.perusahaan_id,r.peristiwa_id)
  WHERE e.aksi NOT IN('hapus','balik')
  UNION ALL
  SELECT coalesce(s.tagihan_akar_id,s.legacy_faktur31_id),
   coalesce(x.tagihan_item_id,lajur._item_lama_penjualan47(t,x.legacy_faktur31_id,x.legacy_item31_urutan)),x.total_minor::numeric
  FROM latest e JOIN lajur.alokasi_dp_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(e.perusahaan_id,e.id)
  JOIN lajur.sasaran_piutang47 s ON(s.perusahaan_id,s.id)=(r.perusahaan_id,r.sasaran_piutang_id)
  JOIN lajur.atribusi_alokasi_dp47 x ON(x.perusahaan_id,x.peristiwa_id)=(r.perusahaan_id,r.peristiwa_id)
  WHERE e.aksi NOT IN('hapus','balik')
 ), returned AS(
  SELECT coalesce(s.tagihan_akar_id,s.legacy_faktur31_id)doc,
   coalesce(x.tagihan_item_id,lajur._item_lama_penjualan47(t,x.legacy_faktur31_id,x.legacy_item31_urutan))item,x.total_minor::numeric amount
  FROM latest e JOIN lajur.retur_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(e.perusahaan_id,e.id)
  JOIN lajur.sasaran_piutang47 s ON(s.perusahaan_id,s.id)=(r.perusahaan_id,r.sasaran_piutang_id)
  JOIN lajur.item_retur_penjualan47 x ON(x.perusahaan_id,x.peristiwa_id)=(r.perusahaan_id,r.peristiwa_id)
  WHERE e.aksi NOT IN('hapus','balik')
 ), refunded AS(
  SELECT coalesce(s.tagihan_akar_id,s.legacy_faktur31_id)doc,
   coalesce(i.tagihan_item_id,lajur._item_lama_penjualan47(t,i.legacy_faktur31_id,i.legacy_item31_urutan))item,x.total_minor::numeric amount
  FROM latest e JOIN lajur.refund_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(e.perusahaan_id,e.id)
  JOIN lajur.atribusi_refund_penjualan47 x ON(x.perusahaan_id,x.peristiwa_id)=(r.perusahaan_id,r.peristiwa_id)
  JOIN lajur.item_retur_penjualan47 i ON(i.perusahaan_id,i.peristiwa_id,i.id)=(x.perusahaan_id,x.retur_peristiwa_id,x.retur_item_id)
  JOIN lajur.retur_penjualan47 o ON(o.perusahaan_id,o.peristiwa_id)=(i.perusahaan_id,i.peristiwa_id)
  JOIN lajur.sasaran_piutang47 s ON(s.perusahaan_id,s.id)=(o.perusahaan_id,o.sasaran_piutang_id)
  WHERE e.aksi NOT IN('hapus','balik')
 ), effects AS(
  SELECT doc,item,sum(amount)paid,0::numeric returned,0::numeric refunded FROM cash GROUP BY doc,item
  UNION ALL SELECT doc,item,0,sum(amount),0 FROM returned GROUP BY doc,item
  UNION ALL SELECT doc,item,0,0,sum(amount)FROM refunded GROUP BY doc,item
 ), grouped AS(
  SELECT doc,item,sum(paid)paid,sum(returned)returned,sum(refunded)refunded FROM effects GROUP BY doc,item
 ), positions AS(
  SELECT i.doc,sum(greatest(i.total-coalesce(g.paid,0)-coalesce(g.returned,0)+coalesce(g.refunded,0),0))remaining,
   sum(greatest(-(i.total-coalesce(g.paid,0)-coalesce(g.returned,0)+coalesce(g.refunded,0)),0))credit,sum(coalesce(g.paid,0))paid
  FROM items i LEFT JOIN grouped g ON(g.doc,g.item)=(i.doc,i.item)GROUP BY i.doc
 )SELECT d.id,CASE WHEN d.aksi IN('hapus','balik')THEN'dihapus'WHEN coalesce(p.remaining,0)>0
  THEN CASE WHEN coalesce(p.paid,0)>0 THEN'sebagian'ELSE'belum_dibayar'END
  WHEN coalesce(p.credit,0)>0 THEN'kredit_pelanggan'ELSE'lunas'END,coalesce(p.credit,0)
 FROM docs d LEFT JOIN positions p ON p.doc=d.id;
$$;
REVOKE ALL ON FUNCTION lajur._status_tagihan53(uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- One lookup is bounded by the selected target, never the entire tenant's cost
-- state. Metadata-only adoption does not suppress the immutable FB31 source.
CREATE FUNCTION lajur.daftar_tagihan47(p_page integer,p_size integer,p_query text DEFAULT'',p_status text DEFAULT'')RETURNS SETOF jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF p_page IS NULL OR p_page NOT BETWEEN 1 AND 100000 OR p_size IS NULL OR p_size NOT IN(10,20,50,100)
 OR p_query IS NULL OR length(p_query)>160 OR p_query~'[[:cntrl:]]' OR p_status IS NULL
 OR p_status NOT IN('','belum_dibayar','sebagian','lunas','kredit_pelanggan','dihapus')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter atau halaman Tagihan tidak sah';END IF;
 RETURN QUERY WITH source AS(
  SELECT e.akar_id id,e.tanggal,r.nomor,e.snapshot,e.aksi
  FROM lajur.peristiwa_penjualan47 e JOIN lajur.akar_penjualan47 r ON(r.perusahaan_id,r.id)=(e.perusahaan_id,e.akar_id)
  WHERE e.perusahaan_id=t AND e.jenis='tagihan'AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n
   WHERE(n.perusahaan_id,n.akar_id)=(e.perusahaan_id,e.akar_id)AND n.revisi>e.revisi)
  UNION ALL
  SELECT f.id,f.tanggal,f.nomor,f.snapshot,'buat'::text FROM lajur.faktur_barang_stok f WHERE f.perusahaan_id=t
  AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 e WHERE(e.perusahaan_id,e.akar_id,e.jenis)=(f.perusahaan_id,f.id,'tagihan'))
 ), filtered AS(
  SELECT * FROM source s WHERE(p_status='dihapus'OR s.aksi NOT IN('hapus','balik'))
  AND(strpos(lower(s.nomor),lower(p_query))>0 OR strpos(lower(s.snapshot->'pelanggan'->>'nama'),lower(p_query))>0
   OR strpos(lower(coalesce(s.snapshot->'isian'->>'referensi',s.snapshot->>'referensi','')),lower(p_query))>0)
 ), selected AS MATERIALIZED(
  SELECT s.id,s.tanggal,s.nomor FROM filtered s WHERE p_status=''OR s.id IN(SELECT z.id FROM lajur._status_tagihan53(t)z WHERE z.status=p_status OR(p_status='kredit_pelanggan'AND z.kredit_minor>0))
  ORDER BY s.tanggal DESC,s.nomor DESC,s.id LIMIT p_size+1 OFFSET(p_page::bigint-1)*p_size
 )SELECT lajur.posisi_tagihan47(s.id)FROM selected s ORDER BY s.tanggal DESC,s.nomor DESC,s.id;
END $$;
REVOKE ALL ON FUNCTION lajur.daftar_tagihan47(integer,integer,text,text)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Reuse the canonical numbering engine; add the new typed legs to both the
-- ambiguity check and returned source. Preserve every existing engine branch.
DO $number_source53$ DECLARE src text;def text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur._sumber_nomor_jurnal37(uuid,uuid)');
 anchor:=$a$ SELECT 'SJ'::text mesin,v.id peristiwa_id,CASE WHEN v.aksi='buat'THEN'catat'ELSE'ganti'END kaki$a$;
 replacement:=$b$ SELECT CASE e.jenis WHEN'tagihan'THEN'TB'WHEN'penerimaan'THEN'TPB'WHEN'uang_muka'THEN'DPB'WHEN'alokasi'THEN'ADP'WHEN'retur'THEN'RPB'ELSE'RFP'END::text mesin,
  e.id peristiwa_id,k.kaki,k.asal_jurnal_id asal_jurnal FROM lajur.kaki_jurnal_penjualan47 k
  JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(k.perusahaan_id,k.peristiwa_id)
  WHERE(k.perusahaan_id,k.jurnal_id)=(p_perusahaan,p_jurnal)
 UNION ALL
 SELECT 'SJ'::text mesin,v.id peristiwa_id,CASE WHEN v.aksi='buat'THEN'catat'ELSE'ganti'END kaki$b$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>2 OR strpos(src,'kaki_jurnal_penjualan47')>0 THEN
  RAISE EXCEPTION 'Anchor numbering53 berubah';END IF;
 EXECUTE replace(def,anchor,replacement);
END $number_source53$;

DO $request_guard53$ DECLARE src text;def text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.kunci_request_biaya(uuid,uuid[])');
 anchor:=$a$ IF EXISTS(SELECT FROM lajur.reservasi_pengiriman46 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh Pengiriman';END IF;$a$;
 replacement:=anchor||$b$
 IF EXISTS(SELECT FROM lajur.reservasi_penjualan47 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.peristiwa_penjualan47 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.kaki_jurnal_penjualan47 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh Penjualan';END IF;$b$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 OR strpos(src,'reservasi_penjualan47')>0 THEN
  RAISE EXCEPTION 'Anchor request_guard53 berubah';END IF;
 EXECUTE replace(def,anchor,replacement);
END $request_guard53$;

DO $posting_guard53$ DECLARE src text;def text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.posting_draf(uuid,integer,date,uuid)');
 anchor:=$a$EXISTS(SELECT FROM lajur.reservasi_pengiriman46 WHERE perusahaan_id=t AND permintaan_id=p_kunci)$a$;
 replacement:='('||anchor||$b$ OR EXISTS(SELECT FROM lajur.reservasi_penjualan47 WHERE perusahaan_id=t AND permintaan_id=p_kunci))$b$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 OR strpos(src,'reservasi_penjualan47')>0 THEN
  RAISE EXCEPTION 'Anchor posting_guard53 berubah';END IF;
 EXECUTE replace(def,anchor,replacement);
END $posting_guard53$;

-- Read-only source preparation. UUIDs from the URL are only lookup requests;
-- the definer resolves current company/source/version/remaining quotas itself.
CREATE FUNCTION lajur.rincian_sumber_tagihan53(p_ids uuid[],p_tagihan uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;sid uuid;order_id uuid;sj lajur.versi_pengiriman46%ROWTYPE;q lajur.versi_pemesanan44%ROWTYPE;
 raw_item jsonb;used jsonb;remaining numeric;rows jsonb:='[]';order_data jsonb;nom text;source_id uuid;BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF p_ids IS NULL OR cardinality(p_ids)NOT BETWEEN 1 AND 40 OR array_position(p_ids,NULL)IS NOT NULL
 OR cardinality(p_ids)<>(SELECT count(DISTINCT k)FROM unnest(p_ids)k)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih satu sampai40 versi Pengiriman yang berbeda';END IF;
 IF p_tagihan IS NOT NULL THEN PERFORM lajur._dokumen_piutang49(t,p_tagihan);END IF;
 FOREACH sid IN ARRAY p_ids LOOP
  SELECT * INTO sj FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(t,sid);
  IF sj.id IS NULL OR sj.aksi='hapus'OR EXISTS(SELECT FROM lajur.versi_pengiriman46 n WHERE(n.perusahaan_id,n.akar_id)=(t,sj.akar_id)AND n.revisi>sj.revisi)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengiriman berubah, dihapus, atau tidak tersedia pada perusahaan ini';END IF;
  IF order_id IS NOT NULL AND order_id<>sj.pesanan_id THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih Pengiriman dari satu pesanan yang sama';END IF;
  order_id:=sj.pesanan_id;
  SELECT * INTO STRICT q FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,id)=(t,sj.sumber_id);
  SELECT value INTO STRICT raw_item FROM jsonb_array_elements(q.snapshot->'isian'->'item')WHERE value->>'id'=sj.item_id::text;
  SELECT nomor INTO STRICT nom FROM lajur.pengiriman46 WHERE(perusahaan_id,id)=(t,sj.akar_id);
  source_id:=md5('lajur/penyerahan47/'||t::text||'/'||sj.id::text)::uuid;
  used:=lajur._tertagih_sumber48(t,source_id,NULL,NULL,p_tagihan);
  remaining:=sj.jumlah-(used->>'jumlah')::numeric;
  IF remaining<=0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengiriman yang dipilih sudah ditagih seluruhnya';END IF;
  IF order_data IS NULL THEN
   SELECT jsonb_build_object('id',q.akar_id,'versi_id',q.id,'revisi',q.revisi,'nomor',h.nomor,'snapshot',q.snapshot)INTO order_data
    FROM lajur.pemesanan44 h WHERE(h.perusahaan_id,h.id)=(t,q.akar_id);
  END IF;
  rows:=rows||jsonb_build_array(jsonb_build_object('id',sj.id,'akar',sj.akar_id,'nomor',nom,'tanggal',sj.tanggal,'jatuh_tempo',sj.jatuh_tempo,
   'jumlah_tersisa',trim_scale(remaining)::text,'akun_belum_tagih',sj.akun_belum_tagih,'akun_pendapatan',sj.akun_pendapatan,
   'neto_tersisa_minor',coalesce((sj.snapshot->'pajak47'->>'neto_minor')::numeric,sj.nilai::numeric)-(used->>'neto_minor')::numeric,
   'ppn_tersisa_minor',coalesce((sj.snapshot->'pajak47'->>'ppn_minor')::numeric,0)-(used->>'ppn_minor')::numeric,
   'item_pesanan',sj.item_id,'isian_item',raw_item,'snapshot',sj.snapshot));
 END LOOP;
 RETURN jsonb_build_object('pesanan',order_data,'pengiriman',rows);
END $$;
REVOKE ALL ON FUNCTION lajur.rincian_sumber_tagihan53(uuid[],uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Settlement reads derive the company from the current principal. No GET
-- adopts a legacy record or creates numbers, events, allocations or journals.
CREATE FUNCTION lajur.posisi_aksi_penjualan53(p_jenis text,p_akar uuid,p_versi integer DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;e lajur.peristiwa_penjualan47%ROWTYPE;nom text;ctx jsonb:='{}';row_data jsonb;target uuid;source_id uuid;order_id uuid;customer uuid;kind text;credit numeric;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 IF p_jenis IS NULL OR p_jenis NOT IN('penerimaan','uang_muka','alokasi','retur','refund')OR p_akar IS NULL OR p_versi<1 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau versi transaksi tidak sah';END IF;
 SELECT * INTO e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id,jenis)=(t,p_akar,p_jenis)AND(p_versi IS NULL OR revisi=p_versi)ORDER BY revisi DESC LIMIT 1;
 IF e.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Transaksi tidak tersedia pada perusahaan ini';END IF;
 SELECT nomor INTO STRICT nom FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id)=(t,e.akar_id);
 IF p_jenis IN('penerimaan','uang_muka')THEN
  SELECT to_jsonb(x),x.sasaran_piutang_id,x.pesanan_id,x.pelanggan_id INTO STRICT row_data,target,order_id,customer FROM lajur.penerimaan_penjualan47 x WHERE(x.perusahaan_id,x.peristiwa_id)=(t,e.id);
  IF p_jenis='uang_muka'THEN
   SELECT id INTO STRICT source_id FROM lajur.sumber_dana47 WHERE(perusahaan_id,penerimaan_akar_id)=(t,e.akar_id);
   ctx:=jsonb_build_object('pesanan',order_id,'versi_pesanan',(e.snapshot->>'pesanan_revisi')::integer,'sumber_dana',source_id);
  ELSE SELECT coalesce(s.legacy_faktur31_id,s.tagihan_akar_id)INTO STRICT target FROM lajur.sasaran_piutang47 s WHERE(s.perusahaan_id,s.id)=(t,target);ctx:=jsonb_build_object('tagihan',target);END IF;
 ELSIF p_jenis='alokasi'THEN
  SELECT to_jsonb(x),x.sasaran_piutang_id,x.sumber_dana_id INTO STRICT row_data,target,source_id FROM lajur.alokasi_dp_penjualan47 x WHERE(x.perusahaan_id,x.peristiwa_id)=(t,e.id);
  SELECT coalesce(s.legacy_faktur31_id,s.tagihan_akar_id)INTO STRICT target FROM lajur.sasaran_piutang47 s WHERE(s.perusahaan_id,s.id)=(t,target);
  ctx:=jsonb_build_object('tagihan',target,'sumber_dana',source_id,'versi_dana',coalesce(row_data->>'dp45_versi_id',row_data->>'dp47_peristiwa_id'));
 ELSIF p_jenis='retur'THEN
  SELECT to_jsonb(x),x.sasaran_piutang_id,x.pelanggan_id INTO STRICT row_data,target,customer FROM lajur.retur_penjualan47 x WHERE(x.perusahaan_id,x.peristiwa_id)=(t,e.id);
  SELECT coalesce(s.legacy_faktur31_id,s.tagihan_akar_id)INTO STRICT target FROM lajur.sasaran_piutang47 s WHERE(s.perusahaan_id,s.id)=(t,target);ctx:=jsonb_build_object('tagihan',target);
  SELECT coalesce(sum(i.kredit_pelanggan_minor::numeric),0)INTO credit FROM lajur.item_retur_penjualan47 i WHERE(i.perusahaan_id,i.peristiwa_id)=(t,e.id);
  SELECT credit-coalesce(sum(a.total_minor::numeric),0)INTO credit FROM lajur._aktual_penjualan49(t,'refund')f
   JOIN lajur.atribusi_refund_penjualan47 a ON(a.perusahaan_id,a.peristiwa_id)=(t,f.id)WHERE a.retur_peristiwa_id=e.id;
 ELSE
  SELECT to_jsonb(x),x.sumber_dana_id,x.pelanggan_id INTO STRICT row_data,source_id,customer FROM lajur.refund_penjualan47 x WHERE(x.perusahaan_id,x.peristiwa_id)=(t,e.id);
  kind:=CASE WHEN source_id IS NULL THEN'retur'ELSE'dp'END;
  IF kind='retur'THEN
   SELECT r.akar_id,coalesce(s.legacy_faktur31_id,s.tagihan_akar_id)INTO STRICT source_id,target
    FROM lajur.peristiwa_penjualan47 r JOIN lajur.retur_penjualan47 rr ON(rr.perusahaan_id,rr.peristiwa_id)=(r.perusahaan_id,r.id)
    JOIN lajur.sasaran_piutang47 s ON(s.perusahaan_id,s.id)=(rr.perusahaan_id,rr.sasaran_piutang_id)
    WHERE(r.perusahaan_id,r.id)=(t,(row_data->>'retur_peristiwa_id')::uuid);
  END IF;
  ctx:=jsonb_build_object('jenis_sumber',kind,'tagihan',target);
 END IF;
 RETURN jsonb_build_object('id',e.akar_id,'peristiwa_id',e.id,'jenis',e.jenis,'revisi',e.revisi,'aksi',e.aksi,'tanggal',e.tanggal,'waktu',e.waktu,
  'pengguna_id',e.pengguna_id,'nomor',nom,'snapshot',e.snapshot,'isian',e.snapshot->'isian','context',ctx,'rincian',row_data,'historical',p_versi IS NOT NULL,
  'kredit_tersedia_minor',credit,'efektif',NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi));
END $$;
REVOKE ALL ON FUNCTION lajur.posisi_aksi_penjualan53(text,uuid,integer)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.posisi_dana_penjualan53(p_sumber uuid,p_versi uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE t uuid;v jsonb;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();v:=lajur._dana_penjualan49(t,p_sumber,p_versi);
 IF p_versi IS NOT NULL AND(v->>'peristiwa_id')::uuid IS DISTINCT FROM p_versi THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi sumber DP berubah';END IF;
 RETURN v;
END $$;
REVOKE ALL ON FUNCTION lajur.posisi_dana_penjualan53(uuid,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._daftar_dana_pesanan53(t uuid,p_order uuid,p_pelanggan uuid,p_page integer,p_limit integer)RETURNS SETOF jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE r record;BEGIN
 IF p_order IS NULL OR p_pelanggan IS NULL OR p_page IS NULL OR p_page NOT BETWEEN 1 AND 100000 OR p_limit IS NULL OR p_limit NOT IN(10,20,40,50,100)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Halaman sumber DP tidak sah';END IF;
 IF NOT EXISTS(SELECT FROM lajur.versi_pemesanan44 h WHERE(h.perusahaan_id,h.akar_id,h.pelanggan_id)=(t,p_order,p_pelanggan)AND NOT EXISTS(SELECT FROM lajur.versi_pemesanan44 n WHERE(n.perusahaan_id,n.akar_id)=(t,p_order)AND n.revisi>h.revisi))THEN
  RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Pesanan sumber tidak tersedia pada perusahaan ini';END IF;
 FOR r IN SELECT * FROM(
  SELECT f.id sumber,e.id versi,e.ordinal urutan FROM lajur.sumber_dana47 f JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.akar_id)=(f.perusahaan_id,f.penerimaan_akar_id)
   WHERE(f.perusahaan_id,f.pesanan_id,f.pelanggan_id)=(t,p_order,p_pelanggan)AND e.jenis='uang_muka'AND e.aksi NOT IN('hapus','balik')
   AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi)
  UNION ALL SELECT md5('lajur/dana47/'||t::text||'/'||h.id::text)::uuid,e.id,0::bigint FROM lajur.dp_pemesanan45 h
   JOIN lajur.versi_dp_pemesanan45 e ON(e.perusahaan_id,e.akar_id)=(h.perusahaan_id,h.id)
   WHERE(h.perusahaan_id,h.pesanan_id,h.pelanggan_id)=(t,p_order,p_pelanggan)AND e.aksi<>'hapus'
   AND NOT EXISTS(SELECT FROM lajur.versi_dp_pemesanan45 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi)
 )known ORDER BY urutan,sumber LIMIT p_limit+1 OFFSET(p_page-1)*p_limit LOOP
  RETURN NEXT lajur._dana_penjualan49(t,r.sumber,r.versi);
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur._daftar_dana_pesanan53(uuid,uuid,uuid,integer,integer)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.daftar_dana_pesanan53(p_order uuid,p_page integer DEFAULT 1,p_limit integer DEFAULT 40)RETURNS SETOF jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE t uuid;customer uuid;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();SELECT pelanggan_id INTO STRICT customer FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,akar_id)=(t,p_order)ORDER BY revisi DESC LIMIT 1;
 RETURN QUERY SELECT * FROM lajur._daftar_dana_pesanan53(t,p_order,customer,p_page,p_limit);
END $$;
REVOKE ALL ON FUNCTION lajur.daftar_dana_pesanan53(uuid,integer,integer)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
CREATE FUNCTION lajur.daftar_dana_tagihan53(p_tagihan uuid,p_page integer DEFAULT 1,p_limit integer DEFAULT 40)RETURNS SETOF jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE t uuid;doc jsonb;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();doc:=lajur._dokumen_piutang49(t,p_tagihan);
 IF doc->>'pesanan_id'IS NULL THEN RETURN;END IF;
 RETURN QUERY SELECT * FROM lajur._daftar_dana_pesanan53(t,(doc->>'pesanan_id')::uuid,(doc->>'pelanggan_id')::uuid,p_page,p_limit);
END $$;
REVOKE ALL ON FUNCTION lajur.daftar_dana_tagihan53(uuid,integer,integer)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.sumber_retur_tagihan53(p_tagihan uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;doc jsonb;physical jsonb;item jsonb;src uuid;source jsonb;used jsonb;inv_used jsonb;remain numeric;rows jsonb:='[]';BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();doc:=lajur._dokumen_piutang49(t,p_tagihan);
 IF doc->>'mode'='langsung'THEN physical:=lajur._fisik_tagihan47(t,p_tagihan);END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(doc->'item')LOOP
  src:=(item->>'sumber_penyerahan_id')::uuid;
  IF src IS NULL THEN
   src:=CASE WHEN(physical->>'modul')='penjualan'THEN md5('lajur/penyerahan47/'||t::text||'/'||p_tagihan::text||'/'||coalesce(item->>'urutan','1'))::uuid
    ELSE md5('lajur/penyerahan47/'||t::text||'/'||(physical->>'dokumen_id')||'/'||(item->>'id'))::uuid END;
  END IF;
  source:=lajur._penyerahan_retur47(t,src,p_tagihan);used:=lajur._jumlah_retur_sumber50(t,src);inv_used:=lajur._jumlah_retur_sumber50(t,src,(doc->>'sasaran_id')::uuid,(item->>'id')::uuid);
  remain:=least((source->>'jumlah')::numeric-(used->>'jumlah')::numeric,(item->>'jumlah')::numeric-(inv_used->>'jumlah')::numeric);
  rows:=rows||jsonb_build_array(jsonb_build_object('value',src,'item',item->>'id','jumlah_tersisa',trim_scale(greatest(0,remain))::text,
   'jumlah_dasar_tersisa',greatest(0,(source->>'jumlah_dasar')::numeric-(used->>'jumlah_dasar')::numeric)::text,'satuan',source->>'satuan',
   'gudang',source->>'gudang','produk',source->>'produk','snapshot',source,'pajak',source->'pajak','item_snapshot',item));
 END LOOP;
 RETURN rows;
END $$;
REVOKE ALL ON FUNCTION lajur.sumber_retur_tagihan53(uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
