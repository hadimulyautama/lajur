-- Customer advances before invoicing. Canonical posting/reversal/number engines
-- remain shared. No tax instructions, allocations, refunds or goods event here.
CREATE TABLE lajur.nomor_dp_pemesanan45(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),
 terakhir bigint NOT NULL CHECK(terakhir>0),PRIMARY KEY(perusahaan_id,tahun)
);
CREATE TABLE lajur.dp_pemesanan45(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,pesanan_id uuid NOT NULL,sumber_id uuid NOT NULL,pelanggan_id uuid NOT NULL,
 tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),urutan bigint NOT NULL CHECK(urutan>0),nomor text NOT NULL,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,tahun,urutan),UNIQUE(perusahaan_id,nomor),
 FOREIGN KEY(perusahaan_id,pesanan_id)REFERENCES lajur.pemesanan44(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,sumber_id)REFERENCES lajur.versi_pemesanan44(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pelanggan_id)REFERENCES lajur.kontak(perusahaan_id,id)
);
CREATE TABLE lajur.versi_dp_pemesanan45(
 perusahaan_id uuid NOT NULL,akar_id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi>0),id uuid NOT NULL,asal_id uuid,
 pesanan_id uuid NOT NULL,sumber_id uuid NOT NULL,basis_order integer NOT NULL CHECK(basis_order>0),
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,aksi text NOT NULL CHECK(aksi IN('terima','ubah','hapus')),
 tanggal date NOT NULL CHECK(tanggal BETWEEN '0001-01-01'::date AND '9999-12-31'::date),
 akun_kas text NOT NULL,akun_uang_muka text NOT NULL,jumlah_minor bigint NOT NULL CHECK(jumlah_minor BETWEEN 0 AND 100000000000000),
 referensi text NOT NULL CHECK(length(referensi)<=160 AND referensi=btrim(referensi) AND referensi!~'[[:cntrl:]]'),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 jurnal_id uuid,pembalik_id uuid,
 PRIMARY KEY(perusahaan_id,akar_id,revisi),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),
 UNIQUE(perusahaan_id,jurnal_id),UNIQUE(perusahaan_id,pembalik_id),UNIQUE(perusahaan_id,asal_id),
 FOREIGN KEY(perusahaan_id,akar_id)REFERENCES lajur.dp_pemesanan45(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.versi_dp_pemesanan45(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pesanan_id)REFERENCES lajur.pemesanan44(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,sumber_id)REFERENCES lajur.versi_pemesanan44(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_kas)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_uang_muka)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 FOREIGN KEY(pembalik_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK(akun_kas<>akun_uang_muka),CHECK((aksi='terima')=(revisi=1)),CHECK((aksi='terima')=(asal_id IS NULL)),
 CHECK((aksi='terima')=(pembalik_id IS NULL)),CHECK((aksi='hapus')=(jumlah_minor=0)),CHECK((aksi='hapus')=(jurnal_id IS NULL)),
 CHECK(jurnal_id IS DISTINCT FROM pembalik_id OR jurnal_id IS NULL)
);
CREATE INDEX dp_pesanan45 ON lajur.versi_dp_pemesanan45(perusahaan_id,pesanan_id,akar_id,revisi DESC);
CREATE TABLE lajur.reservasi_dp_pemesanan45(
 perusahaan_id uuid NOT NULL,permintaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,kaki text NOT NULL CHECK(kaki IN('induk','catat','balik','ganti')),
 jurnal_id uuid,PRIMARY KEY(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,peristiwa_id,kaki),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.versi_dp_pemesanan45(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),CHECK((kaki='induk')=(jurnal_id IS NULL))
);
DO $scope$
DECLARE n text;
BEGIN
 FOREACH n IN ARRAY ARRAY['nomor_dp_pemesanan45','dp_pemesanan45','versi_dp_pemesanan45','reservasi_dp_pemesanan45']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor',n);
 END LOOP;
 FOREACH n IN ARRAY ARRAY['dp_pemesanan45','versi_dp_pemesanan45','reservasi_dp_pemesanan45']LOOP
  EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  EXECUTE format('GRANT SELECT ON lajur.%I TO lajur_pilot_a,lajur_pilot_b',n);
 END LOOP;
END $scope$;

CREATE FUNCTION lajur._isian_dp_pemesanan45(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE k text;hari date;j numeric;
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object' OR NOT(p?&ARRAY['tanggal','rekening','akun_uang_muka','jumlah','referensi'])
 OR p-ARRAY['tanggal','rekening','akun_uang_muka','jumlah','referensi']::text[]<>'{}'::jsonb OR octet_length(p::text)>2048 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa kelengkapan isian DP';END IF;
 FOREACH k IN ARRAY ARRAY['tanggal','rekening','akun_uang_muka','jumlah','referensi']LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'string' OR(p->>k)~'[[:cntrl:]]' OR(p->>k)~U&'[\007F-\009F]' THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom DP harus berupa teks yang sah';END IF;
 END LOOP;
 IF p->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$' OR p->>'jumlah'!~'^[0-9]{1,13}([.][0-9]{1,2})?$'
 OR length(btrim(p->>'rekening'))NOT BETWEEN 1 AND 24 OR length(btrim(p->>'akun_uang_muka'))NOT BETWEEN 1 AND 24 OR length(p->>'referensi')>160 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tanggal, rekening, dan nominal DP positif (maksimal dua desimal)';END IF;
 hari:=(p->>'tanggal')::date;j:=(p->>'jumlah')::numeric;
 IF hari NOT BETWEEN '0001-01-01'::date AND '9999-12-31'::date OR j<=0 OR j*100>100000000000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau nominal DP di luar batas';END IF;
 RETURN jsonb_build_object('tanggal',to_char(hari,'YYYY-MM-DD'),'rekening',btrim(p->>'rekening'),'akun_uang_muka',btrim(p->>'akun_uang_muka'),
 'jumlah',trim_scale(j)::text,'referensi',btrim(p->>'referensi'));
END $$;

CREATE FUNCTION lajur._tanpa_pajak_dp45(s jsonb)RETURNS boolean
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT coalesce(jsonb_typeof(s->'isian'->'harga_termasuk_pajak')='boolean' AND s->'isian'->'harga_termasuk_pajak'='false'::jsonb
 AND jsonb_typeof(s->'isian'->'item')='array' AND jsonb_typeof(s->'item')='array'
 AND jsonb_array_length(s->'item')>0 AND jsonb_array_length(s->'item')=jsonb_array_length(s->'isian'->'item')
 AND s->'ppn_minor'='0'::jsonb AND NOT EXISTS(SELECT FROM jsonb_array_elements(s->'isian'->'item')x WHERE x->'versi_ppn'IS DISTINCT FROM'""'::jsonb)
 AND NOT EXISTS(SELECT FROM jsonb_array_elements(s->'item')x WHERE x->'pajak'IS DISTINCT FROM'null'::jsonb),false)
$$;

CREATE FUNCTION lajur._saldo_dp_pemesanan45(t uuid,p_pesanan uuid,p_kecuali uuid DEFAULT NULL)RETURNS numeric
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT coalesce(sum(v.jumlah_minor),0)FROM lajur.versi_dp_pemesanan45 v WHERE(v.perusahaan_id,v.pesanan_id)=(t,p_pesanan)
 AND v.id IS DISTINCT FROM p_kecuali AND NOT EXISTS(SELECT FROM lajur.versi_dp_pemesanan45 n
 WHERE(n.perusahaan_id,n.akar_id)=(v.perusahaan_id,v.akar_id)AND n.revisi>v.revisi AND n.id IS DISTINCT FROM p_kecuali)
$$;

CREATE FUNCTION lajur._jaga_pesanan_dp45(t uuid,p_pesanan uuid,p_snapshot jsonb,p_aksi text)RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE n numeric;customer uuid;
BEGIN
 SELECT pelanggan_id INTO customer FROM lajur.dp_pemesanan45 WHERE(perusahaan_id,pesanan_id)=(t,p_pesanan)ORDER BY tahun,urutan LIMIT 1;
 IF NOT FOUND THEN RETURN;END IF;
 n:=lajur._saldo_dp_pemesanan45(t,p_pesanan);
 IF(p_snapshot->'isian'->>'pelanggan')::uuid IS DISTINCT FROM customer THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pelanggan tidak boleh diganti setelah pesanan memiliki riwayat DP';END IF;
 IF p_aksi='hapus' AND n>0 THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan masih memiliki DP. Penyelesaian uang muka harus dilakukan terpisah; Hapus pesanan tidak mengembalikan dana';END IF;
 IF(p_snapshot->>'total_minor')::numeric<n THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Nilai pesanan tidak boleh lebih kecil dari DP yang masih tercatat';END IF;
 IF NOT lajur._tanpa_pajak_dp45(p_snapshot)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perubahan instruksi pajak pada pesanan yang memiliki riwayat DP belum didukung';END IF;
END $$;

CREATE FUNCTION lajur._snapshot_dp_pemesanan45(t uuid,p_order uuid,p_order_revisi integer,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb,p_kecuali uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE q lajur.versi_pemesanan44%ROWTYPE;s lajur.versi_dp_pemesanan45%ROWTYPE;isi jsonb;n numeric;before_amount bigint:=0;amount bigint;hari date;
 kas jsonb;uang jsonb;periods jsonb;hist text;lines jsonb:='[]';order_number text;
BEGIN
 IF p_order IS NULL OR p_akar IS NULL OR p_order=p_akar OR p_revisi IS NULL OR p_revisi NOT BETWEEN 0 AND 2147483646
 OR p_order_revisi IS NULL OR p_order_revisi<1 OR p_aksi IS NULL OR p_aksi NOT IN('terima','ubah','hapus')
 OR(p_aksi='terima')IS DISTINCT FROM(p_revisi=0)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau tindakan DP tidak sah';END IF;
 isi:=lajur._isian_dp_pemesanan45(p_raw);hari:=(isi->>'tanggal')::date;amount:=((isi->>'jumlah')::numeric*100)::bigint;
 SELECT * INTO q FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,akar_id,revisi)=(t,p_order,p_order_revisi);
 IF NOT FOUND OR q.status='dihapus' THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan pesanan aktif yang tersedia di perusahaan ini';END IF;
 IF NOT lajur._tanpa_pajak_dp45(q.snapshot)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='DP untuk pesanan dengan instruksi pajak belum didukung. Instruksi pajak pesanan tetap disimpan';END IF;
 SELECT * INTO s FROM lajur.versi_dp_pemesanan45 WHERE(perusahaan_id,akar_id)=(t,p_akar)AND id IS DISTINCT FROM p_kecuali ORDER BY revisi DESC LIMIT 1;
 IF coalesce(s.revisi,0)<>p_revisi OR s.aksi='hapus' OR(s.id IS NOT NULL AND s.pesanan_id<>p_order)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP berubah atau sudah dihapus; buka versi terbaru';END IF;
 IF s.id IS NOT NULL THEN
  before_amount:=s.jumlah_minor;
  IF hari<>s.tanggal THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal koreksi tetap mengikuti tanggal DP asal';END IF;
  IF p_aksi='hapus'AND isi IS DISTINCT FROM s.snapshot->'isian' THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Isian berbeda dari DP yang akan dihapus';END IF;
 END IF;
 IF p_aksi='hapus'THEN amount:=0;END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods
 FROM lajur.periode WHERE perusahaan_id=t AND hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal DP asal harus berada dalam tepat satu periode terbuka';END IF;
 kas:=lajur._rekening_pembayaran27(t,isi->>'rekening','kas');uang:=lajur._rekening_pembayaran27(t,isi->>'akun_uang_muka','utang');
 IF isi->>'rekening'=isi->>'akun_uang_muka' OR EXISTS(SELECT FROM lajur.versi_pajak v JOIN lajur.pajak p ON(p.perusahaan_id,p.id)=(v.perusahaan_id,v.pajak_id)WHERE v.perusahaan_id=t AND p.arah='jual'AND v.akun=isi->>'akun_uang_muka')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun kewajiban uang muka pelanggan terpisah dari kas dan PPN';END IF;
 IF s.id IS NOT NULL THEN
  PERFORM lajur._rekening_pembayaran27(t,s.akun_kas,'kas');PERFORM lajur._rekening_pembayaran27(t,s.akun_uang_muka,'utang');
  lines:=jsonb_build_array(jsonb_build_object('akun',s.akun_kas,'nama',s.snapshot->'sesudah'->>'rekening_nama','debit',0,'kredit',s.jumlah_minor),
   jsonb_build_object('akun',s.akun_uang_muka,'nama',s.snapshot->'sesudah'->>'akun_uang_muka_nama','debit',s.jumlah_minor,'kredit',0));
 END IF;
 IF amount>0 THEN lines:=lines||jsonb_build_array(jsonb_build_object('akun',isi->>'rekening','nama',kas->>'nama','debit',amount,'kredit',0),
  jsonb_build_object('akun',isi->>'akun_uang_muka','nama',uang->>'nama','debit',0,'kredit',amount));END IF;
 n:=lajur._saldo_dp_pemesanan45(t,p_order,p_kecuali);
 IF n<before_amount OR n-before_amount+amount>(q.snapshot->>'total_minor')::numeric THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah DP melebihi sisa nilai pesanan';END IF;
 SELECT encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(id,revisi,jumlah_minor)ORDER BY akar_id,revisi),'[]')::text,'UTF8')),'hex')INTO hist
 FROM lajur.versi_dp_pemesanan45 WHERE(perusahaan_id,pesanan_id)=(t,p_order)AND id IS DISTINCT FROM p_kecuali;
 SELECT nomor INTO STRICT order_number FROM lajur.pemesanan44 WHERE(perusahaan_id,id)=(t,p_order);
 RETURN jsonb_build_object('versi_kontrak',45,'isian',isi,'pesanan',jsonb_build_object('id',p_order,'sumber_id',q.id,'nomor',order_number,'revisi',q.revisi,'pelanggan',q.snapshot->'pelanggan','total_minor',q.total_minor),
 'sebelum',jsonb_build_object('jumlah_minor',before_amount,'total_dp_minor',n,'rekening_nama',s.snapshot->'sesudah'->>'rekening_nama','akun_uang_muka_nama',s.snapshot->'sesudah'->>'akun_uang_muka_nama'),
 'sesudah',jsonb_build_object('jumlah_minor',amount,'total_dp_minor',n-before_amount+amount,'sisa_minor',q.total_minor-n+before_amount-amount,'rekening_nama',kas->>'nama','akun_uang_muka_nama',uang->>'nama'),
 'jurnal',lines,'periode',periods,'histori_sha256',hist);
END $$;

CREATE FUNCTION lajur.pratinjau_dp_pemesanan45(p_order uuid,p_order_revisi integer,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;oid_role oid;snap jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,oid_role FROM lajur._konteks_pemesanan44();
 IF NOT EXISTS(SELECT FROM lajur.versi_pemesanan44 v WHERE(v.perusahaan_id,v.akar_id,v.revisi)=(t,p_order,p_order_revisi)
 AND NOT EXISTS(SELECT FROM lajur.versi_pemesanan44 n WHERE(n.perusahaan_id,n.akar_id)=(t,p_order)AND n.revisi>v.revisi))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan berubah; buka versi terbaru';END IF;
 snap:=lajur._snapshot_dp_pemesanan45(t,p_order,p_order_revisi,p_akar,p_revisi,p_aksi,p_raw);
 RETURN jsonb_build_object('snapshot',snap,'fingerprint',encode(sha256(convert_to(snap::text,'UTF8')),'hex'));
END $$;

CREATE FUNCTION lajur._kunci_dp_pemesanan45(t uuid,p uuid,k text)RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur/dp-pemesanan45/'||t::text||'/'||p::text||'/'||k)::uuid
$$;

CREATE FUNCTION lajur.simpan_dp_pemesanan45(p_order uuid,p_order_revisi integer,p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb,p_fingerprint text)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;isi jsonb;body jsonb;snap jsonb;known lajur.versi_dp_pemesanan45%ROWTYPE;s lajur.versi_dp_pemesanan45%ROWTYPE;
 keys uuid[];kcat uuid;kbal uuid;kganti uuid;event uuid:=gen_random_uuid();posted uuid;mirror uuid;yr integer;seq bigint;v_nomor text;note text;q lajur.versi_pemesanan44%ROWTYPE;
BEGIN
 PERFORM lajur.awal_manufaktur28();
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF p_key IS NULL OR p_key IN(p_order,p_akar)OR p_fingerprint IS NULL OR p_fingerprint!~'^[0-9a-f]{64}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan atau ringkasan DP belum lengkap';END IF;
 isi:=lajur._isian_dp_pemesanan45(p_raw);
 body:=jsonb_build_object('pesanan',p_order,'basis_order',p_order_revisi,'akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'isian',isi,'fingerprint',p_fingerprint);
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/pemesanan44/'||t::text||p_order::text,0));
 SELECT * INTO known FROM lajur.versi_dp_pemesanan45 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(known.akar_id,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)
  IS DISTINCT FROM(p_akar,body,a,session_user::name,role_id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan DP sudah dipakai untuk tindakan atau isian lain';END IF;
  RETURN known.id;
 END IF;
 kcat:=lajur._kunci_dp_pemesanan45(t,p_key,'catat');kbal:=lajur._kunci_dp_pemesanan45(t,p_key,'balik');kganti:=lajur._kunci_dp_pemesanan45(t,p_key,'ganti');
 keys:=CASE p_aksi WHEN'terima'THEN ARRAY[p_key,kcat]WHEN'ubah'THEN ARRAY[p_key,kbal,kganti]WHEN'hapus'THEN ARRAY[p_key,kbal]END;
 IF keys IS NULL OR cardinality(keys)<>(SELECT count(DISTINCT x)FROM unnest(keys)x)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci DP tidak sah';END IF;
 PERFORM lajur.kunci_request_biaya(t,keys);
 IF EXISTS(SELECT FROM lajur.reservasi_dp_pemesanan45 WHERE perusahaan_id=t AND permintaan_id=ANY(keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci DP sudah digunakan';END IF;
 PERFORM lajur.validasi_request_stok26(t,keys);
 IF EXISTS(SELECT FROM lajur.jurnal WHERE perusahaan_id=t AND permintaan_id=ANY(keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci DP sudah menjadi jurnal lain';END IF;
 SELECT * INTO q FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,akar_id)=(t,p_order)ORDER BY revisi DESC LIMIT 1;
 IF q.revisi IS DISTINCT FROM p_order_revisi OR q.status='dihapus'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan berubah; buka versi terbaru';END IF;
 -- Account and period readers share the rows through commit. Posting independently
 -- validates every leg; no preview result can waive the locked writer checks.
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t AND(isi->>'tanggal')::date BETWEEN awal AND akhir ORDER BY id FOR SHARE;
 SELECT * INTO s FROM lajur.versi_dp_pemesanan45 WHERE(perusahaan_id,akar_id)=(t,p_akar)ORDER BY revisi DESC LIMIT 1;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND kode IN(isi->>'rekening',isi->>'akun_uang_muka',s.akun_kas,s.akun_uang_muka)ORDER BY kode FOR SHARE;
 snap:=lajur._snapshot_dp_pemesanan45(t,p_order,p_order_revisi,p_akar,p_revisi,p_aksi,isi);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fingerprint THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan, saldo DP, rekening atau periode berubah; periksa dampak terbaru';END IF;
 IF p_aksi='terima'THEN
  IF EXISTS(SELECT FROM lajur.dp_pemesanan45 WHERE(perusahaan_id,id)=(t,p_akar))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas DP sudah digunakan';END IF;
  yr:=extract(year FROM(isi->>'tanggal')::date)::integer;
  INSERT INTO lajur.nomor_dp_pemesanan45 AS c VALUES(t,yr,1)ON CONFLICT(perusahaan_id,tahun)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO seq;
  v_nomor:='DPJ-'||lpad(yr::text,4,'0')||'-'||lpad(seq::text,greatest(6,length(seq::text)),'0');
  INSERT INTO lajur.dp_pemesanan45 VALUES(t,p_akar,p_order,q.id,q.pelanggan_id,yr,seq,v_nomor);
 ELSE SELECT nomor INTO STRICT v_nomor FROM lajur.dp_pemesanan45 WHERE(perusahaan_id,id)=(t,p_akar);
 END IF;
 note:='DP Pemesanan · '||v_nomor;
 IF p_aksi<>'terima'THEN
  mirror:=lajur.balik_jurnal_berjejak(s.jurnal_id,gen_random_uuid(),kbal,s.tanggal,'Koreksi/Hapus '||note);
 END IF;
 IF p_aksi<>'hapus'THEN
  posted:=lajur.jurnal_biaya_terutang(t,a,CASE WHEN p_aksi='terima'THEN kcat ELSE kganti END,(isi->>'tanggal')::date,note,
   isi->>'rekening',isi->>'akun_uang_muka',(snap->'sesudah'->>'jumlah_minor')::bigint);
 END IF;
 INSERT INTO lajur.versi_dp_pemesanan45(perusahaan_id,akar_id,revisi,id,asal_id,pesanan_id,sumber_id,basis_order,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,
 aksi,tanggal,akun_kas,akun_uang_muka,jumlah_minor,referensi,payload,snapshot,jurnal_id,pembalik_id)
 VALUES(t,p_akar,p_revisi+1,event,s.id,p_order,q.id,q.revisi,p_key,a,session_user,role_id,p_aksi,(isi->>'tanggal')::date,isi->>'rekening',isi->>'akun_uang_muka',
 (snap->'sesudah'->>'jumlah_minor')::bigint,isi->>'referensi',body,snap,posted,mirror);
 INSERT INTO lajur.reservasi_dp_pemesanan45 VALUES(t,p_key,event,'induk',NULL);
 IF posted IS NOT NULL THEN INSERT INTO lajur.reservasi_dp_pemesanan45 VALUES(t,CASE WHEN p_aksi='terima'THEN kcat ELSE kganti END,event,CASE WHEN p_aksi='terima'THEN'catat'ELSE'ganti'END,posted);END IF;
 IF mirror IS NOT NULL THEN INSERT INTO lajur.reservasi_dp_pemesanan45 VALUES(t,kbal,event,'balik',mirror);END IF;
 RETURN event;
END $$;

CREATE FUNCTION lajur.jaga_dp_pemesanan45()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;h lajur.dp_pemesanan45%ROWTYPE;s lajur.versi_dp_pemesanan45%ROWTYPE;q lajur.versi_pemesanan44%ROWTYPE;
 expected jsonb;j lajur.jurnal%ROWTYPE;actual jsonb;wanted jsonb;children integer;leg record;key_expected uuid;
BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 SELECT * INTO STRICT h FROM lajur.dp_pemesanan45 WHERE(perusahaan_id,id)=(t,NEW.akar_id);
 SELECT * INTO STRICT q FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,id)=(t,NEW.sumber_id);
 IF(NEW.perusahaan_id,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid,NEW.waktu)IS DISTINCT FROM(t,a,session_user::name,role_id,CURRENT_TIMESTAMP)
 OR(h.pesanan_id,h.pelanggan_id)IS DISTINCT FROM(NEW.pesanan_id,q.pelanggan_id)
 OR(q.akar_id,q.revisi)IS DISTINCT FROM(NEW.pesanan_id,NEW.basis_order)
 OR(NEW.payload->>'pesanan',NEW.payload->>'akar',NEW.payload->>'aksi',(NEW.payload->>'basis_revisi')::integer,(NEW.payload->>'basis_order')::integer)
 IS DISTINCT FROM(NEW.pesanan_id::text,NEW.akar_id::text,NEW.aksi,NEW.revisi-1,NEW.basis_order)
 OR NEW.payload->'isian'IS DISTINCT FROM NEW.snapshot->'isian' THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas, sumber atau aktor DP tidak sesuai';END IF;
 IF NEW.revisi=1 THEN
  IF h.sumber_id<>NEW.sumber_id OR h.tahun<>extract(year FROM NEW.tanggal)::integer THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber awal atau tahun nomor DP tidak sesuai';END IF;
 ELSE
  SELECT * INTO STRICT s FROM lajur.versi_dp_pemesanan45 WHERE(perusahaan_id,akar_id,revisi)=(t,NEW.akar_id,NEW.revisi-1);
  IF NEW.asal_id IS DISTINCT FROM s.id OR s.aksi='hapus'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rantai koreksi DP tidak sesuai';END IF;
 END IF;
 expected:=lajur._snapshot_dp_pemesanan45(t,NEW.pesanan_id,NEW.basis_order,NEW.akar_id,NEW.revisi-1,NEW.aksi,NEW.payload->'isian',NEW.id);
 IF NEW.snapshot IS DISTINCT FROM expected OR NEW.payload->>'fingerprint'IS DISTINCT FROM encode(sha256(convert_to(expected::text,'UTF8')),'hex')
 OR(NEW.tanggal,NEW.akun_kas,NEW.akun_uang_muka,NEW.jumlah_minor,NEW.referensi)
 IS DISTINCT FROM((expected->'isian'->>'tanggal')::date,expected->'isian'->>'rekening',expected->'isian'->>'akun_uang_muka',(expected->'sesudah'->>'jumlah_minor')::bigint,expected->'isian'->>'referensi')
 OR h.nomor<>'DPJ-'||lpad(h.tahun::text,4,'0')||'-'||lpad(h.urutan::text,greatest(6,length(h.urutan::text)),'0')
 OR NOT EXISTS(SELECT FROM lajur.nomor_dp_pemesanan45 WHERE(perusahaan_id,tahun)=(t,h.tahun)AND terakhir>=h.urutan)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot, nominal atau nomor DP tidak sesuai';END IF;
 SELECT count(*)INTO children FROM lajur.reservasi_dp_pemesanan45 WHERE(perusahaan_id,peristiwa_id)=(t,NEW.id);
 IF children<>(CASE NEW.aksi WHEN'ubah'THEN 3 ELSE 2 END)
 OR NOT EXISTS(SELECT FROM lajur.reservasi_dp_pemesanan45 WHERE(perusahaan_id,peristiwa_id,kaki,permintaan_id)=(t,NEW.id,'induk',NEW.permintaan_id))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Reservasi permintaan DP tidak lengkap';END IF;
 FOR leg IN SELECT * FROM lajur.reservasi_dp_pemesanan45 WHERE(perusahaan_id,peristiwa_id)=(t,NEW.id)AND kaki<>'induk'LOOP
  key_expected:=lajur._kunci_dp_pemesanan45(t,NEW.permintaan_id,leg.kaki);
  IF leg.permintaan_id<>key_expected OR leg.jurnal_id IS DISTINCT FROM(CASE WHEN leg.kaki='balik'THEN NEW.pembalik_id ELSE NEW.jurnal_id END)
  OR(leg.kaki='catat')IS DISTINCT FROM(NEW.aksi='terima')OR(leg.kaki='ganti'AND NEW.aksi<>'ubah')THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kaki jurnal DP tidak sesuai';END IF;
  SELECT * INTO STRICT j FROM lajur.jurnal WHERE(perusahaan_id,id)=(t,leg.jurnal_id);
  IF(j.permintaan_id,j.diposting_oleh,j.tanggal)IS DISTINCT FROM(leg.permintaan_id,a,NEW.tanggal)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Tanggal atau aktor jurnal DP tidak sesuai';END IF;
  IF leg.kaki='balik'THEN
   SELECT jsonb_agg(jsonb_build_array(akun,kredit,debit)ORDER BY urutan)INTO wanted FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,s.jurnal_id);
  ELSE wanted:=jsonb_build_array(jsonb_build_array(NEW.akun_kas,NEW.jumlah_minor,0),jsonb_build_array(NEW.akun_uang_muka,0,NEW.jumlah_minor));END IF;
  SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit)ORDER BY urutan)INTO actual FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,j.id);
  IF actual IS DISTINCT FROM wanted THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Baris jurnal DP tidak sesuai sumber';END IF;
 END LOOP;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER bukti_dp45 AFTER INSERT ON lajur.versi_dp_pemesanan45 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_dp_pemesanan45();

CREATE FUNCTION lajur.registri_dp_pemesanan45()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0045_dp_pemesanan'
$$;
DO $acl$
DECLARE p record;
BEGIN
 FOR p IN SELECT oid::regprocedure sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname IN(
 '_isian_dp_pemesanan45','_tanpa_pajak_dp45','_saldo_dp_pemesanan45','_jaga_pesanan_dp45','_snapshot_dp_pemesanan45',
 'pratinjau_dp_pemesanan45','_kunci_dp_pemesanan45','simpan_dp_pemesanan45','jaga_dp_pemesanan45','registri_dp_pemesanan45')LOOP
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor',p.sig);
 END LOOP;
END $acl$;
GRANT EXECUTE ON FUNCTION lajur.pratinjau_dp_pemesanan45(uuid,integer,uuid,integer,text,jsonb),lajur.simpan_dp_pemesanan45(uuid,integer,uuid,integer,uuid,text,jsonb,text)TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.registri_dp_pemesanan45()TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;

DO $guard_pratinjau_pemesanan4445$
DECLARE old text;def text;replacement text;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT old,def FROM pg_proc WHERE oid=to_regprocedure('lajur.pratinjau_pemesanan44(uuid,integer,jsonb,uuid)');
 IF md5(old)<>'193fc93ea2adbd625f6157577bfdde29'THEN RAISE EXCEPTION 'Sumber prasyarat DP45 tidak sesuai';END IF;
 replacement:=$body45$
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
 PERFORM lajur._jaga_pesanan_dp45(t,p_akar,snap,'ubah');
 RETURN jsonb_build_object('akar',p_akar,'basis_revisi',p_revisi,'snapshot',snap,
  'fingerprint',encode(sha256(convert_to(snap::text,'UTF8')),'hex'));
END $body45$;
 IF strpos(def,old)=0 OR length(def)-length(replace(def,old,''))<>length(old)THEN RAISE EXCEPTION 'Body prasyarat tidak tunggal';END IF;
 EXECUTE replace(def,old,replacement);
END $guard_pratinjau_pemesanan4445$;

DO $guard_simpan_pemesanan4445$
DECLARE old text;def text;replacement text;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT old,def FROM pg_proc WHERE oid=to_regprocedure('lajur.simpan_pemesanan44(uuid,integer,uuid,text,text,jsonb,text,uuid)');
 IF md5(old)<>'c1ba24d1eb716c11b11729928be103f9'THEN RAISE EXCEPTION 'Sumber prasyarat DP45 tidak sesuai';END IF;
 replacement:=$body45$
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
 PERFORM lajur._jaga_pesanan_dp45(t,p_akar,snap,p_aksi);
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
END $body45$;
 IF strpos(def,old)=0 OR length(def)-length(replace(def,old,''))<>length(old)THEN RAISE EXCEPTION 'Body prasyarat tidak tunggal';END IF;
 EXECUTE replace(def,old,replacement);
END $guard_simpan_pemesanan4445$;

DO $proof_order45$
DECLARE old text;def text;replacement text;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT old,def FROM pg_proc WHERE oid=to_regprocedure('lajur.jaga_pemesanan44()');
 IF md5(old)<>'622c5ee983ca0ad1dc0d0497af3e2d00'THEN RAISE EXCEPTION 'Sumber prasyarat DP45 tidak sesuai';END IF;
 replacement:=$body45$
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
 PERFORM lajur._jaga_pesanan_dp45(t,NEW.akar_id,NEW.snapshot,NEW.aksi);
 RETURN NULL;
END $body45$;
 IF strpos(def,old)=0 OR length(def)-length(replace(def,old,''))<>length(old)THEN RAISE EXCEPTION 'Body prasyarat tidak tunggal';END IF;
 EXECUTE replace(def,old,replacement);
END $proof_order45$;

DO $request_guard45$
DECLARE old text;def text;replacement text;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT old,def FROM pg_proc WHERE oid=to_regprocedure('lajur.kunci_request_biaya(uuid,uuid[])');
 IF md5(old)<>'b092292978ffcb7a48c202a04b910e58'THEN RAISE EXCEPTION 'Sumber prasyarat DP45 tidak sesuai';END IF;
 replacement:=$body45$
DECLARE h integer;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Perubahan memerlukan READ COMMITTED yang dapat menulis';END IF;
 IF p_tenant IS NULL OR p_keys IS NULL OR array_length(p_keys,1) IS NULL OR array_position(p_keys,NULL) IS NOT NULL
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan tidak tersedia';END IF;
 FOR h IN SELECT DISTINCT hashtext(p_tenant::text||'/'||x::text) n FROM unnest(p_keys) x ORDER BY n LOOP
  IF EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted AND objsubid=2 AND classid IN(7146072,7146081))
  AND NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted AND objsubid=2 AND classid=7146071
   AND objid=((h::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')
  THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci seluruh permintaan harus diambil sebelum dokumen';END IF;
 END LOOP;
 FOR h IN SELECT DISTINCT hashtext(p_tenant::text||'/'||x::text) n FROM unnest(p_keys) x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146071,h);
 END LOOP;
 PERFORM lajur.cek_kunci_hapus_biaya(p_tenant,p_keys);
 PERFORM lajur.cek_kunci_koreksi_penerimaan(p_tenant,p_keys);
 PERFORM lajur.cek_kunci_koreksi_faktur(p_tenant,p_keys);
 PERFORM lajur.cek_kunci_hapus_faktur(p_tenant,p_keys);
 PERFORM lajur.cek_kunci_saldo_awal(p_tenant,p_keys);
 PERFORM lajur.cek_kunci_transfer(p_tenant,p_keys);
 IF EXISTS(SELECT FROM lajur.reservasi_dp_pemesanan45 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh DP Pemesanan';END IF;
END $body45$;
 IF strpos(def,old)=0 OR length(def)-length(replace(def,old,''))<>length(old)THEN RAISE EXCEPTION 'Body prasyarat tidak tunggal';END IF;
 EXECUTE replace(def,old,replacement);
END $request_guard45$;

DO $posting_guard45$
DECLARE old text;def text;replacement text;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT old,def FROM pg_proc WHERE oid=to_regprocedure('lajur.posting_draf(uuid,integer,date,uuid)');
 IF md5(old)<>'b1cfba484a1a92d50ac8518995d83ce8'THEN RAISE EXCEPTION 'Sumber prasyarat DP45 tidak sesuai';END IF;
 replacement:=$body45$
DECLARE j uuid;t uuid;has_journal boolean;reserved boolean;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 SELECT EXISTS(SELECT FROM lajur.jurnal WHERE perusahaan_id=t AND permintaan_id=p_kunci),
 EXISTS(SELECT FROM lajur.reservasi_dp_pemesanan45 WHERE perusahaan_id=t AND permintaan_id=p_kunci)INTO has_journal,reserved;
 IF reserved THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh DP Pemesanan';END IF;
 IF NOT has_journal THEN
  PERFORM lajur.kunci_request_biaya(t,ARRAY[p_kunci]);
 END IF;
 j:=lajur._posting_draf_inti16_37(p_draf,p_revisi,p_tanggal,p_kunci);
 PERFORM lajur._antre_nomor_jurnal37(j);
 RETURN j;
END $body45$;
 IF strpos(def,old)=0 OR length(def)-length(replace(def,old,''))<>length(old)THEN RAISE EXCEPTION 'Body prasyarat tidak tunggal';END IF;
 EXECUTE replace(def,old,replacement);
END $posting_guard45$;

DO $number_source45$
DECLARE old text;def text;replacement text;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT old,def FROM pg_proc WHERE oid=to_regprocedure('lajur._sumber_nomor_jurnal37(uuid,uuid)');
 IF md5(old)<>'8eeb9a625b356cc1f69c950441c58105'THEN RAISE EXCEPTION 'Sumber prasyarat DP45 tidak sesuai';END IF;
 replacement:=$body45$
DECLARE n integer;
BEGIN
 SELECT count(*) INTO n FROM (
 SELECT 'DPJ'::text mesin,d.id peristiwa_id,CASE WHEN d.aksi='terima'THEN'catat'ELSE'ganti'END kaki,p.jurnal_id asal_jurnal FROM lajur.versi_dp_pemesanan45 d LEFT JOIN lajur.versi_dp_pemesanan45 p ON(p.perusahaan_id,p.id)=(d.perusahaan_id,d.asal_id)WHERE d.perusahaan_id=p_perusahaan AND d.jurnal_id=p_jurnal
 UNION ALL
 SELECT 'DPJ'::text mesin,d.id peristiwa_id,CASE WHEN d.aksi='hapus'THEN'hapus'ELSE'balik'END kaki,p.jurnal_id asal_jurnal FROM lajur.versi_dp_pemesanan45 d JOIN lajur.versi_dp_pemesanan45 p ON(p.perusahaan_id,p.id)=(d.perusahaan_id,d.asal_id)WHERE d.perusahaan_id=p_perusahaan AND d.pembalik_id=p_jurnal
 UNION ALL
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
 SELECT 'DPJ'::text mesin,d.id peristiwa_id,CASE WHEN d.aksi='terima'THEN'catat'ELSE'ganti'END kaki,p.jurnal_id asal_jurnal FROM lajur.versi_dp_pemesanan45 d LEFT JOIN lajur.versi_dp_pemesanan45 p ON(p.perusahaan_id,p.id)=(d.perusahaan_id,d.asal_id)WHERE d.perusahaan_id=p_perusahaan AND d.jurnal_id=p_jurnal
 UNION ALL
 SELECT 'DPJ'::text mesin,d.id peristiwa_id,CASE WHEN d.aksi='hapus'THEN'hapus'ELSE'balik'END kaki,p.jurnal_id asal_jurnal FROM lajur.versi_dp_pemesanan45 d JOIN lajur.versi_dp_pemesanan45 p ON(p.perusahaan_id,p.id)=(d.perusahaan_id,d.asal_id)WHERE d.perusahaan_id=p_perusahaan AND d.pembalik_id=p_jurnal
 UNION ALL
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
END $body45$;
 IF strpos(def,old)=0 OR length(def)-length(replace(def,old,''))<>length(old)THEN RAISE EXCEPTION 'Body prasyarat tidak tunggal';END IF;
 EXECUTE replace(def,old,replacement);
END $number_source45$;
