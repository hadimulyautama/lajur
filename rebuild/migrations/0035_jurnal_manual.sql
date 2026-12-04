-- Manual journal metadata is append-only; canonical posting/reversal is shared.
CREATE TABLE lajur.jurnal_manual (
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,akar_id uuid NOT NULL,versi integer NOT NULL CHECK(versi>0),
 asal_id uuid,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 aksi text NOT NULL CHECK(aksi IN('buat','ubah','hapus')),basis_revisi integer NOT NULL,
 tanggal date NOT NULL,nomor text NOT NULL CHECK(length(nomor) BETWEEN 1 AND 80),
 referensi text NOT NULL CHECK(length(referensi)<=500),baris jsonb NOT NULL,payload jsonb NOT NULL,
 tahun integer NOT NULL,urutan bigint,jurnal_id uuid,pembalik_id uuid,
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,akar_id,versi),
 UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,jurnal_id),UNIQUE(perusahaan_id,pembalik_id),
 UNIQUE(perusahaan_id,tahun,urutan),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.jurnal_manual(perusahaan_id,id) DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,asal_id) REFERENCES lajur.jurnal_manual(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),
 FOREIGN KEY(pembalik_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK((aksi='buat' AND id=akar_id AND versi=1 AND basis_revisi=0 AND asal_id IS NULL AND urutan>0 AND jurnal_id IS NOT NULL AND pembalik_id IS NULL)
 OR(aksi IN('ubah','hapus') AND id<>akar_id AND versi=basis_revisi+1 AND asal_id IS NOT NULL AND urutan IS NULL AND pembalik_id IS NOT NULL AND((aksi='ubah')=(jurnal_id IS NOT NULL))))
);
CREATE INDEX jurnal_manual_nomor ON lajur.jurnal_manual(perusahaan_id,nomor);
CREATE INDEX jurnal_manual_tanggal ON lajur.jurnal_manual(perusahaan_id,tanggal DESC,akar_id);
ALTER TABLE lajur.jurnal_manual ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.jurnal_manual FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.jurnal_manual USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.jurnal_manual
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.jurnal_manual FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
GRANT SELECT ON lajur.jurnal_manual TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.normalisasi_jurnal_manual35(p_raw jsonb) RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE r jsonb;v jsonb;hari date;d numeric;k numeric;dt numeric:=0;kt numeric:=0;items jsonb:='[]';
BEGIN
 IF jsonb_typeof(p_raw) IS DISTINCT FROM 'object' OR NOT(p_raw?&ARRAY['tanggal','nomor','referensi','baris'])
 OR p_raw-ARRAY['tanggal','nomor','referensi','baris']::text[]<>'{}'
 OR jsonb_typeof(p_raw->'tanggal') IS DISTINCT FROM 'string' OR(p_raw->>'tanggal')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
 OR jsonb_typeof(p_raw->'nomor') IS DISTINCT FROM 'string' OR length(p_raw->>'nomor')>80
 OR jsonb_typeof(p_raw->'referensi') IS DISTINCT FROM 'string' OR length(p_raw->>'referensi')>500
 OR(p_raw->>'nomor')<>btrim(p_raw->>'nomor') OR(p_raw->>'referensi')<>btrim(p_raw->>'referensi')
 OR(p_raw->>'nomor')~'[[:cntrl:]]' OR(p_raw->>'referensi')~'[[:cntrl:]]'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal, nomor atau referensi tidak valid';END IF;
 hari:=(p_raw->>'tanggal')::date;
 IF hari<'1900-01-01'::date OR hari>'9999-12-31'::date THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal jurnal di luar batas';END IF;
 IF jsonb_typeof(p_raw->'baris') IS DISTINCT FROM 'array' OR jsonb_array_length(p_raw->'baris') NOT BETWEEN 2 AND 50 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi2 sampai50 baris jurnal';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(p_raw->'baris') LOOP
  IF jsonb_typeof(r) IS DISTINCT FROM 'object' OR NOT(r?&ARRAY['akun','deskripsi','debit','kredit'])
  OR r-ARRAY['akun','deskripsi','debit','kredit']::text[]<>'{}'
  OR jsonb_typeof(r->'akun') IS DISTINCT FROM 'string' OR length(r->>'akun') NOT BETWEEN 1 AND 200
  OR r->>'akun'<>btrim(r->>'akun') OR(r->>'akun')~'[[:cntrl:]]'
  OR jsonb_typeof(r->'deskripsi') IS DISTINCT FROM 'string' OR length(r->>'deskripsi')>500
  OR r->>'deskripsi'<>btrim(r->>'deskripsi') OR(r->>'deskripsi')~'[[:cntrl:]]'
  OR jsonb_typeof(r->'debit') IS DISTINCT FROM 'number' OR(r->>'debit')!~'^[0-9]{1,15}$'
  OR jsonb_typeof(r->'kredit') IS DISTINCT FROM 'number' OR(r->>'kredit')!~'^[0-9]{1,15}$'
  THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun, deskripsi atau nilai baris tidak valid';END IF;
  d:=(r->>'debit')::numeric;k:=(r->>'kredit')::numeric;
  IF d>100000000000000 OR k>100000000000000 OR(d>0)=(k>0) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi salah satu debit atau kredit pada setiap baris';END IF;
  dt:=dt+d;kt:=kt+k;items:=items||jsonb_build_array(r);
 END LOOP;
 IF dt<=0 OR dt<>kt OR dt>100000000000000 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total debit dan kredit harus seimbang dan di dalam batas';END IF;
 RETURN jsonb_build_object('tanggal',hari,'nomor',p_raw->>'nomor','referensi',p_raw->>'referensi','baris',items);
END $$;
REVOKE ALL ON FUNCTION lajur.normalisasi_jurnal_manual35(jsonb) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.simpan_jurnal_manual35(p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;isi jsonb;e lajur.jurnal_manual%ROWTYPE;s lajur.jurnal_manual%ROWTYPE;
 event uuid;posted uuid;mirror uuid;lines jsonb;hari date;v_nomor text;ref text;counter bigint;yr integer;
BEGIN
 IF p_akar IS NULL OR p_key IS NULL OR p_revisi IS NULL OR p_revisi<0 OR p_aksi IS NULL OR p_aksi NOT IN('buat','ubah','hapus') THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas jurnal manual tidak valid';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 -- One company-local manual-document lock also serializes number allocation.
 -- No privileged session state, root pointer updates or cross-company lock.
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/jurnal-manual35/'||t::text,0));
 isi:=lajur.normalisasi_jurnal_manual35(p_raw);
 SELECT * INTO e FROM lajur.jurnal_manual WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(e.akar_id,e.basis_revisi,e.aksi,e.payload,e.pengguna_id) IS DISTINCT FROM(p_akar,p_revisi,p_aksi,isi,a) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas permintaan sudah digunakan untuk isian lain';END IF;
  RETURN e.id;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed' THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Simpan baru memerlukan READ COMMITTED';END IF;
 SELECT * INTO s FROM lajur.jurnal_manual WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY versi DESC LIMIT 1;
 IF p_aksi='buat' THEN
  IF FOUND OR p_revisi<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal sudah dibuat atau revisi berubah';END IF;
 ELSE
  IF NOT FOUND OR s.versi<>p_revisi OR s.aksi='hapus' THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal telah berubah atau tidak tersedia. Buka detail terbaru';END IF;
  IF p_aksi='hapus' AND isi<>jsonb_build_object('tanggal',s.tanggal,'nomor',s.nomor,'referensi',s.referensi,'baris',s.baris) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dampak Hapus berubah. Buka konfirmasi terbaru';END IF;
 END IF;
 hari:=(isi->>'tanggal')::date;yr:=extract(year FROM hari)::integer;ref:=isi->>'referensi';v_nomor:=isi->>'nomor';
 IF p_aksi='buat' THEN
  SELECT coalesce(max(urutan),0)+1 INTO counter FROM lajur.jurnal_manual WHERE perusahaan_id=t AND tahun=yr AND urutan IS NOT NULL;
  IF v_nomor='' THEN
   LOOP
    v_nomor:='JU-'||yr::text||'-'||lpad(counter::text,greatest(6,length(counter::text)),'0');
    EXIT WHEN NOT EXISTS(SELECT FROM lajur.jurnal_manual m WHERE m.perusahaan_id=t AND m.nomor=v_nomor);
    counter:=counter+1;
   END LOOP;
  END IF;
 ELSE
  IF v_nomor='' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nomor jurnal tidak boleh kosong saat Ubah';END IF;
 END IF;
 IF EXISTS(SELECT FROM lajur.jurnal_manual m WHERE m.perusahaan_id=t AND m.nomor=v_nomor AND m.akar_id<>p_akar) THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Nomor sudah digunakan oleh jurnal manual lain';END IF;
 IF p_aksi IN('ubah','hapus') THEN
  event:=gen_random_uuid();
  mirror:=lajur.balik_jurnal_berjejak(s.jurnal_id,gen_random_uuid(),gen_random_uuid(),s.tanggal,
   left('Pembalik jurnal manual '||s.nomor,500));
 ELSE event:=p_akar;END IF;
 IF p_aksi<>'hapus' THEN
  posted:=CASE WHEN p_aksi='buat' THEN p_akar ELSE gen_random_uuid() END;
  SELECT jsonb_agg(jsonb_build_object('akun',x->>'akun','debit',x->'debit','kredit',x->'kredit') ORDER BY n)
  INTO lines FROM jsonb_array_elements(isi->'baris') WITH ORDINALITY AS v(x,n);
  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
  VALUES(posted,t,a,left('Jurnal Umum '||v_nomor||CASE WHEN ref='' THEN '' ELSE ' · '||ref END,500),lines);
  posted:=lajur.posting_draf(posted,1,hari,p_key);
 END IF;
 INSERT INTO lajur.jurnal_manual(perusahaan_id,id,akar_id,versi,asal_id,permintaan_id,pengguna_id,aksi,basis_revisi,
 tanggal,nomor,referensi,baris,payload,tahun,urutan,jurnal_id,pembalik_id)
 VALUES(t,event,p_akar,p_revisi+1,CASE WHEN p_aksi='buat' THEN NULL ELSE s.id END,p_key,a,p_aksi,p_revisi,
 hari,v_nomor,ref,isi->'baris',isi,yr,CASE WHEN p_aksi='buat' THEN counter ELSE NULL END,posted,mirror);
 RETURN event;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_jurnal_manual35(uuid,integer,uuid,text,jsonb) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.simpan_jurnal_manual35(uuid,integer,uuid,text,jsonb) TO lajur_pilot_a,lajur_pilot_b;

-- Reconcile every metadata version against actual canonical entries at COMMIT.
CREATE FUNCTION lajur.jaga_jurnal_manual35() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE expected jsonb;observed jsonb;s lajur.jurnal_manual%ROWTYPE;
BEGIN
 IF NEW.aksi<>'buat' THEN
  SELECT * INTO STRICT s FROM lajur.jurnal_manual WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.asal_id);
  IF(s.akar_id,s.versi,s.aksi='hapus') IS DISTINCT FROM(NEW.akar_id,NEW.basis_revisi,false) THEN
   RAISE EXCEPTION 'Rantai koreksi jurnal manual tidak sesuai';END IF;
  SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',kredit,'kredit',debit) ORDER BY urutan) INTO expected
   FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(NEW.perusahaan_id,s.jurnal_id);
  SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',debit,'kredit',kredit) ORDER BY urutan) INTO observed
   FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(NEW.perusahaan_id,NEW.pembalik_id);
  IF expected IS DISTINCT FROM observed OR NOT EXISTS(SELECT FROM lajur.jurnal
   WHERE(perusahaan_id,id,tanggal,diposting_oleh)=(NEW.perusahaan_id,NEW.pembalik_id,s.tanggal,NEW.pengguna_id)) THEN
   RAISE EXCEPTION 'Pembalik jurnal manual tidak sesuai';END IF;
 END IF;
 IF NEW.jurnal_id IS NOT NULL THEN
  SELECT jsonb_agg(jsonb_build_object('akun',x->>'akun','debit',x->'debit','kredit',x->'kredit') ORDER BY n)
   INTO expected FROM jsonb_array_elements(NEW.baris) WITH ORDINALITY AS v(x,n);
  SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',debit,'kredit',kredit) ORDER BY urutan) INTO observed
   FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(NEW.perusahaan_id,NEW.jurnal_id);
  IF expected IS DISTINCT FROM observed OR NOT EXISTS(SELECT FROM lajur.jurnal
   WHERE(perusahaan_id,id,tanggal,diposting_oleh,permintaan_id)=(NEW.perusahaan_id,NEW.jurnal_id,NEW.tanggal,NEW.pengguna_id,NEW.permintaan_id)) THEN
   RAISE EXCEPTION 'Jurnal manual dan metadata tidak sesuai';END IF;
 END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_jurnal_manual35() FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
CREATE CONSTRAINT TRIGGER jurnal_manual_sesuai AFTER INSERT ON lajur.jurnal_manual
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_jurnal_manual35();
CREATE FUNCTION lajur.registri_jurnal_manual35() RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0035_jurnal_manual'
$$;
REVOKE ALL ON FUNCTION lajur.registri_jurnal_manual35() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_jurnal_manual35() TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;

-- Application roles do not gain SELECT on the period table.
CREATE FUNCTION lajur.periode_jurnal_manual35(p_hari date) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT count(*)=1 AND coalesce(bool_and(terbuka),false) FROM lajur.periode
 WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()) AND p_hari BETWEEN awal AND akhir
$$;
REVOKE ALL ON FUNCTION lajur.periode_jurnal_manual35(date) FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.periode_jurnal_manual35(date) TO lajur_pilot_a,lajur_pilot_b;
