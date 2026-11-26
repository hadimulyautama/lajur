-- Receipt corrections preserve source journals and use the original receipt date.
CREATE TABLE lajur.koreksi_penerimaan_jasa (
 perusahaan_id uuid NOT NULL,faktur_id uuid NOT NULL,id uuid NOT NULL,
 akar_id uuid NOT NULL,asal_id uuid NOT NULL,pengganti_id uuid NOT NULL,pembalik_id uuid NOT NULL,
 versi integer NOT NULL CHECK(versi>=2),pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 permintaan_id uuid NOT NULL,payload jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,asal_id),UNIQUE(perusahaan_id,pengganti_id),
 UNIQUE(perusahaan_id,pembalik_id),UNIQUE(perusahaan_id,permintaan_id),
 CHECK(asal_id<>pengganti_id AND pembalik_id<>pengganti_id AND pembalik_id<>asal_id),
 FOREIGN KEY(perusahaan_id,faktur_id) REFERENCES lajur.faktur_jasa(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.terima_faktur_jasa(perusahaan_id,jurnal_id),
 FOREIGN KEY(perusahaan_id,asal_id) REFERENCES lajur.terima_faktur_jasa(perusahaan_id,jurnal_id),
 FOREIGN KEY(perusahaan_id,pengganti_id) REFERENCES lajur.terima_faktur_jasa(perusahaan_id,jurnal_id),
 FOREIGN KEY(pembalik_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id)
);
CREATE TABLE lajur.reservasi_koreksi_penerimaan (
 perusahaan_id uuid NOT NULL,koreksi_id uuid NOT NULL,permintaan_id uuid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN ('induk','balik','ganti')),
 PRIMARY KEY(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,koreksi_id,jenis),
 FOREIGN KEY(perusahaan_id,koreksi_id) REFERENCES lajur.koreksi_penerimaan_jasa(perusahaan_id,id)
);
DO $scope$
DECLARE n text;
BEGIN
 FOREACH n IN ARRAY ARRAY['koreksi_penerimaan_jasa','reservasi_koreksi_penerimaan'] LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
 END LOOP;
END $scope$;
CREATE VIEW lajur.peristiwa_penerimaan_jasa WITH(security_barrier=true) AS
 SELECT perusahaan_id,faktur_id,jurnal_id,tanggal,akun_kas,jumlah,pengguna_id FROM lajur.terima_faktur_jasa
 WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
 UNION ALL
 SELECT k.perusahaan_id,k.faktur_id,k.pembalik_id,r.tanggal,r.akun_kas,-r.jumlah,k.pengguna_id
 FROM lajur.koreksi_penerimaan_jasa k JOIN lajur.terima_faktur_jasa r
 ON (r.perusahaan_id,r.jurnal_id)=(k.perusahaan_id,k.asal_id)
 WHERE k.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks());

CREATE FUNCTION lajur.snapshot_koreksi_penerimaan(p_faktur uuid,p_asal uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid; f lajur.faktur_jasa%ROWTYPE; r lajur.terima_faktur_jasa%ROWTYPE; events jsonb; prev lajur.koreksi_penerimaan_jasa%ROWTYPE;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 SELECT * INTO f FROM lajur.faktur_jasa WHERE (perusahaan_id,id)=(t,p_faktur);
 SELECT * INTO r FROM lajur.terima_faktur_jasa WHERE (perusahaan_id,faktur_id,jurnal_id)=(t,p_faktur,p_asal);
 IF f.jurnal_id IS NULL OR r.jurnal_id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penerimaan tidak tersedia'; END IF;
 IF EXISTS(SELECT FROM lajur.koreksi_penerimaan_jasa WHERE (perusahaan_id,asal_id)=(t,p_asal))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penerimaan sudah dikoreksi; buka versi terbaru di riwayat'; END IF;
 SELECT * INTO prev FROM lajur.koreksi_penerimaan_jasa WHERE (perusahaan_id,pengganti_id)=(t,p_asal);
 SELECT jsonb_agg(to_jsonb(e) ORDER BY e.jurnal_id) INTO events FROM lajur.peristiwa_penerimaan_jasa e
 WHERE (e.perusahaan_id,e.faktur_id)=(t,p_faktur);
 RETURN jsonb_build_object('perusahaan',t,'faktur',p_faktur,'jurnal_faktur',f.jurnal_id,'total',f.total,
  'piutang',f.akun_piutang,'asal',p_asal,'akar',coalesce(prev.akar_id,p_asal),
  'versi',coalesce(prev.versi,1),'tanggal',r.tanggal,'rekening',r.akun_kas,'jumlah',r.jumlah,'peristiwa',events);
END $$;
CREATE FUNCTION lajur.kunci_anak_koreksi_penerimaan(p_key uuid,p_jenis text) RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur/koreksi-penerimaan/v1/'||p_key::text||'/'||p_jenis)::uuid
$$;
CREATE FUNCTION lajur.cek_kunci_koreksi_penerimaan(p_tenant uuid,p_keys uuid[]) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF EXISTS(SELECT FROM lajur.reservasi_koreksi_penerimaan WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan untuk koreksi penerimaan'; END IF;
END $$;
CREATE FUNCTION lajur.koreksi_penerimaan_jasa(p_faktur uuid,p_asal uuid,p_key uuid,p_fingerprint text,p_bank text,p_jumlah bigint,p_catatan text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid; a uuid; isi jsonb; receipt lajur.koreksi_penerimaan_jasa%ROWTYPE; snap jsonb; k uuid;
 keys uuid[]; event uuid:=gen_random_uuid(); rev uuid; replacement uuid; draft uuid:=gen_random_uuid(); lines jsonb; paid numeric; h integer;
BEGIN
 IF p_faktur IS NULL OR p_asal IS NULL OR p_key IS NULL OR p_fingerprint IS NULL OR p_fingerprint!~'^[0-9a-f]{64}$'
 OR p_bank IS NULL OR p_jumlah IS NULL OR p_jumlah NOT BETWEEN 1 AND 100000000000000
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, rekening atau nominal koreksi tidak valid'; END IF;
 p_catatan:=btrim(coalesce(p_catatan,''));
 IF char_length(p_catatan)>240 OR p_catatan~'[[:cntrl:]]'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Catatan maksimal 240 karakter tanpa karakter kontrol'; END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 isi:=jsonb_build_object('faktur',p_faktur,'asal',p_asal,'fingerprint',p_fingerprint,'rekening',p_bank,'jumlah',p_jumlah,'catatan',p_catatan);
 SELECT * INTO receipt FROM lajur.koreksi_penerimaan_jasa WHERE (perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF (receipt.pengguna_id,receipt.payload) IS DISTINCT FROM (a,isi)
  THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan untuk koreksi lain'; END IF;
  RETURN receipt.pengganti_id;
 END IF;
 keys:=ARRAY[p_key,lajur.kunci_anak_koreksi_penerimaan(p_key,'balik'),lajur.kunci_anak_koreksi_penerimaan(p_key,'ganti')];
 IF (SELECT count(DISTINCT x) FROM unnest(keys) x)<>3 THEN RAISE EXCEPTION 'Kunci koreksi tidak unik'; END IF;
 -- Lock REQUESTs before the namespace guard so concurrent completed replay can return.
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off'
 OR EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted AND objsubid=2 AND classid IN (7146072,7146081))
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi memerlukan transaksi READ COMMITTED baru'; END IF;
 FOR h IN SELECT DISTINCT hashtext(t::text||'/'||x::text) n FROM unnest(keys) x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146071,h);
 END LOOP;
 -- A same-key concurrent submission may have committed while we waited.
 SELECT * INTO receipt FROM lajur.koreksi_penerimaan_jasa WHERE (perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF (receipt.pengguna_id,receipt.payload) IS DISTINCT FROM (a,isi) THEN RAISE EXCEPTION 'Permintaan sudah digunakan'; END IF;
  RETURN receipt.pengganti_id;
 END IF;
 PERFORM lajur.kunci_request_biaya(t,keys);
 FOREACH k IN ARRAY keys LOOP
  PERFORM lajur.cek_request_baru_biaya(t,k);
  IF EXISTS(SELECT FROM lajur.audit_faktur_jasa WHERE (perusahaan_id,permintaan_id)=(t,k))
  OR EXISTS(SELECT FROM lajur.audit_biaya_terutang WHERE (perusahaan_id,permintaan_id)=(t,k))
  THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan untuk tindakan lain'; END IF;
 END LOOP;
 PERFORM pg_advisory_xact_lock(7146072,hashtext(t::text||'/'||p_faktur::text));
 PERFORM 1 FROM lajur.faktur_jasa WHERE (perusahaan_id,id)=(t,p_faktur) FOR UPDATE;
 snap:=lajur.snapshot_koreksi_penerimaan(p_faktur,p_asal);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fingerprint
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penerimaan faktur berubah; tinjau dampak terbaru'; END IF;
 SELECT coalesce(sum(jumlah),0) INTO paid FROM lajur.peristiwa_penerimaan_jasa WHERE (perusahaan_id,faktur_id)=(t,p_faktur);
 IF paid-(snap->>'jumlah')::bigint+p_jumlah>(snap->>'total')::bigint
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Nominal koreksi melebihi kapasitas faktur'; END IF;
 IF NOT lajur.akun_biaya_terutang_sesuai(t,p_bank,'kas') OR p_bank=snap->>'piutang'
 OR NOT lajur.akun_faktur_jasa(t,snap->>'piutang','piutang')
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih rekening kas/bank dan akun piutang aktif yang sah'; END IF;
 IF (p_bank,p_jumlah)=(snap->>'rekening',(snap->>'jumlah')::bigint)
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Rekening dan nominal belum berubah'; END IF;
 SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',kredit,'kredit',debit) ORDER BY urutan) INTO lines
 FROM lajur.baris_jurnal WHERE (perusahaan_id,jurnal_id)=(t,p_asal);
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
 VALUES(draft,t,a,'Pembalik koreksi penerimaan',lines);
 rev:=lajur.posting_draf(draft,1,(snap->>'tanggal')::date,keys[2]);
 replacement:=lajur.jurnal_biaya_terutang(t,a,keys[3],(snap->>'tanggal')::date,'Pengganti penerimaan',p_bank,snap->>'piutang',p_jumlah);
 INSERT INTO lajur.terima_faktur_jasa VALUES(t,p_faktur,replacement,(snap->>'tanggal')::date,p_bank,p_jumlah,a);
 INSERT INTO lajur.koreksi_penerimaan_jasa VALUES(t,p_faktur,event,(snap->>'akar')::uuid,p_asal,replacement,rev,
  (snap->>'versi')::integer+1,a,p_key,isi,clock_timestamp());
 INSERT INTO lajur.reservasi_koreksi_penerimaan VALUES(t,event,keys[1],'induk'),(t,event,keys[2],'balik'),(t,event,keys[3],'ganti');
 RETURN replacement;
END $$;

CREATE FUNCTION lajur.jaga_koreksi_penerimaan() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE k lajur.koreksi_penerimaan_jasa%ROWTYPE; r lajur.terima_faktur_jasa%ROWTYPE; n lajur.terima_faktur_jasa%ROWTYPE;
 f lajur.faktur_jasa%ROWTYPE; prev lajur.koreksi_penerimaan_jasa%ROWTYPE; mirrored jsonb; actual jsonb; event uuid;
BEGIN
 IF TG_TABLE_NAME='koreksi_penerimaan_jasa' THEN event:=NEW.id; ELSE event:=NEW.koreksi_id; END IF;
 SELECT * INTO STRICT k FROM lajur.koreksi_penerimaan_jasa WHERE (perusahaan_id,id)=(NEW.perusahaan_id,event);
 SELECT * INTO STRICT r FROM lajur.terima_faktur_jasa WHERE (perusahaan_id,jurnal_id)=(k.perusahaan_id,k.asal_id);
 SELECT * INTO STRICT n FROM lajur.terima_faktur_jasa WHERE (perusahaan_id,jurnal_id)=(k.perusahaan_id,k.pengganti_id);
 SELECT * INTO STRICT f FROM lajur.faktur_jasa WHERE (perusahaan_id,id)=(k.perusahaan_id,k.faktur_id);
 SELECT * INTO prev FROM lajur.koreksi_penerimaan_jasa WHERE (perusahaan_id,pengganti_id)=(k.perusahaan_id,k.asal_id);
 IF (r.faktur_id,n.faktur_id,n.tanggal,n.pengguna_id,k.akar_id,k.versi) IS DISTINCT FROM
 (k.faktur_id,k.faktur_id,r.tanggal,k.pengguna_id,coalesce(prev.akar_id,k.asal_id),coalesce(prev.versi,1)+1)
 OR k.payload->>'rekening' IS DISTINCT FROM n.akun_kas OR (k.payload->>'jumlah')::bigint IS DISTINCT FROM n.jumlah
 OR (SELECT count(*) FROM lajur.reservasi_koreksi_penerimaan WHERE (perusahaan_id,koreksi_id)=(k.perusahaan_id,k.id))<>3
 OR NOT EXISTS(SELECT FROM lajur.reservasi_koreksi_penerimaan WHERE (perusahaan_id,koreksi_id,jenis,permintaan_id)=(k.perusahaan_id,k.id,'induk',k.permintaan_id))
 OR NOT EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.reservasi_koreksi_penerimaan q ON (q.perusahaan_id,q.permintaan_id)=(j.perusahaan_id,j.permintaan_id)
 WHERE (j.perusahaan_id,j.id,j.tanggal,q.koreksi_id,q.jenis)=(k.perusahaan_id,k.pembalik_id,r.tanggal,k.id,'balik'))
 OR NOT EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.reservasi_koreksi_penerimaan q ON (q.perusahaan_id,q.permintaan_id)=(j.perusahaan_id,j.permintaan_id)
 WHERE (j.perusahaan_id,j.id,j.tanggal,q.koreksi_id,q.jenis)=(k.perusahaan_id,k.pengganti_id,r.tanggal,k.id,'ganti'))
 THEN RAISE EXCEPTION 'Konteks koreksi penerimaan tidak lengkap'; END IF;
 SELECT jsonb_agg(jsonb_build_array(akun,kredit,debit) ORDER BY urutan) INTO mirrored FROM lajur.baris_jurnal WHERE (perusahaan_id,jurnal_id)=(k.perusahaan_id,k.asal_id);
 SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit) ORDER BY urutan) INTO actual FROM lajur.baris_jurnal WHERE (perusahaan_id,jurnal_id)=(k.perusahaan_id,k.pembalik_id);
 IF mirrored IS DISTINCT FROM actual THEN RAISE EXCEPTION 'Jurnal pembalik penerimaan tidak cocok'; END IF;
 SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit) ORDER BY urutan) INTO actual FROM lajur.baris_jurnal WHERE (perusahaan_id,jurnal_id)=(k.perusahaan_id,k.pengganti_id);
 IF actual IS DISTINCT FROM jsonb_build_array(jsonb_build_array(n.akun_kas,n.jumlah,0),jsonb_build_array(f.akun_piutang,0,n.jumlah))
 THEN RAISE EXCEPTION 'Jurnal pengganti penerimaan tidak cocok'; END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER koreksi_lengkap AFTER INSERT ON lajur.koreksi_penerimaan_jasa
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_koreksi_penerimaan();
CREATE CONSTRAINT TRIGGER reservasi_lengkap AFTER INSERT ON lajur.reservasi_koreksi_penerimaan
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_koreksi_penerimaan();
REVOKE ALL ON lajur.koreksi_penerimaan_jasa,lajur.reservasi_koreksi_penerimaan,lajur.peristiwa_penerimaan_jasa FROM PUBLIC;
GRANT SELECT ON lajur.koreksi_penerimaan_jasa,lajur.reservasi_koreksi_penerimaan,lajur.peristiwa_penerimaan_jasa TO lajur_pilot_a,lajur_pilot_b;
REVOKE ALL ON FUNCTION lajur.snapshot_koreksi_penerimaan(uuid,uuid),
 lajur.koreksi_penerimaan_jasa(uuid,uuid,uuid,text,text,bigint,text),
 lajur.kunci_anak_koreksi_penerimaan(uuid,text),lajur.cek_kunci_koreksi_penerimaan(uuid,uuid[]),lajur.jaga_koreksi_penerimaan() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.snapshot_koreksi_penerimaan(uuid,uuid),lajur.koreksi_penerimaan_jasa(uuid,uuid,uuid,text,text,bigint,text) TO lajur_pilot_a,lajur_pilot_b;

CREATE OR REPLACE FUNCTION lajur.kunci_request_biaya(p_tenant uuid,p_keys uuid[]) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h integer;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Perubahan memerlukan READ COMMITTED yang dapat menulis'; END IF;
 IF p_tenant IS NULL OR p_keys IS NULL OR array_length(p_keys,1) IS NULL OR array_position(p_keys,NULL) IS NOT NULL
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan tidak tersedia'; END IF;
 FOR h IN SELECT DISTINCT hashtext(p_tenant::text||'/'||x::text) n FROM unnest(p_keys) x ORDER BY n LOOP
  IF EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted
    AND objsubid=2 AND classid IN (7146072,7146081)) AND NOT EXISTS(
    SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted
    AND objsubid=2 AND classid=7146071 AND objid=((h::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')
  THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci seluruh permintaan harus diambil sebelum dokumen'; END IF;
 END LOOP;
 FOR h IN SELECT DISTINCT hashtext(p_tenant::text||'/'||x::text) n FROM unnest(p_keys) x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146071,h);
 END LOOP;
 PERFORM lajur.cek_kunci_hapus_biaya(p_tenant,p_keys);
 PERFORM lajur.cek_kunci_koreksi_penerimaan(p_tenant,p_keys);
END $$;


CREATE OR REPLACE FUNCTION lajur.terima_faktur_jasa(id_faktur uuid,kunci uuid,hari date,kas_code text,amount bigint)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid; a uuid; replay uuid; f lajur.faktur_jasa%ROWTYPE; total_receipts numeric; j uuid;
        input_data jsonb:=jsonb_build_array(hari,kas_code,amount);
BEGIN
 SELECT auth.perusahaan_id,auth.pengguna_id INTO STRICT t,a FROM lajur.kunci_biaya_terutang(id_faktur,kunci) auth;
 replay:=lajur.hasil_faktur_jasa(t,a,id_faktur,kunci,'terima',input_data);
 IF replay IS NOT NULL THEN RETURN replay; END IF;
 SELECT * INTO f FROM lajur.faktur_jasa x WHERE (x.perusahaan_id,x.id)=(t,id_faktur) FOR UPDATE;
 IF NOT FOUND OR f.jurnal_id IS NULL THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Faktur terposting tidak tersedia';
 END IF;
 IF hari IS NULL OR NOT isfinite(hari) OR hari<f.tanggal OR amount IS NULL OR amount NOT BETWEEN 1 AND 100000000000000
     OR kas_code=f.akun_piutang OR NOT lajur.akun_biaya_terutang_sesuai(t,kas_code,'kas') OR NOT lajur.akun_faktur_jasa(t,f.akun_piutang,'piutang') THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal, jumlah atau rekening penerimaan tidak valid';
 END IF;
 SELECT coalesce(sum(r.jumlah),0) INTO total_receipts FROM lajur.peristiwa_penerimaan_jasa r WHERE (r.perusahaan_id,r.faktur_id)=(t,id_faktur);
 IF amount+total_receipts>f.total THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penerimaan melebihi sisa piutang'; END IF;
 j:=lajur.jurnal_biaya_terutang(t,a,kunci,hari,'Penerimaan · '||f.nomor,kas_code,f.akun_piutang,amount);
 INSERT INTO lajur.terima_faktur_jasa VALUES(t,id_faktur,j,hari,kas_code,amount,a);
 INSERT INTO lajur.audit_faktur_jasa(perusahaan_id,faktur_id,permintaan_id,pengguna_id,aksi,payload,hasil_id)
    VALUES(t,id_faktur,kunci,a,'terima',input_data,j);
 RETURN j;
END $$;


SET LOCAL ROLE postgres;
ALTER FUNCTION lajur.kunci_biaya_terutang(uuid,uuid) SET lajur.penerimaan_reader_required='1';
SET LOCAL ROLE lajur_pilot_owner;
