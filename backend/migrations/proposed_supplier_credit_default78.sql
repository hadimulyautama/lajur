-- Company default for the supplier credit account used by purchase returns.
-- Additive metadata only: no journal, stock, document, role or existing object changes.
-- The caller supplies the transaction.
DO $pre78$BEGIN
 IF current_setting('server_version_num')<>'180007' THEN RAISE EXCEPTION 'PostgreSQL 18.7 required';END IF;
 IF to_regclass('lajur.profil_akun_pembelian77')IS NULL OR to_regprocedure('lajur.akun_pembelian_default77()')IS NULL
 OR to_regclass('lajur.akun_kontrol_pemasok68')IS NULL THEN RAISE EXCEPTION 'Purchase default predecessor required';END IF;
 IF to_regclass('lajur.profil_akun_kredit_pemasok78')IS NOT NULL THEN RAISE EXCEPTION 'Already installed';END IF;
END $pre78$;
SET LOCAL ROLE lajur_pilot_owner;
-- No foreign keys: they would add triggers to sealed tables and change the pinned
-- startup catalogue. Rows come only from the writer below, which takes company
-- and user from konteks() and locks and checks the account; they never change.
CREATE TABLE lajur.profil_akun_kredit_pemasok78(
 perusahaan_id uuid NOT NULL,
 revisi integer NOT NULL CHECK(revisi>0),
 permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL,
 akun_kredit text NOT NULL,
 referensi text NOT NULL CHECK(char_length(referensi)BETWEEN 1 AND 240),
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,revisi),
 UNIQUE(perusahaan_id,permintaan_id)
);
ALTER TABLE lajur.profil_akun_kredit_pemasok78 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.profil_akun_kredit_pemasok78 FORCE ROW LEVEL SECURITY;
CREATE POLICY profil_akun_kredit_pemasok78_tenant ON lajur.profil_akun_kredit_pemasok78
 USING(perusahaan_id=(SELECT k.perusahaan_id FROM lajur.konteks()k))
 WITH CHECK(perusahaan_id=(SELECT k.perusahaan_id FROM lajur.konteks()k));
CREATE TRIGGER profil_tetap BEFORE DELETE OR UPDATE OR TRUNCATE ON lajur.profil_akun_kredit_pemasok78
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.profil_akun_kredit_pemasok78 FROM PUBLIC;

-- The same account conditions the return writer applies; its source-specific
-- ones (goods received accrual, asset lines) stay with that writer.
CREATE FUNCTION lajur._akun_kredit_pemasok_sesuai78(t uuid,kode_akun text)RETURNS boolean
LANGUAGE plpgsql STABLE SET search_path TO 'pg_catalog' AS $$
BEGIN
 RETURN EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,kode_akun)AND r.aktif
  AND r.kategori='aset'AND r.saldo_normal='debit'
  AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE ch.perusahaan_id=t AND ch.induk_kode=r.kode AND ch.aktif))
  AND NOT lajur.akun_biaya_terutang_sesuai(t,kode_akun,'kas')
  AND NOT lajur.akun_faktur_jasa(t,kode_akun,'piutang')
  AND NOT EXISTS(SELECT FROM lajur.profil_persediaan WHERE perusahaan_id=t AND kode_akun IN(akun_persediaan,akun_hpp))
  AND NOT EXISTS(SELECT FROM lajur.akun_kontrol_pemasok68 WHERE(perusahaan_id,kode)=(t,kode_akun));
END $$;
REVOKE ALL ON FUNCTION lajur._akun_kredit_pemasok_sesuai78(uuid,text)FROM PUBLIC;

CREATE FUNCTION lajur.akun_kredit_pemasok_default78()RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path TO 'pg_catalog' AS $$
DECLARE t uuid;a uuid;p lajur.profil_akun_kredit_pemasok78%ROWTYPE;label text;
BEGIN
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur.konteks()k;
 IF NOT EXISTS(SELECT FROM lajur.keanggotaan m JOIN lajur.perusahaan c ON c.id=m.perusahaan_id
  JOIN lajur.pengguna u ON u.id=m.pengguna_id
  WHERE(m.pengguna_id,m.perusahaan_id)=(a,t)AND m.aktif AND c.aktif AND u.aktif AND m.peran='admin')THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Pemetaan Pembelian tidak tersedia';END IF;
 SELECT * INTO p FROM lajur.profil_akun_kredit_pemasok78 x WHERE x.perusahaan_id=t ORDER BY x.revisi DESC LIMIT 1;
 IF NOT FOUND THEN RETURN jsonb_build_object('company_id',t,'revision',0,'account',NULL,'valid',false);END IF;
 SELECT r.kode||' · '||r.nama INTO label FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,p.akun_kredit);
 RETURN jsonb_build_object('company_id',t,'revision',p.revisi,
  'account',jsonb_build_object('value',p.akun_kredit,'label',label),'valid',lajur._akun_kredit_pemasok_sesuai78(t,p.akun_kredit));
END $$;

CREATE FUNCTION lajur.simpan_akun_kredit_pemasok_default78(key uuid,revision integer,kredit text,reason text)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path TO 'pg_catalog' AS $$
DECLARE t uuid;a uuid;p lajur.profil_akun_kredit_pemasok78%ROWTYPE;current_revision integer;
BEGIN
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur.konteks()k;
 IF NOT EXISTS(SELECT FROM lajur.keanggotaan m JOIN lajur.perusahaan c ON c.id=m.perusahaan_id
  JOIN lajur.pengguna u ON u.id=m.pengguna_id
  WHERE(m.pengguna_id,m.perusahaan_id)=(a,t)AND m.aktif AND c.aktif AND u.aktif AND m.peran='admin')THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Pemetaan Pembelian tidak tersedia';END IF;
 IF key IS NULL OR revision IS NULL OR revision<0 OR revision>1000000 OR kredit IS NULL OR char_length(kredit)NOT BETWEEN 1 AND 64
 OR kredit~'[[:cntrl:]]'OR reason IS NULL OR char_length(btrim(reason))NOT BETWEEN 1 AND 240 OR reason~'[[:cntrl:]]'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, versi, akun dan alasan pemetaan wajib diisi';END IF;
 reason:=btrim(reason);
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/supplier-credit-default78/'||t::text,0));
 SELECT * INTO p FROM lajur.profil_akun_kredit_pemasok78 x WHERE(x.perusahaan_id,x.permintaan_id)=(t,key);
 IF FOUND THEN
  IF(p.pengguna_id,p.revisi,p.akun_kredit,p.referensi)IS DISTINCT FROM(a,revision+1,kredit,reason)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan pemetaan sudah digunakan untuk isian lain';END IF;
  RETURN jsonb_build_object('company_id',t,'revision',p.revisi,'request_id',p.permintaan_id);
 END IF;
 SELECT coalesce(max(x.revisi),0)INTO current_revision FROM lajur.profil_akun_kredit_pemasok78 x WHERE x.perusahaan_id=t;
 IF current_revision<>revision THEN
  RAISE EXCEPTION USING ERRCODE='40001',MESSAGE='Pemetaan sudah berubah; periksa versi terbaru';END IF;
 PERFORM 1 FROM lajur.rekening x WHERE(x.perusahaan_id,x.kode)=(t,kredit)FOR SHARE;
 IF NOT lajur._akun_kredit_pemasok_sesuai78(t,kredit)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun aset aktif yang terpisah dari kas, persediaan, piutang pelanggan, utang dan pajak';END IF;
 INSERT INTO lajur.profil_akun_kredit_pemasok78(perusahaan_id,revisi,permintaan_id,pengguna_id,akun_kredit,referensi)
 VALUES(t,revision+1,key,a,kredit,reason);
 RETURN jsonb_build_object('company_id',t,'revision',revision+1,'request_id',key);
END $$;
REVOKE ALL ON FUNCTION lajur.akun_kredit_pemasok_default78(),lajur.simpan_akun_kredit_pemasok_default78(uuid,integer,text,text)FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.akun_kredit_pemasok_default78(),lajur.simpan_akun_kredit_pemasok_default78(uuid,integer,text,text)TO lajur_pilot_a,lajur_pilot_b;
RESET ROLE;
