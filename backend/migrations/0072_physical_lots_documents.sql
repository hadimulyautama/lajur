-- Private command/audit envelope around canonical conversion30/correction33.
-- No independent number counter, journal writer or inventory posting is defined.
-- Four public façades remain uncreated until the full adapter is proven.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._id_adaptor_lot72(id uuid,purpose text)RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur/conversion-lot72/'||id::text||'/'||purpose)::uuid
$$;
CREATE TABLE lajur.dokumen_konversi_lot72(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,
 nomor text NOT NULL CHECK(length(nomor)BETWEEN 1 AND 160),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,nomor)
);
CREATE TABLE lajur.versi_konversi_lot72(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi BETWEEN 1 AND 1000000),
 id uuid NOT NULL,asal_id uuid,permintaan_id uuid NOT NULL,aksi text NOT NULL CHECK(aksi IN('create','update','delete')),
 tanggal date NOT NULL CHECK(isfinite(tanggal)AND tanggal BETWEEN '0001-01-01'::date AND'9999-12-31'::date),
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 canonical_id uuid,inverse_id uuid,payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),
 UNIQUE(perusahaan_id,canonical_id),UNIQUE(perusahaan_id,inverse_id),
 FOREIGN KEY(perusahaan_id,dokumen_id)REFERENCES lajur.dokumen_konversi_lot72(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.versi_konversi_lot72(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,canonical_id)REFERENCES lajur.konversi_produk(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,inverse_id)REFERENCES lajur.koreksi_konversi_produk(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED,
 CHECK((aksi='create')=(revisi=1)),CHECK((revisi=1)=(asal_id IS NULL)),
 CHECK((aksi='create'AND canonical_id IS NOT NULL AND inverse_id IS NULL)
 OR(aksi='update'AND canonical_id IS NOT NULL AND inverse_id IS NOT NULL)
 OR(aksi='delete'AND canonical_id IS NULL AND inverse_id IS NOT NULL)),
 CHECK(id<>dokumen_id AND id<>permintaan_id AND dokumen_id<>permintaan_id),
 CHECK(canonical_id IS DISTINCT FROM id AND inverse_id IS DISTINCT FROM id)
);
CREATE INDEX daftar_konversi_lot72 ON lajur.versi_konversi_lot72(perusahaan_id,tanggal DESC,dokumen_id,revisi DESC);
DO $private$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['dokumen_konversi_lot72','versi_konversi_lot72']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('CREATE TRIGGER tetap_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
 END LOOP;
END $private$;

CREATE FUNCTION lajur._status_permintaan_lot72(t uuid,a uuid,role_id oid,key uuid,expected jsonb DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE v lajur.versi_konversi_lot72%ROWTYPE;h lajur.dokumen_konversi_lot72%ROWTYPE;r lajur.request_aset_kandidat%ROWTYPE;
BEGIN
 SELECT *INTO v FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,permintaan_id)=(t,key);
 IF FOUND THEN
  IF(v.pengguna_id,v.prinsipal,v.prinsipal_oid)IS DISTINCT FROM(a,session_user::name,role_id)THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Akses permintaan tidak sesuai';END IF;
  IF expected IS NOT NULL AND v.payload IS DISTINCT FROM expected THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan dipakai dengan isian berbeda';END IF;
  SELECT *INTO STRICT h FROM lajur.dokumen_konversi_lot72 WHERE(perusahaan_id,id)=(t,v.dokumen_id);
  RETURN jsonb_build_object('document_id',h.id,'event_id',v.id,'revision',v.revisi,'number',h.nomor,'replayed',true);
 END IF;
 SELECT *INTO r FROM lajur.request_aset_kandidat WHERE(perusahaan_id,permintaan_id,jalur)=(t,key,'conversion_lot72_cancel');
 IF FOUND THEN
  IF(r.pengguna_id,r.payload->>'principal',(r.payload->>'principal_oid')::oid)IS DISTINCT FROM(a,session_user::text,role_id)THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Akses pemulihan tidak sesuai';END IF;
  IF expected IS NOT NULL AND r.payload->'original_command'IS DISTINCT FROM expected THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah ditutup dengan isian berbeda';END IF;
  RETURN jsonb_build_object('state','cancelled','request_id',key);
 END IF;
 RETURN NULL;
END $$;

-- Deferred audit proof supplements, never replaces, canonical stock/cost/journal
-- constraints. Full preview/fingerprint and auxiliary-source proofs are required
-- by the adapter before these facts can be promoted to an installed module.
CREATE FUNCTION lajur._bukti_dokumen_konversi_lot72()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE v lajur.versi_konversi_lot72%ROWTYPE;prior lajur.versi_konversi_lot72%ROWTYPE;h lajur.dokumen_konversi_lot72%ROWTYPE;
 actual lajur.konversi_produk%ROWTYPE;inverse lajur.koreksi_konversi_produk%ROWTYPE;actor uuid;t uuid;role_id oid;expected_id uuid;
BEGIN
 IF TG_TABLE_NAME='dokumen_konversi_lot72'THEN
  SELECT *INTO STRICT v FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,dokumen_id,revisi)=(NEW.perusahaan_id,NEW.id,1);
 ELSE v:=NEW;END IF;
 SELECT perusahaan_id,pengguna_id INTO STRICT t,actor FROM lajur.konteks();SELECT oid INTO STRICT role_id FROM pg_roles WHERE rolname=session_user;
 SELECT *INTO STRICT h FROM lajur.dokumen_konversi_lot72 WHERE(perusahaan_id,id)=(v.perusahaan_id,v.dokumen_id);
 IF(v.perusahaan_id,v.pengguna_id,v.prinsipal,v.prinsipal_oid,v.waktu)IS DISTINCT FROM(t,actor,session_user::name,role_id,CURRENT_TIMESTAMP)
 OR(v.payload->>'company_id',v.payload->>'document_id',v.payload->>'event_id',v.payload->>'request_id',v.payload->>'action',v.payload->>'revision')IS DISTINCT FROM
 (t::text,h.id::text,v.id::text,v.permintaan_id::text,v.aksi,(v.revisi-1)::text)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Audit atau identitas konversi lot tidak sesuai';END IF;
 IF v.aksi='create'THEN
  IF v.canonical_id IS DISTINCT FROM lajur._id_adaptor_lot72(v.id,'create')THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber konversi awal tidak sesuai';END IF;
 ELSE
  SELECT *INTO STRICT prior FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,dokumen_id,revisi)=(t,h.id,v.revisi-1);
  IF prior.id IS DISTINCT FROM v.asal_id OR prior.aksi='delete'OR prior.tanggal<>v.tanggal
  OR v.inverse_id IS DISTINCT FROM lajur._id_adaptor_lot72(v.id,'correction')THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rantai koreksi konversi lot tidak sesuai';END IF;
  SELECT *INTO STRICT inverse FROM lajur.koreksi_konversi_produk WHERE(perusahaan_id,id)=(t,v.inverse_id);
  IF(inverse.asal_id,inverse.jenis,inverse.permintaan_id,inverse.pengguna_id)IS DISTINCT FROM
  (prior.canonical_id,CASE v.aksi WHEN'update'THEN'ubah'ELSE'hapus'END,lajur._id_adaptor_lot72(v.permintaan_id,'correction'),actor)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik kanonis tidak cocok dengan koreksi lot';END IF;
  IF v.aksi='update'AND v.canonical_id IS DISTINCT FROM lajur._id_koreksi_konversi33(v.inverse_id,'pengganti')THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pengganti konversi lot tidak sesuai';END IF;
 END IF;
 IF v.canonical_id IS NOT NULL THEN
  SELECT *INTO STRICT actual FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(t,v.canonical_id);
  IF actual.pengguna_id<>actor OR actual.tanggal<>v.tanggal OR actual.permintaan_id IS DISTINCT FROM
   (CASE v.aksi WHEN'create'THEN lajur._id_adaptor_lot72(v.permintaan_id,'create')ELSE lajur._id_koreksi_konversi33(lajur._id_adaptor_lot72(v.permintaan_id,'correction'),'pengganti')END) THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pengakuan stok konversi tidak cocok dengan dokumen lot';END IF;
  IF v.aksi='create'AND h.nomor<>actual.nomor THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nomor berasal dari mesin konversi kanonis';END IF;
 END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER bukti_dokumen_konversi_lot72 AFTER INSERT ON lajur.dokumen_konversi_lot72 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._bukti_dokumen_konversi_lot72();
CREATE CONSTRAINT TRIGGER bukti_versi_konversi_lot72 AFTER INSERT ON lajur.versi_konversi_lot72 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._bukti_dokumen_konversi_lot72();
REVOKE ALL ON FUNCTION lajur._id_adaptor_lot72(uuid,text),lajur._status_permintaan_lot72(uuid,uuid,oid,uuid,jsonb),lajur._bukti_dokumen_konversi_lot72()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
