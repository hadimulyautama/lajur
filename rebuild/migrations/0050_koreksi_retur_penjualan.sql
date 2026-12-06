-- Wrong-record correction and real returns are separate append-only events.
-- Financial/physical engines, request locks and numbering are shared. No grants
-- or activation before the complete package51 validates its deferred proofs.

CREATE FUNCTION lajur._isian_lama_tagihan50(t uuid,p_doc jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE old lajur.faktur_barang_stok%ROWTYPE;i jsonb;rows jsonb:='[]';accounts jsonb:='[]';raw jsonb;BEGIN
 IF p_doc->'snapshot'?'isian'THEN
  -- Historical DP applications remain their own events, never a command to
  -- allocate them a second time when an invoice is opened for correction.
  RETURN(p_doc->'snapshot'->'isian')||jsonb_build_object('alokasi_dp','[]'::jsonb);
 END IF;
 SELECT * INTO STRICT old FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(t,(p_doc->>'id')::uuid);
 FOR i IN SELECT value FROM jsonb_array_elements(p_doc->'item')LOOP
  rows:=rows||jsonb_build_array(jsonb_build_object('id',i->>'id','produk',i->>'produk','produk_revisi',i->>'produk_revisi','deskripsi',coalesce(i->>'nama',''),
   'jumlah',i->>'jumlah','satuan',i->>'satuan','harga',i->>'harga','diskon_jenis','persen','diskon','0','versi_ppn',''));
  accounts:=accounts||jsonb_build_array(jsonb_build_object('item',i->>'id','akun',i->>'pendapatan'));
 END LOOP;
 RETURN jsonb_build_object('pelanggan',old.pelanggan_id,'tanggal',old.tanggal::text,'jatuh_tempo',old.jatuh_tempo::text,'termin','',
  'referensi',old.referensi,'harga_termasuk_pajak',false,'pesan','','item',rows,'mode','langsung','gudang',old.gudang_id,'akun_piutang',old.akun_piutang,
  'akun_pendapatan',accounts,'sumber','[]'::jsonb,'alokasi_dp','[]'::jsonb,'alasan_penyesuaian','','tanggal_pajak',old.tanggal::text,'kejadian_pajak','penyerahan');
END $$;
REVOKE ALL ON FUNCTION lajur._isian_lama_tagihan50(uuid,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._jurnal_aktif_tagihan50(t uuid,p_doc jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE j record;lines jsonb;result jsonb:='[]';idx integer:=0;BEGIN
 FOR j IN
  SELECT x.jurnal_id,x.kaki FROM lajur.kaki_jurnal_penjualan47 x
   WHERE(x.perusahaan_id,x.peristiwa_id)=(t,(p_doc->>'peristiwa_id')::uuid)AND x.kaki IN('harga','catat')AND x.asal_jurnal_id IS NULL
  UNION ALL SELECT old.jurnal_id,'catat'::text FROM lajur.faktur_barang_stok old
   WHERE(old.perusahaan_id,old.id)=(t,(p_doc->>'id')::uuid)AND(p_doc->>'peristiwa_id')IS NULL
  ORDER BY kaki,jurnal_id
 LOOP
  idx:=idx+1;
  SELECT lajur._baris_penjualan47(jsonb_agg(jsonb_build_object('akun',akun,'debit',kredit,'kredit',debit)ORDER BY urutan))INTO lines
   FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,j.jurnal_id);
  IF lines IS NULL OR lines='[]'::jsonb THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal tagihan asal tidak lengkap';END IF;
  result:=result||jsonb_build_array(jsonb_build_object('kaki','balik_'||lpad(idx::text,2,'0'),'jurnal_id',j.jurnal_id,'baris',lines));
 END LOOP;
 RETURN result;
END $$;
REVOKE ALL ON FUNCTION lajur._jurnal_aktif_tagihan50(uuid,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- An unchanged physical identity is not a fresh withdrawal. Retain its exact
-- historical HPP and cost provenance even after later stock activity.
CREATE FUNCTION lajur._keuangan_tetap_tagihan50(t uuid,p_doc jsonb,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE prior jsonb:=p_doc->'snapshot';old_raw jsonb;raw jsonb;lama jsonb;old_items jsonb:='[]';i jsonb;r jsonb;c jsonb;m jsonb;item jsonb;
 comm jsonb;items jsonb:='[]';signed jsonb:='[]';lines jsonb;account text;net numeric;vat numeric;cost numeric;total_n numeric:=0;total_v numeric:=0;total_hpp numeric:=0;
BEGIN
 raw:=lajur._isian_tagihan48(p_raw);old_raw:=lajur._isian_lama_tagihan50(t,p_doc);
 FOR i IN SELECT value FROM jsonb_array_elements(p_doc->'item')LOOP
  IF i->'master'IS NULL THEN
   m:=jsonb_build_object('produk',i->>'produk','revisi',i->'produk_revisi','sku',i->>'sku','nama',i->>'nama','jenis','barang','dasar',i->>'dasar',
    'satuan',i->>'satuan','nama_satuan',i->>'nama_satuan','rasio_satuan',i->>'rasio_satuan','rasio_dasar',i->>'rasio_dasar');
  ELSE m:=i->'master';END IF;
  old_items:=old_items||jsonb_build_array(i||jsonb_build_object('master',m,'neto_minor',coalesce(i->'neto_minor',i->'nilai'),
   'ppn_minor',coalesce(i->'ppn_minor','0'::jsonb),'pajak',coalesce(i->'pajak','null'::jsonb)));
 END LOOP;
 lama:=jsonb_build_object('isian',old_raw-ARRAY['mode','gudang','akun_piutang','akun_pendapatan','sumber','alokasi_dp','alasan_penyesuaian','tanggal_pajak','kejadian_pajak']::text[],
  'pelanggan',prior->'pelanggan','item',old_items);
 comm:=lajur._snapshot_penawaran43(t,raw-ARRAY['mode','gudang','akun_piutang','akun_pendapatan','sumber','alokasi_dp','alasan_penyesuaian','tanggal_pajak','kejadian_pajak']::text[],lama);
 FOR r IN SELECT value FROM jsonb_array_elements(raw->'item')LOOP
  SELECT value INTO STRICT i FROM jsonb_array_elements(old_items)WHERE value->>'id'=r->>'id';
  SELECT value INTO STRICT c FROM jsonb_array_elements(comm->'item')WHERE value->>'id'=r->>'id';
  SELECT value->>'akun'INTO STRICT account FROM jsonb_array_elements(raw->'akun_pendapatan')WHERE value->>'item'=r->>'id';
  IF NOT lajur.akun_faktur_jasa(t,account,'pendapatan')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun pendapatan aktif setiap item';END IF;
  net:=(c->>'neto_minor')::numeric;vat:=(c->>'ppn_minor')::numeric;cost:=coalesce((i->>'hpp_minor')::numeric,(i->>'hpp')::numeric);
  IF net<1 OR net+vat+cost>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai neto baris setelah pembulatan minimal satu sen dan dalam batas jurnal';END IF;
  signed:=signed||jsonb_build_array(jsonb_build_object('akun',raw->>'akun_piutang','nilai',net+vat),jsonb_build_object('akun',account,'nilai',-net),
   jsonb_build_object('akun',i->>'akun_hpp','nilai',cost),jsonb_build_object('akun',i->>'akun_persediaan','nilai',-cost));
  IF vat>0 THEN signed:=signed||jsonb_build_array(jsonb_build_object('akun',c->'pajak'->>'akun_katalog','nilai',-vat));END IF;
  item:=i||c||jsonb_build_object('id',r->>'id','urutan',jsonb_array_length(items)+1,'produk',r->>'produk','harga',r->>'harga',
   'diskon_jenis',r->>'diskon_jenis','diskon',r->>'diskon','neto_sumber_minor',0,'penyesuaian_neto_minor',0,'sumber_ppn_minor',0,
   'sumber_penyerahan_id',NULL,'akun_belum_tagih',NULL,'hpp_minor',cost,'akun_pendapatan',account,'neto_minor',net,'ppn_minor',vat,'total_minor',net+vat,
   'gudang_id',raw->>'gudang','tanggal_pajak',raw->>'tanggal_pajak');
  items:=items||jsonb_build_array(item);total_n:=total_n+net;total_v:=total_v+vat;total_hpp:=total_hpp+cost;
 END LOOP;
 IF total_n+total_v+total_hpp>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Gabungan tagihan dan HPP melebihi batas jurnal';END IF;
 lines:=lajur._baris_tagihan48(t,signed);
 RETURN jsonb_build_object('id',p_doc->>'id','perusahaan',t,'isian',raw,'pelanggan',comm->'pelanggan','gudang',prior->'gudang','pesanan_id',NULL,
  'tanggal',raw->>'tanggal','jatuh_tempo',raw->>'jatuh_tempo','item',items,'neto_minor',total_n,'ppn_minor',total_v,'total_minor',total_n+total_v,'total_hpp_minor',total_hpp,
  'metode',prior->'metode','kebijakan',prior->'kebijakan','algoritme','remaining-halfup-lastcarry-v1','gerakan_biaya','[]'::jsonb,
  'expected_jurnal',jsonb_build_object('harga','[]'::jsonb,'catat',lines));
END $$;
REVOKE ALL ON FUNCTION lajur._keuangan_tetap_tagihan50(uuid,jsonb,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_koreksi_tagihan50(t uuid,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb,p_alasan text,p_kecuali uuid DEFAULT NULL,p_event_before bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE base jsonb;raw jsonb;old_raw jsonb;after_doc jsonb;period_rows jsonb;old_item jsonb;new_item jsonb;paid_item jsonb;
 physical jsonb;basis jsonb;inverse jsonb;expected jsonb;leg jsonb;snap jsonb;changed boolean:=false;financial_same boolean:=true;qty_same boolean:=true;source_id uuid;doc_mode text;
BEGIN
 IF p_akar IS NULL OR p_revisi IS NULL OR p_revisi<0 OR p_aksi IS NULL OR p_aksi NOT IN('ubah','hapus')OR p_alasan IS NULL OR btrim(p_alasan)=''OR length(p_alasan)>1000
 OR regexp_replace(p_alasan,E'[\n\r\t]','','g')~'[[:cntrl:]]'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tindakan, versi dan alasan koreksi tagihan';END IF;
 base:=lajur._saldo_piutang49(t,p_akar,NULL,p_kecuali,p_event_before);
 IF(base->>'revisi')::integer<>p_revisi OR base->>'aksi'IN('hapus','balik')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan berubah atau sudah dihapus';END IF;
 old_raw:=lajur._isian_lama_tagihan50(t,base);doc_mode:=base->>'mode';
 -- Any return/refund history is a real downstream fact. Do not suggest erasing
 -- a valid return merely to make a wrong-record edit possible.
 IF EXISTS(SELECT FROM lajur.retur_penjualan47 r JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
  WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,(base->>'sasaran_id')::uuid)AND(p_event_before IS NULL OR e.ordinal<p_event_before))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan memiliki riwayat retur atau kredit pelanggan. Koreksi yang memengaruhi penyelesaian ini memerlukan nota penyesuaian tersendiri; fakta retur tidak boleh dihapus';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO period_rows FROM lajur.periode
  WHERE perusahaan_id=t AND(base->>'tanggal')::date BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(period_rows,'[]'))<>1 OR(period_rows->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal tagihan asal harus berada dalam tepat satu periode terbuka';END IF;
 IF p_aksi='hapus'THEN
  IF(base->>'penerimaan_minor')::numeric<>0 OR(base->>'dp_minor')::numeric<>0 THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan masih memiliki penerimaan atau alokasi DP. Selesaikan pembayaran pada riwayatnya terlebih dahulu; Hapus tagihan tidak mengembalikan uang';END IF;
  raw:=old_raw;changed:=doc_mode='langsung';
  after_doc:=(base->'snapshot')||jsonb_build_object('id',p_akar,'perusahaan',t,'isian',raw,'pelanggan',base->'snapshot'->'pelanggan','pesanan_id',base->'pesanan_id',
   'tanggal',base->>'tanggal','jatuh_tempo',base->>'jatuh_tempo','item','[]'::jsonb,'neto_minor',0,'ppn_minor',0,'total_minor',0,'total_hpp_minor',0,
   'gerakan_biaya','[]'::jsonb,'expected_jurnal',jsonb_build_object('harga','[]'::jsonb,'catat','[]'::jsonb));
 ELSE
  raw:=lajur._isian_tagihan48(p_raw);
  IF raw->>'tanggal'<>base->>'tanggal'OR raw->>'pelanggan'<>base->>'pelanggan_id'OR raw->>'mode'<>doc_mode THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal, pelanggan dan jenis tagihan mengikuti dokumen asal; Duplikat untuk transaksi lain';END IF;
  IF jsonb_array_length(raw->'alokasi_dp')<>0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi tagihan tidak mengulangi alokasi DP lama; gunakan riwayat perhitungan DP secara terpisah';END IF;
  IF raw->>'akun_piutang'<>base->>'akun_piutang'AND((base->>'penerimaan_minor')::numeric<>0 OR(base->>'dp_minor')::numeric<>0)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun kontrol piutang tetap selama ada pembayaran atau DP teralokasi';END IF;
  IF NOT lajur.akun_faktur_jasa(t,raw->>'akun_piutang','piutang')OR EXISTS(SELECT FROM lajur.profil_persediaan WHERE perusahaan_id=t AND akun_persediaan=raw->>'akun_piutang')
  OR EXISTS(SELECT FROM lajur.peristiwa_stok WHERE perusahaan_id=t AND akun_persediaan=raw->>'akun_piutang')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun kontrol piutang aktif yang terpisah dari persediaan';END IF;
  IF doc_mode='langsung'THEN
   IF raw->>'gudang'<>old_raw->>'gudang'OR jsonb_array_length(raw->'item')<>jsonb_array_length(old_raw->'item')THEN qty_same:=false;END IF;
   FOR new_item IN SELECT value FROM jsonb_array_elements(raw->'item')LOOP
    SELECT value INTO old_item FROM jsonb_array_elements(old_raw->'item')WHERE value->>'id'=new_item->>'id';
    IF old_item IS NULL OR(old_item->>'produk',old_item->>'produk_revisi',old_item->>'satuan',old_item->>'jumlah')IS DISTINCT FROM
      (new_item->>'produk',new_item->>'produk_revisi',new_item->>'satuan',new_item->>'jumlah')THEN qty_same:=false;END IF;
   END LOOP;
   changed:=NOT qty_same;
   IF NOT changed THEN after_doc:=lajur._keuangan_tetap_tagihan50(t,base,raw);END IF;
  ELSE
   IF raw->'sumber'IS DISTINCT FROM old_raw->'sumber'OR jsonb_array_length(raw->'item')<>jsonb_array_length(old_raw->'item')THEN financial_same:=false;END IF;
   FOR new_item IN SELECT value FROM jsonb_array_elements(raw->'item')LOOP
    SELECT value INTO old_item FROM jsonb_array_elements(old_raw->'item')WHERE value->>'id'=new_item->>'id';
    IF old_item IS NULL OR(old_item-'deskripsi')IS DISTINCT FROM(new_item-'deskripsi')THEN financial_same:=false;END IF;
   END LOOP;
   IF financial_same THEN
    IF raw->'akun_pendapatan'IS DISTINCT FROM old_raw->'akun_pendapatan'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun pendapatan mengikuti Pengiriman sumber';END IF;
    -- Preserve the actual historical tax snapshot for reference/description
    -- edits, even if its catalogue is now paused. No new tax is calculated.
    after_doc:=(base->'snapshot')||jsonb_build_object('isian',raw,'jatuh_tempo',raw->>'jatuh_tempo',
     'expected_jurnal',jsonb_build_object('harga',coalesce(base->'snapshot'->'expected_jurnal'->'harga','[]'::jsonb),'catat',coalesce(base->'snapshot'->'expected_jurnal'->'catat','[]'::jsonb)));
    IF raw->>'akun_piutang'<>old_raw->>'akun_piutang'THEN
     SELECT lajur._baris_tagihan48(t,jsonb_agg(x.line))INTO snap FROM(
      SELECT jsonb_build_object('akun',raw->>'akun_piutang','nilai',(value->>'total_minor')::numeric)line FROM jsonb_array_elements(base->'item')
      UNION ALL SELECT jsonb_build_object('akun',value->>'akun_belum_tagih','nilai',-(value->>'total_minor')::numeric)FROM jsonb_array_elements(base->'item'))x;
     after_doc:=jsonb_set(after_doc,'{expected_jurnal,catat}',snap);
    END IF;
   END IF;
   IF NOT financial_same THEN
    after_doc:=lajur._snapshot_tagihan48(t,p_akar,0,raw,(base->>'peristiwa_id')::uuid,NULL,NULL,p_event_before,p_akar);
   END IF;
  END IF;
 END IF;
 IF doc_mode='langsung'THEN
  physical:=lajur._fisik_tagihan47(t,p_akar,p_event_before);source_id:=(physical->>'dokumen_id')::uuid;
  IF source_id IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber fisik tagihan tidak lengkap';END IF;
  IF changed THEN
   IF p_event_before IS NULL THEN basis:=lajur._dasar_koreksi_tagihan_fisik47(t,source_id,p_aksi);
   ELSE basis:=physical;END IF;
   IF basis->>'stock_before'IS NULL OR basis->>'cost_before'IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Batas sumber fisik koreksi tidak lengkap';END IF;
   IF p_aksi='ubah'THEN
    after_doc:=lajur._snapshot_tagihan48(t,p_akar,0,raw,(base->>'peristiwa_id')::uuid,(basis->>'cost_before')::bigint,(basis->>'stock_before')::bigint,p_event_before,p_akar);
   END IF;
  END IF;
 END IF;
 IF p_aksi='ubah'THEN
  FOR paid_item IN SELECT value FROM jsonb_array_elements(base->'item')WHERE(value->>'dibayar_minor')::numeric>0 LOOP
   SELECT value INTO new_item FROM jsonb_array_elements(after_doc->'item')WHERE value->>'id'=paid_item->>'id';
   IF new_item IS NULL OR(new_item->>'total_minor')::numeric<(paid_item->>'dibayar_minor')::numeric THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Nilai item tidak boleh di bawah pembayaran yang sudah dialokasikan pada item itu. Pembayaran tidak dipindahkan ke item lain';END IF;
   IF(new_item->>'produk',new_item->>'satuan',(new_item->>'rasio_satuan')::numeric,(new_item->>'rasio_dasar')::numeric,(new_item->>'gudang_id')::uuid)
    IS DISTINCT FROM(paid_item->>'produk',paid_item->>'satuan',(paid_item->>'rasio_satuan')::numeric,(paid_item->>'rasio_dasar')::numeric,
     coalesce(paid_item->>'gudang_id',base->'snapshot'->'gudang'->>'id')::uuid)THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Produk, satuan, makna konversi dan gudang item yang sudah dibayar tidak boleh dialihkan. Pembayaran tetap pada identitas item asal';END IF;
   IF paid_item->>'dibayar_neto_minor'IS NULL OR paid_item->>'dibayar_ppn_minor'IS NULL THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Atribusi neto dan PPN pembayaran item belum lengkap';END IF;
   IF(new_item->>'neto_minor')::numeric<(paid_item->>'dibayar_neto_minor')::numeric
    OR(new_item->>'ppn_minor')::numeric<(paid_item->>'dibayar_ppn_minor')::numeric THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Neto atau PPN item tidak boleh di bawah komponen pembayaran yang telah dialokasikan; nominal gabungan tidak boleh menutupi kekurangan komponen';END IF;
  END LOOP;
 END IF;
 inverse:=lajur._jurnal_aktif_tagihan50(t,base);expected:=after_doc->'expected_jurnal';
 FOR leg IN SELECT value FROM jsonb_array_elements(inverse)LOOP expected:=expected||jsonb_build_object(leg->>'kaki',leg->'baris');END LOOP;
 RETURN after_doc||jsonb_build_object('versi_kontrak',50,'aksi',p_aksi,'basis_revisi',p_revisi,'alasan',btrim(p_alasan),
  'periode',period_rows,'sebelum',base-'snapshot','asal_peristiwa',base->'peristiwa_id','jurnal_asal',inverse,'expected_jurnal',expected,
  'fisik_tindakan',changed,'fisik_sumber',source_id,'physical_source',source_id,'fisik_basis',basis);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_koreksi_tagihan50(uuid,uuid,integer,text,jsonb,text,uuid,bigint)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_koreksi_tagihan47(p_akar uuid,p_revisi integer,p_raw jsonb,p_alasan text)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE t uuid;s jsonb;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();s:=lajur._snapshot_koreksi_tagihan50(t,p_akar,p_revisi,'ubah',p_raw,p_alasan);
 RETURN jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'));END $$;
CREATE FUNCTION lajur.pratinjau_hapus_tagihan47(p_akar uuid,p_revisi integer,p_alasan text)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE t uuid;s jsonb;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();s:=lajur._snapshot_koreksi_tagihan50(t,p_akar,p_revisi,'hapus','{}',p_alasan);
 RETURN jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'));END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_koreksi_tagihan47(uuid,integer,jsonb,text),lajur.pratinjau_hapus_tagihan47(uuid,integer,text)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._simpan_koreksi_tagihan50(p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb,p_alasan text,p_fp text)RETURNS uuid
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;base jsonb;isi jsonb;body jsonb;snap jsonb;known lajur.peristiwa_penjualan47%ROWTYPE;event_id uuid:=gen_random_uuid();keys jsonb;
 labels text[]:=ARRAY['harga','catat'];leg jsonb;olditem jsonb;newitem jsonb;mk bigint;orders uuid[];discard uuid;source_id uuid;
BEGIN
 PERFORM lajur.awal_manufaktur28();SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 PERFORM pg_advisory_xact_lock_shared(7146094,hashtext(t::text));
 IF p_key IS NULL OR p_akar IS NULL OR p_key=p_akar OR p_revisi IS NULL OR p_revisi<0 OR p_aksi IS NULL OR p_aksi NOT IN('ubah','hapus')OR p_alasan IS NULL OR btrim(p_alasan)=''OR length(p_alasan)>1000
 OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, tindakan atau ringkasan koreksi tidak sah';END IF;
 isi:=CASE WHEN p_aksi='ubah'THEN lajur._isian_tagihan48(p_raw)ELSE'{}'::jsonb END;
 body:=jsonb_build_object('akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'isian',isi,'alasan',btrim(p_alasan),'fingerprint',p_fp);
 base:=lajur._dokumen_piutang49(t,p_akar);
 orders:=CASE WHEN(base->>'pesanan_id')IS NULL THEN ARRAY[]::uuid[]ELSE ARRAY[(base->>'pesanan_id')::uuid]END;
 PERFORM lajur._kunci_pesanan47(t,orders);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'tagihan',body,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan koreksi dipakai untuk tindakan atau isian lain';END IF;RETURN known.id;
 END IF;
 FOR leg IN SELECT value FROM jsonb_array_elements(lajur._jurnal_aktif_tagihan50(t,base))LOOP labels:=array_append(labels,leg->>'kaki');END LOOP;
 keys:=lajur._kunci_operasi_penjualan47(t,p_key,labels);PERFORM lajur._kunci_akar_penjualan47(t,ARRAY[p_akar]);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'tagihan',body,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan koreksi sudah dipakai';END IF;RETURN known.id;
 END IF;
 PERFORM lajur._validasi_kunci_penjualan47(t,keys);
 base:=lajur._dokumen_piutang49(t,p_akar);
 IF(base->>'revisi')::integer<>p_revisi THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan berubah; buka versi terbaru';END IF;
 PERFORM lajur.kunci_dokumen_stok26(t,ARRAY[event_id],ARRAY[]::uuid[]);
 -- Lock old and proposed product/warehouse identities in the same order used
 -- by physical writers. Financial-only edits do not take a new stock ordinal.
 FOR mk IN SELECT DISTINCT k FROM(
  SELECT hashtextextended(t::text||(value->>'produk')::uuid::text,5)k FROM jsonb_array_elements(base->'item')
  UNION ALL SELECT hashtextextended(t::text||(value->>'produk')::uuid::text,5)FROM jsonb_array_elements(coalesce(isi->'item','[]'))
  UNION ALL SELECT hashtextextended(t::text||(value->>'gudang_id')::uuid::text,22)FROM jsonb_array_elements(base->'item')WHERE value->>'gudang_id'IS NOT NULL
  UNION ALL SELECT hashtextextended(t::text||nullif(isi->>'gudang','')::uuid::text,22)WHERE isi->>'mode'='langsung')locks ORDER BY k LOOP
  PERFORM pg_advisory_xact_lock(mk);
 END LOOP;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t AND(base->>'tanggal')::date BETWEEN awal AND akhir ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND(kode=base->>'akun_piutang'OR kode=isi->>'akun_piutang'
  OR kode IN(SELECT b.akun FROM lajur.baris_jurnal b JOIN LATERAL jsonb_array_elements(lajur._jurnal_aktif_tagihan50(t,base))j ON b.jurnal_id=(j->>'jurnal_id')::uuid WHERE b.perusahaan_id=t)
  OR kode IN(SELECT value->>'akun'FROM jsonb_array_elements(coalesce(isi->'akun_pendapatan','[]'))))ORDER BY kode FOR SHARE;
 snap:=lajur._snapshot_koreksi_tagihan50(t,p_akar,p_revisi,p_aksi,isi,p_alasan);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran, sumber, stok atau dampak berubah; isian tetap, hitung kembali';END IF;
 discard:=lajur._pastikan_sasaran49(t,p_akar);
 INSERT INTO lajur.peristiwa_penjualan47(perusahaan_id,id,akar_id,jenis,revisi,basis_revisi,asal_id,aksi,tanggal,pengguna_id,prinsipal,prinsipal_oid,permintaan_id,payload,fingerprint,snapshot)
 VALUES(t,event_id,p_akar,'tagihan',p_revisi+1,p_revisi,(base->>'peristiwa_id')::uuid,p_aksi,(base->>'tanggal')::date,a,session_user,role_id,p_key,body,p_fp,snap);
 PERFORM lajur._tulis_detail_tagihan48(t,event_id,snap);
 FOR leg IN SELECT value FROM jsonb_array_elements(snap->'jurnal_asal')LOOP
  IF NOT keys?(leg->>'kaki')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kaki jurnal tagihan berubah; hitung kembali';END IF;
  discard:=lajur._posting_kaki_penjualan47(t,event_id,leg->>'kaki',(base->>'tanggal')::date,leg->'baris',(keys->>(leg->>'kaki'))::uuid,(leg->>'jurnal_id')::uuid);
 END LOOP;
 IF p_aksi='ubah'THEN
  discard:=lajur._posting_kaki_penjualan47(t,event_id,'harga',(base->>'tanggal')::date,snap->'expected_jurnal'->'harga',(keys->>'harga')::uuid);
  discard:=lajur._posting_kaki_penjualan47(t,event_id,'catat',(base->>'tanggal')::date,snap->'expected_jurnal'->'catat',(keys->>'catat')::uuid);
 END IF;
 IF(snap->>'fisik_tindakan')::boolean THEN
  source_id:=(snap->>'fisik_sumber')::uuid;PERFORM lajur._catat_koreksi_tagihan_fisik47(t,event_id,source_id,p_aksi);
 END IF;
 PERFORM lajur._reservasi_penjualan47(t,event_id,keys);
 RETURN event_id;
END $$;
REVOKE ALL ON FUNCTION lajur._simpan_koreksi_tagihan50(uuid,integer,uuid,text,jsonb,text,text)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
CREATE FUNCTION lajur.simpan_koreksi_tagihan47(p_akar uuid,p_revisi integer,p_key uuid,p_raw jsonb,p_alasan text,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN RETURN lajur._simpan_koreksi_tagihan50(p_akar,p_revisi,p_key,'ubah',p_raw,p_alasan,p_fp);END $$;
CREATE FUNCTION lajur.hapus_tagihan47(p_akar uuid,p_revisi integer,p_key uuid,p_alasan text,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN RETURN lajur._simpan_koreksi_tagihan50(p_akar,p_revisi,p_key,'hapus','{}',p_alasan,p_fp);END $$;
REVOKE ALL ON FUNCTION lajur.simpan_koreksi_tagihan47(uuid,integer,uuid,jsonb,text,text),lajur.hapus_tagihan47(uuid,integer,uuid,text,text)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Canonical registry body used by51 when a direct physical version is created.
CREATE FUNCTION lajur._identitas_tagihan_fisik50(t uuid,p_event uuid,p_item uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;i lajur.item_tagihan_barang47%ROWTYPE;BEGIN
 SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id,jenis)=(t,p_event,'tagihan');
 SELECT * INTO STRICT i FROM lajur.item_tagihan_barang47 WHERE(perusahaan_id,peristiwa_id,id)=(t,p_event,p_item);
 RETURN jsonb_build_object('tagihan_peristiwa',p_event,'tagihan_akar',e.akar_id,'item',p_item,'tanggal',e.tanggal,'jumlah',i.jumlah::text,
  'jumlah_dasar',i.jumlah_dasar::text,'hpp',i.hpp_minor,'snapshot',i.snapshot);
END $$;
REVOKE ALL ON FUNCTION lajur._identitas_tagihan_fisik50(uuid,uuid,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Resolve three typed physical sources from relational facts, not client JSON.
-- The optional invoice root provides a bounded legacy31 fallback without a scan
-- or a write during preview. New direct47 identities are installed by51.
CREATE FUNCTION lajur._penyerahan_retur47(t uuid,p_sumber uuid,p_doc uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE r lajur.sumber_penyerahan47%ROWTYPE;old lajur.faktur_barang_stok%ROWTYPE;old_i lajur.item_faktur_barang_stok%ROWTYPE;
 sj lajur.versi_pengiriman46%ROWTYPE;e lajur.peristiwa_penjualan47%ROWTYPE;h lajur.tagihan_barang47%ROWTYPE;i lajur.item_tagihan_barang47%ROWTYPE;
 physical jsonb;result jsonb;root_id uuid;doc_id uuid;item_id uuid;kind text;cost_id uuid;src_snap jsonb;BEGIN
 IF p_sumber IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih sumber fisik retur yang sah';END IF;
 SELECT * INTO r FROM lajur.sumber_penyerahan47 WHERE(perusahaan_id,id)=(t,p_sumber);
 IF NOT FOUND THEN
  IF p_doc IS NULL OR p_sumber<>md5('lajur/penyerahan47/'||t::text||'/'||p_doc::text||'/1')::uuid THEN
   RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Sumber fisik retur tidak tersedia pada perusahaan ini';END IF;
  SELECT * INTO STRICT old FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(t,p_doc);
  r.perusahaan_id:=t;r.id:=p_sumber;r.legacy_faktur31_id:=p_doc;r.legacy_item31_urutan:=1;
 END IF;
 IF r.legacy_faktur31_id IS NOT NULL THEN
  SELECT * INTO STRICT old FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(t,r.legacy_faktur31_id);
  SELECT * INTO STRICT old_i FROM lajur.item_faktur_barang_stok WHERE(perusahaan_id,dokumen_id,urutan)=(t,old.id,r.legacy_item31_urutan);
  doc_id:=old.id;root_id:=old.id;item_id:=lajur._item_lama_penjualan47(t,old.id,old_i.urutan);kind:='penjualan';
  src_snap:=jsonb_build_object('legacy_faktur31',old.id,'urutan',old_i.urutan,'snapshot',old_i.snapshot);
  result:=old_i.snapshot||jsonb_build_object('id',r.id,'produk',old_i.produk_id,'gudang',old.gudang_id,'satuan',old_i.satuan,
   'rasio_satuan',old_i.rasio_satuan::text,'rasio_dasar',old_i.rasio_dasar::text,'jumlah',old_i.jumlah::text,'jumlah_dasar',old_i.jumlah_dasar::text,
   'hpp_minor',old_i.hpp,'tanggal',old.tanggal,'pelanggan_id',old.pelanggan_id,'sumber_item_id',item_id,'akun_pendapatan',old_i.akun_pendapatan,
   'akun_persediaan',old_i.akun_persediaan,'akun_hpp',old_i.akun_hpp,'sumber',old_i.snapshot->'sumber','pajak',NULL,
   'legacy_faktur31_id',old.id,'legacy_item31_urutan',old_i.urutan,'registry_snapshot',src_snap);
 ELSIF r.legacy_pengiriman46_id IS NOT NULL THEN
  SELECT * INTO STRICT sj FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(t,r.legacy_pengiriman46_id);
  IF sj.aksi='hapus'OR EXISTS(SELECT FROM lajur.versi_pengiriman46 n WHERE(n.perusahaan_id,n.akar_id)=(t,sj.akar_id)AND n.revisi>sj.revisi)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber Pengiriman sudah dibalik atau diganti';END IF;
  doc_id:=sj.id;kind:='pengiriman';item_id:=sj.item_id;src_snap:=lajur._identitas_pengiriman48(t,sj.id);
  result:=sj.snapshot->'item'||jsonb_build_object('id',r.id,'produk',sj.produk_id,'gudang',sj.gudang_id,'satuan',sj.satuan,
   'rasio_satuan',sj.rasio_satuan::text,'rasio_dasar',sj.rasio_dasar::text,'jumlah',sj.jumlah::text,'jumlah_dasar',sj.jumlah_dasar::text,
   'hpp_minor',sj.hpp,'tanggal',sj.tanggal,'pelanggan_id',sj.snapshot->'pesanan'->'pelanggan'->>'id','pesanan_id',sj.pesanan_id,'sumber_item_id',sj.item_id,
   'akun_pendapatan',sj.akun_pendapatan,'akun_persediaan',sj.akun_persediaan,'akun_hpp',sj.akun_hpp,'akun_belum_tagih',sj.akun_belum_tagih,
   'sumber',sj.snapshot->'item'->'sumber','pajak',sj.snapshot->'pajak47'->'pajak','pengiriman46_versi_id',sj.id,'registry_snapshot',src_snap);
 ELSIF r.tagihan_peristiwa_id IS NOT NULL THEN
  SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id,jenis)=(t,r.tagihan_peristiwa_id,'tagihan');
  SELECT * INTO STRICT h FROM lajur.tagihan_barang47 WHERE(perusahaan_id,peristiwa_id)=(t,e.id);
  SELECT * INTO STRICT i FROM lajur.item_tagihan_barang47 WHERE(perusahaan_id,peristiwa_id,id)=(t,e.id,r.tagihan_item_id);
  IF h.mode<>'langsung'OR e.aksi IN('hapus','balik')THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber retur bukan pengeluaran fisik tagihan mandiri';END IF;
  doc_id:=e.id;root_id:=e.akar_id;item_id:=i.id;kind:='tagihan47';src_snap:=lajur._identitas_tagihan_fisik50(t,e.id,i.id);
  result:=i.snapshot||jsonb_build_object('id',r.id,'produk',i.produk_id,'gudang',i.gudang_id,'satuan',i.satuan,
   'rasio_satuan',i.rasio_satuan::text,'rasio_dasar',i.rasio_dasar::text,'jumlah',i.jumlah::text,'jumlah_dasar',i.jumlah_dasar::text,
   'hpp_minor',i.hpp_minor,'tanggal',e.tanggal,'pelanggan_id',h.pelanggan_id,'sumber_item_id',i.id,'akun_pendapatan',i.akun_pendapatan,
   'akun_persediaan',i.akun_persediaan,'akun_hpp',i.akun_hpp,'sumber',coalesce(i.snapshot->'sumber_biaya',i.snapshot->'sumber'),
   'pajak',i.snapshot->'pajak','tagihan_sumber_peristiwa_id',e.id,'tagihan_sumber_item_id',i.id,'registry_snapshot',src_snap);
 ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jenis sumber fisik retur tidak lengkap';END IF;
 IF root_id IS NOT NULL THEN
  physical:=lajur._fisik_tagihan47(t,root_id);
  IF(physical->>'dokumen_id')::uuid IS DISTINCT FROM doc_id THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber pengeluaran fisik sudah dibalik atau diganti';END IF;
 END IF;
 cost_id:=lajur._id_biaya29(doc_id,'masuk');
 IF NOT EXISTS(SELECT FROM lajur.dokumen_biaya_stok d WHERE(d.perusahaan_id,d.id,d.dokumen_id,d.modul,d.leg)=(t,cost_id,doc_id,kind,'masuk'))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='HPP sumber belum mempunyai jejak biaya yang dapat dipulihkan; retur histori tersebut ditahan';END IF;
 RETURN result||jsonb_build_object('dokumen_fisik_id',doc_id,'dokumen_biaya_asal_id',cost_id,'jenis_sumber',kind,'tagihan_akar_id',root_id);
END $$;
REVOKE ALL ON FUNCTION lajur._penyerahan_retur47(uuid,uuid,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._isian_retur50(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE r jsonb;rows jsonb:='[]';k text;d date;taxday date;q numeric;s uuid;g uuid;seen uuid[]:='{}';BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['tanggal','alasan','akun_kredit','item','referensi_pajak','tanggal_pajak','dokumen_pajak_sah'])
 OR p-ARRAY['tanggal','alasan','akun_kredit','item','referensi_pajak','tanggal_pajak','dokumen_pajak_sah']::text[]<>'{}'OR octet_length(p::text)>65536
 OR jsonb_typeof(p->'dokumen_pajak_sah')IS DISTINCT FROM'boolean'OR jsonb_typeof(p->'item')IS DISTINCT FROM'array'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa kelengkapan isian retur';END IF;
 IF jsonb_array_length(p->'item')NOT BETWEEN 1 AND 40 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Retur memuat1 sampai40 sumber fisik';END IF;
 FOREACH k IN ARRAY ARRAY['tanggal','alasan','akun_kredit','referensi_pajak','tanggal_pajak']LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom retur harus berupa teks sah';END IF;
 END LOOP;
 IF p->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR(p->>'tanggal_pajak'<>''AND p->>'tanggal_pajak'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$')
 OR btrim(p->>'alasan')=''OR length(p->>'alasan')>1000 OR length(btrim(p->>'akun_kredit'))>24 OR length(p->>'referensi_pajak')>160
 OR regexp_replace(p->>'alasan',E'[\n\r\t]','','g')~'[[:cntrl:]]'OR(p->>'akun_kredit')~'[[:cntrl:]]'OR(p->>'referensi_pajak')~'[[:cntrl:]]'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tanggal, alasan dan referensi retur';END IF;
 d:=(p->>'tanggal')::date;taxday:=nullif(p->>'tanggal_pajak','')::date;
 IF d NOT BETWEEN DATE'0001-01-01'AND DATE'9999-12-31'OR(taxday IS NOT NULL AND taxday NOT BETWEEN DATE'0001-01-01'AND DATE'9999-12-31')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal retur di luar batas';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(p->'item')LOOP
  IF jsonb_typeof(r)IS DISTINCT FROM'object'OR NOT(r?&ARRAY['sumber','jumlah','gudang','kondisi'])OR r-ARRAY['sumber','jumlah','gudang','kondisi']::text[]<>'{}'
  OR EXISTS(SELECT FROM jsonb_each(r)e WHERE jsonb_typeof(e.value)<>'string')OR r->>'jumlah'!~'^[0-9]{1,16}([.][0-9]{1,6})?$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa sumber, jumlah dan gudang retur';END IF;
  IF r->>'kondisi'<>'layak_jual'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Retur barang rusak ditahan sampai penilaian pemulihan dan stok karantina tersedia';END IF;
  s:=(r->>'sumber')::uuid;g:=(r->>'gudang')::uuid;q:=(r->>'jumlah')::numeric;
  IF q<=0 OR q>1000000000 OR s=ANY(seen)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah retur harus positif dan setiap sumber hanya dipakai sekali';END IF;
  seen:=array_append(seen,s);rows:=rows||jsonb_build_array(jsonb_build_object('sumber',s,'jumlah',trim_scale(q)::text,'gudang',g,'kondisi','layak_jual'));
 END LOOP;
 RETURN p||jsonb_build_object('tanggal',d::text,'tanggal_pajak',coalesce(taxday::text,''),'alasan',btrim(replace(replace(p->>'alasan',E'\r\n',E'\n'),E'\r',E'\n'),E' \n\t'),
  'akun_kredit',btrim(p->>'akun_kredit'),'referensi_pajak',btrim(p->>'referensi_pajak'),'item',rows);
END $$;
REVOKE ALL ON FUNCTION lajur._isian_retur50(jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._jumlah_retur_sumber50(t uuid,p_sumber uuid,p_target uuid DEFAULT NULL,p_item uuid DEFAULT NULL,p_event_before bigint DEFAULT NULL,p_kecuali uuid DEFAULT NULL,p_abaikan_akar uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('jumlah',coalesce(sum(i.jumlah),0)::text,'jumlah_dasar',coalesce(sum(i.jumlah_dasar),0)::text,
  'hpp_minor',coalesce(sum(i.hpp_minor::numeric),0),'neto_minor',coalesce(sum(i.neto_minor::numeric),0),'ppn_minor',coalesce(sum(i.ppn_minor::numeric),0))
 FROM lajur.item_retur_penjualan47 i JOIN lajur.retur_penjualan47 r ON(r.perusahaan_id,r.peristiwa_id)=(i.perusahaan_id,i.peristiwa_id)
 JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
 WHERE(i.perusahaan_id,i.sumber_penyerahan_id)=(t,p_sumber)AND(p_target IS NULL OR r.sasaran_piutang_id=p_target)
 AND(p_item IS NULL OR coalesce(i.tagihan_item_id,lajur._item_lama_penjualan47(t,i.legacy_faktur31_id,i.legacy_item31_urutan))=p_item)
 AND e.id IS DISTINCT FROM p_kecuali AND e.aksi NOT IN('hapus','balik')AND(p_event_before IS NULL OR e.ordinal<p_event_before)
 AND(p_abaikan_akar IS NULL OR e.akar_id<>p_abaikan_akar)
 AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi
  AND n.id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR n.ordinal<p_event_before))
$$;
REVOKE ALL ON FUNCTION lajur._jumlah_retur_sumber50(uuid,uuid,uuid,uuid,bigint,uuid,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Backdating before an existing settlement would require reclassifying that
-- later event. Until that timeline engine exists, reject rather than move cash
-- or a credit from another item implicitly.
CREATE FUNCTION lajur._jaga_urutan_retur50(t uuid,p_target uuid,p_hari date,p_event_before bigint DEFAULT NULL,p_abaikan_akar uuid DEFAULT NULL,p_setelah_ordinal bigint DEFAULT NULL)RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
BEGIN
 IF EXISTS(WITH relevant AS(
  SELECT e.* FROM lajur.penerimaan_penjualan47 r JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,p_target)
  UNION ALL SELECT e.* FROM lajur.alokasi_dp_penjualan47 r JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,p_target)
  UNION ALL SELECT e.* FROM lajur.retur_penjualan47 r JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)WHERE(r.perusahaan_id,r.sasaran_piutang_id)=(t,p_target)
  UNION ALL SELECT e.* FROM lajur.refund_penjualan47 r JOIN lajur.retur_penjualan47 origin ON(origin.perusahaan_id,origin.peristiwa_id)=(r.perusahaan_id,r.retur_peristiwa_id)
   JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)WHERE(r.perusahaan_id,origin.sasaran_piutang_id)=(t,p_target))
  SELECT FROM relevant e WHERE e.aksi NOT IN('hapus','balik')AND(p_event_before IS NULL OR e.ordinal<p_event_before)
  AND(p_abaikan_akar IS NULL OR e.akar_id<>p_abaikan_akar)AND(e.tanggal>p_hari OR(p_setelah_ordinal IS NOT NULL AND e.ordinal>p_setelah_ordinal))
  AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi AND(p_event_before IS NULL OR n.ordinal<p_event_before)))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada penyelesaian atau retur lanjutan pada tagihan ini. Perubahan tanggal/retur yang mengubah urutannya memerlukan penyesuaian tertaut; pembayaran dan kredit pelanggan tidak dipindahkan diam-diam';
 END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_urutan_retur50(uuid,uuid,date,bigint,uuid,bigint)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_retur50(t uuid,p_doc uuid,p_akar uuid,p_raw jsonb,p_event_before bigint DEFAULT NULL,p_kecuali uuid DEFAULT NULL,p_stock_before bigint DEFAULT NULL,p_abaikan_akar uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE raw jsonb;base jsonb;source jsonb;used jsonb;invoiced jsonb;item jsonb;r jsonb;tax jsonb;meta jsonb;stock jsonb;periods jsonb;policy lajur.kebijakan_biaya_stok%ROWTYPE;
 rows jsonb:='[]';signed jsonb:='[]';moves jsonb:='[]';q numeric;qb numeric;remain_q numeric;remain_cost numeric;remain_inv numeric;remain_n numeric;remain_v numeric;
 net numeric;vat numeric;cost numeric;total_n numeric:=0;total_v numeric:=0;total_cost numeric:=0;less_ar numeric:=0;credit numeric:=0;less_ar_item numeric;credit_item numeric;own_total numeric;outstanding_item numeric;dpp numeric;has_tax boolean:=false;
BEGIN
 IF p_doc IS NULL OR p_akar IS NULL OR p_doc=p_akar THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas retur tidak sah';END IF;
 IF EXISTS(SELECT FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id)=(t,p_akar))AND p_kecuali IS NULL AND p_abaikan_akar IS DISTINCT FROM p_akar THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas retur sudah dipakai';END IF;
 raw:=lajur._isian_retur50(p_raw);base:=lajur._saldo_piutang49(t,p_doc,(raw->>'tanggal')::date,p_kecuali,p_event_before);
 PERFORM lajur._jaga_urutan_retur50(t,(base->>'sasaran_id')::uuid,(raw->>'tanggal')::date,p_event_before,p_abaikan_akar);
 IF base->>'aksi'IN('hapus','balik')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan yang dihapus tidak menerima retur';END IF;
 IF(raw->>'tanggal')::date<(base->>'tanggal')::date THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Retur dari tagihan ini tidak boleh mendahului tanggal tagihan; retur sebelum penagihan memakai alur sumber penyerahan tersendiri';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods FROM lajur.periode
  WHERE perusahaan_id=t AND(raw->>'tanggal')::date BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal retur harus berada dalam tepat satu periode terbuka';END IF;
 SELECT * INTO policy FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dasar biaya persediaan perusahaan belum siap';END IF;
 PERFORM lajur._batas_biaya29(t,(raw->>'tanggal')::date,NULL,'retur47');
 FOR r IN SELECT value FROM jsonb_array_elements(raw->'item')LOOP
  source:=lajur._penyerahan_retur47(t,(r->>'sumber')::uuid,p_doc);
  IF EXISTS(SELECT FROM lajur.item_retur_penjualan47 i JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(i.perusahaan_id,i.peristiwa_id)
   WHERE(i.perusahaan_id,i.sumber_penyerahan_id)=(t,(r->>'sumber')::uuid)AND e.tanggal>(raw->>'tanggal')::date AND e.aksi NOT IN('hapus','balik')
   AND e.id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR e.ordinal<p_event_before)AND(p_abaikan_akar IS NULL OR e.akar_id<>p_abaikan_akar)
   AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi
    AND n.id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR n.ordinal<p_event_before)))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber fisik sudah memiliki retur bertanggal sesudahnya; urutan pembagian HPP tidak diubah diam-diam';END IF;
  IF(source->>'pelanggan_id')::uuid IS DISTINCT FROM(base->>'pelanggan_id')::uuid OR(raw->>'tanggal')::date<(source->>'tanggal')::date THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pelanggan atau tanggal tidak sesuai penyerahan asal';END IF;
  SELECT value INTO item FROM jsonb_array_elements(base->'item')WHERE value->>'sumber_penyerahan_id'=r->>'sumber'
   OR(base->>'mode'='langsung'AND(source->>'tagihan_akar_id')::uuid=p_doc AND value->>'id'=source->>'sumber_item_id');
  IF item IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber fisik bukan item tagihan yang dipilih';END IF;
  IF source->>'satuan'IS DISTINCT FROM item->>'satuan'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Satuan retur tidak sama dengan sumber tagihan';END IF;
  q:=(r->>'jumlah')::numeric;qb:=lajur.konversi_jumlah_stok26(q,(source->>'rasio_satuan')::numeric,(source->>'rasio_dasar')::numeric);
  used:=lajur._jumlah_retur_sumber50(t,(r->>'sumber')::uuid,NULL,NULL,p_event_before,p_kecuali,p_abaikan_akar);
  invoiced:=lajur._jumlah_retur_sumber50(t,(r->>'sumber')::uuid,(base->>'sasaran_id')::uuid,(item->>'id')::uuid,p_event_before,p_kecuali,p_abaikan_akar);
  remain_q:=(source->>'jumlah_dasar')::numeric-(used->>'jumlah_dasar')::numeric;remain_cost:=(source->>'hpp_minor')::numeric-(used->>'hpp_minor')::numeric;
  remain_inv:=(item->>'jumlah')::numeric-(invoiced->>'jumlah')::numeric;remain_n:=(item->>'neto_minor')::numeric-(invoiced->>'neto_minor')::numeric;
  remain_v:=(item->>'ppn_minor')::numeric-(invoiced->>'ppn_minor')::numeric;
  IF remain_q<=0 OR remain_cost<0 OR qb>remain_q OR remain_inv<=0 OR q>remain_inv OR remain_n<0 OR remain_v<0 THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah atau nilai retur melebihi sisa sumber fisik atau tagihan';END IF;
  cost:=lajur._alokasi_biaya29(remain_q,remain_cost,qb);net:=lajur._alokasi_biaya29(remain_inv,remain_n,q);vat:=lajur._alokasi_biaya29(remain_inv,remain_v,q);
  -- Credit belongs to this returned item. An unpaid neighbouring item cannot
  -- absorb the excess of an already-paid item without an explicit allocation.
  IF item->>'sisa_minor'IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo piutang per item retur belum lengkap';END IF;
  own_total:=0;
  IF p_abaikan_akar IS NOT NULL THEN
   SELECT coalesce(sum(i.total_minor::numeric),0)INTO own_total FROM lajur.item_retur_penjualan47 i
    JOIN lajur.retur_penjualan47 rr ON(rr.perusahaan_id,rr.peristiwa_id)=(i.perusahaan_id,i.peristiwa_id)
    JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(i.perusahaan_id,i.peristiwa_id)
    WHERE(e.perusahaan_id,e.akar_id)=(t,p_abaikan_akar)AND rr.sasaran_piutang_id=(base->>'sasaran_id')::uuid
    AND coalesce(i.tagihan_item_id,lajur._item_lama_penjualan47(t,i.legacy_faktur31_id,i.legacy_item31_urutan))=(item->>'id')::uuid
    AND e.id IS DISTINCT FROM p_kecuali AND e.aksi NOT IN('hapus','balik')AND(p_event_before IS NULL OR e.ordinal<p_event_before)
    AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi
     AND n.id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR n.ordinal<p_event_before));
  END IF;
  IF item->>'retur_minor'IS NULL OR item->>'dibayar_minor'IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rincian pembayaran dan retur per item belum lengkap';END IF;
  outstanding_item:=greatest((item->>'total_minor')::numeric-(item->>'dibayar_minor')::numeric-(item->>'retur_minor')::numeric+own_total,0);
  less_ar_item:=least(net+vat,outstanding_item);credit_item:=net+vat-less_ar_item;
  less_ar:=less_ar+less_ar_item;credit:=credit+credit_item;
  PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,(r->>'gudang')::uuid)AND aktif;
  IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih gudang tujuan aktif perusahaan ini';END IF;
  meta:=lajur.snapshot_barang_stok26(t,(source->>'produk')::uuid,source->>'satuan');
  IF meta->>'akun_persediaan'IS DISTINCT FROM source->>'akun_persediaan'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun persediaan sumber dan tujuan perlu direkonsiliasi sebelum retur';END IF;
  stock:=lajur._saldo_transfer25(t,(r->>'gudang')::uuid,(source->>'produk')::uuid,NULL,p_stock_before);
  IF(stock->>'terakhir')::date>(raw->>'tanggal')::date THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal retur mendahului aktivitas stok tujuan terakhir';END IF;
  tax:=item->'pajak';
  IF vat>0 AND(tax IS NULL OR tax='null'::jsonb)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot pajak sumber retur tidak lengkap';END IF;
  IF tax IS NOT NULL AND tax<>'null'::jsonb THEN
   IF jsonb_typeof(tax)IS DISTINCT FROM'object'OR NOT(tax?&ARRAY['versi_id','pajak_id','perlakuan','metode','pembilang','penyebut','akun_katalog'])
   OR tax->>'perlakuan'IS NULL OR tax->>'perlakuan'NOT IN('terutang','nol')OR tax->>'metode'IS NULL OR tax->>'metode'NOT IN('umum','nilai_lain')
   OR tax->>'pembilang'IS NULL OR tax->>'penyebut'IS NULL OR(tax->>'pembilang')::numeric<=0 OR(tax->>'penyebut')::numeric<=0 THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot pajak sumber retur belum didukung atau tidak lengkap';END IF;
   has_tax:=true;
   IF raw->>'referensi_pajak'=''OR raw->'dokumen_pajak_sah'<>'true'::jsonb OR raw->>'tanggal_pajak'<>raw->>'tanggal'THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengurangan PPN belum dapat dicatat: dokumen retur pajak eksternal belum dikonfirmasi lengkap.';END IF;
   dpp:=round(net*(tax->>'pembilang')::numeric/(tax->>'penyebut')::numeric);
   tax:=tax||jsonb_build_object('dpp_minor_pembilang',net*(tax->>'pembilang')::numeric,'tanggal_pajak',raw->>'tanggal_pajak','referensi_retur',raw->>'referensi_pajak');
  ELSE dpp:=net;END IF;
  total_n:=total_n+net;total_v:=total_v+vat;total_cost:=total_cost+cost;
  signed:=signed||jsonb_build_array(jsonb_build_object('akun',coalesce(item->>'akun_pendapatan',item->>'pendapatan'),'nilai',net),
   jsonb_build_object('akun',source->>'akun_persediaan','nilai',cost),jsonb_build_object('akun',source->>'akun_hpp','nilai',-cost));
  IF vat>0 THEN signed:=signed||jsonb_build_array(jsonb_build_object('akun',tax->>'akun_katalog','nilai',vat));END IF;
  moves:=moves||jsonb_build_array(jsonb_build_object('aksi','terima','gudang',r->>'gudang','produk',source->>'produk','jumlah',qb::text,'nilai',cost));
  rows:=rows||jsonb_build_array(jsonb_build_object('id',(item->>'id')::uuid,'urutan',jsonb_array_length(rows)+1,'sumber_penyerahan_id',r->>'sumber',
   'produk',source->>'produk','gudang_id',r->>'gudang','satuan',source->>'satuan','rasio_satuan',source->>'rasio_satuan','rasio_dasar',source->>'rasio_dasar',
   'jumlah',q::text,'jumlah_dasar',qb::text,'neto_minor',net,'dpp_minor',dpp,'ppn_minor',vat,'total_minor',net+vat,
   'kurang_piutang_minor',less_ar_item,'kredit_pelanggan_minor',credit_item,'hpp_minor',cost,
   'dokumen_biaya_asal_id',source->>'dokumen_biaya_asal_id','source',source,'sumber_fisik_jumlah_sebelum',remain_q::text,'sumber_fisik_hpp_sebelum',remain_cost,
   'sumber_fisik_jumlah_sesudah',(remain_q-qb)::text,'sumber_fisik_hpp_sesudah',remain_cost-cost,'tagihan_jumlah_sebelum',remain_inv::text,'tagihan_neto_sebelum',remain_n,'tagihan_ppn_sebelum',remain_v,
   'tagihan_peristiwa_id',base->'peristiwa_id','tagihan_item_id',CASE WHEN base->>'peristiwa_id'IS NOT NULL THEN item->>'id'END,
   'legacy_faktur31_id',CASE WHEN base->>'peristiwa_id'IS NULL THEN p_doc END,'legacy_item31_urutan',CASE WHEN base->>'peristiwa_id'IS NULL THEN(item->>'urutan')::integer END,
   'kondisi','layak_jual','akun_pendapatan',coalesce(item->>'akun_pendapatan',item->>'pendapatan'),'akun_persediaan',source->>'akun_persediaan','akun_hpp',source->>'akun_hpp',
   'pajak',tax,'sumber_biaya_asal',source->'sumber','metode',policy.metode,'kebijakan',policy.id,'umur_fifo_retur','tanggal_retur_baru','stok_tujuan_sebelum',stock));
 END LOOP;
 IF NOT has_tax AND(raw->>'referensi_pajak'<>''OR raw->>'tanggal_pajak'<>''OR raw->'dokumen_pajak_sah'<>'false'::jsonb)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Retur tanpa PPN tidak memakai pernyataan dokumen pajak';END IF;
 IF less_ar+credit<>total_n+total_v THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rekonsiliasi kredit retur per item tidak seimbang';END IF;
 IF credit>0 THEN
  IF raw->>'akun_kredit'=''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun kewajiban kredit pelanggan untuk nilai retur melebihi sisa piutang';END IF;
  PERFORM lajur._rekening_pembayaran27(t,raw->>'akun_kredit','utang');
  IF EXISTS(SELECT FROM lajur.versi_pajak v JOIN lajur.pajak p ON(p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)
   WHERE v.perusahaan_id=t AND p.arah='jual'AND v.akun=raw->>'akun_kredit')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun kredit pelanggan harus terpisah dari kewajiban PPN';END IF;
 END IF;
 IF total_n+total_v+total_cost>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Gabungan nilai retur dan HPP melebihi batas jurnal';END IF;
 signed:=signed||jsonb_build_array(jsonb_build_object('akun',base->>'akun_piutang','nilai',-less_ar));
 IF credit>0 THEN signed:=signed||jsonb_build_array(jsonb_build_object('akun',raw->>'akun_kredit','nilai',-credit));END IF;
 RETURN jsonb_build_object('versi_kontrak',50,'aksi','buat','id',p_akar,'isian',raw,'tagihan',base-'snapshot','tanggal',raw->>'tanggal','periode',periods,
  'pelanggan_id',base->>'pelanggan_id','sasaran_piutang_id',base->>'sasaran_id','item',rows,'neto_minor',total_n,'ppn_minor',total_v,'total_minor',total_n+total_v,'total_hpp_minor',total_cost,
  'kurang_piutang_minor',less_ar,'kredit_pelanggan_minor',credit,'akun_piutang',base->>'akun_piutang','akun_kredit_pelanggan',CASE WHEN credit>0 THEN raw->>'akun_kredit'END,
  'gerakan_biaya',moves,'metode',policy.metode,'kebijakan',policy.id,'algoritme','remaining-halfup-lastcarry-v1','berpajak',has_tax,
  'pernyataan_operator_pajak',CASE WHEN has_tax THEN jsonb_build_object('aksi','retur','referensi',raw->>'referensi_pajak','tanggal',raw->>'tanggal_pajak','dikonfirmasi',raw->'dokumen_pajak_sah','status','pernyataan_operator_bukan_verifikasi_DJP')END,
  'expected_jurnal',jsonb_build_object('catat',lajur._baris_tagihan48(t,signed)));
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_retur50(uuid,uuid,uuid,jsonb,bigint,uuid,bigint,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_retur47(p_tagihan uuid,p_akar uuid,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;s jsonb;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();s:=lajur._snapshot_retur50(t,p_tagihan,p_akar,p_raw);
 RETURN jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'));
END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_retur47(uuid,uuid,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Typed detail is shared by create/correction/tombstone; eligibility, journal
-- and cost decisions stay in the reviewed snapshot/writer orchestration.
CREATE FUNCTION lajur._tulis_detail_retur50(t uuid,event_id uuid,snap jsonb)RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE raw jsonb:=snap->'isian';r jsonb;src jsonb;BEGIN
 INSERT INTO lajur.retur_penjualan47(perusahaan_id,peristiwa_id,pelanggan_id,sasaran_piutang_id,akun_piutang,akun_kredit_pelanggan,
  neto_minor,ppn_minor,total_minor,hpp_minor,kurang_piutang_minor,kredit_pelanggan_minor,referensi)
 VALUES(t,event_id,(snap->>'pelanggan_id')::uuid,(snap->>'sasaran_piutang_id')::uuid,snap->>'akun_piutang',snap->>'akun_kredit_pelanggan',
  (snap->>'neto_minor')::bigint,(snap->>'ppn_minor')::bigint,(snap->>'total_minor')::bigint,(snap->>'total_hpp_minor')::bigint,
  (snap->>'kurang_piutang_minor')::bigint,(snap->>'kredit_pelanggan_minor')::bigint,left(raw->>'alasan',240));
 FOR r IN SELECT value FROM jsonb_array_elements(snap->'item')LOOP
  src:=r->'source';
  IF src->>'legacy_faktur31_id'IS NOT NULL THEN
   INSERT INTO lajur.sumber_penyerahan47(perusahaan_id,id,produk_id,gudang_id,legacy_faktur31_id,legacy_item31_urutan,snapshot)
   VALUES(t,(src->>'id')::uuid,(src->>'produk')::uuid,(src->>'gudang')::uuid,(src->>'legacy_faktur31_id')::uuid,(src->>'legacy_item31_urutan')::smallint,src->'registry_snapshot')
   ON CONFLICT(perusahaan_id,legacy_faktur31_id,legacy_item31_urutan)DO NOTHING;
  END IF;
  INSERT INTO lajur.item_retur_penjualan47(perusahaan_id,peristiwa_id,id,urutan,sumber_penyerahan_id,gudang_tujuan_id,produk_id,satuan,jumlah,rasio_satuan,rasio_dasar,jumlah_dasar,
   neto_minor,dpp_minor,ppn_minor,total_minor,kurang_piutang_minor,kredit_pelanggan_minor,hpp_minor,dokumen_biaya_asal_id,tagihan_peristiwa_id,tagihan_item_id,legacy_faktur31_id,legacy_item31_urutan,kondisi,
   akun_pendapatan,akun_persediaan,akun_hpp,akun_ppn,pajak_id,versi_pajak_id,snapshot)
  VALUES(t,event_id,(r->>'id')::uuid,(r->>'urutan')::integer,(r->>'sumber_penyerahan_id')::uuid,(r->>'gudang_id')::uuid,(r->>'produk')::uuid,r->>'satuan',
   (r->>'jumlah')::numeric,(r->>'rasio_satuan')::numeric,(r->>'rasio_dasar')::numeric,(r->>'jumlah_dasar')::numeric,(r->>'neto_minor')::bigint,(r->>'dpp_minor')::bigint,
   (r->>'ppn_minor')::bigint,(r->>'total_minor')::bigint,(r->>'kurang_piutang_minor')::bigint,(r->>'kredit_pelanggan_minor')::bigint,
   (r->>'hpp_minor')::bigint,(r->>'dokumen_biaya_asal_id')::uuid,(r->>'tagihan_peristiwa_id')::uuid,
   (r->>'tagihan_item_id')::uuid,(r->>'legacy_faktur31_id')::uuid,(r->>'legacy_item31_urutan')::smallint,'layak_jual',r->>'akun_pendapatan',r->>'akun_persediaan',r->>'akun_hpp',
   r->'pajak'->>'akun_katalog',(r->'pajak'->>'pajak_id')::uuid,(r->'pajak'->>'versi_id')::uuid,r);
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur._tulis_detail_retur50(uuid,uuid,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.simpan_retur47(p_tagihan uuid,p_akar uuid,p_key uuid,p_raw jsonb,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;raw jsonb;body jsonb;base jsonb;snap jsonb;known lajur.peristiwa_penjualan47%ROWTYPE;
 event_id uuid:=gen_random_uuid();keys jsonb;orders uuid[];mk bigint;r jsonb;src jsonb;num record;discard uuid;BEGIN
 PERFORM lajur.awal_manufaktur28();SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 PERFORM pg_advisory_xact_lock_shared(7146094,hashtext(t::text));
 IF p_key IS NULL OR p_tagihan IS NULL OR p_akar IS NULL OR p_akar=p_tagihan OR p_key IN(p_akar,p_tagihan)OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau ringkasan retur tidak sah';END IF;
 raw:=lajur._isian_retur50(p_raw);body:=jsonb_build_object('tagihan',p_tagihan,'akar',p_akar,'aksi','buat','isian',raw,'fingerprint',p_fp);
 base:=lajur._dokumen_piutang49(t,p_tagihan);
 orders:=CASE WHEN base->>'pesanan_id'IS NULL THEN ARRAY[]::uuid[]ELSE ARRAY[(base->>'pesanan_id')::uuid]END;
 PERFORM lajur._kunci_pesanan47(t,orders);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'retur',body,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan retur dipakai untuk tindakan atau isian lain';END IF;RETURN known.id;
 END IF;
 keys:=lajur._kunci_operasi_penjualan47(t,p_key,ARRAY['catat']);PERFORM lajur._kunci_akar_penjualan47(t,ARRAY[p_tagihan,p_akar]);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'retur',body,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan retur sudah dipakai';END IF;RETURN known.id;
 END IF;
 PERFORM lajur._validasi_kunci_penjualan47(t,keys);PERFORM lajur.kunci_dokumen_stok26(t,ARRAY[event_id],ARRAY[]::uuid[]);
 FOR mk IN SELECT DISTINCT k FROM(
  SELECT hashtextextended(t::text||(lajur._penyerahan_retur47(t,(value->>'sumber')::uuid,p_tagihan)->>'produk'),5)k FROM jsonb_array_elements(raw->'item')
  UNION ALL SELECT hashtextextended(t::text||(value->>'gudang')::uuid::text,22)FROM jsonb_array_elements(raw->'item'))x ORDER BY k LOOP
  PERFORM pg_advisory_xact_lock(mk);
 END LOOP;
 PERFORM 1 FROM lajur.gudang WHERE perusahaan_id=t AND id IN(SELECT(value->>'gudang')::uuid FROM jsonb_array_elements(raw->'item'))ORDER BY id FOR UPDATE;
 FOR r IN SELECT value FROM jsonb_array_elements(raw->'item')ORDER BY value->>'sumber'LOOP
  src:=lajur._penyerahan_retur47(t,(r->>'sumber')::uuid,p_tagihan);
  PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(t,(src->>'produk')::uuid)FOR UPDATE;
  PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,(src->>'produk')::uuid)FOR UPDATE;
  PERFORM pg_advisory_xact_lock(7146092,hashtext(t::text||'/'||(r->>'gudang')||'/'||(src->>'produk')));
 END LOOP;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t AND(raw->>'tanggal')::date BETWEEN awal AND akhir ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND(kode=base->>'akun_piutang'OR kode=raw->>'akun_kredit'
  OR kode IN(SELECT coalesce(value->>'akun_pendapatan',value->>'pendapatan')FROM jsonb_array_elements(base->'item'))
  OR kode IN(SELECT value->>'akun_persediaan'FROM jsonb_array_elements(base->'item'))
  OR kode IN(SELECT value->>'akun_hpp'FROM jsonb_array_elements(base->'item'))
  OR kode IN(SELECT value->'pajak'->>'akun_katalog'FROM jsonb_array_elements(base->'item')))ORDER BY kode FOR SHARE;
 snap:=lajur._snapshot_retur50(t,p_tagihan,p_akar,raw);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kuota retur, pembayaran, stok atau dampak berubah; isian tetap, hitung kembali';END IF;
 discard:=lajur._pastikan_sasaran49(t,p_tagihan);
 SELECT * INTO STRICT num FROM lajur._nomor_penjualan47(t,'retur',(raw->>'tanggal')::date);
 INSERT INTO lajur.akar_penjualan47(perusahaan_id,id,jenis,tahun,urutan,nomor)VALUES(t,p_akar,'retur',num.tahun,num.urutan,num.nomor);
 INSERT INTO lajur.peristiwa_penjualan47(perusahaan_id,id,akar_id,jenis,revisi,basis_revisi,asal_id,aksi,tanggal,pengguna_id,prinsipal,prinsipal_oid,permintaan_id,payload,fingerprint,snapshot)
 VALUES(t,event_id,p_akar,'retur',1,0,NULL,'buat',(raw->>'tanggal')::date,a,session_user,role_id,p_key,body,p_fp,snap);
 PERFORM lajur._tulis_detail_retur50(t,event_id,snap);
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'catat',(raw->>'tanggal')::date,snap->'expected_jurnal'->'catat',(keys->>'catat')::uuid);
 PERFORM lajur._catat_retur_fisik47(t,event_id);PERFORM lajur._reservasi_penjualan47(t,event_id,keys);
 RETURN event_id;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_retur47(uuid,uuid,uuid,jsonb,text)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._retur_efektif50(t uuid,p_akar uuid,p_event_before bigint DEFAULT NULL,p_kecuali uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;r lajur.retur_penjualan47%ROWTYPE;target lajur.sasaran_piutang47%ROWTYPE;items jsonb;nom text;BEGIN
 SELECT * INTO e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id,jenis)=(t,p_akar,'retur')AND id IS DISTINCT FROM p_kecuali
  AND(p_event_before IS NULL OR ordinal<p_event_before)ORDER BY revisi DESC LIMIT 1;
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Retur tidak tersedia di perusahaan ini';END IF;
 SELECT * INTO STRICT r FROM lajur.retur_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,e.id);
 SELECT * INTO STRICT target FROM lajur.sasaran_piutang47 WHERE(perusahaan_id,id)=(t,r.sasaran_piutang_id);
 SELECT nomor INTO STRICT nom FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id)=(t,p_akar);
 SELECT coalesce(jsonb_agg(i.snapshot||jsonb_build_object('id',i.id,'jumlah',i.jumlah::text,'jumlah_dasar',i.jumlah_dasar::text,
  'neto_minor',i.neto_minor,'ppn_minor',i.ppn_minor,'total_minor',i.total_minor,'hpp_minor',i.hpp_minor,
  'kurang_piutang_minor',i.kurang_piutang_minor,'kredit_pelanggan_minor',i.kredit_pelanggan_minor)ORDER BY i.urutan),'[]'::jsonb)
 INTO items FROM lajur.item_retur_penjualan47 i WHERE(i.perusahaan_id,i.peristiwa_id)=(t,e.id);
 RETURN jsonb_build_object('id',p_akar,'peristiwa_id',e.id,'ordinal',e.ordinal,'revisi',e.revisi,'aksi',e.aksi,'tanggal',e.tanggal,'nomor',nom,
  'tagihan_id',coalesce(target.legacy_faktur31_id,target.tagihan_akar_id),'sasaran_piutang_id',r.sasaran_piutang_id,'snapshot',e.snapshot,'item',items);
END $$;
REVOKE ALL ON FUNCTION lajur._retur_efektif50(uuid,uuid,bigint,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._dasar_balik_retur50(t uuid,p_event uuid,p_stock_before bigint DEFAULT NULL,p_cost_before bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;g lajur.gerakan_penjualan47%ROWTYPE;d lajur.dokumen_biaya_stok%ROWTYPE;r record;bs jsonb;plan jsonb;n bigint;BEGIN
 SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id,jenis)=(t,p_event,'retur');
 SELECT * INTO STRICT g FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,p_event,'retur');
 SELECT * INTO STRICT d FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg)=(t,'retur47',p_event,'masuk');
 PERFORM lajur._batas_biaya29(t,e.tanggal,p_event,'retur47');
 FOR r IN SELECT DISTINCT(value->>'gudang_id')::uuid gudang,(value->>'produk')::uuid produk FROM jsonb_array_elements(g.snapshot->'item')LOOP
  bs:=lajur._saldo_transfer25(t,r.gudang,r.produk,NULL,p_stock_before);
  IF(bs->>'ordinal')::bigint IS DISTINCT FROM g.ordinal THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada aktivitas stok setelah retur. Koreksi fisik ditahan agar pemakaian biaya berikutnya tetap utuh';END IF;
 END LOOP;
 IF p_cost_before IS NULL THEN SELECT coalesce(max(ordinal),0)+1 INTO n FROM lajur.dokumen_biaya_stok WHERE perusahaan_id=t;ELSE n:=p_cost_before;END IF;
 plan:=lajur._rencana_balik_biaya29(t,d.id,n);
 RETURN jsonb_build_object('dokumen_id',p_event,'stock_before',g.ordinal,'cost_before',d.ordinal,'dokumen_biaya_id',d.id,'item',g.snapshot->'item','rencana_balik',plan);
END $$;
REVOKE ALL ON FUNCTION lajur._dasar_balik_retur50(uuid,uuid,bigint,bigint)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_koreksi_retur50(t uuid,p_tagihan uuid,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb,p_kecuali uuid DEFAULT NULL,p_event_before bigint DEFAULT NULL,p_stock_before bigint DEFAULT NULL,p_cost_before bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE old jsonb;raw jsonb;old_raw jsonb;after_doc jsonb;basis jsonb;periods jsonb;expected jsonb;inverse jsonb;j uuid;r jsonb;src jsonb;bs jsonb;BEGIN
 IF p_revisi IS NULL OR p_revisi NOT BETWEEN 1 AND 2147483646 OR p_aksi IS NULL OR p_aksi NOT IN('ubah','hapus')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi atau tindakan koreksi retur tidak sah';END IF;
 old:=lajur._retur_efektif50(t,p_akar,p_event_before,p_kecuali);
 IF(old->>'revisi')::integer<>p_revisi OR old->>'aksi'IN('hapus','balik')OR(old->>'tagihan_id')::uuid IS DISTINCT FROM p_tagihan THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Retur berubah, dihapus, atau tidak terkait tagihan ini';END IF;
 raw:=lajur._isian_retur50(p_raw);old_raw:=old->'snapshot'->'isian';
 IF raw->>'tanggal'<>old->>'tanggal'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi salah catat memakai tanggal retur asal; kejadian retur baru dicatat terpisah';END IF;
 IF EXISTS(SELECT FROM lajur.refund_penjualan47 r JOIN lajur.peristiwa_penjualan47 source ON(source.perusahaan_id,source.id)=(r.perusahaan_id,r.retur_peristiwa_id)
  JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.peristiwa_id)
  WHERE(source.perusahaan_id,source.akar_id)=(t,p_akar)AND(p_event_before IS NULL OR e.ordinal<p_event_before))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Retur sudah memiliki riwayat pengembalian uang. Koreksi yang mengubah kewajiban memerlukan penyesuaian tertaut; refund yang nyata tidak dihapus untuk membuka koreksi';END IF;
 PERFORM lajur._jaga_urutan_retur50(t,(old->>'sasaran_piutang_id')::uuid,(old->>'tanggal')::date,p_event_before,p_akar,(old->>'ordinal')::bigint);
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods FROM lajur.periode
  WHERE perusahaan_id=t AND(old->>'tanggal')::date BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal retur asal harus berada dalam tepat satu periode terbuka';END IF;
 basis:=lajur._dasar_balik_retur50(t,(old->>'peristiwa_id')::uuid,p_stock_before,p_cost_before);
 -- A newly selected destination must not introduce a hidden rewrite of stock
 -- operations after the original receipt, even within the same calendar day.
 IF p_aksi='ubah'THEN
  FOR r IN SELECT value FROM jsonb_array_elements(raw->'item')LOOP
   src:=lajur._penyerahan_retur47(t,(r->>'sumber')::uuid,p_tagihan);
   bs:=lajur._saldo_transfer25(t,(r->>'gudang')::uuid,(src->>'produk')::uuid,NULL,p_stock_before);
   IF(bs->>'ordinal')::bigint>(basis->>'stock_before')::bigint THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gudang tujuan memiliki aktivitas stok setelah retur asal; koreksi fisik ditahan';END IF;
  END LOOP;
  after_doc:=lajur._snapshot_retur50(t,p_tagihan,p_akar,raw,p_event_before,p_kecuali,(basis->>'stock_before')::bigint,p_akar);
 ELSE
  IF raw->'item'IS DISTINCT FROM old_raw->'item'OR raw->>'akun_kredit'IS DISTINCT FROM old_raw->>'akun_kredit'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber dan nilai Hapus mengikuti retur asal';END IF;
  IF(old->'snapshot'->>'berpajak')::boolean THEN
   IF raw->>'referensi_pajak'=''OR raw->>'tanggal_pajak'<>old->>'tanggal'OR raw->'dokumen_pajak_sah'<>'true'::jsonb THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengurangan PPN belum dapat dicatat: dokumen retur pajak eksternal belum dikonfirmasi lengkap.';END IF;
  ELSIF raw->>'referensi_pajak'<>''OR raw->>'tanggal_pajak'<>''OR raw->'dokumen_pajak_sah'<>'false'::jsonb THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Retur tanpa PPN tidak memakai pernyataan dokumen pajak';END IF;
  after_doc:=(old->'snapshot')||jsonb_build_object('isian',raw,'item','[]'::jsonb,'neto_minor',0,'ppn_minor',0,'total_minor',0,'total_hpp_minor',0,
   'kurang_piutang_minor',0,'kredit_pelanggan_minor',0,'gerakan_biaya','[]'::jsonb,'expected_jurnal',jsonb_build_object('catat','[]'::jsonb));
 END IF;
 SELECT jurnal_id INTO j FROM lajur.kaki_jurnal_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,(old->>'peristiwa_id')::uuid,'catat');
 IF j IS NOT NULL THEN
  SELECT lajur._baris_penjualan47(jsonb_agg(jsonb_build_object('akun',akun,'debit',kredit,'kredit',debit)ORDER BY urutan))INTO inverse
   FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,j);
 ELSE
  IF coalesce(old->'snapshot'->'expected_jurnal'->'catat','[]'::jsonb)<>'[]'::jsonb THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal retur asal tidak lengkap';END IF;
  inverse:='[]';
 END IF;
 expected:=jsonb_build_object('balik',inverse,'catat',coalesce(after_doc->'expected_jurnal'->'catat','[]'::jsonb));
 RETURN after_doc||jsonb_build_object('versi_kontrak',50,'aksi',p_aksi,'basis_revisi',p_revisi,'periode',periods,'asal_peristiwa',old->'peristiwa_id',
  'jurnal_asal',j,'expected_jurnal',expected,'fisik_sumber',old->'peristiwa_id','physical_source',old->'peristiwa_id','fisik_basis',basis,
  'sebelum',old-'snapshot','pernyataan_operator_pajak',CASE WHEN(old->'snapshot'->>'berpajak')::boolean OR(after_doc->>'berpajak')::boolean
   THEN jsonb_build_object('aksi',p_aksi,'referensi',raw->>'referensi_pajak','tanggal',raw->>'tanggal_pajak','dikonfirmasi',raw->'dokumen_pajak_sah','status','pernyataan_operator_bukan_verifikasi_DJP')END);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_koreksi_retur50(uuid,uuid,uuid,integer,text,jsonb,uuid,bigint,bigint,bigint)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_koreksi_retur47(p_tagihan uuid,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE t uuid;s jsonb;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();s:=lajur._snapshot_koreksi_retur50(t,p_tagihan,p_akar,p_revisi,p_aksi,p_raw);
 RETURN jsonb_build_object('snapshot',s,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'));END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_koreksi_retur47(uuid,uuid,integer,text,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur.simpan_koreksi_retur47(p_tagihan uuid,p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;raw jsonb;body jsonb;old jsonb;base jsonb;snap jsonb;keys jsonb;known lajur.peristiwa_penjualan47%ROWTYPE;
 event_id uuid:=gen_random_uuid();orders uuid[];r jsonb;src jsonb;mk bigint;discard uuid;BEGIN
 PERFORM lajur.awal_manufaktur28();SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 PERFORM pg_advisory_xact_lock_shared(7146094,hashtext(t::text));
 IF p_tagihan IS NULL OR p_akar IS NULL OR p_tagihan=p_akar OR p_key IS NULL OR p_key IN(p_tagihan,p_akar)OR p_revisi IS NULL OR p_revisi NOT BETWEEN 1 AND 2147483646
 OR p_aksi IS NULL OR p_aksi NOT IN('ubah','hapus')OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, tindakan atau ringkasan koreksi retur tidak sah';END IF;
 raw:=lajur._isian_retur50(p_raw);body:=jsonb_build_object('tagihan',p_tagihan,'akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'isian',raw,'fingerprint',p_fp);
 base:=lajur._dokumen_piutang49(t,p_tagihan);orders:=CASE WHEN base->>'pesanan_id'IS NULL THEN ARRAY[]::uuid[]ELSE ARRAY[(base->>'pesanan_id')::uuid]END;
 PERFORM lajur._kunci_pesanan47(t,orders);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'retur',body,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan koreksi retur dipakai untuk tindakan atau isian lain';END IF;RETURN known.id;
 END IF;
 keys:=lajur._kunci_operasi_penjualan47(t,p_key,ARRAY['balik','catat']);PERFORM lajur._kunci_akar_penjualan47(t,ARRAY[p_tagihan,p_akar]);
 SELECT * INTO known FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(known.akar_id,known.jenis,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,'retur',body,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan koreksi retur sudah dipakai';END IF;RETURN known.id;
 END IF;
 PERFORM lajur._validasi_kunci_penjualan47(t,keys);old:=lajur._retur_efektif50(t,p_akar);
 IF(old->>'revisi')::integer<>p_revisi OR(old->>'tagihan_id')::uuid IS DISTINCT FROM p_tagihan THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Retur berubah atau tidak terkait tagihan ini';END IF;
 PERFORM lajur.kunci_dokumen_stok26(t,ARRAY[event_id],ARRAY[]::uuid[]);
 FOR mk IN SELECT DISTINCT k FROM(
  SELECT hashtextextended(t::text||(value->>'produk')::uuid::text,5)k FROM jsonb_array_elements(old->'item')
  UNION ALL SELECT hashtextextended(t::text||(value->>'gudang_id')::uuid::text,22)FROM jsonb_array_elements(old->'item')
  UNION ALL SELECT hashtextextended(t::text||(lajur._penyerahan_retur47(t,(value->>'sumber')::uuid,p_tagihan)->>'produk'),5)FROM jsonb_array_elements(raw->'item')
  UNION ALL SELECT hashtextextended(t::text||(value->>'gudang')::uuid::text,22)FROM jsonb_array_elements(raw->'item'))x ORDER BY k LOOP
  PERFORM pg_advisory_xact_lock(mk);
 END LOOP;
 FOR r IN SELECT jsonb_build_object('gudang',x.gudang,'produk',x.produk)FROM(
  SELECT DISTINCT value->>'gudang_id'gudang,value->>'produk'produk FROM jsonb_array_elements(old->'item')
  UNION SELECT DISTINCT value->>'gudang',lajur._penyerahan_retur47(t,(value->>'sumber')::uuid,p_tagihan)->>'produk'FROM jsonb_array_elements(raw->'item'))x ORDER BY x.gudang,x.produk LOOP
  PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,(r->>'gudang')::uuid)FOR UPDATE;
  PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(t,(r->>'produk')::uuid)FOR UPDATE;
  PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,(r->>'produk')::uuid)FOR UPDATE;
  PERFORM pg_advisory_xact_lock(7146092,hashtext(t::text||'/'||(r->>'gudang')||'/'||(r->>'produk')));
 END LOOP;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t AND(old->>'tanggal')::date BETWEEN awal AND akhir ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND(kode=raw->>'akun_kredit'OR kode IN(SELECT b.akun FROM lajur.baris_jurnal b JOIN lajur.kaki_jurnal_penjualan47 j
  ON(j.perusahaan_id,j.jurnal_id)=(b.perusahaan_id,b.jurnal_id)WHERE(j.perusahaan_id,j.peristiwa_id)=(t,(old->>'peristiwa_id')::uuid)))ORDER BY kode FOR SHARE;
 snap:=lajur._snapshot_koreksi_retur50(t,p_tagihan,p_akar,p_revisi,p_aksi,raw);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kuota, penyelesaian atau stok retur berubah; isian tetap, hitung kembali';END IF;
 INSERT INTO lajur.peristiwa_penjualan47(perusahaan_id,id,akar_id,jenis,revisi,basis_revisi,asal_id,aksi,tanggal,pengguna_id,prinsipal,prinsipal_oid,permintaan_id,payload,fingerprint,snapshot)
 VALUES(t,event_id,p_akar,'retur',p_revisi+1,p_revisi,(old->>'peristiwa_id')::uuid,p_aksi,(old->>'tanggal')::date,a,session_user,role_id,p_key,body,p_fp,snap);
 PERFORM lajur._tulis_detail_retur50(t,event_id,snap);
 discard:=lajur._posting_kaki_penjualan47(t,event_id,'balik',(old->>'tanggal')::date,snap->'expected_jurnal'->'balik',(keys->>'balik')::uuid,(snap->>'jurnal_asal')::uuid);
 IF p_aksi='ubah'THEN discard:=lajur._posting_kaki_penjualan47(t,event_id,'catat',(old->>'tanggal')::date,snap->'expected_jurnal'->'catat',(keys->>'catat')::uuid);END IF;
 PERFORM lajur._catat_balik_retur_fisik47(t,event_id,(old->>'peristiwa_id')::uuid);
 IF p_aksi='ubah'THEN PERFORM lajur._catat_retur_fisik47(t,event_id);END IF;
 PERFORM lajur._reservasi_penjualan47(t,event_id,keys);
 RETURN event_id;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_koreksi_retur47(uuid,uuid,integer,uuid,text,jsonb,text)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
