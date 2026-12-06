-- Financial deferred proof. No grants, marker or activation. Historical plans
-- are rebuilt before each event; present-day caps are checked separately.
CREATE FUNCTION lajur._set_keuangan_penjualan55(t uuid,p_event uuid,p_table text,p_expected jsonb)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE actual jsonb;wanted jsonb;BEGIN
 IF p_table NOT IN('penerimaan_penjualan47','atribusi_penerimaan47','atribusi_pajak_dp47','alokasi_dp_penjualan47','atribusi_alokasi_dp47',
  'refund_penjualan47','atribusi_refund_penjualan47','pemakaian_cakupan_dp47')OR jsonb_typeof(p_expected)IS DISTINCT FROM'array'THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jenis detail bukti keuangan tidak sah';END IF;
 EXECUTE format('SELECT coalesce(jsonb_agg(to_jsonb(r)ORDER BY to_jsonb(r)::text),''[]''::jsonb)FROM lajur.%I r WHERE(r.perusahaan_id,r.peristiwa_id)=($1,$2)',p_table)INTO actual USING t,p_event;
 SELECT coalesce(jsonb_agg(value ORDER BY value::text),'[]')INTO wanted FROM jsonb_array_elements(p_expected);
 IF actual IS DISTINCT FROM wanted THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Detail keuangan Penjualan tambahan, hilang atau berbeda dari snapshot terhitung: '||p_table;END IF;
END $$;

CREATE FUNCTION lajur._detail_uang_muka55(t uuid,p_event uuid,s jsonb)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;r jsonb;aid uuid;pid uuid;fund uuid;row_value jsonb;
 attrs jsonb:='[]';taxes jsonb:='[]';raw jsonb:=s->'isian';BEGIN
 SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id)=(t,p_event);
 fund:=md5('lajur/dana47/'||t::text||'/'||e.akar_id::text)::uuid;
 row_value:=to_jsonb(jsonb_populate_record(NULL::lajur.penerimaan_penjualan47,jsonb_build_object('perusahaan_id',t,'peristiwa_id',p_event,'jenis','uang_muka','tujuan','uang_muka',
  'pelanggan_id',s->>'pelanggan','pesanan_id',s->>'pesanan','akun_kas',raw->>'rekening','akun_uang_muka',raw->>'akun_uang_muka',
  'akun_clearing_ppn',CASE WHEN(s->>'ppn_minor')::numeric>0 THEN raw->>'akun_uang_muka'END,
  'neto_minor',s->'neto_minor','ppn_minor',s->'ppn_minor','total_minor',s->'total_minor','referensi',raw->>'referensi')));
 PERFORM lajur._set_keuangan_penjualan55(t,p_event,'penerimaan_penjualan47',jsonb_build_array(row_value));
 FOR r IN SELECT value FROM jsonb_array_elements(s->'atribusi')LOOP
  aid:=md5('lajur/dp-item49/'||p_event::text||'/'||(r->>'item'))::uuid;pid:=md5('lajur/dp-pajak49/'||p_event::text||'/'||(r->>'item'))::uuid;
  attrs:=attrs||jsonb_build_array(to_jsonb(jsonb_populate_record(NULL::lajur.atribusi_penerimaan47,jsonb_build_object('perusahaan_id',t,'peristiwa_id',p_event,'id',aid,
   'pesanan_id',s->>'pesanan','pesanan_revisi',s->'pesanan_revisi','pesanan_item_id',r->>'item','neto_minor',r->'neto_minor','ppn_minor',r->'ppn_minor','total_minor',r->'total_minor','snapshot',r))));
  taxes:=taxes||jsonb_build_array(to_jsonb(jsonb_populate_record(NULL::lajur.atribusi_pajak_dp47,jsonb_build_object('perusahaan_id',t,'id',pid,'peristiwa_id',p_event,
   'sumber_dana_id',fund,'dp47_peristiwa_id',p_event,'atribusi_penerimaan_id',aid,'pesanan_id',s->>'pesanan','pesanan_revisi',s->'pesanan_revisi','pesanan_item_id',r->>'item',
   'pajak_id',r->'pajak'->>'pajak_id','versi_pajak_id',r->'pajak'->>'versi_id','perlakuan_pajak',coalesce(r->'pajak'->>'perlakuan','tanpa_pajak'),
   'tanggal_pajak',raw->>'tanggal','neto_minor',r->'neto_minor','dpp_minor',CASE WHEN r->'pajak'IS NULL OR r->'pajak'='null'::jsonb THEN(r->>'neto_minor')::bigint
    ELSE round((r->>'neto_minor')::numeric*(r->'pajak'->>'pembilang')::numeric/(r->'pajak'->>'penyebut')::numeric)::bigint END,
   'ppn_minor',r->'ppn_minor','total_minor',r->'total_minor','akun_ppn',r->'pajak'->>'akun_katalog','akun_uang_muka',raw->>'akun_uang_muka',
   'akun_clearing_ppn',CASE WHEN(r->>'ppn_minor')::numeric>0 THEN raw->>'akun_uang_muka'END,'snapshot',r))));
 END LOOP;
 PERFORM lajur._set_keuangan_penjualan55(t,p_event,'atribusi_penerimaan47',attrs);
 PERFORM lajur._set_keuangan_penjualan55(t,p_event,'atribusi_pajak_dp47',taxes);
END $$;

CREATE FUNCTION lajur._detail_alokasi_penjualan55(t uuid,p_event uuid,s jsonb)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;doc jsonb;fund jsonb:=s->'sumber';r jsonb;aid uuid;row_value jsonb;attrs jsonb:='[]';usage jsonb:='[]';BEGIN
 SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id)=(t,p_event);
 doc:=lajur._dokumen_piutang49(t,(e.payload->>'tagihan')::uuid,NULL,e.id,e.ordinal);
 row_value:=to_jsonb(jsonb_populate_record(NULL::lajur.alokasi_dp_penjualan47,jsonb_build_object('perusahaan_id',t,'peristiwa_id',p_event,'jenis','alokasi',
  'sumber_dana_id',e.payload->>'sumber','dp45_versi_id',CASE WHEN(fund->>'legacy')::boolean THEN e.payload->>'versi'END,
  'dp47_peristiwa_id',CASE WHEN NOT(fund->>'legacy')::boolean THEN e.payload->>'versi'END,'sasaran_piutang_id',doc->>'sasaran_id',
  'tagihan_peristiwa_id',doc->>'peristiwa_id','legacy_faktur31_id',CASE WHEN doc->>'peristiwa_id'IS NULL THEN e.payload->>'tagihan'END,
  'neto_minor',s->'neto_minor','ppn_minor',s->'ppn_minor','total_minor',s->'total_minor')));
 PERFORM lajur._set_keuangan_penjualan55(t,p_event,'alokasi_dp_penjualan47',jsonb_build_array(row_value));
 FOR r IN SELECT value FROM jsonb_array_elements(s->'atribusi')LOOP
  aid:=md5('lajur/alokasi-item49/'||p_event::text||'/'||(r->>'item'))::uuid;
  attrs:=attrs||jsonb_build_array(to_jsonb(jsonb_populate_record(NULL::lajur.atribusi_alokasi_dp47,jsonb_build_object('perusahaan_id',t,'peristiwa_id',p_event,'id',aid,
   'tagihan_peristiwa_id',doc->>'peristiwa_id','tagihan_item_id',CASE WHEN doc->>'peristiwa_id'IS NOT NULL THEN r->>'item'END,
   'legacy_faktur31_id',CASE WHEN doc->>'peristiwa_id'IS NULL THEN e.payload->>'tagihan'END,
   'legacy_item31_urutan',CASE WHEN doc->>'peristiwa_id'IS NULL THEN(SELECT(value->>'urutan')::smallint FROM jsonb_array_elements(doc->'item')WHERE value->>'id'=r->>'item')END,
   'pesanan_id',CASE WHEN r->>'atribusi_pajak_dp_id'IS NOT NULL THEN fund->>'pesanan_id'END,'pesanan_revisi',r->'pesanan_revisi','pesanan_item_id',r->>'pesanan_item_id',
   'atribusi_pajak_dp_id',r->>'atribusi_pajak_dp_id','neto_minor',r->'neto_minor','ppn_minor',r->'ppn_minor','total_minor',r->'total_minor','snapshot',r))));
  IF r->>'cakupan_id'IS NOT NULL THEN
   usage:=usage||jsonb_build_array(to_jsonb(jsonb_populate_record(NULL::lajur.pemakaian_cakupan_dp47,jsonb_build_object('perusahaan_id',t,'peristiwa_id',p_event,
    'id',md5('lajur/alokasi-cakupan49/'||aid::text)::uuid,'cakupan_id',r->>'cakupan_id','alokasi_atribusi_id',aid,
    'neto_minor',r->'neto_minor','ppn_minor',r->'ppn_minor','total_minor',r->'total_minor','snapshot',r))));
  END IF;
 END LOOP;
 PERFORM lajur._set_keuangan_penjualan55(t,p_event,'atribusi_alokasi_dp47',attrs);
 PERFORM lajur._set_keuangan_penjualan55(t,p_event,'pemakaian_cakupan_dp47',usage);
END $$;

CREATE FUNCTION lajur._detail_refund_penjualan55(t uuid,p_event uuid,s jsonb)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;raw jsonb:=s->'isian';kind text:=s->>'jenis_sumber';r jsonb;atom jsonb;aid uuid;row_value jsonb;
 attrs jsonb:='[]';usage jsonb:='[]';legacy boolean:=coalesce((s->'source'->>'legacy')::boolean,false);BEGIN
 SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id)=(t,p_event);
 row_value:=to_jsonb(jsonb_populate_record(NULL::lajur.refund_penjualan47,jsonb_build_object('perusahaan_id',t,'peristiwa_id',p_event,'jenis','refund','pelanggan_id',s->>'pelanggan_id',
  'sumber_dana_id',CASE WHEN kind='dp'THEN raw->>'sumber'END,'dp45_versi_id',CASE WHEN kind='dp'AND legacy THEN raw->>'versi'END,
  'dp47_peristiwa_id',CASE WHEN kind='dp'AND NOT legacy THEN raw->>'versi'END,'retur_peristiwa_id',CASE WHEN kind='retur'THEN raw->>'versi'END,
  'akun_kas',raw->>'rekening','akun_kewajiban',s->>'akun_kewajiban','akun_ppn',NULL,
  'akun_clearing_ppn',CASE WHEN kind='dp'AND(s->>'bruto_tercakup_minor')::numeric>0 THEN s->>'akun_kewajiban'END,
  'neto_minor',s->'neto_minor','ppn_minor',s->'ppn_minor','total_minor',s->'total_minor','bruto_tercakup_minor',s->'bruto_tercakup_minor',
  'ppn_tercakup_minor',s->'ppn_tercakup_minor','referensi',raw->>'referensi')));
 PERFORM lajur._set_keuangan_penjualan55(t,p_event,'refund_penjualan47',jsonb_build_array(row_value));
 FOR r IN SELECT value FROM jsonb_array_elements(s->'atribusi')LOOP
  aid:=md5('lajur/refund-item49/'||p_event::text||'/'||(r->>'key'))::uuid;
  attrs:=attrs||jsonb_build_array(to_jsonb(jsonb_populate_record(NULL::lajur.atribusi_refund_penjualan47,jsonb_build_object('perusahaan_id',t,'peristiwa_id',p_event,'id',aid,
   'retur_peristiwa_id',r->>'retur_peristiwa_id','retur_item_id',r->>'retur_item_id','atribusi_pajak_dp_id',r->>'atribusi_pajak_dp_id','legacy_dp45_versi_id',r->>'legacy_dp45_versi_id',
   'neto_minor',r->'neto_minor','ppn_minor',r->'ppn_minor','total_minor',r->'total_minor','bruto_tercakup_minor',r->'bruto_tercakup_minor','ppn_tercakup_minor',r->'ppn_tercakup_minor','snapshot',r))));
  FOR atom IN SELECT value FROM jsonb_array_elements(s->'atom')WHERE value->>'atribusi_pajak_dp_id'=r->>'atribusi_pajak_dp_id'AND value->>'cakupan_id'IS NOT NULL LOOP
   usage:=usage||jsonb_build_array(to_jsonb(jsonb_populate_record(NULL::lajur.pemakaian_cakupan_dp47,jsonb_build_object('perusahaan_id',t,'peristiwa_id',p_event,
    'id',md5('lajur/refund-cakupan49/'||aid::text||'/'||(atom->>'cakupan_id'))::uuid,'cakupan_id',atom->>'cakupan_id','refund_atribusi_id',aid,
    'neto_minor',atom->'neto_minor','ppn_minor',atom->'ppn_minor','total_minor',atom->'total_minor','snapshot',atom))));
  END LOOP;
 END LOOP;
 PERFORM lajur._set_keuangan_penjualan55(t,p_event,'atribusi_refund_penjualan47',attrs);
 PERFORM lajur._set_keuangan_penjualan55(t,p_event,'pemakaian_cakupan_dp47',usage);
END $$;

CREATE FUNCTION lajur._kontrak_keuangan_penjualan55(t uuid,p_event uuid)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;s jsonb;body jsonb;k text;inverse jsonb;plain jsonb;BEGIN
 SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id)=(t,p_event);
 IF e.jenis='uang_muka'THEN
  s:=lajur._snapshot_dp_penjualan49(t,(e.payload->>'pesanan')::uuid,(e.payload->>'basis_order')::integer,e.akar_id,e.basis_revisi,e.aksi,e.payload->'isian',e.id,e.ordinal);
  body:=jsonb_build_object('pesanan',e.payload->>'pesanan','basis_order',e.payload->'basis_order','akar',e.akar_id,'basis_revisi',e.basis_revisi,'aksi',e.aksi,'isian',s->'isian','fingerprint',e.fingerprint);
  PERFORM lajur._detail_uang_muka55(t,p_event,s);
 ELSIF e.jenis='alokasi'THEN
  s:=lajur._snapshot_alokasi_dp49(t,(e.payload->>'sumber')::uuid,(e.payload->>'versi')::uuid,(e.payload->>'tagihan')::uuid,e.akar_id,e.basis_revisi,e.aksi,e.payload->'isian',e.id,e.ordinal);
  body:=jsonb_build_object('sumber',e.payload->>'sumber','versi',e.payload->>'versi','tagihan',e.payload->>'tagihan','akar',e.akar_id,'basis_revisi',e.basis_revisi,'aksi',e.aksi,'isian',s->'isian','fingerprint',e.fingerprint);
  IF e.payload?'gabungan'THEN
   SELECT jsonb_build_object('tagihan_peristiwa_id',v.induk_id,'permintaan_induk',p.permintaan_id)INTO STRICT plain
    FROM lajur.komposisi_penjualan47 v JOIN lajur.peristiwa_penjualan47 p ON(p.perusahaan_id,p.id)=(v.perusahaan_id,v.induk_id)
    WHERE(v.perusahaan_id,v.anak_id)=(t,e.id);
   body:=body||jsonb_build_object('gabungan',plain);
  ELSIF EXISTS(SELECT FROM lajur.komposisi_penjualan47 WHERE(perusahaan_id,anak_id)=(t,e.id))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Perhitungan gabungan wajib menyimpan tautan induk pada payload';END IF;
  PERFORM lajur._detail_alokasi_penjualan55(t,p_event,s);
 ELSIF e.jenis='refund'THEN
  s:=lajur._snapshot_refund49(t,e.akar_id,e.basis_revisi,e.aksi,e.payload->>'jenis_sumber',e.payload->'isian',e.id,e.ordinal);
  body:=jsonb_build_object('akar',e.akar_id,'basis_revisi',e.basis_revisi,'aksi',e.aksi,'jenis_sumber',e.payload->>'jenis_sumber','isian',s->'isian','fingerprint',e.fingerprint);
  PERFORM lajur._detail_refund_penjualan55(t,p_event,s);
  IF e.aksi<>'hapus'THEN
   plain:=lajur._baris_penjualan47(jsonb_build_array(jsonb_build_object('akun',s->>'akun_kewajiban','debit',(s->>'total_minor')::numeric,'kredit',0),
    jsonb_build_object('akun',s->>'akun_kas','debit',0,'kredit',(s->>'total_minor')::numeric)));
   IF lajur._baris_penjualan47((s->'expected_jurnal')->(CASE WHEN e.aksi='buat'THEN'catat'ELSE'ganti'END))IS DISTINCT FROM plain
   OR EXISTS(SELECT FROM lajur.versi_pajak v JOIN lajur.pajak p ON(p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)
    WHERE v.perusahaan_id=t AND p.arah='jual'AND v.akun=s->>'akun_kewajiban')THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Refund hanya menyelesaikan kewajiban ke kas; tidak memposting PPN kedua';END IF;
  END IF;
 ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jenis keuangan Penjualan tidak mempunyai proof';END IF;
 -- Close every non-applicable child set, not only the rows the writer created.
 FOREACH k IN ARRAY ARRAY['atribusi_penerimaan47','atribusi_pajak_dp47','atribusi_alokasi_dp47','atribusi_refund_penjualan47','pemakaian_cakupan_dp47']LOOP
  IF(e.jenis='uang_muka'AND k IN('atribusi_penerimaan47','atribusi_pajak_dp47'))OR(e.jenis='alokasi'AND k IN('atribusi_alokasi_dp47','pemakaian_cakupan_dp47'))
   OR(e.jenis='refund'AND k IN('atribusi_refund_penjualan47','pemakaian_cakupan_dp47'))THEN CONTINUE;END IF;
  PERFORM lajur._set_keuangan_penjualan55(t,p_event,k,'[]');
 END LOOP;
 IF EXISTS(SELECT FROM lajur.cakupan_pajak_penyerahan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Peristiwa keuangan bukan peristiwa penyerahan fisik baru';END IF;
 inverse:=jsonb_build_object('balik',s->>'asal_jurnal_id');
 RETURN jsonb_build_object('snapshot',s,'body',body,'labels',jsonb_build_array('induk','balik','catat','ganti'),'inverse_map',inverse);
END $$;

CREATE FUNCTION lajur._validasi_registry_dana55(t uuid,p_row jsonb)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE root_id uuid;customer uuid;order_id uuid;wanted jsonb;old lajur.dp_pemesanan45%ROWTYPE;e lajur.peristiwa_penjualan47%ROWTYPE;BEGIN
 IF p_row->>'legacy_dp45_id'IS NOT NULL THEN
  SELECT * INTO STRICT old FROM lajur.dp_pemesanan45 WHERE(perusahaan_id,id)=(t,(p_row->>'legacy_dp45_id')::uuid);
  root_id:=old.id;customer:=old.pelanggan_id;order_id:=old.pesanan_id;wanted:=jsonb_build_object('legacy_dp45',root_id);
 ELSE
  root_id:=(p_row->>'penerimaan_akar_id')::uuid;
  SELECT x.* INTO STRICT e FROM lajur.peristiwa_penjualan47 x WHERE(x.perusahaan_id,x.akar_id,x.jenis)=(t,root_id,'uang_muka')ORDER BY revisi LIMIT 1;
  SELECT pelanggan_id,pesanan_id INTO STRICT customer,order_id FROM lajur.penerimaan_penjualan47 WHERE(perusahaan_id,peristiwa_id,tujuan)=(t,e.id,'uang_muka');
  wanted:=jsonb_build_object('uang_muka',root_id);
 END IF;
 IF(p_row->>'perusahaan_id')::uuid IS DISTINCT FROM t OR(p_row->>'id')::uuid IS DISTINCT FROM md5('lajur/dana47/'||t::text||'/'||root_id::text)::uuid
 OR(p_row->>'pelanggan_id',p_row->>'pesanan_id')IS DISTINCT FROM(customer::text,order_id::text)OR p_row->'snapshot'IS DISTINCT FROM wanted THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Registry sumber dana tidak sesuai identitas perusahaan, pelanggan dan pesanan asal';END IF;
END $$;

CREATE FUNCTION lajur._validasi_komposisi_penjualan55(t uuid,p_parent uuid)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE parent lajur.peristiwa_penjualan47%ROWTYPE;child lajur.peristiwa_penjualan47%ROWTYPE;rel lajur.komposisi_penjualan47%ROWTYPE;
 plan jsonb;ids jsonb;wanted jsonb;idx integer:=0;actual_count bigint;BEGIN
 SELECT * INTO STRICT parent FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id,jenis)=(t,p_parent,'tagihan');
 SELECT count(*)INTO actual_count FROM lajur.komposisi_penjualan47 WHERE(perusahaan_id,induk_id)=(t,p_parent);
 IF parent.aksi<>'buat'THEN
  IF actual_count<>0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Koreksi Tagihan tidak membuat ulang perhitungan DP lama';END IF;RETURN;
 END IF;
 FOR plan IN SELECT value FROM jsonb_array_elements(coalesce(parent.snapshot->'dp_plan','[]'))LOOP
  idx:=idx+1;ids:=lajur._identitas_dp_tagihan49(t,parent.permintaan_id,(plan->>'sumber')::uuid);
  SELECT * INTO STRICT rel FROM lajur.komposisi_penjualan47 WHERE(perusahaan_id,induk_id,urutan)=(t,p_parent,idx);
  SELECT * INTO STRICT child FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id)=(t,rel.anak_id);
  IF(child.akar_id,child.permintaan_id,child.jenis,child.aksi,child.revisi,child.basis_revisi,child.tanggal,child.pengguna_id,child.prinsipal,child.prinsipal_oid,child.waktu)
   IS DISTINCT FROM((ids->>'akar')::uuid,(ids->>'permintaan')::uuid,'alokasi','buat',1,0,parent.tanggal,parent.pengguna_id,parent.prinsipal,parent.prinsipal_oid,parent.waktu)
   OR child.ordinal<=parent.ordinal OR child.asal_id IS NOT NULL THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Anak perhitungan DP bukan bagian atomik dari satu Simpan Tagihan';END IF;
  wanted:=jsonb_build_object('sumber',plan->>'sumber','versi',plan->>'versi','tagihan',parent.akar_id,'akar',ids->>'akar','basis_revisi',0,'aksi','buat',
   'isian',plan->'rencana'->'isian','fingerprint',child.fingerprint,'gabungan',jsonb_build_object('tagihan_peristiwa_id',parent.id,'permintaan_induk',parent.permintaan_id));
  IF child.payload IS DISTINCT FROM wanted OR(child.snapshot-ARRAY['versi_kontrak','jenis','periode','tanggal','asal_peristiwa','asal_jurnal_id','expected_jurnal']::text[])
   IS DISTINCT FROM plan->'rencana'THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber, versi, item atau dampak anak DP berbeda dari rencana yang disetujui pada Tagihan';END IF;
 END LOOP;
 IF actual_count<>idx OR(jsonb_array_length(coalesce(parent.snapshot->'isian'->'alokasi_dp','[]'))=0)IS DISTINCT FROM(idx=0)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Komposisi Simpan Tagihan mempunyai anak DP tambahan atau hilang';END IF;
END $$;

CREATE FUNCTION lajur._validasi_sumber_dana55(t uuid,p_fund uuid)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE f lajur.sumber_dana47%ROWTYPE;e lajur.peristiwa_penjualan47%ROWTYPE;h lajur.penerimaan_penjualan47%ROWTYPE;old lajur.versi_dp_pemesanan45%ROWTYPE;
 a lajur.atribusi_pajak_dp47%ROWTYPE;c jsonb;parts jsonb;source_n numeric;source_v numeric;source_g numeric;um text;current_version uuid;
 used_n numeric;used_v numeric;used_g numeric;refund_n numeric;refund_v numeric;refund_g numeric;refund_cg numeric;refund_cv numeric;
 cover_n numeric;cover_v numeric;cover_g numeric;attr_used_n numeric;attr_used_v numeric;attr_used_g numeric;BEGIN
 SELECT * INTO STRICT f FROM lajur.sumber_dana47 WHERE(perusahaan_id,id)=(t,p_fund);
 PERFORM lajur._validasi_registry_dana55(t,to_jsonb(f));
 IF f.legacy_dp45_id IS NOT NULL THEN
  SELECT * INTO STRICT old FROM lajur.versi_dp_pemesanan45 WHERE(perusahaan_id,akar_id)=(t,f.legacy_dp45_id)ORDER BY revisi DESC LIMIT 1;
  source_g:=CASE WHEN old.aksi='hapus'THEN 0 ELSE old.jumlah_minor END;source_n:=source_g;source_v:=0;um:=old.akun_uang_muka;current_version:=old.id;
 ELSE
  SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,akar_id,jenis)=(t,f.penerimaan_akar_id,'uang_muka')ORDER BY revisi DESC LIMIT 1;
  SELECT * INTO STRICT h FROM lajur.penerimaan_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,e.id);
  source_n:=h.neto_minor;source_v:=h.ppn_minor;source_g:=h.total_minor;um:=h.akun_uang_muka;current_version:=e.id;
 END IF;
 SELECT coalesce(sum(q.n),0),coalesce(sum(q.v),0),coalesce(sum(q.g),0)INTO used_n,used_v,used_g FROM(
  SELECT ax.neto_minor::numeric n,ax.ppn_minor::numeric v,ax.total_minor::numeric g FROM lajur._aktual_penjualan49(t,'alokasi')ev
   JOIN lajur.alokasi_dp_penjualan47 ax ON(ax.perusahaan_id,ax.peristiwa_id)=(t,ev.id)WHERE ax.sumber_dana_id=p_fund
  UNION ALL SELECT rx.neto_minor::numeric,rx.ppn_minor::numeric,rx.total_minor::numeric FROM lajur._aktual_penjualan49(t,'refund')ev
   JOIN lajur.refund_penjualan47 rx ON(rx.perusahaan_id,rx.peristiwa_id)=(t,ev.id)WHERE rx.sumber_dana_id=p_fund)q;
 IF used_g>source_g OR used_g<0 OR(f.legacy_dp45_id IS NULL AND(used_n>source_n OR used_v>source_v OR used_n<0 OR used_v<0))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Perhitungan dan refund kumulatif melebihi sumber DP neto, PPN atau bruto';END IF;
 IF EXISTS(SELECT FROM lajur._aktual_penjualan49(t,'alokasi')ev JOIN lajur.alokasi_dp_penjualan47 ax ON(ax.perusahaan_id,ax.peristiwa_id)=(t,ev.id)
   WHERE ax.sumber_dana_id=p_fund AND(ev.snapshot->>'akun_uang_muka'IS DISTINCT FROM um OR coalesce(ax.dp45_versi_id,ax.dp47_peristiwa_id)IS DISTINCT FROM current_version))
 OR EXISTS(SELECT FROM lajur._aktual_penjualan49(t,'refund')ev JOIN lajur.refund_penjualan47 rx ON(rx.perusahaan_id,rx.peristiwa_id)=(t,ev.id)
   WHERE rx.sumber_dana_id=p_fund AND(rx.akun_kewajiban IS DISTINCT FROM um OR coalesce(rx.dp45_versi_id,rx.dp47_peristiwa_id)IS DISTINCT FROM current_version))
 OR EXISTS(SELECT FROM lajur._aktual_penjualan49(t,'alokasi')ev JOIN lajur.alokasi_dp_penjualan47 ax ON(ax.perusahaan_id,ax.peristiwa_id)=(t,ev.id)
  JOIN lajur.sasaran_piutang47 sx ON(sx.perusahaan_id,sx.id)=(t,ax.sasaran_piutang_id)
  JOIN LATERAL(SELECT lajur._dokumen_piutang49(t,coalesce(sx.tagihan_akar_id,sx.legacy_faktur31_id))doc)dx ON true
  WHERE ax.sumber_dana_id=p_fund AND(dx.doc->>'pesanan_id',dx.doc->>'pelanggan_id')IS DISTINCT FROM(f.pesanan_id::text,f.pelanggan_id::text))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber, versi, akun kewajiban atau tujuan DP berubah setelah dipakai; penyesuaian tertaut diperlukan';END IF;
 FOR a IN SELECT * FROM lajur.atribusi_pajak_dp47 WHERE(perusahaan_id,sumber_dana_id)=(t,p_fund)ORDER BY id LOOP
  parts:=lajur._cakupan_aktif_dp49(t,a.id);
  SELECT coalesce(sum((value->>'neto_minor')::numeric),0),coalesce(sum((value->>'ppn_minor')::numeric),0),coalesce(sum((value->>'total_minor')::numeric),0)
   INTO cover_n,cover_v,cover_g FROM jsonb_array_elements(parts);
  FOR c IN SELECT value FROM jsonb_array_elements(parts)LOOP
   IF(c->>'sisa_neto_minor')::numeric<0 OR(c->>'sisa_ppn_minor')::numeric<0 OR(c->>'sisa_minor')::numeric<0 THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Cakupan DP dipakai dua kali atau melampaui komponen sumber';END IF;
  END LOOP;
  SELECT coalesce(sum(ax.neto_minor::numeric),0),coalesce(sum(ax.ppn_minor::numeric),0),coalesce(sum(ax.total_minor::numeric),0)
   INTO attr_used_n,attr_used_v,attr_used_g FROM lajur._aktual_penjualan49(t,'alokasi')ev
   JOIN lajur.atribusi_alokasi_dp47 ax ON(ax.perusahaan_id,ax.peristiwa_id)=(t,ev.id)WHERE ax.atribusi_pajak_dp_id=a.id;
  SELECT coalesce(sum(rx.neto_minor::numeric),0),coalesce(sum(rx.ppn_minor::numeric),0),coalesce(sum(rx.total_minor::numeric),0),
   coalesce(sum(rx.bruto_tercakup_minor::numeric),0),coalesce(sum(rx.ppn_tercakup_minor::numeric),0)
   INTO refund_n,refund_v,refund_g,refund_cg,refund_cv FROM lajur._aktual_penjualan49(t,'refund')ev
   JOIN lajur.atribusi_refund_penjualan47 rx ON(rx.perusahaan_id,rx.peristiwa_id)=(t,ev.id)WHERE rx.atribusi_pajak_dp_id=a.id;
  IF attr_used_n+refund_n>a.neto_minor OR attr_used_v+refund_v>a.ppn_minor OR attr_used_g+refund_g>a.total_minor
   OR cover_n+refund_n-(refund_cg-refund_cv)>a.neto_minor OR cover_v+refund_v-refund_cv>a.ppn_minor OR cover_g+refund_g-refund_cg>a.total_minor
   OR refund_cg>refund_g OR refund_cv>refund_v OR refund_n-(refund_cg-refund_cv)<0 OR refund_g-refund_cg<0
   OR((cover_g+attr_used_g+refund_g)>0 AND a.dp47_peristiwa_id IS DISTINCT FROM current_version)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Cakupan saat ini dan refund belum tercakup melampaui sumber DP atau versi efektifnya';END IF;
 END LOOP;
 -- A usage row cannot remain active after its physical coverage was reversed.
 IF EXISTS(SELECT FROM lajur.pemakaian_cakupan_dp47 ux JOIN lajur.peristiwa_penjualan47 ev ON(ev.perusahaan_id,ev.id)=(ux.perusahaan_id,ux.peristiwa_id)
  JOIN lajur.cakupan_pajak_penyerahan47 cx ON(cx.perusahaan_id,cx.id)=(ux.perusahaan_id,ux.cakupan_id)
  JOIN lajur.atribusi_pajak_dp47 ax ON(ax.perusahaan_id,ax.id)=(cx.perusahaan_id,cx.atribusi_pajak_dp_id)
  WHERE(ax.perusahaan_id,ax.sumber_dana_id)=(t,p_fund)AND ev.aksi NOT IN('hapus','balik')AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 nn
   WHERE(nn.perusahaan_id,nn.akar_id)=(t,ev.akar_id)AND nn.revisi>ev.revisi)
  AND NOT EXISTS(SELECT FROM jsonb_array_elements(lajur._cakupan_aktif_dp49(t,ax.id))cc WHERE cc->>'id'=cx.id::text))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pemakaian DP masih menunjuk cakupan fisik yang sudah dibalik';END IF;
END $$;

CREATE FUNCTION lajur._validasi_kredit_retur55(t uuid,p_return_event uuid)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE ri lajur.item_retur_penjualan47%ROWTYPE;used numeric;BEGIN
 FOR ri IN SELECT * FROM lajur.item_retur_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_return_event)LOOP
  SELECT coalesce(sum(rx.total_minor::numeric),0)INTO used FROM lajur._aktual_penjualan49(t,'refund')ev
   JOIN lajur.atribusi_refund_penjualan47 rx ON(rx.perusahaan_id,rx.peristiwa_id)=(t,ev.id)
   WHERE(rx.retur_peristiwa_id,rx.retur_item_id)=(p_return_event,ri.id);
  IF used>ri.kredit_pelanggan_minor OR used<0 OR(used>0 AND EXISTS(SELECT FROM lajur.peristiwa_penjualan47 later
   JOIN lajur.peristiwa_penjualan47 source ON(source.perusahaan_id,source.id)=(t,p_return_event)
   WHERE(later.perusahaan_id,later.akar_id)=(t,source.akar_id)AND later.revisi>source.revisi))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Refund melebihi kredit item retur atau memakai versi kredit yang sudah diganti';END IF;
 END LOOP;
END $$;

CREATE FUNCTION lajur._validasi_kapasitas_pesanan55(t uuid,p_order uuid)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE q lajur.versi_pemesanan44%ROWTYPE;item jsonb;reserve jsonb;budget jsonb;f lajur.sumber_dana47%ROWTYPE;
 fixed_input numeric;handed_input numeric;reserved_input numeric;credit numeric;return_ar_reduction numeric;dp_available numeric;cash_bound numeric;BEGIN
 SELECT * INTO STRICT q FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,akar_id)=(t,p_order)ORDER BY revisi DESC LIMIT 1;
 -- Until an explicit earmark-version migration exists, an active modern DP
 -- pins its order version; even a harmless edit cannot strand the attribution.
 IF EXISTS(SELECT FROM lajur._aktual_penjualan49(t,'uang_muka')ev JOIN lajur.atribusi_pajak_dp47 ax ON(ax.perusahaan_id,ax.dp47_peristiwa_id)=(t,ev.id)
  WHERE ax.pesanan_id=p_order AND(ax.pesanan_revisi<>q.revisi OR q.status<>'open'OR ax.pesanan_id<>q.akar_id))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan memiliki atribusi DP aktif pada versi asal; perubahan memerlukan pemetaan versi yang berjejak';END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(q.snapshot->'item')LOOP
  IF item->>'bruto_minor'IS NULL OR item->>'diskon_minor'IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Dasar harga kontrak pesanan tidak lengkap';END IF;
  fixed_input:=(item->>'bruto_minor')::numeric-(item->>'diskon_minor')::numeric;
  handed_input:=lajur._input_terkirim54(t,p_order,(item->>'id')::uuid);
  reserve:=lajur._cadangan_dp_item49(t,p_order,(item->>'id')::uuid);
  reserved_input:=CASE WHEN(q.snapshot->'isian'->>'harga_termasuk_pajak')::boolean THEN(reserve->>'total_minor')::numeric ELSE(reserve->>'neto_minor')::numeric END;
  IF fixed_input<0 OR handed_input<0 OR reserved_input<0 OR handed_input+reserved_input>fixed_input THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penyerahan dan cadangan DP yang belum tercakup melebihi harga kontrak item; tidak memakai frontier lama untuk melonggarkan kapasitas saat ini';END IF;
 END LOOP;
 FOR f IN SELECT * FROM lajur.sumber_dana47 WHERE(perusahaan_id,pesanan_id)=(t,p_order)ORDER BY id LOOP
  PERFORM lajur._validasi_sumber_dana55(t,f.id);
 END LOOP;
 budget:=lajur._kapasitas_pesanan_dp49(t,p_order);
 IF(budget->>'legacy_pool_minor')::numeric>0 THEN
  -- Independent accounting review: a real return may leave actual cash owed
  -- as customer credit, and an unapplied DP can survive an unpaid return.
  -- Add only min(available DP, returned AR reduction), never the whole DP pool.
  SELECT coalesce(sum(rx.kredit_pelanggan_minor::numeric),0),coalesce(sum(rx.kurang_piutang_minor::numeric),0)
   INTO credit,return_ar_reduction FROM lajur._aktual_penjualan49(t,'retur')ev
   JOIN lajur.retur_penjualan47 rx ON(rx.perusahaan_id,rx.peristiwa_id)=(t,ev.id)
   JOIN lajur.sasaran_piutang47 sx ON(sx.perusahaan_id,sx.id)=(t,rx.sasaran_piutang_id)
   JOIN LATERAL(SELECT lajur._dokumen_piutang49(t,coalesce(sx.tagihan_akar_id,sx.legacy_faktur31_id))doc)dx ON true
   WHERE(dx.doc->>'pesanan_id')::uuid=p_order;
  SELECT credit-coalesce(sum(rx.total_minor::numeric),0)INTO credit FROM lajur._aktual_penjualan49(t,'refund')ev
   JOIN lajur.refund_penjualan47 rx ON(rx.perusahaan_id,rx.peristiwa_id)=(t,ev.id)
   JOIN lajur.retur_penjualan47 origin ON(origin.perusahaan_id,origin.peristiwa_id)=(t,rx.retur_peristiwa_id)
   JOIN lajur.sasaran_piutang47 sx ON(sx.perusahaan_id,sx.id)=(t,origin.sasaran_piutang_id)
   JOIN LATERAL(SELECT lajur._dokumen_piutang49(t,coalesce(sx.tagihan_akar_id,sx.legacy_faktur31_id))doc)dx ON true
   WHERE(dx.doc->>'pesanan_id')::uuid=p_order;
  dp_available:=lajur._saldo_dana_pesanan54(t,p_order,NULL);
  IF credit<0 OR return_ar_reduction<0 OR dp_available<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kredit pelanggan atau kewajiban DP tidak cocok dengan penyelesaian kas';END IF;
  cash_bound:=(budget->>'gross_kontrak_minor')::numeric+credit+least(dp_available,return_ar_reduction);
  IF(budget->>'kas_bersih_minor')::numeric>cash_bound THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kas bersih pesanan dengan DP lama melebihi kontrak dan kewajiban pelanggan yang dapat direkonsiliasi';END IF;
 END IF;
END $$;

CREATE FUNCTION lajur._validasi_kapasitas_peristiwa55(t uuid,p_event uuid)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;order_id uuid;r record;BEGIN
 SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id)=(t,p_event);
 FOR order_id IN SELECT DISTINCT z.id FROM(
  SELECT h.pesanan_id id FROM lajur.tagihan_barang47 h WHERE(h.perusahaan_id,h.peristiwa_id)=(t,p_event)
  UNION ALL SELECT h.pesanan_id FROM lajur.penerimaan_penjualan47 h WHERE(h.perusahaan_id,h.peristiwa_id)=(t,p_event)
  UNION ALL SELECT f.pesanan_id FROM lajur.alokasi_dp_penjualan47 h JOIN lajur.sumber_dana47 f ON(f.perusahaan_id,f.id)=(h.perusahaan_id,h.sumber_dana_id)WHERE(h.perusahaan_id,h.peristiwa_id)=(t,p_event)
  UNION ALL SELECT f.pesanan_id FROM lajur.refund_penjualan47 h JOIN lajur.sumber_dana47 f ON(f.perusahaan_id,f.id)=(h.perusahaan_id,h.sumber_dana_id)WHERE(h.perusahaan_id,h.peristiwa_id)=(t,p_event)
  UNION ALL SELECT(dx.doc->>'pesanan_id')::uuid FROM lajur.retur_penjualan47 h JOIN lajur.sasaran_piutang47 sx ON(sx.perusahaan_id,sx.id)=(h.perusahaan_id,h.sasaran_piutang_id)
   JOIN LATERAL(SELECT lajur._dokumen_piutang49(t,coalesce(sx.tagihan_akar_id,sx.legacy_faktur31_id))doc)dx ON true WHERE(h.perusahaan_id,h.peristiwa_id)=(t,p_event)
  UNION ALL SELECT(dx.doc->>'pesanan_id')::uuid FROM lajur.refund_penjualan47 h JOIN lajur.retur_penjualan47 origin ON(origin.perusahaan_id,origin.peristiwa_id)=(h.perusahaan_id,h.retur_peristiwa_id)
   JOIN lajur.sasaran_piutang47 sx ON(sx.perusahaan_id,sx.id)=(origin.perusahaan_id,origin.sasaran_piutang_id)
   JOIN LATERAL(SELECT lajur._dokumen_piutang49(t,coalesce(sx.tagihan_akar_id,sx.legacy_faktur31_id))doc)dx ON true WHERE(h.perusahaan_id,h.peristiwa_id)=(t,p_event))z WHERE z.id IS NOT NULL ORDER BY z.id LOOP
  PERFORM lajur._validasi_kapasitas_pesanan55(t,order_id);
 END LOOP;
 FOR r IN SELECT h.retur_peristiwa_id id FROM lajur.refund_penjualan47 h WHERE(h.perusahaan_id,h.peristiwa_id)=(t,p_event)AND h.retur_peristiwa_id IS NOT NULL
  UNION SELECT p_event WHERE e.jenis='retur' LOOP PERFORM lajur._validasi_kredit_retur55(t,r.id);END LOOP;
 IF e.jenis='tagihan'THEN PERFORM lajur._validasi_komposisi_penjualan55(t,p_event);END IF;
END $$;

-- Later legacy writes must not evade the current aggregate invariants simply
-- because their original module predates the financial lifecycle package.
CREATE FUNCTION lajur.jaga_kapasitas_pesanan55()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE row_data jsonb:=to_jsonb(NEW);t uuid:=(row_data->>'perusahaan_id')::uuid;order_id uuid;tenant uuid;BEGIN
 SELECT perusahaan_id INTO STRICT tenant FROM lajur._konteks_pemesanan44();
 IF tenant IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan pengaman kapasitas pesanan tidak sah';END IF;
 order_id:=CASE WHEN TG_TABLE_NAME='versi_pemesanan44'THEN(row_data->>'akar_id')::uuid ELSE(row_data->>'pesanan_id')::uuid END;
 PERFORM lajur._validasi_kapasitas_pesanan55(t,order_id);RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER kapasitas_penjualan55 AFTER INSERT ON lajur.versi_pemesanan44 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_kapasitas_pesanan55();
CREATE CONSTRAINT TRIGGER kapasitas_penjualan55 AFTER INSERT ON lajur.versi_dp_pemesanan45 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_kapasitas_pesanan55();
CREATE CONSTRAINT TRIGGER kapasitas_penjualan55 AFTER INSERT ON lajur.versi_pengiriman46 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_kapasitas_pesanan55();

DO $private55$ DECLARE p record;BEGIN
 FOR p IN SELECT oid::regprocedure sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname IN('_set_keuangan_penjualan55','_detail_uang_muka55',
 '_detail_alokasi_penjualan55','_detail_refund_penjualan55','_kontrak_keuangan_penjualan55','_validasi_registry_dana55','_validasi_komposisi_penjualan55',
 '_validasi_sumber_dana55','_validasi_kredit_retur55','_validasi_kapasitas_pesanan55','_validasi_kapasitas_peristiwa55','jaga_kapasitas_pesanan55')LOOP
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor',p.sig);
 END LOOP;
END $private55$;

-- Private registry read contract for owner-side discovery and rollback QA.
-- No application permission is added here. Release ACL remains a later gate.
CREATE FUNCTION lajur.registri_penjualan55()RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT jsonb_object_agg(versi,sha256 ORDER BY versi)FROM lajur.migrasi_modul WHERE versi=ANY(ARRAY[
 '0047_penjualan_fondasi','0048_tagihan_barang','0049_penyelesaian_penjualan','0050_koreksi_retur_penjualan',
 '0051_penjualan_kontrak','0052_penjualan_proof','0053_penjualan_baca','0054_pengiriman_pajak','0055_penjualan_keuangan_proof']);
$$;
REVOKE ALL ON FUNCTION lajur.registri_penjualan55()FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
