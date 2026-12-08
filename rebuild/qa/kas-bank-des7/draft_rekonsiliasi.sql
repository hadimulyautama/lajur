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
