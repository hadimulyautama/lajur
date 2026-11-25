-- Terminal removal from active operations; posted evidence is append-only.
CREATE TABLE lajur.penghapusan_biaya (
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,akar_id uuid NOT NULL,dokumen_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),permintaan_id uuid NOT NULL,
 revisi integer NOT NULL CHECK(revisi>0),tanggal date NOT NULL,catatan text NOT NULL,
 payload jsonb NOT NULL,snapshot jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,akar_id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.draf_dokumen_biaya(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,dokumen_id) REFERENCES lajur.draf_dokumen_biaya(perusahaan_id,id)
);
CREATE TABLE lajur.jurnal_penghapusan_biaya (
 perusahaan_id uuid NOT NULL,penghapusan_id uuid NOT NULL,asal_id uuid NOT NULL,jurnal_id uuid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN ('biaya','bayar','balik')),tanggal date NOT NULL,permintaan_id uuid NOT NULL,
 PRIMARY KEY(perusahaan_id,penghapusan_id,asal_id),UNIQUE(perusahaan_id,jurnal_id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,penghapusan_id) REFERENCES lajur.penghapusan_biaya(perusahaan_id,id),
 FOREIGN KEY(asal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),
 FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id)
);
ALTER TABLE lajur.penghapusan_biaya ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.penghapusan_biaya FORCE ROW LEVEL SECURITY;
ALTER TABLE lajur.jurnal_penghapusan_biaya ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.jurnal_penghapusan_biaya FORCE ROW LEVEL SECURITY;
CREATE POLICY penghapusan_scope ON lajur.penghapusan_biaya
 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
 WITH CHECK((pengguna_id,perusahaan_id) IN (SELECT * FROM lajur.konteks()));
CREATE POLICY jurnal_penghapusan_scope ON lajur.jurnal_penghapusan_biaya
 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER penghapusan_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.penghapusan_biaya
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE TRIGGER jurnal_penghapusan_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.jurnal_penghapusan_biaya
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.penghapusan_biaya,lajur.jurnal_penghapusan_biaya FROM PUBLIC;
GRANT SELECT ON lajur.penghapusan_biaya,lajur.jurnal_penghapusan_biaya TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.snapshot_hapus_biaya(p_doc uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE tenant uuid; root uuid; d lajur.draf_dokumen_biaya%ROWTYPE; journals jsonb;
BEGIN
 SELECT perusahaan_id INTO STRICT tenant FROM lajur.konteks();
 PERFORM lajur.cek_konteks_bayar_biaya();
 SELECT * INTO d FROM lajur.draf_dokumen_biaya WHERE (perusahaan_id,id)=(tenant,p_doc);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Biaya tidak tersedia'; END IF;
 root:=lajur.akar_biaya(tenant,p_doc);
 SELECT coalesce(jsonb_agg(jsonb_build_object('id',q.id,'jenis',q.jenis,'tanggal',j.tanggal) ORDER BY q.id),'[]') INTO journals
 FROM (
  SELECT p.jurnal_id AS id,'biaya'::text AS jenis FROM lajur.posting_dokumen_biaya p WHERE (p.perusahaan_id,p.id)=(tenant,p_doc)
  UNION SELECT c.jurnal_id,c.jenis FROM lajur.konteks_pembayaran_biaya c WHERE (c.perusahaan_id,c.akar_id)=(tenant,root)
 ) q JOIN lajur.jurnal j ON (j.perusahaan_id,j.id)=(tenant,q.id);
 RETURN jsonb_build_object('perusahaan',tenant,'akar',root,'dokumen',p_doc,'revisi',d.revisi,
   'diposting',EXISTS(SELECT FROM lajur.posting_dokumen_biaya WHERE (perusahaan_id,id)=(tenant,p_doc)),
   'jurnal',journals);
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_hapus_biaya(uuid) FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.snapshot_hapus_biaya(uuid) TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.kunci_anak_hapus_biaya(p_key uuid,p_journal uuid) RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur/hapus-biaya/journal/v1/'||p_key::text||'/'||p_journal::text)::uuid
$$;
CREATE FUNCTION lajur.cek_kunci_hapus_biaya(p_tenant uuid,p_keys uuid[]) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF EXISTS(SELECT FROM lajur.penghapusan_biaya WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.jurnal_penghapusan_biaya WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah dipakai untuk penghapusan biaya'; END IF;
END $$;

CREATE FUNCTION lajur.hasil_hapus_biaya(p_tenant uuid,p_id uuid) RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('id',id,'akar',akar_id,'dokumen',dokumen_id,'status','dihapus')
 FROM lajur.penghapusan_biaya WHERE (perusahaan_id,id)=(p_tenant,p_id)
$$;

CREATE FUNCTION lajur.hapus_dokumen_biaya(p_doc uuid,p_revisi integer,p_key uuid,p_fingerprint text,p_catatan text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE tenant uuid; actor uuid; root uuid; isi jsonb; snap jsonb; current_snap jsonb; keys uuid[];
 receipt lajur.penghapusan_biaya%ROWTYPE; d lajur.draf_dokumen_biaya%ROWTYPE;
 event uuid:=gen_random_uuid(); children jsonb:='[]'; x jsonb; draft uuid; mirror uuid; child uuid; docs uuid[]; lines jsonb;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Hapus memerlukan READ COMMITTED yang dapat menulis'; END IF;
 IF p_doc IS NULL OR p_key IS NULL OR p_revisi IS NULL OR p_revisi<1 OR p_fingerprint IS NULL OR p_fingerprint!~'^[0-9a-f]{64}$'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas konfirmasi tidak valid'; END IF;
 p_catatan:=btrim(coalesce(p_catatan,''));
 IF char_length(p_catatan)>240 OR p_catatan~'[[:cntrl:]]'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Catatan maksimal240 karakter tanpa karakter kontrol'; END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT tenant,actor FROM lajur.konteks() k;
 isi:=jsonb_build_object('dokumen',p_doc,'revisi',p_revisi,'fingerprint',p_fingerprint,'catatan',p_catatan);
 SELECT * INTO receipt FROM lajur.penghapusan_biaya WHERE (perusahaan_id,permintaan_id)=(tenant,p_key);
 IF FOUND THEN
  IF (receipt.pengguna_id,receipt.payload) IS DISTINCT FROM (actor,isi)
  THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci Hapus sudah dipakai untuk tindakan lain'; END IF;
  RETURN lajur.hasil_hapus_biaya(tenant,receipt.id);
 END IF;
 snap:=lajur.snapshot_hapus_biaya(p_doc);root:=(snap->>'akar')::uuid;
 keys:=ARRAY[p_key];docs:=ARRAY[p_doc,root];
 FOR x IN SELECT value FROM jsonb_array_elements(snap->'jurnal') LOOP
  child:=lajur.kunci_anak_hapus_biaya(p_key,(x->>'id')::uuid);draft:=gen_random_uuid();
  keys:=array_append(keys,child);docs:=array_append(docs,draft);
  children:=children||jsonb_build_array(x||jsonb_build_object('key',child,'draft',draft));
 END LOOP;
 IF (SELECT count(DISTINCT k) FROM unnest(keys) k)<>cardinality(keys)
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci penghapusan tidak berbeda'; END IF;
 -- Central request guard rejects completed Hapus keys. Check replay again after its wait first.
 -- The helper takes the complete sorted lock set. A concurrent completed replay is handled below.
 BEGIN
  PERFORM lajur.kunci_request_biaya(tenant,keys);
 EXCEPTION WHEN SQLSTATE 'P0003' THEN
  SELECT * INTO receipt FROM lajur.penghapusan_biaya WHERE (perusahaan_id,permintaan_id)=(tenant,p_key);
  IF FOUND AND (receipt.pengguna_id,receipt.payload) IS NOT DISTINCT FROM (actor,isi)
  THEN RETURN lajur.hasil_hapus_biaya(tenant,receipt.id); END IF;
  RAISE;
 END;
 FOREACH child IN ARRAY keys LOOP
  PERFORM lajur.cek_request_baru_biaya(tenant,child);
  IF EXISTS(SELECT FROM lajur.audit_faktur_jasa WHERE (perusahaan_id,permintaan_id)=(tenant,child))
    OR EXISTS(SELECT FROM lajur.audit_biaya_terutang WHERE (perusahaan_id,permintaan_id)=(tenant,child))
  THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah dipakai dokumen lain'; END IF;
 END LOOP;
 PERFORM lajur.kunci_akar_biaya(tenant,root,docs);
 current_snap:=lajur.snapshot_hapus_biaya(p_doc);
 IF snap IS DISTINCT FROM current_snap OR (snap->>'revisi')::integer<>p_revisi
   OR encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fingerprint
   OR EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya WHERE (perusahaan_id,asal_id)=(tenant,p_doc))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Biaya atau pembayaran berubah. Periksa kembali sebelum Hapus'; END IF;
 SELECT * INTO STRICT d FROM lajur.draf_dokumen_biaya WHERE (perusahaan_id,id)=(tenant,p_doc) FOR UPDATE;
 -- Every mirror uses the original event date and exact original debit/credit snapshot.
 FOR x IN SELECT value FROM jsonb_array_elements(children) LOOP
  SELECT jsonb_agg(jsonb_build_object('akun',b.akun,'debit',b.kredit,'kredit',b.debit) ORDER BY b.urutan)
   INTO lines FROM lajur.baris_jurnal b WHERE (b.perusahaan_id,b.jurnal_id)=(tenant,(x->>'id')::uuid);
  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
   VALUES((x->>'draft')::uuid,tenant,actor,'Hapus Biaya · '||d.nomor,lines);
  mirror:=lajur.posting_draf((x->>'draft')::uuid,1,(x->>'tanggal')::date,(x->>'key')::uuid);
  children:=jsonb_set(children,ARRAY[(SELECT (ordinality-1)::text FROM jsonb_array_elements(children) WITH ORDINALITY WHERE value->>'id'=x->>'id'),'mirror'],to_jsonb(mirror));
 END LOOP;
 -- Reserve only after nested posting has finished, still inside one transaction and the same locks.
 INSERT INTO lajur.penghapusan_biaya(perusahaan_id,id,akar_id,dokumen_id,pengguna_id,permintaan_id,revisi,tanggal,catatan,payload,snapshot)
 VALUES(tenant,event,root,p_doc,actor,p_key,p_revisi,d.tanggal,p_catatan,isi,snap);
 INSERT INTO lajur.jurnal_penghapusan_biaya
 SELECT tenant,event,(part.value->>'id')::uuid,(part.value->>'mirror')::uuid,part.value->>'jenis',(part.value->>'tanggal')::date,(part.value->>'key')::uuid
 FROM jsonb_array_elements(children) part(value);
 RETURN lajur.hasil_hapus_biaya(tenant,event);
END $$;
REVOKE ALL ON FUNCTION lajur.hapus_dokumen_biaya(uuid,integer,uuid,text,text) FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.hapus_dokumen_biaya(uuid,integer,uuid,text,text) TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.jaga_penghapusan_biaya() RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE e lajur.penghapusan_biaya%ROWTYPE; expected jsonb; observed jsonb;
BEGIN
 SELECT * INTO STRICT e FROM lajur.penghapusan_biaya WHERE (perusahaan_id,id)=(NEW.perusahaan_id,
  CASE WHEN TG_TABLE_NAME='penghapusan_biaya' THEN (to_jsonb(NEW)->>'id')::uuid ELSE (to_jsonb(NEW)->>'penghapusan_id')::uuid END);
 expected:=lajur.snapshot_hapus_biaya(e.dokumen_id);
 SELECT coalesce(jsonb_agg(jsonb_build_object('id',asal_id,'jenis',jenis,'tanggal',tanggal) ORDER BY asal_id),'[]') INTO observed
 FROM lajur.jurnal_penghapusan_biaya WHERE (perusahaan_id,penghapusan_id)=(e.perusahaan_id,e.id);
 IF expected IS DISTINCT FROM e.snapshot OR observed IS DISTINCT FROM e.snapshot->'jurnal'
 OR EXISTS(SELECT FROM lajur.jurnal_penghapusan_biaya c JOIN lajur.jurnal j ON (j.perusahaan_id,j.id)=(c.perusahaan_id,c.jurnal_id)
  WHERE (c.perusahaan_id,c.penghapusan_id)=(e.perusahaan_id,e.id)
  AND (j.tanggal<>c.tanggal OR j.permintaan_id<>c.permintaan_id OR EXISTS(
   (SELECT urutan,akun,debit,kredit FROM lajur.baris_jurnal WHERE (perusahaan_id,jurnal_id)=(e.perusahaan_id,c.jurnal_id)
    EXCEPT ALL SELECT urutan,akun,kredit,debit FROM lajur.baris_jurnal WHERE (perusahaan_id,jurnal_id)=(e.perusahaan_id,c.asal_id))
   UNION ALL
   (SELECT urutan,akun,kredit,debit FROM lajur.baris_jurnal WHERE (perusahaan_id,jurnal_id)=(e.perusahaan_id,c.asal_id)
    EXCEPT ALL SELECT urutan,akun,debit,kredit FROM lajur.baris_jurnal WHERE (perusahaan_id,jurnal_id)=(e.perusahaan_id,c.jurnal_id)))))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penghapusan dan jurnal terkait tidak lengkap'; END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER penghapusan_lengkap AFTER INSERT ON lajur.penghapusan_biaya
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_penghapusan_biaya();
CREATE CONSTRAINT TRIGGER jurnal_penghapusan_lengkap AFTER INSERT ON lajur.jurnal_penghapusan_biaya
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_penghapusan_biaya();

CREATE VIEW lajur.jurnal_biaya_dihapus WITH(security_barrier=true) AS
 SELECT e.perusahaan_id,p.jurnal_id FROM lajur.penghapusan_biaya e JOIN lajur.posting_dokumen_biaya p
 ON p.perusahaan_id=e.perusahaan_id AND coalesce((SELECT k.akar_id FROM lajur.koreksi_dokumen_biaya k WHERE (k.perusahaan_id,k.pengganti_id)=(p.perusahaan_id,p.id)),p.id)=e.akar_id
 WHERE e.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
 UNION SELECT e.perusahaan_id,k.jurnal_pembalik FROM lajur.penghapusan_biaya e JOIN lajur.koreksi_dokumen_biaya k
 ON (k.perusahaan_id,k.akar_id)=(e.perusahaan_id,e.akar_id) WHERE e.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
 UNION SELECT e.perusahaan_id,k.jurnal_id FROM lajur.penghapusan_biaya e JOIN lajur.konteks_pembayaran_biaya k
 ON (k.perusahaan_id,k.akar_id)=(e.perusahaan_id,e.akar_id) WHERE e.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())
 UNION SELECT c.perusahaan_id,c.jurnal_id FROM lajur.jurnal_penghapusan_biaya c
 WHERE c.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks());
REVOKE ALL ON lajur.jurnal_biaya_dihapus FROM PUBLIC;
GRANT SELECT ON lajur.jurnal_biaya_dihapus TO lajur_pilot_a,lajur_pilot_b;
REVOKE ALL ON FUNCTION lajur.kunci_anak_hapus_biaya(uuid,uuid),lajur.cek_kunci_hapus_biaya(uuid,uuid[]),
 lajur.hasil_hapus_biaya(uuid,uuid),lajur.jaga_penghapusan_biaya() FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;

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
END $$;

CREATE OR REPLACE FUNCTION lajur.kunci_akar_biaya(p_tenant uuid,p_root uuid,p_docs uuid[]) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h integer; rh integer:=hashtext(p_tenant::text||'/'||p_root::text);
BEGIN
 IF p_root IS NULL OR p_docs IS NULL OR array_position(p_docs,NULL) IS NOT NULL
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas rantai biaya tidak tersedia'; END IF;
 IF NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted
   AND objsubid=2 AND classid=7146081 AND objid=((rh::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')
   AND EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted AND objsubid=2 AND classid=7146072)
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci akar harus mendahului dokumen'; END IF;
 PERFORM pg_advisory_xact_lock(7146081,rh);
 FOR h IN SELECT DISTINCT hashtext(p_tenant::text||'/'||x::text) n FROM unnest(p_docs) x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146072,h);
 END LOOP;
 IF EXISTS(SELECT FROM lajur.penghapusan_biaya WHERE (perusahaan_id,akar_id)=(p_tenant,p_root))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Biaya sudah dihapus'; END IF;
END $$;
SET LOCAL ROLE postgres;
ALTER FUNCTION lajur.kunci_akar_biaya(uuid,uuid,uuid[]) SET lajur.hapus_reader_required='1';
SET LOCAL ROLE lajur_pilot_owner;

CREATE OR REPLACE FUNCTION lajur.kunci_biaya_terutang(p_id uuid,p_kunci uuid)
RETURNS TABLE(pengguna_id uuid,perusahaan_id uuid)
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF p_id IS NULL OR p_kunci IS NULL
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas dokumen atau permintaan tidak tersedia'; END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT k.pengguna_id,k.perusahaan_id INTO STRICT pengguna_id,perusahaan_id FROM lajur.konteks() k;
 PERFORM lajur.kunci_request_biaya(perusahaan_id,ARRAY[p_kunci]);
 PERFORM pg_advisory_xact_lock(7146072,hashtext(perusahaan_id::text||'/'||p_id::text));
 RETURN NEXT;
END $$;
