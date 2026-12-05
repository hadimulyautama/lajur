-- Company-owned prepaid execution; historical human facts are unchanged.
-- The installation authority provisions the fixed NOLOGIN group before this DDL.
DO $$ BEGIN
 IF NOT EXISTS(SELECT FROM pg_roles WHERE rolname='lajur_automation_executor' AND NOT rolcanlogin AND NOT rolsuper AND NOT rolcreatedb AND NOT rolcreaterole AND NOT rolbypassrls AND NOT rolreplication) THEN
  RAISE EXCEPTION 'Grup eksekutor perusahaan tidak sah'; END IF;
 IF EXISTS(SELECT FROM pg_auth_members WHERE member=(SELECT oid FROM pg_roles WHERE rolname='lajur_automation_executor')) THEN
  RAISE EXCEPTION 'Grup eksekutor tidak boleh mewarisi role lain'; END IF;
END $$;
ALTER TABLE lajur.pengguna ADD COLUMN jenis_subjek text NOT NULL DEFAULT 'manusia' CHECK(jenis_subjek IN('manusia','sistem'));
ALTER TABLE lajur.pengguna ADD CONSTRAINT pengguna_jenis_unik41 UNIQUE(id,jenis_subjek);
CREATE TABLE lajur.eksekutor_perusahaan41(
 perusahaan_id uuid PRIMARY KEY REFERENCES lajur.perusahaan(id),
 pengguna_id uuid NOT NULL UNIQUE,jenis_subjek text NOT NULL DEFAULT 'sistem' CHECK(jenis_subjek='sistem'),
 role_name name NOT NULL UNIQUE,role_oid oid NOT NULL UNIQUE,aktif boolean NOT NULL DEFAULT false,
 FOREIGN KEY(pengguna_id,jenis_subjek) REFERENCES lajur.pengguna(id,jenis_subjek)
);
REVOKE ALL ON lajur.eksekutor_perusahaan41 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
GRANT SELECT ON lajur.eksekutor_perusahaan41 TO lajur_pilot_identity;
CREATE TABLE lajur.audit_eksekutor41(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),
 tindakan text NOT NULL,prinsipal name NOT NULL,lama jsonb,baru jsonb,waktu timestamptz NOT NULL DEFAULT clock_timestamp()
);
REVOKE ALL ON lajur.audit_eksekutor41 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE TRIGGER audit_eksekutor_tetap41 BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.audit_eksekutor41 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE FUNCTION lajur.jaga_eksekutor41() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM pg_advisory_xact_lock(714602983771::bigint);
 IF TG_OP<>'DELETE' THEN
  IF NOT EXISTS(SELECT FROM pg_roles r WHERE(r.rolname,r.oid)=(NEW.role_name,NEW.role_oid)
   AND(r.rolcanlogin OR NOT NEW.aktif) AND r.rolinherit AND NOT r.rolsuper AND NOT r.rolcreatedb AND NOT r.rolcreaterole AND NOT r.rolbypassrls AND NOT r.rolreplication
   AND EXISTS(SELECT FROM pg_auth_members m JOIN pg_roles g ON g.oid=m.roleid WHERE m.member=r.oid AND g.rolname='lajur_automation_executor' AND m.inherit_option AND NOT m.admin_option AND NOT m.set_option)
   AND NOT EXISTS(SELECT FROM pg_auth_members m JOIN pg_roles g ON g.oid=m.roleid WHERE m.member=r.oid AND g.rolname<>'lajur_automation_executor')) THEN
   RAISE EXCEPTION 'Binding eksekutor perusahaan tidak sah';END IF;
  IF EXISTS(SELECT FROM lajur.keanggotaan WHERE pengguna_id=NEW.pengguna_id) OR EXISTS(SELECT FROM lajur.prinsipal WHERE role_name=NEW.role_name OR role_oid=NEW.role_oid) THEN
   RAISE EXCEPTION 'Eksekutor Sistem tidak boleh memakai keanggotaan manusia';END IF;
 END IF;
 INSERT INTO lajur.audit_eksekutor41(perusahaan_id,tindakan,prinsipal,lama,baru)
 VALUES(CASE WHEN TG_OP='DELETE' THEN OLD.perusahaan_id ELSE NEW.perusahaan_id END,TG_OP,session_user,CASE WHEN TG_OP='INSERT' THEN NULL ELSE to_jsonb(OLD) END,CASE WHEN TG_OP='DELETE' THEN NULL ELSE to_jsonb(NEW) END);
 RETURN NULL;
END $$;
CREATE TRIGGER jaga_eksekutor41 AFTER INSERT OR UPDATE OR DELETE ON lajur.eksekutor_perusahaan41 FOR EACH ROW EXECUTE FUNCTION lajur.jaga_eksekutor41();
CREATE FUNCTION lajur.jaga_jenis_subjek41() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM pg_advisory_xact_lock(714602983771::bigint);
 IF TG_TABLE_NAME='pengguna' THEN
  IF TG_OP='UPDATE' AND NEW.jenis_subjek IS DISTINCT FROM OLD.jenis_subjek THEN RAISE EXCEPTION 'Jenis subjek audit tidak dapat diubah';END IF;
  IF NEW.jenis_subjek='sistem' AND NEW.aktif THEN RAISE EXCEPTION 'Subjek Sistem bukan akun login manusia';END IF;
 ELSE
  IF EXISTS(SELECT FROM lajur.pengguna WHERE id=NEW.pengguna_id AND jenis_subjek='sistem') THEN RAISE EXCEPTION 'Sistem bukan anggota staf';END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER jaga_jenis_subjek41 BEFORE INSERT OR UPDATE ON lajur.pengguna FOR EACH ROW EXECUTE FUNCTION lajur.jaga_jenis_subjek41();
CREATE TRIGGER jaga_anggota_subjek41 BEFORE INSERT OR UPDATE ON lajur.keanggotaan FOR EACH ROW EXECUTE FUNCTION lajur.jaga_jenis_subjek41();
CREATE TRIGGER kunci_otoritas41 BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON lajur.eksekutor_perusahaan41 FOR EACH STATEMENT EXECUTE FUNCTION lajur.kunci_perubahan_otoritas();
CREATE FUNCTION lajur.sistem_perusahaan41(p_perusahaan uuid) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT FROM lajur.eksekutor_perusahaan41 p JOIN pg_roles r ON(r.rolname,r.oid)=(p.role_name,p.role_oid)
 JOIN lajur.pengguna u ON(u.id,u.jenis_subjek)=(p.pengguna_id,'sistem') JOIN lajur.perusahaan c ON c.id=p.perusahaan_id
 WHERE p.perusahaan_id=p_perusahaan AND p.aktif AND c.aktif AND NOT u.aktif
 AND r.rolcanlogin AND r.rolinherit AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT r.rolreplication AND NOT r.rolcreatedb AND NOT r.rolcreaterole
 AND EXISTS(SELECT FROM pg_auth_members m JOIN pg_roles g ON g.oid=m.roleid WHERE m.member=r.oid AND g.rolname='lajur_automation_executor' AND m.inherit_option AND NOT m.admin_option AND NOT m.set_option)
 AND NOT EXISTS(SELECT FROM pg_auth_members m JOIN pg_roles g ON g.oid=m.roleid WHERE m.member=r.oid AND g.rolname<>'lajur_automation_executor')
 AND has_database_privilege(r.oid,current_database(),'CONNECT') AND has_schema_privilege(r.oid,'lajur','USAGE'))
$$;
-- Rebuildable operational status, never a financial receipt or proof of posting.
CREATE TABLE lajur.kesehatan_otomasi41(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),mesin text NOT NULL CHECK(mesin IN('prepaid41','recurring41')),
 status text NOT NULL CHECK(status IN('siap','gangguan')),alasan text NOT NULL CHECK(alasan IN('','transport','konfigurasi','metadata')),
 diperiksa_pada timestamptz NOT NULL,PRIMARY KEY(perusahaan_id,mesin),
 CHECK((status='siap')=(alasan=''))
);
REVOKE ALL ON lajur.kesehatan_otomasi41 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur.catat_kesehatan_otomasi41(p_perusahaan uuid,p_mesin text,p_status text,p_alasan text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$ BEGIN
 IF session_user<>'lajur_pilot_identity' OR p_mesin NOT IN('prepaid41','recurring41') OR p_mesin IS NULL
 OR p_status NOT IN('siap','gangguan') OR p_status IS NULL OR p_alasan NOT IN('','transport','konfigurasi','metadata') OR p_alasan IS NULL
 OR(p_status='siap')IS DISTINCT FROM(p_alasan='') OR NOT EXISTS(SELECT FROM lajur.eksekutor_perusahaan41 WHERE perusahaan_id=p_perusahaan) THEN
 RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Status operasional tidak sah';END IF;
 INSERT INTO lajur.kesehatan_otomasi41(perusahaan_id,mesin,status,alasan,diperiksa_pada)VALUES(p_perusahaan,p_mesin,p_status,p_alasan,clock_timestamp())
 ON CONFLICT(perusahaan_id,mesin)DO UPDATE SET status=excluded.status,alasan=excluded.alasan,diperiksa_pada=excluded.diperiksa_pada;
END $$;
CREATE OR REPLACE FUNCTION lajur.konteks() RETURNS TABLE(pengguna_id uuid,perusahaan_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT p.pengguna_id,p.perusahaan_id FROM lajur.prinsipal p JOIN pg_roles r ON(r.rolname,r.oid)=(p.role_name,p.role_oid)
 JOIN lajur.keanggotaan m ON(m.pengguna_id,m.perusahaan_id)=(p.pengguna_id,p.perusahaan_id)
 JOIN lajur.pengguna u ON u.id=p.pengguna_id JOIN lajur.perusahaan c ON c.id=p.perusahaan_id
 WHERE p.role_name=session_user AND m.aktif AND u.aktif AND u.jenis_subjek='manusia' AND c.aktif AND m.peran='admin'
 UNION ALL
 SELECT p.pengguna_id,p.perusahaan_id FROM lajur.eksekutor_perusahaan41 p
 WHERE p.role_name=session_user AND lajur.sistem_perusahaan41(p.perusahaan_id)
$$;
CREATE FUNCTION lajur.oid_aktor41() RETURNS oid LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT p.role_oid FROM lajur.prinsipal p WHERE p.role_name=session_user
 UNION ALL SELECT p.role_oid FROM lajur.eksekutor_perusahaan41 p WHERE p.role_name=session_user
$$;
CREATE FUNCTION lajur.asal_aktor41() RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT u.jenis_subjek FROM lajur.konteks() k JOIN lajur.pengguna u ON u.id=k.pengguna_id
$$;


CREATE FUNCTION lajur._pengakuan_biaya_dimuka41(p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid,p_asal text) RETURNS jsonb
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
 SELECT lajur.oid_aktor41() INTO STRICT role_id;
 IF p_asal NOT IN('otomatis','koreksi') OR p_asal IS NULL OR lajur.asal_aktor41() IS DISTINCT FROM(CASE WHEN p_asal='otomatis' THEN 'sistem' ELSE 'manusia' END) THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Asal pelaksanaan tidak sah';END IF;
 SELECT * INTO e FROM lajur.pengakuan_biaya_dimuka WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(e.akar_id,(e.snapshot->>'versi')::integer,e.ordinal,e.pengguna_id,e.prinsipal,e.prinsipal_oid,e.snapshot->>'asal_pelaksanaan') IS DISTINCT FROM(p_akar,p_versi,p_ordinal,a,session_user::name,role_id,p_asal) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas pengakuan sudah digunakan untuk kejadian lain';END IF;
  RETURN jsonb_build_object('jenis',e.jenis,'id',e.id,'jurnal',e.jurnal_id,'tanggal',e.tanggal,'ordinal',e.ordinal,'alasan',e.alasan);
 END IF;
 IF current_setting('transaction_isolation')<>'read committed' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengakuan baru memerlukan READ COMMITTED';END IF;
 IF EXISTS(SELECT FROM lajur.biaya_dimuka WHERE(perusahaan_id,permintaan_id)=(t,p_key)) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas permintaan sudah digunakan';END IF;
 SELECT * INTO s FROM lajur.biaya_dimuka WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY versi DESC LIMIT 1;
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Biaya dibayar di muka tidak tersedia';END IF;
 IF s.aksi='hapus' THEN RETURN jsonb_build_object('jenis','dihapus','jurnal',NULL);END IF;
 IF p_asal='koreksi' AND s.aksi<>'ubah' THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Pengakuan pengganti hanya di dalam koreksi';END IF;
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
 'total',s.nilai,'mulai',s.mulai,'jumlah_bulan',s.jumlah_bulan,'pelaksana',lajur.asal_aktor41(),'asal_pelaksanaan',p_asal,'prinsipal',session_user::name,'prinsipal_oid',role_id);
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
 VALUES(t,event,p_akar,s.id,ke,hari,nilai,state,reason,p_key,a,session_user,role_id,posted,snap,NULL);
 RETURN jsonb_build_object('jenis',state,'id',event,'jurnal',posted,'tanggal',hari,'ordinal',ke,'alasan',reason);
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
 IF lajur.asal_aktor41()<>'manusia' THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Tindakan ini memerlukan pengguna manusia yang berhak';END IF;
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
    outcome:=lajur._pengakuan_biaya_dimuka41(p_akar,p_revisi+1,i,gen_random_uuid(),'koreksi');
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
 SELECT lajur.oid_aktor41() INTO STRICT role_id;
 IF(NEW.perusahaan_id,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid) IS DISTINCT FROM(t,a,session_user::name,role_id) THEN RAISE EXCEPTION 'Identitas bukti biaya dibayar di muka tidak sesuai';END IF;
 IF TG_TABLE_NAME='biaya_dimuka' THEN
  IF lajur.asal_aktor41()<>'manusia' THEN RAISE EXCEPTION 'Tindakan manual memerlukan pengguna manusia';END IF;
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
  IF NEW.penugasan_id IS NOT NULL OR(s.akar_id,s.aksi='hapus',hari,nilai) IS DISTINCT FROM(NEW.akar_id,false,NEW.tanggal,NEW.nilai) THEN RAISE EXCEPTION 'Pengakuan tidak sesuai sumber perusahaan';END IF;
  IF(lajur.asal_aktor41(),NEW.snapshot->>'asal_pelaksanaan') NOT IN(('sistem','otomatis'),('manusia','koreksi')) THEN RAISE EXCEPTION 'Asal pengakuan tidak sah';END IF;
  IF lajur.asal_aktor41()='manusia' AND s.aksi<>'ubah' THEN RAISE EXCEPTION 'Pengakuan manusia hanya untuk koreksi';END IF;
  expected:=jsonb_build_array(jsonb_build_object('akun',s.akun_beban,'debit',nilai,'kredit',0),jsonb_build_object('akun',s.akun_aset,'debit',0,'kredit',nilai));
  snap:=jsonb_build_object('versi',s.versi,'versi_id',s.id,'nomor',s.nomor,'tanggal',hari,'ordinal',NEW.ordinal,'nilai',nilai,'baris',expected,'total',s.nilai,'mulai',s.mulai,'jumlah_bulan',s.jumlah_bulan,'pelaksana',lajur.asal_aktor41(),'asal_pelaksanaan',NEW.snapshot->>'asal_pelaksanaan','prinsipal',session_user::name,'prinsipal_oid',role_id);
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

CREATE FUNCTION lajur.biaya_dimuka_jatuh_tempo41(p_batas integer,p_kecuali uuid[]) RETURNS SETOF jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;
BEGIN
 IF p_batas IS NULL OR p_batas NOT BETWEEN 1 AND 10 OR p_kecuali IS NULL OR cardinality(p_kecuali)>100 OR array_position(p_kecuali,NULL) IS NOT NULL THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Batas pembacaan jadwal tidak valid';END IF;
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF lajur.asal_aktor41()<>'sistem' THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Antrean memerlukan eksekutor Sistem';END IF;
 RETURN QUERY WITH versions AS(
  SELECT DISTINCT ON(d.akar_id) d.* FROM lajur.biaya_dimuka d WHERE d.perusahaan_id=t ORDER BY d.akar_id,d.versi DESC
 ), pending AS(
  SELECT d.*,(SELECT coalesce(max(e.ordinal),0)+1 FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.versi_id,e.jenis)=(t,d.id,'berhasil')) ke,
  (SELECT max(e.waktu) FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id)=(t,d.akar_id)) last_attempt
  FROM versions d WHERE d.aksi<>'hapus' AND NOT(d.akar_id=ANY(p_kecuali))
 ), due AS(SELECT d.*,lajur.tanggal_jurnal_berulang36(d.mulai,1,NULL,d.ke) hari FROM pending d WHERE d.ke<=d.jumlah_bulan)
 SELECT jsonb_build_object('akar',d.akar_id,'versi',d.versi,'tanggal',d.hari,'ordinal',d.ke)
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
 assignment40:=lajur.penugasan_terakhir40(t,s.id);
 otorisasi:=lajur.sistem_perusahaan41(t);
 RETURN jsonb_build_object('akar',s.akar_id,'versi',s.versi,'status',CASE WHEN s.aksi='hapus' THEN 'dihapus' WHEN hari IS NULL THEN 'selesai' WHEN NOT otorisasi THEN 'sistem_belum_siap' WHEN NOT EXISTS(SELECT FROM lajur.kesehatan_otomasi41 h WHERE(h.perusahaan_id,h.mesin)=(t,'prepaid41')AND h.diperiksa_pada>=clock_timestamp()-interval '3 minutes')THEN 'worker_belum_dikonfirmasi' WHEN EXISTS(SELECT FROM lajur.kesehatan_otomasi41 h WHERE(h.perusahaan_id,h.mesin,h.status)=(t,'prepaid41','gangguan'))THEN 'sistem_belum_siap' WHEN EXISTS(SELECT FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id,e.versi_id,e.ordinal,e.jenis)=(t,p_akar,s.id,ke+1,'gagal')) THEN 'tertahan' ELSE 'aktif' END,
 'berikutnya',hari,'ordinal_berikutnya',CASE WHEN hari IS NULL THEN NULL ELSE ke+1 END,'jumlah_berhasil',ke,'diakui',diakui,
 'sisa',CASE WHEN s.aksi='hapus' THEN 0 ELSE s.nilai-diakui END,'pernah_dicoba',tried,'otorisasi_aktif',otorisasi,
 'terakhir_gagal',(SELECT jsonb_build_object('alasan',e.alasan,'tanggal',e.tanggal,'waktu',e.waktu,'versi_id',e.versi_id) FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id,e.versi_id,e.ordinal,e.jenis)=(t,p_akar,s.id,ke+1,'gagal') ORDER BY waktu DESC LIMIT 1),
 'penugasan',assignment40,'pelaksana','sistem','perusahaan',t,'pernah_dialihkan',lajur.pernah_dialihkan40(t,p_akar),
 'kesehatan_otomasi',(SELECT jsonb_build_object('status',h.status,'alasan',h.alasan,'diperiksa_pada',h.diperiksa_pada)FROM lajur.kesehatan_otomasi41 h WHERE(h.perusahaan_id,h.mesin)=(t,'prepaid41')),
 'coba_lagi_setelah',(SELECT max(e.waktu)+interval '5 minutes' FROM lajur.pengakuan_biaya_dimuka e WHERE(e.perusahaan_id,e.akar_id,e.versi_id,e.ordinal,e.jenis)=(t,p_akar,s.id,ke+1,'gagal')));
END $$;


CREATE OR REPLACE FUNCTION lajur.jalankan_pengakuan40(p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid,p_penugasan uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$ BEGIN RAISE EXCEPTION USING ERRCODE='0A000',MESSAGE='Gunakan eksekutor Sistem perusahaan';END $$;
CREATE OR REPLACE FUNCTION lajur.biaya_dimuka_jatuh_tempo40(p_batas integer,p_kecuali uuid[]) RETURNS SETOF jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$ BEGIN RAISE EXCEPTION USING ERRCODE='0A000',MESSAGE='Gunakan antrean Sistem perusahaan';END $$;
CREATE OR REPLACE FUNCTION lajur.biaya_dimuka_jatuh_tempo38(p_batas integer,p_kecuali uuid[]) RETURNS SETOF jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$ BEGIN RAISE EXCEPTION USING ERRCODE='0A000',MESSAGE='Gunakan antrean Sistem perusahaan';END $$;
CREATE FUNCTION lajur.jalankan_pengakuan41(p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$ SELECT lajur._pengakuan_biaya_dimuka41(p_akar,p_versi,p_ordinal,p_key,'otomatis') $$;
CREATE FUNCTION lajur.registri_otomasi_perusahaan41() RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0041_otomasi_perusahaan' $$;
-- Historical assignments remain readable, but cannot create a new operational dependency.
REVOKE EXECUTE ON FUNCTION lajur.alih_penanggung_biaya_dimuka40(uuid,integer,uuid,uuid,uuid,name,oid,text,uuid[]) FROM lajur_pilot_a,lajur_pilot_b;
GRANT USAGE ON SCHEMA lajur TO lajur_automation_executor;
DO $$ DECLARE r record; BEGIN
 FOR r IN SELECT p.oid::regprocedure sig FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur' AND p.proname IN(
 'catat_kesehatan_otomasi41','jaga_eksekutor41','jaga_jenis_subjek41','sistem_perusahaan41','oid_aktor41','asal_aktor41','_pengakuan_biaya_dimuka41','biaya_dimuka_jatuh_tempo41','jalankan_pengakuan41','registri_otomasi_perusahaan41') LOOP
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',r.sig);
 END LOOP;
END $$;
GRANT EXECUTE ON FUNCTION lajur.biaya_dimuka_jatuh_tempo41(integer,uuid[]),lajur.jalankan_pengakuan41(uuid,integer,integer,uuid),lajur.registri_otomasi_perusahaan41() TO lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.registri_otomasi_perusahaan41() TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;

GRANT EXECUTE ON FUNCTION lajur.catat_kesehatan_otomasi41(uuid,text,text,text) TO lajur_pilot_identity;
