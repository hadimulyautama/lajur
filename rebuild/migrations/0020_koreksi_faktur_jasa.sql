-- Invoice corrections are immutable successors. Receipt-bearing chains are excluded.
CREATE TABLE lajur.koreksi_faktur_jasa (
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,akar_id uuid NOT NULL,asal_id uuid NOT NULL,pengganti_id uuid NOT NULL,
 pembalik_id uuid NOT NULL,versi integer NOT NULL CHECK(versi>=2),
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),permintaan_id uuid NOT NULL,payload jsonb NOT NULL,
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,asal_id),UNIQUE(perusahaan_id,pengganti_id),
 UNIQUE(perusahaan_id,pembalik_id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,akar_id,versi),
 CHECK(asal_id<>pengganti_id),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.faktur_jasa(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id) REFERENCES lajur.faktur_jasa(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pengganti_id) REFERENCES lajur.faktur_jasa(perusahaan_id,id),
 FOREIGN KEY(pembalik_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id)
);
CREATE TABLE lajur.reservasi_koreksi_faktur (
 perusahaan_id uuid NOT NULL,koreksi_id uuid NOT NULL,permintaan_id uuid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('induk','balik','simpan','posting')),
 PRIMARY KEY(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,koreksi_id,jenis),
 FOREIGN KEY(perusahaan_id,koreksi_id) REFERENCES lajur.koreksi_faktur_jasa(perusahaan_id,id)
);
DO $scope$
DECLARE n text;
BEGIN
 FOREACH n IN ARRAY ARRAY['koreksi_faktur_jasa','reservasi_koreksi_faktur'] LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
 END LOOP;
END $scope$;
CREATE VIEW lajur.faktur_jasa_aktif WITH(security_barrier=true) AS
 SELECT f.perusahaan_id,f.id,coalesce(r.nomor,f.nomor) AS nomor,f.pelanggan_id,f.tanggal,f.jatuh_tempo,f.referensi,
 f.item,f.revisi,f.jurnal_id,f.nama_pelanggan,f.akun_piutang,f.total,f.item_final
 FROM lajur.faktur_jasa f LEFT JOIN lajur.koreksi_faktur_jasa k ON(k.perusahaan_id,k.pengganti_id)=(f.perusahaan_id,f.id)
 LEFT JOIN lajur.faktur_jasa r ON(r.perusahaan_id,r.id)=(k.perusahaan_id,k.akar_id)
 WHERE f.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
 AND NOT EXISTS(SELECT FROM lajur.koreksi_faktur_jasa x WHERE(x.perusahaan_id,x.asal_id)=(f.perusahaan_id,f.id));
CREATE VIEW lajur.peristiwa_faktur_jasa WITH(security_barrier=true) AS
 SELECT perusahaan_id,id AS faktur_id,jurnal_id,tanggal,akun_piutang,total AS nilai FROM lajur.faktur_jasa
 WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()) AND jurnal_id IS NOT NULL
 UNION ALL
 SELECT k.perusahaan_id,k.asal_id,k.pembalik_id,f.tanggal,f.akun_piutang,-f.total
 FROM lajur.koreksi_faktur_jasa k JOIN lajur.faktur_jasa f ON(f.perusahaan_id,f.id)=(k.perusahaan_id,k.asal_id)
 WHERE k.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks());

CREATE FUNCTION lajur.akar_faktur(p_tenant uuid,p_id uuid) RETURNS uuid
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT coalesce((SELECT akar_id FROM lajur.koreksi_faktur_jasa WHERE(perusahaan_id,pengganti_id)=(p_tenant,p_id)),p_id)
$$;
CREATE FUNCTION lajur.kunci_akar_faktur(p_tenant uuid,p_root uuid,p_docs uuid[]) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h integer;rh integer:=hashtext(p_tenant::text||'/'||p_root::text);
BEGIN
 IF p_root IS NULL OR p_docs IS NULL OR array_length(p_docs,1) IS NULL OR array_position(p_docs,NULL) IS NOT NULL
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas rantai faktur tidak tersedia'; END IF;
 IF NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted
  AND objsubid=2 AND classid=7146081 AND objid=((rh::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')
  AND EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted AND objsubid=2 AND classid=7146072)
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci akar harus mendahului dokumen'; END IF;
 PERFORM pg_advisory_xact_lock(7146081,rh);
 FOR h IN SELECT DISTINCT hashtext(p_tenant::text||'/'||x::text) n FROM unnest(p_docs) x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146072,h);
 END LOOP;
END $$;
CREATE FUNCTION lajur.kunci_anak_koreksi_faktur(p_key uuid,p_jenis text) RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur/koreksi-faktur/v1/'||p_key::text||'/'||p_jenis)::uuid
$$;
CREATE FUNCTION lajur.cek_kunci_koreksi_faktur(p_tenant uuid,p_keys uuid[]) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF EXISTS(SELECT FROM lajur.reservasi_koreksi_faktur WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan untuk koreksi faktur'; END IF;
END $$;
CREATE FUNCTION lajur.snapshot_koreksi_faktur(p_asal uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;f lajur.faktur_jasa%ROWTYPE;r uuid;v integer;chain jsonb;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 SELECT * INTO f FROM lajur.faktur_jasa WHERE(perusahaan_id,id)=(t,p_asal);
 IF f.jurnal_id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Faktur terbit tidak tersedia'; END IF;
 IF EXISTS(SELECT FROM lajur.koreksi_faktur_jasa WHERE(perusahaan_id,asal_id)=(t,p_asal))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Faktur sudah dikoreksi; buka versi terbaru'; END IF;
 r:=lajur.akar_faktur(t,p_asal);
 IF EXISTS(SELECT FROM lajur.terima_faktur_jasa x WHERE x.perusahaan_id=t AND
  (x.faktur_id=r OR x.faktur_id IN(SELECT pengganti_id FROM lajur.koreksi_faktur_jasa WHERE(perusahaan_id,akar_id)=(t,r))))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi faktur dengan riwayat penerimaan belum didukung; koreksi pembayaran melalui riwayat'; END IF;
 SELECT coalesce(max(versi),1),jsonb_agg(to_jsonb(k) ORDER BY versi) INTO v,chain
 FROM lajur.koreksi_faktur_jasa k WHERE(perusahaan_id,akar_id)=(t,r);
 RETURN jsonb_build_object('perusahaan',t,'akar',r,'asal',p_asal,'versi',v,'faktur',to_jsonb(f),'rantai',chain,
  'periode_terbuka',(SELECT count(*)=1 AND bool_and(p.terbuka) FROM lajur.periode p WHERE p.perusahaan_id=t AND f.tanggal BETWEEN p.awal AND p.akhir));
END $$;
CREATE FUNCTION lajur.koreksi_faktur_jasa(p_asal uuid,p_key uuid,p_fingerprint text,p_master text,p_customer uuid,p_tempo date,p_ref text,p_items jsonb,p_catatan text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;isi jsonb;receipt lajur.koreksi_faktur_jasa%ROWTYPE;snap jsonb;k uuid;h integer;
 keys uuid[];event uuid:=gen_random_uuid();replacement uuid:=gen_random_uuid();draft uuid:=gen_random_uuid();rev uuid;j uuid;lines jsonb;
BEGIN
 IF p_asal IS NULL OR p_key IS NULL OR p_customer IS NULL OR p_fingerprint IS NULL OR p_fingerprint!~'^[0-9a-f]{64}$'
 OR p_master IS NULL OR p_master!~'^[0-9a-f]{64}$'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas koreksi faktur tidak valid'; END IF;
 p_ref:=btrim(p_ref);p_catatan:=btrim(coalesce(p_catatan,''));
 IF char_length(p_catatan)>240 OR p_catatan~'[[:cntrl:]]'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Catatan maksimal 240 karakter tanpa karakter kontrol'; END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 isi:=jsonb_build_object('asal',p_asal,'fingerprint',p_fingerprint,'master',p_master,'pelanggan',p_customer,'jatuh_tempo',p_tempo,'referensi',p_ref,'item',p_items,'catatan',p_catatan);
 SELECT * INTO receipt FROM lajur.koreksi_faktur_jasa WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,isi) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan'; END IF;
  RETURN receipt.pengganti_id;
 END IF;
 keys:=ARRAY[p_key,lajur.kunci_anak_koreksi_faktur(p_key,'balik'),lajur.kunci_anak_koreksi_faktur(p_key,'simpan'),lajur.kunci_anak_koreksi_faktur(p_key,'posting')];
 IF(SELECT count(DISTINCT x) FROM unnest(keys) x)<>4 THEN RAISE EXCEPTION 'Kunci koreksi tidak unik'; END IF;
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off'
 OR EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted AND objsubid=2 AND classid IN(7146072,7146081))
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi memerlukan transaksi READ COMMITTED baru'; END IF;
 FOR h IN SELECT DISTINCT hashtext(t::text||'/'||x::text) n FROM unnest(keys) x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146071,h);
 END LOOP;
 SELECT * INTO receipt FROM lajur.koreksi_faktur_jasa WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,isi) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan'; END IF;
  RETURN receipt.pengganti_id;
 END IF;
 PERFORM lajur.kunci_request_biaya(t,keys);
 FOREACH k IN ARRAY keys LOOP
  PERFORM lajur.cek_request_baru_biaya(t,k);
  IF EXISTS(SELECT FROM lajur.audit_faktur_jasa WHERE(perusahaan_id,permintaan_id)=(t,k))
   OR EXISTS(SELECT FROM lajur.audit_biaya_terutang WHERE(perusahaan_id,permintaan_id)=(t,k))
  THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan untuk transaksi lain'; END IF;
 END LOOP;
 PERFORM lajur.kunci_akar_faktur(t,lajur.akar_faktur(t,p_asal),ARRAY[p_asal,replacement]);
 PERFORM 1 FROM lajur.faktur_jasa WHERE(perusahaan_id,id)=(t,p_asal) FOR UPDATE;
 snap:=lajur.snapshot_koreksi_faktur(p_asal);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fingerprint
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi faktur berubah; tinjau kembali'; END IF;
 -- A contact's receivable mapping has no version in the normal invoice payload.
 -- Bind it to the reviewed proposal and keep the same row locked through posting.
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,p_customer) FOR SHARE;
 IF(SELECT encode(sha256(convert_to(jsonb_build_object('pelanggan',c.id,'revisi',c.revisi,
   'piutang',coalesce(nullif(c.detail->>'akun_piutang',''),'1200'))::text,'UTF8')),'hex')
   FROM lajur.kontak c WHERE(c.perusahaan_id,c.id)=(t,p_customer) AND c.aktif AND 'pelanggan'=ANY(c.tipe)) IS DISTINCT FROM p_master
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pelanggan atau akun piutang berubah; periksa dampak terbaru';END IF;
 IF(p_customer,p_tempo,p_ref,p_items) IS NOT DISTINCT FROM
 ((snap->'faktur'->>'pelanggan_id')::uuid,(snap->'faktur'->>'jatuh_tempo')::date,snap->'faktur'->>'referensi',snap->'faktur'->'item')
 AND NOT EXISTS(SELECT FROM lajur.kontak c WHERE(c.perusahaan_id,c.id)=(t,p_customer) AND
  (c.nama,coalesce(nullif(c.detail->>'akun_piutang',''),'1200')) IS DISTINCT FROM(snap->'faktur'->>'nama_pelanggan',snap->'faktur'->>'akun_piutang'))
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Rincian faktur belum berubah'; END IF;
 SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',kredit,'kredit',debit) ORDER BY urutan) INTO lines
 FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,(snap->'faktur'->>'jurnal_id')::uuid);
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(draft,t,a,'Pembalik koreksi faktur',lines);
 rev:=lajur.posting_draf(draft,1,(snap->'faktur'->>'tanggal')::date,keys[2]);
 PERFORM lajur.simpan_faktur_jasa(replacement,0,keys[3],p_customer,(snap->'faktur'->>'tanggal')::date,p_tempo,p_ref,p_items);
 j:=lajur.posting_faktur_jasa(replacement,1,keys[4]);
 INSERT INTO lajur.koreksi_faktur_jasa VALUES(t,event,(snap->>'akar')::uuid,p_asal,replacement,rev,(snap->>'versi')::integer+1,a,p_key,isi,clock_timestamp());
 INSERT INTO lajur.reservasi_koreksi_faktur VALUES(t,event,keys[1],'induk'),(t,event,keys[2],'balik'),(t,event,keys[3],'simpan'),(t,event,keys[4],'posting');
 RETURN replacement;
END $$;

CREATE FUNCTION lajur.jaga_koreksi_faktur() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE k lajur.koreksi_faktur_jasa%ROWTYPE;f lajur.faktur_jasa%ROWTYPE;n lajur.faktur_jasa%ROWTYPE;
 prev lajur.koreksi_faktur_jasa%ROWTYPE;event uuid;mirrored jsonb;actual jsonb;child uuid;kind text;
BEGIN
 IF TG_TABLE_NAME='koreksi_faktur_jasa' THEN event:=NEW.id;ELSE event:=NEW.koreksi_id;END IF;
 SELECT * INTO STRICT k FROM lajur.koreksi_faktur_jasa WHERE(perusahaan_id,id)=(NEW.perusahaan_id,event);
 SELECT * INTO STRICT f FROM lajur.faktur_jasa WHERE(perusahaan_id,id)=(k.perusahaan_id,k.asal_id);
 SELECT * INTO STRICT n FROM lajur.faktur_jasa WHERE(perusahaan_id,id)=(k.perusahaan_id,k.pengganti_id);
 SELECT * INTO prev FROM lajur.koreksi_faktur_jasa WHERE(perusahaan_id,pengganti_id)=(k.perusahaan_id,k.asal_id);
 IF f.jurnal_id IS NULL OR n.jurnal_id IS NULL OR k.pembalik_id IN(f.jurnal_id,n.jurnal_id)
 OR(k.akar_id,k.versi,n.tanggal) IS DISTINCT FROM(coalesce(prev.akar_id,k.asal_id),coalesce(prev.versi,1)+1,f.tanggal)
 OR(k.payload->>'pelanggan',(k.payload->>'jatuh_tempo')::date,k.payload->>'referensi',k.payload->'item')
 IS DISTINCT FROM(n.pelanggan_id::text,n.jatuh_tempo,n.referensi,n.item)
 OR(SELECT count(*) FROM lajur.reservasi_koreksi_faktur WHERE(perusahaan_id,koreksi_id)=(k.perusahaan_id,k.id))<>4
 THEN RAISE EXCEPTION 'Konteks koreksi faktur tidak lengkap';END IF;
 FOREACH kind IN ARRAY ARRAY['induk','balik','simpan','posting'] LOOP
  child:=CASE WHEN kind='induk' THEN k.permintaan_id ELSE lajur.kunci_anak_koreksi_faktur(k.permintaan_id,kind) END;
  IF NOT EXISTS(SELECT FROM lajur.reservasi_koreksi_faktur WHERE(perusahaan_id,koreksi_id,jenis,permintaan_id)=(k.perusahaan_id,k.id,kind,child))
  THEN RAISE EXCEPTION 'Reservasi koreksi faktur tidak cocok';END IF;
 END LOOP;
 IF NOT EXISTS(SELECT FROM lajur.audit_faktur_jasa WHERE(perusahaan_id,faktur_id,permintaan_id,pengguna_id,aksi,hasil_id)=
 (k.perusahaan_id,k.pengganti_id,lajur.kunci_anak_koreksi_faktur(k.permintaan_id,'simpan'),k.pengguna_id,'draf',k.pengganti_id))
 OR NOT EXISTS(SELECT FROM lajur.audit_faktur_jasa WHERE(perusahaan_id,faktur_id,permintaan_id,pengguna_id,aksi,hasil_id)=
 (k.perusahaan_id,k.pengganti_id,lajur.kunci_anak_koreksi_faktur(k.permintaan_id,'posting'),k.pengguna_id,'posting',n.jurnal_id))
 OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id,permintaan_id,tanggal)=
 (k.perusahaan_id,k.pembalik_id,lajur.kunci_anak_koreksi_faktur(k.permintaan_id,'balik'),f.tanggal))
 THEN RAISE EXCEPTION 'Jurnal atau audit koreksi faktur tidak cocok';END IF;
 SELECT jsonb_agg(jsonb_build_array(akun,kredit,debit) ORDER BY urutan) INTO mirrored FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(k.perusahaan_id,f.jurnal_id);
 SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit) ORDER BY urutan) INTO actual FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(k.perusahaan_id,k.pembalik_id);
 IF mirrored IS DISTINCT FROM actual THEN RAISE EXCEPTION 'Pembalik faktur tidak cocok';END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER koreksi_lengkap AFTER INSERT ON lajur.koreksi_faktur_jasa
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_koreksi_faktur();
CREATE CONSTRAINT TRIGGER reservasi_lengkap AFTER INSERT ON lajur.reservasi_koreksi_faktur
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_koreksi_faktur();
REVOKE ALL ON lajur.koreksi_faktur_jasa,lajur.reservasi_koreksi_faktur,lajur.faktur_jasa_aktif,lajur.peristiwa_faktur_jasa FROM PUBLIC;
GRANT SELECT ON lajur.koreksi_faktur_jasa,lajur.reservasi_koreksi_faktur,lajur.faktur_jasa_aktif,lajur.peristiwa_faktur_jasa TO lajur_pilot_a,lajur_pilot_b;
REVOKE ALL ON FUNCTION lajur.akar_faktur(uuid,uuid),lajur.kunci_akar_faktur(uuid,uuid,uuid[]),
 lajur.kunci_anak_koreksi_faktur(uuid,text),lajur.cek_kunci_koreksi_faktur(uuid,uuid[]),lajur.jaga_koreksi_faktur(),
 lajur.snapshot_koreksi_faktur(uuid),lajur.koreksi_faktur_jasa(uuid,uuid,text,text,uuid,date,text,jsonb,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.snapshot_koreksi_faktur(uuid),lajur.koreksi_faktur_jasa(uuid,uuid,text,text,uuid,date,text,jsonb,text) TO lajur_pilot_a,lajur_pilot_b;

CREATE OR REPLACE FUNCTION lajur.kunci_request_biaya(p_tenant uuid,p_keys uuid[]) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h integer;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Perubahan memerlukan READ COMMITTED yang dapat menulis';END IF;
 IF p_tenant IS NULL OR p_keys IS NULL OR array_length(p_keys,1) IS NULL OR array_position(p_keys,NULL) IS NOT NULL
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan tidak tersedia';END IF;
 FOR h IN SELECT DISTINCT hashtext(p_tenant::text||'/'||x::text) n FROM unnest(p_keys) x ORDER BY n LOOP
  IF EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted AND objsubid=2 AND classid IN(7146072,7146081))
  AND NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted AND objsubid=2 AND classid=7146071
   AND objid=((h::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')
  THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci seluruh permintaan harus diambil sebelum dokumen';END IF;
 END LOOP;
 FOR h IN SELECT DISTINCT hashtext(p_tenant::text||'/'||x::text) n FROM unnest(p_keys) x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146071,h);
 END LOOP;
 PERFORM lajur.cek_kunci_hapus_biaya(p_tenant,p_keys);
 PERFORM lajur.cek_kunci_koreksi_penerimaan(p_tenant,p_keys);
 PERFORM lajur.cek_kunci_koreksi_faktur(p_tenant,p_keys);
END $$;
CREATE OR REPLACE FUNCTION lajur.terima_faktur_jasa(id_faktur uuid,kunci uuid,hari date,kas_code text,amount bigint)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;replay uuid;f lajur.faktur_jasa%ROWTYPE;total_receipts numeric;j uuid;
 input_data jsonb:=jsonb_build_array(hari,kas_code,amount);
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 PERFORM lajur.kunci_request_biaya(t,ARRAY[kunci]);
 PERFORM lajur.kunci_akar_faktur(t,lajur.akar_faktur(t,id_faktur),ARRAY[id_faktur]);
 PERFORM 1 FROM lajur.kunci_biaya_terutang(id_faktur,kunci);
 replay:=lajur.hasil_faktur_jasa(t,a,id_faktur,kunci,'terima',input_data);
 IF replay IS NOT NULL THEN RETURN replay;END IF;
 SELECT * INTO f FROM lajur.faktur_jasa WHERE(perusahaan_id,id)=(t,id_faktur) FOR UPDATE;
 IF NOT FOUND OR f.jurnal_id IS NULL OR EXISTS(SELECT FROM lajur.koreksi_faktur_jasa WHERE(perusahaan_id,asal_id)=(t,id_faktur))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Faktur tidak tersedia atau sudah dikoreksi; buka versi terbaru';END IF;
 IF hari IS NULL OR NOT isfinite(hari) OR hari<f.tanggal OR amount IS NULL OR amount NOT BETWEEN 1 AND 100000000000000
 OR kas_code=f.akun_piutang OR NOT lajur.akun_biaya_terutang_sesuai(t,kas_code,'kas') OR NOT lajur.akun_faktur_jasa(t,f.akun_piutang,'piutang')
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal, jumlah atau rekening penerimaan tidak valid';END IF;
 SELECT coalesce(sum(r.jumlah),0) INTO total_receipts FROM lajur.peristiwa_penerimaan_jasa r WHERE(r.perusahaan_id,r.faktur_id)=(t,id_faktur);
 IF amount+total_receipts>f.total THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penerimaan melebihi sisa piutang';END IF;
 j:=lajur.jurnal_biaya_terutang(t,a,kunci,hari,'Penerimaan · '||f.nomor,kas_code,f.akun_piutang,amount);
 INSERT INTO lajur.terima_faktur_jasa VALUES(t,id_faktur,j,hari,kas_code,amount,a);
 INSERT INTO lajur.audit_faktur_jasa(perusahaan_id,faktur_id,permintaan_id,pengguna_id,aksi,payload,hasil_id) VALUES(t,id_faktur,kunci,a,'terima',input_data,j);
 RETURN j;
END $$;
SET LOCAL ROLE postgres;
ALTER FUNCTION lajur.terima_faktur_jasa(uuid,uuid,date,text,bigint) SET lajur.faktur_reader_required='1';
SET LOCAL ROLE lajur_pilot_owner;
