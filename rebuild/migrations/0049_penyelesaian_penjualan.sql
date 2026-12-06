-- Settlement read contracts: event-time balances, not mutable counters.
-- No writer is granted until the complete package51 installs deferred proofs.
CREATE FUNCTION lajur._dokumen_piutang49(t uuid,p_akar uuid,p_cutoff date DEFAULT NULL,p_kecuali uuid DEFAULT NULL,p_event_before bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;h lajur.tagihan_barang47%ROWTYPE;
 old lajur.faktur_barang_stok%ROWTYPE;items jsonb;nom text;target uuid;BEGIN
 target:=md5('lajur/piutang47/'||t::text||'/'||p_akar::text)::uuid;
 SELECT v.* INTO e FROM lajur.peristiwa_penjualan47 v
 WHERE(v.perusahaan_id,v.akar_id,v.jenis)=(t,p_akar,'tagihan')AND v.id IS DISTINCT FROM p_kecuali
 AND(p_cutoff IS NULL OR v.tanggal<=p_cutoff)AND(p_event_before IS NULL OR v.ordinal<p_event_before)ORDER BY v.revisi DESC LIMIT 1;
 IF e.id IS NOT NULL THEN
  SELECT * INTO STRICT h FROM lajur.tagihan_barang47 WHERE(perusahaan_id,peristiwa_id)=(t,e.id);
  SELECT nomor INTO STRICT nom FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id)=(t,p_akar);
  SELECT coalesce(jsonb_agg(i.snapshot||jsonb_build_object('id',i.id,'urutan',i.urutan,'total_minor',i.total_minor,
   'neto_minor',i.neto_minor,'ppn_minor',i.ppn_minor,'jumlah',trim_scale(i.jumlah)::text,'jumlah_dasar',trim_scale(i.jumlah_dasar)::text)ORDER BY i.urutan),'[]'::jsonb)
  INTO items FROM lajur.item_tagihan_barang47 i WHERE(i.perusahaan_id,i.peristiwa_id)=(t,e.id);
  RETURN jsonb_build_object('id',p_akar,'sasaran_id',target,'peristiwa_id',e.id,'revisi',e.revisi,'nomor',nom,
   'tanggal',e.tanggal,'jatuh_tempo',h.jatuh_tempo,'pelanggan_id',h.pelanggan_id,'pesanan_id',h.pesanan_id,
   'akun_piutang',h.akun_piutang,'total_minor',CASE WHEN e.aksi IN('hapus','balik')THEN 0 ELSE h.total_minor END,
   'aksi',e.aksi,'legacy',false,'mode',h.mode,'snapshot',e.snapshot,'item',CASE WHEN e.aksi IN('hapus','balik')THEN'[]'::jsonb ELSE items END);
 END IF;
 SELECT * INTO old FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(t,p_akar)AND(p_cutoff IS NULL OR tanggal<=p_cutoff);
 IF old.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Tagihan tidak tersedia pada perusahaan dan tanggal ini';END IF;
 SELECT jsonb_agg(i.snapshot||jsonb_build_object('id',lajur._item_lama_penjualan47(t,p_akar,i.urutan),
  'urutan',i.urutan,'total_minor',i.nilai,'neto_minor',i.nilai,'ppn_minor',0,'jumlah',trim_scale(i.jumlah)::text,
  'jumlah_dasar',trim_scale(i.jumlah_dasar)::text,'legacy_faktur31_id',p_akar,'legacy_item31_urutan',i.urutan)ORDER BY i.urutan)
 INTO items FROM lajur.item_faktur_barang_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(t,p_akar);
 RETURN jsonb_build_object('id',p_akar,'sasaran_id',target,'peristiwa_id',NULL,'revisi',0,'nomor',old.nomor,
  'tanggal',old.tanggal,'jatuh_tempo',old.jatuh_tempo,'pelanggan_id',old.pelanggan_id,'pesanan_id',NULL,
  'akun_piutang',old.akun_piutang,'total_minor',old.total,'aksi','buat','legacy',true,'mode','langsung','snapshot',old.snapshot,'item',items);
END $$;

CREATE FUNCTION lajur._saldo_piutang49(t uuid,p_akar uuid,p_cutoff date DEFAULT NULL,p_kecuali uuid DEFAULT NULL,p_event_before bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE base jsonb;target uuid;paid numeric;advanced numeric;returned numeric;refunded numeric;net numeric;details jsonb;BEGIN
 base:=lajur._dokumen_piutang49(t,p_akar,p_cutoff,p_kecuali,p_event_before);target:=(base->>'sasaran_id')::uuid;
 -- Restrict to this target before looking up successors. The root/revision
 -- unique index serves the NOT EXISTS checks; no tenant-wide JSON cost scan.
 SELECT coalesce(sum(r.total_minor::numeric),0)INTO paid
 FROM lajur.penerimaan_penjualan47 r JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
 WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,target)AND e.id IS DISTINCT FROM p_kecuali AND e.aksi NOT IN('hapus','balik')
 AND(p_cutoff IS NULL OR e.tanggal<=p_cutoff)AND(p_event_before IS NULL OR e.ordinal<p_event_before)AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n
  WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi AND n.id IS DISTINCT FROM p_kecuali AND(p_cutoff IS NULL OR n.tanggal<=p_cutoff)AND(p_event_before IS NULL OR n.ordinal<p_event_before));
 SELECT coalesce(sum(r.total_minor::numeric),0)INTO advanced
 FROM lajur.alokasi_dp_penjualan47 r JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
 WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,target)AND e.id IS DISTINCT FROM p_kecuali AND e.aksi NOT IN('hapus','balik')
 AND(p_cutoff IS NULL OR e.tanggal<=p_cutoff)AND(p_event_before IS NULL OR e.ordinal<p_event_before)AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n
  WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi AND n.id IS DISTINCT FROM p_kecuali AND(p_cutoff IS NULL OR n.tanggal<=p_cutoff)AND(p_event_before IS NULL OR n.ordinal<p_event_before));
 SELECT coalesce(sum(r.total_minor::numeric),0)INTO returned
 FROM lajur.retur_penjualan47 r JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
 WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,target)AND e.id IS DISTINCT FROM p_kecuali AND e.aksi NOT IN('hapus','balik')
 AND(p_cutoff IS NULL OR e.tanggal<=p_cutoff)AND(p_event_before IS NULL OR e.ordinal<p_event_before)AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n
  WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi AND n.id IS DISTINCT FROM p_kecuali AND(p_cutoff IS NULL OR n.tanggal<=p_cutoff)AND(p_event_before IS NULL OR n.ordinal<p_event_before));
 SELECT coalesce(sum(r.total_minor::numeric),0)INTO refunded
 FROM lajur.refund_penjualan47 r JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
 JOIN lajur.retur_penjualan47 origin ON(origin.perusahaan_id,origin.peristiwa_id)=(r.perusahaan_id,r.retur_peristiwa_id)
 WHERE(r.perusahaan_id,origin.sasaran_piutang_id)=(t,target)AND e.id IS DISTINCT FROM p_kecuali AND e.aksi NOT IN('hapus','balik')
 AND(p_cutoff IS NULL OR e.tanggal<=p_cutoff)AND(p_event_before IS NULL OR e.ordinal<p_event_before)AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n
  WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi AND n.id IS DISTINCT FROM p_kecuali AND(p_cutoff IS NULL OR n.tanggal<=p_cutoff)AND(p_event_before IS NULL OR n.ordinal<p_event_before));
 net:=(base->>'total_minor')::numeric-returned-paid-advanced+refunded;
 -- Item attribution is immutable. Corrections may never redistribute old paid
 -- amounts to another item simply because the invoice total remains sufficient.
 WITH receipt_items AS(
  SELECT coalesce(a.tagihan_item_id,lajur._item_lama_penjualan47(t,a.legacy_faktur31_id,a.legacy_item31_urutan))item,a.total_minor::numeric amount,a.ppn_minor::numeric vat_amount,a.total_minor::numeric cash_amount,0::numeric dp_amount
  FROM lajur.atribusi_penerimaan47 a JOIN lajur.penerimaan_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(a.perusahaan_id,a.peristiwa_id)
  JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
  WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,target)AND e.id IS DISTINCT FROM p_kecuali AND e.aksi NOT IN('hapus','balik')
  AND(p_cutoff IS NULL OR e.tanggal<=p_cutoff)AND(p_event_before IS NULL OR e.ordinal<p_event_before)AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)
   AND n.revisi>e.revisi AND n.id IS DISTINCT FROM p_kecuali AND(p_cutoff IS NULL OR n.tanggal<=p_cutoff)AND(p_event_before IS NULL OR n.ordinal<p_event_before))
  UNION ALL
  SELECT coalesce(a.tagihan_item_id,lajur._item_lama_penjualan47(t,a.legacy_faktur31_id,a.legacy_item31_urutan)),a.total_minor::numeric,a.ppn_minor::numeric,0::numeric,a.total_minor::numeric
  FROM lajur.atribusi_alokasi_dp47 a JOIN lajur.alokasi_dp_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(a.perusahaan_id,a.peristiwa_id)
  JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
  WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,target)AND e.id IS DISTINCT FROM p_kecuali AND e.aksi NOT IN('hapus','balik')
  AND(p_cutoff IS NULL OR e.tanggal<=p_cutoff)AND(p_event_before IS NULL OR e.ordinal<p_event_before)AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)
   AND n.revisi>e.revisi AND n.id IS DISTINCT FROM p_kecuali AND(p_cutoff IS NULL OR n.tanggal<=p_cutoff)AND(p_event_before IS NULL OR n.ordinal<p_event_before))),
 grouped AS(SELECT item,sum(amount)amount,sum(vat_amount)vat_amount,sum(cash_amount)cash_amount,sum(dp_amount)dp_amount FROM receipt_items GROUP BY item),
 returned_items AS(
  SELECT coalesce(i.tagihan_item_id,lajur._item_lama_penjualan47(t,i.legacy_faktur31_id,i.legacy_item31_urutan))item,sum(i.total_minor::numeric)amount,sum(i.ppn_minor::numeric)vat_amount
  FROM lajur.item_retur_penjualan47 i JOIN lajur.retur_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(i.perusahaan_id,i.peristiwa_id)
  JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
  WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,target)AND e.id IS DISTINCT FROM p_kecuali AND e.aksi NOT IN('hapus','balik')
  AND(p_cutoff IS NULL OR e.tanggal<=p_cutoff)AND(p_event_before IS NULL OR e.ordinal<p_event_before)
  AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)
   AND n.revisi>e.revisi AND n.id IS DISTINCT FROM p_kecuali AND(p_cutoff IS NULL OR n.tanggal<=p_cutoff)AND(p_event_before IS NULL OR n.ordinal<p_event_before))
  GROUP BY coalesce(i.tagihan_item_id,lajur._item_lama_penjualan47(t,i.legacy_faktur31_id,i.legacy_item31_urutan))),
 refunded_items AS(
  SELECT coalesce(i.tagihan_item_id,lajur._item_lama_penjualan47(t,i.legacy_faktur31_id,i.legacy_item31_urutan))item,sum(a.total_minor::numeric)amount
  FROM lajur.atribusi_refund_penjualan47 a JOIN lajur.refund_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(a.perusahaan_id,a.peristiwa_id)
  JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
  JOIN lajur.item_retur_penjualan47 i ON(i.perusahaan_id,i.peristiwa_id,i.id)=(a.perusahaan_id,a.retur_peristiwa_id,a.retur_item_id)
  JOIN lajur.retur_penjualan47 origin ON(origin.perusahaan_id,origin.peristiwa_id)=(i.perusahaan_id,i.peristiwa_id)
  WHERE(r.perusahaan_id,origin.sasaran_piutang_id)=(t,target)AND e.id IS DISTINCT FROM p_kecuali AND e.aksi NOT IN('hapus','balik')
  AND(p_cutoff IS NULL OR e.tanggal<=p_cutoff)AND(p_event_before IS NULL OR e.ordinal<p_event_before)
  AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)
   AND n.revisi>e.revisi AND n.id IS DISTINCT FROM p_kecuali AND(p_cutoff IS NULL OR n.tanggal<=p_cutoff)AND(p_event_before IS NULL OR n.ordinal<p_event_before))
  GROUP BY coalesce(i.tagihan_item_id,lajur._item_lama_penjualan47(t,i.legacy_faktur31_id,i.legacy_item31_urutan)))
 SELECT coalesce(jsonb_agg(i.value||jsonb_build_object('penerimaan_minor',coalesce(g.cash_amount,0),'dp_minor',coalesce(g.dp_amount,0),'dibayar_minor',coalesce(g.amount,0),'dibayar_neto_minor',coalesce(g.amount,0)-coalesce(g.vat_amount,0),'dibayar_ppn_minor',coalesce(g.vat_amount,0),
  'retur_minor',coalesce(r.amount,0),'retur_ppn_minor',coalesce(r.vat_amount,0),
  'refund_minor',coalesce(f.amount,0),
  'saldo_bersih_minor',(i.value->>'total_minor')::numeric-coalesce(g.amount,0)-coalesce(r.amount,0)+coalesce(f.amount,0),
  'sisa_minor',greatest((i.value->>'total_minor')::numeric-coalesce(g.amount,0)-coalesce(r.amount,0)+coalesce(f.amount,0),0),
  'kredit_minor',greatest(-((i.value->>'total_minor')::numeric-coalesce(g.amount,0)-coalesce(r.amount,0)+coalesce(f.amount,0)),0))ORDER BY(i.value->>'urutan')::integer),'[]'::jsonb)
 INTO details FROM jsonb_array_elements(base->'item')i(value)LEFT JOIN grouped g ON g.item=(i.value->>'id')::uuid
 LEFT JOIN returned_items r ON r.item=(i.value->>'id')::uuid LEFT JOIN refunded_items f ON f.item=(i.value->>'id')::uuid;
 RETURN base||jsonb_build_object('penerimaan_minor',paid,'dp_minor',advanced,'retur_minor',returned,'refund_minor',refunded,
  'saldo_bersih_minor',net,
  'sisa_minor',(SELECT coalesce(sum((value->>'sisa_minor')::numeric),0)FROM jsonb_array_elements(details)),
  'kredit_minor',(SELECT coalesce(sum((value->>'kredit_minor')::numeric),0)FROM jsonb_array_elements(details)),'item',details);
END $$;
REVOKE ALL ON FUNCTION lajur._dokumen_piutang49(uuid,uuid,date,uuid,bigint),lajur._saldo_piutang49(uuid,uuid,date,uuid,bigint)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._pastikan_sasaran49(t uuid,p_akar uuid)RETURNS uuid
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE base jsonb;old lajur.faktur_barang_stok%ROWTYPE;target uuid;BEGIN
 base:=lajur._dokumen_piutang49(t,p_akar);target:=(base->>'sasaran_id')::uuid;
 SELECT * INTO old FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(t,p_akar);
 IF old.id IS NOT NULL THEN
  INSERT INTO lajur.akar_penjualan47(perusahaan_id,id,jenis,tahun,urutan,nomor,legacy_faktur31_id)
   VALUES(t,p_akar,'tagihan',extract(year FROM old.tanggal)::integer,NULL,old.nomor,p_akar)ON CONFLICT(perusahaan_id,id)DO NOTHING;
  IF NOT EXISTS(SELECT FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id,jenis,nomor,legacy_faktur31_id)=(t,p_akar,'tagihan',old.nomor,p_akar)AND urutan IS NULL)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas faktur lama tidak sesuai sumber';END IF;
  INSERT INTO lajur.sasaran_piutang47(perusahaan_id,id,pelanggan_id,legacy_faktur31_id,snapshot)
   VALUES(t,target,old.pelanggan_id,p_akar,jsonb_build_object('legacy_faktur31',p_akar))ON CONFLICT(perusahaan_id,legacy_faktur31_id)DO NOTHING;
 ELSE
  IF NOT EXISTS(SELECT FROM lajur.sasaran_piutang47 WHERE(perusahaan_id,id,tagihan_akar_id,pelanggan_id)=(t,target,p_akar,(base->>'pelanggan_id')::uuid))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas piutang tidak sesuai sumber tagihan';END IF;
 END IF;
 RETURN target;
END $$;
REVOKE ALL ON FUNCTION lajur._pastikan_sasaran49(uuid,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._isian_penerimaan49(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE r jsonb;k text;d date;amount numeric;part numeric;total numeric:=0;ids uuid[]:='{}';item uuid;rows jsonb:='[]';BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['tanggal','rekening','jumlah','referensi','alokasi_item'])
 OR p-ARRAY['tanggal','rekening','jumlah','referensi','alokasi_item']::text[]<>'{}'::jsonb OR octet_length(p::text)>16384
 OR jsonb_typeof(p->'alokasi_item')IS DISTINCT FROM'array'OR jsonb_array_length(p->'alokasi_item')NOT BETWEEN 1 AND 40 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa kelengkapan Penerimaan dan alokasi item';END IF;
 FOREACH k IN ARRAY ARRAY['tanggal','rekening','jumlah','referensi']LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'string'OR(p->>k)~'[[:cntrl:]]'OR(p->>k)~U&'[\007F-\009F]'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom Penerimaan harus berupa teks sah';END IF;
 END LOOP;
 IF p->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p->>'jumlah'!~'^[0-9]{1,16}([.][0-9]{1,2})?$'
 OR length(btrim(p->>'rekening'))NOT BETWEEN 1 AND 24 OR length(p->>'referensi')>160 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tanggal, rekening dan nominal Penerimaan';END IF;
 d:=(p->>'tanggal')::date;amount:=(p->>'jumlah')::numeric;
 IF d NOT BETWEEN DATE'0001-01-01'AND DATE'9999-12-31'OR amount<=0 OR amount*100>100000000000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau nominal Penerimaan di luar batas';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(p->'alokasi_item')LOOP
  IF jsonb_typeof(r)IS DISTINCT FROM'object'OR NOT(r?&ARRAY['item','jumlah'])OR r-ARRAY['item','jumlah']::text[]<>'{}'::jsonb
  OR jsonb_typeof(r->'item')IS DISTINCT FROM'string'OR jsonb_typeof(r->'jumlah')IS DISTINCT FROM'string'
  OR r->>'jumlah'!~'^[0-9]{1,16}([.][0-9]{1,2})?$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa alokasi Penerimaan per item';END IF;
  item:=(r->>'item')::uuid;part:=(r->>'jumlah')::numeric;
  IF item=ANY(ids)OR part<=0 OR part*100>100000000000000 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alokasi item harus positif dan tidak berulang';END IF;
  ids:=array_append(ids,item);total:=total+part;
  rows:=rows||jsonb_build_array(jsonb_build_object('item',item,'jumlah',trim_scale(part)::text));
 END LOOP;
 IF total<>amount THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah alokasi per item harus sama dengan uang yang diterima';END IF;
 RETURN jsonb_build_object('tanggal',to_char(d,'YYYY-MM-DD'),'rekening',btrim(p->>'rekening'),'jumlah',trim_scale(amount)::text,
  'referensi',btrim(p->>'referensi'),'alokasi_item',rows);
END $$;

CREATE FUNCTION lajur._snapshot_penerimaan49(t uuid,p_tagihan uuid,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb,p_kecuali uuid DEFAULT NULL,p_event_before bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE isi jsonb;base jsonb;old lajur.peristiwa_penjualan47%ROWTYPE;receipt lajur.penerimaan_penjualan47%ROWTYPE;
 hari date;periods jsonb;kas jsonb;old_amount numeric:=0;amount numeric;row jsonb;item jsonb;old_item jsonb;old_part numeric;old_vat numeric;remaining_gross numeric;remaining_vat numeric;
 part numeric;vat numeric;net numeric;sum_vat numeric:=0;rows jsonb:='[]';lines jsonb:='[]';inverse jsonb:='[]';old_journal uuid;account text;BEGIN
 IF p_tagihan IS NULL OR p_akar IS NULL OR p_tagihan=p_akar OR p_revisi IS NULL OR p_revisi NOT BETWEEN 0 AND 2147483646
 OR p_aksi IS NULL OR p_aksi NOT IN('buat','ubah','hapus')OR(p_aksi='buat')IS DISTINCT FROM(p_revisi=0)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau tindakan Penerimaan tidak sah';END IF;
 isi:=lajur._isian_penerimaan49(p_raw);hari:=(isi->>'tanggal')::date;amount:=lajur._minor_uang_penjualan47(isi->>'jumlah');
 base:=lajur._saldo_piutang49(t,p_tagihan,NULL,p_kecuali,p_event_before);
 IF base->>'aksi'IN('hapus','balik')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan sudah dihapus';END IF;
 IF hari<(base->>'tanggal')::date THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pembayaran sebelum tagihan dicatat sebagai uang muka, bukan Penerimaan tagihan';END IF;
 IF p_aksi='buat'AND EXISTS(SELECT FROM lajur.retur_penjualan47 r JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
  WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,(base->>'sasaran_id')::uuid)AND e.tanggal>hari AND e.id IS DISTINCT FROM p_kecuali
  AND(p_event_before IS NULL OR e.ordinal<p_event_before))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada retur bertanggal setelah Penerimaan ini. Penerimaan mundur yang mengubah urutan kredit pelanggan memerlukan penyesuaian tertaut';END IF;
 SELECT e.* INTO old FROM lajur.peristiwa_penjualan47 e WHERE(e.perusahaan_id,e.akar_id)=(t,p_akar)AND e.id IS DISTINCT FROM p_kecuali
 AND(p_event_before IS NULL OR e.ordinal<p_event_before)ORDER BY e.revisi DESC LIMIT 1;
 IF coalesce(old.revisi,0)<>p_revisi OR old.aksi IN('hapus','balik')OR(old.id IS NOT NULL AND old.jenis<>'penerimaan')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penerimaan berubah atau sudah dihapus';END IF;
 IF old.id IS NOT NULL THEN
  SELECT * INTO STRICT receipt FROM lajur.penerimaan_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,old.id);
  IF(receipt.tujuan,receipt.sasaran_piutang_id,receipt.pelanggan_id)IS DISTINCT FROM('tagihan',(base->>'sasaran_id')::uuid,(base->>'pelanggan_id')::uuid)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penerimaan tetap terikat tagihan dan pelanggan asal';END IF;
  IF hari<>old.tanggal THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi salah catat mengikuti tanggal Penerimaan asal';END IF;
  -- A single present-day balancing entry would corrupt earlier cutoffs. Until
  -- dated downstream correction is implemented, do not alter any real return
  -- or refund to unlock this action, including previously reversed history.
  IF EXISTS(SELECT FROM lajur.retur_penjualan47 r JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
   WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,(base->>'sasaran_id')::uuid)AND e.id IS DISTINCT FROM p_kecuali
   AND(p_event_before IS NULL OR e.ordinal<p_event_before))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi/Hapus Penerimaan ini tertahan oleh riwayat retur atau kredit. Koreksi lintas dependensi belum tersedia; transaksi dan pembayaran tetap utuh';END IF;
  IF p_aksi='hapus'AND isi IS DISTINCT FROM old.snapshot->'isian'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Isian berbeda dari Penerimaan yang akan dihapus';END IF;
  old_amount:=receipt.total_minor;
  SELECT jurnal_id INTO STRICT old_journal FROM lajur.kaki_jurnal_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,old.id)AND kaki IN('catat','ganti');
  SELECT coalesce(jsonb_agg(jsonb_build_object('akun',akun,'debit',kredit,'kredit',debit)ORDER BY urutan),'[]'::jsonb)INTO inverse
   FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,old_journal);
 END IF;
 IF p_aksi='hapus'THEN amount:=0;END IF;
 IF amount>old_amount+(base->>'sisa_minor')::numeric THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah melebihi sisa piutang. Kelebihan uang tidak dipindahkan ke kredit pelanggan secara otomatis';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods
  FROM lajur.periode WHERE perusahaan_id=t AND hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal Penerimaan harus berada dalam tepat satu periode terbuka';END IF;
 kas:=lajur._rekening_pembayaran27(t,isi->>'rekening','kas');account:=base->>'akun_piutang';
 IF NOT lajur.akun_faktur_jasa(t,account,'piutang')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun piutang tagihan tidak siap';END IF;
 IF old.id IS NOT NULL AND old.snapshot->>'akun_piutang'IS DISTINCT FROM account THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun kontrol piutang berubah; koreksi memerlukan rekonsiliasi yang tertaut';END IF;
 IF p_aksi<>'hapus'THEN
  FOR row IN SELECT value FROM jsonb_array_elements(isi->'alokasi_item')LOOP
   SELECT value INTO item FROM jsonb_array_elements(base->'item')WHERE value->>'id'=row->>'item';
   IF item IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih item tagihan yang sama, bukan item perusahaan atau dokumen lain';END IF;
   SELECT value INTO old_item FROM jsonb_array_elements(coalesce(old.snapshot->'atribusi','[]'))WHERE value->>'item'=row->>'item';
   old_part:=coalesce((old_item->>'total_minor')::numeric,0);old_vat:=coalesce((old_item->>'ppn_minor')::numeric,0);part:=lajur._minor_uang_penjualan47(row->>'jumlah');
   IF part>old_part+(item->>'sisa_minor')::numeric THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi melebihi sisa item. Pembayaran tidak dipindahkan ke item lain secara otomatis';END IF;
   -- This records the tax composition of a payment, never a second tax point.
   -- Last payment takes the remaining component; cost29 allocation is shared.
   remaining_gross:=(item->>'total_minor')::numeric-(item->>'retur_minor')::numeric-(item->>'dibayar_minor')::numeric+old_part;
   remaining_vat:=(item->>'ppn_minor')::numeric-(item->>'retur_ppn_minor')::numeric-(item->>'dibayar_ppn_minor')::numeric+old_vat;
   IF remaining_gross<=0 OR remaining_vat<0 OR remaining_vat>remaining_gross THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Komponen pajak pembayaran tidak cocok dengan sisa item';END IF;
   IF old_item IS NOT NULL AND part=old_part THEN
    -- A bank/reference-only correction does not rewrite the historical tax
    -- composition of a payment after the invoice's tax details were corrected.
    vat:=old_vat;
   ELSE vat:=lajur._alokasi_biaya29(remaining_gross,remaining_vat,part);END IF;
   net:=part-vat;sum_vat:=sum_vat+vat;
   rows:=rows||jsonb_build_array(jsonb_build_object('item',row->>'item','total_minor',part,'neto_minor',net,'ppn_minor',vat,
    'tagihan_peristiwa_id',base->'peristiwa_id','legacy_faktur31_id',CASE WHEN(base->>'legacy')::boolean THEN p_tagihan END,
    'legacy_item31_urutan',CASE WHEN(base->>'legacy')::boolean THEN item->'legacy_item31_urutan'ELSE'null'::jsonb END));
  END LOOP;
  lines:=jsonb_build_array(jsonb_build_object('akun',isi->>'rekening','debit',amount,'kredit',0),jsonb_build_object('akun',account,'debit',0,'kredit',amount));
 END IF;
 RETURN jsonb_build_object('versi_kontrak',49,'jenis','penerimaan','id',p_akar,'tagihan',p_tagihan,'basis_revisi',p_revisi,'aksi',p_aksi,
  'isian',isi,'sebelum',base,'sesudah',jsonb_build_object('jumlah_minor',amount,'sisa_minor',(base->>'sisa_minor')::numeric+old_amount-amount),
  'akun_piutang',account,'rekening',kas,'pelanggan_id',base->'pelanggan_id','pesanan_id',base->'pesanan_id','sasaran_id',base->'sasaran_id',
  'periode',periods,'atribusi',rows,'neto_minor',amount-sum_vat,'ppn_minor',sum_vat,'total_minor',amount,'asal_jurnal_id',old_journal,
  'expected_jurnal',jsonb_build_object('balik',lajur._baris_penjualan47(inverse),'catat',CASE WHEN p_aksi='buat'THEN lajur._baris_penjualan47(lines)ELSE'[]'::jsonb END,
   'ganti',CASE WHEN p_aksi='ubah'THEN lajur._baris_penjualan47(lines)ELSE'[]'::jsonb END));
END $$;

CREATE FUNCTION lajur.pratinjau_penerimaan47(p_tagihan uuid,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;s jsonb;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();
 s:=lajur._snapshot_penerimaan49(t,p_tagihan,p_akar,p_revisi,p_aksi,p_raw);
 RETURN jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'));
END $$;

CREATE FUNCTION lajur.simpan_penerimaan47(p_tagihan uuid,p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;isi jsonb;body jsonb;known lajur.peristiwa_penjualan47%ROWTYPE;previous lajur.peristiwa_penjualan47%ROWTYPE;
 event_id uuid:=gen_random_uuid();snap jsonb;base jsonb;keys jsonb;num record;row jsonb;target uuid;discard uuid;BEGIN
 PERFORM lajur.awal_manufaktur28();SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF p_key IS NULL OR p_key IN(p_akar,p_tagihan)OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau pratinjau Penerimaan tidak sah';END IF;
 isi:=lajur._isian_penerimaan49(p_raw);body:=jsonb_build_object('tagihan',p_tagihan,'akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'isian',isi,'fingerprint',p_fp);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF known.id IS NOT NULL THEN
  IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'penerimaan',body,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan Penerimaan dipakai untuk tindakan atau isian lain';END IF;RETURN known.id;
 END IF;
 base:=lajur._dokumen_piutang49(t,p_tagihan);
 PERFORM lajur._kunci_pesanan47(t,array_remove(ARRAY[(base->>'pesanan_id')::uuid],NULL));
 keys:=lajur._kunci_operasi_penjualan47(t,p_key,ARRAY['catat','balik','ganti']);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF known.id IS NOT NULL THEN
  IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'penerimaan',body,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan Penerimaan sudah dipakai';END IF;RETURN known.id;
 END IF;
 PERFORM lajur._validasi_kunci_penjualan47(t,keys);PERFORM lajur._kunci_akar_penjualan47(t,ARRAY[p_tagihan,p_akar]);
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t AND(isi->>'tanggal')::date BETWEEN awal AND akhir ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND kode IN(isi->>'rekening',base->>'akun_piutang',
  (SELECT r.akun_kas FROM lajur.penerimaan_penjualan47 r JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
   WHERE(e.perusahaan_id,e.akar_id)=(t,p_akar)ORDER BY e.revisi DESC LIMIT 1))ORDER BY kode FOR SHARE;
 snap:=lajur._snapshot_penerimaan49(t,p_tagihan,p_akar,p_revisi,p_aksi,isi);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan, alokasi atau dampak berubah; isian tetap, hitung kembali';END IF;
 target:=lajur._pastikan_sasaran49(t,p_tagihan);
 SELECT * INTO previous FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id)=(t,p_akar)ORDER BY revisi DESC LIMIT 1;
 IF p_aksi='buat'THEN
  SELECT * INTO STRICT num FROM lajur._nomor_penjualan47(t,'penerimaan',(isi->>'tanggal')::date);
  INSERT INTO lajur.akar_penjualan47(perusahaan_id,id,jenis,tahun,urutan,nomor)VALUES(t,p_akar,'penerimaan',num.tahun,num.urutan,num.nomor);
 END IF;
 INSERT INTO lajur.peristiwa_penjualan47(perusahaan_id,id,akar_id,jenis,revisi,basis_revisi,asal_id,aksi,tanggal,pengguna_id,prinsipal,prinsipal_oid,permintaan_id,payload,fingerprint,snapshot)
 VALUES(t,event_id,p_akar,'penerimaan',p_revisi+1,p_revisi,previous.id,p_aksi,(isi->>'tanggal')::date,a,session_user,role_id,p_key,body,p_fp,snap);
 INSERT INTO lajur.penerimaan_penjualan47(perusahaan_id,peristiwa_id,tujuan,pelanggan_id,sasaran_piutang_id,pesanan_id,akun_kas,neto_minor,ppn_minor,total_minor,referensi)
 VALUES(t,event_id,'tagihan',(snap->>'pelanggan_id')::uuid,target,(snap->>'pesanan_id')::uuid,isi->>'rekening',
  (snap->>'neto_minor')::bigint,(snap->>'ppn_minor')::bigint,(snap->>'total_minor')::bigint,isi->>'referensi');
 FOR row IN SELECT value FROM jsonb_array_elements(snap->'atribusi')LOOP
  INSERT INTO lajur.atribusi_penerimaan47(perusahaan_id,peristiwa_id,id,tagihan_peristiwa_id,tagihan_item_id,legacy_faktur31_id,legacy_item31_urutan,neto_minor,ppn_minor,total_minor,snapshot)
  VALUES(t,event_id,gen_random_uuid(),(row->>'tagihan_peristiwa_id')::uuid,CASE WHEN row->>'tagihan_peristiwa_id'IS NOT NULL THEN(row->>'item')::uuid END,
   (row->>'legacy_faktur31_id')::uuid,(row->>'legacy_item31_urutan')::smallint,(row->>'neto_minor')::bigint,(row->>'ppn_minor')::bigint,(row->>'total_minor')::bigint,row);
 END LOOP;
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'balik',(isi->>'tanggal')::date,snap->'expected_jurnal'->'balik',(keys->>'balik')::uuid,(snap->>'asal_jurnal_id')::uuid);
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'catat',(isi->>'tanggal')::date,snap->'expected_jurnal'->'catat',(keys->>'catat')::uuid);
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'ganti',(isi->>'tanggal')::date,snap->'expected_jurnal'->'ganti',(keys->>'ganti')::uuid);
 PERFORM lajur._reservasi_penjualan47(t,event_id,keys);
 RETURN event_id;
END $$;
REVOKE ALL ON FUNCTION lajur._isian_penerimaan49(jsonb),lajur._snapshot_penerimaan49(uuid,uuid,uuid,integer,text,jsonb,uuid,bigint),
 lajur.pratinjau_penerimaan47(uuid,uuid,integer,text,jsonb),lajur.simpan_penerimaan47(uuid,uuid,integer,uuid,text,jsonb,text)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;


-- Advance/allocation/refund extensions. Existing receipt/reader prefix above is
-- unchanged except the reviewed backdate guard. Every new function stays private.
CREATE FUNCTION lajur._cakupan_aktif_dp49(t uuid,p_atribusi uuid,p_hari date DEFAULT NULL,p_event_before bigint DEFAULT NULL,p_source_before bigint DEFAULT NULL,p_kecuali_source uuid DEFAULT NULL,p_abaikan_akar uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT coalesce(jsonb_agg(to_jsonb(c)||jsonb_build_object('tanggal',coalesce(sj.tanggal,e.tanggal),
  'dipakai_neto_minor',coalesce(u.neto,0),'dipakai_ppn_minor',coalesce(u.ppn,0),'dipakai_minor',coalesce(u.total,0),
  'sisa_neto_minor',c.neto_minor-coalesce(u.neto,0),'sisa_ppn_minor',c.ppn_minor-coalesce(u.ppn,0),'sisa_minor',c.total_minor-coalesce(u.total,0))
  ORDER BY coalesce(sj.tanggal,e.tanggal),c.id),'[]'::jsonb)
 FROM lajur.cakupan_pajak_penyerahan47 c
 LEFT JOIN lajur.versi_pengiriman46 sj ON(sj.perusahaan_id,sj.id)=(c.perusahaan_id,c.pengiriman46_versi_id)
 LEFT JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(c.perusahaan_id,c.tagihan_peristiwa_id)
 LEFT JOIN LATERAL(SELECT sum(p.neto_minor::numeric)neto,sum(p.ppn_minor::numeric)ppn,sum(p.total_minor::numeric)total
  FROM lajur.pemakaian_cakupan_dp47 p JOIN lajur.peristiwa_penjualan47 pe ON(pe.perusahaan_id,pe.id)=(p.perusahaan_id,p.peristiwa_id)
  WHERE(p.perusahaan_id,p.cakupan_id)=(t,c.id)AND pe.aksi NOT IN('hapus','balik')AND pe.akar_id IS DISTINCT FROM p_abaikan_akar AND(p_hari IS NULL OR pe.tanggal<=p_hari)
  AND(p_event_before IS NULL OR pe.ordinal<p_event_before)AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n
   WHERE(n.perusahaan_id,n.akar_id)=(t,pe.akar_id)AND n.revisi>pe.revisi AND(p_hari IS NULL OR n.tanggal<=p_hari)AND(p_event_before IS NULL OR n.ordinal<p_event_before)))u ON true
 WHERE(c.perusahaan_id,c.atribusi_pajak_dp_id)=(t,p_atribusi)
 AND(p_hari IS NULL OR coalesce(sj.tanggal,e.tanggal)<=p_hari)
 AND((c.pengiriman46_versi_id IS NOT NULL AND sj.aksi<>'hapus'AND (p_kecuali_source IS NULL OR sj.akar_id IS DISTINCT FROM(SELECT akar_id FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(t,p_kecuali_source)))
   AND(p_source_before IS NULL OR coalesce(sj.ordinal_balik,sj.ordinal_keluar)<p_source_before)
   AND(p_event_before IS NULL OR coalesce((to_jsonb(sj)->>'dp_event_before54')::bigint,0)<=p_event_before)
   AND NOT EXISTS(SELECT FROM lajur.versi_pengiriman46 n WHERE(n.perusahaan_id,n.akar_id)=(t,sj.akar_id)AND n.revisi>sj.revisi
    AND n.id IS DISTINCT FROM p_kecuali_source AND(p_source_before IS NULL OR coalesce(n.ordinal_balik,n.ordinal_keluar)<p_source_before)
    AND(p_event_before IS NULL OR coalesce((to_jsonb(n)->>'dp_event_before54')::bigint,0)<=p_event_before)))
  OR(c.tagihan_peristiwa_id IS NOT NULL AND e.aksi NOT IN('hapus','balik')AND(p_event_before IS NULL OR e.ordinal<p_event_before)
   AND EXISTS(SELECT FROM lajur.gerakan_penjualan47 g WHERE(g.perusahaan_id,g.peristiwa_id,g.kaki)=(t,e.id,'keluar')AND(p_source_before IS NULL OR g.ordinal<p_source_before))
   AND NOT EXISTS(SELECT FROM lajur.gerakan_penjualan47 b JOIN lajur.peristiwa_penjualan47 be ON(be.perusahaan_id,be.id)=(b.perusahaan_id,b.peristiwa_id)
    WHERE(b.perusahaan_id,b.asal_dokumen_biaya_id)=(t,lajur._id_biaya29(e.id,'masuk'))AND b.kaki='balik'
    AND(p_event_before IS NULL OR be.ordinal<p_event_before)AND(p_source_before IS NULL OR b.ordinal<p_source_before))))
$$;
REVOKE ALL ON FUNCTION lajur._cakupan_aktif_dp49(uuid,uuid,date,bigint,bigint,uuid,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Version hint permits a bounded legacy45 lookup when its lazy registry does
-- not exist yet. A general legacy advance never acquires invented item earmarks.
CREATE FUNCTION lajur._dana_penjualan49(t uuid,p_sumber uuid,p_versi uuid DEFAULT NULL,p_hari date DEFAULT NULL,p_event_before bigint DEFAULT NULL,p_abaikan_akar uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE f lajur.sumber_dana47%ROWTYPE;e lajur.peristiwa_penjualan47%ROWTYPE;r lajur.penerimaan_penjualan47%ROWTYPE;
 ld lajur.versi_dp_pemesanan45%ROWTYPE;lh lajur.dp_pemesanan45%ROWTYPE;dp_part lajur.atribusi_pajak_dp47%ROWTYPE;
 applied numeric;returned numeric;used_n numeric;used_v numeric;used_g numeric;refund_n numeric;refund_v numeric;refund_g numeric;refund_covered numeric;
 amount_n numeric;amount_v numeric;amount_g numeric;items jsonb:='[]';coverage jsonb;cover_g numeric;cover_v numeric;nom text;root_id uuid;v_id uuid;day date;um text;cash text;BEGIN
 SELECT * INTO f FROM lajur.sumber_dana47 WHERE(perusahaan_id,id)=(t,p_sumber);
 IF NOT FOUND THEN
  IF p_versi IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Sumber DP tidak tersedia';END IF;
  SELECT * INTO ld FROM lajur.versi_dp_pemesanan45 WHERE(perusahaan_id,id)=(t,p_versi);
  IF NOT FOUND OR p_sumber<>md5('lajur/dana47/'||t::text||'/'||ld.akar_id::text)::uuid THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Sumber atau versi DP tidak tersedia di perusahaan ini';END IF;
  SELECT * INTO STRICT lh FROM lajur.dp_pemesanan45 WHERE(perusahaan_id,id)=(t,ld.akar_id);
  f.perusahaan_id:=t;f.id:=p_sumber;f.legacy_dp45_id:=ld.akar_id;f.pesanan_id:=lh.pesanan_id;f.pelanggan_id:=lh.pelanggan_id;
 END IF;
 IF f.legacy_dp45_id IS NOT NULL THEN
  SELECT * INTO STRICT lh FROM lajur.dp_pemesanan45 WHERE(perusahaan_id,id)=(t,f.legacy_dp45_id);
  SELECT * INTO ld FROM lajur.versi_dp_pemesanan45 WHERE(perusahaan_id,akar_id)=(t,lh.id)AND(p_hari IS NULL OR tanggal<=p_hari)ORDER BY revisi DESC LIMIT 1;
  IF NOT FOUND OR ld.aksi='hapus'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP sumber dihapus atau belum ada pada tanggal ini';END IF;
  root_id:=lh.id;v_id:=ld.id;day:=ld.tanggal;um:=ld.akun_uang_muka;cash:=ld.akun_kas;amount_n:=ld.jumlah_minor;amount_v:=0;amount_g:=ld.jumlah_minor;nom:=lh.nomor;
 ELSE
  SELECT * INTO e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id,jenis)=(t,f.penerimaan_akar_id,'uang_muka')AND(p_hari IS NULL OR tanggal<=p_hari)
   AND(p_event_before IS NULL OR ordinal<p_event_before)ORDER BY revisi DESC LIMIT 1;
  IF NOT FOUND OR e.aksi IN('hapus','balik')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP sumber dihapus atau belum ada pada tanggal ini';END IF;
  SELECT * INTO STRICT r FROM lajur.penerimaan_penjualan47 WHERE(perusahaan_id,peristiwa_id,tujuan)=(t,e.id,'uang_muka');
  SELECT nomor INTO STRICT nom FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id)=(t,e.akar_id);
  root_id:=e.akar_id;v_id:=e.id;day:=e.tanggal;um:=r.akun_uang_muka;cash:=r.akun_kas;amount_n:=r.neto_minor;amount_v:=r.ppn_minor;amount_g:=r.total_minor;
 END IF;
 SELECT coalesce(sum(a.total_minor::numeric),0)INTO applied FROM lajur.alokasi_dp_penjualan47 a JOIN lajur.peristiwa_penjualan47 pe ON(pe.perusahaan_id,pe.id)=(a.perusahaan_id,a.peristiwa_id)
 WHERE(a.perusahaan_id,a.sumber_dana_id)=(t,p_sumber)AND pe.aksi NOT IN('hapus','balik')AND pe.akar_id IS DISTINCT FROM p_abaikan_akar
 AND(p_hari IS NULL OR pe.tanggal<=p_hari)AND(p_event_before IS NULL OR pe.ordinal<p_event_before)
 AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,pe.akar_id)AND n.revisi>pe.revisi AND(p_hari IS NULL OR n.tanggal<=p_hari)AND(p_event_before IS NULL OR n.ordinal<p_event_before));
 SELECT coalesce(sum(a.total_minor::numeric),0)INTO returned FROM lajur.refund_penjualan47 a JOIN lajur.peristiwa_penjualan47 pe ON(pe.perusahaan_id,pe.id)=(a.perusahaan_id,a.peristiwa_id)
 WHERE(a.perusahaan_id,a.sumber_dana_id)=(t,p_sumber)AND pe.aksi NOT IN('hapus','balik')AND pe.akar_id IS DISTINCT FROM p_abaikan_akar
 AND(p_hari IS NULL OR pe.tanggal<=p_hari)AND(p_event_before IS NULL OR pe.ordinal<p_event_before)
 AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,pe.akar_id)AND n.revisi>pe.revisi AND(p_hari IS NULL OR n.tanggal<=p_hari)AND(p_event_before IS NULL OR n.ordinal<p_event_before));
 IF f.legacy_dp45_id IS NULL THEN
  FOR dp_part IN SELECT * FROM lajur.atribusi_pajak_dp47 WHERE(perusahaan_id,dp47_peristiwa_id)=(t,e.id)ORDER BY pesanan_item_id,id LOOP
   SELECT coalesce(sum(x.neto_minor::numeric),0),coalesce(sum(x.ppn_minor::numeric),0),coalesce(sum(x.total_minor::numeric),0)INTO used_n,used_v,used_g
    FROM lajur.atribusi_alokasi_dp47 x JOIN lajur.peristiwa_penjualan47 pe ON(pe.perusahaan_id,pe.id)=(x.perusahaan_id,x.peristiwa_id)
    WHERE(x.perusahaan_id,x.atribusi_pajak_dp_id)=(t,dp_part.id)AND pe.aksi NOT IN('hapus','balik')AND pe.akar_id IS DISTINCT FROM p_abaikan_akar
    AND(p_hari IS NULL OR pe.tanggal<=p_hari)AND(p_event_before IS NULL OR pe.ordinal<p_event_before)
    AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,pe.akar_id)AND n.revisi>pe.revisi AND(p_hari IS NULL OR n.tanggal<=p_hari)AND(p_event_before IS NULL OR n.ordinal<p_event_before));
   SELECT coalesce(sum(x.neto_minor::numeric),0),coalesce(sum(x.ppn_minor::numeric),0),coalesce(sum(x.total_minor::numeric),0),coalesce(sum(x.bruto_tercakup_minor::numeric),0)
    INTO refund_n,refund_v,refund_g,refund_covered FROM lajur.atribusi_refund_penjualan47 x JOIN lajur.peristiwa_penjualan47 pe ON(pe.perusahaan_id,pe.id)=(x.perusahaan_id,x.peristiwa_id)
    WHERE(x.perusahaan_id,x.atribusi_pajak_dp_id)=(t,dp_part.id)AND pe.aksi NOT IN('hapus','balik')AND pe.akar_id IS DISTINCT FROM p_abaikan_akar
    AND(p_hari IS NULL OR pe.tanggal<=p_hari)AND(p_event_before IS NULL OR pe.ordinal<p_event_before)
    AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,pe.akar_id)AND n.revisi>pe.revisi AND(p_hari IS NULL OR n.tanggal<=p_hari)AND(p_event_before IS NULL OR n.ordinal<p_event_before));
   coverage:=lajur._cakupan_aktif_dp49(t,dp_part.id,p_hari,p_event_before,NULL,NULL,p_abaikan_akar);
   SELECT coalesce(sum((value->>'total_minor')::numeric),0),coalesce(sum((value->>'ppn_minor')::numeric),0)INTO cover_g,cover_v FROM jsonb_array_elements(coverage);
   IF dp_part.total_minor-used_g-refund_g<0 OR dp_part.ppn_minor-used_v-refund_v<0 OR dp_part.neto_minor-used_n-refund_n<0 OR cover_g>dp_part.total_minor THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rekonsiliasi sumber DP per item tidak sesuai';END IF;
   items:=items||jsonb_build_array(to_jsonb(dp_part)||jsonb_build_object('item',dp_part.pesanan_item_id,'cakupan',coverage,
    'dialokasikan_minor',used_g,'direfund_minor',refund_g,'neto_tersedia_minor',dp_part.neto_minor-used_n-refund_n,'ppn_tersedia_minor',dp_part.ppn_minor-used_v-refund_v,
    'tersedia_minor',dp_part.total_minor-used_g-refund_g,'belum_tercakup_minor',dp_part.total_minor-cover_g-(refund_g-refund_covered)));
  END LOOP;
 END IF;
 IF amount_g-applied-returned<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo DP sumber tidak sesuai alokasi dan refund';END IF;
 RETURN jsonb_build_object('id',p_sumber,'akar_id',root_id,'peristiwa_id',v_id,'legacy',f.legacy_dp45_id IS NOT NULL,'pesanan_id',f.pesanan_id,'pelanggan_id',f.pelanggan_id,
  'nomor',nom,'tanggal',day,'akun_uang_muka',um,'akun_kas',cash,'neto_minor',amount_n,'ppn_minor',amount_v,'total_minor',amount_g,
  'dialokasikan_minor',applied,'direfund_minor',returned,'tersedia_minor',amount_g-applied-returned,'item',items);
END $$;
REVOKE ALL ON FUNCTION lajur._dana_penjualan49(uuid,uuid,uuid,date,bigint,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._pastikan_dana49(t uuid,p_sumber uuid,p_versi uuid)RETURNS jsonb
LANGUAGE plpgsql SET search_path=pg_catalog AS $$DECLARE source jsonb;BEGIN
 source:=lajur._dana_penjualan49(t,p_sumber,p_versi);
 IF(source->>'peristiwa_id')::uuid IS DISTINCT FROM p_versi THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi DP berubah; hitung kembali';END IF;
 IF(source->>'legacy')::boolean THEN
  INSERT INTO lajur.sumber_dana47(perusahaan_id,id,pelanggan_id,pesanan_id,legacy_dp45_id,snapshot)
  VALUES(t,p_sumber,(source->>'pelanggan_id')::uuid,(source->>'pesanan_id')::uuid,(source->>'akar_id')::uuid,jsonb_build_object('legacy_dp45',source->>'akar_id'))
  ON CONFLICT(perusahaan_id,legacy_dp45_id)DO NOTHING;
 END IF;
 RETURN source;
END $$;
REVOKE ALL ON FUNCTION lajur._pastikan_dana49(uuid,uuid,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Coverage is only proposed for known modern earmarks. Unknown legacy45 money
-- remains a general untaxed pool until an operator explicitly allocates it.
CREATE FUNCTION lajur._cakupan_penyerahan49(t uuid,p_order uuid,p_order_revisi integer,p_item uuid,p_hari date,p_gross numeric,p_event_before bigint DEFAULT NULL,p_source_before bigint DEFAULT NULL,p_kecuali_source uuid DEFAULT NULL,p_basis text DEFAULT 'bruto')RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE a record;c jsonb;covered numeric;left_gross numeric:=p_gross;take numeric;vat numeric;net numeric;rows jsonb:='[]';total_v numeric:=0;total_n numeric:=0;total_g numeric:=0;take_basis numeric;remaining_n numeric;refund_g numeric;refund_v numeric;refund_covered_g numeric;refund_covered_v numeric;remaining_g numeric;remaining_v numeric;BEGIN
 IF p_basis IS NULL OR p_basis NOT IN('neto','bruto')OR p_gross IS NULL OR p_gross<0 OR p_gross<>trunc(p_gross)OR p_gross>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai penyerahan untuk cakupan DP tidak sah';END IF;
 FOR a IN SELECT x.*,e.ordinal,e.tanggal tanggal_dp FROM lajur.atribusi_pajak_dp47 x
  JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(x.perusahaan_id,x.dp47_peristiwa_id)
  JOIN lajur.penerimaan_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(e.perusahaan_id,e.id)
  WHERE(x.perusahaan_id,x.pesanan_id,x.pesanan_revisi,x.pesanan_item_id)=(t,p_order,p_order_revisi,p_item)
  AND e.jenis='uang_muka'AND e.aksi NOT IN('hapus','balik')AND e.tanggal<=p_hari AND(p_event_before IS NULL OR e.ordinal<p_event_before)
  AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi AND(p_event_before IS NULL OR n.ordinal<p_event_before))
  ORDER BY e.ordinal,x.id LOOP
  EXIT WHEN left_gross=0;
  c:=lajur._cakupan_aktif_dp49(t,a.id,NULL,p_event_before,p_source_before,p_kecuali_source);
  SELECT coalesce(sum((value->>'total_minor')::numeric),0)INTO covered FROM jsonb_array_elements(c);
  SELECT coalesce(sum(x.total_minor::numeric),0),coalesce(sum(x.ppn_minor::numeric),0),coalesce(sum(x.bruto_tercakup_minor::numeric),0),coalesce(sum(x.ppn_tercakup_minor::numeric),0)
   INTO refund_g,refund_v,refund_covered_g,refund_covered_v FROM lajur.atribusi_refund_penjualan47 x
   JOIN lajur.peristiwa_penjualan47 pe ON(pe.perusahaan_id,pe.id)=(x.perusahaan_id,x.peristiwa_id)
   WHERE(x.perusahaan_id,x.atribusi_pajak_dp_id)=(t,a.id)AND pe.aksi NOT IN('hapus','balik')AND(p_event_before IS NULL OR pe.ordinal<p_event_before)
   AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,pe.akar_id)AND n.revisi>pe.revisi AND(p_event_before IS NULL OR n.ordinal<p_event_before));
  remaining_g:=a.total_minor-covered-(refund_g-refund_covered_g);
  SELECT a.ppn_minor-coalesce(sum((value->>'ppn_minor')::numeric),0)-(refund_v-refund_covered_v)INTO remaining_v FROM jsonb_array_elements(c);
  IF remaining_g<0 OR remaining_v<0 OR remaining_v>remaining_g THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo cakupan DP tidak sesuai sumber';END IF;
  IF remaining_g=0 THEN CONTINUE;END IF;
  remaining_n:=remaining_g-remaining_v;
  IF p_basis='neto'THEN
   IF remaining_n<=0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Cakupan DP menyisakan PPN tanpa dasar neto';END IF;
   net:=least(left_gross,remaining_n);vat:=lajur._alokasi_biaya29(remaining_n,remaining_v,net);take:=net+vat;take_basis:=net;
  ELSE take:=least(left_gross,remaining_g);vat:=lajur._alokasi_biaya29(remaining_g,remaining_v,take);net:=take-vat;take_basis:=take;END IF;
  rows:=rows||jsonb_build_array(jsonb_build_object('atribusi_pajak_dp_id',a.id,'sumber_dana_id',a.sumber_dana_id,'dp47_peristiwa_id',a.dp47_peristiwa_id,
   'pesanan_id',a.pesanan_id,'pesanan_revisi',a.pesanan_revisi,'pesanan_item_id',a.pesanan_item_id,'neto_minor',net,'ppn_minor',vat,'total_minor',take,
   'akun_uang_muka',a.akun_uang_muka,'akun_ppn',a.akun_ppn,'versi_pajak_id',a.versi_pajak_id,'snapshot',a.snapshot));
  left_gross:=left_gross-take_basis;total_v:=total_v+vat;total_n:=total_n+net;total_g:=total_g+take;
 END LOOP;
 RETURN jsonb_build_object('item',p_item,'requested_minor',p_gross,'basis',p_basis,'basis_covered_minor',p_gross-left_gross,'covered_minor',total_g,'covered_neto_minor',total_n,'ppn_minor',total_v,'rows',rows);
END $$;
REVOKE ALL ON FUNCTION lajur._cakupan_penyerahan49(uuid,uuid,integer,uuid,date,numeric,bigint,bigint,uuid,text)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._aktual_penjualan49(t uuid,p_jenis text,p_event_before bigint DEFAULT NULL,p_abaikan_akar uuid DEFAULT NULL)RETURNS SETOF lajur.peristiwa_penjualan47
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT e.* FROM lajur.peristiwa_penjualan47 e WHERE(e.perusahaan_id,e.jenis)=(t,p_jenis)AND e.aksi NOT IN('hapus','balik')
 AND e.akar_id IS DISTINCT FROM p_abaikan_akar AND(p_event_before IS NULL OR e.ordinal<p_event_before)
 AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi AND(p_event_before IS NULL OR n.ordinal<p_event_before))
$$;
REVOKE ALL ON FUNCTION lajur._aktual_penjualan49(uuid,text,bigint,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._kapasitas_pesanan_dp49(t uuid,p_order uuid,p_event_before bigint DEFAULT NULL,p_abaikan_akar uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE q lajur.versi_pemesanan44%ROWTYPE;legacy_g numeric;modern_g numeric;cash_g numeric;refund_g numeric;return_g numeric;delta_g numeric;BEGIN
 SELECT * INTO STRICT q FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,akar_id)=(t,p_order)ORDER BY revisi DESC LIMIT 1;
 SELECT coalesce(sum(v.jumlah_minor::numeric),0)INTO legacy_g FROM lajur.versi_dp_pemesanan45 v WHERE(v.perusahaan_id,v.pesanan_id)=(t,p_order)
 AND v.aksi<>'hapus'AND NOT EXISTS(SELECT FROM lajur.versi_dp_pemesanan45 n WHERE(n.perusahaan_id,n.akar_id)=(t,v.akar_id)AND n.revisi>v.revisi);
 SELECT coalesce(sum(r.total_minor::numeric),0)INTO modern_g FROM lajur._aktual_penjualan49(t,'uang_muka',p_event_before,p_abaikan_akar)e
 JOIN lajur.penerimaan_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(t,e.id)WHERE r.pesanan_id=p_order;
 SELECT coalesce(sum(r.total_minor::numeric),0)INTO cash_g FROM lajur._aktual_penjualan49(t,'penerimaan',p_event_before)e
 JOIN lajur.penerimaan_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(t,e.id)JOIN lajur.sasaran_piutang47 s ON(s.perusahaan_id,s.id)=(t,r.sasaran_piutang_id)
 JOIN lajur._aktual_penjualan49(t,'tagihan',p_event_before)ie ON ie.akar_id=s.tagihan_akar_id JOIN lajur.tagihan_barang47 h ON(h.perusahaan_id,h.peristiwa_id)=(t,ie.id)WHERE h.pesanan_id=p_order;
 SELECT coalesce(sum(r.total_minor::numeric),0)INTO refund_g FROM lajur._aktual_penjualan49(t,'refund',p_event_before)e
 JOIN lajur.refund_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(t,e.id)
 LEFT JOIN lajur.sumber_dana47 f ON(f.perusahaan_id,f.id)=(t,r.sumber_dana_id)
 LEFT JOIN lajur.retur_penjualan47 origin ON(origin.perusahaan_id,origin.peristiwa_id)=(t,r.retur_peristiwa_id)
 LEFT JOIN lajur.sasaran_piutang47 target ON(target.perusahaan_id,target.id)=(t,origin.sasaran_piutang_id)
 WHERE f.pesanan_id=p_order OR EXISTS(SELECT FROM lajur._aktual_penjualan49(t,'tagihan',p_event_before)ie JOIN lajur.tagihan_barang47 h ON(h.perusahaan_id,h.peristiwa_id)=(t,ie.id)
  WHERE ie.akar_id=target.tagihan_akar_id AND h.pesanan_id=p_order);
 SELECT coalesce(sum(r.total_minor::numeric),0)INTO return_g FROM lajur._aktual_penjualan49(t,'retur',p_event_before)e
 JOIN lajur.retur_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(t,e.id)JOIN lajur.sasaran_piutang47 target ON(target.perusahaan_id,target.id)=(t,r.sasaran_piutang_id)
 JOIN lajur._aktual_penjualan49(t,'tagihan',p_event_before)ie ON ie.akar_id=target.tagihan_akar_id JOIN lajur.tagihan_barang47 h ON(h.perusahaan_id,h.peristiwa_id)=(t,ie.id)WHERE h.pesanan_id=p_order;
 SELECT coalesce(sum(i.penyesuaian_neto_minor::numeric+i.ppn_minor-coalesce((i.snapshot->>'sumber_ppn_minor')::numeric,0)),0)INTO delta_g
 FROM lajur._aktual_penjualan49(t,'tagihan',p_event_before)e JOIN lajur.tagihan_barang47 h ON(h.perusahaan_id,h.peristiwa_id)=(t,e.id)
 JOIN lajur.item_tagihan_barang47 i ON(i.perusahaan_id,i.peristiwa_id)=(t,e.id)WHERE h.pesanan_id=p_order AND h.mode='dari_pengiriman';
 RETURN jsonb_build_object('pesanan',q.akar_id,'versi',q.id,'revisi',q.revisi,'legacy_pool_minor',legacy_g,'modern_dp_minor',modern_g,
  'penerimaan_tagihan_minor',cash_g,'refund_minor',refund_g,'retur_minor',return_g,'penyesuaian_harga_minor',delta_g,
  'kas_bersih_minor',legacy_g+modern_g+cash_g-refund_g,'gross_kontrak_minor',q.total_minor+delta_g-return_g,
  'kapasitas_kas_global_minor',q.total_minor+delta_g-return_g-legacy_g-modern_g-cash_g+refund_g,
  'aturan',CASE WHEN legacy_g>0 THEN'legacy_tanpa_ppn_global_cash_cap_v1'ELSE'modern_attributed_net_or_gross_unhanded_caps_v1'END);
END $$;
REVOKE ALL ON FUNCTION lajur._kapasitas_pesanan_dp49(uuid,uuid,bigint,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._cadangan_dp_item49(t uuid,p_order uuid,p_item uuid,p_event_before bigint DEFAULT NULL,p_abaikan_akar uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE a record;c jsonb;cg numeric;cn numeric;cv numeric;rg numeric;rn numeric;rv numeric;rcg numeric;rcv numeric;
 total_g numeric:=0;total_n numeric:=0;total_v numeric:=0;BEGIN
 FOR a IN SELECT x.* FROM lajur._aktual_penjualan49(t,'uang_muka',p_event_before,p_abaikan_akar)e
 JOIN lajur.atribusi_pajak_dp47 x ON(x.perusahaan_id,x.dp47_peristiwa_id)=(t,e.id)
 WHERE(x.pesanan_id,x.pesanan_item_id)=(p_order,p_item)ORDER BY e.ordinal,x.id LOOP
  c:=lajur._cakupan_aktif_dp49(t,a.id,NULL,p_event_before);
  SELECT coalesce(sum((value->>'total_minor')::numeric),0),coalesce(sum((value->>'neto_minor')::numeric),0),coalesce(sum((value->>'ppn_minor')::numeric),0)INTO cg,cn,cv FROM jsonb_array_elements(c);
  SELECT coalesce(sum(x.total_minor::numeric),0),coalesce(sum(x.neto_minor::numeric),0),coalesce(sum(x.ppn_minor::numeric),0),
   coalesce(sum(x.bruto_tercakup_minor::numeric),0),coalesce(sum(x.ppn_tercakup_minor::numeric),0)INTO rg,rn,rv,rcg,rcv
   FROM lajur._aktual_penjualan49(t,'refund',p_event_before)e JOIN lajur.atribusi_refund_penjualan47 x ON(x.perusahaan_id,x.peristiwa_id)=(t,e.id)
   WHERE x.atribusi_pajak_dp_id=a.id;
  IF a.total_minor-cg-(rg-rcg)<0 OR a.neto_minor-cn-(rn-(rcg-rcv))<0 OR a.ppn_minor-cv-(rv-rcv)<0 THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Cadangan DP item tidak cocok dengan cakupan dan refund';END IF;
  total_g:=total_g+a.total_minor-cg-(rg-rcg);total_n:=total_n+a.neto_minor-cn-(rn-(rcg-rcv));total_v:=total_v+a.ppn_minor-cv-(rv-rcv);
 END LOOP;
 RETURN jsonb_build_object('neto_minor',total_n,'ppn_minor',total_v,'total_minor',total_g);
END $$;
REVOKE ALL ON FUNCTION lajur._cadangan_dp_item49(uuid,uuid,uuid,bigint,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._isian_dp_penjualan49(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$DECLARE x jsonb;BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?'akun_uang_muka')OR jsonb_typeof(p->'akun_uang_muka')IS DISTINCT FROM'string'
 OR length(btrim(p->>'akun_uang_muka'))NOT BETWEEN 1 AND 24 OR(p->>'akun_uang_muka')~'[[:cntrl:]]'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun kewajiban uang muka pelanggan';END IF;
 x:=lajur._isian_penerimaan49(p-'akun_uang_muka');
 IF x->>'rekening'=btrim(p->>'akun_uang_muka')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kas dan kewajiban uang muka harus berbeda';END IF;
 RETURN x||jsonb_build_object('akun_uang_muka',btrim(p->>'akun_uang_muka'));
END $$;
REVOKE ALL ON FUNCTION lajur._isian_dp_penjualan49(jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_dp_penjualan49(t uuid,p_order uuid,p_order_revisi integer,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb,p_kecuali uuid DEFAULT NULL,p_event_before bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE isi jsonb;old lajur.peristiwa_penjualan47%ROWTYPE;q lajur.versi_pemesanan44%ROWTYPE;receipt lajur.penerimaan_penjualan47%ROWTYPE;
 comm jsonb;r jsonb;raw_item jsonb;item jsonb;prior jsonb;reserve jsonb;capacity jsonb;periods jsonb;tax record;part numeric;n numeric;v numeric;amount numeric;sum_n numeric:=0;sum_v numeric:=0;
 handed_n numeric;handed_g numeric;remaining_basis numeric;requested_basis numeric;basis text;rows jsonb:='[]';signed jsonb:='[]';lines jsonb:='[]';inverse jsonb:='[]';j uuid;cash jsonb;um jsonb;
BEGIN
 IF p_order IS NULL OR p_akar IS NULL OR p_order=p_akar OR p_order_revisi IS NULL OR p_order_revisi<1 OR p_revisi IS NULL OR p_revisi NOT BETWEEN 0 AND 2147483646
 OR p_aksi IS NULL OR p_aksi NOT IN('buat','ubah','hapus')OR(p_aksi='buat')IS DISTINCT FROM(p_revisi=0)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, versi atau tindakan uang muka tidak sah';END IF;
 isi:=lajur._isian_dp_penjualan49(p_raw);amount:=lajur._minor_uang_penjualan47(isi->>'jumlah');
 SELECT * INTO q FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,akar_id,revisi)=(t,p_order,p_order_revisi);
 IF NOT FOUND OR q.status<>'open'OR EXISTS(SELECT FROM lajur.versi_pemesanan44 x WHERE(x.perusahaan_id,x.akar_id)=(t,p_order)AND x.revisi>q.revisi)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan berubah atau tidak aktif';END IF;
 IF(isi->>'tanggal')::date<q.tanggal THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal uang muka tidak boleh sebelum pesanan sumber';END IF;
 SELECT * INTO old FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id)=(t,p_akar)AND id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR ordinal<p_event_before)ORDER BY revisi DESC LIMIT 1;
 IF coalesce(old.revisi,0)<>p_revisi OR old.aksi IN('hapus','balik')OR(old.id IS NOT NULL AND old.jenis<>'uang_muka')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Uang muka berubah atau sudah dihapus';END IF;
 IF old.id IS NOT NULL THEN
  SELECT * INTO STRICT receipt FROM lajur.penerimaan_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,old.id);
  IF receipt.pesanan_id<>p_order OR receipt.pelanggan_id<>q.pelanggan_id OR(isi->>'tanggal')::date<>old.tanggal THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pesanan, pelanggan dan tanggal uang muka mengikuti transaksi asal';END IF;
  IF EXISTS(SELECT FROM lajur.atribusi_pajak_dp47 a JOIN lajur.cakupan_pajak_penyerahan47 c ON(c.perusahaan_id,c.atribusi_pajak_dp_id)=(a.perusahaan_id,a.id)
    WHERE(a.perusahaan_id,a.sumber_dana_id)=(t,md5('lajur/dana47/'||t::text||'/'||p_akar::text)::uuid)
    AND(p_event_before IS NULL OR(c.pengiriman46_versi_id IS NOT NULL AND EXISTS(SELECT FROM lajur.versi_pengiriman46 z WHERE(z.perusahaan_id,z.id)=(t,c.pengiriman46_versi_id)
     AND coalesce((to_jsonb(z)->>'dp_event_before54')::bigint,0)<=p_event_before))OR(c.tagihan_peristiwa_id IS NOT NULL AND EXISTS(SELECT FROM lajur.peristiwa_penjualan47 z WHERE(z.perusahaan_id,z.id)=(t,c.tagihan_peristiwa_id)AND z.ordinal<p_event_before))))
   OR EXISTS(SELECT FROM lajur.alokasi_dp_penjualan47 a JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(a.perusahaan_id,a.peristiwa_id)
    WHERE(a.perusahaan_id,a.sumber_dana_id)=(t,md5('lajur/dana47/'||t::text||'/'||p_akar::text)::uuid)AND(p_event_before IS NULL OR e.ordinal<p_event_before))
   OR EXISTS(SELECT FROM lajur.refund_penjualan47 a JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(a.perusahaan_id,a.peristiwa_id)
    WHERE(a.perusahaan_id,a.sumber_dana_id)=(t,md5('lajur/dana47/'||t::text||'/'||p_akar::text)::uuid)AND(p_event_before IS NULL OR e.ordinal<p_event_before))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Uang muka mempunyai riwayat penyerahan, perhitungan atau refund. Koreksi lintas dependensi memerlukan penyesuaian tertaut; uang nyata dan dokumen lama tidak dihapus';END IF;
  IF p_aksi='hapus'AND isi IS DISTINCT FROM old.snapshot->'isian'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Isian Hapus harus sama dengan uang muka asal';END IF;
  SELECT jurnal_id INTO STRICT j FROM lajur.kaki_jurnal_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,old.id)AND kaki IN('catat','ganti');
  SELECT lajur._baris_penjualan47(jsonb_agg(jsonb_build_object('akun',akun,'debit',kredit,'kredit',debit)ORDER BY urutan))INTO inverse FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,j);
 END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods FROM lajur.periode WHERE perusahaan_id=t AND(isi->>'tanggal')::date BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal uang muka harus berada dalam tepat satu periode terbuka';END IF;
 cash:=lajur._rekening_pembayaran27(t,isi->>'rekening','kas');um:=lajur._rekening_pembayaran27(t,isi->>'akun_uang_muka','utang');
 IF EXISTS(SELECT FROM lajur.versi_pajak v JOIN lajur.pajak p ON(p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)WHERE v.perusahaan_id=t AND p.arah='jual'AND v.akun=isi->>'akun_uang_muka')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Uang muka harus memakai kewajiban pelanggan yang terpisah dari PPN';END IF;
 capacity:=lajur._kapasitas_pesanan_dp49(t,p_order,p_event_before,p_akar);
 IF(capacity->>'legacy_pool_minor')::numeric>0 AND NOT lajur._tanpa_pajak_dp45(q.snapshot)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan memiliki DP lama tanpa atribusi pajak/item. Pool lama tidak dipaksakan menjadi DP berpajak';END IF;
 IF p_aksi='hapus'THEN amount:=0;
 ELSE
  -- Force a fresh tax calculation at the actual cash date while retaining the
  -- immutable commercial master of the source order. Never reuse a quote's tax
  -- estimate as the tax event merely because its quantities remain unchanged.
  IF old.id IS NOT NULL AND isi->'alokasi_item'=old.snapshot->'isian'->'alokasi_item'THEN comm:=q.snapshot;
  ELSE comm:=lajur._snapshot_penawaran43(t,(q.snapshot->'isian')||jsonb_build_object('tanggal',isi->>'tanggal','jatuh_tempo',''),jsonb_set(q.snapshot,'{isian,tanggal}','null'::jsonb));END IF;
  basis:=CASE WHEN(q.snapshot->'isian'->>'harga_termasuk_pajak')::boolean THEN'bruto'ELSE'neto'END;
  FOR r IN SELECT value FROM jsonb_array_elements(isi->'alokasi_item')LOOP
   SELECT value INTO item FROM jsonb_array_elements(comm->'item')WHERE value->>'id'=r->>'item';
   SELECT value INTO raw_item FROM jsonb_array_elements(q.snapshot->'isian'->'item')WHERE value->>'id'=r->>'item';
   IF item IS NULL OR raw_item IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Atribusi DP harus menunjuk item pesanan sumber, bukan item tagihan atau perusahaan lain';END IF;
   part:=lajur._minor_uang_penjualan47(r->>'jumlah');
   IF old.id IS NOT NULL AND isi->'alokasi_item'=old.snapshot->'isian'->'alokasi_item'THEN
    SELECT value INTO STRICT prior FROM jsonb_array_elements(old.snapshot->'atribusi')WHERE value->>'item'=r->>'item';
    n:=(prior->>'neto_minor')::numeric;v:=(prior->>'ppn_minor')::numeric;item:=item||jsonb_build_object('pajak',prior->'pajak');
   ELSE
    SELECT * INTO tax FROM lajur.hitung_ppn_faktur_jasa(t,(isi->>'tanggal')::date,part,CASE WHEN raw_item->>'versi_ppn'=''THEN'tanpa'ELSE'termasuk'END,raw_item->>'versi_ppn');
    n:=tax.neto;v:=tax.pajak;item:=item||jsonb_build_object('pajak',tax.snapshot);
   END IF;
   IF n<=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Neto uang muka setelah pembulatan harus sedikitnya satu sen; gabungkan nominal sebelum menyimpan';END IF;
   SELECT coalesce(sum(coalesce((s.snapshot->'pajak47'->>'neto_minor')::numeric,s.nilai::numeric)),0),coalesce(sum(s.nilai::numeric),0)INTO handed_n,handed_g
    FROM lajur.versi_pengiriman46 s WHERE(s.perusahaan_id,s.pesanan_id,s.item_id)=(t,p_order,(r->>'item')::uuid)AND s.aksi<>'hapus'
    AND(p_event_before IS NULL OR coalesce((to_jsonb(s)->>'dp_event_before54')::bigint,0)<=p_event_before)
    AND NOT EXISTS(SELECT FROM lajur.versi_pengiriman46 z WHERE(z.perusahaan_id,z.akar_id)=(t,s.akar_id)AND z.revisi>s.revisi
     AND(p_event_before IS NULL OR coalesce((to_jsonb(z)->>'dp_event_before54')::bigint,0)<=p_event_before));
   reserve:=lajur._cadangan_dp_item49(t,p_order,(r->>'item')::uuid,p_event_before,p_akar);
   remaining_basis:=CASE WHEN basis='neto'THEN(item->>'neto_minor')::numeric-handed_n-(reserve->>'neto_minor')::numeric ELSE(item->>'total_minor')::numeric-handed_g-(reserve->>'total_minor')::numeric END;
   requested_basis:=CASE WHEN basis='neto'THEN n ELSE part END;
   IF remaining_basis<0 OR requested_basis>remaining_basis THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Atribusi DP melebihi bagian item yang belum diserahterimakan dan belum didanai. Pembayaran barang yang sudah diserahkan dicatat melalui Tagihan dan Penerimaan';END IF;
   rows:=rows||jsonb_build_array(jsonb_build_object('item',r->>'item','pesanan',p_order,'pesanan_revisi',q.revisi,'neto_minor',n,'ppn_minor',v,'total_minor',part,
    'pajak',item->'pajak','versi_ppn',raw_item->>'versi_ppn','basis',basis,'kapasitas_basis_sebelum',remaining_basis,'kapasitas_basis_sesudah',remaining_basis-requested_basis,
    'sudah_diserahkan_neto_minor',handed_n,'sudah_diserahkan_minor',handed_g,'cadangan_dp',reserve));
   sum_n:=sum_n+n;sum_v:=sum_v+v;
   IF v>0 THEN signed:=signed||jsonb_build_array(jsonb_build_object('akun',item->'pajak'->>'akun_katalog','nilai',-v));END IF;
  END LOOP;
  IF sum_n+sum_v<>amount THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Komponen DP tidak sama dengan uang diterima';END IF;
  IF(capacity->>'legacy_pool_minor')::numeric>0 AND amount>(capacity->>'kapasitas_kas_global_minor')::numeric THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Uang diterima melebihi sisa kontrak setelah DP lama, penerimaan, retur, penyesuaian harga dan refund';END IF;
  signed:=signed||jsonb_build_array(jsonb_build_object('akun',isi->>'rekening','nilai',amount),jsonb_build_object('akun',isi->>'akun_uang_muka','nilai',-sum_n));
  lines:=lajur._baris_penjualan47(lajur._baris_tagihan48(t,signed));
 END IF;
 RETURN jsonb_build_object('versi_kontrak',49,'jenis','uang_muka','isian',isi,'pesanan',p_order,'pesanan_versi',q.id,'pesanan_revisi',q.revisi,'pelanggan',q.pelanggan_id,
  'tanggal',isi->>'tanggal','periode',periods,'kapasitas',capacity,'atribusi',rows,'neto_minor',sum_n,'ppn_minor',sum_v,'total_minor',amount,
  'akun_uang_muka',isi->>'akun_uang_muka','akun_kas',isi->>'rekening','asal_peristiwa',old.id,'asal_jurnal_id',j,
  'expected_jurnal',jsonb_build_object('balik',inverse,'catat',CASE WHEN p_aksi='buat'THEN lines ELSE'[]'::jsonb END,'ganti',CASE WHEN p_aksi='ubah'THEN lines ELSE'[]'::jsonb END));
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_dp_penjualan49(uuid,uuid,integer,uuid,integer,text,jsonb,uuid,bigint)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_dp_penjualan47(p_order uuid,p_order_revisi integer,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE t uuid;s jsonb;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();s:=lajur._snapshot_dp_penjualan49(t,p_order,p_order_revisi,p_akar,p_revisi,p_aksi,p_raw);
 RETURN jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'));END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_dp_penjualan47(uuid,integer,uuid,integer,text,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.simpan_dp_penjualan47(p_order uuid,p_order_revisi integer,p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;raw jsonb;body jsonb;snap jsonb;keys jsonb;event_id uuid:=gen_random_uuid();known lajur.peristiwa_penjualan47%ROWTYPE;old lajur.peristiwa_penjualan47%ROWTYPE;
 fund uuid;aid uuid;pid uuid;r jsonb;num record;discard uuid;BEGIN
 PERFORM lajur.awal_manufaktur28();SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 PERFORM pg_advisory_xact_lock_shared(7146094,hashtext(t::text));
 IF p_key IS NULL OR p_key IN(p_akar,p_order)OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci atau ringkasan uang muka tidak sah';END IF;
 raw:=lajur._isian_dp_penjualan49(p_raw);body:=jsonb_build_object('pesanan',p_order,'basis_order',p_order_revisi,'akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'isian',raw,'fingerprint',p_fp);
 PERFORM lajur._kunci_pesanan47(t,ARRAY[p_order]);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'uang_muka',body,a,session_user::name,role_id)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan DP dipakai untuk tindakan lain';END IF;RETURN known.id;END IF;
 keys:=lajur._kunci_operasi_penjualan47(t,p_key,ARRAY['balik','catat','ganti']);PERFORM lajur._kunci_akar_penjualan47(t,ARRAY[p_akar]);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'uang_muka',body,a,session_user::name,role_id)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan DP sudah dipakai';END IF;RETURN known.id;END IF;
 PERFORM lajur._validasi_kunci_penjualan47(t,keys);
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t AND(raw->>'tanggal')::date BETWEEN awal AND akhir ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND kode IN(raw->>'rekening',raw->>'akun_uang_muka')ORDER BY kode FOR SHARE;
 snap:=lajur._snapshot_dp_penjualan49(t,p_order,p_order_revisi,p_akar,p_revisi,p_aksi,raw);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan, DP, penyerahan atau dampak berubah; isian tetap, hitung kembali';END IF;
 fund:=md5('lajur/dana47/'||t::text||'/'||p_akar::text)::uuid;
 IF p_aksi='buat'THEN
  SELECT * INTO STRICT num FROM lajur._nomor_penjualan47(t,'uang_muka',(raw->>'tanggal')::date);
  INSERT INTO lajur.akar_penjualan47(perusahaan_id,id,jenis,tahun,urutan,nomor)VALUES(t,p_akar,'uang_muka',num.tahun,num.urutan,num.nomor);
 ELSE SELECT * INTO STRICT old FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id,revisi)=(t,p_akar,p_revisi);END IF;
 INSERT INTO lajur.peristiwa_penjualan47(perusahaan_id,id,akar_id,jenis,revisi,basis_revisi,asal_id,aksi,tanggal,pengguna_id,prinsipal,prinsipal_oid,permintaan_id,payload,fingerprint,snapshot)
 VALUES(t,event_id,p_akar,'uang_muka',p_revisi+1,p_revisi,old.id,p_aksi,(raw->>'tanggal')::date,a,session_user,role_id,p_key,body,p_fp,snap);
 INSERT INTO lajur.penerimaan_penjualan47(perusahaan_id,peristiwa_id,jenis,tujuan,pelanggan_id,pesanan_id,akun_kas,akun_uang_muka,akun_clearing_ppn,neto_minor,ppn_minor,total_minor,referensi)
 VALUES(t,event_id,'uang_muka','uang_muka',(snap->>'pelanggan')::uuid,p_order,raw->>'rekening',raw->>'akun_uang_muka',CASE WHEN(snap->>'ppn_minor')::numeric>0 THEN raw->>'akun_uang_muka'END,
  (snap->>'neto_minor')::bigint,(snap->>'ppn_minor')::bigint,(snap->>'total_minor')::bigint,raw->>'referensi');
 IF p_aksi='buat'THEN INSERT INTO lajur.sumber_dana47(perusahaan_id,id,pelanggan_id,pesanan_id,penerimaan_akar_id,snapshot)
  VALUES(t,fund,(snap->>'pelanggan')::uuid,p_order,p_akar,jsonb_build_object('uang_muka',p_akar));END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(snap->'atribusi')LOOP
  aid:=md5('lajur/dp-item49/'||event_id::text||'/'||(r->>'item'))::uuid;pid:=md5('lajur/dp-pajak49/'||event_id::text||'/'||(r->>'item'))::uuid;
  INSERT INTO lajur.atribusi_penerimaan47(perusahaan_id,peristiwa_id,id,pesanan_id,pesanan_revisi,pesanan_item_id,neto_minor,ppn_minor,total_minor,snapshot)
  VALUES(t,event_id,aid,p_order,p_order_revisi,(r->>'item')::uuid,(r->>'neto_minor')::bigint,(r->>'ppn_minor')::bigint,(r->>'total_minor')::bigint,r);
  INSERT INTO lajur.atribusi_pajak_dp47(perusahaan_id,id,peristiwa_id,sumber_dana_id,dp47_peristiwa_id,atribusi_penerimaan_id,pesanan_id,pesanan_revisi,pesanan_item_id,
   pajak_id,versi_pajak_id,perlakuan_pajak,tanggal_pajak,neto_minor,dpp_minor,ppn_minor,total_minor,akun_ppn,akun_uang_muka,akun_clearing_ppn,snapshot)
  VALUES(t,pid,event_id,fund,event_id,aid,p_order,p_order_revisi,(r->>'item')::uuid,(r->'pajak'->>'pajak_id')::uuid,(r->'pajak'->>'versi_id')::uuid,
   coalesce(r->'pajak'->>'perlakuan','tanpa_pajak'),(raw->>'tanggal')::date,(r->>'neto_minor')::bigint,
   CASE WHEN r->'pajak'IS NULL OR r->'pajak'='null'::jsonb THEN(r->>'neto_minor')::bigint ELSE round((r->>'neto_minor')::numeric*(r->'pajak'->>'pembilang')::numeric/(r->'pajak'->>'penyebut')::numeric)::bigint END,
   (r->>'ppn_minor')::bigint,(r->>'total_minor')::bigint,r->'pajak'->>'akun_katalog',raw->>'akun_uang_muka',CASE WHEN(r->>'ppn_minor')::numeric>0 THEN raw->>'akun_uang_muka'END,r);
 END LOOP;
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'balik',(raw->>'tanggal')::date,snap->'expected_jurnal'->'balik',(keys->>'balik')::uuid,(snap->>'asal_jurnal_id')::uuid);
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'catat',(raw->>'tanggal')::date,snap->'expected_jurnal'->'catat',(keys->>'catat')::uuid);
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'ganti',(raw->>'tanggal')::date,snap->'expected_jurnal'->'ganti',(keys->>'ganti')::uuid);
 PERFORM lajur._reservasi_penjualan47(t,event_id,keys);RETURN event_id;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_dp_penjualan47(uuid,integer,uuid,integer,uuid,text,jsonb,text)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._isian_alokasi_dp49(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$DECLARE amount numeric;x jsonb;BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['tanggal','referensi','alokasi_item'])OR p-ARRAY['tanggal','referensi','alokasi_item']::text[]<>'{}'
 OR jsonb_typeof(p->'alokasi_item')IS DISTINCT FROM'array'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa isian perhitungan DP';END IF;
 IF jsonb_array_length(p->'alokasi_item')NOT BETWEEN 1 AND 40 OR EXISTS(SELECT FROM jsonb_array_elements(p->'alokasi_item')r
  WHERE jsonb_typeof(r)IS DISTINCT FROM'object'OR jsonb_typeof(r->'jumlah')IS DISTINCT FROM'string'OR r->>'jumlah'!~'^[0-9]{1,16}([.][0-9]{1,2})?$')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi perhitungan DP positif per item';END IF;
 SELECT sum((value->>'jumlah')::numeric)INTO amount FROM jsonb_array_elements(p->'alokasi_item');
 x:=lajur._isian_penerimaan49(p||jsonb_build_object('rekening','alokasi_internal','jumlah',trim_scale(amount)::text));
 RETURN x-ARRAY['rekening','jumlah']::text[];
END $$;
REVOKE ALL ON FUNCTION lajur._isian_alokasi_dp49(jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- One business plan works for a persisted invoice and the virtual invoice
-- preview. Actual target event IDs are bound only by the typed detail writer.
CREATE FUNCTION lajur._rencana_alokasi_dp49(t uuid,p_sumber uuid,p_versi uuid,p_doc jsonb,p_raw jsonb,p_event_before bigint DEFAULT NULL,p_abaikan_akar uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE raw jsonb;fund jsonb;r jsonb;i jsonb;a jsonb;c jsonb;sj lajur.versi_pengiriman46%ROWTYPE;
 rows jsonb:='[]';spent jsonb:='{}';used_attr jsonb;source_id uuid;g numeric;n numeric;v numeric;target_g numeric;target_v numeric;target_n numeric;source_g numeric;source_v numeric;source_n numeric;
 min_v numeric;max_v numeric;sum_g numeric:=0;sum_v numeric:=0;sum_n numeric:=0;BEGIN
 raw:=lajur._isian_alokasi_dp49(p_raw);fund:=lajur._dana_penjualan49(t,p_sumber,p_versi,NULL,p_event_before,p_abaikan_akar);
 IF(fund->>'peristiwa_id')::uuid IS DISTINCT FROM p_versi THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi DP berubah; pilih sumber terbaru';END IF;
 IF(p_doc->>'pesanan_id')::uuid IS NULL OR(fund->>'pesanan_id',fund->>'pelanggan_id')IS DISTINCT FROM(p_doc->>'pesanan_id',p_doc->>'pelanggan_id')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='DP hanya diperhitungkan ke tagihan dari pesanan dan pelanggan yang sama';END IF;
 IF(raw->>'tanggal')::date<(p_doc->>'tanggal')::date OR(raw->>'tanggal')::date<(fund->>'tanggal')::date THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal perhitungan tidak boleh sebelum tagihan atau kas DP';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(raw->'alokasi_item')LOOP
  SELECT value INTO i FROM jsonb_array_elements(p_doc->'item')WHERE value->>'id'=r->>'item';
  IF i IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih item tagihan tujuan yang tepat';END IF;
  g:=lajur._minor_uang_penjualan47(r->>'jumlah');target_g:=(i->>'sisa_minor')::numeric;
  target_v:=least(target_g,greatest((i->>'ppn_minor')::numeric-coalesce((i->>'dibayar_ppn_minor')::numeric,0)-coalesce((i->>'retur_ppn_minor')::numeric,0),0));target_n:=target_g-target_v;
  IF target_g IS NULL OR g>target_g THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP melebihi sisa piutang item; saldo item lain tidak dipakai';END IF;
  a:=NULL;c:=NULL;source_id:=NULL;
  IF(fund->>'legacy')::boolean THEN
   v:=lajur._alokasi_biaya29(target_g,target_v,g);n:=g-v;
  ELSE
   source_id:=(i->>'sumber_penyerahan_id')::uuid;
   SELECT * INTO sj FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(t,coalesce((i->'sumber_penyerahan'->>'pengiriman')::uuid,
    (SELECT legacy_pengiriman46_id FROM lajur.sumber_penyerahan47 WHERE(perusahaan_id,id)=(t,source_id))));
   IF NOT FOUND OR sj.pesanan_id<>(fund->>'pesanan_id')::uuid THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perhitungan DP modern memerlukan sumber penyerahan yang dapat ditelusuri';END IF;
   SELECT value INTO a FROM jsonb_array_elements(fund->'item')WHERE(value->>'pesanan_item_id')::uuid=sj.item_id AND(value->>'pesanan_revisi')::integer=sj.basis_order;
   IF a IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP tidak memiliki atribusi pada item dan versi pesanan sumber';END IF;
   SELECT value INTO c FROM jsonb_array_elements(a->'cakupan')WHERE(value->>'sumber_penyerahan_id')::uuid=source_id AND(value->>'pengiriman46_versi_id')::uuid=sj.id;
   IF c IS NULL OR(c->>'tanggal')::date>(raw->>'tanggal')::date THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bagian DP belum tercakup pada penyerahan item ini; DP untuk pengiriman lain tidak dipindahkan diam-diam';END IF;
   used_attr:=coalesce(spent->(a->>'id'),jsonb_build_object('neto',0,'ppn',0,'total',0));
   source_g:=least((c->>'sisa_minor')::numeric,(a->>'tersedia_minor')::numeric-(used_attr->>'total')::numeric);
   source_v:=least((c->>'sisa_ppn_minor')::numeric,(a->>'ppn_tersedia_minor')::numeric-(used_attr->>'ppn')::numeric);
   source_n:=least((c->>'sisa_neto_minor')::numeric,(a->>'neto_tersedia_minor')::numeric-(used_attr->>'neto')::numeric);
   IF g>source_g OR source_g<=0 OR source_n<0 OR source_v<0 OR g>source_n+source_v THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perhitungan melebihi bagian cakupan DP yang belum dipakai pada penyerahan ini';END IF;
   min_v:=greatest(0,g-source_n,g-target_n);max_v:=least(g,source_v,target_v);
   IF min_v>max_v THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sisa komponen neto/PPN DP dan item tagihan tidak beririsan untuk jumlah ini';END IF;
   v:=greatest(min_v,least(max_v,lajur._alokasi_biaya29((c->>'sisa_minor')::numeric,(c->>'sisa_ppn_minor')::numeric,g)));n:=g-v;
   spent:=spent||jsonb_build_object(a->>'id',jsonb_build_object('neto',(used_attr->>'neto')::numeric+n,'ppn',(used_attr->>'ppn')::numeric+v,'total',(used_attr->>'total')::numeric+g));
  END IF;
  sum_g:=sum_g+g;sum_n:=sum_n+n;sum_v:=sum_v+v;
  rows:=rows||jsonb_build_array(jsonb_build_object('item',r->>'item','neto_minor',n,'ppn_minor',v,'total_minor',g,
   'atribusi_pajak_dp_id',a->'id','cakupan_id',c->'id','sumber_penyerahan_id',source_id,'pesanan_item_id',a->'pesanan_item_id','pesanan_revisi',a->'pesanan_revisi',
   'sisa_target_minor',target_g,'sisa_target_neto_minor',target_n,'sisa_target_ppn_minor',target_v,'cakupan',c,
   'aturan','interseksi_sisa_komponen_v1','legacy_pool_um_bruto',(fund->>'legacy')::boolean));
 END LOOP;
 IF sum_g>(fund->>'tersedia_minor')::numeric OR sum_g>(p_doc->>'sisa_minor')::numeric THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perhitungan DP melebihi saldo sumber atau piutang tujuan';END IF;
 RETURN jsonb_build_object('isian',raw,'sumber',fund,'target',jsonb_build_object('id',p_doc->>'id','pesanan_id',p_doc->>'pesanan_id','pelanggan_id',p_doc->>'pelanggan_id',
  'tanggal',p_doc->>'tanggal','akun_piutang',p_doc->>'akun_piutang'),'atribusi',rows,'neto_minor',sum_n,'ppn_minor',sum_v,'total_minor',sum_g,
  'akun_uang_muka',fund->>'akun_uang_muka','akun_piutang',p_doc->>'akun_piutang');
END $$;
REVOKE ALL ON FUNCTION lajur._rencana_alokasi_dp49(uuid,uuid,uuid,jsonb,jsonb,bigint,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_alokasi_dp49(t uuid,p_sumber uuid,p_versi uuid,p_tagihan uuid,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb,p_kecuali uuid DEFAULT NULL,p_event_before bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE raw jsonb;doc jsonb;old lajur.peristiwa_penjualan47%ROWTYPE;h lajur.alokasi_dp_penjualan47%ROWTYPE;item jsonb;prior jsonb;items jsonb:='[]';plan jsonb;periods jsonb;
 inverse jsonb:='[]';lines jsonb:='[]';j uuid;BEGIN
 IF p_akar IS NULL OR p_tagihan IS NULL OR p_akar=p_tagihan OR p_revisi IS NULL OR p_revisi NOT BETWEEN 0 AND 2147483646 OR p_aksi IS NULL OR p_aksi NOT IN('buat','ubah','hapus')OR(p_aksi='buat')IS DISTINCT FROM(p_revisi=0)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau tindakan perhitungan DP tidak sah';END IF;
 raw:=lajur._isian_alokasi_dp49(p_raw);doc:=lajur._saldo_piutang49(t,p_tagihan,NULL,p_kecuali,p_event_before);
 IF doc->>'aksi'IN('hapus','balik')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan sudah dihapus';END IF;
 SELECT * INTO old FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id)=(t,p_akar)AND id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR ordinal<p_event_before)ORDER BY revisi DESC LIMIT 1;
 IF coalesce(old.revisi,0)<>p_revisi OR old.aksi IN('hapus','balik')OR(old.id IS NOT NULL AND old.jenis<>'alokasi')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perhitungan DP berubah atau sudah dihapus';END IF;
 IF old.id IS NOT NULL THEN
  SELECT * INTO STRICT h FROM lajur.alokasi_dp_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,old.id);
  IF(h.sumber_dana_id,coalesce(h.dp45_versi_id,h.dp47_peristiwa_id),h.sasaran_piutang_id)IS DISTINCT FROM(p_sumber,p_versi,(doc->>'sasaran_id')::uuid)OR(raw->>'tanggal')::date<>old.tanggal THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber, versi DP, tagihan dan tanggal perhitungan mengikuti transaksi asal';END IF;
  IF EXISTS(SELECT FROM lajur.retur_penjualan47 r JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
   WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,(doc->>'sasaran_id')::uuid)AND(p_event_before IS NULL OR e.ordinal<p_event_before))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perhitungan DP memiliki riwayat retur/kredit. Koreksi lintas dependensi memerlukan penyesuaian tertaut';END IF;
  IF p_aksi='hapus'AND raw IS DISTINCT FROM old.snapshot->'isian'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Isian Hapus berbeda dari perhitungan asal';END IF;
  FOR item IN SELECT value FROM jsonb_array_elements(doc->'item')LOOP
   SELECT value INTO prior FROM jsonb_array_elements(old.snapshot->'atribusi')WHERE value->>'item'=item->>'id';
   items:=items||jsonb_build_array(item||jsonb_build_object('sisa_minor',(item->>'sisa_minor')::numeric+coalesce((prior->>'total_minor')::numeric,0),
    'dibayar_minor',(item->>'dibayar_minor')::numeric-coalesce((prior->>'total_minor')::numeric,0),
    'dibayar_neto_minor',(item->>'dibayar_neto_minor')::numeric-coalesce((prior->>'neto_minor')::numeric,0),
    'dibayar_ppn_minor',(item->>'dibayar_ppn_minor')::numeric-coalesce((prior->>'ppn_minor')::numeric,0)));
  END LOOP;
  doc:=doc||jsonb_build_object('item',items,'sisa_minor',(doc->>'sisa_minor')::numeric+h.total_minor);
  IF EXISTS(SELECT FROM jsonb_array_elements(raw->'alokasi_item')r WHERE NOT EXISTS(SELECT FROM jsonb_array_elements(old.snapshot->'atribusi')a WHERE a->>'item'=r->>'item'))THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi perhitungan tidak memindahkan DP ke item lain; gunakan perhitungan baru untuk tujuan baru';END IF;
  SELECT jurnal_id INTO STRICT j FROM lajur.kaki_jurnal_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,old.id)AND kaki IN('catat','ganti');
  SELECT lajur._baris_penjualan47(jsonb_agg(jsonb_build_object('akun',akun,'debit',kredit,'kredit',debit)ORDER BY urutan))INTO inverse FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,j);
 END IF;
 IF EXISTS(SELECT FROM lajur.retur_penjualan47 r JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
  WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,(doc->>'sasaran_id')::uuid)AND e.tanggal>(raw->>'tanggal')::date AND(p_event_before IS NULL OR e.ordinal<p_event_before))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada retur bertanggal setelah perhitungan DP ini; urutan kredit pelanggan tidak diubah diam-diam';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods FROM lajur.periode WHERE perusahaan_id=t AND(raw->>'tanggal')::date BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal perhitungan DP harus dalam tepat satu periode terbuka';END IF;
 IF p_aksi='hapus'THEN
  plan:=old.snapshot||jsonb_build_object('isian',raw,'atribusi','[]'::jsonb,'neto_minor',0,'ppn_minor',0,'total_minor',0);
 ELSE plan:=lajur._rencana_alokasi_dp49(t,p_sumber,p_versi,doc,raw,p_event_before,p_akar);
  PERFORM lajur._rekening_pembayaran27(t,plan->>'akun_uang_muka','utang');
  IF NOT lajur.akun_faktur_jasa(t,plan->>'akun_piutang','piutang')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun piutang tujuan tidak siap';END IF;
  lines:=lajur._baris_penjualan47(jsonb_build_array(jsonb_build_object('akun',plan->>'akun_uang_muka','debit',(plan->>'total_minor')::numeric,'kredit',0),
   jsonb_build_object('akun',plan->>'akun_piutang','debit',0,'kredit',(plan->>'total_minor')::numeric)));
 END IF;
 RETURN plan||jsonb_build_object('versi_kontrak',49,'jenis','alokasi','periode',periods,'tanggal',raw->>'tanggal','asal_peristiwa',old.id,'asal_jurnal_id',j,
  'expected_jurnal',jsonb_build_object('balik',inverse,'catat',CASE WHEN p_aksi='buat'THEN lines ELSE'[]'::jsonb END,'ganti',CASE WHEN p_aksi='ubah'THEN lines ELSE'[]'::jsonb END));
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_alokasi_dp49(uuid,uuid,uuid,uuid,uuid,integer,text,jsonb,uuid,bigint)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_alokasi_dp47(p_sumber uuid,p_versi uuid,p_tagihan uuid,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE t uuid;s jsonb;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();s:=lajur._snapshot_alokasi_dp49(t,p_sumber,p_versi,p_tagihan,p_akar,p_revisi,p_aksi,p_raw);
 RETURN jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'));END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_alokasi_dp47(uuid,uuid,uuid,uuid,integer,text,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._catat_alokasi_dp49(t uuid,p_sumber uuid,p_versi uuid,p_tagihan uuid,p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,raw jsonb,p_fp text,snap jsonb,keys jsonb,body jsonb)RETURNS uuid
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE tenant uuid;a uuid;role_id oid;event_id uuid:=gen_random_uuid();old lajur.peristiwa_penjualan47%ROWTYPE;fund jsonb;doc jsonb;num record;r jsonb;aid uuid;discard uuid;BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT tenant,a,role_id FROM lajur._konteks_pemesanan44();
 IF tenant IS DISTINCT FROM t OR keys IS DISTINCT FROM jsonb_build_object('induk',p_key,'balik',lajur._kunci_penjualan47(t,p_key,'balik'),'catat',lajur._kunci_penjualan47(t,p_key,'catat'),'ganti',lajur._kunci_penjualan47(t,p_key,'ganti'))
 OR encode(sha256(convert_to(snap::text,'UTF8')),'hex')IS DISTINCT FROM p_fp THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Konteks perhitungan gabungan tidak sesuai';END IF;
 discard:=lajur._pastikan_sasaran49(t,p_tagihan);fund:=lajur._pastikan_dana49(t,p_sumber,p_versi);doc:=lajur._dokumen_piutang49(t,p_tagihan);
 IF p_aksi='buat'THEN
  SELECT * INTO STRICT num FROM lajur._nomor_penjualan47(t,'alokasi',(raw->>'tanggal')::date);
  INSERT INTO lajur.akar_penjualan47(perusahaan_id,id,jenis,tahun,urutan,nomor)VALUES(t,p_akar,'alokasi',num.tahun,num.urutan,num.nomor);
 ELSE SELECT * INTO STRICT old FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id,revisi)=(t,p_akar,p_revisi);END IF;
 INSERT INTO lajur.peristiwa_penjualan47(perusahaan_id,id,akar_id,jenis,revisi,basis_revisi,asal_id,aksi,tanggal,pengguna_id,prinsipal,prinsipal_oid,permintaan_id,payload,fingerprint,snapshot)
 VALUES(t,event_id,p_akar,'alokasi',p_revisi+1,p_revisi,old.id,p_aksi,(raw->>'tanggal')::date,a,session_user,role_id,p_key,body,p_fp,snap);
 INSERT INTO lajur.alokasi_dp_penjualan47(perusahaan_id,peristiwa_id,sumber_dana_id,dp45_versi_id,dp47_peristiwa_id,sasaran_piutang_id,tagihan_peristiwa_id,legacy_faktur31_id,neto_minor,ppn_minor,total_minor)
 VALUES(t,event_id,p_sumber,CASE WHEN(fund->>'legacy')::boolean THEN p_versi END,CASE WHEN NOT(fund->>'legacy')::boolean THEN p_versi END,(doc->>'sasaran_id')::uuid,
  (doc->>'peristiwa_id')::uuid,CASE WHEN doc->>'peristiwa_id'IS NULL THEN p_tagihan END,(snap->>'neto_minor')::bigint,(snap->>'ppn_minor')::bigint,(snap->>'total_minor')::bigint);
 FOR r IN SELECT value FROM jsonb_array_elements(snap->'atribusi')LOOP
  aid:=md5('lajur/alokasi-item49/'||event_id::text||'/'||(r->>'item'))::uuid;
  INSERT INTO lajur.atribusi_alokasi_dp47(perusahaan_id,peristiwa_id,id,tagihan_peristiwa_id,tagihan_item_id,legacy_faktur31_id,legacy_item31_urutan,
   pesanan_id,pesanan_revisi,pesanan_item_id,atribusi_pajak_dp_id,neto_minor,ppn_minor,total_minor,snapshot)
  VALUES(t,event_id,aid,(doc->>'peristiwa_id')::uuid,CASE WHEN doc->>'peristiwa_id'IS NOT NULL THEN(r->>'item')::uuid END,
   CASE WHEN doc->>'peristiwa_id'IS NULL THEN p_tagihan END,CASE WHEN doc->>'peristiwa_id'IS NULL THEN(SELECT(value->>'urutan')::smallint FROM jsonb_array_elements(doc->'item')WHERE value->>'id'=r->>'item')END,
   CASE WHEN r->>'atribusi_pajak_dp_id'IS NOT NULL THEN(fund->>'pesanan_id')::uuid END,(r->>'pesanan_revisi')::integer,(r->>'pesanan_item_id')::uuid,(r->>'atribusi_pajak_dp_id')::uuid,
   (r->>'neto_minor')::bigint,(r->>'ppn_minor')::bigint,(r->>'total_minor')::bigint,r);
  IF r->>'cakupan_id'IS NOT NULL THEN
   INSERT INTO lajur.pemakaian_cakupan_dp47(perusahaan_id,peristiwa_id,id,cakupan_id,alokasi_atribusi_id,neto_minor,ppn_minor,total_minor,snapshot)
   VALUES(t,event_id,md5('lajur/alokasi-cakupan49/'||aid::text)::uuid,(r->>'cakupan_id')::uuid,aid,(r->>'neto_minor')::bigint,(r->>'ppn_minor')::bigint,(r->>'total_minor')::bigint,r);
  END IF;
 END LOOP;
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'balik',(raw->>'tanggal')::date,snap->'expected_jurnal'->'balik',(keys->>'balik')::uuid,(snap->>'asal_jurnal_id')::uuid);
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'catat',(raw->>'tanggal')::date,snap->'expected_jurnal'->'catat',(keys->>'catat')::uuid);
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'ganti',(raw->>'tanggal')::date,snap->'expected_jurnal'->'ganti',(keys->>'ganti')::uuid);
 PERFORM lajur._reservasi_penjualan47(t,event_id,keys);RETURN event_id;
END $$;
REVOKE ALL ON FUNCTION lajur._catat_alokasi_dp49(uuid,uuid,uuid,uuid,uuid,integer,uuid,text,jsonb,text,jsonb,jsonb,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.simpan_alokasi_dp47(p_sumber uuid,p_versi uuid,p_tagihan uuid,p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;raw jsonb;body jsonb;doc jsonb;fund jsonb;snap jsonb;keys jsonb;known lajur.peristiwa_penjualan47%ROWTYPE;old lajur.peristiwa_penjualan47%ROWTYPE;
 event_id uuid:=gen_random_uuid();num record;r jsonb;aid uuid;discard uuid;BEGIN
 PERFORM lajur.awal_manufaktur28();SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 PERFORM pg_advisory_xact_lock_shared(7146094,hashtext(t::text));
 IF p_key IS NULL OR p_key IN(p_akar,p_tagihan,p_sumber)OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci atau ringkasan perhitungan DP tidak sah';END IF;
 raw:=lajur._isian_alokasi_dp49(p_raw);body:=jsonb_build_object('sumber',p_sumber,'versi',p_versi,'tagihan',p_tagihan,'akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'isian',raw,'fingerprint',p_fp);
 fund:=lajur._dana_penjualan49(t,p_sumber,p_versi);doc:=lajur._dokumen_piutang49(t,p_tagihan);
 IF(fund->>'pesanan_id',fund->>'pelanggan_id')IS DISTINCT FROM(doc->>'pesanan_id',doc->>'pelanggan_id')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber DP dan tagihan harus berasal dari pesanan dan pelanggan yang sama';END IF;
 PERFORM lajur._kunci_pesanan47(t,ARRAY[(fund->>'pesanan_id')::uuid]);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'alokasi',body,a,session_user::name,role_id)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan perhitungan dipakai untuk tindakan lain';END IF;RETURN known.id;END IF;
 keys:=lajur._kunci_operasi_penjualan47(t,p_key,ARRAY['balik','catat','ganti']);PERFORM lajur._kunci_akar_penjualan47(t,ARRAY[p_akar,p_tagihan,(fund->>'akar_id')::uuid]);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'alokasi',body,a,session_user::name,role_id)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan perhitungan sudah dipakai';END IF;RETURN known.id;END IF;
 PERFORM lajur._validasi_kunci_penjualan47(t,keys);PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t AND(raw->>'tanggal')::date BETWEEN awal AND akhir ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND kode IN(doc->>'akun_piutang',fund->>'akun_uang_muka')ORDER BY kode FOR SHARE;
 snap:=lajur._snapshot_alokasi_dp49(t,p_sumber,p_versi,p_tagihan,p_akar,p_revisi,p_aksi,raw);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sisa DP, piutang atau dampak berubah; isian tetap, hitung kembali';END IF;
 RETURN lajur._catat_alokasi_dp49(t,p_sumber,p_versi,p_tagihan,p_akar,p_revisi,p_key,p_aksi,raw,p_fp,snap,keys,body);
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_alokasi_dp47(uuid,uuid,uuid,uuid,integer,uuid,text,jsonb,text)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._identitas_dp_tagihan49(t uuid,p_parent uuid,p_sumber uuid)RETURNS jsonb
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('akar',md5('lajur/dp-tagihan-root49/'||t::text||'/'||p_parent::text||'/'||p_sumber::text)::uuid,
  'permintaan',md5('lajur/dp-tagihan49/'||t::text||'/'||p_parent::text||'/'||p_sumber::text)::uuid)
$$;
REVOKE ALL ON FUNCTION lajur._identitas_dp_tagihan49(uuid,uuid,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._kunci_dp_tagihan49(t uuid,p_parent uuid,p_raw jsonb)RETURNS uuid[]
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE r record;fund jsonb;ids jsonb;key uuid;keys uuid[];roots uuid[]:='{}';label text;BEGIN
 IF p_parent IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci tagihan gabungan tidak sah';END IF;
 IF jsonb_array_length(p_raw->'alokasi_dp')=0 THEN RETURN roots;END IF;
 keys:=ARRAY[p_parent,lajur._kunci_penjualan47(t,p_parent,'harga'),lajur._kunci_penjualan47(t,p_parent,'catat')];
 FOR r IN SELECT DISTINCT(value->>'sumber')::uuid sumber,(value->>'versi')::uuid versi FROM jsonb_array_elements(p_raw->'alokasi_dp')ORDER BY sumber LOOP
  fund:=lajur._dana_penjualan49(t,r.sumber,r.versi);ids:=lajur._identitas_dp_tagihan49(t,p_parent,r.sumber);key:=(ids->>'permintaan')::uuid;
  roots:=roots||ARRAY[(fund->>'akar_id')::uuid,(ids->>'akar')::uuid];keys:=array_append(keys,key);
  FOREACH label IN ARRAY ARRAY['balik','catat','ganti']LOOP keys:=array_append(keys,lajur._kunci_penjualan47(t,key,label));END LOOP;
 END LOOP;
 PERFORM lajur._kunci_daftar_penjualan47(t,keys);
 RETURN roots;
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_dp_tagihan49(uuid,uuid,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._validasi_dp_tagihan49(t uuid,p_parent uuid,p_raw jsonb)RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE r record;ids jsonb;key uuid;map jsonb;BEGIN
 FOR r IN SELECT DISTINCT(value->>'sumber')::uuid sumber FROM jsonb_array_elements(p_raw->'alokasi_dp')ORDER BY sumber LOOP
  ids:=lajur._identitas_dp_tagihan49(t,p_parent,r.sumber);key:=(ids->>'permintaan')::uuid;
  map:=jsonb_build_object('induk',key,'balik',lajur._kunci_penjualan47(t,key,'balik'),'catat',lajur._kunci_penjualan47(t,key,'catat'),'ganti',lajur._kunci_penjualan47(t,key,'ganti'));
  PERFORM lajur._validasi_kunci_penjualan47(t,map);
  IF EXISTS(SELECT FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id)=(t,(ids->>'akar')::uuid))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas perhitungan DP gabungan sudah dipakai';END IF;
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur._validasi_dp_tagihan49(uuid,uuid,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._dp_pratinjau_tagihan49(t uuid,p_raw jsonb,p_snap jsonb,p_event_before bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE doc jsonb;items jsonb;next_items jsonb;r record;i jsonb;a jsonb;raw jsonb;plan jsonb;plans jsonb:='[]';total numeric:=0;BEGIN
 SELECT jsonb_agg(value||jsonb_build_object('sisa_minor',(value->>'total_minor')::numeric,'dibayar_minor',0,'dibayar_neto_minor',0,'dibayar_ppn_minor',0,
  'retur_minor',0,'retur_ppn_minor',0,'penerimaan_minor',0,'dp_minor',0)ORDER BY(value->>'urutan')::integer)INTO items FROM jsonb_array_elements(p_snap->'item');
 doc:=jsonb_build_object('id',p_snap->>'id','peristiwa_id',NULL,'revisi',1,'pesanan_id',p_snap->>'pesanan_id','pelanggan_id',p_raw->>'pelanggan',
  'tanggal',p_raw->>'tanggal','akun_piutang',p_raw->>'akun_piutang','total_minor',p_snap->'total_minor','sisa_minor',p_snap->'total_minor','item',items,'aksi','buat','mode',p_raw->>'mode');
 FOR r IN SELECT(value->>'sumber')::uuid sumber,(value->>'versi')::uuid versi,
  jsonb_agg(jsonb_build_object('item',value->>'item','jumlah',value->>'jumlah')ORDER BY value->>'item')alokasi
  FROM jsonb_array_elements(p_raw->'alokasi_dp')GROUP BY value->>'sumber',value->>'versi'ORDER BY(value->>'sumber')::uuid LOOP
  raw:=jsonb_build_object('tanggal',p_raw->>'tanggal','referensi',p_raw->>'referensi','alokasi_item',r.alokasi);
  plan:=lajur._rencana_alokasi_dp49(t,r.sumber,r.versi,doc,raw,p_event_before);
  plans:=plans||jsonb_build_array(jsonb_build_object('sumber',r.sumber,'versi',r.versi,'rencana',plan));total:=total+(plan->>'total_minor')::numeric;
  next_items:='[]';
  FOR i IN SELECT value FROM jsonb_array_elements(doc->'item')LOOP
   SELECT value INTO a FROM jsonb_array_elements(plan->'atribusi')WHERE value->>'item'=i->>'id';
   next_items:=next_items||jsonb_build_array(i||jsonb_build_object('sisa_minor',(i->>'sisa_minor')::numeric-coalesce((a->>'total_minor')::numeric,0),
    'dibayar_minor',(i->>'dibayar_minor')::numeric+coalesce((a->>'total_minor')::numeric,0),'dibayar_neto_minor',(i->>'dibayar_neto_minor')::numeric+coalesce((a->>'neto_minor')::numeric,0),
    'dibayar_ppn_minor',(i->>'dibayar_ppn_minor')::numeric+coalesce((a->>'ppn_minor')::numeric,0),'dp_minor',(i->>'dp_minor')::numeric+coalesce((a->>'total_minor')::numeric,0)));
  END LOOP;
  doc:=doc||jsonb_build_object('item',next_items,'sisa_minor',(doc->>'sisa_minor')::numeric-(plan->>'total_minor')::numeric);
 END LOOP;
 RETURN p_snap||jsonb_build_object('dp_plan',plans,'alokasi_dp_minor',total,'sisa_piutang_minor',(p_snap->>'total_minor')::numeric-total);
END $$;
REVOKE ALL ON FUNCTION lajur._dp_pratinjau_tagihan49(uuid,jsonb,jsonb,bigint)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Private children publish through the same detail/journal adapter as ordinary
-- allocations. The parent's entry guard and complete nonce/root prelocks are
-- retained; no public Save is nested inside a transaction already in progress.
CREATE OR REPLACE FUNCTION lajur._dp_tagihan48(t uuid,p_event uuid,p_parent uuid,p_raw jsonb,p_snap jsonb)RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE parent lajur.peristiwa_penjualan47%ROWTYPE;r jsonb;raw jsonb;plan jsonb;actual jsonb;doc jsonb;ids jsonb;keys jsonb;child uuid;root uuid;fp text;body jsonb;discard uuid;idx integer:=0;BEGIN
 SELECT * INTO STRICT parent FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id,jenis)=(t,p_event,'tagihan');
 IF parent.permintaan_id<>p_parent OR parent.snapshot IS DISTINCT FROM p_snap OR parent.snapshot->'isian'IS DISTINCT FROM p_raw THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Induk perhitungan DP gabungan tidak sesuai';END IF;
 IF jsonb_array_length(p_raw->'alokasi_dp')=0 THEN RETURN;END IF;
 IF jsonb_array_length(coalesce(p_snap->'dp_plan','[]'))=0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rencana perhitungan DP gabungan belum tersedia';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(p_snap->'dp_plan')LOOP
  ids:=lajur._identitas_dp_tagihan49(t,p_parent,(r->>'sumber')::uuid);root:=(ids->>'akar')::uuid;child:=(ids->>'permintaan')::uuid;
  raw:=r->'rencana'->'isian';doc:=lajur._saldo_piutang49(t,parent.akar_id);plan:=lajur._rencana_alokasi_dp49(t,(r->>'sumber')::uuid,(r->>'versi')::uuid,doc,raw);
  IF plan IS DISTINCT FROM r->'rencana'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Rencana DP gabungan berubah sebelum pembukuan; seluruh transaksi dibatalkan';END IF;
  actual:=lajur._snapshot_alokasi_dp49(t,(r->>'sumber')::uuid,(r->>'versi')::uuid,parent.akar_id,root,0,'buat',raw);
  fp:=encode(sha256(convert_to(actual::text,'UTF8')),'hex');
  keys:=jsonb_build_object('induk',child,'balik',lajur._kunci_penjualan47(t,child,'balik'),'catat',lajur._kunci_penjualan47(t,child,'catat'),'ganti',lajur._kunci_penjualan47(t,child,'ganti'));
  body:=jsonb_build_object('sumber',(r->>'sumber')::uuid,'versi',(r->>'versi')::uuid,'tagihan',parent.akar_id,'akar',root,'basis_revisi',0,'aksi','buat','isian',raw,'fingerprint',fp,
   'gabungan',jsonb_build_object('tagihan_peristiwa_id',p_event,'permintaan_induk',p_parent));
  discard:=lajur._catat_alokasi_dp49(t,(r->>'sumber')::uuid,(r->>'versi')::uuid,parent.akar_id,root,0,child,'buat',raw,fp,actual,keys,body);
  idx:=idx+1;INSERT INTO lajur.komposisi_penjualan47(perusahaan_id,induk_id,anak_id,urutan)VALUES(t,p_event,discard,idx);
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur._dp_tagihan48(uuid,uuid,uuid,jsonb,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._isian_refund49(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$DECLARE x jsonb;g numeric;BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['tanggal','sumber','versi','rekening','jumlah','referensi'])
 OR p-ARRAY['tanggal','sumber','versi','rekening','jumlah','referensi']::text[]<>'{}'OR jsonb_typeof(p->'sumber')IS DISTINCT FROM'string'OR jsonb_typeof(p->'versi')IS DISTINCT FROM'string'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa sumber dan versi pengembalian uang';END IF;
 PERFORM(p->>'sumber')::uuid;PERFORM(p->>'versi')::uuid;
 -- Reuse the strict cash/date boundary, without accepting a fabricated invoice.
 x:=lajur._isian_penerimaan49((p-ARRAY['sumber','versi']::text[])||jsonb_build_object('alokasi_item',jsonb_build_array(jsonb_build_object('item',p->>'sumber','jumlah',p->>'jumlah'))));
 RETURN(x-'alokasi_item')||jsonb_build_object('sumber',(p->>'sumber')::uuid,'versi',(p->>'versi')::uuid);
END $$;
REVOKE ALL ON FUNCTION lajur._isian_refund49(jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- A refund consumes one exact liability source. Available atoms preserve item
-- and actual shipment coverage; no customer-wide credit or VAT pool is netted.
CREATE FUNCTION lajur._rencana_refund49(t uuid,p_jenis text,p_raw jsonb,p_event_before bigint DEFAULT NULL,p_abaikan_akar uuid DEFAULT NULL,p_lama jsonb DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE raw jsonb;fund jsonb;ret jsonb;doc jsonb;source jsonb;item jsonb;c jsonb;prior jsonb;pool jsonb;pool_list jsonb:='[]';atoms jsonb:='[]';attrs jsonb:='[]';grouped jsonb;
 wanted numeric;left_g numeric;g numeric;n numeric;v numeric;used_g numeric;remaining_g numeric;eligible numeric:=0;uncovered_blocked numeric:=0;
 sum_n numeric:=0;sum_v numeric:=0;sum_cg numeric:=0;sum_cv numeric:=0;oldsame boolean:=false;allowed text[]:='{}';um text;customer uuid;order_id uuid;source_root uuid;target_invoice uuid;BEGIN
 IF p_jenis IS NULL OR p_jenis NOT IN('dp','retur')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih sumber kewajiban DP atau kredit retur';END IF;
 raw:=lajur._isian_refund49(p_raw);wanted:=lajur._minor_uang_penjualan47(raw->>'jumlah');left_g:=wanted;
 IF p_lama IS NOT NULL THEN
  SELECT array_agg(value->>'key')INTO allowed FROM jsonb_array_elements(p_lama->'atom');
  oldsame:=raw->>'jumlah'=p_lama->'isian'->>'jumlah';
 END IF;
 IF p_jenis='retur'THEN
  ret:=lajur._retur_efektif50(t,(raw->>'sumber')::uuid,p_event_before);
  IF(ret->>'peristiwa_id')::uuid IS DISTINCT FROM(raw->>'versi')::uuid OR ret->>'aksi'IN('hapus','balik')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber kredit retur berubah atau dihapus';END IF;
  IF(raw->>'tanggal')::date<(ret->>'tanggal')::date THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengembalian uang tidak boleh sebelum kredit retur timbul';END IF;
  doc:=lajur._dokumen_piutang49(t,(ret->>'tagihan_id')::uuid,NULL,NULL,p_event_before);source:=ret;um:=ret->'snapshot'->>'akun_kredit_pelanggan';customer:=(doc->>'pelanggan_id')::uuid;order_id:=(doc->>'pesanan_id')::uuid;source_root:=(ret->>'id')::uuid;target_invoice:=(doc->>'id')::uuid;
  FOR item IN SELECT value FROM jsonb_array_elements(ret->'item')ORDER BY(value->>'urutan')::integer LOOP
   SELECT coalesce(sum(a.total_minor::numeric),0)INTO used_g FROM lajur._aktual_penjualan49(t,'refund',p_event_before,p_abaikan_akar)e
    JOIN lajur.atribusi_refund_penjualan47 a ON(a.perusahaan_id,a.peristiwa_id)=(t,e.id)
    WHERE(a.retur_peristiwa_id,a.retur_item_id)=((ret->>'peristiwa_id')::uuid,(item->>'id')::uuid);
   remaining_g:=(item->>'kredit_pelanggan_minor')::numeric-used_g;
   IF remaining_g<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Refund item melebihi kredit retur asal';END IF;
   IF remaining_g=0 THEN CONTINUE;END IF;
   pool_list:=pool_list||jsonb_build_array(jsonb_build_object('key','retur/'||(item->>'id'),'prioritas',0,'neto_tersedia_minor',remaining_g,'ppn_tersedia_minor',0,'tersedia_minor',remaining_g,
    'retur_peristiwa_id',ret->>'peristiwa_id','retur_item_id',item->>'id','bruto_tercakup',false,'komposisi','penyelesaian_kredit_tanpa_ppn_baru',
    'neto_retur_asal_minor',item->'neto_minor','ppn_retur_asal_minor',item->'ppn_minor','source_snapshot',item));
  END LOOP;
 ELSE
  fund:=lajur._dana_penjualan49(t,(raw->>'sumber')::uuid,(raw->>'versi')::uuid,NULL,p_event_before,p_abaikan_akar);
  IF(fund->>'peristiwa_id')::uuid IS DISTINCT FROM(raw->>'versi')::uuid THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi DP berubah; pilih sumber terbaru';END IF;
  IF(raw->>'tanggal')::date<(fund->>'tanggal')::date THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengembalian uang tidak boleh sebelum DP diterima';END IF;
  source:=fund;um:=fund->>'akun_uang_muka';customer:=(fund->>'pelanggan_id')::uuid;order_id:=(fund->>'pesanan_id')::uuid;source_root:=(fund->>'akar_id')::uuid;
  IF(fund->>'legacy')::boolean THEN
   pool_list:=jsonb_build_array(jsonb_build_object('key','legacy/'||(fund->>'peristiwa_id'),'prioritas',0,'neto_tersedia_minor',fund->'tersedia_minor','ppn_tersedia_minor',0,'tersedia_minor',fund->'tersedia_minor',
    'legacy_dp45_versi_id',fund->>'peristiwa_id','bruto_tercakup',false,'komposisi','pool_dp_lama_tanpa_ppn','source_snapshot',fund));
  ELSE
   FOR item IN SELECT value FROM jsonb_array_elements(fund->'item')ORDER BY value->>'pesanan_item_id',value->>'id'LOOP
    remaining_g:=(item->>'belum_tercakup_minor')::numeric;
    IF remaining_g<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bagian DP belum tercakup tidak sesuai saldo';END IF;
    IF(item->>'ppn_minor')::numeric>0 THEN uncovered_blocked:=uncovered_blocked+remaining_g;
    ELSIF remaining_g>0 THEN
     pool_list:=pool_list||jsonb_build_array(jsonb_build_object('key','dp/'||(item->>'id')||'/belum','prioritas',0,'neto_tersedia_minor',remaining_g,'ppn_tersedia_minor',0,'tersedia_minor',remaining_g,
      'atribusi_pajak_dp_id',item->>'id','bruto_tercakup',false,'komposisi','dp_tanpa_ppn_baru_belum_tercakup_didahulukan','source_snapshot',item));
    END IF;
    FOR c IN SELECT value FROM jsonb_array_elements(item->'cakupan')WHERE(value->>'tanggal')::date<=(raw->>'tanggal')::date ORDER BY value->>'tanggal',value->>'id'LOOP
     IF(c->>'sisa_minor')::numeric<0 OR(c->>'sisa_neto_minor')::numeric<0 OR(c->>'sisa_ppn_minor')::numeric<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo cakupan DP tidak sesuai pemakaian';END IF;
     IF(c->>'sisa_minor')::numeric=0 THEN CONTINUE;END IF;
     pool_list:=pool_list||jsonb_build_array(jsonb_build_object('key','dp/'||(item->>'id')||'/cakupan/'||(c->>'id'),'prioritas',1,
      'neto_tersedia_minor',c->'sisa_neto_minor','ppn_tersedia_minor',c->'sisa_ppn_minor','tersedia_minor',c->'sisa_minor','atribusi_pajak_dp_id',item->>'id',
      'cakupan_id',c->>'id','bruto_tercakup',true,'komposisi','pengembalian_cakupan_dp_tanpa_ppn_kedua','source_snapshot',item,'cakupan',c));
    END LOOP;
   END LOOP;
  END IF;
  IF wanted>(fund->>'tersedia_minor')::numeric THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Refund melebihi saldo DP sumber setelah perhitungan dan refund lain';END IF;
 END IF;
 IF um IS NULL OR um=''THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber ini tidak mempunyai kewajiban yang dapat dikembalikan';END IF;
 PERFORM lajur._rekening_pembayaran27(t,um,'utang');
 FOR pool IN SELECT value FROM jsonb_array_elements(pool_list)WHERE p_lama IS NULL OR value->>'key'=ANY(allowed)ORDER BY(value->>'prioritas')::integer,value->>'key'LOOP
  eligible:=eligible+(pool->>'tersedia_minor')::numeric;
  IF oldsame THEN
   SELECT value INTO prior FROM jsonb_array_elements(p_lama->'atom')WHERE value->>'key'=pool->>'key';
   g:=(prior->>'total_minor')::numeric;n:=(prior->>'neto_minor')::numeric;v:=(prior->>'ppn_minor')::numeric;
   IF g>(pool->>'tersedia_minor')::numeric OR n>(pool->>'neto_tersedia_minor')::numeric OR v>(pool->>'ppn_tersedia_minor')::numeric THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Atribusi refund asal tidak lagi tersedia pada sumber yang sama';END IF;
  ELSE
   g:=least(left_g,(pool->>'tersedia_minor')::numeric);
   IF g=0 THEN CONTINUE;END IF;
   v:=lajur._alokasi_biaya29((pool->>'tersedia_minor')::numeric,(pool->>'ppn_tersedia_minor')::numeric,g);n:=g-v;
  END IF;
  IF g IS NULL OR n IS NULL OR v IS NULL OR g<=0 OR n<0 OR v<0 OR n+v<>g THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rencana refund per sumber tidak lengkap';END IF;
  atoms:=atoms||jsonb_build_array(pool||jsonb_build_object('neto_minor',n,'ppn_minor',v,'total_minor',g));left_g:=left_g-g;sum_n:=sum_n+n;sum_v:=sum_v+v;
  IF(pool->>'bruto_tercakup')::boolean THEN sum_cg:=sum_cg+g;sum_cv:=sum_cv+v;END IF;
 END LOOP;
 IF left_g<>0 THEN
  IF p_jenis='dp'AND uncovered_blocked>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bagian DP berpajak belum tercakup pada penyerahan. Refund bagian itu memerlukan kontrak pembatalan pajak eksternal yang belum didukung; PPN tidak dipaksa menjadi nol';END IF;
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Refund melebihi saldo sumber/item yang tersedia pada tanggal ini; kredit dari item atau dokumen lain tidak dipakai';
 END IF;
 -- Collapse atoms into the typed refund-item row. Multiple shipment coverage
 -- fragments remain separate in pemakaian_cakupan_dp47 through real FKs.
 FOR grouped IN SELECT jsonb_build_object('key',x.key,'neto_minor',sum((x.value->>'neto_minor')::numeric),'ppn_minor',sum((x.value->>'ppn_minor')::numeric),
   'total_minor',sum((x.value->>'total_minor')::numeric),'bruto_tercakup_minor',sum(CASE WHEN(x.value->>'bruto_tercakup')::boolean THEN(x.value->>'total_minor')::numeric ELSE 0 END),
   'ppn_tercakup_minor',sum(CASE WHEN(x.value->>'bruto_tercakup')::boolean THEN(x.value->>'ppn_minor')::numeric ELSE 0 END),
   'atribusi_pajak_dp_id',max(x.value->>'atribusi_pajak_dp_id'),'legacy_dp45_versi_id',max(x.value->>'legacy_dp45_versi_id'),
   'retur_peristiwa_id',max(x.value->>'retur_peristiwa_id'),'retur_item_id',max(x.value->>'retur_item_id'))
  FROM(SELECT value,coalesce('dp/'||(value->>'atribusi_pajak_dp_id'),'legacy/'||(value->>'legacy_dp45_versi_id'),'retur/'||(value->>'retur_item_id'))key FROM jsonb_array_elements(atoms))x
  GROUP BY x.key ORDER BY x.key LOOP attrs:=attrs||jsonb_build_array(grouped);END LOOP;
 RETURN jsonb_build_object('jenis_sumber',p_jenis,'isian',raw,'source',source,'sumber_akar_id',source_root,'pelanggan_id',customer,'pesanan_id',order_id,'tagihan_id',target_invoice,
  'akun_kewajiban',um,'neto_minor',sum_n,'ppn_minor',sum_v,'total_minor',wanted,'bruto_tercakup_minor',sum_cg,'ppn_tercakup_minor',sum_cv,'atom',atoms,'atribusi',attrs,
  'aturan',CASE WHEN p_jenis='retur'THEN'penyelesaian_kredit_tanpa_ppn_baru'ELSE'uncovered_tanpa_ppn_dahulu_lalu_cakupan_sumber_v1'END,
  'fiskal','tidak_membatalkan_atau_menerbitkan_dokumen_pajak_eksternal');
END $$;
REVOKE ALL ON FUNCTION lajur._rencana_refund49(uuid,text,jsonb,bigint,uuid,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_refund49(t uuid,p_akar uuid,p_revisi integer,p_aksi text,p_jenis text,p_raw jsonb,p_kecuali uuid DEFAULT NULL,p_event_before bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE raw jsonb;old lajur.peristiwa_penjualan47%ROWTYPE;h lajur.refund_penjualan47%ROWTYPE;plan jsonb;periods jsonb;cash jsonb;lines jsonb:='[]';inverse jsonb:='[]';j uuid;BEGIN
 IF p_akar IS NULL OR p_revisi IS NULL OR p_revisi NOT BETWEEN 0 AND 2147483646 OR p_aksi IS NULL OR p_aksi NOT IN('buat','ubah','hapus')OR(p_aksi='buat')IS DISTINCT FROM(p_revisi=0)
 OR p_jenis IS NULL OR p_jenis NOT IN('dp','retur')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau tindakan refund tidak sah';END IF;
 raw:=lajur._isian_refund49(p_raw);
 SELECT * INTO old FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id)=(t,p_akar)AND id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR ordinal<p_event_before)ORDER BY revisi DESC LIMIT 1;
 IF coalesce(old.revisi,0)<>p_revisi OR old.aksi IN('hapus','balik')OR(old.id IS NOT NULL AND old.jenis<>'refund')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Refund berubah atau sudah dihapus';END IF;
 IF old.id IS NOT NULL THEN
  SELECT * INTO STRICT h FROM lajur.refund_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,old.id);
  IF(old.snapshot->>'jenis_sumber',old.snapshot->'isian'->>'sumber',old.snapshot->'isian'->>'versi',old.tanggal)IS DISTINCT FROM(p_jenis,raw->>'sumber',raw->>'versi',(raw->>'tanggal')::date)THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber, versi dan tanggal refund mengikuti transaksi asal';END IF;
  IF p_aksi='hapus'AND raw IS DISTINCT FROM old.snapshot->'isian'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Isian Hapus harus sama dengan refund asal';END IF;
  -- Restoring an uncovered advance after a later handover would require an
  -- explicit replay of that handover's tax/coverage, not just changing cash.
  -- A bank/reference-only correction keeps the original atoms and remains safe.
  IF p_jenis='dp'AND(h.total_minor>h.bruto_tercakup_minor)AND(p_aksi='hapus'OR raw->>'jumlah'IS DISTINCT FROM old.snapshot->'isian'->>'jumlah')
   AND EXISTS(SELECT FROM lajur.atribusi_pajak_dp47 a JOIN lajur.versi_pengiriman46 s ON(s.perusahaan_id,s.pesanan_id,s.item_id)=(a.perusahaan_id,a.pesanan_id,a.pesanan_item_id)
    WHERE(a.perusahaan_id,a.sumber_dana_id)=(t,h.sumber_dana_id)AND s.dp_event_before54>old.ordinal
    AND(p_event_before IS NULL OR s.dp_event_before54<=p_event_before))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada penyerahan setelah refund DP yang belum tercakup. Perubahan nominal memerlukan penyesuaian coverage tertaut; penerimaan dan pajak penyerahan tidak diubah diam-diam';END IF;
  SELECT jurnal_id INTO STRICT j FROM lajur.kaki_jurnal_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,old.id)AND kaki IN('catat','ganti');
  SELECT lajur._baris_penjualan47(jsonb_agg(jsonb_build_object('akun',akun,'debit',kredit,'kredit',debit)ORDER BY urutan))INTO inverse FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,j);
 END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods FROM lajur.periode WHERE perusahaan_id=t AND(raw->>'tanggal')::date BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal refund harus berada dalam tepat satu periode terbuka';END IF;
 cash:=lajur._rekening_pembayaran27(t,raw->>'rekening','kas');
 IF p_aksi='hapus'THEN plan:=old.snapshot||jsonb_build_object('isian',raw,'atom','[]'::jsonb,'atribusi','[]'::jsonb,'neto_minor',0,'ppn_minor',0,'total_minor',0,'bruto_tercakup_minor',0,'ppn_tercakup_minor',0);
 ELSE
  plan:=lajur._rencana_refund49(t,p_jenis,raw,p_event_before,p_akar,CASE WHEN old.id IS NOT NULL THEN old.snapshot END);
  IF raw->>'rekening'=plan->>'akun_kewajiban'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Rekening kas dan kewajiban refund harus berbeda';END IF;
  lines:=lajur._baris_penjualan47(jsonb_build_array(jsonb_build_object('akun',plan->>'akun_kewajiban','debit',(plan->>'total_minor')::numeric,'kredit',0),
   jsonb_build_object('akun',raw->>'rekening','debit',0,'kredit',(plan->>'total_minor')::numeric)));
 END IF;
 RETURN plan||jsonb_build_object('versi_kontrak',49,'jenis','refund','tanggal',raw->>'tanggal','periode',periods,'akun_kas',raw->>'rekening','asal_peristiwa',old.id,'asal_jurnal_id',j,
  'expected_jurnal',jsonb_build_object('balik',inverse,'catat',CASE WHEN p_aksi='buat'THEN lines ELSE'[]'::jsonb END,'ganti',CASE WHEN p_aksi='ubah'THEN lines ELSE'[]'::jsonb END));
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_refund49(uuid,uuid,integer,text,text,jsonb,uuid,bigint)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_refund47(p_akar uuid,p_revisi integer,p_aksi text,p_jenis text,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE t uuid;s jsonb;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();s:=lajur._snapshot_refund49(t,p_akar,p_revisi,p_aksi,p_jenis,p_raw);
 RETURN jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'));END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_refund47(uuid,integer,text,text,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.simpan_refund47(p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_jenis text,p_raw jsonb,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;raw jsonb;body jsonb;src jsonb;doc jsonb;snap jsonb;keys jsonb;known lajur.peristiwa_penjualan47%ROWTYPE;old lajur.peristiwa_penjualan47%ROWTYPE;
 event_id uuid:=gen_random_uuid();order_id uuid;target_id uuid;source_root uuid;roots uuid[];orders uuid[];num record;r jsonb;atom jsonb;aid uuid;discard uuid;BEGIN
 PERFORM lajur.awal_manufaktur28();SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 PERFORM pg_advisory_xact_lock_shared(7146094,hashtext(t::text));
 IF p_key IS NULL OR p_akar IS NULL OR p_key=p_akar OR p_jenis IS NULL OR p_jenis NOT IN('dp','retur')OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci, jenis sumber atau ringkasan refund tidak sah';END IF;
 raw:=lajur._isian_refund49(p_raw);body:=jsonb_build_object('akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'jenis_sumber',p_jenis,'isian',raw,'fingerprint',p_fp);
 IF p_jenis='dp'THEN
  src:=lajur._dana_penjualan49(t,(raw->>'sumber')::uuid,(raw->>'versi')::uuid);order_id:=(src->>'pesanan_id')::uuid;source_root:=(src->>'akar_id')::uuid;
 ELSE
  src:=lajur._retur_efektif50(t,(raw->>'sumber')::uuid);source_root:=(src->>'id')::uuid;target_id:=(src->>'tagihan_id')::uuid;
  doc:=lajur._dokumen_piutang49(t,target_id);order_id:=(doc->>'pesanan_id')::uuid;
 END IF;
 IF p_akar IN(source_root,target_id)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas refund harus berbeda dari sumber dan tagihan';END IF;
 orders:=CASE WHEN order_id IS NULL THEN ARRAY[]::uuid[]ELSE ARRAY[order_id]END;PERFORM lajur._kunci_pesanan47(t,orders);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'refund',body,a,session_user::name,role_id)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan refund dipakai untuk tindakan lain';END IF;RETURN known.id;END IF;
 keys:=lajur._kunci_operasi_penjualan47(t,p_key,ARRAY['balik','catat','ganti']);roots:=array_remove(ARRAY[p_akar,source_root,target_id],NULL);PERFORM lajur._kunci_akar_penjualan47(t,roots);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'refund',body,a,session_user::name,role_id)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan refund sudah dipakai';END IF;RETURN known.id;END IF;
 PERFORM lajur._validasi_kunci_penjualan47(t,keys);PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t AND(raw->>'tanggal')::date BETWEEN awal AND akhir ORDER BY id FOR SHARE;
 snap:=lajur._snapshot_refund49(t,p_akar,p_revisi,p_aksi,p_jenis,raw);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo sumber, refund atau dampak berubah; isian tetap, hitung kembali';END IF;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND kode IN(raw->>'rekening',snap->>'akun_kewajiban')ORDER BY kode FOR SHARE;
 IF p_jenis='dp'THEN src:=lajur._pastikan_dana49(t,(raw->>'sumber')::uuid,(raw->>'versi')::uuid);END IF;
 IF p_aksi='buat'THEN
  SELECT * INTO STRICT num FROM lajur._nomor_penjualan47(t,'refund',(raw->>'tanggal')::date);
  INSERT INTO lajur.akar_penjualan47(perusahaan_id,id,jenis,tahun,urutan,nomor)VALUES(t,p_akar,'refund',num.tahun,num.urutan,num.nomor);
 ELSE SELECT * INTO STRICT old FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id,revisi)=(t,p_akar,p_revisi);END IF;
 INSERT INTO lajur.peristiwa_penjualan47(perusahaan_id,id,akar_id,jenis,revisi,basis_revisi,asal_id,aksi,tanggal,pengguna_id,prinsipal,prinsipal_oid,permintaan_id,payload,fingerprint,snapshot)
 VALUES(t,event_id,p_akar,'refund',p_revisi+1,p_revisi,old.id,p_aksi,(raw->>'tanggal')::date,a,session_user,role_id,p_key,body,p_fp,snap);
 INSERT INTO lajur.refund_penjualan47(perusahaan_id,peristiwa_id,pelanggan_id,sumber_dana_id,dp45_versi_id,dp47_peristiwa_id,retur_peristiwa_id,
  akun_kas,akun_kewajiban,akun_ppn,akun_clearing_ppn,neto_minor,ppn_minor,total_minor,bruto_tercakup_minor,ppn_tercakup_minor,referensi)
 VALUES(t,event_id,(snap->>'pelanggan_id')::uuid,CASE WHEN p_jenis='dp'THEN(raw->>'sumber')::uuid END,
  CASE WHEN p_jenis='dp'AND(src->>'legacy')::boolean THEN(raw->>'versi')::uuid END,CASE WHEN p_jenis='dp'AND NOT(src->>'legacy')::boolean THEN(raw->>'versi')::uuid END,
  CASE WHEN p_jenis='retur'THEN(raw->>'versi')::uuid END,raw->>'rekening',snap->>'akun_kewajiban',NULL,
  CASE WHEN p_jenis='dp'AND(snap->>'bruto_tercakup_minor')::numeric>0 THEN snap->>'akun_kewajiban'END,
  (snap->>'neto_minor')::bigint,(snap->>'ppn_minor')::bigint,(snap->>'total_minor')::bigint,(snap->>'bruto_tercakup_minor')::bigint,(snap->>'ppn_tercakup_minor')::bigint,raw->>'referensi');
 FOR r IN SELECT value FROM jsonb_array_elements(snap->'atribusi')LOOP
  aid:=md5('lajur/refund-item49/'||event_id::text||'/'||(r->>'key'))::uuid;
  INSERT INTO lajur.atribusi_refund_penjualan47(perusahaan_id,peristiwa_id,id,retur_peristiwa_id,retur_item_id,atribusi_pajak_dp_id,legacy_dp45_versi_id,
   neto_minor,ppn_minor,total_minor,bruto_tercakup_minor,ppn_tercakup_minor,snapshot)
  VALUES(t,event_id,aid,(r->>'retur_peristiwa_id')::uuid,(r->>'retur_item_id')::uuid,(r->>'atribusi_pajak_dp_id')::uuid,(r->>'legacy_dp45_versi_id')::uuid,
   (r->>'neto_minor')::bigint,(r->>'ppn_minor')::bigint,(r->>'total_minor')::bigint,(r->>'bruto_tercakup_minor')::bigint,(r->>'ppn_tercakup_minor')::bigint,r);
  FOR atom IN SELECT value FROM jsonb_array_elements(snap->'atom')WHERE value->>'atribusi_pajak_dp_id'=r->>'atribusi_pajak_dp_id'AND value->>'cakupan_id'IS NOT NULL LOOP
   INSERT INTO lajur.pemakaian_cakupan_dp47(perusahaan_id,peristiwa_id,id,cakupan_id,refund_atribusi_id,neto_minor,ppn_minor,total_minor,snapshot)
   VALUES(t,event_id,md5('lajur/refund-cakupan49/'||aid::text||'/'||(atom->>'cakupan_id'))::uuid,(atom->>'cakupan_id')::uuid,aid,
    (atom->>'neto_minor')::bigint,(atom->>'ppn_minor')::bigint,(atom->>'total_minor')::bigint,atom);
  END LOOP;
 END LOOP;
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'balik',(raw->>'tanggal')::date,snap->'expected_jurnal'->'balik',(keys->>'balik')::uuid,(snap->>'asal_jurnal_id')::uuid);
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'catat',(raw->>'tanggal')::date,snap->'expected_jurnal'->'catat',(keys->>'catat')::uuid);
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'ganti',(raw->>'tanggal')::date,snap->'expected_jurnal'->'ganti',(keys->>'ganti')::uuid);
 PERFORM lajur._reservasi_penjualan47(t,event_id,keys);RETURN event_id;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_refund47(uuid,integer,uuid,text,text,jsonb,text)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
