-- Explicit account mapping belongs to one asset, never a seeded company policy.
CREATE TABLE lajur.profil_akun_aset62(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi>0),
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 akun_aset text NOT NULL,akun_dp text NOT NULL,akun_utang text NOT NULL,akun_beban text,akun_akumulasi text,
 referensi text NOT NULL CHECK(length(btrim(referensi))BETWEEN 1 AND 240),waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,aset_id,revisi),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_aset)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_dp)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_utang)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_beban)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_akumulasi)REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(akun_aset<>akun_dp AND akun_aset<>akun_utang AND akun_dp<>akun_utang),CHECK((akun_beban IS NULL)=(akun_akumulasi IS NULL))
);
ALTER TABLE lajur.profil_akun_aset62 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.profil_akun_aset62 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.profil_akun_aset62 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.profil_akun_aset62 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.profil_akun_aset62 FROM PUBLIC;

CREATE FUNCTION lajur._akun_aset_nonkas62(p_t uuid,p_akun text)RETURNS boolean
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode,r.kategori,r.saldo_normal,r.aktif)=(p_t,p_akun,'aset','debit',true)
 AND NOT lajur.akun_biaya_terutang_sesuai(p_t,p_akun,'kas')
 AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(p_t,p_akun)AND z.aktif))
 AND NOT EXISTS(SELECT FROM lajur.profil_persediaan WHERE(perusahaan_id,akun_persediaan)=(p_t,p_akun))
 AND NOT EXISTS(SELECT FROM lajur.peristiwa_stok WHERE(perusahaan_id,akun_persediaan)=(p_t,p_akun))
$$;

CREATE FUNCTION lajur.simpan_profil_akun_aset62(p_asset uuid,p_key uuid,p_rev integer,p_data jsonb)RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;receipt_profile lajur.profil_akun_aset62%ROWTYPE;h uuid;rev integer;k text;expense text;accum text;prior_profile lajur.profil_akun_aset62%ROWTYPE;asset_mode text;finance boolean;lock_id integer;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_asset IS NULL OR p_key IS NULL OR p_rev IS NULL OR p_rev<0 OR jsonb_typeof(p_data)IS DISTINCT FROM'object'
 OR(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM ARRAY['akun_akumulasi','akun_aset','akun_beban','akun_dp','akun_utang','referensi']THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pemetaan akun aset tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['akun_aset','akun_dp','akun_utang','akun_beban','akun_akumulasi','referensi']LOOP
  IF(jsonb_typeof(p_data->k)IS DISTINCT FROM'string'AND NOT(k IN('akun_beban','akun_akumulasi')AND jsonb_typeof(p_data->k)='null'))OR length(p_data->>k)>240 OR(p_data->>k)~'[[:cntrl:]]'OR(p_data->>k)~U&'[\007F-\009F]'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa isian akun dan referensi';END IF;
 END LOOP;
 payload:=jsonb_build_object('aset',p_asset,'revisi',p_rev,'data',p_data);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'profil_akun',payload,p_asset);
 SELECT * INTO receipt_profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN RETURN receipt_profile.revisi;END IF;
 SELECT id INTO h FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text||'/'||p_asset::text));
 IF h IS NOT NULL THEN
  PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||h::text,0));
  PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,h)FOR UPDATE;
 END IF;
 SELECT mode INTO asset_mode FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR UPDATE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 SELECT EXISTS(SELECT FROM lajur.event_nonstok_kandidat e JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.id)=(e.perusahaan_id,e.perolehan_id)
 WHERE(h.perusahaan_id,h.aset_id)=(t,p_asset)AND e.jenis<>'buat')INTO finance;
 SELECT * INTO prior_profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,p_asset)ORDER BY revisi DESC LIMIT 1;
 expense:=nullif(p_data->>'akun_beban','');accum:=nullif(p_data->>'akun_akumulasi','');
 IF finance AND NOT(prior_profile.perusahaan_id IS NOT NULL AND prior_profile.akun_beban IS NULL AND prior_profile.akun_akumulasi IS NULL
 AND expense IS NOT NULL AND accum IS NOT NULL
 AND(prior_profile.akun_aset,prior_profile.akun_dp,prior_profile.akun_utang)IS NOT DISTINCT FROM(p_data->>'akun_aset',p_data->>'akun_dp',p_data->>'akun_utang')
 AND NOT EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset))
 AND NOT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset)))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun perolehan telah digunakan. Hanya melengkapi akun penyusutan yang kosong sebelum rencana diperbolehkan; saldo tidak dipindah';END IF;
 IF asset_mode='dengan'AND(expense IS NULL OR accum IS NULL)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Lengkapi akun beban dan akumulasi untuk aset Dengan Penyusutan sebelum transaksi';END IF;
 SELECT coalesce(max(revisi),0)INTO rev FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,p_asset);
 IF rev<>p_rev THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi pemetaan akun berubah. Tinjau ulang';END IF;
 FOR lock_id IN SELECT DISTINCT hashtext(t::text||'/'||account)n FROM unnest(ARRAY[p_data->>'akun_aset',p_data->>'akun_dp'])account ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146099,lock_id);
 END LOOP;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 IF NOT lajur._akun_aset_nonkas62(t,p_data->>'akun_aset')OR NOT lajur._akun_aset_nonkas62(t,p_data->>'akun_dp')
 OR NOT lajur.akun_biaya_terutang_sesuai(t,p_data->>'akun_utang','utang')THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilih aset tetap/uang muka nonkas bukan kontrol persediaan, serta utang aktif yang sah';END IF;
 expense:=nullif(p_data->>'akun_beban','');accum:=nullif(p_data->>'akun_akumulasi','');
 IF(expense IS NULL)<>(accum IS NULL)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun beban dan akumulasi diisi berpasangan';END IF;
 IF expense IS NOT NULL AND(NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode,r.kategori,r.saldo_normal,r.aktif)=(t,expense,'beban','debit',true)
 AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(t,expense)AND z.aktif))
 OR NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode,r.kategori,r.saldo_normal,r.aktif)=(t,accum,'aset','kredit',true)
 AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(t,accum)AND z.aktif)))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilih beban penyusutan/debit dan akumulasi/aset kredit aktif yang dapat diposting';END IF;
 INSERT INTO lajur.profil_akun_aset62 VALUES(t,p_asset,rev+1,p_key,a,p_data->>'akun_aset',p_data->>'akun_dp',p_data->>'akun_utang',expense,accum,btrim(p_data->>'referensi'),clock_timestamp());
 RETURN rev+1;
END $$;
REVOKE ALL ON FUNCTION lajur._akun_aset_nonkas62(uuid,text),lajur.simpan_profil_akun_aset62(uuid,uuid,integer,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.simpan_profil_akun_aset62(uuid,uuid,integer,jsonb)TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur._jaga_kontrol_persediaan_aset62()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM pg_advisory_xact_lock(7146099,hashtext(NEW.perusahaan_id::text||'/'||NEW.akun_persediaan));
 IF EXISTS(SELECT FROM lajur.profil_akun_aset62 p WHERE p.perusahaan_id=NEW.perusahaan_id AND NEW.akun_persediaan IN(p.akun_aset,p.akun_dp)
 AND NOT EXISTS(SELECT FROM lajur.profil_akun_aset62 newer WHERE(newer.perusahaan_id,newer.aset_id)=(p.perusahaan_id,p.aset_id)AND newer.revisi>p.revisi))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun aset tetap/uang muka tidak boleh menjadi kontrol persediaan';END IF;RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_kontrol_persediaan_aset62()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;
CREATE TRIGGER jaga_kontrol_aset62 BEFORE INSERT OR UPDATE OF akun_persediaan ON lajur.profil_persediaan FOR EACH ROW EXECUTE FUNCTION lajur._jaga_kontrol_persediaan_aset62();
