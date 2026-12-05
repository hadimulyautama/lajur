-- Administrative recovery only; no financial backfill or posting.
CREATE TABLE lajur.penugasan_biaya_dimuka (
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,akar_id uuid NOT NULL,versi_id uuid NOT NULL,basis_versi integer NOT NULL CHECK(basis_versi>0),
 revisi integer NOT NULL CHECK(revisi>0),asal_id uuid,permintaan_id uuid NOT NULL,
 dari_pengguna uuid NOT NULL REFERENCES lajur.pengguna(id),dari_prinsipal name NOT NULL,dari_oid oid NOT NULL,
 ke_pengguna uuid NOT NULL REFERENCES lajur.pengguna(id),ke_prinsipal name NOT NULL,ke_oid oid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 alasan text NOT NULL CHECK(alasan=btrim(alasan) AND length(alasan) BETWEEN 1 AND 240 AND alasan!~'[[:cntrl:]]'),
 basis_pengakuan uuid[] NOT NULL CHECK(cardinality(basis_pengakuan)<=120 AND array_position(basis_pengakuan,NULL) IS NULL),
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,versi_id,revisi),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,id,versi_id),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.biaya_dimuka(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,versi_id) REFERENCES lajur.biaya_dimuka(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id,versi_id) REFERENCES lajur.penugasan_biaya_dimuka(perusahaan_id,id,versi_id),
 CHECK((asal_id IS NULL)=(revisi=1))
);
ALTER TABLE lajur.penugasan_biaya_dimuka ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.penugasan_biaya_dimuka FORCE ROW LEVEL SECURITY;
CREATE POLICY penugasan_dimuka_baca ON lajur.penugasan_biaya_dimuka FOR SELECT USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE POLICY penugasan_dimuka_tulis_owner ON lajur.penugasan_biaya_dimuka FOR INSERT TO lajur_pilot_owner WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND pengguna_id=(SELECT pengguna_id FROM lajur.konteks()));
CREATE TRIGGER penugasan_dimuka_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.penugasan_biaya_dimuka FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.penugasan_biaya_dimuka FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
GRANT SELECT ON lajur.penugasan_biaya_dimuka TO lajur_pilot_a,lajur_pilot_b;
ALTER TABLE lajur.biaya_dimuka ADD COLUMN basis_penugasan uuid,ADD FOREIGN KEY(perusahaan_id,basis_penugasan) REFERENCES lajur.penugasan_biaya_dimuka(perusahaan_id,id);
ALTER TABLE lajur.pengakuan_biaya_dimuka ADD COLUMN penugasan_id uuid,ADD FOREIGN KEY(perusahaan_id,penugasan_id,versi_id) REFERENCES lajur.penugasan_biaya_dimuka(perusahaan_id,id,versi_id);

-- A financial correction does not erase administrative ownership history.
CREATE FUNCTION lajur.pernah_dialihkan40(p_perusahaan uuid,p_akar uuid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT FROM lajur.biaya_dimuka v WHERE(v.perusahaan_id,v.akar_id)=(p_perusahaan,p_akar)
  AND EXISTS(SELECT FROM lajur.penugasan_biaya_dimuka p WHERE(p.perusahaan_id,p.versi_id)=(v.perusahaan_id,v.id)))
$$;
REVOKE ALL ON FUNCTION lajur.pernah_dialihkan40(uuid,uuid) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.penugasan_terakhir40(p_perusahaan uuid,p_versi uuid) RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$ SELECT id FROM lajur.penugasan_biaya_dimuka WHERE(perusahaan_id,versi_id)=(p_perusahaan,p_versi) ORDER BY revisi DESC LIMIT 1 $$;
REVOKE ALL ON FUNCTION lajur.penugasan_terakhir40(uuid,uuid) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.pemilik_biaya_dimuka40(p_perusahaan uuid,p_versi uuid,p_penugasan uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE s lajur.biaya_dimuka%ROWTYPE;r lajur.penugasan_biaya_dimuka%ROWTYPE;
BEGIN
 IF p_penugasan IS NULL THEN
  SELECT * INTO STRICT s FROM lajur.biaya_dimuka WHERE(perusahaan_id,id)=(p_perusahaan,p_versi);
  RETURN jsonb_build_object('pengguna',s.pengguna_id,'prinsipal',s.prinsipal,'oid',s.prinsipal_oid,'penugasan',NULL,'revisi',0);
 END IF;
 SELECT * INTO STRICT r FROM lajur.penugasan_biaya_dimuka WHERE(perusahaan_id,versi_id,id)=(p_perusahaan,p_versi,p_penugasan);
 RETURN jsonb_build_object('pengguna',r.ke_pengguna,'prinsipal',r.ke_prinsipal,'oid',r.ke_oid,'penugasan',r.id,'revisi',r.revisi);
END $$;
REVOKE ALL ON FUNCTION lajur.pemilik_biaya_dimuka40(uuid,uuid,uuid) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.otorisasi_pemilik40(p_perusahaan uuid,p_pengguna uuid,p_prinsipal name,p_oid oid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT FROM lajur.prinsipal p JOIN pg_roles r ON(r.rolname,r.oid)=(p.role_name,p.role_oid)
 JOIN lajur.keanggotaan m ON(m.pengguna_id,m.perusahaan_id)=(p.pengguna_id,p.perusahaan_id) JOIN lajur.pengguna u ON u.id=m.pengguna_id JOIN lajur.perusahaan c ON c.id=m.perusahaan_id
 WHERE(p.role_name,p.role_oid,p.perusahaan_id,p.pengguna_id)=(p_prinsipal,p_oid,p_perusahaan,p_pengguna)
 AND u.aktif AND m.aktif AND m.peran='admin' AND c.aktif AND r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls
 AND has_database_privilege(r.oid,current_database(),'CONNECT') AND has_schema_privilege(r.oid,'lajur','USAGE')
 AND has_function_privilege(r.oid,'lajur.jalankan_pengakuan40(uuid,integer,integer,uuid,uuid)','EXECUTE')
 AND has_function_privilege(r.oid,'lajur.biaya_dimuka_jatuh_tempo40(integer,uuid[])','EXECUTE')
 AND has_function_privilege(r.oid,'lajur.registri_penanggung_biaya_dimuka40()','EXECUTE'))
$$;
REVOKE ALL ON FUNCTION lajur.otorisasi_pemilik40(uuid,uuid,name,oid) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.jaga_penugasan_biaya_dimuka40() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;s lajur.biaya_dimuka%ROWTYPE;o jsonb;v_current uuid;v_prev integer;v_ids uuid[];v_count integer;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();SELECT role_oid INTO STRICT role_id FROM lajur.prinsipal WHERE role_name=session_user;
 IF NOT EXISTS(SELECT FROM pg_roles WHERE(rolname,oid)=(session_user,role_id)AND rolcanlogin AND NOT rolsuper AND NOT rolbypassrls)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Principal pengalih tidak lagi sah';END IF;
 IF(NEW.perusahaan_id,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid)IS DISTINCT FROM(t,a,session_user::name,role_id) THEN RAISE EXCEPTION 'Identitas pengalihan tidak sesuai';END IF;
 SELECT * INTO STRICT s FROM lajur.biaya_dimuka WHERE(perusahaan_id,akar_id)=(t,NEW.akar_id) ORDER BY versi DESC LIMIT 1;
 IF(s.id,s.versi,s.aksi='hapus')IS DISTINCT FROM(NEW.versi_id,NEW.basis_versi,false) THEN RAISE EXCEPTION 'Versi pengalihan tidak lagi aktif';END IF;
 SELECT id,revisi INTO v_current,v_prev FROM lajur.penugasan_biaya_dimuka WHERE(perusahaan_id,versi_id)=(t,s.id)AND revisi<NEW.revisi ORDER BY revisi DESC LIMIT 1;
 IF(NEW.asal_id,NEW.revisi)IS DISTINCT FROM(v_current,coalesce(v_prev,0)+1) THEN RAISE EXCEPTION 'Rantai penugasan tidak sesuai';END IF;
 o:=lajur.pemilik_biaya_dimuka40(t,s.id,NEW.asal_id);
 IF((o->>'pengguna')::uuid,(o->>'prinsipal')::name,(o->>'oid')::oid)IS DISTINCT FROM(NEW.dari_pengguna,NEW.dari_prinsipal,NEW.dari_oid) THEN RAISE EXCEPTION 'Pemilik asal penugasan tidak sesuai';END IF;
 IF lajur.otorisasi_pemilik40(t,NEW.dari_pengguna,NEW.dari_prinsipal,NEW.dari_oid)OR NOT lajur.otorisasi_pemilik40(t,NEW.ke_pengguna,NEW.ke_prinsipal,NEW.ke_oid) THEN RAISE EXCEPTION 'Otoritas pemilik sumber atau target pengalihan berubah';END IF;
 SELECT coalesce(array_agg(e.id ORDER BY e.ordinal),'{}'::uuid[]),coalesce(max(e.ordinal),0)INTO v_ids,v_count FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.versi_id,e.jenis)=(t,s.id,'berhasil');
 IF v_ids IS DISTINCT FROM NEW.basis_pengakuan OR v_count>=s.jumlah_bulan THEN RAISE EXCEPTION 'Basis pengalihan atau kejadian berikut berubah';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_penugasan_biaya_dimuka40() FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
CREATE CONSTRAINT TRIGGER penugasan_dimuka_sesuai AFTER INSERT ON lajur.penugasan_biaya_dimuka DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_penugasan_biaya_dimuka40();

CREATE FUNCTION lajur.alih_penanggung_biaya_dimuka40(p_akar uuid,p_versi integer,p_basis uuid,p_key uuid,p_target uuid,p_role name,p_oid oid,p_alasan text,p_pengakuan uuid[]) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;s lajur.biaya_dimuka%ROWTYPE;receipt lajur.penugasan_biaya_dimuka%ROWTYPE;o jsonb;v_latest uuid;v_ids uuid[];v_count integer;v_id uuid:=gen_random_uuid();v_reason text;
BEGIN
 v_reason:=btrim(coalesce(p_alasan,''));
 IF p_akar IS NULL OR p_versi IS NULL OR p_versi<1 OR p_key IS NULL OR p_target IS NULL OR p_role IS NULL OR p_oid IS NULL OR length(v_reason)NOT BETWEEN 1 AND 240 OR v_reason~'[[:cntrl:]]'
 OR p_pengakuan IS NULL OR cardinality(p_pengakuan)>120 OR array_position(p_pengakuan,NULL)IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian pengalihan tidak lengkap atau tidak sah';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/biaya-dimuka38/'||t::text||'/'||p_akar::text,0));
 SELECT role_oid INTO STRICT role_id FROM lajur.prinsipal WHERE role_name=session_user;
 IF NOT EXISTS(SELECT FROM pg_roles WHERE(rolname,oid)=(session_user,role_id)AND rolcanlogin AND NOT rolsuper AND NOT rolbypassrls)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Principal pengalih tidak lagi sah';END IF;
 SELECT * INTO receipt FROM lajur.penugasan_biaya_dimuka WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.akar_id,receipt.basis_versi,receipt.asal_id,receipt.ke_pengguna,receipt.ke_prinsipal,receipt.ke_oid,receipt.alasan,receipt.basis_pengakuan,receipt.pengguna_id,receipt.prinsipal,receipt.prinsipal_oid)
  IS DISTINCT FROM(p_akar,p_versi,p_basis,p_target,p_role,p_oid,v_reason,p_pengakuan,a,session_user::name,role_id)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas pengalihan telah digunakan untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengalihan baru memerlukan READ COMMITTED';END IF;
 SELECT * INTO s FROM lajur.biaya_dimuka WHERE(perusahaan_id,akar_id)=(t,p_akar)ORDER BY versi DESC LIMIT 1;
 IF NOT FOUND OR s.versi<>p_versi OR s.aksi='hapus' THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen berubah atau sudah dihapus';END IF;
 v_latest:=lajur.penugasan_terakhir40(t,s.id);IF p_basis IS DISTINCT FROM v_latest THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penanggung jawab berubah; periksa ringkasan terbaru';END IF;
 o:=lajur.pemilik_biaya_dimuka40(t,s.id,p_basis);
 IF lajur.otorisasi_pemilik40(t,(o->>'pengguna')::uuid,(o->>'prinsipal')::name,(o->>'oid')::oid)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Penanggung jawab masih berhak; pemulihan tidak diperlukan';END IF;
 IF NOT lajur.otorisasi_pemilik40(t,p_target,p_role,p_oid)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih penanggung jawab aktif yang sah di perusahaan ini';END IF;
 SELECT coalesce(array_agg(e.id ORDER BY e.ordinal),'{}'::uuid[]),coalesce(max(e.ordinal),0)INTO v_ids,v_count FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.versi_id,e.jenis)=(t,s.id,'berhasil');
 IF v_ids IS DISTINCT FROM p_pengakuan THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan berubah; periksa ringkasan terbaru';END IF;
 IF v_count>=s.jumlah_bulan THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jadwal sudah selesai; pemulihan tidak diperlukan';END IF;
 INSERT INTO lajur.penugasan_biaya_dimuka(perusahaan_id,id,akar_id,versi_id,basis_versi,revisi,asal_id,permintaan_id,dari_pengguna,dari_prinsipal,dari_oid,ke_pengguna,ke_prinsipal,ke_oid,pengguna_id,prinsipal,prinsipal_oid,alasan,basis_pengakuan)
 VALUES(t,v_id,p_akar,s.id,p_versi,(o->>'revisi')::integer+1,p_basis,p_key,(o->>'pengguna')::uuid,(o->>'prinsipal')::name,(o->>'oid')::oid,p_target,p_role,p_oid,a,session_user,role_id,v_reason,p_pengakuan);
 RETURN v_id;
END $$;
REVOKE ALL ON FUNCTION lajur.alih_penanggung_biaya_dimuka40(uuid,integer,uuid,uuid,uuid,name,oid,text,uuid[]) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.alih_penanggung_biaya_dimuka40(uuid,integer,uuid,uuid,uuid,name,oid,text,uuid[]) TO lajur_pilot_a,lajur_pilot_b;

CREATE OR REPLACE FUNCTION lajur.jalankan_pengakuan40(p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid,p_penugasan uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;s lajur.biaya_dimuka%ROWTYPE;e lajur.pengakuan_biaya_dimuka%ROWTYPE;
 ke integer;hari date;nilai bigint;draft uuid;canonical_key uuid;posted uuid;event uuid:=gen_random_uuid();lines jsonb;snap jsonb;
 owner40 jsonb;state text:='berhasil';reason text:='';message text;
BEGIN
 IF p_akar IS NULL OR p_key IS NULL OR p_versi IS NULL OR p_versi<1 OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 120 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pengakuan tidak lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/biaya-dimuka38/'||t::text||'/'||p_akar::text,0));
 SELECT role_oid INTO STRICT role_id FROM lajur.prinsipal WHERE role_name=session_user;
 SELECT * INTO e FROM lajur.pengakuan_biaya_dimuka WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(e.akar_id,(e.snapshot->>'versi')::integer,e.ordinal,e.pengguna_id,e.prinsipal,e.prinsipal_oid,e.penugasan_id) IS DISTINCT FROM(p_akar,p_versi,p_ordinal,a,session_user::name,role_id,p_penugasan) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas pengakuan sudah digunakan untuk kejadian lain';END IF;
  RETURN jsonb_build_object('jenis',e.jenis,'id',e.id,'jurnal',e.jurnal_id,'tanggal',e.tanggal,'ordinal',e.ordinal,'alasan',e.alasan);
 END IF;
 IF current_setting('transaction_isolation')<>'read committed' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengakuan baru memerlukan READ COMMITTED';END IF;
 IF EXISTS(SELECT FROM lajur.biaya_dimuka WHERE(perusahaan_id,permintaan_id)=(t,p_key)) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas permintaan sudah digunakan';END IF;
 SELECT * INTO s FROM lajur.biaya_dimuka WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY versi DESC LIMIT 1;
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Biaya dibayar di muka tidak tersedia';END IF;
 IF s.aksi='hapus' THEN RETURN jsonb_build_object('jenis','dihapus','jurnal',NULL);END IF;
 IF p_penugasan IS DISTINCT FROM lajur.penugasan_terakhir40(t,s.id) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penanggung jawab berubah; pilih ulang kejadian tanpa memajukan jadwal';END IF;
 owner40:=lajur.pemilik_biaya_dimuka40(t,s.id,p_penugasan);
 IF NOT lajur.otorisasi_pemilik40(t,(owner40->>'pengguna')::uuid,(owner40->>'prinsipal')::name,(owner40->>'oid')::oid) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penanggung jawab tidak lagi berhak';END IF;
 IF((owner40->>'pengguna')::uuid,(owner40->>'prinsipal')::name,(owner40->>'oid')::oid) IS DISTINCT FROM(a,session_user::name,role_id) THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan penanggung jawab versi yang berlaku';END IF;
 SELECT coalesce(max(ordinal),0)+1 INTO ke FROM lajur.pengakuan_biaya_dimuka WHERE(perusahaan_id,versi_id,jenis)=(t,s.id,'berhasil');
 IF s.versi<>p_versi OR ke<>p_ordinal THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi atau kejadian berubah. Pilih ulang tanpa memajukan jadwal';END IF;
 IF ke>s.jumlah_bulan THEN RETURN jsonb_build_object('jenis','selesai','jurnal',NULL);END IF;
 hari:=lajur.tanggal_jurnal_berulang36(s.mulai,1,NULL,ke);nilai:=lajur.nilai_pengakuan38(s.nilai,s.jumlah_bulan,ke);
 IF hari>(clock_timestamp() AT TIME ZONE 'Asia/Jakarta')::date THEN
 RETURN jsonb_build_object('jenis','belum_jatuh_tempo','jurnal',NULL,'tanggal',hari,'ordinal',ke);END IF;
 IF EXISTS(SELECT FROM lajur.pengakuan_biaya_dimuka r WHERE(r.perusahaan_id,r.akar_id,r.versi_id,r.ordinal,r.jenis)=(t,p_akar,s.id,ke,'gagal') AND r.waktu>clock_timestamp()-interval '5 minutes') THEN
 RETURN jsonb_build_object('jenis','menunggu_ulang','jurnal',NULL,'tanggal',hari,'ordinal',ke);END IF;
 draft:=lajur.identitas_pengakuan38(t,p_akar,s.versi,ke,'jurnal');canonical_key:=lajur.identitas_pengakuan38(t,p_akar,s.versi,ke,'posting');
 IF EXISTS(SELECT FROM lajur.draf WHERE(perusahaan_id,id)=(t,draft)) OR EXISTS(SELECT FROM lajur.jurnal WHERE perusahaan_id=t AND(id=draft OR permintaan_id=canonical_key)) THEN
 state:='gagal';reason:='identitas';
 ELSIF NOT(lajur.akun_biaya_dimuka38(t,s.akun_aset,'aset') AND lajur.akun_biaya_dimuka38(t,s.akun_beban,'beban')) THEN
 state:='gagal';reason:='akun';END IF;
 lines:=jsonb_build_array(jsonb_build_object('akun',s.akun_beban,'debit',nilai,'kredit',0),jsonb_build_object('akun',s.akun_aset,'debit',0,'kredit',nilai));
 snap:=jsonb_build_object('versi',s.versi,'versi_id',s.id,'nomor',s.nomor,'tanggal',hari,'ordinal',ke,'nilai',nilai,'baris',lines,
 'total',s.nilai,'mulai',s.mulai,'jumlah_bulan',s.jumlah_bulan,'penanggung_jawab',(owner40->>'pengguna')::uuid,'prinsipal',(owner40->>'prinsipal')::name,'prinsipal_oid',(owner40->>'oid')::oid);
 IF p_penugasan IS NOT NULL THEN snap:=snap||jsonb_build_object('penugasan_id',p_penugasan);END IF;
 IF state='berhasil' THEN
 BEGIN
  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(draft,t,a,left('Pengakuan '||s.nomor||' · bulan '||ke::text||' · '||s.referensi,500),lines);
  posted:=lajur.posting_draf(draft,1,hari,canonical_key);
 EXCEPTION
 WHEN unique_violation THEN state:='gagal';reason:='identitas';posted:=NULL;
 WHEN raise_exception THEN
  GET STACKED DIAGNOSTICS message=MESSAGE_TEXT;
  IF message='Periode tidak tersedia' THEN state:='gagal';reason:='periode';posted:=NULL;
  ELSIF message='Akun atau nilai jurnal tidak valid' THEN state:='gagal';reason:='akun';posted:=NULL;
  ELSE RAISE;END IF;
 END;
 END IF;
 INSERT INTO lajur.pengakuan_biaya_dimuka(perusahaan_id,id,akar_id,versi_id,ordinal,tanggal,nilai,jenis,alasan,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,jurnal_id,snapshot,penugasan_id)
 VALUES(t,event,p_akar,s.id,ke,hari,nilai,state,reason,p_key,a,session_user,role_id,posted,snap,p_penugasan);
 RETURN jsonb_build_object('jenis',state,'id',event,'jurnal',posted,'tanggal',hari,'ordinal',ke,'alasan',reason);
END $$;
CREATE OR REPLACE FUNCTION lajur.biaya_dimuka_jatuh_tempo40(p_batas integer,p_kecuali uuid[]) RETURNS SETOF jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;
BEGIN
 IF p_batas IS NULL OR p_batas NOT BETWEEN 1 AND 10 OR p_kecuali IS NULL OR cardinality(p_kecuali)>100 OR array_position(p_kecuali,NULL) IS NOT NULL THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Batas pembacaan jadwal tidak valid';END IF;
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT role_oid INTO STRICT role_id FROM lajur.prinsipal WHERE role_name=session_user;
 RETURN QUERY WITH versions AS(
  SELECT DISTINCT ON(d.akar_id) d.* FROM lajur.biaya_dimuka d WHERE d.perusahaan_id=t ORDER BY d.akar_id,d.versi DESC
 ), pending AS(
  SELECT d.*,(SELECT coalesce(max(e.ordinal),0)+1 FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.versi_id,e.jenis)=(t,d.id,'berhasil')) ke,
  (SELECT max(e.waktu) FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id)=(t,d.akar_id)) last_attempt
  FROM versions d CROSS JOIN LATERAL(SELECT lajur.penugasan_terakhir40(t,d.id) pid)g CROSS JOIN LATERAL(SELECT lajur.pemilik_biaya_dimuka40(t,d.id,g.pid) v)o WHERE d.aksi<>'hapus' AND((o.v->>'pengguna')::uuid,(o.v->>'prinsipal')::name,(o.v->>'oid')::oid)=(a,session_user::name,role_id) AND lajur.otorisasi_pemilik40(t,a,session_user::name,role_id) AND NOT(d.akar_id=ANY(p_kecuali))
 ), due AS(SELECT d.*,lajur.tanggal_jurnal_berulang36(d.mulai,1,NULL,d.ke) hari FROM pending d WHERE d.ke<=d.jumlah_bulan)
 SELECT jsonb_build_object('akar',d.akar_id,'versi',d.versi,'tanggal',d.hari,'ordinal',d.ke,'penugasan',lajur.penugasan_terakhir40(t,d.id))
 FROM due d WHERE d.hari<=(clock_timestamp() AT TIME ZONE 'Asia/Jakarta')::date AND NOT EXISTS(
  SELECT FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id,e.versi_id,e.ordinal,e.jenis)=(t,d.akar_id,d.id,d.ke,'gagal') AND e.waktu>clock_timestamp()-interval '5 minutes')
 ORDER BY d.last_attempt ASC NULLS FIRST,d.hari,d.akar_id LIMIT p_batas;
END $$;
CREATE OR REPLACE FUNCTION lajur.status_biaya_dimuka38(p_akar uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;s lajur.biaya_dimuka%ROWTYPE;ke integer;diakui bigint;hari date;otorisasi boolean;tried boolean;owner40 jsonb;assignment40 uuid;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 SELECT * INTO s FROM lajur.biaya_dimuka WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY versi DESC LIMIT 1;
 IF NOT FOUND THEN RETURN NULL;END IF;
 SELECT coalesce(max(ordinal),0),coalesce(sum(nilai),0) INTO ke,diakui FROM lajur.pengakuan_biaya_dimuka WHERE(perusahaan_id,versi_id,jenis)=(t,s.id,'berhasil');
 hari:=CASE WHEN s.aksi='hapus' OR ke>=s.jumlah_bulan THEN NULL ELSE lajur.tanggal_jurnal_berulang36(s.mulai,1,NULL,ke+1) END;
 SELECT EXISTS(SELECT FROM lajur.pengakuan_biaya_dimuka WHERE(perusahaan_id,akar_id)=(t,p_akar)) INTO tried;
 assignment40:=lajur.penugasan_terakhir40(t,s.id);owner40:=lajur.pemilik_biaya_dimuka40(t,s.id,assignment40);
 otorisasi:=lajur.otorisasi_pemilik40(t,(owner40->>'pengguna')::uuid,(owner40->>'prinsipal')::name,(owner40->>'oid')::oid);
 RETURN jsonb_build_object('akar',s.akar_id,'versi',s.versi,'status',CASE WHEN s.aksi='hapus' THEN 'dihapus' WHEN hari IS NULL THEN 'selesai' WHEN NOT otorisasi THEN 'akses_dijeda' WHEN EXISTS(SELECT FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id,e.versi_id,e.ordinal,e.jenis)=(t,p_akar,s.id,ke+1,'gagal')) THEN 'tertahan' ELSE 'aktif' END,
 'berikutnya',hari,'ordinal_berikutnya',CASE WHEN hari IS NULL THEN NULL ELSE ke+1 END,'jumlah_berhasil',ke,'diakui',diakui,
 'sisa',CASE WHEN s.aksi='hapus' THEN 0 ELSE s.nilai-diakui END,'pernah_dicoba',tried,'otorisasi_aktif',otorisasi,
 'terakhir_gagal',(SELECT jsonb_build_object('alasan',e.alasan,'tanggal',e.tanggal,'waktu',e.waktu,'versi_id',e.versi_id) FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id,e.versi_id,e.ordinal,e.jenis)=(t,p_akar,s.id,ke+1,'gagal') ORDER BY waktu DESC LIMIT 1),
 'penugasan',assignment40,'penanggung_jawab',owner40,'pernah_dialihkan',lajur.pernah_dialihkan40(t,p_akar),
 'coba_lagi_setelah',(SELECT max(e.waktu)+interval '5 minutes' FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id,e.versi_id,e.ordinal,e.jenis)=(t,p_akar,s.id,ke+1,'gagal')));
END $$;
CREATE OR REPLACE FUNCTION lajur.simpan_biaya_dimuka40(p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb,p_basis uuid[],p_penugasan uuid) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;isi jsonb;receipt lajur.biaya_dimuka%ROWTYPE;owner40 jsonb;s lajur.biaya_dimuka%ROWTYPE;
 event uuid;posted uuid;mirror uuid;lines jsonb;nomor text;yr smallint;counter bigint;
 actual uuid[];n integer:=0;r record;outcome jsonb;i integer;
BEGIN
 IF p_basis IS NULL OR cardinality(p_basis)>120 OR array_position(p_basis,NULL)IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Basis pengakuan tidak valid';END IF;
 SET CONSTRAINTS lajur.biaya_dimuka_sesuai,lajur.pengakuan_dimuka_sesuai,lajur.pembalikan_pengakuan_dimuka_sesuai DEFERRED;
 IF p_akar IS NULL OR p_revisi IS NULL OR p_revisi<0 OR p_key IS NULL OR p_aksi IS NULL OR p_aksi NOT IN('buat','ubah','hapus') THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas biaya dibayar di muka tidak valid';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/biaya-dimuka38/'||t::text||'/'||p_akar::text,0));
 SELECT role_oid INTO STRICT role_id FROM lajur.prinsipal WHERE role_name=session_user;
 IF NOT EXISTS(SELECT FROM pg_roles WHERE(rolname,oid)=(session_user,role_id)AND rolcanlogin AND NOT rolsuper AND NOT rolbypassrls)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Principal koreksi tidak lagi sah';END IF;
 isi:=lajur.normalisasi_biaya_dimuka38(p_raw);
 SELECT * INTO receipt FROM lajur.biaya_dimuka WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.akar_id,receipt.basis_revisi,receipt.aksi,receipt.payload,receipt.pengguna_id,receipt.prinsipal,receipt.prinsipal_oid,coalesce(receipt.basis_pengakuan,'{}'::uuid[]),receipt.basis_penugasan) IS DISTINCT FROM(p_akar,p_revisi,p_aksi,isi,a,session_user::name,role_id,p_basis,p_penugasan) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas permintaan sudah digunakan untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Simpan baru memerlukan READ COMMITTED';END IF;
 IF EXISTS(SELECT FROM lajur.pengakuan_biaya_dimuka WHERE(perusahaan_id,permintaan_id)=(t,p_key)) THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas permintaan sudah digunakan';END IF;
 SELECT * INTO s FROM lajur.biaya_dimuka WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY versi DESC LIMIT 1;
 IF p_aksi='buat'AND p_penugasan IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Dokumen baru tidak mempunyai penugasan asal';END IF;
 IF p_aksi='buat' THEN
  IF p_basis<>'{}'::uuid[] THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Basis dokumen baru harus kosong';END IF;
  IF FOUND OR p_revisi<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sudah dibuat';END IF;
 ELSE
  IF NOT FOUND OR s.versi<>p_revisi OR s.aksi='hapus' THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen berubah. Buka versi terbaru';END IF;
  SELECT coalesce(array_agg(e.id ORDER BY e.ordinal),'{}'::uuid[]),coalesce(max(e.ordinal),0) INTO actual,n
  FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.versi_id,e.jenis)=(t,s.id,'berhasil');
  IF actual<>p_basis THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan berubah setelah pratinjau. Hitung dampak terbaru; isian tetap';END IF;
  IF p_penugasan IS DISTINCT FROM lajur.penugasan_terakhir40(t,s.id) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penanggung jawab berubah. Hitung dampak kembali';END IF;
  owner40:=lajur.pemilik_biaya_dimuka40(t,s.id,p_penugasan);
  IF(n>0 OR lajur.pernah_dialihkan40(t,p_akar))AND(((owner40->>'pengguna')::uuid,(owner40->>'prinsipal')::name,(owner40->>'oid')::oid) IS DISTINCT FROM(a,session_user::name,role_id) OR NOT lajur.otorisasi_pemilik40(t,(owner40->>'pengguna')::uuid,(owner40->>'prinsipal')::name,(owner40->>'oid')::oid)) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Ubah/Hapus hanya oleh penanggung jawab aktif dokumen ini. Pulihkan penanggung jawab bila aksesnya dijeda.';END IF;
  IF NOT coalesce(lajur.periode_jurnal_manual35(s.tanggal),false) THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periode pembayaran '||to_char(s.tanggal,'DD-MM-YYYY')||' terkunci atau belum tersedia';END IF;
  FOR r IN SELECT e.tanggal FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.versi_id,e.jenis)=(t,s.id,'berhasil') ORDER BY e.ordinal LOOP
   IF NOT coalesce(lajur.periode_jurnal_manual35(r.tanggal),false) THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periode pengakuan '||to_char(r.tanggal,'DD-MM-YYYY')||' terkunci atau belum tersedia';END IF;
  END LOOP;
  IF p_aksi='hapus' AND isi<>s.payload THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dampak Hapus berubah';END IF;
  IF p_aksi='ubah' AND((isi->>'tanggal')::date,(isi->>'mulai')::date,(isi->>'jumlah_bulan')::integer) IS DISTINCT FROM(s.tanggal,s.mulai,s.jumlah_bulan)
   AND EXISTS(SELECT FROM lajur.pengakuan_biaya_dimuka WHERE(perusahaan_id,akar_id)=(t,p_akar)) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal pembayaran, pengakuan pertama dan jumlah bulan dikunci sejak percobaan pertama';END IF;
 END IF;
 IF p_aksi<>'hapus' AND NOT(lajur.akun_biaya_dimuka38(t,isi->>'akun_aset','aset') AND lajur.akun_biaya_dimuka38(t,isi->>'akun_beban','beban') AND lajur.akun_biaya_dimuka38(t,isi->>'rekening_bayar','kas')) THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun aset, beban dan kas-bank aktif yang sesuai';END IF;
 event:=CASE WHEN p_aksi='buat' THEN p_akar ELSE gen_random_uuid() END;
 IF p_aksi='buat' THEN
  yr:=extract(year FROM(isi->>'tanggal')::date)::smallint;
  PERFORM pg_advisory_xact_lock(hashtextextended('lajur/nomor-bdm38/'||t::text||'/'||yr::text,0));
  SELECT coalesce(max(urutan),0)+1 INTO counter FROM lajur.biaya_dimuka WHERE perusahaan_id=t AND tahun=yr;
  nomor:='BDM-'||yr::text||'-'||lpad(counter::text,greatest(6,length(counter::text)),'0');
 ELSE
  nomor:=s.nomor;yr:=s.tahun;
  mirror:=lajur.balik_jurnal_berjejak(s.jurnal_bayar,lajur.identitas_pengakuan38(t,p_akar,p_revisi+1,0,'bayar-pembalik39'),lajur.identitas_pengakuan38(t,p_akar,p_revisi+1,0,'bayar-pembalik-key39'),s.tanggal,left('Pembalik biaya dibayar di muka '||nomor,500));
 END IF;
 IF p_aksi<>'hapus' THEN
  posted:=event;
  lines:=jsonb_build_array(jsonb_build_object('akun',isi->>'akun_aset','debit',isi->'nilai','kredit',0),jsonb_build_object('akun',isi->>'rekening_bayar','debit',0,'kredit',isi->'nilai'));
  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(posted,t,a,left('Biaya dibayar di muka '||nomor||' · '||(isi->>'referensi'),500),lines);
  posted:=lajur.posting_draf(posted,1,(isi->>'tanggal')::date,p_key);
 END IF;
 INSERT INTO lajur.biaya_dimuka(perusahaan_id,id,akar_id,versi,asal_id,basis_revisi,aksi,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,
 nomor,tahun,urutan,tanggal,mulai,jumlah_bulan,nilai,akun_aset,akun_beban,rekening_bayar,referensi,payload,jurnal_bayar,pembalik_id,basis_pengakuan,basis_penugasan)
 VALUES(t,event,p_akar,p_revisi+1,CASE WHEN p_aksi='buat' THEN NULL ELSE s.id END,p_revisi,p_aksi,p_key,a,session_user,role_id,
 nomor,yr,CASE WHEN p_aksi='buat' THEN counter ELSE NULL END,(isi->>'tanggal')::date,(isi->>'mulai')::date,(isi->>'jumlah_bulan')::smallint,(isi->>'nilai')::bigint,
 isi->>'akun_aset',isi->>'akun_beban',isi->>'rekening_bayar',isi->>'referensi',isi,posted,mirror,p_basis,p_penugasan);
 IF p_aksi<>'buat' THEN
  FOR r IN SELECT e.* FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.versi_id,e.jenis)=(t,s.id,'berhasil') ORDER BY e.ordinal LOOP
   posted:=lajur.balik_jurnal_berjejak(r.jurnal_id,lajur.identitas_pengakuan38(t,p_akar,p_revisi+1,r.ordinal,'pengakuan-pembalik39'),lajur.identitas_pengakuan38(t,p_akar,p_revisi+1,r.ordinal,'pengakuan-pembalik-key39'),r.tanggal,left('Pembalik pengakuan '||nomor||' · bulan '||r.ordinal::text,500));
   INSERT INTO lajur.pembalikan_pengakuan_biaya_dimuka(perusahaan_id,id,akar_id,versi_id,asal_event_id,ordinal,tanggal,nilai,jurnal_id,pengguna_id,prinsipal,prinsipal_oid)
   VALUES(t,gen_random_uuid(),p_akar,event,r.id,r.ordinal,r.tanggal,r.nilai,posted,a,session_user,role_id);
  END LOOP;
  IF p_aksi='ubah' AND n>0 THEN
   FOR i IN 1..n LOOP
    outcome:=lajur.jalankan_pengakuan38(p_akar,p_revisi+1,i,gen_random_uuid());
    IF outcome->>'jenis'<>'berhasil' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengakuan pengganti gagal; seluruh koreksi dibatalkan';END IF;
   END LOOP;
  END IF;
 END IF;
 RETURN event;
END $$;
CREATE OR REPLACE FUNCTION lajur.periksa_koreksi_biaya_dimuka39(p_perusahaan uuid,p_versi uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE d lajur.biaya_dimuka%ROWTYPE;s lajur.biaya_dimuka%ROWTYPE;ids uuid[];ord integer[];mirrors uuid[];replacement integer[];n integer;owner40 jsonb;
BEGIN
 SELECT * INTO STRICT d FROM lajur.biaya_dimuka WHERE(perusahaan_id,id)=(p_perusahaan,p_versi);
 SELECT * INTO STRICT s FROM lajur.biaya_dimuka WHERE(perusahaan_id,id)=(p_perusahaan,d.asal_id);
 SELECT coalesce(array_agg(e.id ORDER BY e.ordinal),'{}'::uuid[]),coalesce(array_agg(e.ordinal::integer ORDER BY e.ordinal),'{}'::integer[]),coalesce(max(e.ordinal),0)
 INTO ids,ord,n FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.versi_id,e.jenis)=(p_perusahaan,s.id,'berhasil');
 IF ord<>ARRAY(SELECT generate_series(1,n)) OR d.basis_pengakuan IS DISTINCT FROM ids THEN RAISE EXCEPTION 'Basis pengakuan koreksi tidak lengkap atau berubah';END IF;
 IF d.basis_penugasan IS DISTINCT FROM lajur.penugasan_terakhir40(p_perusahaan,s.id) THEN RAISE EXCEPTION 'Basis penanggung jawab koreksi tidak sesuai';END IF;
 owner40:=lajur.pemilik_biaya_dimuka40(p_perusahaan,s.id,d.basis_penugasan);
 IF(n>0 OR lajur.pernah_dialihkan40(p_perusahaan,d.akar_id))AND((d.pengguna_id,d.prinsipal,d.prinsipal_oid) IS DISTINCT FROM((owner40->>'pengguna')::uuid,(owner40->>'prinsipal')::name,(owner40->>'oid')::oid) OR NOT lajur.otorisasi_pemilik40(p_perusahaan,(owner40->>'pengguna')::uuid,(owner40->>'prinsipal')::name,(owner40->>'oid')::oid)) THEN RAISE EXCEPTION 'Koreksi pengakuan tidak boleh memindahkan penanggung jawab';END IF;
 IF(d.tanggal,d.mulai,d.jumlah_bulan)IS DISTINCT FROM(s.tanggal,s.mulai,s.jumlah_bulan) AND EXISTS(
 SELECT FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id)=(p_perusahaan,s.akar_id) AND e.versi_id<>d.id) THEN RAISE EXCEPTION 'Tanggal dan jumlah bulan yang pernah dicoba tidak boleh digeser';END IF;
 SELECT coalesce(array_agg(r.asal_event_id ORDER BY e.ordinal),'{}'::uuid[]) INTO mirrors
 FROM lajur.pembalikan_pengakuan_biaya_dimuka r JOIN lajur.pengakuan_biaya_dimuka e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.asal_event_id)
 WHERE(r.perusahaan_id,r.versi_id)=(p_perusahaan,d.id);
 IF mirrors<>ids THEN RAISE EXCEPTION 'Seluruh pengakuan sumber harus dibalik tepat sekali';END IF;
 SELECT coalesce(array_agg(e.ordinal::integer ORDER BY e.ordinal),'{}'::integer[]) INTO replacement
 FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.versi_id,e.jenis)=(p_perusahaan,d.id,'berhasil');
 IF replacement IS DISTINCT FROM(CASE WHEN d.aksi='ubah' THEN ord ELSE '{}'::integer[] END) THEN RAISE EXCEPTION 'Himpunan pengakuan pengganti tidak sesuai sumber';END IF;
 IF d.pembalik_id IS DISTINCT FROM lajur.identitas_pengakuan38(p_perusahaan,d.akar_id,d.versi,0,'bayar-pembalik39')
 OR NOT EXISTS(SELECT FROM lajur.jurnal j WHERE(j.perusahaan_id,j.id,j.draf_id,j.tanggal,j.diposting_oleh,j.permintaan_id)=
 (p_perusahaan,d.pembalik_id,d.pembalik_id,s.tanggal,d.pengguna_id,lajur.identitas_pengakuan38(p_perusahaan,d.akar_id,d.versi,0,'bayar-pembalik-key39'))) THEN RAISE EXCEPTION 'Identitas jurnal pembalik pembayaran tidak sesuai koreksi';END IF;
END $$;
CREATE OR REPLACE FUNCTION lajur.jaga_biaya_dimuka38() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;s lajur.biaya_dimuka%ROWTYPE;expected jsonb;observed jsonb;hari date;nilai bigint;snap jsonb;owner40 jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT role_oid INTO STRICT role_id FROM lajur.prinsipal WHERE role_name=session_user;
 IF(NEW.perusahaan_id,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid) IS DISTINCT FROM(t,a,session_user::name,role_id) THEN RAISE EXCEPTION 'Identitas bukti biaya dibayar di muka tidak sesuai';END IF;
 IF TG_TABLE_NAME='biaya_dimuka' THEN
  expected:=jsonb_build_object('tanggal',NEW.tanggal,'mulai',NEW.mulai,'jumlah_bulan',NEW.jumlah_bulan,'nilai',NEW.nilai,'akun_aset',NEW.akun_aset,'akun_beban',NEW.akun_beban,'rekening_bayar',NEW.rekening_bayar,'referensi',NEW.referensi);
  IF NEW.payload IS DISTINCT FROM lajur.normalisasi_biaya_dimuka38(expected) THEN RAISE EXCEPTION 'Snapshot biaya dibayar di muka tidak sesuai';END IF;
  IF NEW.basis_pengakuan IS NULL THEN RAISE EXCEPTION 'Versi baru memerlukan basis pengakuan eksplisit';END IF;
  IF NEW.aksi='buat' THEN
   IF NEW.basis_pengakuan<>'{}'::uuid[] THEN RAISE EXCEPTION 'Basis dokumen baru harus kosong';END IF;
   IF NEW.tahun<>extract(year FROM NEW.tanggal)::integer OR NEW.nomor<>'BDM-'||NEW.tahun::text||'-'||lpad(NEW.urutan::text,greatest(6,length(NEW.urutan::text)),'0') THEN RAISE EXCEPTION 'Nomor sumber biaya dibayar di muka tidak sesuai';END IF;
  ELSE
   SELECT * INTO STRICT s FROM lajur.biaya_dimuka WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.asal_id);
   IF(s.akar_id,s.versi,s.aksi='hapus',s.nomor,s.tahun) IS DISTINCT FROM(NEW.akar_id,NEW.basis_revisi,false,NEW.nomor,NEW.tahun) THEN RAISE EXCEPTION 'Rantai koreksi biaya dibayar di muka tidak sesuai';END IF;
   PERFORM lajur.periksa_koreksi_biaya_dimuka39(NEW.perusahaan_id,NEW.id);
   IF NEW.aksi='hapus' AND NEW.payload<>s.payload THEN RAISE EXCEPTION 'Snapshot Hapus biaya dibayar di muka berubah';END IF;
   SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',kredit,'kredit',debit) ORDER BY urutan) INTO expected FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(NEW.perusahaan_id,s.jurnal_bayar);
   SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',debit,'kredit',kredit) ORDER BY urutan) INTO observed FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(NEW.perusahaan_id,NEW.pembalik_id);
   IF expected IS DISTINCT FROM observed OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id,tanggal,diposting_oleh)=(NEW.perusahaan_id,NEW.pembalik_id,s.tanggal,NEW.pengguna_id)) THEN RAISE EXCEPTION 'Pembalik pembayaran tidak sesuai';END IF;
  END IF;
  IF NEW.jurnal_bayar IS NOT NULL THEN
   expected:=jsonb_build_array(jsonb_build_object('akun',NEW.akun_aset,'debit',NEW.nilai,'kredit',0),jsonb_build_object('akun',NEW.rekening_bayar,'debit',0,'kredit',NEW.nilai));
   SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',debit,'kredit',kredit) ORDER BY urutan) INTO observed FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(NEW.perusahaan_id,NEW.jurnal_bayar);
   IF expected IS DISTINCT FROM observed OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id,draf_id,tanggal,diposting_oleh,permintaan_id)=(NEW.perusahaan_id,NEW.jurnal_bayar,NEW.id,NEW.tanggal,NEW.pengguna_id,NEW.permintaan_id)) THEN RAISE EXCEPTION 'Pembayaran dan jurnal kanonis tidak sesuai';END IF;
  END IF;
 ELSE
  SELECT * INTO STRICT s FROM lajur.biaya_dimuka WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.versi_id);
  hari:=lajur.tanggal_jurnal_berulang36(s.mulai,1,NULL,NEW.ordinal);nilai:=lajur.nilai_pengakuan38(s.nilai,s.jumlah_bulan,NEW.ordinal);
  owner40:=lajur.pemilik_biaya_dimuka40(NEW.perusahaan_id,s.id,NEW.penugasan_id);
  IF NOT lajur.otorisasi_pemilik40(NEW.perusahaan_id,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid) THEN RAISE EXCEPTION 'Penanggung jawab pengakuan tidak lagi berhak';END IF;
  IF(s.akar_id,s.aksi='hapus',(owner40->>'pengguna')::uuid,(owner40->>'prinsipal')::name,(owner40->>'oid')::oid,hari,nilai) IS DISTINCT FROM(NEW.akar_id,false,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid,NEW.tanggal,NEW.nilai) THEN RAISE EXCEPTION 'Pengakuan tidak sesuai versi pembayaran';END IF;
  expected:=jsonb_build_array(jsonb_build_object('akun',s.akun_beban,'debit',nilai,'kredit',0),jsonb_build_object('akun',s.akun_aset,'debit',0,'kredit',nilai));
  snap:=jsonb_build_object('versi',s.versi,'versi_id',s.id,'nomor',s.nomor,'tanggal',hari,'ordinal',NEW.ordinal,'nilai',nilai,'baris',expected,'total',s.nilai,'mulai',s.mulai,'jumlah_bulan',s.jumlah_bulan,'penanggung_jawab',(owner40->>'pengguna')::uuid,'prinsipal',(owner40->>'prinsipal')::name,'prinsipal_oid',(owner40->>'oid')::oid);
  IF NEW.penugasan_id IS NOT NULL THEN snap:=snap||jsonb_build_object('penugasan_id',NEW.penugasan_id);END IF;
  IF NEW.snapshot IS DISTINCT FROM snap THEN RAISE EXCEPTION 'Snapshot pengakuan tidak sesuai';END IF;
  IF NEW.jenis='berhasil' THEN
   SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',debit,'kredit',kredit) ORDER BY urutan) INTO observed FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(NEW.perusahaan_id,NEW.jurnal_id);
   IF expected IS DISTINCT FROM observed OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id,draf_id,tanggal,diposting_oleh,permintaan_id)=(NEW.perusahaan_id,NEW.jurnal_id,lajur.identitas_pengakuan38(NEW.perusahaan_id,NEW.akar_id,s.versi,NEW.ordinal,'jurnal'),hari,NEW.pengguna_id,lajur.identitas_pengakuan38(NEW.perusahaan_id,NEW.akar_id,s.versi,NEW.ordinal,'posting'))) THEN RAISE EXCEPTION 'Jurnal pengakuan tidak sesuai';END IF;
   IF NEW.ordinal>1 AND NOT EXISTS(SELECT FROM lajur.pengakuan_biaya_dimuka WHERE(perusahaan_id,versi_id,ordinal,jenis)=(NEW.perusahaan_id,NEW.versi_id,NEW.ordinal-1,'berhasil')) THEN RAISE EXCEPTION 'Pengakuan tidak boleh melewati kejadian sebelumnya';END IF;
   IF(SELECT sum(e.nilai) FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.versi_id,e.jenis)=(NEW.perusahaan_id,NEW.versi_id,'berhasil'))>s.nilai THEN RAISE EXCEPTION 'Pengakuan melebihi nilai pembayaran';END IF;
  END IF;
 END IF;
 RETURN NULL;
END $$;
CREATE OR REPLACE FUNCTION lajur.biaya_dimuka_jatuh_tempo38(p_batas integer,p_kecuali uuid[]) RETURNS SETOF jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;
BEGIN
 IF p_batas IS NULL OR p_batas NOT BETWEEN 1 AND 10 OR p_kecuali IS NULL OR cardinality(p_kecuali)>100 OR array_position(p_kecuali,NULL) IS NOT NULL THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Batas pembacaan jadwal tidak valid';END IF;
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT role_oid INTO STRICT role_id FROM lajur.prinsipal WHERE role_name=session_user;
 RETURN QUERY WITH versions AS(
  SELECT DISTINCT ON(d.akar_id) d.* FROM lajur.biaya_dimuka d WHERE d.perusahaan_id=t ORDER BY d.akar_id,d.versi DESC
 ), pending AS(
  SELECT d.*,(SELECT coalesce(max(e.ordinal),0)+1 FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.versi_id,e.jenis)=(t,d.id,'berhasil')) ke,
  (SELECT max(e.waktu) FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id)=(t,d.akar_id)) last_attempt
  FROM versions d WHERE d.aksi<>'hapus' AND(d.pengguna_id,d.prinsipal,d.prinsipal_oid)=(a,session_user::name,role_id) AND NOT EXISTS(SELECT FROM lajur.penugasan_biaya_dimuka pa WHERE(pa.perusahaan_id,pa.versi_id)=(t,d.id)) AND lajur.otorisasi_pemilik40(t,a,session_user::name,role_id) AND NOT(d.akar_id=ANY(p_kecuali))
 ), due AS(SELECT d.*,lajur.tanggal_jurnal_berulang36(d.mulai,1,NULL,d.ke) hari FROM pending d WHERE d.ke<=d.jumlah_bulan)
 SELECT jsonb_build_object('akar',d.akar_id,'versi',d.versi,'tanggal',d.hari,'ordinal',d.ke)
 FROM due d WHERE d.hari<=(clock_timestamp() AT TIME ZONE 'Asia/Jakarta')::date AND NOT EXISTS(
  SELECT FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id,e.versi_id,e.ordinal,e.jenis)=(t,d.akar_id,d.id,d.ke,'gagal') AND e.waktu>clock_timestamp()-interval '5 minutes')
 ORDER BY d.last_attempt ASC NULLS FIRST,d.hari,d.akar_id LIMIT p_batas;
END $$;

-- Old callers keep generation0; no auto-adoption of a newer assignment.
CREATE OR REPLACE FUNCTION lajur.jalankan_pengakuan38(p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$ SELECT lajur.jalankan_pengakuan40(p_akar,p_versi,p_ordinal,p_key,NULL) $$;
CREATE OR REPLACE FUNCTION lajur.simpan_biaya_dimuka39(p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb,p_basis uuid[]) RETURNS uuid
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$ SELECT lajur.simpan_biaya_dimuka40(p_akar,p_revisi,p_key,p_aksi,p_raw,p_basis,NULL) $$;
REVOKE ALL ON FUNCTION lajur.jalankan_pengakuan40(uuid,integer,integer,uuid,uuid),lajur.biaya_dimuka_jatuh_tempo40(integer,uuid[]),lajur.simpan_biaya_dimuka40(uuid,integer,uuid,text,jsonb,uuid[],uuid) FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.jalankan_pengakuan40(uuid,integer,integer,uuid,uuid),lajur.biaya_dimuka_jatuh_tempo40(integer,uuid[]),lajur.simpan_biaya_dimuka40(uuid,integer,uuid,text,jsonb,uuid[],uuid) TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.registri_penanggung_biaya_dimuka40() RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$ SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0040_penanggung_biaya_dimuka' $$;
REVOKE ALL ON FUNCTION lajur.registri_penanggung_biaya_dimuka40() FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.registri_penanggung_biaya_dimuka40() TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;
