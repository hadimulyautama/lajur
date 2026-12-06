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
  SELECT coalesce(a.tagihan_item_id,lajur._item_lama_penjualan47(t,a.legacy_faktur31_id,a.legacy_item31_urutan))item,a.total_minor::numeric amount,a.ppn_minor::numeric vat_amount
  FROM lajur.atribusi_penerimaan47 a JOIN lajur.penerimaan_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(a.perusahaan_id,a.peristiwa_id)
  JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
  WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,target)AND e.id IS DISTINCT FROM p_kecuali AND e.aksi NOT IN('hapus','balik')
  AND(p_cutoff IS NULL OR e.tanggal<=p_cutoff)AND(p_event_before IS NULL OR e.ordinal<p_event_before)AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)
   AND n.revisi>e.revisi AND n.id IS DISTINCT FROM p_kecuali AND(p_cutoff IS NULL OR n.tanggal<=p_cutoff)AND(p_event_before IS NULL OR n.ordinal<p_event_before))
  UNION ALL
  SELECT coalesce(a.tagihan_item_id,lajur._item_lama_penjualan47(t,a.legacy_faktur31_id,a.legacy_item31_urutan)),a.total_minor::numeric,a.ppn_minor::numeric
  FROM lajur.atribusi_alokasi_dp47 a JOIN lajur.alokasi_dp_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(a.perusahaan_id,a.peristiwa_id)
  JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
  WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,target)AND e.id IS DISTINCT FROM p_kecuali AND e.aksi NOT IN('hapus','balik')
  AND(p_cutoff IS NULL OR e.tanggal<=p_cutoff)AND(p_event_before IS NULL OR e.ordinal<p_event_before)AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)
   AND n.revisi>e.revisi AND n.id IS DISTINCT FROM p_kecuali AND(p_cutoff IS NULL OR n.tanggal<=p_cutoff)AND(p_event_before IS NULL OR n.ordinal<p_event_before))),
 grouped AS(SELECT item,sum(amount)amount,sum(vat_amount)vat_amount FROM receipt_items GROUP BY item),
 returned_items AS(
  SELECT coalesce(i.tagihan_item_id,lajur._item_lama_penjualan47(t,i.legacy_faktur31_id,i.legacy_item31_urutan))item,sum(i.total_minor::numeric)amount,sum(i.ppn_minor::numeric)vat_amount
  FROM lajur.item_retur_penjualan47 i JOIN lajur.retur_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(i.perusahaan_id,i.peristiwa_id)
  JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
  WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,target)AND e.id IS DISTINCT FROM p_kecuali AND e.aksi NOT IN('hapus','balik')
  AND(p_cutoff IS NULL OR e.tanggal<=p_cutoff)AND(p_event_before IS NULL OR e.ordinal<p_event_before)
  AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)
   AND n.revisi>e.revisi AND n.id IS DISTINCT FROM p_kecuali AND(p_cutoff IS NULL OR n.tanggal<=p_cutoff)AND(p_event_before IS NULL OR n.ordinal<p_event_before))
  GROUP BY coalesce(i.tagihan_item_id,lajur._item_lama_penjualan47(t,i.legacy_faktur31_id,i.legacy_item31_urutan)))
 SELECT coalesce(jsonb_agg(i.value||jsonb_build_object('dibayar_minor',coalesce(g.amount,0),'dibayar_ppn_minor',coalesce(g.vat_amount,0),
  'retur_minor',coalesce(r.amount,0),'retur_ppn_minor',coalesce(r.vat_amount,0),
  'sisa_minor',greatest((i.value->>'total_minor')::numeric-coalesce(g.amount,0)-coalesce(r.amount,0),0))ORDER BY(i.value->>'urutan')::integer),'[]'::jsonb)
 INTO details FROM jsonb_array_elements(base->'item')i(value)LEFT JOIN grouped g ON g.item=(i.value->>'id')::uuid
 LEFT JOIN returned_items r ON r.item=(i.value->>'id')::uuid;
 RETURN base||jsonb_build_object('penerimaan_minor',paid,'dp_minor',advanced,'retur_minor',returned,'refund_minor',refunded,
  'saldo_bersih_minor',net,'sisa_minor',greatest(net,0),'kredit_minor',greatest(-net,0),'item',details);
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
 isi:=lajur._isian_penerimaan49(p_raw);hari:=(isi->>'tanggal')::date;amount:=(isi->>'jumlah')::numeric*100;
 base:=lajur._saldo_piutang49(t,p_tagihan,NULL,p_kecuali,p_event_before);
 IF base->>'aksi'IN('hapus','balik')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan sudah dihapus';END IF;
 IF hari<(base->>'tanggal')::date THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pembayaran sebelum tagihan dicatat sebagai uang muka, bukan Penerimaan tagihan';END IF;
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
  IF EXISTS(SELECT FROM lajur.retur_penjualan47 WHERE(perusahaan_id,sasaran_piutang_id)=(t,(base->>'sasaran_id')::uuid))THEN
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
   old_part:=coalesce((old_item->>'total_minor')::numeric,0);old_vat:=coalesce((old_item->>'ppn_minor')::numeric,0);part:=(row->>'jumlah')::numeric*100;
   IF part>old_part+(item->>'sisa_minor')::numeric THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi melebihi sisa item. Pembayaran tidak dipindahkan ke item lain secara otomatis';END IF;
   -- This records the tax composition of a payment, never a second tax point.
   -- Last payment takes the remaining component; cost29 allocation is shared.
   remaining_gross:=(item->>'total_minor')::numeric-(item->>'retur_minor')::numeric-(item->>'dibayar_minor')::numeric+old_part;
   remaining_vat:=(item->>'ppn_minor')::numeric-(item->>'retur_ppn_minor')::numeric-(item->>'dibayar_ppn_minor')::numeric+old_vat;
   IF remaining_gross<=0 OR remaining_vat<0 OR remaining_vat>remaining_gross THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Komponen pajak pembayaran tidak cocok dengan sisa item';END IF;
   vat:=lajur._alokasi_biaya29(remaining_gross,remaining_vat,part);net:=part-vat;sum_vat:=sum_vat+vat;
   rows:=rows||jsonb_build_array(jsonb_build_object('item',row->>'item','total_minor',part,'neto_minor',net,'ppn_minor',vat,
    'tagihan_peristiwa_id',base->'peristiwa_id','legacy_faktur31_id',CASE WHEN(base->>'legacy')::boolean THEN p_tagihan END,
    'legacy_item31_urutan',item->'legacy_item31_urutan'));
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
