-- New goods scope supplies facts; the existing65 writer posts all financial legs.
ALTER FUNCTION lajur._kejadian_pengadaan65(text,uuid,uuid)RENAME TO _kejadian_pengadaan_inti69_70;
REVOKE ALL ON FUNCTION lajur._kejadian_pengadaan_inti69_70(text,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur._kejadian_pengadaan65(p_scope text,p_t uuid,p_root uuid)
RETURNS TABLE(id uuid,jenis text,asal_id uuid,dp_id uuid,tanggal date,jumlah bigint,bisnis text,jurnal_id uuid,snapshot jsonb,payload jsonb)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$BEGIN
 IF p_scope='dokumen_barang'AND lajur._tujuan_dokumen_pengadaan67(p_t,p_root)<>'stok'THEN RAISE NO_DATA_FOUND;END IF;
 RETURN QUERY SELECT *FROM lajur._kejadian_pengadaan_inti69_70(CASE p_scope WHEN'dokumen_barang'THEN'dokumen'ELSE p_scope END,p_t,p_root);
END $$;
REVOKE ALL ON FUNCTION lajur._kejadian_pengadaan65(text,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

ALTER FUNCTION lajur._saldo_pengadaan65(text,uuid,uuid)RENAME TO _saldo_pengadaan_inti69_70;
REVOKE ALL ON FUNCTION lajur._saldo_pengadaan_inti69_70(text,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur._saldo_pengadaan65(p_scope text,p_t uuid,p_root uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$BEGIN
 IF p_scope='dokumen_barang'OR(p_scope='dokumen'AND lajur._tujuan_dokumen_pengadaan67(p_t,p_root)='stok')THEN
  RETURN lajur._saldo_barang_uang70(p_t,p_root);END IF;
 RETURN lajur._saldo_pengadaan_inti69_70(p_scope,p_t,p_root);
END $$;
REVOKE ALL ON FUNCTION lajur._saldo_pengadaan65(text,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_uang_barang70(p_root uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;h lajur.dokumen_pembelian65%ROWTYPE;
 src lajur.peristiwa_pembelian_aset65%ROWTYPE;dp lajur.peristiwa_pembelian_aset65%ROWTYPE;
 bridge lajur.versi_uang_muka70%ROWTYPE;pool record;invoice jsonb;balance jsonb;periods jsonb;
 allowed text[];k text;day date;n bigint;business text;debit text;credit text;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_root IS NULL OR p_event IS NULL OR p_root=p_event OR p_aksi IS NULL OR p_aksi NOT IN('dp','alokasi','balik')
 OR jsonb_typeof(p_data)IS DISTINCT FROM'object'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tindakan uang muka/alokasi tidak sesuai';END IF;
 SELECT *INTO STRICT h FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id,jenis)=(t,p_root,'pesanan');
 SELECT *INTO STRICT v FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_root)ORDER BY revisi DESC LIMIT 1;
 IF v.status<>'disetujui'OR lajur._tujuan_dokumen_pengadaan67(t,p_root)<>'stok'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan Pemesanan Pembelian barang yang aktif';END IF;
 IF NOT EXISTS(SELECT FROM lajur.kontak WHERE(perusahaan_id,id)=(t,v.pemasok_id)AND aktif AND'pemasok'=ANY(tipe))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok tidak aktif';END IF;
 allowed:=CASE p_aksi WHEN'dp'THEN ARRAY['tanggal','jumlah','akun_kas','akun_dp','bukti']
 WHEN'alokasi'THEN ARRAY['tanggal','jumlah','bukti','dp_sumber','tagihan','tagihan_versi']ELSE ARRAY['bukti']END;
 IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom uang muka/alokasi tidak sesuai';END IF;
 FOREACH k IN ARRAY allowed LOOP
  IF jsonb_typeof(p_data->k)IS DISTINCT FROM'string'OR length(p_data->>k)>240 OR(p_data->>k)~'[[:cntrl:]]'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian uang muka harus berupa teks yang sah';END IF;
 END LOOP;
 business:=btrim(p_data->>'bukti');IF business=''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Referensi kejadian wajib';END IF;
 balance:=lajur._saldo_barang_uang70(t,p_root);
 IF p_aksi='balik'THEN
  SELECT *INTO STRICT src FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,id)=(t,p_root,p_asal);
  SELECT *INTO STRICT bridge FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,posting_event)=(t,src.id);
  IF src.jenis NOT IN('dp','alokasi')OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,asal_id)=(t,src.id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber bukan uang muka/alokasi aktif';END IF;
  IF src.jenis='dp'THEN
   SELECT *INTO STRICT pool FROM lajur._sisa_dp_event70(t,src.id);
   IF pool.terpakai<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP masih terpakai; hapus atau koreksi alokasi dahulu';END IF;
  ELSE
   invoice:=lajur._sumber_invoice_uang70(t,bridge.tagihan_id,bridge.tagihan_versi);
  END IF;
  day:=src.tanggal;n:=src.jumlah;debit:=src.snapshot->>'kredit';credit:=src.snapshot->>'debit';
 ELSE
  IF p_asal IS NOT NULL OR p_data->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p_data->>'jumlah'!~'^[1-9][0-9]{0,14}$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal dan nilai minor harus eksplisit';END IF;
  day:=(p_data->>'tanggal')::date;n:=(p_data->>'jumlah')::bigint;
  IF p_aksi='dp'THEN
   debit:=p_data->>'akun_dp';credit:=p_data->>'akun_kas';
   IF NOT lajur._akun_aset_nonkas62(t,debit)OR NOT lajur.akun_biaya_terutang_sesuai(t,credit,'kas')THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun uang muka dan kas/bank aktif yang sah';END IF;
  ELSE
   SELECT *INTO STRICT dp FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,id,jenis)=(t,p_root,(p_data->>'dp_sumber')::uuid,'dp');
   PERFORM 1 FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,posting_event,jenis)=(t,dp.id,'advance');IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
   SELECT *INTO STRICT pool FROM lajur._sisa_dp_event70(t,dp.id);
   invoice:=lajur._sumber_invoice_uang70(t,(p_data->>'tagihan')::uuid,(p_data->>'tagihan_versi')::uuid);
   IF(invoice->>'order_id')::uuid<>p_root OR(invoice->>'supplier_id')::uuid<>v.pemasok_id
   OR(invoice->>'order_version_id')::uuid<>v.id THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan harus dari versi Pesanan dan pemasok yang sama';END IF;
   n:=lajur._batas_alokasi_uang70(n,pool.sisa,(invoice->>'remaining_minor')::numeric);
   IF day<dp.tanggal OR day<(invoice->>'date')::date THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal alokasi mendahului DP atau tagihan';END IF;
   debit:=invoice->>'payable_account';credit:=dp.snapshot->>'debit';
   IF NOT lajur.akun_biaya_terutang_sesuai(t,debit,'utang')OR NOT lajur._akun_aset_nonkas62(t,credit)THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun utang atau uang muka asal tidak aktif';END IF;
  END IF;
 END IF;
 IF n IS NULL OR n NOT BETWEEN 1 AND 100000000000000 OR day IS NULL OR NOT isfinite(day)OR day>(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date OR day<v.tanggal THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau nominal pengadaan tidak sah';END IF;
 periods:=lajur._periode_penerimaan68(t,day);
 IF debit IS NULL OR credit IS NULL OR debit=credit THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pemetaan jurnal pengadaan tidak sesuai';END IF;
 RETURN jsonb_build_object('dokumen',p_root,'versi_dokumen',v.id,'revisi_dokumen',v.revisi,'sumber',v.snapshot,'kontrak',70,
  'perusahaan',t,'aktor',a,'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,'tanggal',day,'jumlah',n,'bisnis',business,
  'debit',debit,'kredit',credit,'saldo',balance,'invoice',invoice,
  'sumber_dp',CASE WHEN p_aksi='alokasi'THEN to_jsonb(dp)END,'sumber_pembalik',CASE WHEN p_aksi='balik'THEN to_jsonb(src)END,
  'periode',periods,'histori',balance->>'histori','lingkup_pengadaan','dokumen_barang');
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_uang_barang70(uuid,uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

ALTER FUNCTION lajur._snapshot_uang_muka_pengadaan65(text,uuid,uuid,text,jsonb,uuid)RENAME TO _snapshot_uang_muka_inti69_70;
REVOKE ALL ON FUNCTION lajur._snapshot_uang_muka_inti69_70(text,uuid,uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur._snapshot_uang_muka_pengadaan65(p_scope text,p_root uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$BEGIN
 IF p_scope='dokumen_barang'THEN RETURN lajur._snapshot_uang_barang70(p_root,p_event,p_aksi,p_data,p_asal);END IF;
 RETURN lajur._snapshot_uang_muka_inti69_70(p_scope,p_root,p_event,p_aksi,p_data,p_asal);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_uang_muka_pengadaan65(text,uuid,uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

ALTER FUNCTION lajur._sumber_tagihan_pembelian65(uuid,uuid)RENAME TO _sumber_tagihan_inti69_70;
REVOKE ALL ON FUNCTION lajur._sumber_tagihan_inti69_70(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur._sumber_tagihan_pembelian65(p_t uuid,p_tagihan uuid)
RETURNS TABLE(id uuid,akar_id uuid,nomor text,total bigint,tanggal date,akun_utang text,snapshot jsonb,alokasi_dp bigint)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE h record;allocation record;BEGIN
 SELECT *INTO STRICT h FROM lajur._sumber_tagihan_inti69_70(p_t,p_tagihan);
 IF NOT EXISTS(SELECT FROM lajur.dokumen_penyelesaian69 d WHERE(d.perusahaan_id,d.id,d.jenis)=(p_t,p_tagihan,'invoice'))THEN
  RETURN QUERY SELECT h.id,h.akar_id,h.nomor,h.total,h.tanggal,h.akun_utang,h.snapshot,h.alokasi_dp;RETURN;END IF;
 SELECT *INTO STRICT allocation FROM lajur._alokasi_tagihan70(p_t,p_tagihan);
 RETURN QUERY SELECT h.id,h.akar_id,h.nomor,h.total,h.tanggal,h.akun_utang,
  jsonb_set(h.snapshot,'{sumber_tagihan65}',h.snapshot->'sumber_tagihan65'||jsonb_build_object('alokasi_dp',allocation.jumlah,'histori_alokasi',allocation.histori)),allocation.jumlah;
END $$;
REVOKE ALL ON FUNCTION lajur._sumber_tagihan_pembelian65(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

ALTER FUNCTION lajur._ringkasan_penyelesaian69(uuid,uuid,date)RENAME TO _ringkasan_penyelesaian_inti69_70;
REVOKE ALL ON FUNCTION lajur._ringkasan_penyelesaian_inti69_70(uuid,uuid,date)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur._ringkasan_penyelesaian69(t uuid,doc uuid,cutoff date DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE s jsonb;allocated record;remaining numeric;BEGIN
 s:=lajur._ringkasan_penyelesaian_inti69_70(t,doc,cutoff);
 IF s->>'origin'='receipt'AND s->>'kind'='invoice'AND s->>'status'='active'THEN
  SELECT *INTO STRICT allocated FROM lajur._alokasi_tagihan70(t,doc,cutoff);
  remaining:=(s->>'remaining_minor')::numeric-allocated.jumlah;
  IF remaining<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sisa tagihan tidak dapat direkonsiliasi';END IF;
  s:=jsonb_set(s,'{remaining_minor}',to_jsonb(remaining::bigint::text));
 END IF;
 RETURN s;
END $$;
REVOKE ALL ON FUNCTION lajur._ringkasan_penyelesaian69(uuid,uuid,date)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

ALTER FUNCTION lajur._snapshot_penyelesaian69(jsonb)RENAME TO _snapshot_penyelesaian_inti69_70;
REVOKE ALL ON FUNCTION lajur._snapshot_penyelesaian_inti69_70(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur._snapshot_penyelesaian69(p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE p jsonb;t uuid;BEGIN
 p:=lajur._perintah_penyelesaian69(p_raw);SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();
 IF p->>'kind'='invoice'AND p->>'action'<>'create'AND EXISTS(
  SELECT FROM lajur.versi_uang_muka70 WHERE(perusahaan_id,tagihan_id)=(t,(p->>'document_id')::uuid))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan memiliki riwayat alokasi DP. Koreksi alokasi tidak memindahkan riwayat ke tagihan lain';END IF;
 RETURN lajur._snapshot_penyelesaian_inti69_70(p);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_penyelesaian69(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- The same account-role lock as62 serializes the first goods DP with profile
-- creation. Retain historical DP accounts so cutoff reconciliation stays valid.
CREATE FUNCTION lajur._jaga_kontrol_persediaan_uang70()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 PERFORM pg_advisory_xact_lock(7146099,hashtext(NEW.perusahaan_id::text||'/'||NEW.akun_persediaan));
 IF EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 e
  WHERE e.perusahaan_id=NEW.perusahaan_id AND e.jenis='dp'AND e.snapshot->>'lingkup_pengadaan'='dokumen_barang'
  AND e.snapshot->>'debit'=NEW.akun_persediaan)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun uang muka pemasok tidak boleh menjadi kontrol persediaan';END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_kontrol_persediaan_uang70()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE TRIGGER jaga_kontrol_uang70 BEFORE INSERT OR UPDATE OF akun_persediaan ON lajur.profil_persediaan
 FOR EACH ROW EXECUTE FUNCTION lajur._jaga_kontrol_persediaan_uang70();
