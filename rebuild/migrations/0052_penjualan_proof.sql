-- Deferred proof prefix. No grants, activation or module marker. The complete
-- package requires proof55 and shipping-sidecar proof54 before activation.
-- Proofs reconstruct pre-event state with event and physical/cost ordinals;
-- neither a client snapshot nor a completed earlier proof is an authority.

CREATE FUNCTION lajur._validasi_akar_penjualan52(t uuid,p_akar uuid)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE a lajur.akar_penjualan47%ROWTYPE;e lajur.peristiwa_penjualan47%ROWTYPE;old lajur.faktur_barang_stok%ROWTYPE;BEGIN
 SELECT * INTO STRICT a FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id)=(t,p_akar);
 SELECT * INTO e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id)=(t,p_akar)ORDER BY revisi LIMIT 1;
 IF a.legacy_faktur31_id IS NOT NULL THEN
  SELECT * INTO STRICT old FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(t,a.legacy_faktur31_id);
  IF(a.id,a.jenis,a.nomor,a.tahun,a.urutan)IS DISTINCT FROM(old.id,'tagihan',old.nomor,extract(year FROM old.tanggal)::integer,NULL::bigint)
  OR(e.id IS NOT NULL AND(e.revisi<>1 OR e.aksi NOT IN('ubah','hapus')OR e.tanggal<>old.tanggal))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alias faktur lama tidak sama dengan identitas sumber; nomor TB baru tidak dibuat';END IF;
 ELSE
  IF e.id IS NULL OR e.revisi<>1 OR e.aksi<>'buat'OR a.tahun<>extract(year FROM e.tanggal)::integer
  OR NOT EXISTS(SELECT FROM lajur.nomor_penjualan47 n WHERE(n.perusahaan_id,n.jenis,n.tahun)=(t,a.jenis,a.tahun)AND n.terakhir>=a.urutan)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Akar atau nomor Penjualan tidak mempunyai peristiwa awal yang sah';END IF;
 END IF;
END $$;

CREATE FUNCTION lajur._validasi_detail_tagihan52(t uuid,p_event uuid,s jsonb)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE actual jsonb;expected jsonb;r jsonb;rows jsonb:='[]';raw jsonb:=s->'isian';BEGIN
 SELECT to_jsonb(h)INTO STRICT actual FROM lajur.tagihan_barang47 h WHERE(h.perusahaan_id,h.peristiwa_id)=(t,p_event);
 expected:=to_jsonb(jsonb_populate_record(NULL::lajur.tagihan_barang47,jsonb_build_object('perusahaan_id',t,'peristiwa_id',p_event,'jenis','tagihan',
  'mode',raw->>'mode','pelanggan_id',raw->>'pelanggan','pesanan_id',s->>'pesanan_id','jatuh_tempo',raw->>'jatuh_tempo','akun_piutang',raw->>'akun_piutang',
  'neto_minor',s->'neto_minor','ppn_minor',s->'ppn_minor','total_minor',s->'total_minor','harga_termasuk_pajak',raw->'harga_termasuk_pajak','referensi',raw->>'referensi')));
 IF actual IS DISTINCT FROM expected THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Header Tagihan tidak sama dengan snapshot terhitung';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(s->'item')LOOP
  expected:=to_jsonb(jsonb_populate_record(NULL::lajur.item_tagihan_barang47,jsonb_build_object('perusahaan_id',t,'peristiwa_id',p_event,
   'id',r->>'id','urutan',r->'urutan','produk_id',r->>'produk','gudang_id',r->>'gudang_id','satuan',r->>'satuan','rasio_satuan',r->>'rasio_satuan','rasio_dasar',r->>'rasio_dasar',
   'jumlah',r->>'jumlah','jumlah_dasar',r->>'jumlah_dasar','harga',r->>'harga','diskon_jenis',r->>'diskon_jenis','diskon',r->>'diskon',
   'sumber_penyerahan_id',r->>'sumber_penyerahan_id','neto_sumber_minor',r->'neto_sumber_minor','penyesuaian_neto_minor',r->'penyesuaian_neto_minor',
   'neto_minor',r->'neto_minor','dpp_minor',CASE WHEN r->'pajak'IS NULL OR r->'pajak'='null'::jsonb THEN(r->>'neto_minor')::bigint
    ELSE round((r->'pajak'->>'dpp_minor_pembilang')::numeric/(r->'pajak'->>'dpp_minor_penyebut')::numeric)::bigint END,
   'ppn_minor',r->'ppn_minor','total_minor',r->'total_minor','hpp_minor',r->'hpp_minor','akun_pendapatan',r->>'akun_pendapatan','akun_persediaan',r->>'akun_persediaan',
   'akun_hpp',r->>'akun_hpp','akun_belum_tagih',r->>'akun_belum_tagih','akun_ppn',r->'pajak'->>'akun_katalog','pajak_id',r->'pajak'->>'pajak_id',
   'versi_pajak_id',r->'pajak'->>'versi_id','perlakuan_pajak',coalesce(r->'pajak'->>'perlakuan','tanpa_pajak'),'tanggal_pajak',r->>'tanggal_pajak','snapshot',r)));
  rows:=rows||jsonb_build_array(expected);
 END LOOP;
 SELECT coalesce(jsonb_agg(to_jsonb(i)ORDER BY i.urutan),'[]')INTO actual FROM lajur.item_tagihan_barang47 i WHERE(i.perusahaan_id,i.peristiwa_id)=(t,p_event);
 IF actual IS DISTINCT FROM rows THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Seluruh item Tagihan wajib sama dengan snapshot; item tambahan atau hilang ditolak';END IF;
END $$;

CREATE FUNCTION lajur._validasi_detail_penerimaan52(t uuid,p_event uuid,s jsonb)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE actual jsonb;expected jsonb;r jsonb;rows jsonb:='[]';raw jsonb:=s->'isian';BEGIN
 SELECT to_jsonb(h)INTO STRICT actual FROM lajur.penerimaan_penjualan47 h WHERE(h.perusahaan_id,h.peristiwa_id)=(t,p_event);
 expected:=to_jsonb(jsonb_populate_record(NULL::lajur.penerimaan_penjualan47,jsonb_build_object('perusahaan_id',t,'peristiwa_id',p_event,'jenis','penerimaan','tujuan','tagihan',
  'pelanggan_id',s->>'pelanggan_id','sasaran_piutang_id',s->>'sasaran_id','pesanan_id',s->>'pesanan_id','akun_kas',raw->>'rekening',
  'neto_minor',s->'neto_minor','ppn_minor',s->'ppn_minor','total_minor',s->'total_minor','referensi',raw->>'referensi')));
 IF actual IS DISTINCT FROM expected THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Header Penerimaan tidak sama dengan snapshot terhitung';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(s->'atribusi')LOOP
  expected:=to_jsonb(jsonb_populate_record(NULL::lajur.atribusi_penerimaan47,jsonb_build_object('perusahaan_id',t,'peristiwa_id',p_event,
   'tagihan_peristiwa_id',r->>'tagihan_peristiwa_id','tagihan_item_id',CASE WHEN r->>'tagihan_peristiwa_id'IS NOT NULL THEN r->>'item'END,
   'legacy_faktur31_id',r->>'legacy_faktur31_id','legacy_item31_urutan',r->'legacy_item31_urutan',
   'neto_minor',r->'neto_minor','ppn_minor',r->'ppn_minor','total_minor',r->'total_minor','snapshot',r)))-'id';
  rows:=rows||jsonb_build_array(expected);
 END LOOP;
 SELECT coalesce(jsonb_agg(to_jsonb(i)-'id'ORDER BY i.snapshot->>'item'),'[]')INTO actual FROM lajur.atribusi_penerimaan47 i WHERE(i.perusahaan_id,i.peristiwa_id)=(t,p_event);
 SELECT coalesce(jsonb_agg(value ORDER BY value->'snapshot'->>'item'),'[]')INTO rows FROM jsonb_array_elements(rows);
 IF actual IS DISTINCT FROM rows THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Atribusi pembayaran per item tidak sama dengan snapshot';END IF;
END $$;

CREATE FUNCTION lajur._validasi_detail_retur52(t uuid,p_event uuid,s jsonb)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE actual jsonb;expected jsonb;r jsonb;rows jsonb:='[]';raw jsonb:=s->'isian';BEGIN
 SELECT to_jsonb(h)INTO STRICT actual FROM lajur.retur_penjualan47 h WHERE(h.perusahaan_id,h.peristiwa_id)=(t,p_event);
 expected:=to_jsonb(jsonb_populate_record(NULL::lajur.retur_penjualan47,jsonb_build_object('perusahaan_id',t,'peristiwa_id',p_event,'jenis','retur',
  'pelanggan_id',s->>'pelanggan_id','sasaran_piutang_id',s->>'sasaran_piutang_id','akun_piutang',s->>'akun_piutang','akun_kredit_pelanggan',s->>'akun_kredit_pelanggan',
  'neto_minor',s->'neto_minor','ppn_minor',s->'ppn_minor','total_minor',s->'total_minor','hpp_minor',s->'total_hpp_minor',
  'kurang_piutang_minor',s->'kurang_piutang_minor','kredit_pelanggan_minor',s->'kredit_pelanggan_minor','referensi',left(raw->>'alasan',240))));
 IF actual IS DISTINCT FROM expected THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Header Retur tidak sama dengan snapshot terhitung';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(s->'item')LOOP
  expected:=to_jsonb(jsonb_populate_record(NULL::lajur.item_retur_penjualan47,jsonb_build_object('perusahaan_id',t,'peristiwa_id',p_event,
   'id',r->>'id','urutan',r->'urutan','sumber_penyerahan_id',r->>'sumber_penyerahan_id','gudang_tujuan_id',r->>'gudang_id','produk_id',r->>'produk',
   'satuan',r->>'satuan','jumlah',r->>'jumlah','rasio_satuan',r->>'rasio_satuan','rasio_dasar',r->>'rasio_dasar','jumlah_dasar',r->>'jumlah_dasar',
   'neto_minor',r->'neto_minor','dpp_minor',r->'dpp_minor','ppn_minor',r->'ppn_minor','total_minor',r->'total_minor',
   'kurang_piutang_minor',r->'kurang_piutang_minor','kredit_pelanggan_minor',r->'kredit_pelanggan_minor','hpp_minor',r->'hpp_minor',
   'dokumen_biaya_asal_id',r->>'dokumen_biaya_asal_id','tagihan_peristiwa_id',r->>'tagihan_peristiwa_id','tagihan_item_id',r->>'tagihan_item_id',
   'legacy_faktur31_id',r->>'legacy_faktur31_id','legacy_item31_urutan',r->'legacy_item31_urutan','kondisi','layak_jual',
   'akun_pendapatan',r->>'akun_pendapatan','akun_persediaan',r->>'akun_persediaan','akun_hpp',r->>'akun_hpp','akun_ppn',r->'pajak'->>'akun_katalog',
   'pajak_id',r->'pajak'->>'pajak_id','versi_pajak_id',r->'pajak'->>'versi_id','snapshot',r)));
  rows:=rows||jsonb_build_array(expected);
 END LOOP;
 SELECT coalesce(jsonb_agg(to_jsonb(i)ORDER BY i.urutan),'[]')INTO actual FROM lajur.item_retur_penjualan47 i WHERE(i.perusahaan_id,i.peristiwa_id)=(t,p_event);
 IF actual IS DISTINCT FROM rows THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Seluruh item Retur wajib sama dengan sumber dan snapshot terhitung';END IF;
END $$;

CREATE FUNCTION lajur._validasi_fisik_penjualan52(t uuid,p_event uuid,p_keys text[])RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;g lajur.gerakan_penjualan47%ROWTYPE;d lajur.dokumen_biaya_stok%ROWTYPE;
 basis jsonb;items jsonb;expected jsonb;actual text[];j uuid;parent uuid;source uuid;mod text;cost_leg text;BEGIN
 SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id)=(t,p_event);
 SELECT coalesce(array_agg(kaki ORDER BY kaki),'{}')INTO actual FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event);
 SELECT coalesce(array_agg(x ORDER BY x),'{}')INTO p_keys FROM unnest(p_keys)x;
 IF actual IS DISTINCT FROM p_keys THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kaki fisik tambahan, hilang atau tidak sesuai tindakan Penjualan';END IF;
 FOR g IN SELECT * FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event)ORDER BY ordinal LOOP
  source:=NULL;parent:=NULL;
  IF g.kaki='keluar'THEN items:=lajur._vektor_tagihan_fisik47(t,p_event);basis:=e.snapshot;mod:='tagihan47';cost_leg:='masuk';
  ELSIF g.kaki='retur'THEN items:=lajur._vektor_retur_fisik47(t,p_event);basis:=e.snapshot;mod:='retur47';cost_leg:='masuk';
  ELSIF g.kaki='balik'THEN
   source:=(e.snapshot->>'fisik_sumber')::uuid;basis:=lajur._dokumen_tagihan_fisik47(t,source);items:=basis->'item';
   parent:=(basis->>'dokumen_biaya_id')::uuid;basis:=basis->'snapshot';mod:='tagihan47_balik';cost_leg:='balik';
  ELSE
   source:=(e.snapshot->>'fisik_sumber')::uuid;
   SELECT snapshot INTO STRICT basis FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,source,'retur');
   items:=basis->'item';parent:=lajur._id_biaya29(source,'masuk');mod:='retur47_balik';cost_leg:='balik';
  END IF;
  IF g.kaki IN('keluar','retur')THEN
   SELECT jurnal_id INTO j FROM lajur.kaki_jurnal_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,p_event,'catat');
  ELSE
   SELECT jurnal_id INTO j FROM lajur.kaki_jurnal_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event)AND asal_jurnal_id IS NOT NULL ORDER BY kaki LIMIT 1;
  END IF;
  expected:=jsonb_build_object('dokumen_id',p_event,'akar_id',e.akar_id,'tanggal',e.tanggal,'jurnal_id',j,'item',items,'gudang',basis->'gudang');
  IF source IS NOT NULL THEN expected:=expected||jsonb_build_object('sumber_fisik',source);END IF;
  IF g.snapshot IS DISTINCT FROM expected OR g.asal_dokumen_biaya_id IS DISTINCT FROM parent THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Vektor fisik Penjualan bukan item aktual atau pembalik immutable sumber';END IF;
  SELECT * INTO STRICT d FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg)=(t,mod,p_event,cost_leg);
  IF(d.id,d.asal_id,d.tanggal)IS DISTINCT FROM(lajur._id_biaya29(p_event,cost_leg),parent,e.tanggal)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Dokumen biaya Penjualan tidak cocok dengan kaki fisiknya';END IF;
  PERFORM lajur.jaga_urutan_fisik26(t,g.ordinal);
 END LOOP;
 IF(SELECT count(*)FROM lajur.dokumen_biaya_stok WHERE perusahaan_id=t AND dokumen_id=p_event)
  IS DISTINCT FROM cardinality(p_keys)::bigint THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah dokumen biaya Penjualan tidak sama dengan kaki fisik';END IF;
 IF cardinality(p_keys)>0 THEN PERFORM lajur._kontrol_biaya29(t);END IF;
END $$;

CREATE FUNCTION lajur._validasi_peristiwa_penjualan52(t uuid,p_event uuid)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;previous lajur.peristiwa_penjualan47%ROWTYPE;a lajur.akar_penjualan47%ROWTYPE;
 actor uuid;tenant uuid;role_id oid;expected jsonb;body jsonb;contract55 jsonb;labels text[];physical text[]:='{}';inverse_map jsonb:='{}';
 m lajur.gerakan_penjualan47%ROWTYPE;c lajur.dokumen_biaya_stok%ROWTYPE;j lajur.jurnal%ROWTYPE;k lajur.kaki_jurnal_penjualan47%ROWTYPE;
 x record;r jsonb;wanted jsonb;actual jsonb;reservation jsonb;line_count integer:=0;detail_count bigint;target uuid;source_journal uuid;BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT tenant,actor,role_id FROM lajur._konteks_pemesanan44();
 SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id)=(t,p_event);
 IF(tenant,actor,session_user::name,role_id,CURRENT_TIMESTAMP)IS DISTINCT FROM(t,e.pengguna_id,e.prinsipal,e.prinsipal_oid,e.waktu)THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Aktor, prinsipal, perusahaan atau waktu peristiwa Penjualan tidak sah';END IF;
 SELECT * INTO STRICT a FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id)=(t,e.akar_id);
 PERFORM lajur._validasi_akar_penjualan52(t,e.akar_id);
 IF e.revisi>1 THEN
  SELECT * INTO STRICT previous FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id,revisi)=(t,e.akar_id,e.revisi-1);
  IF(previous.id,previous.jenis)IS DISTINCT FROM(e.asal_id,e.jenis)OR previous.ordinal>=e.ordinal OR previous.aksi IN('hapus','balik')THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rantai atau urutan revisi Penjualan tidak sah';END IF;
 END IF;
 SELECT count(*)INTO detail_count FROM(
  SELECT peristiwa_id FROM lajur.tagihan_barang47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event)
  UNION ALL SELECT peristiwa_id FROM lajur.penerimaan_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event)
  UNION ALL SELECT peristiwa_id FROM lajur.alokasi_dp_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event)
  UNION ALL SELECT peristiwa_id FROM lajur.retur_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event)
  UNION ALL SELECT peristiwa_id FROM lajur.refund_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event))q;
 IF detail_count<>1 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Peristiwa Penjualan wajib mempunyai tepat satu detail bertipe';END IF;
 IF e.jenis='tagihan'THEN
  IF e.aksi='buat'THEN
   SELECT * INTO m FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,p_event,'keluar');
   SELECT * INTO c FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg)=(t,'tagihan47',p_event,'masuk');
   expected:=lajur._snapshot_tagihan48(t,e.akar_id,0,e.payload->'isian',e.id,c.ordinal,m.ordinal,e.ordinal,NULL);
   labels:=ARRAY['induk','harga','catat'];
   IF expected->'isian'->>'mode'='langsung'THEN physical:=ARRAY['keluar'];END IF;
   body:=jsonb_build_object('akar',e.akar_id,'basis_revisi',e.basis_revisi,'aksi',e.aksi,'isian',expected->'isian','fingerprint',e.fingerprint);
  ELSIF e.aksi IN('ubah','hapus')THEN
   expected:=lajur._snapshot_koreksi_tagihan50(t,e.akar_id,e.basis_revisi,e.aksi,e.payload->'isian',e.payload->>'alasan',e.id,e.ordinal);
   labels:=ARRAY['induk','harga','catat'];
   FOR r IN SELECT value FROM jsonb_array_elements(expected->'jurnal_asal')LOOP
    labels:=array_append(labels,r->>'kaki');inverse_map:=inverse_map||jsonb_build_object(r->>'kaki',r->>'jurnal_id');
   END LOOP;
   IF(expected->>'fisik_tindakan')::boolean THEN physical:=ARRAY['balik'];IF e.aksi='ubah'THEN physical:=array_append(physical,'keluar');END IF;END IF;
   body:=jsonb_build_object('akar',e.akar_id,'basis_revisi',e.basis_revisi,'aksi',e.aksi,'isian',e.payload->'isian','alasan',e.payload->>'alasan','fingerprint',e.fingerprint);
  ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Tindakan Tagihan belum mempunyai proof';END IF;
  PERFORM lajur._validasi_detail_tagihan52(t,p_event,expected);
 ELSIF e.jenis='penerimaan'THEN
  expected:=lajur._snapshot_penerimaan49(t,(e.payload->>'tagihan')::uuid,e.akar_id,e.basis_revisi,e.aksi,e.payload->'isian',e.id,e.ordinal);
  labels:=ARRAY['induk','catat','balik','ganti'];inverse_map:=jsonb_build_object('balik',expected->>'asal_jurnal_id');
  body:=jsonb_build_object('tagihan',e.payload->>'tagihan','akar',e.akar_id,'basis_revisi',e.basis_revisi,'aksi',e.aksi,'isian',expected->'isian','fingerprint',e.fingerprint);
  PERFORM lajur._validasi_detail_penerimaan52(t,p_event,expected);
 ELSIF e.jenis='retur'THEN
  IF e.aksi='buat'THEN
   SELECT * INTO m FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,p_event,'retur');
   expected:=lajur._snapshot_retur50(t,(e.payload->>'tagihan')::uuid,e.akar_id,e.payload->'isian',e.ordinal,e.id,m.ordinal,NULL);
   labels:=ARRAY['induk','catat'];physical:=ARRAY['retur'];
   body:=jsonb_build_object('tagihan',e.payload->>'tagihan','akar',e.akar_id,'aksi',e.aksi,'isian',expected->'isian','fingerprint',e.fingerprint);
  ELSIF e.aksi IN('ubah','hapus')THEN
   SELECT * INTO m FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,p_event,'retur_balik');
   SELECT * INTO c FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg)=(t,'retur47_balik',p_event,'balik');
   expected:=lajur._snapshot_koreksi_retur50(t,(e.payload->>'tagihan')::uuid,e.akar_id,e.basis_revisi,e.aksi,e.payload->'isian',e.id,e.ordinal,m.ordinal,c.ordinal);
   labels:=ARRAY['induk','balik','catat'];physical:=ARRAY['retur_balik'];IF e.aksi='ubah'THEN physical:=array_append(physical,'retur');END IF;
   inverse_map:=jsonb_build_object('balik',expected->>'jurnal_asal');
   body:=jsonb_build_object('tagihan',e.payload->>'tagihan','akar',e.akar_id,'basis_revisi',e.basis_revisi,'aksi',e.aksi,'isian',expected->'isian','fingerprint',e.fingerprint);
  ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Tindakan Retur belum mempunyai proof';END IF;
  PERFORM lajur._validasi_detail_retur52(t,p_event,expected);
 ELSIF e.jenis IN('uang_muka','alokasi','refund')THEN
  IF to_regprocedure('lajur._kontrak_keuangan_penjualan55(uuid,uuid)')IS NULL THEN
   RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='HOLD: proof keuangan Penjualan55 belum terpasang';END IF;
  contract55:=lajur._kontrak_keuangan_penjualan55(t,p_event);expected:=contract55->'snapshot';body:=contract55->'body';inverse_map:=contract55->'inverse_map';
  SELECT array_agg(v.label ORDER BY v.n)INTO labels FROM jsonb_array_elements_text(contract55->'labels')WITH ORDINALITY AS v(label,n);
 ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jenis peristiwa Penjualan belum mempunyai proof';
 END IF;
 IF e.payload IS DISTINCT FROM body OR e.snapshot IS DISTINCT FROM expected
 OR e.fingerprint IS DISTINCT FROM encode(sha256(convert_to(expected::text,'UTF8')),'hex')
 OR e.payload->>'fingerprint'IS DISTINCT FROM e.fingerprint
 OR e.tanggal IS DISTINCT FROM coalesce((expected->>'tanggal')::date,(expected->'isian'->>'tanggal')::date)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Payload, snapshot, tanggal atau fingerprint Penjualan bukan hasil perhitungan sebelum peristiwa';END IF;
 -- Financial55 closes its typed child sets. Invoices/ordinary receipts/returns
 -- cannot smuggle financial details through their otherwise valid envelope.
 IF e.jenis NOT IN('uang_muka','alokasi','refund')AND(EXISTS(SELECT FROM lajur.atribusi_pajak_dp47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event))
 OR EXISTS(SELECT FROM lajur.cakupan_pajak_penyerahan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event))
 OR EXISTS(SELECT FROM lajur.atribusi_alokasi_dp47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event))
 OR EXISTS(SELECT FROM lajur.atribusi_refund_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event))
 OR EXISTS(SELECT FROM lajur.pemakaian_cakupan_dp47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event)))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Detail keuangan tidak sesuai jenis peristiwa induk';END IF;
 IF e.jenis NOT IN('penerimaan','uang_muka')AND EXISTS(SELECT FROM lajur.atribusi_penerimaan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Atribusi Penerimaan berada pada jenis peristiwa yang salah';END IF;
 -- Every reserved key is mandatory, including empty/no-journal legs.
 SELECT jsonb_object_agg(kaki,permintaan_id)INTO reservation FROM lajur.reservasi_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event);
 SELECT jsonb_object_agg(n.label,CASE WHEN n.label='induk'THEN e.permintaan_id ELSE lajur._kunci_penjualan47(t,e.permintaan_id,n.label)END)INTO wanted FROM unnest(labels)AS n(label);
 IF reservation IS DISTINCT FROM wanted THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Reservasi induk atau seluruh kaki Penjualan tidak lengkap';END IF;
 IF jsonb_typeof(expected->'expected_jurnal')IS DISTINCT FROM'object'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kontrak jurnal Penjualan tidak lengkap';END IF;
 FOR x IN SELECT key,value FROM jsonb_each(expected->'expected_jurnal')LOOP
  IF NOT x.key=ANY(labels)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kaki jurnal Penjualan tidak mempunyai reservasi';END IF;
  wanted:=lajur._baris_penjualan47(x.value);
  SELECT * INTO k FROM lajur.kaki_jurnal_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,p_event,x.key);
  IF wanted='[]'::jsonb THEN
   IF k.jurnal_id IS NOT NULL OR EXISTS(SELECT FROM lajur.jurnal WHERE perusahaan_id=t AND permintaan_id=(reservation->>x.key)::uuid)THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kaki nol tidak boleh menghasilkan jurnal';END IF;
  ELSE
   line_count:=line_count+1;source_journal:=(inverse_map->>x.key)::uuid;
   IF k.jurnal_id IS NULL OR k.permintaan_id IS DISTINCT FROM(reservation->>x.key)::uuid OR k.asal_jurnal_id IS DISTINCT FROM source_journal THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas kaki atau pembalik jurnal Penjualan tidak sesuai';END IF;
   SELECT * INTO STRICT j FROM lajur.jurnal WHERE(perusahaan_id,id)=(t,k.jurnal_id);
   IF(j.permintaan_id,j.tanggal,j.diposting_oleh,j.diposting_pada)IS DISTINCT FROM(k.permintaan_id,e.tanggal,e.pengguna_id,e.waktu)THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Permintaan, tanggal atau aktor jurnal Penjualan tidak sesuai';END IF;
   SELECT lajur._baris_penjualan47(jsonb_agg(jsonb_build_object('akun',akun,'debit',debit,'kredit',kredit)ORDER BY urutan))INTO actual
    FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,j.id);
   IF actual IS DISTINCT FROM wanted THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal kanonis tidak sama dengan dampak Penjualan terhitung';END IF;
   IF source_journal IS NOT NULL THEN
    SELECT lajur._baris_penjualan47(jsonb_agg(jsonb_build_object('akun',akun,'debit',kredit,'kredit',debit)ORDER BY urutan))INTO actual
     FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,source_journal);
    IF actual IS DISTINCT FROM wanted THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik Penjualan tidak sama dengan jurnal asal';END IF;
   END IF;
  END IF;
 END LOOP;
 IF(SELECT count(*)FROM lajur.kaki_jurnal_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event))<>line_count
 OR EXISTS(SELECT FROM lajur.jurnal jx WHERE jx.perusahaan_id=t AND jx.permintaan_id IN(SELECT value::uuid FROM jsonb_each_text(reservation))
  AND NOT EXISTS(SELECT FROM lajur.kaki_jurnal_penjualan47 kk WHERE(kk.perusahaan_id,kk.peristiwa_id,kk.jurnal_id)=(t,p_event,jx.id)))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Ada jurnal Penjualan tambahan atau tidak tertaut';END IF;
 PERFORM lajur._validasi_fisik_penjualan52(t,p_event,physical);
 IF to_regprocedure('lajur._validasi_kapasitas_peristiwa55(uuid,uuid)')IS NULL THEN
  RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='HOLD: proof kapasitas keuangan Penjualan55 belum terpasang';END IF;
 PERFORM lajur._validasi_kapasitas_peristiwa55(t,p_event);
END $$;

CREATE FUNCTION lajur._validasi_nomor_penjualan52(t uuid,p_jenis text,p_tahun integer)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE last_number bigint;max_number bigint;used bigint;BEGIN
 SELECT terakhir INTO STRICT last_number FROM lajur.nomor_penjualan47 WHERE(perusahaan_id,jenis,tahun)=(t,p_jenis,p_tahun);
 SELECT max(urutan),count(*)INTO max_number,used FROM lajur.akar_penjualan47
  WHERE(perusahaan_id,jenis,tahun)=(t,p_jenis,p_tahun)AND legacy_faktur31_id IS NULL;
 IF(last_number,last_number)IS DISTINCT FROM(max_number,used)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Penerbitan nomor Penjualan tidak sesuai jumlah dan urutan dokumen';END IF;
END $$;

CREATE FUNCTION lajur._validasi_registry_penjualan52(p_table text,p_row jsonb)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid:=(p_row->>'perusahaan_id')::uuid;rid uuid:=(p_row->>'id')::uuid;tenant uuid;owner_root uuid;
 old lajur.faktur_barang_stok%ROWTYPE;oi lajur.item_faktur_barang_stok%ROWTYPE;sj lajur.versi_pengiriman46%ROWTYPE;
 e lajur.peristiwa_penjualan47%ROWTYPE;i lajur.item_tagihan_barang47%ROWTYPE;expected jsonb;customer uuid;product uuid;warehouse uuid;
BEGIN
 SELECT perusahaan_id INTO STRICT tenant FROM lajur._konteks_pemesanan44();
 IF tenant IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Registry Penjualan tidak sesuai perusahaan pengguna';END IF;
 IF p_table='sasaran_piutang47'THEN
  IF p_row->>'legacy_faktur31_id'IS NOT NULL THEN
   owner_root:=(p_row->>'legacy_faktur31_id')::uuid;
   SELECT * INTO STRICT old FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(t,owner_root);
   customer:=old.pelanggan_id;expected:=jsonb_build_object('legacy_faktur31',owner_root);
  ELSE
   owner_root:=(p_row->>'tagihan_akar_id')::uuid;
   SELECT v.* INTO STRICT e FROM lajur.peristiwa_penjualan47 v WHERE(v.perusahaan_id,v.akar_id,v.jenis)=(t,owner_root,'tagihan')ORDER BY v.revisi LIMIT 1;
   SELECT pelanggan_id INTO STRICT customer FROM lajur.tagihan_barang47 WHERE(perusahaan_id,peristiwa_id)=(t,e.id);
   expected:=jsonb_build_object('tagihan',owner_root);
  END IF;
  IF rid IS DISTINCT FROM md5('lajur/piutang47/'||t::text||'/'||owner_root::text)::uuid
  OR(p_row->>'pelanggan_id')::uuid IS DISTINCT FROM customer OR p_row->'snapshot'IS DISTINCT FROM expected THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas piutang atau snapshot registry tidak sama dengan sumber immutable';END IF;
 ELSIF p_table='sumber_penyerahan47'THEN
  IF p_row->>'legacy_faktur31_id'IS NOT NULL THEN
   SELECT * INTO STRICT old FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(t,(p_row->>'legacy_faktur31_id')::uuid);
   SELECT * INTO STRICT oi FROM lajur.item_faktur_barang_stok WHERE(perusahaan_id,dokumen_id,urutan)=(t,old.id,(p_row->>'legacy_item31_urutan')::smallint);
   product:=oi.produk_id;warehouse:=old.gudang_id;
   expected:=jsonb_build_object('legacy_faktur31',old.id,'urutan',oi.urutan,'snapshot',oi.snapshot);
   IF rid IS DISTINCT FROM md5('lajur/penyerahan47/'||t::text||'/'||old.id::text||'/'||oi.urutan::text)::uuid THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas sumber fisik faktur lama tidak sesuai';END IF;
  ELSIF p_row->>'legacy_pengiriman46_id'IS NOT NULL THEN
   SELECT * INTO STRICT sj FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(t,(p_row->>'legacy_pengiriman46_id')::uuid);
   product:=sj.produk_id;warehouse:=sj.gudang_id;expected:=lajur._identitas_pengiriman48(t,sj.id);
   IF to_regprocedure('lajur._validasi_sidecar_pengiriman54(uuid,uuid)')IS NULL THEN
    RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='HOLD: proof sidecar Pengiriman54 belum terpasang';END IF;
   PERFORM lajur._validasi_sidecar_pengiriman54(t,sj.id);
   IF rid IS DISTINCT FROM md5('lajur/penyerahan47/'||t::text||'/'||sj.id::text)::uuid THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas sumber fisik Pengiriman tidak sesuai';END IF;
  ELSE
   SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id,jenis)=(t,(p_row->>'tagihan_peristiwa_id')::uuid,'tagihan');
   SELECT * INTO STRICT i FROM lajur.item_tagihan_barang47 WHERE(perusahaan_id,peristiwa_id,id)=(t,e.id,(p_row->>'tagihan_item_id')::uuid);
   product:=i.produk_id;warehouse:=i.gudang_id;expected:=lajur._identitas_tagihan_fisik50(t,e.id,i.id);
   IF rid IS DISTINCT FROM md5('lajur/penyerahan47/'||t::text||'/'||e.id::text||'/'||i.id::text)::uuid
   OR NOT EXISTS(SELECT FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,e.id,'keluar'))THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Registry fisik tagihan wajib menunjuk pengeluaran aktual, bukan versi keuangan';END IF;
  END IF;
  IF(p_row->>'produk_id',p_row->>'gudang_id')IS DISTINCT FROM(product::text,warehouse::text)OR p_row->'snapshot'IS DISTINCT FROM expected THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Barang, gudang atau snapshot sumber fisik registry tidak sesuai';END IF;
 ELSIF p_table='sumber_dana47'THEN
  IF to_regprocedure('lajur._validasi_registry_dana55(uuid,jsonb)')IS NULL THEN
   RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='HOLD: proof registry sumber dana55 belum terpasang';END IF;
  PERFORM lajur._validasi_registry_dana55(t,p_row);
 ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jenis registry Penjualan belum mempunyai proof';
 END IF;
END $$;

CREATE FUNCTION lajur.jaga_penjualan52()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE row_data jsonb:=to_jsonb(NEW);t uuid:=(row_data->>'perusahaan_id')::uuid;event_id uuid;tenant uuid;BEGIN
 SELECT perusahaan_id INTO STRICT tenant FROM lajur._konteks_pemesanan44();
 IF tenant IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan baris Penjualan tidak sesuai pengguna';END IF;
 IF TG_TABLE_NAME='nomor_penjualan47'THEN
  PERFORM lajur._validasi_nomor_penjualan52(t,NEW.jenis,NEW.tahun);
 ELSIF TG_TABLE_NAME='akar_penjualan47'THEN
  PERFORM lajur._validasi_akar_penjualan52(t,NEW.id);
  IF NEW.legacy_faktur31_id IS NULL THEN PERFORM lajur._validasi_nomor_penjualan52(t,NEW.jenis,NEW.tahun);END IF;
 ELSIF TG_TABLE_NAME IN('sasaran_piutang47','sumber_penyerahan47','sumber_dana47')THEN
  PERFORM lajur._validasi_registry_penjualan52(TG_TABLE_NAME,row_data);
 ELSIF TG_TABLE_NAME='komposisi_penjualan47'THEN
  IF to_regprocedure('lajur._validasi_komposisi_penjualan55(uuid,uuid)')IS NULL THEN
   RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='HOLD: proof komposisi penyimpanan Penjualan belum terpasang';END IF;
  PERFORM lajur._validasi_komposisi_penjualan55(t,(row_data->>'induk_id')::uuid);
  PERFORM lajur._validasi_peristiwa_penjualan52(t,(row_data->>'induk_id')::uuid);
  PERFORM lajur._validasi_peristiwa_penjualan52(t,(row_data->>'anak_id')::uuid);
 ELSIF TG_TABLE_NAME='cakupan_pajak_penyerahan47'AND row_data->>'peristiwa_id'IS NULL THEN
  IF row_data->>'pengiriman46_versi_id'IS NULL OR to_regprocedure('lajur._validasi_sidecar_pengiriman54(uuid,uuid)')IS NULL THEN
   RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='HOLD: proof sidecar Pengiriman54 belum terpasang atau sumber tidak lengkap';END IF;
  PERFORM lajur._validasi_sidecar_pengiriman54(t,(row_data->>'pengiriman46_versi_id')::uuid);
 ELSE
  event_id:=CASE WHEN TG_TABLE_NAME='peristiwa_penjualan47'THEN(row_data->>'id')::uuid ELSE(row_data->>'peristiwa_id')::uuid END;
  IF event_id IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pemilik detail Penjualan tidak tersedia';END IF;
  PERFORM lajur._validasi_peristiwa_penjualan52(t,event_id);
 END IF;
 RETURN NULL;
END $$;

-- Every child addition reruns the complete proof. A late child cannot reuse a
-- successful earlier SET CONSTRAINTS result or attach to an older transaction.
DO $proof52$ DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['akar_penjualan47','peristiwa_penjualan47','kaki_jurnal_penjualan47','tagihan_barang47','item_tagihan_barang47',
 'sasaran_piutang47','penerimaan_penjualan47','sumber_dana47','sumber_penyerahan47','alokasi_dp_penjualan47','retur_penjualan47','item_retur_penjualan47',
 'refund_penjualan47','atribusi_penerimaan47','atribusi_pajak_dp47','atribusi_alokasi_dp47','cakupan_pajak_penyerahan47','gerakan_penjualan47',
 'reservasi_penjualan47','atribusi_refund_penjualan47','pemakaian_cakupan_dp47','komposisi_penjualan47']LOOP
  EXECUTE format('CREATE CONSTRAINT TRIGGER bukti_penjualan52 AFTER INSERT ON lajur.%I DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_penjualan52()',n);
 END LOOP;
 CREATE CONSTRAINT TRIGGER bukti_nomor_penjualan52 AFTER INSERT OR UPDATE ON lajur.nomor_penjualan47
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_penjualan52();
END $proof52$;
DO $private52$ DECLARE p record;BEGIN
 FOR p IN SELECT oid::regprocedure sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname IN('_validasi_akar_penjualan52',
 '_validasi_detail_tagihan52','_validasi_detail_penerimaan52','_validasi_detail_retur52','_validasi_fisik_penjualan52',
 '_validasi_peristiwa_penjualan52','_validasi_nomor_penjualan52','_validasi_registry_penjualan52','jaga_penjualan52')LOOP
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor',p.sig);
 END LOOP;
END $private52$;
