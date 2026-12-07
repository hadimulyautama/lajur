-- Private request bridge. Root key stays the canonical journal request key.
-- All financial receipts are delayed until canonical journal + domain entry exist.
CREATE FUNCTION lajur._kunci_request_aset62(p_t uuid,p_keys uuid[])RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h integer;
BEGIN
 IF p_t IS NULL OR p_keys IS NULL OR coalesce(array_length(p_keys,1),0)=0 OR array_position(p_keys,NULL)IS NOT NULL THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan aset tidak sah';END IF;
 FOR h IN SELECT DISTINCT hashtext(p_t::text||'/'||x::text)n FROM unnest(p_keys)x ORDER BY n LOOP
  IF EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND objsubid=2 AND classid IN(7146072,7146081,7146095,7146097))AND NOT EXISTS(
   SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND objsubid=2 AND classid=7146071 AND objid=((h::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci seluruh permintaan harus mendahului dokumen aset';END IF;
 END LOOP;
 FOR h IN SELECT DISTINCT hashtext(p_t::text||'/'||x::text)n FROM unnest(p_keys)x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146071,h);
 END LOOP;
END $$;

CREATE FUNCTION lajur._mulai_request_keuangan_aset62(p_key uuid,p_jalur text,p_payload jsonb,p_hasil uuid)RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;r lajur.request_aset_kandidat%ROWTYPE;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_key IS NULL OR p_hasil IS NULL OR p_jalur IS NULL OR p_jalur NOT IN('register','penawaran','perolehan','nonstok','penerimaan','penyusutan','posting_susut','koreksi_susut','profil_akun')OR jsonb_typeof(p_payload)IS DISTINCT FROM'object'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan aset tidak sah';END IF;
 PERFORM lajur._kunci_request_aset62(t,ARRAY[p_key]);
 SELECT * INTO r FROM lajur.request_aset_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.pengguna_id,r.jalur,r.payload,r.hasil_id)IS DISTINCT FROM(a,p_jalur,p_payload,p_hasil)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan dengan tindakan, pengguna atau isi berbeda';END IF;
  RETURN false;
 END IF;
 PERFORM lajur.kunci_request_biaya(t,ARRAY[p_key]);
 PERFORM lajur.cek_request_baru_biaya(t,p_key);
 RETURN true;
END $$;

CREATE OR REPLACE FUNCTION lajur.klaim_request_aset_kandidat(p_key uuid,p_jalur text,p_payload jsonb,p_hasil uuid)RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;
BEGIN
 IF NOT lajur._mulai_request_keuangan_aset62(p_key,p_jalur,p_payload,p_hasil)THEN RETURN false;END IF;
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id)
 VALUES(t,p_key,a,p_jalur,p_payload,p_hasil);
 RETURN true;
END $$;

CREATE FUNCTION lajur._selesai_request_keuangan_aset62(p_key uuid,p_jalur text,p_payload jsonb,p_hasil uuid)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h integer;valid boolean;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();h:=hashtext(t::text||'/'||p_key::text);
 IF NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND objsubid=2 AND classid=7146071
  AND objid=((h::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci permintaan finansial tidak dimiliki';END IF;
 SELECT EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.audit_posting ap ON(ap.perusahaan_id,ap.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE(j.perusahaan_id,j.id,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf,ap.pengguna_id)=(t,p_hasil,p_key,a,p_hasil,1,a))INTO valid;
 IF valid IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal kanonis dan audit hasil aset tidak sesuai';END IF;
 IF p_jalur='nonstok'THEN
  SELECT EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload))INTO valid;
 ELSIF p_jalur='posting_susut'THEN
  SELECT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload))INTO valid;
 ELSIF p_jalur='koreksi_susut'THEN
  SELECT EXISTS(SELECT FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload))INTO valid;
 ELSE valid:=false;END IF;
 IF valid IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber bertipe finansial aset tidak sesuai';END IF;
 INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id)VALUES(t,p_key,a,p_jalur,p_payload,p_hasil);
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_request_aset62(uuid,uuid[]),lajur._mulai_request_keuangan_aset62(uuid,text,jsonb,uuid),lajur._selesai_request_keuangan_aset62(uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;
