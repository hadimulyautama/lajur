-- Candidate company Purchasing policy. One shared metadata head and source fence.
-- No account creation, journal writer, host route, marker or production activation.
SET LOCAL ROLE lajur_pilot_owner;
CREATE TABLE lajur.kebijakan_pembelian77(
 perusahaan_id uuid PRIMARY KEY REFERENCES lajur.perusahaan(id),
 revisi integer NOT NULL DEFAULT 0 CHECK(revisi BETWEEN 0 AND 1000000),
 wajib_pesanan boolean NOT NULL DEFAULT false);
CREATE TABLE lajur.riwayat_kebijakan_pembelian77(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),revisi integer NOT NULL CHECK(revisi BETWEEN 1 AND 1000000),
 basis_revisi integer NOT NULL CHECK(basis_revisi=revisi-1),permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL,
 wajib_pesanan boolean NOT NULL,alasan text NOT NULL CHECK(length(alasan)BETWEEN 1 AND 240 AND alasan=btrim(alasan)),
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),PRIMARY KEY(perusahaan_id,revisi),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(pengguna_id,perusahaan_id)REFERENCES lajur.keanggotaan(pengguna_id,perusahaan_id));
CREATE TABLE lajur.kebijakan_dokumen_pembelian77(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),jenis text NOT NULL CHECK(jenis IN('document65','stock26','acquisition62')),
 dokumen_id uuid NOT NULL,revisi_kebijakan integer NOT NULL CHECK(revisi_kebijakan BETWEEN 0 AND 1000000),
 wajib_pesanan boolean NOT NULL,warisan boolean NOT NULL DEFAULT false,waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,jenis,dokumen_id));
DO $security$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['kebijakan_pembelian77','riwayat_kebijakan_pembelian77','kebijakan_dokumen_pembelian77']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
  IF n<>'kebijakan_pembelian77'THEN
   EXECUTE format('CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  END IF;
 END LOOP;
END $security$;
-- Explicit legacy binding preserves transactions already in progress at install.
-- Only canonical identities and a revision0 policy are recorded; facts unchanged.
-- Restore the existing maintenance caller for this bounded identity backfill.
RESET ROLE;
INSERT INTO lajur.kebijakan_dokumen_pembelian77(perusahaan_id,jenis,dokumen_id,revisi_kebijakan,wajib_pesanan,warisan)
 SELECT perusahaan_id,'document65',id,0,false,true FROM lajur.dokumen_pembelian65 WHERE jenis IN('pesanan','pembelian')
 UNION ALL SELECT perusahaan_id,'stock26',id,0,false,true FROM lajur.pembelian_barang_stok WHERE jenis='masuk'AND id=akar_id
 UNION ALL SELECT perusahaan_id,'acquisition62',id,0,false,true FROM lajur.perolehan_nonstok_kandidat;
SET LOCAL ROLE lajur_pilot_owner;

CREATE FUNCTION lajur._kunci_kebijakan_pembelian77(t uuid,exclusive boolean)
RETURNS lajur.kebijakan_pembelian77 LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE h lajur.kebijakan_pembelian77%ROWTYPE;BEGIN
 IF t IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 INSERT INTO lajur.kebijakan_pembelian77(perusahaan_id)VALUES(t)ON CONFLICT DO NOTHING;
 -- A mutable single head makes a stale RR snapshot serialize instead of
 -- missing an append-only policy revision after waiting on a lock.
 IF exclusive THEN SELECT *INTO STRICT h FROM lajur.kebijakan_pembelian77 WHERE perusahaan_id=t FOR UPDATE;
 ELSE SELECT *INTO STRICT h FROM lajur.kebijakan_pembelian77 WHERE perusahaan_id=t FOR SHARE;END IF;
 RETURN h;
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_kebijakan_pembelian77(uuid,boolean)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.baca_kebijakan_pembelian77()RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h lajur.kebijakan_pembelian77%ROWTYPE;admin boolean;BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT EXISTS(SELECT FROM lajur.keanggotaan m JOIN lajur.perusahaan c ON c.id=m.perusahaan_id JOIN lajur.pengguna u ON u.id=m.pengguna_id
 WHERE(m.perusahaan_id,m.pengguna_id)=(t,a)AND m.aktif AND c.aktif AND u.aktif AND m.peran='admin')INTO admin;
 IF NOT admin THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Pengaturan Pembelian hanya tersedia untuk admin perusahaan';END IF;
 SELECT *INTO h FROM lajur.kebijakan_pembelian77 WHERE perusahaan_id=t;
 RETURN jsonb_build_object('company_id',t,'revision',coalesce(h.revisi,0),'order_required',coalesce(h.wajib_pesanan,false),'can_edit',admin,'applies_to','new_purchases_and_postings');
END $$;
REVOKE ALL ON FUNCTION lajur.baca_kebijakan_pembelian77()FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.baca_kebijakan_pembelian77()TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.simpan_kebijakan_pembelian77(p_key uuid,p_base integer,p_required boolean,p_reason text)
RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h lajur.kebijakan_pembelian77%ROWTYPE;known lajur.riwayat_kebijakan_pembelian77%ROWTYPE;revision integer;replay boolean:=false;BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 PERFORM lajur.baca_kebijakan_pembelian77();
 IF p_key IS NULL OR p_base IS NULL OR p_base NOT BETWEEN 0 AND 999999 OR p_required IS NULL
 OR p_reason IS NULL OR length(btrim(p_reason))NOT BETWEEN 1 AND 240 OR p_reason~'[[:cntrl:]]'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian kebijakan Pembelian tidak sah';END IF;
 h:=lajur._kunci_kebijakan_pembelian77(t,true);
 SELECT *INTO known FROM lajur.riwayat_kebijakan_pembelian77 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(known.pengguna_id,known.basis_revisi,known.wajib_pesanan,known.alasan)IS DISTINCT FROM(a,p_base,p_required,btrim(p_reason))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request pengaturan dipakai isian berbeda';END IF;
  revision:=known.revisi;replay:=true;
 ELSE
  IF h.revisi<>p_base THEN RAISE EXCEPTION USING ERRCODE='40001',MESSAGE='Kebijakan berubah; muat pengaturan terbaru';END IF;
  revision:=h.revisi+1;
  INSERT INTO lajur.riwayat_kebijakan_pembelian77 VALUES(t,revision,p_base,p_key,a,p_required,btrim(p_reason),clock_timestamp());
  UPDATE lajur.kebijakan_pembelian77 SET revisi=revision,wajib_pesanan=p_required WHERE perusahaan_id=t;
  h.revisi:=revision;h.wajib_pesanan:=p_required;
 END IF;
 RETURN jsonb_build_object('company_id',t,'request_id',p_key,'committed_revision',revision,'replayed',replay,
  'revision',h.revisi,'order_required',h.wajib_pesanan,'can_edit',true,'applies_to','new_purchases_and_postings');
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_kebijakan_pembelian77(uuid,integer,boolean,text)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.simpan_kebijakan_pembelian77(uuid,integer,boolean,text)TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur._jaga_alur_pembelian77()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE h lajur.kebijakan_pembelian77%ROWTYPE;k text;root uuid;binding lajur.kebijakan_dokumen_pembelian77%ROWTYPE;BEGIN
 IF TG_TABLE_NAME='dokumen_pembelian65'THEN
  IF NEW.jenis='penawaran'THEN RETURN NEW;END IF;
  k:='document65';root:=NEW.id;
 ELSIF TG_TABLE_NAME='pembelian_barang_stok'THEN
  IF NEW.jenis<>'masuk'THEN RETURN NEW;END IF;
  k:='stock26';root:=NEW.akar_id;
  IF NEW.id<>root THEN
   PERFORM 1 FROM lajur.kebijakan_dokumen_pembelian77 WHERE(perusahaan_id,jenis,dokumen_id)=(NEW.perusahaan_id,k,root);
   IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='40001',MESSAGE='Kebijakan asal koreksi belum terikat';END IF;
   RETURN NEW;
  END IF;
 ELSIF TG_TABLE_NAME='perolehan_nonstok_kandidat'THEN k:='acquisition62';root:=NEW.id;
 ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber kebijakan tidak dikenal';END IF;
 h:=lajur._kunci_kebijakan_pembelian77(NEW.perusahaan_id,false);
 IF h.wajib_pesanan THEN
  IF k='stock26'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perusahaan mewajibkan Pemesanan; gunakan sumber penerimaan/tagihan Pemesanan yang sah';
  ELSIF k='document65'THEN
   IF NEW.jenis='pembelian'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perusahaan mewajibkan Pemesanan; bukan tagihan langsung';END IF;
  END IF;
 END IF;
 INSERT INTO lajur.kebijakan_dokumen_pembelian77(perusahaan_id,jenis,dokumen_id,revisi_kebijakan,wajib_pesanan)
 VALUES(NEW.perusahaan_id,k,root,h.revisi,h.wajib_pesanan);
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_alur_pembelian77()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE TRIGGER kebijakan_alur77 BEFORE INSERT ON lajur.dokumen_pembelian65 FOR EACH ROW EXECUTE FUNCTION lajur._jaga_alur_pembelian77();
CREATE TRIGGER kebijakan_alur77 BEFORE INSERT ON lajur.pembelian_barang_stok FOR EACH ROW EXECUTE FUNCTION lajur._jaga_alur_pembelian77();
CREATE TRIGGER kebijakan_alur77 BEFORE INSERT ON lajur.perolehan_nonstok_kandidat FOR EACH ROW EXECUTE FUNCTION lajur._jaga_alur_pembelian77();

CREATE FUNCTION lajur._sumber_memenuhi_pesanan77(t uuid,doc uuid,acquisition uuid)RETURNS boolean
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE h lajur.kebijakan_pembelian77%ROWTYPE;source_doc uuid;BEGIN
 h:=lajur._kunci_kebijakan_pembelian77(t,false);
 IF NOT h.wajib_pesanan THEN RETURN true;END IF;
 source_doc:=doc;
 IF source_doc IS NULL THEN
  SELECT dokumen_id INTO source_doc FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,perolehan_id)=(t,acquisition);
 END IF;
 IF source_doc IS NULL THEN RETURN false;END IF;
 RETURN EXISTS(SELECT FROM lajur.dokumen_pembelian65 d JOIN lajur.versi_dokumen_pembelian65 v
 ON(v.perusahaan_id,v.dokumen_id)=(d.perusahaan_id,d.id)
 WHERE(d.perusahaan_id,d.id,d.jenis)=(t,source_doc,'pesanan')
 AND v.revisi=(SELECT max(v2.revisi)FROM lajur.versi_dokumen_pembelian65 v2 WHERE(v2.perusahaan_id,v2.dokumen_id)=(t,source_doc))
 AND v.status='disetujui');
END $$;
REVOKE ALL ON FUNCTION lajur._sumber_memenuhi_pesanan77(uuid,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._jaga_asal_perolehan_pembelian77()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 -- Identity65 is inserted after62 acquisition, so validate the real parent
 -- at COMMIT. Do not grandfather unposted acquisitions by draft creation time.
 IF NOT lajur._sumber_memenuhi_pesanan77(NEW.perusahaan_id,NULL,NEW.id)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perolehan baru harus terhubung ke Pemesanan Pembelian yang sah';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_asal_perolehan_pembelian77()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER kebijakan_asal77 AFTER INSERT ON lajur.perolehan_nonstok_kandidat
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_asal_perolehan_pembelian77();

CREATE FUNCTION lajur._kunci_posting_kebijakan77()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF NEW.jenis IN('dp','akui')THEN PERFORM lajur._kunci_kebijakan_pembelian77(NEW.perusahaan_id,false);END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_posting_kebijakan77()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE TRIGGER kebijakan_posting77 BEFORE INSERT ON lajur.peristiwa_pembelian_aset65 FOR EACH ROW EXECUTE FUNCTION lajur._kunci_posting_kebijakan77();
CREATE TRIGGER kebijakan_posting77 BEFORE INSERT ON lajur.event_nonstok_kandidat FOR EACH ROW EXECUTE FUNCTION lajur._kunci_posting_kebijakan77();

CREATE FUNCTION lajur._jaga_posting_kebijakan77()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE valid boolean;BEGIN
 -- Settlement, refunds and linked reversals remain under their own canonical
 -- authorization; this policy never creates another payment or journal engine.
 IF NEW.jenis NOT IN('dp','akui')THEN RETURN NULL;END IF;
 IF TG_TABLE_NAME='peristiwa_pembelian_aset65'THEN
  valid:=lajur._sumber_memenuhi_pesanan77(NEW.perusahaan_id,NEW.dokumen_id,NULL);
 ELSE valid:=lajur._sumber_memenuhi_pesanan77(NEW.perusahaan_id,NULL,NEW.perolehan_id);END IF;
 IF NOT valid THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Posting pembelian baru memerlukan Pemesanan asli yang masih disetujui';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_posting_kebijakan77()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER kebijakan_posting_valid77 AFTER INSERT ON lajur.peristiwa_pembelian_aset65
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_posting_kebijakan77();
CREATE CONSTRAINT TRIGGER kebijakan_posting_valid77 AFTER INSERT ON lajur.event_nonstok_kandidat
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_posting_kebijakan77();

CREATE FUNCTION lajur.baca_permintaan_kebijakan_pembelian77(p_key uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;p jsonb;k lajur.riwayat_kebijakan_pembelian77%ROWTYPE;BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF p_key IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan wajib';END IF;
 p:=lajur.baca_kebijakan_pembelian77();
 SELECT *INTO k FROM lajur.riwayat_kebijakan_pembelian77 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 -- Absence is NOT a terminal rejection: an identical request may be in flight.
 IF NOT FOUND THEN RETURN jsonb_build_object('status','not_found');END IF;
 IF k.pengguna_id<>a THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Permintaan bukan milik aktor ini';END IF;
 RETURN jsonb_build_object('status','committed','receipt',p||jsonb_build_object('request_id',p_key,'committed_revision',k.revisi,'replayed',true));
END $$;
REVOKE ALL ON FUNCTION lajur.baca_permintaan_kebijakan_pembelian77(uuid)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.baca_permintaan_kebijakan_pembelian77(uuid)TO lajur_pilot_a,lajur_pilot_b;
