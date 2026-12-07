-- Fresh isolated synthetic candidate. Exact terminal reversal, no replacement/auto-resume.
CREATE TABLE lajur.koreksi_susut_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,asal_id uuid NOT NULL,id uuid NOT NULL,permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),jurnal_id uuid NOT NULL,tanggal date NOT NULL,jumlah bigint NOT NULL CHECK(jumlah>0),
 payload jsonb NOT NULL,snapshot jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT current_timestamp,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,asal_id),UNIQUE(perusahaan_id,permintaan_id),
 CHECK(jurnal_id=id AND id<>permintaan_id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.rencana_susut_aset_kandidat(perusahaan_id,aset_id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.entry_susut_kandidat(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id)
);
ALTER TABLE lajur.koreksi_susut_kandidat ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.koreksi_susut_kandidat FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.koreksi_susut_kandidat USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.koreksi_susut_kandidat FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.koreksi_susut_kandidat FROM PUBLIC;

CREATE FUNCTION lajur.snapshot_koreksi_susut_kandidat(p_asset uuid,p_source uuid,p_data jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;e lajur.entry_susut_kandidat%ROWTYPE;header jsonb;lines jsonb;history jsonb;periods jsonb;k text;profile jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_data IS NULL OR jsonb_typeof(p_data)<>'object'OR(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM ARRAY['alasan','konfirmasi','referensi','scope']THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field koreksi tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['alasan','konfirmasi','referensi','scope']LOOP
  IF jsonb_typeof(p_data->k)<>'string'OR length(btrim(p_data->>k))NOT BETWEEN 1 AND 240 OR(p_data->>k)~'[[:cntrl:]]'OR(p_data->>k)~U&'[\007F-\009F]'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alasan/referensi koreksi wajib eksplisit';END IF;
 END LOOP;
 IF p_data->>'scope'<>'balik_penuh_fixture'OR p_data->>'konfirmasi'<>'ditinjau_fixture'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi belum disahkan; bukan default kebijakan HMU';END IF;
 SELECT * INTO STRICT e FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,aset_id,id)=(t,p_asset,p_source);
 IF EXISTS(SELECT FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,asal_id)=(t,e.id))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Entry sudah dibalik; gunakan receipt asli';END IF;
 IF EXISTS(SELECT FROM lajur.entry_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset)AND x.periode>e.periode AND NOT EXISTS(SELECT FROM lajur.koreksi_susut_kandidat r WHERE(r.perusahaan_id,r.asal_id)=(t,x.id)))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Balik periode aktif paling akhir dahulu; tanpa mengubah histori';END IF;
 profile:=e.snapshot->'binding'->'profil';
 SELECT to_jsonb(j)INTO STRICT header FROM lajur.jurnal j WHERE(j.perusahaan_id,j.id,j.tanggal,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf)=(t,e.id,e.tanggal,e.permintaan_id,e.pengguna_id,e.id,1)
 AND EXISTS(SELECT FROM lajur.audit_posting ap WHERE(ap.perusahaan_id,ap.jurnal_id,ap.pengguna_id)=(t,j.id,e.pengguna_id));
 SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit)ORDER BY urutan)INTO lines FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,e.jurnal_id);
 IF jsonb_array_length(lines)IS DISTINCT FROM 2 OR NOT EXISTS(SELECT FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id,akun,debit,kredit)=(t,e.id,profile->>'akun_beban',e.jumlah,0))
 OR NOT EXISTS(SELECT FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id,akun,debit,kredit)=(t,e.id,profile->>'akun_akumulasi',0,e.jumlah))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal sumber tidak sesuai entry; rekonsiliasi dahulu';END IF;
 SELECT coalesce(jsonb_agg(to_jsonb(p)ORDER BY id),'[]')INTO periods FROM lajur.periode p WHERE perusahaan_id=t AND akhir>=e.periode AND awal<=e.tanggal;
 IF jsonb_array_length(periods)<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true OR(periods->0->>'awal')::date>e.periode OR(periods->0->>'akhir')::date<e.tanggal THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode asal tertutup/tidak tunggal; jangan geser tanggal pembalik';END IF;
 SELECT coalesce(jsonb_agg(to_jsonb(r)ORDER BY waktu,id),'[]')INTO history FROM lajur.koreksi_susut_kandidat r WHERE(perusahaan_id,aset_id)=(t,p_asset);
 RETURN jsonb_build_object('aktor',a,'entry',to_jsonb(e),'header',header,'baris',lines,'data',p_data,'periode',periods,'history',history);
END $$;

CREATE FUNCTION lajur.balik_susut_fixture(p_asset uuid,p_source uuid,p_event uuid,p_key uuid,p_data jsonb,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;e lajur.entry_susut_kandidat%ROWTYPE;r lajur.koreksi_susut_kandidat%ROWTYPE;p lajur.rencana_susut_aset_kandidat%ROWTYPE;payload jsonb;snap jsonb;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_event=p_source OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas/fingerprint koreksi tidak sah';END IF;
 payload:=jsonb_build_object('aset',p_asset,'asal',p_source,'event',p_event,'data',p_data,'fingerprint',p_fp);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'koreksi_susut',payload,p_event);
 SELECT * INTO r FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.id,r.pengguna_id,r.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request koreksi berbeda';END IF;RETURN r.id;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed'OR to_regclass('lajur.antrean_nomor_jurnal37')IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Adapter pembalik/penomoran lengkap belum disahkan; koreksi ditahan';END IF;
 SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p.perolehan_id::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p.perolehan_id)FOR UPDATE;
 PERFORM 1 FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 snap:=lajur.snapshot_koreksi_susut_kandidat(p_asset,p_source,p_data);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi/sumber berubah; tinjau ulang';END IF;
 SELECT * INTO STRICT e FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,id)=(t,p_source);
 PERFORM lajur.balik_jurnal_berjejak(e.id,p_event,p_key,e.tanggal,'Pembalik penyusutan fixture · '||(p_data->>'referensi'));
 INSERT INTO lajur.koreksi_susut_kandidat VALUES(t,p_asset,p_source,p_event,p_key,a,p_event,e.tanggal,e.jumlah,payload,snap,current_timestamp);
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_koreksi_susut_kandidat(uuid,uuid,jsonb),lajur.balik_susut_fixture(uuid,uuid,uuid,uuid,jsonb,text)FROM PUBLIC;
