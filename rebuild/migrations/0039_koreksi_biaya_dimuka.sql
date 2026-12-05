-- Full correction of wrong records, while every affected original period is open.
-- Receipt and journal history remain immutable. Existing38 rows receive NULL metadata.
ALTER TABLE lajur.biaya_dimuka ADD COLUMN basis_pengakuan uuid[];
ALTER TABLE lajur.biaya_dimuka ADD CONSTRAINT basis_pengakuan39_valid CHECK(basis_pengakuan IS NULL OR(cardinality(basis_pengakuan)<=120 AND array_position(basis_pengakuan,NULL)IS NULL));
DROP INDEX lajur.biaya_dimuka_satu_pengakuan;
CREATE UNIQUE INDEX biaya_dimuka_satu_pengakuan ON lajur.pengakuan_biaya_dimuka(perusahaan_id,versi_id,ordinal) WHERE jenis='berhasil';
CREATE TABLE lajur.pembalikan_pengakuan_biaya_dimuka(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,akar_id uuid NOT NULL,versi_id uuid NOT NULL,asal_event_id uuid NOT NULL,
 ordinal smallint NOT NULL CHECK(ordinal BETWEEN 1 AND 120),tanggal date NOT NULL,nilai bigint NOT NULL CHECK(nilai>0),
 jurnal_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,asal_event_id),UNIQUE(perusahaan_id,jurnal_id),UNIQUE(perusahaan_id,versi_id,ordinal),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.biaya_dimuka(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,versi_id) REFERENCES lajur.biaya_dimuka(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_event_id) REFERENCES lajur.pengakuan_biaya_dimuka(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id)
);
ALTER TABLE lajur.pembalikan_pengakuan_biaya_dimuka ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.pembalikan_pengakuan_biaya_dimuka FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.pembalikan_pengakuan_biaya_dimuka USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.pembalikan_pengakuan_biaya_dimuka FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.pembalikan_pengakuan_biaya_dimuka FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
GRANT SELECT ON lajur.pembalikan_pengakuan_biaya_dimuka TO lajur_pilot_a,lajur_pilot_b;


CREATE FUNCTION lajur.periksa_koreksi_biaya_dimuka39(p_perusahaan uuid,p_versi uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE d lajur.biaya_dimuka%ROWTYPE;s lajur.biaya_dimuka%ROWTYPE;ids uuid[];ord integer[];mirrors uuid[];replacement integer[];n integer;
BEGIN
 SELECT * INTO STRICT d FROM lajur.biaya_dimuka WHERE(perusahaan_id,id)=(p_perusahaan,p_versi);
 SELECT * INTO STRICT s FROM lajur.biaya_dimuka WHERE(perusahaan_id,id)=(p_perusahaan,d.asal_id);
 SELECT coalesce(array_agg(e.id ORDER BY e.ordinal),'{}'::uuid[]),coalesce(array_agg(e.ordinal::integer ORDER BY e.ordinal),'{}'::integer[]),coalesce(max(e.ordinal),0)
 INTO ids,ord,n FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.versi_id,e.jenis)=(p_perusahaan,s.id,'berhasil');
 IF ord<>ARRAY(SELECT generate_series(1,n)) OR d.basis_pengakuan IS DISTINCT FROM ids THEN RAISE EXCEPTION 'Basis pengakuan koreksi tidak lengkap atau berubah';END IF;
 IF n>0 AND(d.pengguna_id,d.prinsipal,d.prinsipal_oid) IS DISTINCT FROM(s.pengguna_id,s.prinsipal,s.prinsipal_oid) THEN RAISE EXCEPTION 'Koreksi pengakuan tidak boleh memindahkan penanggung jawab';END IF;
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
REVOKE ALL ON FUNCTION lajur.periksa_koreksi_biaya_dimuka39(uuid,uuid) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.jaga_pembalikan_pengakuan39() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;d lajur.biaya_dimuka%ROWTYPE;e lajur.pengakuan_biaya_dimuka%ROWTYPE;expected jsonb;observed jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT role_oid INTO STRICT role_id FROM lajur.prinsipal WHERE role_name=session_user;
 IF(NEW.perusahaan_id,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid)IS DISTINCT FROM(t,a,session_user::name,role_id) THEN RAISE EXCEPTION 'Identitas pembalik pengakuan tidak sesuai';END IF;
 SELECT * INTO STRICT d FROM lajur.biaya_dimuka WHERE(perusahaan_id,id)=(t,NEW.versi_id);
 SELECT * INTO STRICT e FROM lajur.pengakuan_biaya_dimuka WHERE(perusahaan_id,id)=(t,NEW.asal_event_id);
 IF(d.akar_id,d.asal_id,d.aksi IN('ubah','hapus'),d.pengguna_id,d.prinsipal,d.prinsipal_oid,e.akar_id,e.jenis,e.ordinal,e.tanggal,e.nilai)
 IS DISTINCT FROM(NEW.akar_id,e.versi_id,true,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid,NEW.akar_id,'berhasil'::text,NEW.ordinal,NEW.tanggal,NEW.nilai)
 OR NOT(e.id=ANY(d.basis_pengakuan)) THEN RAISE EXCEPTION 'Pembalik pengakuan tidak berasal dari versi sumber koreksi';END IF;
 IF NEW.jurnal_id IS DISTINCT FROM lajur.identitas_pengakuan38(t,NEW.akar_id,d.versi,NEW.ordinal,'pengakuan-pembalik39')
 OR NOT EXISTS(SELECT FROM lajur.jurnal j WHERE(j.perusahaan_id,j.id,j.draf_id,j.tanggal,j.diposting_oleh,j.permintaan_id)=
 (t,NEW.jurnal_id,NEW.jurnal_id,e.tanggal,NEW.pengguna_id,lajur.identitas_pengakuan38(t,NEW.akar_id,d.versi,NEW.ordinal,'pengakuan-pembalik-key39'))) THEN RAISE EXCEPTION 'Identitas jurnal pembalik pengakuan tidak sesuai';END IF;
 SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',kredit,'kredit',debit)ORDER BY urutan) INTO expected FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,e.jurnal_id);
 SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',debit,'kredit',kredit)ORDER BY urutan) INTO observed FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,NEW.jurnal_id);
 IF expected IS DISTINCT FROM observed THEN RAISE EXCEPTION 'Baris pembalik pengakuan bukan mirror jurnal sumber';END IF;
 PERFORM lajur.periksa_koreksi_biaya_dimuka39(t,d.id);
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_pembalikan_pengakuan39() FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
CREATE CONSTRAINT TRIGGER pembalikan_pengakuan_dimuka_sesuai AFTER INSERT ON lajur.pembalikan_pengakuan_biaya_dimuka DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_pembalikan_pengakuan39();


CREATE FUNCTION lajur.simpan_biaya_dimuka39(p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb,p_basis uuid[]) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;isi jsonb;receipt lajur.biaya_dimuka%ROWTYPE;s lajur.biaya_dimuka%ROWTYPE;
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
 isi:=lajur.normalisasi_biaya_dimuka38(p_raw);
 SELECT * INTO receipt FROM lajur.biaya_dimuka WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.akar_id,receipt.basis_revisi,receipt.aksi,receipt.payload,receipt.pengguna_id,receipt.prinsipal,receipt.prinsipal_oid,coalesce(receipt.basis_pengakuan,'{}'::uuid[])) IS DISTINCT FROM(p_akar,p_revisi,p_aksi,isi,a,session_user::name,role_id,p_basis) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas permintaan sudah digunakan untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Simpan baru memerlukan READ COMMITTED';END IF;
 IF EXISTS(SELECT FROM lajur.pengakuan_biaya_dimuka WHERE(perusahaan_id,permintaan_id)=(t,p_key)) THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas permintaan sudah digunakan';END IF;
 SELECT * INTO s FROM lajur.biaya_dimuka WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY versi DESC LIMIT 1;
 IF p_aksi='buat' THEN
  IF p_basis<>'{}'::uuid[] THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Basis dokumen baru harus kosong';END IF;
  IF FOUND OR p_revisi<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sudah dibuat';END IF;
 ELSE
  IF NOT FOUND OR s.versi<>p_revisi OR s.aksi='hapus' THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen berubah. Buka versi terbaru';END IF;
  SELECT coalesce(array_agg(e.id ORDER BY e.ordinal),'{}'::uuid[]),coalesce(max(e.ordinal),0) INTO actual,n
  FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.versi_id,e.jenis)=(t,s.id,'berhasil');
  IF actual<>p_basis THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan berubah setelah pratinjau. Hitung dampak terbaru; isian tetap';END IF;
  IF n>0 AND(s.pengguna_id,s.prinsipal,s.prinsipal_oid) IS DISTINCT FROM(a,session_user::name,role_id) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi setelah pengakuan hanya oleh penanggung jawab aktif yang sama; pengalihan belum tersedia';END IF;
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
 nomor,tahun,urutan,tanggal,mulai,jumlah_bulan,nilai,akun_aset,akun_beban,rekening_bayar,referensi,payload,jurnal_bayar,pembalik_id,basis_pengakuan)
 VALUES(t,event,p_akar,p_revisi+1,CASE WHEN p_aksi='buat' THEN NULL ELSE s.id END,p_revisi,p_aksi,p_key,a,session_user,role_id,
 nomor,yr,CASE WHEN p_aksi='buat' THEN counter ELSE NULL END,(isi->>'tanggal')::date,(isi->>'mulai')::date,(isi->>'jumlah_bulan')::smallint,(isi->>'nilai')::bigint,
 isi->>'akun_aset',isi->>'akun_beban',isi->>'rekening_bayar',isi->>'referensi',isi,posted,mirror,p_basis);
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

REVOKE ALL ON FUNCTION lajur.simpan_biaya_dimuka39(uuid,integer,uuid,text,jsonb,uuid[]) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.simpan_biaya_dimuka39(uuid,integer,uuid,text,jsonb,uuid[]) TO lajur_pilot_a,lajur_pilot_b;
CREATE FUNCTION lajur.registri_biaya_dimuka39() RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0039_koreksi_biaya_dimuka'
$$;
REVOKE ALL ON FUNCTION lajur.registri_biaya_dimuka39() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_biaya_dimuka39() TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;


CREATE OR REPLACE FUNCTION lajur.simpan_biaya_dimuka38(p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb) RETURNS uuid
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT lajur.simpan_biaya_dimuka39(p_akar,p_revisi,p_key,p_aksi,p_raw,'{}'::uuid[])
$$;


CREATE OR REPLACE FUNCTION lajur.jalankan_pengakuan38(p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;s lajur.biaya_dimuka%ROWTYPE;e lajur.pengakuan_biaya_dimuka%ROWTYPE;
 ke integer;hari date;nilai bigint;draft uuid;canonical_key uuid;posted uuid;event uuid:=gen_random_uuid();lines jsonb;snap jsonb;
 state text:='berhasil';reason text:='';message text;
BEGIN
 IF p_akar IS NULL OR p_key IS NULL OR p_versi IS NULL OR p_versi<1 OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 120 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pengakuan tidak lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/biaya-dimuka38/'||t::text||'/'||p_akar::text,0));
 SELECT role_oid INTO STRICT role_id FROM lajur.prinsipal WHERE role_name=session_user;
 SELECT * INTO e FROM lajur.pengakuan_biaya_dimuka WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(e.akar_id,(e.snapshot->>'versi')::integer,e.ordinal,e.pengguna_id,e.prinsipal,e.prinsipal_oid) IS DISTINCT FROM(p_akar,p_versi,p_ordinal,a,session_user::name,role_id) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas pengakuan sudah digunakan untuk kejadian lain';END IF;
  RETURN jsonb_build_object('jenis',e.jenis,'id',e.id,'jurnal',e.jurnal_id,'tanggal',e.tanggal,'ordinal',e.ordinal,'alasan',e.alasan);
 END IF;
 IF current_setting('transaction_isolation')<>'read committed' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengakuan baru memerlukan READ COMMITTED';END IF;
 IF EXISTS(SELECT FROM lajur.biaya_dimuka WHERE(perusahaan_id,permintaan_id)=(t,p_key)) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas permintaan sudah digunakan';END IF;
 SELECT * INTO s FROM lajur.biaya_dimuka WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY versi DESC LIMIT 1;
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Biaya dibayar di muka tidak tersedia';END IF;
 IF s.aksi='hapus' THEN RETURN jsonb_build_object('jenis','dihapus','jurnal',NULL);END IF;
 IF(s.pengguna_id,s.prinsipal,s.prinsipal_oid) IS DISTINCT FROM(a,session_user::name,role_id) THEN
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
 'total',s.nilai,'mulai',s.mulai,'jumlah_bulan',s.jumlah_bulan,'penanggung_jawab',s.pengguna_id,'prinsipal',s.prinsipal,'prinsipal_oid',s.prinsipal_oid);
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
 INSERT INTO lajur.pengakuan_biaya_dimuka(perusahaan_id,id,akar_id,versi_id,ordinal,tanggal,nilai,jenis,alasan,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,jurnal_id,snapshot)
 VALUES(t,event,p_akar,s.id,ke,hari,nilai,state,reason,p_key,a,session_user,role_id,posted,snap);
 RETURN jsonb_build_object('jenis',state,'id',event,'jurnal',posted,'tanggal',hari,'ordinal',ke,'alasan',reason);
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
  FROM versions d WHERE d.aksi<>'hapus' AND(d.pengguna_id,d.prinsipal,d.prinsipal_oid)=(a,session_user::name,role_id) AND NOT(d.akar_id=ANY(p_kecuali))
 ), due AS(SELECT d.*,lajur.tanggal_jurnal_berulang36(d.mulai,1,NULL,d.ke) hari FROM pending d WHERE d.ke<=d.jumlah_bulan)
 SELECT jsonb_build_object('akar',d.akar_id,'versi',d.versi,'tanggal',d.hari,'ordinal',d.ke)
 FROM due d WHERE d.hari<=(clock_timestamp() AT TIME ZONE 'Asia/Jakarta')::date AND NOT EXISTS(
  SELECT FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id,e.versi_id,e.ordinal,e.jenis)=(t,d.akar_id,d.id,d.ke,'gagal') AND e.waktu>clock_timestamp()-interval '5 minutes')
 ORDER BY d.last_attempt ASC NULLS FIRST,d.hari,d.akar_id LIMIT p_batas;
END $$;

CREATE OR REPLACE FUNCTION lajur.status_biaya_dimuka38(p_akar uuid) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;s lajur.biaya_dimuka%ROWTYPE;ke integer;diakui bigint;hari date;otorisasi boolean;tried boolean;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 SELECT * INTO s FROM lajur.biaya_dimuka WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY versi DESC LIMIT 1;
 IF NOT FOUND THEN RETURN NULL;END IF;
 SELECT coalesce(max(ordinal),0),coalesce(sum(nilai),0) INTO ke,diakui FROM lajur.pengakuan_biaya_dimuka WHERE(perusahaan_id,versi_id,jenis)=(t,s.id,'berhasil');
 hari:=CASE WHEN s.aksi='hapus' OR ke>=s.jumlah_bulan THEN NULL ELSE lajur.tanggal_jurnal_berulang36(s.mulai,1,NULL,ke+1) END;
 SELECT EXISTS(SELECT FROM lajur.pengakuan_biaya_dimuka WHERE(perusahaan_id,akar_id)=(t,p_akar)) INTO tried;
 SELECT EXISTS(SELECT FROM lajur.prinsipal p JOIN pg_roles r ON(r.rolname,r.oid)=(p.role_name,p.role_oid)
 JOIN lajur.keanggotaan m ON(m.pengguna_id,m.perusahaan_id)=(p.pengguna_id,p.perusahaan_id) JOIN lajur.pengguna u ON u.id=m.pengguna_id JOIN lajur.perusahaan c ON c.id=m.perusahaan_id
 WHERE(p.role_name,p.role_oid,p.perusahaan_id,p.pengguna_id)=(s.prinsipal,s.prinsipal_oid,t,s.pengguna_id)
 AND u.aktif AND m.aktif AND m.peran='admin' AND c.aktif AND r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls) INTO otorisasi;
 RETURN jsonb_build_object('akar',s.akar_id,'versi',s.versi,'status',CASE WHEN s.aksi='hapus' THEN 'dihapus' WHEN hari IS NULL THEN 'selesai' WHEN NOT otorisasi THEN 'akses_dijeda' WHEN EXISTS(SELECT FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id,e.versi_id,e.ordinal,e.jenis)=(t,p_akar,s.id,ke+1,'gagal')) THEN 'tertahan' ELSE 'aktif' END,
 'berikutnya',hari,'ordinal_berikutnya',CASE WHEN hari IS NULL THEN NULL ELSE ke+1 END,'jumlah_berhasil',ke,'diakui',diakui,
 'sisa',CASE WHEN s.aksi='hapus' THEN 0 ELSE s.nilai-diakui END,'pernah_dicoba',tried,'otorisasi_aktif',otorisasi,
 'terakhir_gagal',(SELECT jsonb_build_object('alasan',e.alasan,'tanggal',e.tanggal,'waktu',e.waktu,'versi_id',e.versi_id) FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id,e.versi_id,e.ordinal,e.jenis)=(t,p_akar,s.id,ke+1,'gagal') ORDER BY waktu DESC LIMIT 1),
 'coba_lagi_setelah',(SELECT max(e.waktu)+interval '5 minutes' FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id,e.versi_id,e.ordinal,e.jenis)=(t,p_akar,s.id,ke+1,'gagal')));
END $$;

CREATE OR REPLACE FUNCTION lajur.jaga_biaya_dimuka38() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;s lajur.biaya_dimuka%ROWTYPE;expected jsonb;observed jsonb;hari date;nilai bigint;snap jsonb;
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
  IF(s.akar_id,s.aksi='hapus',s.pengguna_id,s.prinsipal,s.prinsipal_oid,hari,nilai) IS DISTINCT FROM(NEW.akar_id,false,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid,NEW.tanggal,NEW.nilai) THEN RAISE EXCEPTION 'Pengakuan tidak sesuai versi pembayaran';END IF;
  expected:=jsonb_build_array(jsonb_build_object('akun',s.akun_beban,'debit',nilai,'kredit',0),jsonb_build_object('akun',s.akun_aset,'debit',0,'kredit',nilai));
  snap:=jsonb_build_object('versi',s.versi,'versi_id',s.id,'nomor',s.nomor,'tanggal',hari,'ordinal',NEW.ordinal,'nilai',nilai,'baris',expected,'total',s.nilai,'mulai',s.mulai,'jumlah_bulan',s.jumlah_bulan,'penanggung_jawab',s.pengguna_id,'prinsipal',s.prinsipal,'prinsipal_oid',s.prinsipal_oid);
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

CREATE OR REPLACE FUNCTION lajur._sumber_nomor_jurnal37(p_perusahaan uuid,p_jurnal uuid)
RETURNS TABLE(mesin text,peristiwa_id uuid,kaki text,asal_jurnal uuid)
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE n integer;
BEGIN
 SELECT count(*) INTO n FROM (
 SELECT 'BT'::text mesin,b.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.biaya_terutang b  WHERE b.perusahaan_id=p_perusahaan AND b.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BBT'::text mesin,p.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.pembayaran_biaya_terutang p  WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BT'::text mesin,p.biaya_id peristiwa_id,'balik' kaki,b.jurnal_id asal_jurnal FROM lajur.pembalikan_biaya_terutang p JOIN lajur.biaya_terutang b ON(b.perusahaan_id,b.id)=(p.perusahaan_id,p.biaya_id) WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BY'::text mesin,p.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.posting_dokumen_biaya p  WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BY'::text mesin,k.id peristiwa_id,'koreksi' kaki,p.jurnal_id asal_jurnal FROM lajur.koreksi_dokumen_biaya k JOIN lajur.posting_dokumen_biaya p ON(p.perusahaan_id,p.id)=(k.perusahaan_id,k.asal_id) WHERE k.perusahaan_id=p_perusahaan AND k.jurnal_pembalik=p_jurnal AND (true)
 UNION ALL
 SELECT 'BBY'::text mesin,p.jurnal_id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.pembayaran_item_biaya p  WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BBY'::text mesin,k.jurnal_id peristiwa_id,'balik' kaki,k.pembayaran_id asal_jurnal FROM lajur.koreksi_pembayaran_item k  WHERE k.perusahaan_id=p_perusahaan AND k.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'HBY'::text mesin,x.penghapusan_id peristiwa_id,'hapus-'||x.jenis kaki,x.asal_id asal_jurnal FROM lajur.jurnal_penghapusan_biaya x  WHERE x.perusahaan_id=p_perusahaan AND x.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FJ'::text mesin,f.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.faktur_jasa f  WHERE f.perusahaan_id=p_perusahaan AND f.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'TFJ'::text mesin,r.jurnal_id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.terima_faktur_jasa r  WHERE r.perusahaan_id=p_perusahaan AND r.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'TFJ'::text mesin,k.id peristiwa_id,'koreksi' kaki,k.asal_id asal_jurnal FROM lajur.koreksi_penerimaan_jasa k  WHERE k.perusahaan_id=p_perusahaan AND k.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FJ'::text mesin,k.id peristiwa_id,'koreksi' kaki,f.jurnal_id asal_jurnal FROM lajur.koreksi_faktur_jasa k JOIN lajur.faktur_jasa f ON(f.perusahaan_id,f.id)=(k.perusahaan_id,k.asal_id) WHERE k.perusahaan_id=p_perusahaan AND k.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FJ'::text mesin,h.id peristiwa_id,'hapus' kaki,f.jurnal_id asal_jurnal FROM lajur.penghapusan_faktur_jasa h JOIN lajur.faktur_jasa f ON(f.perusahaan_id,f.id)=(h.perusahaan_id,h.asal_id) WHERE h.perusahaan_id=p_perusahaan AND h.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'SA'::text mesin,s.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.saldo_awal_stok s  WHERE s.perusahaan_id=p_perusahaan AND s.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'SA'::text mesin,s.id peristiwa_id,'koreksi' kaki,p.jurnal_id asal_jurnal FROM lajur.saldo_awal_stok s JOIN lajur.saldo_awal_stok p ON(p.perusahaan_id,p.id)=(s.perusahaan_id,s.asal_id) WHERE s.perusahaan_id=p_perusahaan AND s.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'PB'::text mesin,p.id peristiwa_id,CASE WHEN p.jenis='balik' THEN 'balik' ELSE 'catat' END kaki,b.jurnal_id asal_jurnal FROM lajur.pembelian_barang_stok p LEFT JOIN lajur.pembelian_barang_stok b ON(b.perusahaan_id,b.id)=(p.perusahaan_id,p.asal_id) WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BPB'::text mesin,p.id peristiwa_id,CASE WHEN p.jenis='balik' THEN 'balik' ELSE 'catat' END kaki,b.jurnal_id asal_jurnal FROM lajur.pembayaran_pembelian p LEFT JOIN lajur.pembayaran_pembelian b ON(b.perusahaan_id,b.id)=(p.perusahaan_id,p.asal_id) WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'KP'::text mesin,k.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.konversi_produk k  WHERE k.perusahaan_id=p_perusahaan AND k.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'KP'::text mesin,x.id peristiwa_id,x.jenis kaki,k.jurnal_id asal_jurnal FROM lajur.koreksi_konversi_produk x JOIN lajur.konversi_produk k ON(k.perusahaan_id,k.id)=(x.perusahaan_id,x.asal_id) WHERE x.perusahaan_id=p_perusahaan AND x.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FB'::text mesin,f.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.faktur_barang_stok f  WHERE f.perusahaan_id=p_perusahaan AND f.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'JUB'::text mesin,m.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.jurnal_manual m  WHERE m.perusahaan_id=p_perusahaan AND m.jurnal_id=p_jurnal AND (EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')))
 UNION ALL
 SELECT 'JUB'::text mesin,m.id peristiwa_id,CASE WHEN m.aksi='hapus' THEN 'hapus' ELSE 'koreksi' END kaki,p.jurnal_id asal_jurnal FROM lajur.jurnal_manual m JOIN lajur.jurnal_manual p ON(p.perusahaan_id,p.id)=(m.perusahaan_id,m.asal_id) WHERE m.perusahaan_id=p_perusahaan AND m.pembalik_id=p_jurnal AND (EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')))
 UNION ALL
 SELECT 'JU'::text mesin,m.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.jurnal_manual m  WHERE m.perusahaan_id=p_perusahaan AND m.jurnal_id=p_jurnal AND (NOT EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')))
 UNION ALL
 SELECT 'JU'::text mesin,m.id peristiwa_id,CASE WHEN m.aksi='hapus' THEN 'hapus' ELSE 'koreksi' END kaki,p.jurnal_id asal_jurnal FROM lajur.jurnal_manual m JOIN lajur.jurnal_manual p ON(p.perusahaan_id,p.id)=(m.perusahaan_id,m.asal_id) WHERE m.perusahaan_id=p_perusahaan AND m.pembalik_id=p_jurnal AND (NOT EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')))
 UNION ALL
 SELECT 'BDM'::text mesin,d.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.biaya_dimuka d WHERE(d.perusahaan_id,d.jurnal_bayar)=(p_perusahaan,p_jurnal)
 UNION ALL
 SELECT 'BDM'::text mesin,d.id peristiwa_id,CASE WHEN d.aksi='hapus' THEN 'hapus' ELSE 'koreksi' END kaki,s.jurnal_bayar asal_jurnal FROM lajur.biaya_dimuka d JOIN lajur.biaya_dimuka s ON(s.perusahaan_id,s.id)=(d.perusahaan_id,d.asal_id) WHERE(d.perusahaan_id,d.pembalik_id)=(p_perusahaan,p_jurnal)
 UNION ALL
 SELECT 'ABDM'::text mesin,e.id peristiwa_id,'pengakuan' kaki,d.jurnal_bayar asal_jurnal FROM lajur.pengakuan_biaya_dimuka e JOIN lajur.biaya_dimuka d ON(d.perusahaan_id,d.id)=(e.perusahaan_id,e.versi_id) WHERE(e.perusahaan_id,e.jurnal_id,e.jenis)=(p_perusahaan,p_jurnal,'berhasil')
 UNION ALL
 SELECT 'ABDM'::text mesin,r.id peristiwa_id,'balik' kaki,e.jurnal_id asal_jurnal FROM lajur.pembalikan_pengakuan_biaya_dimuka r JOIN lajur.pengakuan_biaya_dimuka e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.asal_event_id) WHERE(r.perusahaan_id,r.jurnal_id)=(p_perusahaan,p_jurnal)
 ) s;
 IF n>1 THEN RAISE EXCEPTION 'Satu jurnal terhubung pada beberapa peristiwa yang tidak konsisten';END IF;
 IF n=0 THEN RETURN QUERY SELECT 'LAMA'::text,p_jurnal,'catat'::text,NULL::uuid;ELSE
 RETURN QUERY
 SELECT 'BT'::text mesin,b.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.biaya_terutang b  WHERE b.perusahaan_id=p_perusahaan AND b.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BBT'::text mesin,p.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.pembayaran_biaya_terutang p  WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BT'::text mesin,p.biaya_id peristiwa_id,'balik' kaki,b.jurnal_id asal_jurnal FROM lajur.pembalikan_biaya_terutang p JOIN lajur.biaya_terutang b ON(b.perusahaan_id,b.id)=(p.perusahaan_id,p.biaya_id) WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BY'::text mesin,p.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.posting_dokumen_biaya p  WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BY'::text mesin,k.id peristiwa_id,'koreksi' kaki,p.jurnal_id asal_jurnal FROM lajur.koreksi_dokumen_biaya k JOIN lajur.posting_dokumen_biaya p ON(p.perusahaan_id,p.id)=(k.perusahaan_id,k.asal_id) WHERE k.perusahaan_id=p_perusahaan AND k.jurnal_pembalik=p_jurnal AND (true)
 UNION ALL
 SELECT 'BBY'::text mesin,p.jurnal_id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.pembayaran_item_biaya p  WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BBY'::text mesin,k.jurnal_id peristiwa_id,'balik' kaki,k.pembayaran_id asal_jurnal FROM lajur.koreksi_pembayaran_item k  WHERE k.perusahaan_id=p_perusahaan AND k.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'HBY'::text mesin,x.penghapusan_id peristiwa_id,'hapus-'||x.jenis kaki,x.asal_id asal_jurnal FROM lajur.jurnal_penghapusan_biaya x  WHERE x.perusahaan_id=p_perusahaan AND x.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FJ'::text mesin,f.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.faktur_jasa f  WHERE f.perusahaan_id=p_perusahaan AND f.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'TFJ'::text mesin,r.jurnal_id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.terima_faktur_jasa r  WHERE r.perusahaan_id=p_perusahaan AND r.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'TFJ'::text mesin,k.id peristiwa_id,'koreksi' kaki,k.asal_id asal_jurnal FROM lajur.koreksi_penerimaan_jasa k  WHERE k.perusahaan_id=p_perusahaan AND k.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FJ'::text mesin,k.id peristiwa_id,'koreksi' kaki,f.jurnal_id asal_jurnal FROM lajur.koreksi_faktur_jasa k JOIN lajur.faktur_jasa f ON(f.perusahaan_id,f.id)=(k.perusahaan_id,k.asal_id) WHERE k.perusahaan_id=p_perusahaan AND k.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FJ'::text mesin,h.id peristiwa_id,'hapus' kaki,f.jurnal_id asal_jurnal FROM lajur.penghapusan_faktur_jasa h JOIN lajur.faktur_jasa f ON(f.perusahaan_id,f.id)=(h.perusahaan_id,h.asal_id) WHERE h.perusahaan_id=p_perusahaan AND h.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'SA'::text mesin,s.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.saldo_awal_stok s  WHERE s.perusahaan_id=p_perusahaan AND s.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'SA'::text mesin,s.id peristiwa_id,'koreksi' kaki,p.jurnal_id asal_jurnal FROM lajur.saldo_awal_stok s JOIN lajur.saldo_awal_stok p ON(p.perusahaan_id,p.id)=(s.perusahaan_id,s.asal_id) WHERE s.perusahaan_id=p_perusahaan AND s.pembalik_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'PB'::text mesin,p.id peristiwa_id,CASE WHEN p.jenis='balik' THEN 'balik' ELSE 'catat' END kaki,b.jurnal_id asal_jurnal FROM lajur.pembelian_barang_stok p LEFT JOIN lajur.pembelian_barang_stok b ON(b.perusahaan_id,b.id)=(p.perusahaan_id,p.asal_id) WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'BPB'::text mesin,p.id peristiwa_id,CASE WHEN p.jenis='balik' THEN 'balik' ELSE 'catat' END kaki,b.jurnal_id asal_jurnal FROM lajur.pembayaran_pembelian p LEFT JOIN lajur.pembayaran_pembelian b ON(b.perusahaan_id,b.id)=(p.perusahaan_id,p.asal_id) WHERE p.perusahaan_id=p_perusahaan AND p.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'KP'::text mesin,k.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.konversi_produk k  WHERE k.perusahaan_id=p_perusahaan AND k.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'KP'::text mesin,x.id peristiwa_id,x.jenis kaki,k.jurnal_id asal_jurnal FROM lajur.koreksi_konversi_produk x JOIN lajur.konversi_produk k ON(k.perusahaan_id,k.id)=(x.perusahaan_id,x.asal_id) WHERE x.perusahaan_id=p_perusahaan AND x.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'FB'::text mesin,f.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.faktur_barang_stok f  WHERE f.perusahaan_id=p_perusahaan AND f.jurnal_id=p_jurnal AND (true)
 UNION ALL
 SELECT 'JUB'::text mesin,m.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.jurnal_manual m  WHERE m.perusahaan_id=p_perusahaan AND m.jurnal_id=p_jurnal AND (EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')))
 UNION ALL
 SELECT 'JUB'::text mesin,m.id peristiwa_id,CASE WHEN m.aksi='hapus' THEN 'hapus' ELSE 'koreksi' END kaki,p.jurnal_id asal_jurnal FROM lajur.jurnal_manual m JOIN lajur.jurnal_manual p ON(p.perusahaan_id,p.id)=(m.perusahaan_id,m.asal_id) WHERE m.perusahaan_id=p_perusahaan AND m.pembalik_id=p_jurnal AND (EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')))
 UNION ALL
 SELECT 'JU'::text mesin,m.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.jurnal_manual m  WHERE m.perusahaan_id=p_perusahaan AND m.jurnal_id=p_jurnal AND (NOT EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')))
 UNION ALL
 SELECT 'JU'::text mesin,m.id peristiwa_id,CASE WHEN m.aksi='hapus' THEN 'hapus' ELSE 'koreksi' END kaki,p.jurnal_id asal_jurnal FROM lajur.jurnal_manual m JOIN lajur.jurnal_manual p ON(p.perusahaan_id,p.id)=(m.perusahaan_id,m.asal_id) WHERE m.perusahaan_id=p_perusahaan AND m.pembalik_id=p_jurnal AND (NOT EXISTS(SELECT FROM lajur.pelaksanaan_jurnal_berulang e WHERE(e.perusahaan_id,e.jurnal_akar_id,e.jenis)=(m.perusahaan_id,m.akar_id,'berhasil')))
 UNION ALL
 SELECT 'BDM'::text mesin,d.id peristiwa_id,'catat' kaki,NULL::uuid asal_jurnal FROM lajur.biaya_dimuka d WHERE(d.perusahaan_id,d.jurnal_bayar)=(p_perusahaan,p_jurnal)
 UNION ALL
 SELECT 'BDM'::text mesin,d.id peristiwa_id,CASE WHEN d.aksi='hapus' THEN 'hapus' ELSE 'koreksi' END kaki,s.jurnal_bayar asal_jurnal FROM lajur.biaya_dimuka d JOIN lajur.biaya_dimuka s ON(s.perusahaan_id,s.id)=(d.perusahaan_id,d.asal_id) WHERE(d.perusahaan_id,d.pembalik_id)=(p_perusahaan,p_jurnal)
 UNION ALL
 SELECT 'ABDM'::text mesin,e.id peristiwa_id,'pengakuan' kaki,d.jurnal_bayar asal_jurnal FROM lajur.pengakuan_biaya_dimuka e JOIN lajur.biaya_dimuka d ON(d.perusahaan_id,d.id)=(e.perusahaan_id,e.versi_id) WHERE(e.perusahaan_id,e.jurnal_id,e.jenis)=(p_perusahaan,p_jurnal,'berhasil')
 UNION ALL
 SELECT 'ABDM'::text mesin,r.id peristiwa_id,'balik' kaki,e.jurnal_id asal_jurnal FROM lajur.pembalikan_pengakuan_biaya_dimuka r JOIN lajur.pengakuan_biaya_dimuka e ON(e.perusahaan_id,e.id)=(r.perusahaan_id,r.asal_event_id) WHERE(r.perusahaan_id,r.jurnal_id)=(p_perusahaan,p_jurnal);
 END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._sumber_nomor_jurnal37(uuid,uuid) FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;
