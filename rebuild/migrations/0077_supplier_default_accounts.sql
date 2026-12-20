-- PRIVATE candidate only. Not registered/activated as schema77.
-- Existing roles only; no account seed and no financial journal writer.
-- Installer must use the existing lajur_pilot_owner ownership protocol.
CREATE TABLE lajur.profil_akun_pembelian77 (
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),
 revisi integer NOT NULL CHECK(revisi>0),
 permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL,
 akun_dp text NOT NULL,
 akun_utang text NOT NULL,
 referensi text NOT NULL CHECK(char_length(referensi) BETWEEN 1 AND 240),
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,revisi),
 UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(pengguna_id,perusahaan_id) REFERENCES lajur.keanggotaan(pengguna_id,perusahaan_id),
 FOREIGN KEY(perusahaan_id,akun_dp) REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_utang) REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(akun_dp<>akun_utang)
);
ALTER TABLE lajur.profil_akun_pembelian77 OWNER TO lajur_pilot_owner;
ALTER TABLE lajur.profil_akun_pembelian77 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.profil_akun_pembelian77 FORCE ROW LEVEL SECURITY;
CREATE POLICY profil_akun_pembelian77_tenant ON lajur.profil_akun_pembelian77
 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
 WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
REVOKE ALL ON lajur.profil_akun_pembelian77 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE TRIGGER profil_tetap BEFORE UPDATE OR DELETE OR TRUNCATE
 ON lajur.profil_akun_pembelian77 FOR EACH STATEMENT
 EXECUTE FUNCTION lajur.larang_ubah_buku();

-- Also validates a frozen historical advance account without requiring a NEW mapping.
-- Corrections retain the original account; a misclassified legacy AR requires explicit correction.
CREATE FUNCTION lajur._validasi_dp_pembelian77(t uuid,dp text)RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
BEGIN
 IF dp IS NULL OR char_length(dp)NOT BETWEEN 1 AND 80 OR dp<>btrim(dp)OR dp~'[[:cntrl:]]'
 OR NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,dp)
  AND r.aktif AND r.kategori='aset'AND r.saldo_normal='debit'
  AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE(ch.perusahaan_id,ch.induk_kode)=(t,dp)AND ch.aktif))
 OR dp='1100'OR lajur.akun_biaya_terutang_sesuai(t,dp,'kas')OR lajur.akun_faktur_jasa(t,dp,'piutang')
 OR EXISTS(SELECT FROM lajur.profil_persediaan p WHERE(p.perusahaan_id,p.akun_persediaan)=(t,dp))
 OR EXISTS(SELECT FROM lajur.peristiwa_stok p WHERE(p.perusahaan_id,p.akun_persediaan)=(t,dp))THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun DP harus aktif terinci, bukan Kas, Piutang, atau kontrol Persediaan';
 END IF;
END $$;
ALTER FUNCTION lajur._validasi_dp_pembelian77(uuid,text)OWNER TO lajur_pilot_owner;
REVOKE ALL ON FUNCTION lajur._validasi_dp_pembelian77(uuid,text)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._validasi_akun_pembelian77(t uuid,dp text,utang text)RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE n integer;
BEGIN
 IF dp IS NULL OR utang IS NULL OR dp=utang OR char_length(dp) NOT BETWEEN 1 AND 80
 OR char_length(utang) NOT BETWEEN 1 AND 80 OR dp~'[[:cntrl:]]' OR utang~'[[:cntrl:]]' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pemetaan akun Pembelian tidak sah';
 END IF;
 -- Read-only validator is safe in existing preview snapshots.
 SELECT count(*) INTO n FROM lajur.rekening r
 WHERE r.perusahaan_id=t AND r.kode IN(dp,utang) AND r.aktif
 AND NOT EXISTS(SELECT FROM lajur.rekening ch
   WHERE(ch.perusahaan_id,ch.induk_kode)=(t,r.kode)AND ch.aktif)
 AND CASE WHEN r.kode=dp THEN r.kategori='aset'AND r.saldo_normal='debit'
          ELSE r.kategori='liabilitas'AND r.saldo_normal='kredit'END;
 IF n<>2 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Default Pembelian harus memakai akun aktif terinci milik perusahaan ini';
 END IF;
 PERFORM lajur._validasi_dp_pembelian77(t,dp);
END $$;
ALTER FUNCTION lajur._validasi_akun_pembelian77(uuid,text,text)OWNER TO lajur_pilot_owner;
REVOKE ALL ON FUNCTION lajur._validasi_akun_pembelian77(uuid,text,text)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.akun_pembelian_default77()RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;p lajur.profil_akun_pembelian77%ROWTYPE;
BEGIN
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur.konteks()k;
 IF NOT EXISTS(SELECT FROM lajur.keanggotaan m JOIN lajur.perusahaan c ON c.id=m.perusahaan_id
  JOIN lajur.pengguna u ON u.id=m.pengguna_id
  WHERE(m.pengguna_id,m.perusahaan_id)=(a,t)AND m.aktif AND c.aktif AND u.aktif AND m.peran='admin')THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Pemetaan Pembelian tidak tersedia';
 END IF;
 -- Pure reader: no row/advisory lock in read-only previews.
 SELECT * INTO p FROM lajur.profil_akun_pembelian77 x
 WHERE x.perusahaan_id=t ORDER BY x.revisi DESC LIMIT 1;
 IF NOT FOUND THEN
  RAISE EXCEPTION USING ERRCODE='55000',MESSAGE='Default akun DP dan Utang Pembelian belum ditetapkan untuk perusahaan ini';
 END IF;
 PERFORM lajur._validasi_akun_pembelian77(t,p.akun_dp,p.akun_utang);
 RETURN jsonb_build_object('company_id',t,'revision',p.revisi,'advance_account',p.akun_dp,'payable_account',p.akun_utang);
END $$;
ALTER FUNCTION lajur.akun_pembelian_default77()OWNER TO lajur_pilot_owner;
REVOKE ALL ON FUNCTION lajur.akun_pembelian_default77()
 FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.akun_pembelian_default77()TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.kunci_akun_pembelian_default77(expected_revision integer DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;profile jsonb;
BEGIN
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur.konteks()k;
 IF expected_revision IS NOT NULL AND expected_revision<1 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi default akun tidak sah';
 END IF;
 -- Shared financial readers run concurrently; the metadata setter takes exclusive.
 PERFORM pg_advisory_xact_lock_shared(hashtextextended('lajur/purchase-default77/'||t::text,0));
 profile:=lajur.akun_pembelian_default77();
 IF expected_revision IS NOT NULL AND(profile->>'revision')::integer<>expected_revision THEN
  RAISE EXCEPTION USING ERRCODE='40001',MESSAGE='Default akun berubah sejak pratinjau';
 END IF;
 PERFORM 1 FROM lajur.rekening x WHERE x.perusahaan_id=t
 AND x.kode IN(profile->>'advance_account',profile->>'payable_account')ORDER BY x.kode FOR SHARE;
 PERFORM lajur._validasi_akun_pembelian77(t,profile->>'advance_account',profile->>'payable_account');
 RETURN profile;
END $$;
ALTER FUNCTION lajur.kunci_akun_pembelian_default77(integer)OWNER TO lajur_pilot_owner;
REVOKE ALL ON FUNCTION lajur.kunci_akun_pembelian_default77(integer)
 FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.kunci_akun_pembelian_default77(integer)TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.simpan_akun_pembelian_default77(key uuid,revision integer,dp text,utang text,reason text)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;p lajur.profil_akun_pembelian77%ROWTYPE;current_revision integer;
BEGIN
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur.konteks()k;
 IF NOT EXISTS(SELECT FROM lajur.keanggotaan m JOIN lajur.perusahaan c ON c.id=m.perusahaan_id
  JOIN lajur.pengguna u ON u.id=m.pengguna_id
  WHERE(m.pengguna_id,m.perusahaan_id)=(a,t)AND m.aktif AND c.aktif AND u.aktif AND m.peran='admin')THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Pemetaan Pembelian tidak tersedia';
 END IF;
 IF key IS NULL OR revision IS NULL OR revision<0 OR revision>2147483646
 OR reason IS NULL OR char_length(btrim(reason))NOT BETWEEN 1 AND 240 OR reason~'[[:cntrl:]]'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, versi dan alasan pemetaan wajib diisi';
 END IF;
 reason:=btrim(reason);
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/purchase-default77/'||t::text,0));
 SELECT * INTO p FROM lajur.profil_akun_pembelian77 x
 WHERE(x.perusahaan_id,x.permintaan_id)=(t,key);
 IF FOUND THEN
  IF(p.pengguna_id,p.revisi,p.akun_dp,p.akun_utang,p.referensi)
     IS DISTINCT FROM(a,revision+1,dp,utang,reason)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan pemetaan sudah digunakan untuk isian lain';
  END IF;
  RETURN jsonb_build_object('company_id',t,'revision',p.revisi,'request_id',p.permintaan_id);
 END IF;
 SELECT coalesce(max(x.revisi),0) INTO current_revision
 FROM lajur.profil_akun_pembelian77 x WHERE x.perusahaan_id=t;
 IF current_revision<>revision THEN
  RAISE EXCEPTION USING ERRCODE='40001',MESSAGE='Pemetaan sudah berubah; periksa versi terbaru';
 END IF;
 PERFORM 1 FROM lajur.rekening x WHERE x.perusahaan_id=t AND x.kode IN(dp,utang)ORDER BY x.kode FOR SHARE;
 PERFORM lajur._validasi_akun_pembelian77(t,dp,utang);
 INSERT INTO lajur.profil_akun_pembelian77
  (perusahaan_id,revisi,permintaan_id,pengguna_id,akun_dp,akun_utang,referensi)
 VALUES(t,revision+1,key,a,dp,utang,reason);
 RETURN jsonb_build_object('company_id',t,'revision',revision+1,'request_id',key);
END $$;
ALTER FUNCTION lajur.simpan_akun_pembelian_default77(uuid,integer,text,text,text)OWNER TO lajur_pilot_owner;
REVOKE ALL ON FUNCTION lajur.simpan_akun_pembelian_default77(uuid,integer,text,text,text)
 FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.simpan_akun_pembelian_default77(uuid,integer,text,text,text)
 TO lajur_pilot_a,lajur_pilot_b;

-- Called after canonical request/replay checks, before any new business posting.
-- This validates the already-bound command; it never rewrites stored receipts.
CREATE FUNCTION lajur.verifikasi_default_pembelian77(data jsonb,dp_key text,utang_key text,write_mode boolean DEFAULT false)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE profile jsonb;
BEGIN
 IF jsonb_typeof(data)IS DISTINCT FROM'object'OR write_mode IS NULL
 OR(dp_key IS NOT NULL AND dp_key NOT IN('akun_dp','advance_account'))
 OR(utang_key IS NOT NULL AND utang_key NOT IN('akun_utang','payable_account'))
 OR(dp_key IS NULL AND utang_key IS NULL)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bentuk pemeriksaan default Pembelian tidak sah';
 END IF;
 IF write_mode THEN profile:=lajur.kunci_akun_pembelian_default77(NULL);
 ELSE profile:=lajur.akun_pembelian_default77();END IF;
 IF(dp_key IS NOT NULL AND data->>dp_key IS DISTINCT FROM profile->>'advance_account')
 OR(utang_key IS NOT NULL AND data->>utang_key IS DISTINCT FROM profile->>'payable_account')THEN
  RAISE EXCEPTION USING ERRCODE='40001',MESSAGE='Akun berbeda dari default Pembelian; muat ulang pratinjau';
 END IF;
END $$;
ALTER FUNCTION lajur.verifikasi_default_pembelian77(jsonb,text,text,boolean)OWNER TO lajur_pilot_owner;
REVOKE ALL ON FUNCTION lajur.verifikasi_default_pembelian77(jsonb,text,text,boolean)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Projection is appended only AFTER the canonical order reader validates scope.
-- A missing/invalid mapping blocks new DP in the form, not reading its history.
CREATE FUNCTION lajur.proyeksi_default_pembelian77()RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE profile jsonb;t uuid;dp_name text;ap_name text;
BEGIN
 BEGIN profile:=lajur.akun_pembelian_default77();
 EXCEPTION WHEN SQLSTATE '55000' THEN
  RETURN jsonb_build_object('purchase_defaults',NULL,'purchase_defaults_issue','setup_required');
 WHEN SQLSTATE '22023' THEN
  RETURN jsonb_build_object('purchase_defaults',NULL,'purchase_defaults_issue','invalid');
 END;
 t:=(profile->>'company_id')::uuid;
 SELECT nama INTO STRICT dp_name FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,profile->>'advance_account');
 SELECT nama INTO STRICT ap_name FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,profile->>'payable_account');
 RETURN jsonb_build_object('purchase_defaults',jsonb_build_object('company_id',t,'revision',(profile->>'revision')::integer,
  'advance_account',jsonb_build_object('value',profile->>'advance_account','label',(profile->>'advance_account')||' · '||dp_name),
  'payable_account',jsonb_build_object('value',profile->>'payable_account','label',(profile->>'payable_account')||' · '||ap_name)),
  'purchase_defaults_issue',NULL);
END $$;
ALTER FUNCTION lajur.proyeksi_default_pembelian77()OWNER TO lajur_pilot_owner;
REVOKE ALL ON FUNCTION lajur.proyeksi_default_pembelian77()
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
