-- Company-owned recurring expenses. SOURCE ONLY; caller installs atomically.
-- Ordinary writer bodies and role/ACL contracts are unchanged except four
-- exact, pinned shared namespace/late-lock guards amended below.
DO $$ BEGIN
 IF current_user<>'lajur_pilot_owner'
 OR to_regprocedure('lajur.tanggal_jurnal_berulang36(date,integer,date,integer)') IS NULL
 OR to_regprocedure('lajur.asal_aktor41()') IS NULL
 OR to_regprocedure('lajur.simpan_draf_dokumen_biaya(uuid,integer,uuid,text,date,text,jsonb)') IS NULL
 OR to_regprocedure('lajur.posting_multibaris_biaya(uuid,integer,uuid)') IS NULL
 THEN RAISE EXCEPTION 'Fondasi Biaya Berulang belum lengkap';END IF;
END $$;

CREATE TABLE lajur.nomor_biaya_berulang58(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),tahun smallint NOT NULL CHECK(tahun BETWEEN 1900 AND 9999),
 terakhir bigint NOT NULL CHECK(terakhir>0),PRIMARY KEY(perusahaan_id,tahun)
);
CREATE TABLE lajur.jadwal_biaya_berulang58(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,akar_id uuid NOT NULL,
 versi integer NOT NULL CHECK(versi BETWEEN 1 AND 2147483647),basis_revisi integer NOT NULL,asal_id uuid,
 aksi text NOT NULL CHECK(aksi IN('buat','ubah','jeda','aktifkan','hapus')),aktif boolean NOT NULL,
 nomor text NOT NULL CHECK(nomor~'^BB-[0-9]{4}-[1-9][0-9]*$'),mulai date NOT NULL CHECK(mulai BETWEEN DATE'1900-01-01'AND DATE'9999-12-31'),
 interval_bulan smallint NOT NULL CHECK(interval_bulan BETWEEN 1 AND 120),selesai date CHECK(selesai BETWEEN mulai AND DATE'9999-12-31'),
 referensi text NOT NULL CHECK(length(referensi)<=160 AND referensi!~'[[:cntrl:]]'),
 item jsonb NOT NULL CHECK(jsonb_typeof(item)='array'AND jsonb_array_length(item) BETWEEN 1 AND 40),
 permintaan_id uuid NOT NULL,payload jsonb NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,akar_id,versi),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.jadwal_biaya_berulang58(perusahaan_id,id) DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,asal_id) REFERENCES lajur.jadwal_biaya_berulang58(perusahaan_id,id),
 CHECK((aksi='buat'AND id=akar_id AND versi=1 AND basis_revisi=0 AND asal_id IS NULL AND aktif)
 OR(aksi<>'buat'AND id<>akar_id AND versi=basis_revisi+1 AND basis_revisi>0 AND asal_id IS NOT NULL)),
 CHECK(aksi NOT IN('jeda','hapus')OR NOT aktif),CHECK(aksi<>'aktifkan'OR aktif)
);
CREATE UNIQUE INDEX jadwal_biaya_berulang58_nomor ON lajur.jadwal_biaya_berulang58(perusahaan_id,nomor)WHERE aksi='buat';
CREATE INDEX jadwal_biaya_berulang58_daftar ON lajur.jadwal_biaya_berulang58(perusahaan_id,mulai DESC,akar_id,versi DESC);
CREATE TABLE lajur.pelaksanaan_biaya_berulang58(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,akar_id uuid NOT NULL,versi_id uuid NOT NULL,
 ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 100000),tanggal date NOT NULL,
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('berhasil','gagal')),alasan text NOT NULL CHECK(alasan IN('','periode','akun','penerima','data','identitas')),
 dokumen_id uuid,jurnal_id uuid,snapshot jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.jadwal_biaya_berulang58(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,versi_id) REFERENCES lajur.jadwal_biaya_berulang58(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,dokumen_id) REFERENCES lajur.posting_dokumen_biaya(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK((jenis='berhasil'AND alasan=''AND dokumen_id IS NOT NULL AND jurnal_id IS NOT NULL)
 OR(jenis='gagal'AND alasan<>''AND dokumen_id IS NULL AND jurnal_id IS NULL))
);
CREATE UNIQUE INDEX pelaksanaan_biaya_berulang58_ordinal ON lajur.pelaksanaan_biaya_berulang58(perusahaan_id,akar_id,ordinal)WHERE jenis='berhasil';
CREATE UNIQUE INDEX pelaksanaan_biaya_berulang58_dokumen ON lajur.pelaksanaan_biaya_berulang58(perusahaan_id,dokumen_id)WHERE jenis='berhasil';
CREATE UNIQUE INDEX pelaksanaan_biaya_berulang58_jurnal ON lajur.pelaksanaan_biaya_berulang58(perusahaan_id,jurnal_id)WHERE jenis='berhasil';
CREATE INDEX pelaksanaan_biaya_berulang58_attempt ON lajur.pelaksanaan_biaya_berulang58(perusahaan_id,akar_id,waktu DESC);
CREATE INDEX pelaksanaan_biaya_berulang58_backoff ON lajur.pelaksanaan_biaya_berulang58(perusahaan_id,akar_id,versi_id,ordinal,waktu DESC)WHERE jenis='gagal';
CREATE TABLE lajur.asal_biaya_berulang58(
 perusahaan_id uuid NOT NULL,dokumen_akar_id uuid NOT NULL,pelaksanaan_id uuid NOT NULL,jadwal_akar_id uuid NOT NULL,versi_id uuid NOT NULL,ordinal integer NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_akar_id),UNIQUE(perusahaan_id,pelaksanaan_id),UNIQUE(perusahaan_id,jadwal_akar_id,ordinal),
 FOREIGN KEY(perusahaan_id,dokumen_akar_id) REFERENCES lajur.draf_dokumen_biaya(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pelaksanaan_id) REFERENCES lajur.pelaksanaan_biaya_berulang58(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,jadwal_akar_id) REFERENCES lajur.jadwal_biaya_berulang58(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,versi_id) REFERENCES lajur.jadwal_biaya_berulang58(perusahaan_id,id)
);
CREATE TABLE lajur.kesehatan_biaya_berulang58(
 perusahaan_id uuid PRIMARY KEY REFERENCES lajur.perusahaan(id),
 status text NOT NULL CHECK(status IN('siap','gangguan')),alasan text NOT NULL CHECK(alasan IN('','transport','konfigurasi','metadata')),
 diperiksa_pada timestamptz NOT NULL,CHECK((status='siap')=(alasan=''))
);
DO $scope58$ DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['nomor_biaya_berulang58','jadwal_biaya_berulang58','pelaksanaan_biaya_berulang58','asal_biaya_berulang58','kesehatan_biaya_berulang58']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor',n);
  IF n<>'nomor_biaya_berulang58' THEN EXECUTE format('GRANT SELECT ON lajur.%I TO lajur_pilot_a,lajur_pilot_b',n);END IF;
 END LOOP;
 FOREACH n IN ARRAY ARRAY['jadwal_biaya_berulang58','pelaksanaan_biaya_berulang58','asal_biaya_berulang58']LOOP
  EXECUTE format('CREATE TRIGGER bukti_tetap58 BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
 END LOOP;
END $scope58$;
-- Identity can only update rebuildable operational status through its narrow function.
CREATE POLICY kesehatan_identity58 ON lajur.kesehatan_biaya_berulang58 TO lajur_pilot_owner
 USING(session_user='lajur_pilot_identity'AND EXISTS(SELECT FROM lajur.eksekutor_perusahaan41 e WHERE e.perusahaan_id=kesehatan_biaya_berulang58.perusahaan_id))
 WITH CHECK(session_user='lajur_pilot_identity'AND EXISTS(SELECT FROM lajur.eksekutor_perusahaan41 e WHERE e.perusahaan_id=kesehatan_biaya_berulang58.perusahaan_id));

CREATE FUNCTION lajur._konteks_biaya_berulang58(p_asal text)RETURNS TABLE(perusahaan_id uuid,pengguna_id uuid,prinsipal_oid oid)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 IF p_asal IS NULL OR p_asal NOT IN('manusia','sistem')OR lajur.asal_aktor41()IS DISTINCT FROM p_asal THEN
 RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Pelaksana Biaya Berulang tidak sesuai';END IF;
 SELECT k.perusahaan_id,k.pengguna_id,r.oid INTO perusahaan_id,pengguna_id,prinsipal_oid
 FROM lajur.konteks()k JOIN pg_roles r ON r.rolname=session_user AND r.oid=lajur.oid_aktor41()
 WHERE r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT r.rolcreatedb AND NOT r.rolcreaterole;
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Principal Biaya Berulang tidak lagi sah';END IF;
 RETURN NEXT;
END $$;

-- Bare nonce locking precedes OWN receipt lookup. It deliberately performs no
-- namespace validation: an exact known replay must not reject its own parent.
CREATE FUNCTION lajur._kunci_nonce_biaya58(t uuid,p_keys uuid[])RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE h integer;tenant uuid;BEGIN
 SELECT k.perusahaan_id INTO STRICT tenant FROM lajur.konteks()k;
 IF t IS DISTINCT FROM tenant OR p_keys IS NULL OR array_ndims(p_keys)IS DISTINCT FROM 1
 OR cardinality(p_keys)NOT BETWEEN 1 AND 3 OR array_position(p_keys,NULL)IS NOT NULL
 OR cardinality(p_keys)<>(SELECT count(DISTINCT x)FROM unnest(p_keys)x)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci Biaya Berulang tidak lengkap';END IF;
 FOR h IN SELECT DISTINCT hashtext(t::text||'/'||x::text)n FROM unnest(p_keys)x ORDER BY n LOOP
  IF EXISTS(SELECT FROM pg_locks l WHERE l.pid=pg_backend_pid()AND l.locktype='advisory'AND l.granted
   AND((l.objsubid=2 AND l.classid IN(7146072,7146081,7146092,7146093,7146095,7146101))
    OR(l.objsubid=1 AND l.mode='ExclusiveLock')))
  AND NOT EXISTS(SELECT FROM pg_locks l WHERE l.pid=pg_backend_pid()AND l.locktype='advisory'AND l.granted
   AND l.objsubid=2 AND l.classid=7146071 AND l.objid=((h::bigint+4294967296)%4294967296)::oid AND l.mode='ExclusiveLock')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci seluruh permintaan harus diambil sebelum dokumen';END IF;
 END LOOP;
 FOR h IN SELECT DISTINCT hashtext(t::text||'/'||x::text)n FROM unnest(p_keys)x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146071,h);
 END LOOP;
END $$;
CREATE FUNCTION lajur._awal_biaya_berulang58()RETURNS void
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$BEGIN
 IF current_setting('transaction_isolation')<>'read committed'OR current_setting('transaction_read_only')<>'off'
 OR pg_current_xact_id_if_assigned()IS NOT NULL
 OR EXISTS(SELECT FROM pg_locks l WHERE l.pid=pg_backend_pid()AND l.locktype='advisory'AND l.granted
  AND((l.objsubid=2 AND l.classid IN(7146072,7146081,7146092,7146093,7146095,7146101))
   OR(l.objsubid=1 AND l.mode='ExclusiveLock')))THEN
 RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Tindakan Biaya Berulang baru memerlukan transaksi baru';END IF;
END $$;
CREATE FUNCTION lajur._parent_biaya_berulang58(t uuid,p_keys uuid[])RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT FROM lajur.jadwal_biaya_berulang58 j WHERE j.perusahaan_id=t AND j.permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.pelaksanaan_biaya_berulang58 e WHERE e.perusahaan_id=t AND e.permintaan_id=ANY(p_keys))
$$;

CREATE FUNCTION lajur.tanggal_biaya_berulang58(p_mulai date,p_bulan integer,p_selesai date,p_ordinal integer)RETURNS date
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$DECLARE bulan_ke bigint;BEGIN
 IF p_mulai IS NULL OR p_mulai NOT BETWEEN DATE'1900-01-01'AND DATE'9999-12-31'
 OR p_bulan IS NULL OR p_bulan NOT BETWEEN 1 AND 120 OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 100000
 OR(p_selesai IS NOT NULL AND(p_selesai<p_mulai OR p_selesai>DATE'9999-12-31'))THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kalender Biaya Berulang tidak valid';END IF;
 bulan_ke:=1+(p_ordinal::bigint-1)*p_bulan;
 IF bulan_ke>100000 THEN RETURN NULL;END IF;
 RETURN lajur.tanggal_jurnal_berulang36(p_mulai,1,p_selesai,bulan_ke::integer);
END $$;
CREATE FUNCTION lajur.identitas_biaya_berulang58(t uuid,p_akar uuid,p_ordinal integer,p_label text)RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur/biaya-berulang58/'||t::text||'/'||p_akar::text||'/'||p_ordinal::text||'/'||p_label)::uuid
$$;
CREATE FUNCTION lajur.normalisasi_biaya_berulang58(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE mulai date;selesai date;bulan integer;rows jsonb:='[]';i jsonb;v text;jumlah numeric;total numeric:=0;pid uuid;tags jsonb;tempo integer;
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR octet_length(p::text)>131072
 OR NOT(p?&ARRAY['mulai','interval_bulan','selesai','tanpa_akhir','referensi','terapkan_tertunda','item'])
 OR p-ARRAY['mulai','interval_bulan','selesai','tanpa_akhir','referensi','terapkan_tertunda','item']::text[]<>'{}'
 OR jsonb_typeof(p->'mulai')IS DISTINCT FROM'string'OR(p->>'mulai')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
 OR jsonb_typeof(p->'interval_bulan')IS DISTINCT FROM'number'OR(p->>'interval_bulan')!~'^[0-9]{1,3}$'
 OR jsonb_typeof(p->'tanpa_akhir')IS DISTINCT FROM'boolean'OR jsonb_typeof(p->'terapkan_tertunda')IS DISTINCT FROM'boolean'
 OR jsonb_typeof(p->'referensi')IS DISTINCT FROM'string'
 OR jsonb_typeof(p->'selesai')NOT IN('string','null')
 OR jsonb_typeof(p->'item')IS DISTINCT FROM'array' THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian jadwal Biaya Berulang tidak lengkap';END IF;
 mulai:=(p->>'mulai')::date;bulan:=(p->>'interval_bulan')::integer;
 IF jsonb_typeof(p->'selesai')='string'THEN
  IF(p->>'selesai')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal selesai tidak valid';END IF;
  selesai:=(p->>'selesai')::date;
 END IF;
 IF(p->>'tanpa_akhir')::boolean IS DISTINCT FROM(selesai IS NULL)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih tanggal selesai atau tanpa akhir secara jelas';END IF;
 PERFORM lajur.tanggal_biaya_berulang58(mulai,bulan,selesai,1);
 IF length(btrim(p->>'referensi'))>160 OR(p->>'referensi')~'[[:cntrl:]]'OR jsonb_array_length(p->'item')NOT BETWEEN 1 AND 40 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Referensi atau jumlah item Biaya Berulang tidak valid';END IF;
 FOR i IN SELECT value FROM jsonb_array_elements(p->'item')LOOP
  IF jsonb_typeof(i)IS DISTINCT FROM'object'OR NOT(i?&ARRAY['penerima','uraian','akun_beban','jumlah','tag','tempo_hari','mode_bayar','mode_pajak'])
  OR i-ARRAY['penerima','uraian','akun_beban','jumlah','tag','tempo_hari','mode_bayar','mode_pajak']::text[]<>'{}'
  OR EXISTS(SELECT FROM jsonb_each(i)e WHERE e.key NOT IN('tag','tempo_hari')AND jsonb_typeof(e.value)<>'string')
  OR jsonb_typeof(i->'tag')IS DISTINCT FROM'array'OR jsonb_typeof(i->'tempo_hari')IS DISTINCT FROM'number'
  OR(i->>'tempo_hari')!~'^[0-9]{1,10}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Item template Biaya Berulang tidak valid';END IF;
  IF i->>'mode_bayar'IS DISTINCT FROM'terutang'OR i->>'mode_pajak'IS DISTINCT FROM'tanpa_pajak'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Biaya Berulang tahap ini hanya Bayar Nanti tanpa PPN';END IF;
  IF(i->>'tempo_hari')::numeric>2147483647 OR coalesce(i->>'jumlah','')!~'^[0-9]{1,13}([.][0-9]{1,2})?$'
  OR length(btrim(i->>'uraian'))NOT BETWEEN 1 AND 420 OR(i->>'uraian')~'[[:cntrl:]]'
  OR length(i->>'akun_beban')NOT BETWEEN 1 AND 200 OR(i->>'akun_beban')~'[[:cntrl:]]'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nominal, tempo, uraian atau akun template tidak valid';END IF;
  pid:=(i->>'penerima')::uuid;tempo:=(i->>'tempo_hari')::integer;jumlah:=(i->>'jumlah')::numeric;total:=total+jumlah*100;
  IF jumlah*100 NOT BETWEEN 1 AND 100000000000000 OR total>100000000000000 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nominal Biaya Berulang melampaui batas dokumen';END IF;
  tags:=i->'tag';
  IF jsonb_array_length(tags)>8 OR EXISTS(SELECT FROM jsonb_array_elements(tags)x WHERE jsonb_typeof(x)<>'string'OR length(x#>>'{}')NOT BETWEEN 1 AND 40 OR(x#>>'{}')~'[[:cntrl:]]')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tag item Biaya Berulang tidak valid';END IF;
  rows:=rows||jsonb_build_array(jsonb_build_object('penerima',pid,'uraian',btrim(i->>'uraian'),'akun_beban',i->>'akun_beban',
    'jumlah',trim_scale(jumlah)::text,'tag',tags,'tempo_hari',tempo,'mode_bayar','terutang','mode_pajak','tanpa_pajak'));
 END LOOP;
 RETURN jsonb_build_object('mulai',to_char(mulai,'YYYY-MM-DD'),'interval_bulan',bulan,'selesai',CASE WHEN selesai IS NULL THEN NULL ELSE to_char(selesai,'YYYY-MM-DD')END,
  'tanpa_akhir',selesai IS NULL,'referensi',btrim(p->>'referensi'),'terapkan_tertunda',(p->>'terapkan_tertunda')::boolean,'item',rows);
END $$;
CREATE FUNCTION lajur._isian_biaya_berulang58(p_item jsonb,p_tanggal date)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$DECLARE i jsonb;rows jsonb:='[]';due date;BEGIN
 FOR i IN SELECT value FROM jsonb_array_elements(p_item)LOOP
  due:=p_tanggal+(i->>'tempo_hari')::integer;
  IF due>DATE'9999-12-31'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jatuh tempo hasil jadwal di luar batas tanggal';END IF;
  rows:=rows||jsonb_build_array(jsonb_build_object('penerima',i->>'penerima','uraian',i->>'uraian','akun_beban',i->>'akun_beban',
   'jumlah',i->>'jumlah','tag',i->'tag','mode_bayar','terutang','akun_kas','','jatuh_tempo',to_char(due,'YYYY-MM-DD'),
   'mode_pajak','tanpa_pajak','versi_pajak','','kredit_ppn',''));
 END LOOP;
 RETURN rows;
END $$;
CREATE FUNCTION lajur._item_terposting_biaya58(t uuid,p_doc uuid)RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT coalesce(jsonb_agg(to_jsonb(i)ORDER BY i.urutan),'[]'::jsonb)FROM lajur.item_dokumen_biaya i
 WHERE(i.perusahaan_id,i.dokumen_id)=(t,p_doc)
$$;


CREATE FUNCTION lajur._cek_template_biaya58(t uuid,p_item jsonb)RETURNS void
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE i jsonb;c lajur.kontak%ROWTYPE;ap text;codes text[]:='{}';BEGIN
 FOR i IN SELECT value FROM jsonb_array_elements(p_item)LOOP
  SELECT * INTO c FROM lajur.kontak k WHERE(k.perusahaan_id,k.id)=(t,(i->>'penerima')::uuid)AND k.aktif;
  IF c.id IS NULL OR NOT'pemasok'=ANY(c.tipe)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih penerima pemasok aktif untuk Bayar Nanti';END IF;
  ap:=coalesce(nullif(c.detail->>'akun_utang',''),'2100');
  IF NOT lajur.akun_biaya_terutang_sesuai(t,i->>'akun_beban','beban')OR NOT lajur.akun_biaya_terutang_sesuai(t,ap,'utang')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun beban atau utang penerima tidak tersedia';END IF;
  codes:=codes||ARRAY[i->>'akun_beban',ap];
 END LOOP;
 IF(SELECT count(DISTINCT x)FROM unnest(codes)x)>50 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Template melebihi 50 baris jurnal';END IF;
END $$;
CREATE FUNCTION lajur._hasil_biaya_berulang58(t uuid,p_event uuid)RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('jenis',e.jenis,'id',e.id,'jurnal',e.jurnal_id,'dokumen',e.dokumen_id,
  'tanggal',e.tanggal,'ordinal',e.ordinal,'alasan',e.alasan)
 FROM lajur.pelaksanaan_biaya_berulang58 e WHERE(e.perusahaan_id,e.id)=(t,p_event)
$$;
CREATE FUNCTION lajur._snapshot_biaya_berulang58(s lajur.jadwal_biaya_berulang58,p_ordinal integer,p_day date,
 p_actor uuid,p_role name,p_oid oid,p_isian jsonb,p_terposting jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$BEGIN
 RETURN jsonb_build_object('mesin',58,'jadwal_akar',s.akar_id,'versi_id',s.id,'versi',s.versi,'nomor_jadwal',s.nomor,
  'ordinal',p_ordinal,'tanggal',p_day,'pelaksana','sistem','pengguna',p_actor,'prinsipal',p_role,'prinsipal_oid',p_oid,
  'pembuat_versi',s.pengguna_id,'prinsipal_versi',s.prinsipal,'prinsipal_oid_versi',s.prinsipal_oid,
  'referensi',s.referensi,'template_item',s.item,'isian',p_isian,'dokumen',lajur.identitas_biaya_berulang58(s.perusahaan_id,s.akar_id,p_ordinal,'dokumen'),
  'save_key',lajur.identitas_biaya_berulang58(s.perusahaan_id,s.akar_id,p_ordinal,'save'),
  'post_key',lajur.identitas_biaya_berulang58(s.perusahaan_id,s.akar_id,p_ordinal,'post'),'item_terposting',p_terposting);
END $$;

CREATE FUNCTION lajur.simpan_biaya_berulang58(p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb)RETURNS uuid
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;s lajur.jadwal_biaya_berulang58%ROWTYPE;e lajur.jadwal_biaya_berulang58%ROWTYPE;
 isi jsonb;event uuid;yr smallint;counter bigint;nom text;state boolean;last_success integer;last_day date;pending_day date;next_day date;today date;failed boolean;
BEGIN
 IF p_akar IS NULL OR p_key IS NULL OR p_revisi IS NULL OR p_revisi NOT BETWEEN 0 AND 2147483646
 OR p_aksi IS NULL OR p_aksi NOT IN('buat','ubah','jeda','aktifkan','hapus')THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas jadwal Biaya Berulang tidak valid';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_biaya_berulang58('manusia')k;
 isi:=lajur.normalisasi_biaya_berulang58(p_raw);
 PERFORM lajur._kunci_nonce_biaya58(t,ARRAY[p_key]);
 SELECT * INTO e FROM lajur.jadwal_biaya_berulang58 j WHERE(j.perusahaan_id,j.permintaan_id)=(t,p_key);
 IF e.id IS NOT NULL THEN
  IF(e.akar_id,e.basis_revisi,e.aksi,e.payload,e.pengguna_id,e.prinsipal,e.prinsipal_oid)
   IS DISTINCT FROM(p_akar,p_revisi,p_aksi,isi,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci jadwal sudah digunakan untuk isian lain';END IF;
  RETURN e.id;
 END IF;
 PERFORM lajur._awal_biaya_berulang58();
 PERFORM lajur.validasi_request_stok26(t,ARRAY[p_key]);
 PERFORM pg_advisory_xact_lock(7146095,hashtext(t::text||'/'||p_akar::text));
 -- Recheck after the globally ordered request key and the schedule barrier.
 SELECT * INTO e FROM lajur.jadwal_biaya_berulang58 j WHERE(j.perusahaan_id,j.permintaan_id)=(t,p_key);
 IF e.id IS NOT NULL THEN
  IF(e.akar_id,e.basis_revisi,e.aksi,e.payload,e.pengguna_id,e.prinsipal,e.prinsipal_oid)
   IS DISTINCT FROM(p_akar,p_revisi,p_aksi,isi,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci jadwal sudah digunakan untuk isian lain';END IF;
  RETURN e.id;
 END IF;
 IF EXISTS(SELECT FROM lajur.pelaksanaan_biaya_berulang58 r WHERE(r.perusahaan_id,r.permintaan_id)=(t,p_key))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan untuk pelaksanaan';END IF;
 PERFORM lajur.cek_request_baru_biaya(t,p_key);
 SELECT * INTO s FROM lajur.jadwal_biaya_berulang58 j WHERE(j.perusahaan_id,j.akar_id)=(t,p_akar)ORDER BY j.versi DESC LIMIT 1;
 today:=(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date;
 IF p_aksi='buat'THEN
  IF s.id IS NOT NULL OR p_revisi<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jadwal sudah tersedia';END IF;
  IF(isi->>'mulai')::date<today THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jadwal baru dimulai hari ini atau setelahnya';END IF;
  PERFORM lajur._cek_template_biaya58(t,isi->'item');
  yr:=extract(year FROM(isi->>'mulai')::date)::smallint;
  INSERT INTO lajur.nomor_biaya_berulang58 AS n(perusahaan_id,tahun,terakhir)VALUES(t,yr,1)
   ON CONFLICT(perusahaan_id,tahun)DO UPDATE SET terakhir=n.terakhir+1 RETURNING terakhir INTO counter;
  nom:='BB-'||yr::text||'-'||counter::text;event:=p_akar;state:=true;
 ELSE
  IF s.id IS NULL OR s.versi<>p_revisi OR s.aksi='hapus'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jadwal berubah atau sudah dihentikan';END IF;
  IF p_aksi IN('jeda','aktifkan','hapus')AND(isi-'terapkan_tertunda')IS DISTINCT FROM(s.payload-'terapkan_tertunda')THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tindakan status tidak boleh sekaligus mengubah template';END IF;
  IF(p_aksi='jeda'AND NOT s.aktif)OR(p_aksi='aktifkan'AND s.aktif)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Status jadwal berubah';END IF;
  SELECT coalesce(max(r.ordinal),0),max(r.tanggal)INTO last_success,last_day
   FROM lajur.pelaksanaan_biaya_berulang58 r WHERE(r.perusahaan_id,r.akar_id,r.jenis)=(t,p_akar,'berhasil');
  pending_day:=lajur.tanggal_biaya_berulang58(s.mulai,s.interval_bulan,s.selesai,last_success+1);
  SELECT EXISTS(SELECT FROM lajur.pelaksanaan_biaya_berulang58 r WHERE(r.perusahaan_id,r.akar_id,r.ordinal,r.jenis)=(t,p_akar,last_success+1,'gagal'))INTO failed;
  IF p_aksi='ubah'THEN
   IF last_success>0 AND((isi->>'mulai')::date,(isi->>'interval_bulan')::integer)IS DISTINCT FROM(s.mulai,s.interval_bulan::integer)THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal mulai dan interval tetap setelah biaya pertama tercatat';END IF;
   IF last_success=0 AND(isi->>'mulai')::date IS DISTINCT FROM s.mulai AND(isi->>'mulai')::date<today THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal mulai baru tidak boleh lampau';END IF;
   IF last_day IS NOT NULL AND(isi->>'selesai')::date<last_day THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal akhir tidak boleh mendahului biaya yang sudah tercatat';END IF;
   next_day:=lajur.tanggal_biaya_berulang58((isi->>'mulai')::date,(isi->>'interval_bulan')::integer,(isi->>'selesai')::date,last_success+1);
   IF failed AND(next_day IS DISTINCT FROM pending_day)THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kejadian gagal tidak boleh dilewati dengan mengganti kalender atau tanggal akhir';END IF;
   IF pending_day IS NOT NULL AND pending_day<=today AND next_day IS NULL THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kejadian tertunda tidak boleh dilewati; Hapus jadwal menghentikan pengulangan secara eksplisit';END IF;
   IF(failed OR pending_day<today OR next_day<today)AND NOT(isi->>'terapkan_tertunda')::boolean THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Konfirmasikan penerapan template baru pada kejadian tertunda berikutnya';END IF;
   PERFORM lajur._cek_template_biaya58(t,isi->'item');
  END IF;
  nom:=s.nomor;event:=gen_random_uuid();
  state:=CASE p_aksi WHEN'jeda'THEN false WHEN'hapus'THEN false WHEN'aktifkan'THEN true ELSE s.aktif END;
 END IF;
 INSERT INTO lajur.jadwal_biaya_berulang58(perusahaan_id,id,akar_id,versi,basis_revisi,asal_id,aksi,aktif,nomor,mulai,interval_bulan,selesai,referensi,item,
  permintaan_id,payload,pengguna_id,prinsipal,prinsipal_oid)
 VALUES(t,event,p_akar,p_revisi+1,p_revisi,CASE WHEN p_aksi='buat'THEN NULL ELSE s.id END,p_aksi,state,nom,
  (isi->>'mulai')::date,(isi->>'interval_bulan')::smallint,(isi->>'selesai')::date,isi->>'referensi',isi->'item',p_key,isi,a,session_user,role_id);
 RETURN event;
END $$;


CREATE FUNCTION lajur.jalankan_biaya_berulang58(p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;s lajur.jadwal_biaya_berulang58%ROWTYPE;e lajur.pelaksanaan_biaya_berulang58%ROWTYPE;
 ke integer;hari date;doc uuid;save_key uuid;post_key uuid;journal uuid;event uuid:=gen_random_uuid();revision integer;
 rows jsonb;terposting jsonb:='[]';snap jsonb;state text:='berhasil';reason text:='';message text;
BEGIN
 IF p_akar IS NULL OR p_key IS NULL OR p_versi IS NULL OR p_versi<1 OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 100000 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pelaksanaan Biaya Berulang tidak valid';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_biaya_berulang58('sistem')k;
 doc:=lajur.identitas_biaya_berulang58(t,p_akar,p_ordinal,'dokumen');
 save_key:=lajur.identitas_biaya_berulang58(t,p_akar,p_ordinal,'save');
 post_key:=lajur.identitas_biaya_berulang58(t,p_akar,p_ordinal,'post');
 IF cardinality(ARRAY(SELECT DISTINCT x FROM unnest(ARRAY[p_key,save_key,post_key])x))<>3 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci pelaksanaan dan kunci mesin harus berbeda';END IF;
 PERFORM lajur._kunci_nonce_biaya58(t,ARRAY[p_key,save_key,post_key]);
 SELECT * INTO e FROM lajur.pelaksanaan_biaya_berulang58 r WHERE(r.perusahaan_id,r.permintaan_id)=(t,p_key);
 IF e.id IS NOT NULL THEN
  IF(e.akar_id,(e.snapshot->>'versi')::integer,e.ordinal,e.pengguna_id,e.prinsipal,e.prinsipal_oid)IS DISTINCT FROM(p_akar,p_versi,p_ordinal,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci pelaksanaan sudah digunakan untuk kejadian lain';END IF;
  RETURN lajur._hasil_biaya_berulang58(t,e.id);
 END IF;
 -- ALL canonical request keys precede any expense ROOT/DOC lock. Both nested
 -- ordinary writers may reacquire these same keys without introducing late locks.
 PERFORM lajur._awal_biaya_berulang58();
 PERFORM lajur.validasi_request_stok26(t,ARRAY[p_key,save_key,post_key]);
 PERFORM pg_advisory_xact_lock(7146095,hashtext(t::text||'/'||p_akar::text));
 SELECT * INTO e FROM lajur.pelaksanaan_biaya_berulang58 r WHERE(r.perusahaan_id,r.permintaan_id)=(t,p_key);
 IF e.id IS NOT NULL THEN
  IF(e.akar_id,(e.snapshot->>'versi')::integer,e.ordinal,e.pengguna_id,e.prinsipal,e.prinsipal_oid)IS DISTINCT FROM(p_akar,p_versi,p_ordinal,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci pelaksanaan sudah digunakan untuk kejadian lain';END IF;
  RETURN lajur._hasil_biaya_berulang58(t,e.id);
 END IF;
 IF EXISTS(SELECT FROM lajur.jadwal_biaya_berulang58 j WHERE(j.perusahaan_id,j.permintaan_id)=(t,p_key))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci pelaksanaan sudah digunakan untuk jadwal';END IF;
 PERFORM lajur.cek_request_baru_biaya(t,p_key);
 SELECT * INTO s FROM lajur.jadwal_biaya_berulang58 j WHERE(j.perusahaan_id,j.akar_id)=(t,p_akar)ORDER BY j.versi DESC LIMIT 1;
 IF s.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Jadwal Biaya Berulang tidak tersedia';END IF;
 IF s.aksi='hapus'OR NOT s.aktif THEN RETURN jsonb_build_object('jenis','dihentikan','jurnal',NULL,'dokumen',NULL);END IF;
 SELECT coalesce(max(r.ordinal),0)+1 INTO ke FROM lajur.pelaksanaan_biaya_berulang58 r WHERE(r.perusahaan_id,r.akar_id,r.jenis)=(t,p_akar,'berhasil');
 IF(s.versi,ke)IS DISTINCT FROM(p_versi,p_ordinal)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi atau urutan berubah; pilih ulang kejadian tertua';END IF;
 hari:=lajur.tanggal_biaya_berulang58(s.mulai,s.interval_bulan,s.selesai,ke);
 IF hari IS NULL THEN RETURN jsonb_build_object('jenis','selesai','jurnal',NULL,'dokumen',NULL,'ordinal',ke);END IF;
 IF hari>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN
 RETURN jsonb_build_object('jenis','belum_jatuh_tempo','jurnal',NULL,'dokumen',NULL,'tanggal',hari,'ordinal',ke);END IF;
 IF EXISTS(SELECT FROM lajur.pelaksanaan_biaya_berulang58 r WHERE(r.perusahaan_id,r.akar_id,r.versi_id,r.ordinal,r.jenis)=(t,p_akar,s.id,ke,'gagal')
  AND r.waktu>clock_timestamp()-interval'5 minutes')THEN
 RETURN jsonb_build_object('jenis','menunggu_ulang','jurnal',NULL,'dokumen',NULL,'tanggal',hari,'ordinal',ke);END IF;
 -- Never adopt an unrelated manually preempted deterministic document/key.
 IF EXISTS(SELECT FROM lajur.draf_dokumen_biaya d WHERE(d.perusahaan_id,d.id)=(t,doc))
 OR EXISTS(SELECT FROM lajur.audit_draf_dokumen_biaya d WHERE d.perusahaan_id=t AND d.permintaan_id IN(save_key,post_key))
 OR EXISTS(SELECT FROM lajur.posting_dokumen_biaya d WHERE d.perusahaan_id=t AND d.permintaan_id IN(save_key,post_key))
 OR EXISTS(SELECT FROM lajur.jurnal j WHERE j.perusahaan_id=t AND j.permintaan_id IN(save_key,post_key))THEN
  state:='gagal';reason:='identitas';
 END IF;
 -- Known business failure rolls back BOTH writers, BY counter, draft, journal,
 -- anchors and audit together. Only the separate failed-attempt receipt survives.
 IF state='berhasil'THEN
  BEGIN
   rows:=lajur._isian_biaya_berulang58(s.item,hari);
   revision:=lajur.simpan_draf_dokumen_biaya(doc,0,save_key,'',hari,s.referensi,rows);
   journal:=lajur.posting_multibaris_biaya(doc,revision,post_key);
   terposting:=lajur._item_terposting_biaya58(t,doc);
  EXCEPTION
   WHEN unique_violation THEN state:='gagal';reason:='identitas';journal:=NULL;terposting:='[]';
   WHEN datetime_field_overflow THEN state:='gagal';reason:='data';journal:=NULL;rows:=NULL;terposting:='[]';
   WHEN raise_exception OR invalid_parameter_value THEN
    GET STACKED DIAGNOSTICS message=MESSAGE_TEXT;
    IF message='Periode tidak tersedia'THEN reason:='periode';
    ELSIF message IN('Akun atau nilai jurnal tidak valid','Akun beban item tidak tersedia')THEN reason:='akun';
    ELSIF message='Penerima item tidak tersedia'THEN reason:='penerima';
    ELSIF message IN('Pemasok, utang atau jatuh tempo item tidak valid','Jatuh tempo item mendahului tanggal transaksi',
     'Nominal item atau jumlah dokumen tidak valid','Penerima, uraian, atau nominal item tidak valid','Baris jurnal tidak valid',
     'Jatuh tempo hasil jadwal di luar batas tanggal')THEN reason:='data';
    ELSE RAISE;END IF;
    state:='gagal';journal:=NULL;terposting:='[]';
  END;
 END IF;
 snap:=lajur._snapshot_biaya_berulang58(s,ke,hari,a,session_user::name,role_id,rows,terposting);
 INSERT INTO lajur.pelaksanaan_biaya_berulang58(perusahaan_id,id,akar_id,versi_id,ordinal,tanggal,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,
  jenis,alasan,dokumen_id,jurnal_id,snapshot)
 VALUES(t,event,p_akar,s.id,ke,hari,p_key,a,session_user,role_id,state,reason,CASE WHEN state='berhasil'THEN doc ELSE NULL END,journal,snap);
 IF state='berhasil'THEN
  INSERT INTO lajur.asal_biaya_berulang58(perusahaan_id,dokumen_akar_id,pelaksanaan_id,jadwal_akar_id,versi_id,ordinal)
  VALUES(t,doc,event,p_akar,s.id,ke);
 END IF;
 RETURN lajur._hasil_biaya_berulang58(t,event);
END $$;

CREATE FUNCTION lajur.biaya_berulang_jatuh_tempo58(p_batas integer,p_kecuali uuid[])RETURNS SETOF jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;BEGIN
 IF p_batas IS NULL OR p_batas NOT BETWEEN 1 AND 10 OR p_kecuali IS NULL OR cardinality(p_kecuali)>100 OR array_position(p_kecuali,NULL)IS NOT NULL THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Batas antrean Biaya Berulang tidak valid';END IF;
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_biaya_berulang58('sistem')k;
 RETURN QUERY WITH latest AS(
  SELECT DISTINCT ON(j.akar_id)j.* FROM lajur.jadwal_biaya_berulang58 j WHERE j.perusahaan_id=t ORDER BY j.akar_id,j.versi DESC
 ), pending AS(
  SELECT j.*,(SELECT coalesce(max(e.ordinal),0)+1 FROM lajur.pelaksanaan_biaya_berulang58 e
   WHERE(e.perusahaan_id,e.akar_id,e.jenis)=(t,j.akar_id,'berhasil'))ke,
   (SELECT max(e.waktu)FROM lajur.pelaksanaan_biaya_berulang58 e WHERE(e.perusahaan_id,e.akar_id)=(t,j.akar_id))last_attempt
  FROM latest j WHERE j.aktif AND j.aksi<>'hapus'AND NOT(j.akar_id=ANY(p_kecuali))
 ), due AS(
  SELECT j.*,lajur.tanggal_biaya_berulang58(j.mulai,j.interval_bulan,j.selesai,j.ke)hari FROM pending j
 )
 SELECT jsonb_build_object('akar',j.akar_id,'versi',j.versi,'tanggal',j.hari,'ordinal',j.ke)
 FROM due j WHERE j.hari IS NOT NULL AND j.hari<=(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date
 AND NOT EXISTS(SELECT FROM lajur.pelaksanaan_biaya_berulang58 e
  WHERE(e.perusahaan_id,e.akar_id,e.versi_id,e.ordinal,e.jenis)=(t,j.akar_id,j.id,j.ke,'gagal')AND e.waktu>clock_timestamp()-interval'5 minutes')
 ORDER BY j.last_attempt ASC NULLS FIRST,j.hari,j.akar_id LIMIT p_batas;
END $$;
CREATE FUNCTION lajur.status_biaya_berulang58(p_akar uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;s lajur.jadwal_biaya_berulang58%ROWTYPE;n integer;hari date;last_attempt jsonb;BEGIN
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_biaya_berulang58('manusia')k;
 SELECT * INTO s FROM lajur.jadwal_biaya_berulang58 j WHERE(j.perusahaan_id,j.akar_id)=(t,p_akar)ORDER BY j.versi DESC LIMIT 1;
 IF s.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Jadwal Biaya Berulang tidak tersedia';END IF;
 SELECT coalesce(max(e.ordinal),0)INTO n FROM lajur.pelaksanaan_biaya_berulang58 e WHERE(e.perusahaan_id,e.akar_id,e.jenis)=(t,p_akar,'berhasil');
 hari:=lajur.tanggal_biaya_berulang58(s.mulai,s.interval_bulan,s.selesai,n+1);
 SELECT to_jsonb(e)INTO last_attempt FROM lajur.pelaksanaan_biaya_berulang58 e WHERE(e.perusahaan_id,e.akar_id)=(t,p_akar)ORDER BY e.waktu DESC,e.id DESC LIMIT 1;
 RETURN jsonb_build_object('jadwal',to_jsonb(s),'ordinal_berhasil',n,'ordinal_berikutnya',n+1,'tanggal_berikutnya',hari,
  'status',CASE WHEN s.aksi='hapus'THEN'dihentikan'WHEN NOT s.aktif THEN'dijeda'WHEN hari IS NULL THEN'selesai'
   WHEN last_attempt->>'jenis'='gagal'AND(last_attempt->>'ordinal')::integer=n+1 AND last_attempt->>'versi_id'=s.id::text THEN'tertahan'ELSE'aktif'END,
  'pelaksanaan_terakhir',last_attempt,'pelaksana','Sistem perusahaan','cakupan','Bayar Nanti tanpa PPN');
END $$;
CREATE FUNCTION lajur.catat_kesehatan_biaya_berulang58(p_perusahaan uuid,p_mesin text,p_status text,p_alasan text)RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 IF session_user<>'lajur_pilot_identity'OR p_mesin IS DISTINCT FROM'biaya58'OR p_perusahaan IS NULL
 OR p_status IS NULL OR p_status NOT IN('siap','gangguan')OR p_alasan IS NULL OR p_alasan NOT IN('','transport','konfigurasi','metadata')
 OR(p_status='siap')IS DISTINCT FROM(p_alasan='')
 OR NOT EXISTS(SELECT FROM lajur.eksekutor_perusahaan41 e WHERE e.perusahaan_id=p_perusahaan)THEN
 RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Status operasional Biaya Berulang tidak sah';END IF;
 INSERT INTO lajur.kesehatan_biaya_berulang58(perusahaan_id,status,alasan,diperiksa_pada)
 VALUES(p_perusahaan,p_status,p_alasan,clock_timestamp())
 ON CONFLICT(perusahaan_id)DO UPDATE SET status=excluded.status,alasan=excluded.alasan,diperiksa_pada=excluded.diperiksa_pada;
END $$;
CREATE FUNCTION lajur.registri_biaya_berulang58()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0058_biaya_berulang'
$$;


CREATE FUNCTION lajur.jaga_jadwal_biaya_berulang58()RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;old lajur.jadwal_biaya_berulang58%ROWTYPE;BEGIN
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_biaya_berulang58('manusia')k;
 IF(NEW.perusahaan_id,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid)IS DISTINCT FROM(t,a,session_user::name,role_id)
 OR lajur.normalisasi_biaya_berulang58(NEW.payload)IS DISTINCT FROM NEW.payload
 OR((NEW.payload->>'mulai')::date,(NEW.payload->>'interval_bulan')::integer,(NEW.payload->>'selesai')::date,NEW.payload->>'referensi',NEW.payload->'item')
  IS DISTINCT FROM(NEW.mulai,NEW.interval_bulan::integer,NEW.selesai,NEW.referensi,NEW.item)THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Audit atau template jadwal Biaya Berulang tidak sesuai';END IF;
 IF NEW.aksi<>'buat'THEN
  SELECT * INTO STRICT old FROM lajur.jadwal_biaya_berulang58 j WHERE(j.perusahaan_id,j.id)=(t,NEW.asal_id);
  IF(old.akar_id,old.versi,old.aksi='hapus',old.nomor)IS DISTINCT FROM(NEW.akar_id,NEW.basis_revisi,false,NEW.nomor)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rantai jadwal Biaya Berulang tidak sesuai';END IF;
 END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER jadwal_biaya_berulang58_proof AFTER INSERT ON lajur.jadwal_biaya_berulang58
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_jadwal_biaya_berulang58();

CREATE FUNCTION lajur.jaga_pelaksanaan_biaya_berulang58()RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;s lajur.jadwal_biaya_berulang58%ROWTYPE;d lajur.draf_dokumen_biaya%ROWTYPE;
 p lajur.posting_dokumen_biaya%ROWTYPE;j lajur.jurnal%ROWTYPE;origin lajur.asal_biaya_berulang58%ROWTYPE;
 hari date;doc uuid;sk uuid;pk uuid;rows jsonb;actual jsonb;expected jsonb;expected_lines jsonb;actual_lines jsonb;i jsonb;message text;count_items integer;
BEGIN
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_biaya_berulang58('sistem')k;
 IF(NEW.perusahaan_id,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid)IS DISTINCT FROM(t,a,session_user::name,role_id)THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pelaksanaan Biaya Berulang bukan Sistem perusahaan yang sah';END IF;
 SELECT * INTO STRICT s FROM lajur.jadwal_biaya_berulang58 v WHERE(v.perusahaan_id,v.id)=(t,NEW.versi_id);
 hari:=lajur.tanggal_biaya_berulang58(s.mulai,s.interval_bulan,s.selesai,NEW.ordinal);
 IF(s.akar_id,s.aktif,s.aksi='hapus',hari)IS DISTINCT FROM(NEW.akar_id,true,false,NEW.tanggal)OR hari IS NULL
 OR hari>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Tanggal atau sumber pelaksanaan Biaya Berulang tidak sesuai';END IF;
 doc:=lajur.identitas_biaya_berulang58(t,NEW.akar_id,NEW.ordinal,'dokumen');
 sk:=lajur.identitas_biaya_berulang58(t,NEW.akar_id,NEW.ordinal,'save');
 pk:=lajur.identitas_biaya_berulang58(t,NEW.akar_id,NEW.ordinal,'post');
 IF NEW.alasan='identitas'AND NEW.snapshot->'isian'='null'::jsonb THEN rows:=NULL;
 ELSE
  BEGIN rows:=lajur._isian_biaya_berulang58(s.item,hari);
  EXCEPTION WHEN datetime_field_overflow THEN
   IF NEW.jenis<>'gagal'OR NEW.alasan<>'data'THEN RAISE;END IF;rows:=NULL;
  WHEN invalid_parameter_value THEN
   GET STACKED DIAGNOSTICS message=MESSAGE_TEXT;
   IF NEW.jenis<>'gagal'OR NEW.alasan<>'data'OR message<>'Jatuh tempo hasil jadwal di luar batas tanggal'THEN RAISE;END IF;rows:=NULL;
  END;
 END IF;
 actual:=CASE WHEN NEW.jenis='berhasil'THEN lajur._item_terposting_biaya58(t,doc)ELSE'[]'::jsonb END;
 expected:=lajur._snapshot_biaya_berulang58(s,NEW.ordinal,hari,a,session_user::name,role_id,rows,actual);
 IF NEW.snapshot IS DISTINCT FROM expected THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot pelaksanaan Biaya Berulang tidak sesuai sumber';END IF;
 IF NEW.jenis='gagal'THEN
  IF EXISTS(SELECT FROM lajur.asal_biaya_berulang58 o WHERE(o.perusahaan_id,o.pelaksanaan_id)=(t,NEW.id))
  OR(NEW.alasan<>'identitas'AND(
   EXISTS(SELECT FROM lajur.draf_dokumen_biaya x WHERE(x.perusahaan_id,x.id)=(t,doc))
   OR EXISTS(SELECT FROM lajur.audit_draf_dokumen_biaya x WHERE(x.perusahaan_id,x.permintaan_id)=(t,sk))
   OR EXISTS(SELECT FROM lajur.posting_dokumen_biaya x WHERE(x.perusahaan_id,x.permintaan_id)=(t,pk))
   OR EXISTS(SELECT FROM lajur.jurnal x WHERE(x.perusahaan_id,x.permintaan_id)=(t,pk))))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pelaksanaan gagal meninggalkan hasil Biaya sebagian';END IF;
  RETURN NULL;
 END IF;
 IF NEW.dokumen_id IS DISTINCT FROM doc OR rows IS NULL THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas dokumen hasil Biaya Berulang tidak sesuai';END IF;
 SELECT * INTO STRICT d FROM lajur.draf_dokumen_biaya x WHERE(x.perusahaan_id,x.id)=(t,doc);
 SELECT * INTO STRICT p FROM lajur.posting_dokumen_biaya x WHERE(x.perusahaan_id,x.id)=(t,doc);
 SELECT * INTO STRICT j FROM lajur.jurnal x WHERE(x.perusahaan_id,x.id)=(t,NEW.jurnal_id);
 SELECT * INTO STRICT origin FROM lajur.asal_biaya_berulang58 o WHERE(o.perusahaan_id,o.dokumen_akar_id)=(t,doc);
 IF(d.tanggal,d.referensi,d.item,d.revisi,d.dibuat_oleh)IS DISTINCT FROM(hari,s.referensi,rows,1,a)
 OR(p.jurnal_id,p.pengguna_id,p.permintaan_id,p.revisi)IS DISTINCT FROM(NEW.jurnal_id,a,pk,1)
 OR(j.tanggal,j.permintaan_id,j.diposting_oleh,j.keterangan)IS DISTINCT FROM(hari,pk,a,'Biaya · '||d.nomor)
 OR(origin.pelaksanaan_id,origin.jadwal_akar_id,origin.versi_id,origin.ordinal)IS DISTINCT FROM(NEW.id,s.akar_id,s.id,NEW.ordinal)
 OR NOT EXISTS(SELECT FROM lajur.audit_draf_dokumen_biaya x
  WHERE(x.perusahaan_id,x.id,x.revisi,x.pengguna_id,x.permintaan_id)=(t,doc,1,a,sk)
  AND x.payload=jsonb_build_array(0,'',hari,s.referensi,rows))THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Biaya canonical atau audit asal pengulangan tidak sesuai';END IF;
 IF NEW.ordinal>1 AND NOT EXISTS(SELECT FROM lajur.pelaksanaan_biaya_berulang58 r
  WHERE(r.perusahaan_id,r.akar_id,r.ordinal,r.jenis)=(t,NEW.akar_id,NEW.ordinal-1,'berhasil'))THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Biaya Berulang tidak boleh melompati ordinal';END IF;
 IF jsonb_array_length(actual)<>jsonb_array_length(rows)THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rincian Biaya Berulang tidak lengkap';END IF;
 FOR i IN SELECT value FROM jsonb_array_elements(actual)LOOP
  IF(i->>'mode_bayar',i->>'ppn',i->'data_pajak',i->'akun_pajak')
   IS DISTINCT FROM('terutang','0','null'::jsonb,'null'::jsonb)
  OR(i->>'penerima_id',i->>'uraian',i->>'akun_beban',(i->>'jumlah')::numeric,i->'tag',i->>'jatuh_tempo')
   IS DISTINCT FROM(rows->((i->>'urutan')::integer-1)->>'penerima',rows->((i->>'urutan')::integer-1)->>'uraian',
    rows->((i->>'urutan')::integer-1)->>'akun_beban',((rows->((i->>'urutan')::integer-1)->>'jumlah')::numeric*100),
    rows->((i->>'urutan')::integer-1)->'tag',rows->((i->>'urutan')::integer-1)->>'jatuh_tempo')THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nilai atau perlakuan item Biaya Berulang berbeda dari template';END IF;
 END LOOP;
 IF EXISTS(SELECT FROM lajur.item_dokumen_biaya i LEFT JOIN lajur.jangkar_item_biaya m
  ON(m.perusahaan_id,m.dokumen_id,m.urutan)=(i.perusahaan_id,i.dokumen_id,i.urutan)
  WHERE(i.perusahaan_id,i.dokumen_id)=(t,doc)AND(m.akar_id,m.jangkar_dokumen_id,m.jangkar_urutan)
   IS DISTINCT FROM(doc,doc,i.urutan))THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jangkar pembayaran hasil Biaya Berulang tidak sesuai';END IF;
 WITH lines AS(
  SELECT i.akun_beban akun,sum(i.jumlah) debit,0::numeric kredit FROM lajur.item_dokumen_biaya i WHERE(i.perusahaan_id,i.dokumen_id)=(t,doc)GROUP BY i.akun_beban
  UNION ALL SELECT i.akun_lawan,0::numeric,sum(i.jumlah)FROM lajur.item_dokumen_biaya i WHERE(i.perusahaan_id,i.dokumen_id)=(t,doc)GROUP BY i.akun_lawan
 )
 SELECT jsonb_agg(jsonb_build_object('akun',x.akun,'debit',x.debit,'kredit',x.kredit)ORDER BY(x.debit=0),x.akun)INTO expected_lines FROM lines x;
 SELECT jsonb_agg(jsonb_build_object('akun',b.akun,'debit',b.debit,'kredit',b.kredit)ORDER BY b.urutan)INTO actual_lines
 FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,NEW.jurnal_id);
 IF actual_lines IS DISTINCT FROM expected_lines THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal canonical tidak sesuai rincian Biaya Berulang';END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER pelaksanaan_biaya_berulang58_proof AFTER INSERT ON lajur.pelaksanaan_biaya_berulang58
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_pelaksanaan_biaya_berulang58();

CREATE FUNCTION lajur.jaga_asal_biaya_berulang58()RETURNS trigger
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE e lajur.pelaksanaan_biaya_berulang58%ROWTYPE;BEGIN
 SELECT * INTO STRICT e FROM lajur.pelaksanaan_biaya_berulang58 r WHERE(r.perusahaan_id,r.id)=(NEW.perusahaan_id,NEW.pelaksanaan_id);
 IF(e.jenis,e.dokumen_id,e.akar_id,e.versi_id,e.ordinal)
  IS DISTINCT FROM('berhasil',NEW.dokumen_akar_id,NEW.jadwal_akar_id,NEW.versi_id,NEW.ordinal)THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Relasi asal Biaya Berulang tidak sesuai pelaksanaan';END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER asal_biaya_berulang58_proof AFTER INSERT ON lajur.asal_biaya_berulang58
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_asal_biaya_berulang58();


-- Pinned surgical successor: lajur.kunci_request_biaya(uuid,uuid[]); body delta only.
DO $request_namespace58$
DECLARE src text;definition text;expected text;before_attrs jsonb;after_src text;after_attrs jsonb;
 a1 text:=$anchor58_1$classid IN(7146072,7146081)$anchor58_1$;
 r1 text:=$replacement58_1$classid IN(7146072,7146081,7146095)$replacement58_1$;
 a2 text:=$anchor58_2$ PERFORM lajur.cek_kunci_transfer(p_tenant,p_keys);$anchor58_2$;
 r2 text:=$replacement58_2$ PERFORM lajur.cek_kunci_transfer(p_tenant,p_keys);
 IF lajur._parent_biaya_berulang58(p_tenant,p_keys)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh Biaya Berulang';END IF;$replacement58_2$;
BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc' INTO STRICT src,definition,before_attrs
 FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.kunci_request_biaya(uuid,uuid[])')
 AND p.proowner='lajur_pilot_owner'::regrole AND p.proconfig=ARRAY['search_path=pg_catalog']
 AND p.prosecdef=false AND p.provolatile='v'
 AND p.prolang=(SELECT oid FROM pg_language WHERE lanname='plpgsql');
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'fb29d45fcf5e09f4eb748f1f458598e4c163bc2fd14bc5629673e4d27eb99fe8'
 OR (length(src)-length(replace(src,a1,'')))/length(a1)<>1
 OR (length(src)-length(replace(src,a2,'')))/length(a2)<>1 THEN
 RAISE EXCEPTION 'Baseline atau anchor request_namespace58 tidak sesuai';END IF;
 expected:=src;
 definition:=replace(definition,a1,r1);expected:=replace(expected,a1,r1);
 definition:=replace(definition,a2,r2);expected:=replace(expected,a2,r2);
 EXECUTE definition;
 SELECT p.prosrc,to_jsonb(p)-'prosrc' INTO STRICT after_src,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.kunci_request_biaya(uuid,uuid[])');
 IF after_src IS DISTINCT FROM expected OR after_attrs IS DISTINCT FROM before_attrs
 OR encode(sha256(convert_to(after_src,'UTF8')),'hex')<>'e5bb9af7454fc11570bec3f0c1f2495c1dc66d3fdf0779865f34a9547e51b261'THEN
 RAISE EXCEPTION 'Amendment request_namespace58 mengubah kontrak di luar guard';END IF;
END $request_namespace58$;


-- Pinned surgical successor: lajur.posting_draf(uuid,integer,date,uuid); body delta only.
DO $posting_namespace58$
DECLARE src text;definition text;expected text;before_attrs jsonb;after_src text;after_attrs jsonb;
 a1 text:=$anchor58_1$ IF reserved THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh DP Pemesanan';END IF;$anchor58_1$;
 r1 text:=$replacement58_1$ IF lajur._parent_biaya_berulang58(t,ARRAY[p_kunci])THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh Biaya Berulang';END IF;
 IF reserved THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh DP Pemesanan';END IF;$replacement58_1$;
BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc' INTO STRICT src,definition,before_attrs
 FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.posting_draf(uuid,integer,date,uuid)')
 AND p.proowner='lajur_pilot_owner'::regrole AND p.proconfig=ARRAY['search_path=pg_catalog']
 AND p.prosecdef=true AND p.provolatile='v'
 AND p.prolang=(SELECT oid FROM pg_language WHERE lanname='plpgsql');
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'36f02b8a98d21a638b01951f0674921ed8c7c74df722aa22d995ebfffb679e7e'
 OR (length(src)-length(replace(src,a1,'')))/length(a1)<>1 THEN
 RAISE EXCEPTION 'Baseline atau anchor posting_namespace58 tidak sesuai';END IF;
 expected:=src;
 definition:=replace(definition,a1,r1);expected:=replace(expected,a1,r1);
 EXECUTE definition;
 SELECT p.prosrc,to_jsonb(p)-'prosrc' INTO STRICT after_src,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.posting_draf(uuid,integer,date,uuid)');
 IF after_src IS DISTINCT FROM expected OR after_attrs IS DISTINCT FROM before_attrs
 OR encode(sha256(convert_to(after_src,'UTF8')),'hex')<>'c1b752c1ef66e1a88034518628ed823c2a376bd4dce02d0d4f7c20a623bc7fec'THEN
 RAISE EXCEPTION 'Amendment posting_namespace58 mengubah kontrak di luar guard';END IF;
END $posting_namespace58$;


-- Pinned surgical successor: lajur.validasi_request_stok26(uuid,uuid[]); body delta only.
DO $stock_namespace58$
DECLARE src text;definition text;expected text;before_attrs jsonb;after_src text;after_attrs jsonb;
 a1 text:=$anchor58_1$ PERFORM lajur.kunci_request_biaya(p_t,p_keys);$anchor58_1$;
 r1 text:=$replacement58_1$ PERFORM lajur.kunci_request_biaya(p_t,p_keys);
 IF lajur._parent_biaya_berulang58(p_t,p_keys)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh Biaya Berulang';END IF;$replacement58_1$;
BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc' INTO STRICT src,definition,before_attrs
 FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.validasi_request_stok26(uuid,uuid[])')
 AND p.proowner='lajur_pilot_owner'::regrole AND p.proconfig=ARRAY['search_path=pg_catalog']
 AND p.prosecdef=false AND p.provolatile='v'
 AND p.prolang=(SELECT oid FROM pg_language WHERE lanname='plpgsql');
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'55abc36ed18a6792310bb2fc2e2fe87710df0f55a69843f0c75b9cd8044bde2e'
 OR (length(src)-length(replace(src,a1,'')))/length(a1)<>1 THEN
 RAISE EXCEPTION 'Baseline atau anchor stock_namespace58 tidak sesuai';END IF;
 expected:=src;
 definition:=replace(definition,a1,r1);expected:=replace(expected,a1,r1);
 EXECUTE definition;
 SELECT p.prosrc,to_jsonb(p)-'prosrc' INTO STRICT after_src,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.validasi_request_stok26(uuid,uuid[])');
 IF after_src IS DISTINCT FROM expected OR after_attrs IS DISTINCT FROM before_attrs
 OR encode(sha256(convert_to(after_src,'UTF8')),'hex')<>'0643adbcd255540423ebdbb10a217754636bcf634c297798eea260ce14f99a88'THEN
 RAISE EXCEPTION 'Amendment stock_namespace58 mengubah kontrak di luar guard';END IF;
END $stock_namespace58$;


-- Stock primitive must reject a late key BEFORE it acquires the shared nonce.
-- Otherwise the central guard would only see an already-held late nonce.
DO $transfer_late58$
DECLARE src text;definition text;expected text;before_attrs jsonb;after_src text;after_attrs jsonb;
 a1 text:=$anchor58_1$classid IN(7146072,7146081,7146092,7146093)$anchor58_1$;
 r1 text:=$replacement58_1$classid IN(7146072,7146081,7146092,7146093,7146095)$replacement58_1$;
BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,before_attrs
 FROM pg_proc p WHERE p.oid=to_regprocedure('lajur._kunci_request_transfer25(uuid,uuid[])')
 AND p.proowner='lajur_pilot_owner'::regrole AND NOT p.prosecdef AND p.proconfig=ARRAY['search_path=pg_catalog']
 AND p.provolatile='v'AND p.prolang=(SELECT oid FROM pg_language WHERE lanname='plpgsql');
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'a9832da0199133d17ebfecdd7ab7f72a2d0b5b53a484d8b4b1c162d1f0167f5e'
 OR(length(src)-length(replace(src,a1,'')))/length(a1)<>1 THEN
 RAISE EXCEPTION 'Baseline atau anchor transfer_late58 tidak sesuai';END IF;
 expected:=replace(src,a1,r1);definition:=replace(definition,a1,r1);
 EXECUTE definition;
 SELECT p.prosrc,to_jsonb(p)-'prosrc'INTO STRICT after_src,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure('lajur._kunci_request_transfer25(uuid,uuid[])');
 IF after_src IS DISTINCT FROM expected OR after_attrs IS DISTINCT FROM before_attrs
 OR encode(sha256(convert_to(after_src,'UTF8')),'hex')<>'ad99153602da081aa1641f530673001eccaf4593a74e348acc7c520c1bcf685b'THEN
 RAISE EXCEPTION 'Amendment transfer_late58 mengubah kontrak di luar guard';END IF;
END $transfer_late58$;

-- This migration only grants its OWN narrow entries. No ordinary Biaya writer,
-- posting core, table DML, role membership or session identity is widened.
DO $acl58$ DECLARE f record;BEGIN
 FOR f IN SELECT p.oid::regprocedure sig FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
  WHERE n.nspname='lajur'AND p.proname=ANY(ARRAY[
   '_kunci_nonce_biaya58','_awal_biaya_berulang58','_parent_biaya_berulang58',
   '_konteks_biaya_berulang58','tanggal_biaya_berulang58','identitas_biaya_berulang58','normalisasi_biaya_berulang58',
   '_isian_biaya_berulang58','_item_terposting_biaya58','_cek_template_biaya58','_hasil_biaya_berulang58','_snapshot_biaya_berulang58',
   'simpan_biaya_berulang58','jalankan_biaya_berulang58','biaya_berulang_jatuh_tempo58','status_biaya_berulang58',
   'catat_kesehatan_biaya_berulang58','registri_biaya_berulang58','jaga_jadwal_biaya_berulang58','jaga_pelaksanaan_biaya_berulang58','jaga_asal_biaya_berulang58'
  ])LOOP
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor',f.sig);
 END LOOP;
END $acl58$;
GRANT EXECUTE ON FUNCTION lajur.simpan_biaya_berulang58(uuid,integer,uuid,text,jsonb),lajur.status_biaya_berulang58(uuid)TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.jalankan_biaya_berulang58(uuid,integer,integer,uuid),lajur.biaya_berulang_jatuh_tempo58(integer,uuid[])TO lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.catat_kesehatan_biaya_berulang58(uuid,text,text,text)TO lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.registri_biaya_berulang58()TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
