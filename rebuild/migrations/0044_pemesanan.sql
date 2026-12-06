-- Commercial orders only. Reuses quote43 normalization/pricing; no stock or GL event.
-- Install only through the reviewed44 installer, never by applying a partial file.
CREATE TABLE lajur.nomor_pemesanan44(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),
 terakhir bigint NOT NULL CHECK(terakhir>0),PRIMARY KEY(perusahaan_id,tahun)
);
CREATE TABLE lajur.pemesanan44(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),
 urutan bigint NOT NULL CHECK(urutan>0),nomor text NOT NULL,asal_penawaran uuid,
 FOREIGN KEY(perusahaan_id,asal_penawaran)REFERENCES lajur.versi_penawaran43(perusahaan_id,id),
 UNIQUE(perusahaan_id,asal_penawaran),PRIMARY KEY(perusahaan_id,id),
 UNIQUE(perusahaan_id,tahun,urutan),UNIQUE(perusahaan_id,nomor)
);
CREATE TABLE lajur.versi_pemesanan44(
 perusahaan_id uuid NOT NULL,akar_id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi>0),id uuid NOT NULL,
 asal_id uuid,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 aksi text NOT NULL CHECK(aksi IN('buat','ubah','hapus')),basis_revisi integer NOT NULL CHECK(basis_revisi>=0),
 status text NOT NULL CHECK(status IN('open','dihapus')),
 pelanggan_id uuid NOT NULL,tanggal date NOT NULL,jatuh_tempo date,
 total_minor numeric NOT NULL CHECK(total_minor>=0 AND total_minor<=100000000000000 AND scale(total_minor)=0),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,akar_id,revisi),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,akar_id)REFERENCES lajur.pemesanan44(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.versi_pemesanan44(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pelanggan_id)REFERENCES lajur.kontak(perusahaan_id,id),
 CHECK(basis_revisi=revisi-1),CHECK((aksi='buat')=(revisi=1)),CHECK((aksi='hapus')=(status='dihapus')),
 CHECK(tanggal BETWEEN '0001-01-01'::date AND '9999-12-31'::date AND(jatuh_tempo IS NULL OR(jatuh_tempo>=tanggal AND jatuh_tempo<='9999-12-31'::date)))
);
CREATE TABLE lajur.item_pemesanan44(
 perusahaan_id uuid NOT NULL,akar_id uuid NOT NULL,revisi integer NOT NULL,id uuid NOT NULL,urutan integer NOT NULL CHECK(urutan BETWEEN 1 AND 40),
 produk_id uuid NOT NULL,satuan text NOT NULL,jumlah numeric NOT NULL CHECK(jumlah>0 AND jumlah<=1000000000 AND scale(jumlah)<=6),
 harga numeric NOT NULL CHECK(harga>=0 AND harga<=9999999999999.99 AND scale(harga)<=2),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),sumber_akar uuid,sumber_revisi integer,sumber_item uuid,
 FOREIGN KEY(perusahaan_id,sumber_akar,sumber_revisi,sumber_item)REFERENCES lajur.item_penawaran43(perusahaan_id,akar_id,revisi,id),
 CHECK((sumber_akar IS NULL AND sumber_revisi IS NULL AND sumber_item IS NULL)OR(sumber_akar IS NOT NULL AND sumber_revisi IS NOT NULL AND sumber_item IS NOT NULL)),
 PRIMARY KEY(perusahaan_id,akar_id,revisi,id),
 UNIQUE(perusahaan_id,akar_id,revisi,urutan),
 FOREIGN KEY(perusahaan_id,akar_id,revisi)REFERENCES lajur.versi_pemesanan44(perusahaan_id,akar_id,revisi),
 FOREIGN KEY(perusahaan_id,produk_id)REFERENCES lajur.produk(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,satuan)REFERENCES lajur.satuan(perusahaan_id,kode)
);
CREATE INDEX daftar_pemesanan44 ON lajur.versi_pemesanan44(perusahaan_id,tanggal DESC,akar_id,revisi DESC);
DO $scope$
DECLARE n text;
BEGIN
 FOREACH n IN ARRAY ARRAY['nomor_pemesanan44','pemesanan44','versi_pemesanan44','item_pemesanan44'] LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor',n);
 END LOOP;
 FOREACH n IN ARRAY ARRAY['pemesanan44','versi_pemesanan44','item_pemesanan44'] LOOP
  EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  EXECUTE format('GRANT SELECT ON lajur.%I TO lajur_pilot_a,lajur_pilot_b',n);
 END LOOP;
END $scope$;

CREATE FUNCTION lajur._konteks_pemesanan44() RETURNS TABLE(perusahaan_id uuid,pengguna_id uuid,prinsipal_oid oid)
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT perusahaan_id,pengguna_id,prinsipal_oid FROM lajur._konteks_penawaran43()
$$;
REVOKE ALL ON FUNCTION lajur._konteks_pemesanan44() FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_pemesanan44(t uuid,p jsonb,lama jsonb,p_asal uuid) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE q lajur.versi_penawaran43%ROWTYPE;source jsonb;snap jsonb;
BEGIN
 IF lama IS NOT NULL THEN
  IF nullif(lama->'asal_penawaran'->>'id','')::uuid IS DISTINCT FROM p_asal THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Asal penawaran tidak boleh diganti';END IF;
  source:=lama->'asal_penawaran';
 ELSIF p_asal IS NOT NULL THEN
  SELECT * INTO q FROM lajur.versi_penawaran43 WHERE(perusahaan_id,id)=(t,p_asal);
  IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Penawaran sumber tidak tersedia di perusahaan ini';END IF;
  PERFORM pg_advisory_xact_lock(hashtextextended('lajur/penawaran43/'||t::text||q.akar_id::text,0));
  IF q.status<>'diterima' OR EXISTS(SELECT FROM lajur.versi_penawaran43 v WHERE(v.perusahaan_id,v.akar_id)=(t,q.akar_id)AND v.revisi>q.revisi) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan versi penawaran terbaru yang diterima pelanggan';END IF;
  IF p->>'pelanggan'<>q.snapshot->'isian'->>'pelanggan' THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pelanggan harus sesuai dengan penawaran sumber';END IF;
  source:=jsonb_build_object('id',q.id,'akar',q.akar_id,'revisi',q.revisi,'nomor',(SELECT nomor FROM lajur.penawaran43 WHERE(perusahaan_id,id)=(t,q.akar_id)),'snapshot',q.snapshot,'fingerprint',encode(sha256(convert_to(q.snapshot::text,'UTF8')),'hex'));
 END IF;
 IF source IS NOT NULL AND p->>'pelanggan'IS DISTINCT FROM source->'snapshot'->'isian'->>'pelanggan' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pelanggan harus sesuai dengan penawaran sumber';END IF;
 snap:=lajur._snapshot_penawaran43(t,p,coalesce(lama,source->'snapshot'));
 RETURN snap||jsonb_build_object('asal_penawaran',source,'versi_kontrak',44);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_pemesanan44(uuid,jsonb,jsonb,uuid) FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_pemesanan44(p_akar uuid,p_revisi integer,p_raw jsonb,p_asal uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;isi jsonb;s lajur.versi_pemesanan44%ROWTYPE;snap jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF p_akar IS NULL OR p_revisi IS NULL OR p_revisi NOT BETWEEN 0 AND 2147483646 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau revisi Pemesanan tidak sah';END IF;
 isi:=lajur._isian_penawaran43(p_raw);
 SELECT * INTO s FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY revisi DESC LIMIT 1;
 IF coalesce(s.revisi,0)<>p_revisi OR s.status='dihapus' THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemesanan berubah; buka versi terbaru';END IF;
 snap:=lajur._snapshot_pemesanan44(t,isi,s.snapshot,p_asal);
 RETURN jsonb_build_object('akar',p_akar,'basis_revisi',p_revisi,'snapshot',snap,
  'fingerprint',encode(sha256(convert_to(snap::text,'UTF8')),'hex'));
END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_pemesanan44(uuid,integer,jsonb,uuid) FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.pratinjau_pemesanan44(uuid,integer,jsonb,uuid) TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.simpan_pemesanan44(p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_status text,p_raw jsonb,p_fingerprint text,p_asal uuid) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;isi jsonb;body jsonb;known lajur.versi_pemesanan44%ROWTYPE;s lajur.versi_pemesanan44%ROWTYPE;
 snap jsonb;event uuid:=gen_random_uuid();yr integer;seq bigint;v_nomor text;item jsonb;raw_item jsonb;n integer:=0;
BEGIN
 PERFORM lajur.awal_manufaktur28();
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF p_akar IS NULL OR p_key IS NULL OR p_revisi IS NULL OR p_revisi NOT BETWEEN 0 AND 2147483646
 OR p_aksi IS NULL OR p_aksi NOT IN('buat','ubah','hapus') OR p_status IS NULL
 OR p_status NOT IN('open','dihapus')
 OR(p_aksi='hapus')IS DISTINCT FROM(p_status='dihapus') OR p_fingerprint IS NULL OR p_fingerprint!~'^[0-9a-f]{64}$' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, status atau ringkasan Pemesanan tidak sah';END IF;
 isi:=lajur._isian_penawaran43(p_raw);
 body:=jsonb_build_object('akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'status',p_status,'isian',isi,'fingerprint',p_fingerprint,'asal_penawaran',p_asal);
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/pemesanan44/'||t::text||p_akar::text,0));
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/pemesanan44-key/'||t::text||p_key::text,0));
 SELECT * INTO known FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(known.akar_id,known.basis_revisi,known.aksi,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)
  IS DISTINCT FROM(p_akar,p_revisi,p_aksi,body,a,session_user::name,role_id) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan untuk tindakan atau isian lain';END IF;
  RETURN known.id;
 END IF;
 SELECT * INTO s FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY revisi DESC LIMIT 1;
 IF coalesce(s.revisi,0)<>p_revisi OR s.status='dihapus' OR(p_aksi='buat')IS DISTINCT FROM(p_revisi=0) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemesanan berubah atau sudah dihapus; buka versi terbaru';END IF;
 IF p_aksi='hapus' AND isi IS DISTINCT FROM s.snapshot->'isian' THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Isian berbeda dari versi yang akan ditandai atau dihapus';END IF;
 IF p_aksi='hapus' THEN snap:=s.snapshot;
 ELSE snap:=lajur._snapshot_pemesanan44(t,isi,s.snapshot,p_asal);
 END IF;
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fingerprint THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ringkasan berubah; periksa kembali dampak Pemesanan sebelum menyimpan';END IF;
 IF p_aksi<>'buat' AND p_asal IS DISTINCT FROM(SELECT asal_penawaran FROM lajur.pemesanan44 WHERE(perusahaan_id,id)=(t,p_akar)) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Asal penawaran tidak boleh diganti';END IF;
 IF p_aksi='buat' THEN
  yr:=extract(year FROM(isi->>'tanggal')::date)::integer;
  INSERT INTO lajur.nomor_pemesanan44 AS c VALUES(t,yr,1)
   ON CONFLICT(perusahaan_id,tahun)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO seq;
  v_nomor:='PS-'||lpad(yr::text,4,'0')||'-'||lpad(seq::text,greatest(6,length(seq::text)),'0');
  INSERT INTO lajur.pemesanan44 VALUES(t,p_akar,yr,seq,v_nomor,p_asal);
 END IF;
 INSERT INTO lajur.versi_pemesanan44(perusahaan_id,akar_id,revisi,id,asal_id,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,
  aksi,basis_revisi,status,pelanggan_id,tanggal,jatuh_tempo,total_minor,payload,snapshot)
 VALUES(t,p_akar,p_revisi+1,event,s.id,p_key,a,session_user,role_id,p_aksi,p_revisi,p_status,
  (isi->>'pelanggan')::uuid,(isi->>'tanggal')::date,nullif(isi->>'jatuh_tempo','')::date,(snap->>'total_minor')::numeric,body,snap);
 FOR item IN SELECT value FROM jsonb_array_elements(snap->'item') LOOP
  n:=n+1;SELECT value INTO STRICT raw_item FROM jsonb_array_elements(isi->'item') WHERE value->>'id'=item->>'id';
  INSERT INTO lajur.item_pemesanan44(perusahaan_id,akar_id,revisi,id,urutan,produk_id,satuan,jumlah,harga,snapshot,sumber_akar,sumber_revisi,sumber_item)
  VALUES(t,p_akar,p_revisi+1,(item->>'id')::uuid,n,(raw_item->>'produk')::uuid,raw_item->>'satuan',
   (raw_item->>'jumlah')::numeric,(raw_item->>'harga')::numeric,item,
   CASE WHEN EXISTS(SELECT FROM lajur.item_penawaran43 q JOIN lajur.versi_penawaran43 v ON(v.perusahaan_id,v.akar_id,v.revisi)=(q.perusahaan_id,q.akar_id,q.revisi) WHERE(v.perusahaan_id,v.id,q.id,q.produk_id,q.satuan)=(t,p_asal,(item->>'id')::uuid,(raw_item->>'produk')::uuid,raw_item->>'satuan'))THEN(snap->'asal_penawaran'->>'akar')::uuid END,
   CASE WHEN EXISTS(SELECT FROM jsonb_array_elements(coalesce(snap->'asal_penawaran'->'snapshot'->'isian'->'item','[]'))q WHERE q->>'id'=item->>'id'AND q->>'produk'=raw_item->>'produk'AND q->>'satuan'=raw_item->>'satuan')THEN(snap->'asal_penawaran'->>'revisi')::integer END,
   CASE WHEN EXISTS(SELECT FROM jsonb_array_elements(coalesce(snap->'asal_penawaran'->'snapshot'->'isian'->'item','[]'))q WHERE q->>'id'=item->>'id'AND q->>'produk'=raw_item->>'produk'AND q->>'satuan'=raw_item->>'satuan')THEN(item->>'id')::uuid END);
 END LOOP;
 RETURN event;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_pemesanan44(uuid,integer,uuid,text,text,jsonb,text,uuid) FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.simpan_pemesanan44(uuid,integer,uuid,text,text,jsonb,text,uuid) TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.jaga_pemesanan44() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;root lajur.pemesanan44%ROWTYPE;previous lajur.versi_pemesanan44%ROWTYPE;n bigint;sum_minor numeric;
BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 SELECT * INTO STRICT root FROM lajur.pemesanan44 WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.akar_id);
 IF(NEW.perusahaan_id,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid,NEW.waktu)
 IS DISTINCT FROM(t,a,session_user::name,role_id,CURRENT_TIMESTAMP)
 OR NEW.payload->'isian'IS DISTINCT FROM NEW.snapshot->'isian'
 OR nullif(NEW.payload->>'asal_penawaran','')::uuid IS DISTINCT FROM root.asal_penawaran
 OR nullif(NEW.snapshot->'asal_penawaran'->>'id','')::uuid IS DISTINCT FROM root.asal_penawaran
 OR NEW.payload->>'akar'IS DISTINCT FROM NEW.akar_id::text
 OR(NEW.payload->>'basis_revisi')::integer IS DISTINCT FROM NEW.basis_revisi
 OR NEW.payload->>'aksi'IS DISTINCT FROM NEW.aksi OR NEW.payload->>'status'IS DISTINCT FROM NEW.status
 OR NEW.payload->>'fingerprint'IS DISTINCT FROM encode(sha256(convert_to(NEW.snapshot::text,'UTF8')),'hex')
 OR NEW.total_minor IS DISTINCT FROM(NEW.snapshot->>'total_minor')::numeric
 OR NEW.total_minor IS DISTINCT FROM((NEW.snapshot->>'neto_minor')::numeric+(NEW.snapshot->>'ppn_minor')::numeric)
 OR(NEW.pelanggan_id,NEW.tanggal,NEW.jatuh_tempo)IS DISTINCT FROM((NEW.snapshot->'isian'->>'pelanggan')::uuid,
  (NEW.snapshot->'isian'->>'tanggal')::date,nullif(NEW.snapshot->'isian'->>'jatuh_tempo','')::date) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti identitas atau ringkasan Pemesanan tidak sesuai';END IF;
 IF NEW.revisi=1 THEN
  IF NEW.asal_id IS NOT NULL OR root.tahun<>extract(year FROM NEW.tanggal)::integer THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti awal dan tahun nomor Pemesanan tidak sesuai';END IF;
 ELSE
  SELECT * INTO STRICT previous FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,akar_id,revisi)=(NEW.perusahaan_id,NEW.akar_id,NEW.revisi-1);
  IF NEW.asal_id IS DISTINCT FROM previous.id OR previous.status='dihapus' THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rantai revisi Pemesanan tidak sesuai';END IF;
 END IF;
 IF root.nomor<>'PS-'||lpad(root.tahun::text,4,'0')||'-'||lpad(root.urutan::text,greatest(6,length(root.urutan::text)),'0')
 OR NOT EXISTS(SELECT FROM lajur.nomor_pemesanan44 WHERE(perusahaan_id,tahun)=(root.perusahaan_id,root.tahun) AND terakhir>=root.urutan) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti nomor Pemesanan tidak sesuai';END IF;
 SELECT count(*),coalesce(sum((i.snapshot->>'total_minor')::numeric),0) INTO n,sum_minor FROM lajur.item_pemesanan44 i
 WHERE(i.perusahaan_id,i.akar_id,i.revisi)=(NEW.perusahaan_id,NEW.akar_id,NEW.revisi);
 IF n<>jsonb_array_length(NEW.snapshot->'item') OR n<>jsonb_array_length(NEW.snapshot->'isian'->'item') OR sum_minor<>NEW.total_minor THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rincian dan total Pemesanan tidak sesuai';END IF;
 IF EXISTS(SELECT FROM jsonb_array_elements(NEW.snapshot->'item')WITH ORDINALITY x(v,k)
  LEFT JOIN lajur.item_pemesanan44 i ON(i.perusahaan_id,i.akar_id,i.revisi,i.id)=(NEW.perusahaan_id,NEW.akar_id,NEW.revisi,(x.v->>'id')::uuid)
  LEFT JOIN LATERAL(SELECT value r FROM jsonb_array_elements(NEW.snapshot->'isian'->'item')WHERE value->>'id'=x.v->>'id')raw ON true
  WHERE i.id IS NULL OR i.urutan<>x.k OR i.snapshot IS DISTINCT FROM x.v OR raw.r IS NULL
  OR(i.produk_id,i.satuan,i.jumlah,i.harga)IS DISTINCT FROM((raw.r->>'produk')::uuid,raw.r->>'satuan',(raw.r->>'jumlah')::numeric,(raw.r->>'harga')::numeric)) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti setiap baris Pemesanan tidak sesuai';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_pemesanan44() FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER bukti_pemesanan44 AFTER INSERT ON lajur.versi_pemesanan44 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_pemesanan44();
-- Registry and installer remain closed until exact source, PG and recovery QA pass.

CREATE FUNCTION lajur.registri_pemesanan44() RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0044_pemesanan'
$$;
REVOKE ALL ON FUNCTION lajur.registri_pemesanan44() FROM PUBLIC,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.registri_pemesanan44() TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
