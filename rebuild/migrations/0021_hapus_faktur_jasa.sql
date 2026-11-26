-- Terminal removal of posted, never-receipted invoice chains. Evidence is immutable.
CREATE TABLE lajur.penghapusan_faktur_jasa (
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,akar_id uuid NOT NULL,asal_id uuid NOT NULL,pembalik_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),permintaan_id uuid NOT NULL,payload jsonb NOT NULL,snapshot jsonb NOT NULL,
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,akar_id),UNIQUE(perusahaan_id,asal_id),
 UNIQUE(perusahaan_id,pembalik_id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.faktur_jasa(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id) REFERENCES lajur.faktur_jasa(perusahaan_id,id),
 FOREIGN KEY(pembalik_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id)
);
CREATE TABLE lajur.reservasi_hapus_faktur (
 perusahaan_id uuid NOT NULL,penghapusan_id uuid NOT NULL,permintaan_id uuid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('induk','balik')),
 PRIMARY KEY(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,penghapusan_id,jenis),
 FOREIGN KEY(perusahaan_id,penghapusan_id) REFERENCES lajur.penghapusan_faktur_jasa(perusahaan_id,id)
);
DO $scope$
DECLARE n text;
BEGIN
 FOREACH n IN ARRAY ARRAY['penghapusan_faktur_jasa','reservasi_hapus_faktur'] LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
 END LOOP;
END $scope$;
CREATE FUNCTION lajur.kunci_anak_hapus_faktur(p_key uuid) RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$ SELECT md5('lajur/hapus-faktur/v1/'||p_key::text||'/balik')::uuid $$;
CREATE FUNCTION lajur.cek_kunci_hapus_faktur(p_tenant uuid,p_keys uuid[]) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF EXISTS(SELECT FROM lajur.reservasi_hapus_faktur WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan untuk Hapus faktur';END IF;
END $$;
-- Shared reversal construction: module chooses source/key; the established posting engine enforces books.
CREATE FUNCTION lajur.balik_jurnal_berjejak(p_sumber uuid,p_draf uuid,p_key uuid,p_hari date,p_keterangan text) RETURNS uuid
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;hari date;lines jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT tanggal INTO hari FROM lajur.jurnal WHERE(perusahaan_id,id)=(t,p_sumber);
 IF p_sumber IS NULL OR p_draf IS NULL OR p_key IS NULL OR hari IS NULL OR p_hari IS DISTINCT FROM hari
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jurnal sumber atau tanggal pembalik tidak sesuai';END IF;
 SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',kredit,'kredit',debit) ORDER BY urutan) INTO lines
 FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,p_sumber);
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(p_draf,t,a,p_keterangan,lines);
 RETURN lajur.posting_draf(p_draf,1,p_hari,p_key);
END $$;
REVOKE ALL ON FUNCTION lajur.balik_jurnal_berjejak(uuid,uuid,uuid,date,text) FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;
CREATE FUNCTION lajur.snapshot_hapus_faktur(p_asal uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;s jsonb;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 IF EXISTS(SELECT FROM lajur.penghapusan_faktur_jasa WHERE(perusahaan_id,akar_id)=(t,lajur.akar_faktur(t,p_asal)))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Faktur sudah dihapus';END IF;
 s:=lajur.snapshot_koreksi_faktur(p_asal);
 RETURN s;
END $$;
CREATE FUNCTION lajur.hapus_faktur_jasa(p_asal uuid,p_key uuid,p_fingerprint text,p_catatan text) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;isi jsonb;e lajur.penghapusan_faktur_jasa%ROWTYPE;s jsonb;keys uuid[];k uuid;h integer;
 event uuid:=gen_random_uuid();draft uuid:=gen_random_uuid();mirror uuid;lines jsonb;
BEGIN
 IF p_asal IS NULL OR p_key IS NULL OR p_fingerprint IS NULL OR p_fingerprint!~'^[0-9a-f]{64}$'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas konfirmasi Hapus tidak valid';END IF;
 p_catatan:=btrim(coalesce(p_catatan,''));
 IF char_length(p_catatan)>240 OR p_catatan~'[[:cntrl:]]'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Catatan maksimal 240 karakter tanpa karakter kontrol';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 isi:=jsonb_build_object('asal',p_asal,'fingerprint',p_fingerprint,'catatan',p_catatan);
 SELECT * INTO e FROM lajur.penghapusan_faktur_jasa WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(e.pengguna_id,e.payload) IS DISTINCT FROM(a,isi) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan Hapus sudah digunakan';END IF;
  RETURN e.id;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off'
 OR EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted AND objsubid=2 AND classid IN(7146072,7146081))
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Hapus memerlukan transaksi READ COMMITTED baru';END IF;
 keys:=ARRAY[p_key,lajur.kunci_anak_hapus_faktur(p_key)];
 IF keys[1]=keys[2] THEN RAISE EXCEPTION 'Kunci Hapus tidak berbeda';END IF;
 FOR h IN SELECT DISTINCT hashtext(t::text||'/'||x::text)n FROM unnest(keys)x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146071,h);
 END LOOP;
 SELECT * INTO e FROM lajur.penghapusan_faktur_jasa WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(e.pengguna_id,e.payload) IS DISTINCT FROM(a,isi) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan Hapus sudah digunakan';END IF;
  RETURN e.id;
 END IF;
 PERFORM lajur.kunci_request_biaya(t,keys);
 FOREACH k IN ARRAY keys LOOP
  PERFORM lajur.cek_request_baru_biaya(t,k);
  IF EXISTS(SELECT FROM lajur.audit_faktur_jasa WHERE(perusahaan_id,permintaan_id)=(t,k))
  OR EXISTS(SELECT FROM lajur.audit_biaya_terutang WHERE(perusahaan_id,permintaan_id)=(t,k))
  THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan untuk transaksi lain';END IF;
 END LOOP;
 PERFORM lajur.kunci_akar_faktur(t,lajur.akar_faktur(t,p_asal),ARRAY[p_asal,draft]);
 PERFORM 1 FROM lajur.faktur_jasa WHERE(perusahaan_id,id)=(t,p_asal) FOR UPDATE;
 s:=lajur.snapshot_hapus_faktur(p_asal);
 IF encode(sha256(convert_to(s::text,'UTF8')),'hex')<>p_fingerprint
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Faktur berubah; periksa konfirmasi terbaru';END IF;
 IF NOT coalesce((s->>'periode_terbuka')::boolean,false)
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode asal terkunci. Faktur belum dihapus';END IF;
 mirror:=lajur.balik_jurnal_berjejak((s->'faktur'->>'jurnal_id')::uuid,draft,keys[2],(s->'faktur'->>'tanggal')::date,'Hapus faktur · '||(s->'faktur'->>'nomor'));
 INSERT INTO lajur.penghapusan_faktur_jasa VALUES(t,event,(s->>'akar')::uuid,p_asal,mirror,a,p_key,isi,s,clock_timestamp());
 INSERT INTO lajur.reservasi_hapus_faktur VALUES(t,event,keys[1],'induk'),(t,event,keys[2],'balik');
 RETURN event;
END $$;
CREATE FUNCTION lajur.jaga_hapus_faktur() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE e lajur.penghapusan_faktur_jasa%ROWTYPE;s jsonb;mirrored jsonb;actual jsonb;
BEGIN
 SELECT * INTO STRICT e FROM lajur.penghapusan_faktur_jasa WHERE(perusahaan_id,id)=(NEW.perusahaan_id,
 CASE WHEN TG_TABLE_NAME='penghapusan_faktur_jasa' THEN (to_jsonb(NEW)->>'id')::uuid ELSE (to_jsonb(NEW)->>'penghapusan_id')::uuid END);
 s:=lajur.snapshot_koreksi_faktur(e.asal_id);
 IF s IS DISTINCT FROM e.snapshot OR (s->>'akar')::uuid<>e.akar_id
 OR e.payload IS DISTINCT FROM jsonb_build_object('asal',e.asal_id,'fingerprint',encode(sha256(convert_to(s::text,'UTF8')),'hex'),'catatan',e.payload->>'catatan')
 OR(SELECT count(*) FROM lajur.reservasi_hapus_faktur WHERE(perusahaan_id,penghapusan_id)=(e.perusahaan_id,e.id))<>2
 OR NOT EXISTS(SELECT FROM lajur.reservasi_hapus_faktur WHERE(perusahaan_id,penghapusan_id,jenis,permintaan_id)=(e.perusahaan_id,e.id,'induk',e.permintaan_id))
 OR NOT EXISTS(SELECT FROM lajur.reservasi_hapus_faktur WHERE(perusahaan_id,penghapusan_id,jenis,permintaan_id)=(e.perusahaan_id,e.id,'balik',lajur.kunci_anak_hapus_faktur(e.permintaan_id)))
 OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id,tanggal,permintaan_id)=(e.perusahaan_id,e.pembalik_id,(s->'faktur'->>'tanggal')::date,lajur.kunci_anak_hapus_faktur(e.permintaan_id)))
 THEN RAISE EXCEPTION 'Bukti penghapusan faktur tidak lengkap';END IF;
 SELECT jsonb_agg(jsonb_build_array(akun,kredit,debit) ORDER BY urutan) INTO mirrored FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(e.perusahaan_id,(s->'faktur'->>'jurnal_id')::uuid);
 SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit) ORDER BY urutan) INTO actual FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(e.perusahaan_id,e.pembalik_id);
 IF mirrored IS DISTINCT FROM actual THEN RAISE EXCEPTION 'Pembalik Hapus faktur tidak cocok';END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER penghapusan_lengkap AFTER INSERT ON lajur.penghapusan_faktur_jasa
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_hapus_faktur();
CREATE CONSTRAINT TRIGGER reservasi_lengkap AFTER INSERT ON lajur.reservasi_hapus_faktur
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_hapus_faktur();
REVOKE ALL ON lajur.penghapusan_faktur_jasa,lajur.reservasi_hapus_faktur FROM PUBLIC;
GRANT SELECT ON lajur.penghapusan_faktur_jasa,lajur.reservasi_hapus_faktur TO lajur_pilot_a,lajur_pilot_b;
REVOKE ALL ON FUNCTION lajur.kunci_anak_hapus_faktur(uuid),lajur.cek_kunci_hapus_faktur(uuid,uuid[]),lajur.jaga_hapus_faktur(),lajur.snapshot_hapus_faktur(uuid),lajur.hapus_faktur_jasa(uuid,uuid,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.snapshot_hapus_faktur(uuid),lajur.hapus_faktur_jasa(uuid,uuid,text,text) TO lajur_pilot_a,lajur_pilot_b;
CREATE OR REPLACE VIEW lajur.faktur_jasa_aktif WITH(security_barrier=true) AS
 SELECT f.perusahaan_id,f.id,coalesce(r.nomor,f.nomor) AS nomor,f.pelanggan_id,f.tanggal,f.jatuh_tempo,f.referensi,
 f.item,f.revisi,f.jurnal_id,f.nama_pelanggan,f.akun_piutang,f.total,f.item_final
 FROM lajur.faktur_jasa f LEFT JOIN lajur.koreksi_faktur_jasa k ON(k.perusahaan_id,k.pengganti_id)=(f.perusahaan_id,f.id)
 LEFT JOIN lajur.faktur_jasa r ON(r.perusahaan_id,r.id)=(k.perusahaan_id,k.akar_id)
 WHERE f.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
 AND NOT EXISTS(SELECT FROM lajur.koreksi_faktur_jasa x WHERE(x.perusahaan_id,x.asal_id)=(f.perusahaan_id,f.id))
 AND NOT EXISTS(SELECT FROM lajur.penghapusan_faktur_jasa x WHERE(x.perusahaan_id,x.akar_id)=(f.perusahaan_id,coalesce(k.akar_id,f.id)));
CREATE OR REPLACE VIEW lajur.peristiwa_faktur_jasa WITH(security_barrier=true) AS
 SELECT perusahaan_id,id AS faktur_id,jurnal_id,tanggal,akun_piutang,total AS nilai FROM lajur.faktur_jasa
 WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()) AND jurnal_id IS NOT NULL
 UNION ALL
 SELECT k.perusahaan_id,k.asal_id,k.pembalik_id,f.tanggal,f.akun_piutang,-f.total
 FROM lajur.koreksi_faktur_jasa k JOIN lajur.faktur_jasa f ON(f.perusahaan_id,f.id)=(k.perusahaan_id,k.asal_id)
 WHERE k.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
 UNION ALL
 SELECT h.perusahaan_id,h.asal_id,h.pembalik_id,f.tanggal,f.akun_piutang,-f.total
 FROM lajur.penghapusan_faktur_jasa h JOIN lajur.faktur_jasa f ON(f.perusahaan_id,f.id)=(h.perusahaan_id,h.asal_id)
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks());

CREATE OR REPLACE FUNCTION lajur.kunci_akar_faktur(p_tenant uuid,p_root uuid,p_docs uuid[]) RETURNS void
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
 IF EXISTS(SELECT FROM lajur.penghapusan_faktur_jasa WHERE(perusahaan_id,akar_id)=(p_tenant,p_root))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Faktur sudah dihapus; buka riwayat penghapusan';END IF;
END $$;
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
 PERFORM lajur.cek_kunci_hapus_faktur(p_tenant,p_keys);
END $$;
REVOKE ALL ON FUNCTION lajur.kunci_anak_hapus_faktur(uuid),lajur.cek_kunci_hapus_faktur(uuid,uuid[]),lajur.jaga_hapus_faktur() FROM lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;
SET LOCAL ROLE postgres;
ALTER FUNCTION lajur.kunci_akar_faktur(uuid,uuid,uuid[]) SET lajur.hapus_faktur_reader_required='1';
SET LOCAL ROLE lajur_pilot_owner;
-- Reuse the same reversal helper for Hapus Biaya without changing its module rules.
-- Patch only the exact frozen legacy function body, preserving owner, ACL and configuration.
DO $shared$
DECLARE old_body text;definition text;expected text:=$old$  SELECT jsonb_agg(jsonb_build_object('akun',b.akun,'debit',b.kredit,'kredit',b.debit) ORDER BY b.urutan)
   INTO lines FROM lajur.baris_jurnal b WHERE (b.perusahaan_id,b.jurnal_id)=(tenant,(x->>'id')::uuid);
  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
   VALUES((x->>'draft')::uuid,tenant,actor,'Hapus Biaya · '||d.nomor,lines);
  mirror:=lajur.posting_draf((x->>'draft')::uuid,1,(x->>'tanggal')::date,(x->>'key')::uuid);
$old$;replacement text:=$new$  mirror:=lajur.balik_jurnal_berjejak((x->>'id')::uuid,(x->>'draft')::uuid,(x->>'key')::uuid,(x->>'tanggal')::date,'Hapus Biaya · '||d.nomor);
$new$;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT old_body,definition FROM pg_proc WHERE oid=to_regprocedure('lajur.hapus_dokumen_biaya(uuid,integer,uuid,text,text)');
 IF md5(old_body)<>'83708650ecbfde25a3772d0b04f621c8' OR strpos(definition,expected)=0
 OR length(definition)-length(replace(definition,expected,''))<>length(expected)
 THEN RAISE EXCEPTION 'Mesin Hapus Biaya tidak cocok dengan baseline; hentikan migrasi';END IF;
 EXECUTE replace(definition,expected,replacement);
END $shared$;
