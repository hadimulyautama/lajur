-- Candidate0061 manual bank evidence. Exact0060 predecessor; not deployed.
-- No canonical journal rows, old metadata or history are rewritten.
CREATE TABLE lajur.kas_bank_nomor(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),tahun integer NOT NULL CHECK(tahun BETWEEN 1900 AND 9999),
 jenis text NOT NULL CHECK(jenis IN('BB','RC')),terakhir bigint NOT NULL CHECK(terakhir BETWEEN 1 AND 999999999999),PRIMARY KEY(perusahaan_id,tahun,jenis));
CREATE TABLE lajur.kas_bank_revisi(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),akun text NOT NULL,
 revisi integer NOT NULL DEFAULT 0 CHECK(revisi>=0),PRIMARY KEY(perusahaan_id,akun),
 FOREIGN KEY(perusahaan_id,akun)REFERENCES lajur.rekening(perusahaan_id,kode));
CREATE TABLE lajur.kas_bank_baris_bank(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,akun text NOT NULL,
 tanggal date NOT NULL,jumlah_minor bigint NOT NULL CHECK(jumlah_minor<>0 AND abs(jumlah_minor)<=100000000000000),
 mata_uang text NOT NULL CHECK(mata_uang='IDR'),sumber text NOT NULL CHECK(sumber='bank_statement_manual'),
 referensi text NOT NULL CHECK(length(btrim(referensi))BETWEEN 1 AND 200),deskripsi text NOT NULL CHECK(length(deskripsi)<=480),
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 dibuat_pada timestamptz NOT NULL DEFAULT clock_timestamp(),nomor text NOT NULL CHECK(nomor~'^BB-[0-9]{4}-[0-9]{6,12}$'AND split_part(nomor,'-',2)::integer=extract(year FROM tanggal)),UNIQUE(perusahaan_id,nomor),PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,akun,id),
 FOREIGN KEY(perusahaan_id,akun)REFERENCES lajur.rekening(perusahaan_id,kode));
CREATE INDEX kas_bank_baris_akun ON lajur.kas_bank_baris_bank(perusahaan_id,akun,tanggal,dibuat_pada,id);
CREATE TABLE lajur.kas_bank_cocok(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,akun text NOT NULL,nomor text NOT NULL CHECK(nomor~'^RC-[0-9]{4}-[0-9]{6,12}$'),UNIQUE(perusahaan_id,nomor),catatan text NOT NULL CHECK(length(catatan)<=480),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,akun,id),
 FOREIGN KEY(perusahaan_id,akun)REFERENCES lajur.rekening(perusahaan_id,kode));
CREATE TABLE lajur.kas_bank_peristiwa(
 perusahaan_id uuid NOT NULL,cocok_id uuid NOT NULL,versi integer NOT NULL CHECK(versi IN(1,2)),
 aksi text NOT NULL CHECK(aksi IN('cocok','batal')),alasan text NOT NULL CHECK(length(alasan)<=480),
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 dibuat_pada timestamptz NOT NULL DEFAULT clock_timestamp(),PRIMARY KEY(perusahaan_id,cocok_id,versi),
 CHECK((versi=1 AND aksi='cocok')OR(versi=2 AND aksi='batal'AND length(btrim(alasan))>0)),
 FOREIGN KEY(perusahaan_id,cocok_id)REFERENCES lajur.kas_bank_cocok(perusahaan_id,id));
CREATE TABLE lajur.kas_bank_alokasi(
 perusahaan_id uuid NOT NULL,akun text NOT NULL,cocok_id uuid NOT NULL,baris_bank_id uuid NOT NULL,
 jurnal_id uuid NOT NULL,urutan integer NOT NULL CHECK(urutan>0),jumlah_minor bigint NOT NULL CHECK(jumlah_minor BETWEEN 1 AND 100000000000000),
 PRIMARY KEY(perusahaan_id,cocok_id,baris_bank_id,jurnal_id,urutan),
 FOREIGN KEY(perusahaan_id,akun,cocok_id)REFERENCES lajur.kas_bank_cocok(perusahaan_id,akun,id),
 FOREIGN KEY(perusahaan_id,akun,baris_bank_id)REFERENCES lajur.kas_bank_baris_bank(perusahaan_id,akun,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 FOREIGN KEY(jurnal_id,urutan)REFERENCES lajur.baris_jurnal(jurnal_id,urutan));
CREATE INDEX kas_bank_alokasi_bank ON lajur.kas_bank_alokasi(perusahaan_id,baris_bank_id);
CREATE INDEX kas_bank_alokasi_jurnal ON lajur.kas_bank_alokasi(perusahaan_id,jurnal_id,urutan);
CREATE TABLE lajur.kas_bank_permintaan(
 perusahaan_id uuid NOT NULL,kunci uuid NOT NULL,akun text NOT NULL,aksi text NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 sha256 text NOT NULL CHECK(sha256~'^[0-9a-f]{64}$'),hasil jsonb NOT NULL,
 dibuat_pada timestamptz NOT NULL DEFAULT clock_timestamp(),PRIMARY KEY(perusahaan_id,kunci),
 FOREIGN KEY(perusahaan_id,akun)REFERENCES lajur.rekening(perusahaan_id,kode));
CREATE TABLE lajur.kas_bank_bukti_peristiwa(
 perusahaan_id uuid NOT NULL,akun text NOT NULL,asal_id uuid NOT NULL,pengganti_id uuid,
 aksi text NOT NULL CHECK(aksi IN('batal','koreksi')),alasan text NOT NULL CHECK(length(btrim(alasan))BETWEEN 1 AND 480 AND alasan!~'[[:cntrl:]]'),
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,dibuat_pada timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,asal_id),UNIQUE(perusahaan_id,pengganti_id),CHECK((aksi='koreksi')=(pengganti_id IS NOT NULL)),CHECK(asal_id IS DISTINCT FROM pengganti_id),
 FOREIGN KEY(perusahaan_id,akun,asal_id)REFERENCES lajur.kas_bank_baris_bank(perusahaan_id,akun,id),
 FOREIGN KEY(perusahaan_id,akun,pengganti_id)REFERENCES lajur.kas_bank_baris_bank(perusahaan_id,akun,id));
DO $$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['kas_bank_nomor','kas_bank_bukti_peristiwa','kas_bank_revisi','kas_bank_baris_bank','kas_bank_cocok','kas_bank_peristiwa','kas_bank_alokasi','kas_bank_permintaan']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
  IF n NOT IN('kas_bank_permintaan','kas_bank_nomor')THEN
   EXECUTE format('GRANT SELECT ON lajur.%I TO lajur_pilot_a,lajur_pilot_b',n);
  END IF;
  IF n NOT IN('kas_bank_revisi','kas_bank_nomor')THEN
   EXECUTE format('CREATE TRIGGER immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  END IF;
 END LOOP;
END $$;

-- Minimal conservative subtree policy reviewed independently. No backfill.
CREATE FUNCTION lajur.kas_bank_jaga_induk7()RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE used boolean;BEGIN
 PERFORM pg_advisory_xact_lock(714602983771::bigint);
 IF NEW.induk_kode IS NOT NULL AND(TG_OP='INSERT'OR NEW.induk_kode IS DISTINCT FROM OLD.induk_kode OR(NEW.aktif AND NOT OLD.aktif))
 AND EXISTS(SELECT FROM lajur.kas_bank_baris_bank b WHERE(b.perusahaan_id,b.akun)=(NEW.perusahaan_id,NEW.induk_kode))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun yang memiliki bukti bank tidak dapat dijadikan induk';END IF;
 IF TG_OP='UPDATE'AND(NEW.induk_kode IS DISTINCT FROM OLD.induk_kode OR NEW.kategori IS DISTINCT FROM OLD.kategori OR NEW.saldo_normal IS DISTINCT FROM OLD.saldo_normal)THEN
  WITH RECURSIVE sub(kode)AS(
   SELECT OLD.kode UNION SELECT r.kode FROM lajur.rekening r JOIN sub s ON r.induk_kode=s.kode WHERE r.perusahaan_id=OLD.perusahaan_id
  )SELECT EXISTS(SELECT FROM lajur.baris_jurnal b WHERE b.perusahaan_id=OLD.perusahaan_id AND b.akun IN(SELECT kode FROM sub))
    OR EXISTS(SELECT FROM lajur.kas_bank_baris_bank b WHERE b.perusahaan_id=OLD.perusahaan_id AND b.akun IN(SELECT kode FROM sub))INTO used;
  IF used THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Induk/kategori/normal akun atau kelompok yang memiliki jurnal/bukti bank tidak dapat dipindah';END IF;
 END IF;RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION lajur.kas_bank_jaga_induk7()FROM PUBLIC;
CREATE TRIGGER kas_bank_jaga_induk7 BEFORE INSERT OR UPDATE ON lajur.rekening FOR EACH ROW EXECUTE FUNCTION lajur.kas_bank_jaga_induk7();

CREATE FUNCTION lajur._kas_bank_periode7(p_tenant uuid,p_tanggal date)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF(SELECT count(*)=1 AND bool_and(terbuka)FROM lajur.periode WHERE perusahaan_id=p_tenant AND p_tanggal BETWEEN awal AND akhir)IS DISTINCT FROM true THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal bukti/jurnal berada di periode terkunci atau tidak tersedia';END IF;
END $$;
CREATE FUNCTION lajur._kas_bank_mulai7(p_key uuid,p_akun text,p_aksi text,p_data jsonb,p_revisi integer)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;o oid;receipt lajur.kas_bank_permintaan%ROWTYPE;v integer;eligible boolean;BEGIN
 IF p_key IS NULL OR p_akun IS NULL OR p_data IS NULL OR p_revisi IS NULL OR p_revisi<0 OR p_revisi>=2147483647 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan/revisi tidak lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();o:=lajur.oid_aktor41();
 IF lajur.asal_aktor41()IS DISTINCT FROM'manusia'OR o IS DISTINCT FROM(SELECT oid FROM pg_roles WHERE rolname=session_user)THEN
 RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Rekonsiliasi memerlukan pengguna manusia aktif';END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('kasbank7/request/'||t::text||'/'||p_key::text,0));
 SELECT * INTO receipt FROM lajur.kas_bank_permintaan WHERE(perusahaan_id,kunci)=(t,p_key);
 IF FOUND THEN
  IF(receipt.akun,receipt.aksi,receipt.pengguna_id,receipt.prinsipal,receipt.prinsipal_oid,receipt.sha256)IS DISTINCT FROM(p_akun,p_aksi,a,session_user::name,o,encode(sha256(convert_to(p_data::text,'UTF8')),'hex'))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci permintaan telah digunakan dengan isi/pengguna berbeda';END IF;
  RETURN receipt.hasil;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed'OR current_setting('transaction_read_only')<>'off'THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan baru memerlukan transaksi READ COMMITTED yang dapat ditulis';END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('kasbank7/account/'||t::text||'/'||p_akun,0));
 WITH RECURSIVE kas(kode)AS(SELECT kode FROM lajur.rekening WHERE perusahaan_id=t AND kode='1100'AND kategori='aset'
 UNION SELECT r.kode FROM lajur.rekening r JOIN kas k ON r.induk_kode=k.kode WHERE r.perusahaan_id=t AND r.kategori='aset')
 SELECT EXISTS(SELECT FROM lajur.rekening r WHERE r.perusahaan_id=t AND r.kode=p_akun AND r.kode<>'1100'AND r.aktif
 AND r.kode IN(SELECT kode FROM kas)AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE c.perusahaan_id=t AND c.induk_kode=r.kode AND c.aktif))INTO eligible;
 IF NOT eligible AND NOT(p_aksi IN('batal','bukti_batal')AND EXISTS(SELECT FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,p_akun)))THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun Kas & Bank aktif milik perusahaan ini';END IF;
 INSERT INTO lajur.kas_bank_revisi(perusahaan_id,akun)VALUES(t,p_akun)ON CONFLICT DO NOTHING;
 SELECT revisi INTO STRICT v FROM lajur.kas_bank_revisi WHERE(perusahaan_id,akun)=(t,p_akun)FOR UPDATE;
 IF v<>p_revisi THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti akun berubah. Muat ulang dan periksa pilihan';END IF;
 RETURN NULL;
END $$;
CREATE FUNCTION lajur._kas_bank_selesai7(p_key uuid,p_akun text,p_aksi text,p_data jsonb,p_hasil jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v integer;result jsonb;BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 UPDATE lajur.kas_bank_revisi SET revisi=revisi+1 WHERE(perusahaan_id,akun)=(t,p_akun)RETURNING revisi INTO STRICT v;
 result:=p_hasil||jsonb_build_object('revisi',v);
 INSERT INTO lajur.kas_bank_permintaan(perusahaan_id,kunci,akun,aksi,pengguna_id,prinsipal,prinsipal_oid,sha256,hasil)
 VALUES(t,p_key,p_akun,p_aksi,a,session_user,lajur.oid_aktor41(),encode(sha256(convert_to(p_data::text,'UTF8')),'hex'),result);
 RETURN result;
END $$;
CREATE FUNCTION lajur._kas_bank_nomor7(t uuid,d date,k text)RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE n bigint;y integer:=extract(year FROM d);BEGIN
 IF t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())OR k NOT IN('BB','RC')OR y NOT BETWEEN 1900 AND 9999 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Konteks nomor bukti tidak sah';END IF;
 INSERT INTO lajur.kas_bank_nomor VALUES(t,y,k,1)ON CONFLICT(perusahaan_id,tahun,jenis)DO UPDATE SET terakhir=lajur.kas_bank_nomor.terakhir+1 RETURNING terakhir INTO n;
 RETURN k||'-'||y::text||'-'||lpad(n::text,greatest(6,length(n::text)),'0');
END $$;
CREATE FUNCTION lajur._kas_bank_tulis_bukti7(p jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;d date;n bigint;v_id uuid:=gen_random_uuid();no text;BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['akun','tanggal','jumlah_minor','referensi','deskripsi','konfirmasi_sumber'])
 OR p-ARRAY['akun','tanggal','jumlah_minor','referensi','deskripsi','konfirmasi_sumber']::text[]<>'{}'
 OR jsonb_typeof(p->'akun')IS DISTINCT FROM'string'OR jsonb_typeof(p->'tanggal')IS DISTINCT FROM'string'
 OR jsonb_typeof(p->'jumlah_minor')IS DISTINCT FROM'number'OR p->>'jumlah_minor'!~'^-?[0-9]{1,15}$'
 OR jsonb_typeof(p->'referensi')IS DISTINCT FROM'string'OR length(btrim(p->>'referensi'))NOT BETWEEN 1 AND 200
 OR jsonb_typeof(p->'deskripsi')IS DISTINCT FROM'string'OR length(p->>'deskripsi')>480 OR p->>'deskripsi'~'[[:cntrl:]]'OR p->>'referensi'~'[[:cntrl:]]'
 OR p->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
 OR p->>'konfirmasi_sumber'IS DISTINCT FROM'rekening_koran_bank'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi bukti rekening koran bank, tanggal, referensi dan nominal IDR yang sah';END IF;
 n:=(p->>'jumlah_minor')::bigint;d:=(p->>'tanggal')::date;
 IF n=0 OR abs(n)>100000000000000 OR d NOT BETWEEN DATE '1900-01-01'AND DATE '9999-12-31'OR to_char(d,'YYYY-MM-DD')<>p->>'tanggal'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal/nominal bukti bank tidak valid';END IF;

 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();PERFORM lajur._kas_bank_periode7(t,d);
 no:=lajur._kas_bank_nomor7(t,d,'BB');
 INSERT INTO lajur.kas_bank_baris_bank VALUES(t,v_id,p->>'akun',d,n,'IDR','bank_statement_manual',btrim(p->>'referensi'),p->>'deskripsi',a,session_user,lajur.oid_aktor41(),clock_timestamp(),no);
 RETURN jsonb_build_object('id',v_id,'nomor',no);
END $$;
CREATE FUNCTION lajur.kas_bank_manual7(p_key uuid,p_revisi integer,p jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE data jsonb;replay jsonb;result jsonb;BEGIN
 data:=jsonb_build_object('data',p,'revisi',p_revisi);replay:=lajur._kas_bank_mulai7(p_key,p->>'akun','manual',data,p_revisi);
 IF replay IS NOT NULL THEN RETURN replay;END IF;
 result:=lajur._kas_bank_tulis_bukti7(p);
 RETURN lajur._kas_bank_selesai7(p_key,p->>'akun','manual',data,result||jsonb_build_object('aksi','manual'));
END $$;
CREATE FUNCTION lajur.kas_bank_bukti_ubah7(p_key uuid,p_revisi integer,p jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;data jsonb;replay jsonb;result jsonb:='{}';old lajur.kas_bank_baris_bank%ROWTYPE;op text;BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['akun','asal_id','alasan','pengganti'])OR p-ARRAY['akun','asal_id','alasan','pengganti']::text[]<>'{}'
 OR jsonb_typeof(p->'akun')IS DISTINCT FROM'string'OR jsonb_typeof(p->'asal_id')IS DISTINCT FROM'string'
 OR jsonb_typeof(p->'alasan')IS DISTINCT FROM'string'OR length(btrim(p->>'alasan'))NOT BETWEEN 1 AND 480 OR p->>'alasan'~'[[:cntrl:]]'
 OR(jsonb_typeof(p->'pengganti')IS DISTINCT FROM'object'AND p->'pengganti'<>'null'::jsonb)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi bukti asal, alasan dan pengganti atau pembatalan yang sah';END IF;
 op:=CASE WHEN p->'pengganti'='null'::jsonb THEN'bukti_batal'ELSE'bukti_koreksi'END;
 data:=jsonb_build_object('data',p,'revisi',p_revisi);replay:=lajur._kas_bank_mulai7(p_key,p->>'akun',op,data,p_revisi);
 IF replay IS NOT NULL THEN RETURN replay;END IF;
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT * INTO old FROM lajur.kas_bank_baris_bank WHERE(perusahaan_id,akun,id)=(t,p->>'akun',(p->>'asal_id')::uuid);
 IF NOT FOUND OR EXISTS(SELECT FROM lajur.kas_bank_bukti_peristiwa WHERE(perusahaan_id,asal_id)=(t,old.id))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti asal tidak tersedia atau sudah dibatalkan/diganti';END IF;
 IF EXISTS(SELECT FROM lajur.kas_bank_alokasi x WHERE(x.perusahaan_id,x.baris_bank_id)=(t,old.id)AND NOT EXISTS(SELECT FROM lajur.kas_bank_peristiwa e WHERE(e.perusahaan_id,e.cocok_id,e.aksi)=(x.perusahaan_id,x.cocok_id,'batal')))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Batalkan pencocokan aktif secara eksplisit sebelum mengoreksi atau membatalkan bukti bank';END IF;
 PERFORM lajur._kas_bank_periode7(t,old.tanggal);
 IF op='bukti_koreksi'THEN
  IF p->'pengganti'->>'akun'IS DISTINCT FROM p->>'akun'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi bukti tetap pada rekening yang sama';END IF;
  result:=lajur._kas_bank_tulis_bukti7(p->'pengganti');
 END IF;
 INSERT INTO lajur.kas_bank_bukti_peristiwa VALUES(t,p->>'akun',old.id,(result->>'id')::uuid,CASE WHEN op='bukti_batal'THEN'batal'ELSE'koreksi'END,btrim(p->>'alasan'),a,session_user,lajur.oid_aktor41(),clock_timestamp());
 RETURN lajur._kas_bank_selesai7(p_key,p->>'akun',op,data,result||jsonb_build_object('asal_id',old.id,'aksi',op));
END $$;
CREATE FUNCTION lajur.kas_bank_cocok7(p_key uuid,p_revisi integer,p jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v_id uuid:=gen_random_uuid();item jsonb;s lajur.kas_bank_baris_bank%ROWTYPE;j record;
 bank uuid;journal uuid;ordinal integer;n bigint;used_bank numeric;used_journal numeric;total numeric:=0;data jsonb;replay jsonb;BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['akun','alokasi','catatan'])OR p-ARRAY['akun','alokasi','catatan']::text[]<>'{}'
 OR jsonb_typeof(p->'akun')IS DISTINCT FROM'string'OR jsonb_typeof(p->'catatan')IS DISTINCT FROM'string'OR length(p->>'catatan')>480 OR p->>'catatan'~'[[:cntrl:]]'
 OR jsonb_typeof(p->'alokasi')IS DISTINCT FROM'array'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilihan pasangan tidak sah';END IF;
 IF jsonb_array_length(p->'alokasi')NOT BETWEEN 1 AND 50 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih 1 sampai 50 alokasi';END IF;
 data:=jsonb_build_object('data',p,'revisi',p_revisi);replay:=lajur._kas_bank_mulai7(p_key,p->>'akun','cocok',data,p_revisi);
 IF replay IS NOT NULL THEN RETURN replay;END IF;
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 INSERT INTO lajur.kas_bank_cocok VALUES(t,v_id,p->>'akun',lajur._kas_bank_nomor7(t,(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date,'RC'),p->>'catatan');
 INSERT INTO lajur.kas_bank_peristiwa VALUES(t,v_id,1,'cocok','',a,session_user,lajur.oid_aktor41(),clock_timestamp());
 FOR item IN SELECT value FROM jsonb_array_elements(p->'alokasi')LOOP
  IF jsonb_typeof(item)IS DISTINCT FROM'object'OR NOT(item?&ARRAY['baris_bank','jurnal','urutan','jumlah_minor'])OR item-ARRAY['baris_bank','jurnal','urutan','jumlah_minor']::text[]<>'{}'
  OR jsonb_typeof(item->'baris_bank')IS DISTINCT FROM'string'OR jsonb_typeof(item->'jurnal')IS DISTINCT FROM'string'
  OR jsonb_typeof(item->'urutan')IS DISTINCT FROM'number'OR item->>'urutan'!~'^[1-9][0-9]{0,2}$'
  OR jsonb_typeof(item->'jumlah_minor')IS DISTINCT FROM'number'OR item->>'jumlah_minor'!~'^[1-9][0-9]{0,14}$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alokasi memerlukan ID bukti/jurnal, urutan dan nominal minor positif';END IF;
  bank:=(item->>'baris_bank')::uuid;journal:=(item->>'jurnal')::uuid;ordinal:=(item->>'urutan')::integer;n:=(item->>'jumlah_minor')::bigint;total:=total+n;
  IF n>100000000000000 OR total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah alokasi melebihi batas';END IF;
  SELECT * INTO s FROM lajur.kas_bank_baris_bank WHERE(perusahaan_id,akun,id)=(t,p->>'akun',bank);
  IF NOT FOUND OR EXISTS(SELECT FROM lajur.kas_bank_bukti_peristiwa WHERE(perusahaan_id,asal_id)=(t,bank))THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bukti bank tidak tersedia, sudah dibatalkan atau diganti';END IF;
  SELECT b.debit-b.kredit AS jumlah,jj.tanggal INTO j FROM lajur.baris_jurnal b JOIN lajur.jurnal jj ON(jj.perusahaan_id,jj.id)=(b.perusahaan_id,b.jurnal_id)
  WHERE(b.perusahaan_id,b.akun,b.jurnal_id,b.urutan)=(t,p->>'akun',journal,ordinal);
  IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Baris jurnal tidak tersedia untuk akun/perusahaan ini';END IF;
  IF sign(s.jumlah_minor)<>sign(j.jumlah)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Arah masuk/keluar pasangan berbeda';END IF;
  PERFORM lajur._kas_bank_periode7(t,s.tanggal);PERFORM lajur._kas_bank_periode7(t,j.tanggal);
  SELECT COALESCE(sum(x.jumlah_minor),0)INTO used_bank FROM lajur.kas_bank_alokasi x WHERE(x.perusahaan_id,x.baris_bank_id)=(t,bank)
  AND NOT EXISTS(SELECT FROM lajur.kas_bank_peristiwa e WHERE(e.perusahaan_id,e.cocok_id,e.aksi)=(x.perusahaan_id,x.cocok_id,'batal'));
  SELECT COALESCE(sum(x.jumlah_minor),0)INTO used_journal FROM lajur.kas_bank_alokasi x WHERE(x.perusahaan_id,x.jurnal_id,x.urutan)=(t,journal,ordinal)
  AND NOT EXISTS(SELECT FROM lajur.kas_bank_peristiwa e WHERE(e.perusahaan_id,e.cocok_id,e.aksi)=(x.perusahaan_id,x.cocok_id,'batal'));
  IF used_bank+n>abs(s.jumlah_minor)OR used_journal+n>abs(j.jumlah)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi melebihi sisa bukti bank atau baris jurnal';END IF;
  INSERT INTO lajur.kas_bank_alokasi VALUES(t,p->>'akun',v_id,bank,journal,ordinal,n);
 END LOOP;
 RETURN lajur._kas_bank_selesai7(p_key,p->>'akun','cocok',data,jsonb_build_object('id',v_id,'nomor',(SELECT nomor FROM lajur.kas_bank_cocok WHERE(perusahaan_id,id)=(t,v_id)),'aksi','cocok','jumlah_minor',total));
END $$;
CREATE FUNCTION lajur.kas_bank_batal7(p_key uuid,p_revisi integer,p jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v_id uuid;hari date;data jsonb;replay jsonb;BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['akun','cocok_id','alasan'])OR p-ARRAY['akun','cocok_id','alasan']::text[]<>'{}'
 OR jsonb_typeof(p->'akun')IS DISTINCT FROM'string'OR jsonb_typeof(p->'cocok_id')IS DISTINCT FROM'string'
 OR jsonb_typeof(p->'alasan')IS DISTINCT FROM'string'OR length(btrim(p->>'alasan'))NOT BETWEEN 1 AND 480 OR p->>'alasan'~'[[:cntrl:]]'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi identitas pencocokan dan alasan pembatalan';END IF;
 v_id:=(p->>'cocok_id')::uuid;data:=jsonb_build_object('data',p,'revisi',p_revisi);replay:=lajur._kas_bank_mulai7(p_key,p->>'akun','batal',data,p_revisi);
 IF replay IS NOT NULL THEN RETURN replay;END IF;
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF NOT EXISTS(SELECT FROM lajur.kas_bank_cocok WHERE(perusahaan_id,akun,kas_bank_cocok.id)=(t,p->>'akun',v_id))
 OR EXISTS(SELECT FROM lajur.kas_bank_peristiwa WHERE(perusahaan_id,cocok_id,aksi)=(t,v_id,'batal'))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pencocokan tidak tersedia atau sudah dibatalkan';END IF;
 FOR hari IN SELECT s.tanggal FROM lajur.kas_bank_alokasi x JOIN lajur.kas_bank_baris_bank s ON(s.perusahaan_id,s.id)=(x.perusahaan_id,x.baris_bank_id)WHERE(x.perusahaan_id,x.cocok_id)=(t,v_id)
 UNION SELECT j.tanggal FROM lajur.kas_bank_alokasi x JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(x.perusahaan_id,x.jurnal_id)WHERE(x.perusahaan_id,x.cocok_id)=(t,v_id)LOOP
  PERFORM lajur._kas_bank_periode7(t,hari);
 END LOOP;
 INSERT INTO lajur.kas_bank_peristiwa VALUES(t,v_id,2,'batal',btrim(p->>'alasan'),a,session_user,lajur.oid_aktor41(),clock_timestamp());
 RETURN lajur._kas_bank_selesai7(p_key,p->>'akun','batal',data,jsonb_build_object('id',v_id,'aksi','batal'));
END $$;
REVOKE ALL ON FUNCTION lajur._kas_bank_periode7(uuid,date),lajur._kas_bank_mulai7(uuid,text,text,jsonb,integer),lajur._kas_bank_selesai7(uuid,text,text,jsonb,jsonb),
 lajur.kas_bank_manual7(uuid,integer,jsonb),lajur.kas_bank_cocok7(uuid,integer,jsonb),lajur.kas_bank_batal7(uuid,integer,jsonb)FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.kas_bank_manual7(uuid,integer,jsonb),lajur.kas_bank_cocok7(uuid,integer,jsonb),lajur.kas_bank_batal7(uuid,integer,jsonb)TO lajur_pilot_a,lajur_pilot_b;

REVOKE ALL ON FUNCTION lajur._kas_bank_nomor7(uuid,date,text),lajur._kas_bank_tulis_bukti7(jsonb),lajur.kas_bank_bukti_ubah7(uuid,integer,jsonb)FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.kas_bank_bukti_ubah7(uuid,integer,jsonb)TO lajur_pilot_a,lajur_pilot_b;

-- Metadata RPC proves exact57 predecessors +own row, without widening registry SELECT.
CREATE FUNCTION lajur.registri_rekonsiliasi_bank61()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0061_rekonsiliasi_bank_manual'
 AND(SELECT count(*)FROM lajur.migrasi_modul)=58
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES ('0004_kontak','615b95504c9a629af69b2881ea84756686838a58037bc33745c37c6dd7d872d4'),('0005_produk','b8b2dec1afcf7e064dfd929aef3dbde0956c1a4c641ddb2826ba1e7d61092448'),('0006_pajak','42f9ad176542865b3cd1f3afc2adb9a8c8e79ced7d6bb1a268528aba5395a4b4'),('0007_biaya_terutang','501d9168382eddd31ba1c37ab73b3417c733252d7f6a848095baa4d4686452ed'),('0008_draf_dokumen_biaya','9c28d05181536fd05f88702153e6397705211367a144bf30d3494ff79dc6fd65'),('0009_posting_dokumen_biaya','5a477fbc72bbac3e5a1822e49720b926c6c60fdb410828445bdd96601fa983fb'),('0010_pelunasan_item_biaya','e2b901d31bd51f8d98855b1fb71ec2f353301c4f580d13e77eeace95c98228b5'),('0011_koreksi_pembayaran_item','74367f96d224104867abbfdd36f1036424db0be14492a179e569a923b9865aaa'),('0012_faktur_jasa','b240860c1ce5016142cff62d05fd7cad15468d26a41f293b4c03cbe4774e5f59'),('0013_ppn_faktur_jasa','e6518ce7d97cddfe91987eee3cd6604db3309cd7589704034350e4d54702c74f'),('0014_koreksi_dokumen_biaya','14626396dc5c847e8a52e8c5e0ef9eeb804220ca629802ef83446ed41070e797'),('0015_koreksi_biaya_campuran','83e39e9c7c9dca37942429215740dcde98d9c04d38a05f46a5ba54fae741885e'),('0016_koreksi_biaya_parsial','627f9d3f1f08b1166cc142de689b832a63acbe4fd757208585af0bff475791c8'),('0017_koreksi_biaya_langsung','b698ff14e7d3aed183894637ee6e40d3b5d69efd3c53c3c1ef358711189da319'),('0018_hapus_biaya','0ea44d0a67ac99ac16095aad9a13e7ce0749dc2564ab9042b33e77fa3ce3e69f'),('0019_koreksi_penerimaan_jasa','eb04f2c85a21970f38e31c1c88feda3efd14082e8ffbf5c72c293708b31f6b40'),('0020_koreksi_faktur_jasa','5b05ba89c8d4e07073c625ee2dab0989748e42087e647399fe3a7d5af4b9f4cb'),('0021_hapus_faktur_jasa','f6e968123c09e6b4fc119a5041c0c1e746c90f64c50d8ef929c9ae4885f22229'),('0022_gudang_profil_persediaan','6c178d6499bc50892b8af60d29aefa910b419109206fcf024f1aab86734686e1'),('0023_saldo_awal_stok','5354fc67feb81ef76d58fb59a7581944d15cf307e21c39bb6ddbefb3fa6e31e6'),('0024_transfer_stok','ac77a90563e7596f267d6edefb185a24b9fa5a737b0da2499f8d4da4885a9ad7'),('0025_transfer_sebagian','c8277d922fb9a6e5bb27253e8c5282fbae516ffd16333aeb7194129b78e6b5fd'),('0026_pembelian_barang','9514af351354e8976effd9a8e2acc8960605ed81f4f8c07a62b6fd39f7bd6ed9'),('0027_pembayaran_pembelian','7532e091a8d9d538182e9a7dec02134aa461b39b62885a465d10bc8403cc2988'),('0028_produk_manufaktur','d0a480e95c81e7d1ee626c985dcfdff5f231b4f0344ff891b0e105a9ae978b29'),('0029_konversi_produk','7c6315cc52932230a8108d9493815c2814be37104cb7bae31bf84fb3474f0abb'),('0030_konversi_hasil_samping','d4af212b038bcd945fb0d585c8bf6b6e6631ecd88be0b24670df3cf66dd24751'),('0031_faktur_barang','ea565b209c12e652eb56c111bd6dd596c24d10acc1d26580d71f2ef1e01fdb08'),('0032_indeks_buku_besar','5ac80c472aa45c2f45f82c892e464bf174401a1893efac629216f56a030be9da'),('0033_koreksi_konversi','622d659b732a6e038ef306c7f593a989034defc5153a5d029bdb6cb1df13484e'),('0034_formula_opsional','6b145f166530ec1fb8b9877d5ef2d17afd7fc38edbe4f5974e5f4f635f5c9f76'),('0035_jurnal_manual','710f251e1fccace5c86eb57ec94f16fb2d32ba7ec8f5b241e0a48daf668b386c'),('0036_jurnal_berulang','c61e2f590da8e3887770a3d71cccf36ca855a89356840f41be21c87b3e5a2bc1'),('0037_nomor_jurnal','dda5ef5faee46859273f2087de08f9586a282149c09be9ed59f55f38b6d3e648'),('0038_biaya_dimuka','8aaa0e5b6f2724f175bb134cc37732f7cbbdd8a79fb9373fdbb6d927991a3593'),('0039_koreksi_biaya_dimuka','92ff72d000f73de60dfa0a592943c6daf217222ad62727b1c06552b4e643965f'),('0040_penanggung_biaya_dimuka','937934d4a6e8df49960cd79b5346e1d3c94d46d5df54ce8e616a52cd65ba7406'),('0041_otomasi_perusahaan','640a701b541a590b2a621027879dec1648b6515c28e4cdaffad56ef233ee7a91'),('0042_berulang_perusahaan','fbfb04cdfc055da3702ecb5172d1fd16a0ce7f18dceeaa5513ccd251924e5b08'),('0043_penawaran','f811ca26743cc793922675a5f8c9dd0ca3ddaa4f1a1d6c6c28a8fb88a08157a0'),('0044_pemesanan','985bd23bed1010a6c264f6312ee111d464a4c982dd0b0d9ae96db9226e1fd70f'),('0045_dp_pemesanan','ea7d72053c3628f9bbac3efa5f6005543747c7c2aab3cc6b65a0422213e8a7da'),('0046_pengiriman','153dd4c07dbb75e576adab07df1e797c527170b8e41cafea9bfdd30162ed74d7'),('0047_penjualan_fondasi','7d03dc005715b0ced60d312ae65c332262db173ff907d864667e85b5c25a0b64'),('0048_tagihan_barang','f1b05082c32dfa52b72a48a5b9529ec2839b1e5ba97e1c9e80a9049217198e48'),('0049_penyelesaian_penjualan','c9dc7eca03a8b6fdb09ab58d75c2e6e260280647d68dcf42eda2b3f466f5754a'),('0050_koreksi_retur_penjualan','679275e2861510fccb99455195c13803a5c8d96a195bc15f86d09b91a9e363e5'),('0051_penjualan_kontrak','f223ff17963a3d807e3cd4bb785de04f0ebf3e8985e34c493409b50ab544be9c'),('0052_penjualan_proof','ba0bc8630d5341a211b01de26253c4831b7e4697c1e45ce9dfdee26ef2da287e'),('0053_penjualan_baca','6e2485334adde95908174dcd0f5f1fceffd1dca4f19137ee87b6837f55b43a8b'),('0054_pengiriman_pajak','f7e9cb975e350b398794038f8c859d3f06a069184b4039b153ab8d9b346394e7'),('0055_penjualan_keuangan_proof','71dd82b70f8537f3abcf7811d00e5605f26ddbdd726a13e0b17aa957484fe8d6'),('0056_penjualan_entrypoint','2c9fcf03e6772fd5eacbc789a7a12889af7931f3e245d84ad0b3435f10edc179'),('0057_biaya_lunas','99262d201def69e4ea532a8e239f344685720f5736520cc9ebe8b5dd31856916'),('0058_biaya_berulang','f278695defeda4bc1709715d104321b901d3baad37381e7090dd340f0ca927fc'),('0059_biaya_berulang_ppn','b79f82daf246f90f5a7c981d2947f3632b0c323781da0861f57e8526a487d9af'),('0060_ppn_pembelian','1420b1c54064729cd54fc8878f8e57020ecf833d87664816db60f84704a3e1fb')),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0061_rekonsiliasi_bank_manual')
 SELECT FROM expected e FULL JOIN observed o USING(versi)WHERE e.sha256 IS DISTINCT FROM o.sha256)
$$;
REVOKE ALL ON FUNCTION lajur.registri_rekonsiliasi_bank61()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_rekonsiliasi_bank61()TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
