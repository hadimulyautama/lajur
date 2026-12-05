-- Commercial quotes only. No stock, GL, AR, payment or automation event.
-- Install only through the reviewed43 installer, never by applying a partial file.
CREATE TABLE lajur.nomor_penawaran43(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),
 terakhir bigint NOT NULL CHECK(terakhir>0),PRIMARY KEY(perusahaan_id,tahun)
);
CREATE TABLE lajur.penawaran43(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),
 urutan bigint NOT NULL CHECK(urutan>0),nomor text NOT NULL,PRIMARY KEY(perusahaan_id,id),
 UNIQUE(perusahaan_id,tahun,urutan),UNIQUE(perusahaan_id,nomor)
);
CREATE TABLE lajur.versi_penawaran43(
 perusahaan_id uuid NOT NULL,akar_id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi>0),id uuid NOT NULL,
 asal_id uuid,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 aksi text NOT NULL CHECK(aksi IN('buat','ubah','status','hapus')),basis_revisi integer NOT NULL CHECK(basis_revisi>=0),
 status text NOT NULL CHECK(status IN('draf','terkirim','diterima','ditolak','dihapus')),
 pelanggan_id uuid NOT NULL,tanggal date NOT NULL,jatuh_tempo date,
 total_minor numeric NOT NULL CHECK(total_minor>=0 AND total_minor<=100000000000000 AND scale(total_minor)=0),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,akar_id,revisi),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,akar_id)REFERENCES lajur.penawaran43(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.versi_penawaran43(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pelanggan_id)REFERENCES lajur.kontak(perusahaan_id,id),
 CHECK(basis_revisi=revisi-1),CHECK((aksi='buat')=(revisi=1)),CHECK((aksi='hapus')=(status='dihapus')),
 CHECK(tanggal BETWEEN '0001-01-01'::date AND '9999-12-31'::date AND(jatuh_tempo IS NULL OR(jatuh_tempo>=tanggal AND jatuh_tempo<='9999-12-31'::date)))
);
CREATE TABLE lajur.item_penawaran43(
 perusahaan_id uuid NOT NULL,akar_id uuid NOT NULL,revisi integer NOT NULL,id uuid NOT NULL,urutan integer NOT NULL CHECK(urutan BETWEEN 1 AND 40),
 produk_id uuid NOT NULL,satuan text NOT NULL,jumlah numeric NOT NULL CHECK(jumlah>0 AND jumlah<=1000000000 AND scale(jumlah)<=6),
 harga numeric NOT NULL CHECK(harga>=0 AND harga<=9999999999999.99 AND scale(harga)<=2),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),PRIMARY KEY(perusahaan_id,akar_id,revisi,id),
 UNIQUE(perusahaan_id,akar_id,revisi,urutan),
 FOREIGN KEY(perusahaan_id,akar_id,revisi)REFERENCES lajur.versi_penawaran43(perusahaan_id,akar_id,revisi),
 FOREIGN KEY(perusahaan_id,produk_id)REFERENCES lajur.produk(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,satuan)REFERENCES lajur.satuan(perusahaan_id,kode)
);
CREATE INDEX daftar_penawaran43 ON lajur.versi_penawaran43(perusahaan_id,tanggal DESC,akar_id,revisi DESC);
DO $scope$
DECLARE n text;
BEGIN
 FOREACH n IN ARRAY ARRAY['nomor_penawaran43','penawaran43','versi_penawaran43','item_penawaran43'] LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor',n);
 END LOOP;
 FOREACH n IN ARRAY ARRAY['penawaran43','versi_penawaran43','item_penawaran43'] LOOP
  EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  EXECUTE format('GRANT SELECT ON lajur.%I TO lajur_pilot_a,lajur_pilot_b',n);
 END LOOP;
END $scope$;

CREATE FUNCTION lajur._isian_penawaran43(p jsonb) RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE r jsonb;rows jsonb:='[]';k text;q numeric;h numeric;d numeric;v text;hari date;tempo date;keys uuid[]:='{}';line_id uuid;
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object' OR NOT(p?&ARRAY['pelanggan','tanggal','jatuh_tempo','termin','referensi','harga_termasuk_pajak','pesan','item'])
 OR p-ARRAY['pelanggan','tanggal','jatuh_tempo','termin','referensi','harga_termasuk_pajak','pesan','item']::text[]<>'{}'::jsonb
 OR octet_length(p::text)>65536 OR jsonb_typeof(p->'harga_termasuk_pajak')IS DISTINCT FROM'boolean'
 OR jsonb_typeof(p->'item')IS DISTINCT FROM'array' OR jsonb_array_length(p->'item')NOT BETWEEN 1 AND 40 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa kelengkapan Penawaran (1 sampai40 produk)';END IF;
 FOREACH k IN ARRAY ARRAY['pelanggan','tanggal','jatuh_tempo','termin','referensi','pesan'] LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'string' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom Penawaran harus berupa teks yang sah';END IF;
 END LOOP;
 IF p->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$' OR(p->>'jatuh_tempo'<>'' AND p->>'jatuh_tempo'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$') THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal Penawaran tidak sah';END IF;
 hari:=(p->>'tanggal')::date;tempo:=nullif(p->>'jatuh_tempo','')::date;
 IF hari NOT BETWEEN '0001-01-01'::date AND '9999-12-31'::date OR(tempo IS NOT NULL AND(tempo<hari OR tempo>'9999-12-31'::date)) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tanggal dan jatuh tempo Penawaran';END IF;
 IF length(p->>'termin')>80 OR length(p->>'referensi')>160 OR length(p->>'pesan')>2000
 OR(p->>'termin')~'[[:cntrl:]]' OR(p->>'referensi')~'[[:cntrl:]]'
 OR regexp_replace(p->>'pesan',E'[\\n\\r\\t]','','g')~'[[:cntrl:]]' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa termin, referensi atau pesan Penawaran';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(p->'item') LOOP
  IF jsonb_typeof(r)IS DISTINCT FROM'object' OR NOT(r?&ARRAY['id','produk','produk_revisi','deskripsi','jumlah','satuan','harga','diskon_jenis','diskon','versi_ppn'])
  OR r-ARRAY['id','produk','produk_revisi','deskripsi','jumlah','satuan','harga','diskon_jenis','diskon','versi_ppn']::text[]<>'{}'::jsonb
  OR EXISTS(SELECT FROM jsonb_each(r)x WHERE jsonb_typeof(x.value)<>'string') THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom rincian Penawaran tidak lengkap';END IF;
  IF r->>'produk_revisi'!~'^[1-9][0-9]{0,8}$' OR r->>'jumlah'!~'^[0-9]{1,16}([.][0-9]{1,6})?$'
  OR r->>'harga'!~'^[0-9]{1,16}([.][0-9]{1,2})?$' OR r->>'diskon'!~'^[0-9]{1,16}([.][0-9]{1,2})?$'
  OR r->>'diskon_jenis'NOT IN('persen','nominal') OR r->>'satuan'!~'^[a-z0-9][a-z0-9_-]{0,23}$'
  OR length(r->>'deskripsi')>1000 OR regexp_replace(r->>'deskripsi',E'[\\n\\r\\t]','','g')~'[[:cntrl:]]' THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa jumlah, satuan, harga, diskon atau deskripsi produk';END IF;
  q:=(r->>'jumlah')::numeric;h:=(r->>'harga')::numeric;d:=(r->>'diskon')::numeric;line_id:=(r->>'id')::uuid;
  IF q<=0 OR q>1000000000 OR h>9999999999999.99 OR d>9999999999999.99 OR(r->>'diskon_jenis'='persen' AND d>100) OR line_id=ANY(keys) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah, harga, diskon atau identitas baris di luar batas';END IF;
  keys:=array_append(keys,line_id);
  rows:=rows||jsonb_build_array(r||jsonb_build_object('id',line_id,'produk',(r->>'produk')::uuid,
   'jumlah',trim_scale(q)::text,'harga',trim_scale(h)::text,'diskon',trim_scale(d)::text,
   'versi_ppn',coalesce(nullif(r->>'versi_ppn','')::uuid::text,''),
   'deskripsi',btrim(replace(replace(r->>'deskripsi',E'\r\n',E'\n'),E'\r',E'\n'),E' \n\t')));
 END LOOP;
 RETURN p||jsonb_build_object('pelanggan',(p->>'pelanggan')::uuid,'tanggal',to_char(hari,'YYYY-MM-DD'),'jatuh_tempo',CASE WHEN tempo IS NULL THEN '' ELSE to_char(tempo,'YYYY-MM-DD') END,
  'termin',btrim(p->>'termin'),'referensi',btrim(p->>'referensi'),
  'pesan',btrim(replace(replace(p->>'pesan',E'\r\n',E'\n'),E'\r',E'\n'),E' \n\t'),'item',rows);
END $$;
REVOKE ALL ON FUNCTION lajur._isian_penawaran43(jsonb) FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_penawaran43(t uuid,p jsonb,lama jsonb) RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE r jsonb;prior jsonb;prior_raw jsonb;master jsonb;customer jsonb;c lajur.kontak%ROWTYPE;product lajur.produk%ROWTYPE;unit lajur.satuan%ROWTYPE;
 rs numeric;rd numeric;gross numeric;discount numeric;amount numeric;tax record;items jsonb:='[]';base numeric:=0;vat numeric:=0;key bigint;
BEGIN
 -- Catalogue rows may be share-locked, but this calculation never mutates business data.
 -- Preview and Save use this same core; Save takes a fresh transaction and revalidates.
 FOR key IN SELECT DISTINCT hashtextextended(t::text||(value->>'produk')::uuid::text,5) AS k FROM jsonb_array_elements(p->'item') ORDER BY k LOOP
  PERFORM pg_advisory_xact_lock_shared(key);
 END LOOP;
 IF lama->'isian'->>'pelanggan'=p->>'pelanggan' THEN customer:=lama->'pelanggan';
 ELSE
  SELECT * INTO c FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(p->>'pelanggan')::uuid) AND aktif AND 'pelanggan'=ANY(tipe) FOR SHARE;
  IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih pelanggan aktif perusahaan ini';END IF;
  customer:=jsonb_build_object('id',c.id,'revisi',c.revisi,'nama',c.nama,'organisasi',c.organisasi,'alamat',c.alamat,'email',c.email,'telepon',c.telepon);
 END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(p->'item') LOOP
  SELECT value INTO prior FROM jsonb_array_elements(coalesce(lama->'item','[]')) WHERE value->>'id'=r->>'id';
  SELECT value INTO prior_raw FROM jsonb_array_elements(coalesce(lama->'isian'->'item','[]')) WHERE value->>'id'=r->>'id';
  IF prior IS NOT NULL AND (prior_raw-'deskripsi')=(r-'deskripsi') AND(lama->'isian'->>'tanggal',lama->'isian'->>'harga_termasuk_pajak')IS NOT DISTINCT FROM(p->>'tanggal',p->>'harga_termasuk_pajak') THEN
   items:=items||jsonb_build_array(prior);base:=base+(prior->>'neto_minor')::numeric;vat:=vat+(prior->>'ppn_minor')::numeric;CONTINUE;
  END IF;
  IF prior IS NOT NULL AND(prior_raw->>'produk',prior_raw->>'produk_revisi',prior_raw->>'satuan')IS NOT DISTINCT FROM(r->>'produk',r->>'produk_revisi',r->>'satuan') THEN
   master:=prior->'master';
  ELSE
   SELECT * INTO product FROM lajur.produk WHERE(perusahaan_id,id)=(t,(r->>'produk')::uuid) AND aktif AND dijual FOR SHARE;
   IF NOT FOUND OR product.revisi<>(r->>'produk_revisi')::integer THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Produk atau versinya berubah; pilih kembali produk yang sesuai';END IF;
   SELECT * INTO unit FROM lajur.satuan WHERE(perusahaan_id,kode)=(t,r->>'satuan') FOR SHARE;
   IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih satuan milik perusahaan ini';END IF;
   IF unit.kode=product.dasar THEN rs:=1;rd:=1;
   ELSE SELECT qty_satuan,qty_dasar INTO rs,rd FROM lajur.konversi_satuan WHERE(perusahaan_id,produk_id,satuan)=(t,product.id,unit.kode) FOR SHARE;
   END IF;
   IF rs IS NULL OR rd IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Satuan tidak sesuai dengan produk';END IF;
   master:=jsonb_build_object('produk',product.id,'revisi',product.revisi,'sku',product.sku,'nama',product.nama,'jenis',product.jenis,
    'dasar',product.dasar,'satuan',unit.kode,'nama_satuan',unit.nama,'rasio_satuan',trim_scale(rs)::text,'rasio_dasar',trim_scale(rd)::text);
  END IF;
  gross:=round((r->>'jumlah')::numeric*(r->>'harga')::numeric*100);
  discount:=CASE WHEN r->>'diskon_jenis'='persen' THEN round(gross*(r->>'diskon')::numeric/100) ELSE round((r->>'diskon')::numeric*100) END;
  IF discount>gross OR gross>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Diskon melebihi nilai baris atau nilai produk terlalu besar';END IF;
  amount:=gross-discount;
  SELECT * INTO tax FROM lajur.hitung_ppn_faktur_jasa(t,(p->>'tanggal')::date,amount,
   CASE WHEN r->>'versi_ppn'='' THEN 'tanpa' WHEN(p->>'harga_termasuk_pajak')::boolean THEN 'termasuk' ELSE 'belum_termasuk' END,r->>'versi_ppn');
  base:=base+tax.neto;vat:=vat+tax.pajak;
  items:=items||jsonb_build_array(jsonb_build_object('id',r->>'id','master',master,'bruto_minor',gross,'diskon_minor',discount,
    'neto_minor',tax.neto,'ppn_minor',tax.pajak,'total_minor',tax.neto+tax.pajak,'pajak',tax.snapshot));
 END LOOP;
 IF base+vat>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total Penawaran melebihi batas';END IF;
 RETURN jsonb_build_object('isian',p,'pelanggan',customer,'item',items,'neto_minor',base,'ppn_minor',vat,'total_minor',base+vat,
  'pembulatan','half_up_minor_per_item_discount_before_tax','versi_kontrak',43);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_penawaran43(uuid,jsonb,jsonb) FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._konteks_penawaran43() RETURNS TABLE(perusahaan_id uuid,pengguna_id uuid,prinsipal_oid oid)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 IF lajur.asal_aktor41()IS DISTINCT FROM'manusia' THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Tindakan Penawaran memerlukan pengguna perusahaan yang sah';END IF;
 RETURN QUERY SELECT k.perusahaan_id,k.pengguna_id,p.role_oid FROM lajur.konteks()k
  JOIN lajur.prinsipal p ON(p.perusahaan_id,p.pengguna_id,p.role_name)=(k.perusahaan_id,k.pengguna_id,session_user)
  JOIN pg_roles r ON(r.oid,r.rolname)=(p.role_oid,p.role_name)
  WHERE r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls;
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Akses Penawaran tidak tersedia';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._konteks_penawaran43() FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_penawaran43(p_akar uuid,p_revisi integer,p_raw jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;isi jsonb;s lajur.versi_penawaran43%ROWTYPE;snap jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_penawaran43();
 IF p_akar IS NULL OR p_revisi IS NULL OR p_revisi NOT BETWEEN 0 AND 2147483646 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau revisi Penawaran tidak sah';END IF;
 isi:=lajur._isian_penawaran43(p_raw);
 SELECT * INTO s FROM lajur.versi_penawaran43 WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY revisi DESC LIMIT 1;
 IF coalesce(s.revisi,0)<>p_revisi OR s.status='dihapus' THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penawaran berubah; buka versi terbaru';END IF;
 snap:=lajur._snapshot_penawaran43(t,isi,s.snapshot);
 RETURN jsonb_build_object('akar',p_akar,'basis_revisi',p_revisi,'snapshot',snap,
  'fingerprint',encode(sha256(convert_to(snap::text,'UTF8')),'hex'));
END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_penawaran43(uuid,integer,jsonb) FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.pratinjau_penawaran43(uuid,integer,jsonb) TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.simpan_penawaran43(p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_status text,p_raw jsonb,p_fingerprint text) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;isi jsonb;body jsonb;known lajur.versi_penawaran43%ROWTYPE;s lajur.versi_penawaran43%ROWTYPE;
 snap jsonb;event uuid:=gen_random_uuid();yr integer;seq bigint;v_nomor text;item jsonb;raw_item jsonb;n integer:=0;
BEGIN
 PERFORM lajur.awal_manufaktur28();
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_penawaran43();
 IF p_akar IS NULL OR p_key IS NULL OR p_revisi IS NULL OR p_revisi NOT BETWEEN 0 AND 2147483646
 OR p_aksi IS NULL OR p_aksi NOT IN('buat','ubah','status','hapus') OR p_status IS NULL
 OR p_status NOT IN('draf','terkirim','diterima','ditolak','dihapus')
 OR(p_aksi='hapus')IS DISTINCT FROM(p_status='dihapus') OR p_fingerprint IS NULL OR p_fingerprint!~'^[0-9a-f]{64}$' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, status atau ringkasan Penawaran tidak sah';END IF;
 isi:=lajur._isian_penawaran43(p_raw);
 body:=jsonb_build_object('akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'status',p_status,'isian',isi,'fingerprint',p_fingerprint);
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/penawaran43/'||t::text||p_akar::text,0));
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/penawaran43-key/'||t::text||p_key::text,0));
 SELECT * INTO known FROM lajur.versi_penawaran43 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(known.akar_id,known.basis_revisi,known.aksi,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)
  IS DISTINCT FROM(p_akar,p_revisi,p_aksi,body,a,session_user::name,role_id) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan untuk tindakan atau isian lain';END IF;
  RETURN known.id;
 END IF;
 SELECT * INTO s FROM lajur.versi_penawaran43 WHERE(perusahaan_id,akar_id)=(t,p_akar) ORDER BY revisi DESC LIMIT 1;
 IF coalesce(s.revisi,0)<>p_revisi OR s.status='dihapus' OR(p_aksi='buat')IS DISTINCT FROM(p_revisi=0) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penawaran berubah atau sudah dihapus; buka versi terbaru';END IF;
 IF p_aksi IN('status','hapus') AND isi IS DISTINCT FROM s.snapshot->'isian' THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Isian berbeda dari versi yang akan ditandai atau dihapus';END IF;
 IF p_aksi IN('status','hapus') THEN snap:=s.snapshot;
 ELSE snap:=lajur._snapshot_penawaran43(t,isi,s.snapshot);
 END IF;
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fingerprint THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ringkasan berubah; periksa kembali dampak Penawaran sebelum menyimpan';END IF;
 IF p_aksi='buat' THEN
  yr:=extract(year FROM(isi->>'tanggal')::date)::integer;
  INSERT INTO lajur.nomor_penawaran43 AS c VALUES(t,yr,1)
   ON CONFLICT(perusahaan_id,tahun)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO seq;
  v_nomor:='PN-'||lpad(yr::text,4,'0')||'-'||lpad(seq::text,greatest(6,length(seq::text)),'0');
  INSERT INTO lajur.penawaran43 VALUES(t,p_akar,yr,seq,v_nomor);
 END IF;
 INSERT INTO lajur.versi_penawaran43(perusahaan_id,akar_id,revisi,id,asal_id,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,
  aksi,basis_revisi,status,pelanggan_id,tanggal,jatuh_tempo,total_minor,payload,snapshot)
 VALUES(t,p_akar,p_revisi+1,event,s.id,p_key,a,session_user,role_id,p_aksi,p_revisi,p_status,
  (isi->>'pelanggan')::uuid,(isi->>'tanggal')::date,nullif(isi->>'jatuh_tempo','')::date,(snap->>'total_minor')::numeric,body,snap);
 FOR item IN SELECT value FROM jsonb_array_elements(snap->'item') LOOP
  n:=n+1;SELECT value INTO STRICT raw_item FROM jsonb_array_elements(isi->'item') WHERE value->>'id'=item->>'id';
  INSERT INTO lajur.item_penawaran43(perusahaan_id,akar_id,revisi,id,urutan,produk_id,satuan,jumlah,harga,snapshot)
  VALUES(t,p_akar,p_revisi+1,(item->>'id')::uuid,n,(raw_item->>'produk')::uuid,raw_item->>'satuan',
   (raw_item->>'jumlah')::numeric,(raw_item->>'harga')::numeric,item);
 END LOOP;
 RETURN event;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_penawaran43(uuid,integer,uuid,text,text,jsonb,text) FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.simpan_penawaran43(uuid,integer,uuid,text,text,jsonb,text) TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.jaga_penawaran43() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;root lajur.penawaran43%ROWTYPE;previous lajur.versi_penawaran43%ROWTYPE;n bigint;sum_minor numeric;
BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_penawaran43();
 SELECT * INTO STRICT root FROM lajur.penawaran43 WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.akar_id);
 IF(NEW.perusahaan_id,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid,NEW.waktu)
 IS DISTINCT FROM(t,a,session_user::name,role_id,CURRENT_TIMESTAMP)
 OR NEW.payload->'isian'IS DISTINCT FROM NEW.snapshot->'isian'
 OR NEW.payload->>'akar'IS DISTINCT FROM NEW.akar_id::text
 OR(NEW.payload->>'basis_revisi')::integer IS DISTINCT FROM NEW.basis_revisi
 OR NEW.payload->>'aksi'IS DISTINCT FROM NEW.aksi OR NEW.payload->>'status'IS DISTINCT FROM NEW.status
 OR NEW.payload->>'fingerprint'IS DISTINCT FROM encode(sha256(convert_to(NEW.snapshot::text,'UTF8')),'hex')
 OR NEW.total_minor IS DISTINCT FROM(NEW.snapshot->>'total_minor')::numeric
 OR NEW.total_minor IS DISTINCT FROM((NEW.snapshot->>'neto_minor')::numeric+(NEW.snapshot->>'ppn_minor')::numeric)
 OR(NEW.pelanggan_id,NEW.tanggal,NEW.jatuh_tempo)IS DISTINCT FROM((NEW.snapshot->'isian'->>'pelanggan')::uuid,
  (NEW.snapshot->'isian'->>'tanggal')::date,nullif(NEW.snapshot->'isian'->>'jatuh_tempo','')::date) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti identitas atau ringkasan Penawaran tidak sesuai';END IF;
 IF NEW.revisi=1 THEN
  IF NEW.asal_id IS NOT NULL OR root.tahun<>extract(year FROM NEW.tanggal)::integer THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti awal dan tahun nomor Penawaran tidak sesuai';END IF;
 ELSE
  SELECT * INTO STRICT previous FROM lajur.versi_penawaran43 WHERE(perusahaan_id,akar_id,revisi)=(NEW.perusahaan_id,NEW.akar_id,NEW.revisi-1);
  IF NEW.asal_id IS DISTINCT FROM previous.id OR previous.status='dihapus' THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rantai revisi Penawaran tidak sesuai';END IF;
 END IF;
 IF root.nomor<>'PN-'||lpad(root.tahun::text,4,'0')||'-'||lpad(root.urutan::text,greatest(6,length(root.urutan::text)),'0')
 OR NOT EXISTS(SELECT FROM lajur.nomor_penawaran43 WHERE(perusahaan_id,tahun)=(root.perusahaan_id,root.tahun) AND terakhir>=root.urutan) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti nomor Penawaran tidak sesuai';END IF;
 SELECT count(*),coalesce(sum((i.snapshot->>'total_minor')::numeric),0) INTO n,sum_minor FROM lajur.item_penawaran43 i
 WHERE(i.perusahaan_id,i.akar_id,i.revisi)=(NEW.perusahaan_id,NEW.akar_id,NEW.revisi);
 IF n<>jsonb_array_length(NEW.snapshot->'item') OR n<>jsonb_array_length(NEW.snapshot->'isian'->'item') OR sum_minor<>NEW.total_minor THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rincian dan total Penawaran tidak sesuai';END IF;
 IF EXISTS(SELECT FROM jsonb_array_elements(NEW.snapshot->'item')WITH ORDINALITY x(v,k)
  LEFT JOIN lajur.item_penawaran43 i ON(i.perusahaan_id,i.akar_id,i.revisi,i.id)=(NEW.perusahaan_id,NEW.akar_id,NEW.revisi,(x.v->>'id')::uuid)
  LEFT JOIN LATERAL(SELECT value r FROM jsonb_array_elements(NEW.snapshot->'isian'->'item')WHERE value->>'id'=x.v->>'id')raw ON true
  WHERE i.id IS NULL OR i.urutan<>x.k OR i.snapshot IS DISTINCT FROM x.v OR raw.r IS NULL
  OR(i.produk_id,i.satuan,i.jumlah,i.harga)IS DISTINCT FROM((raw.r->>'produk')::uuid,raw.r->>'satuan',(raw.r->>'jumlah')::numeric,(raw.r->>'harga')::numeric)) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti setiap baris Penawaran tidak sesuai';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_penawaran43() FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER bukti_penawaran43 AFTER INSERT ON lajur.versi_penawaran43 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_penawaran43();
-- Registry and installer remain closed until exact source, PG and recovery QA pass.

CREATE FUNCTION lajur.registri_penawaran43() RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0043_penawaran'
$$;
REVOKE ALL ON FUNCTION lajur.registri_penawaran43() FROM PUBLIC,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.registri_penawaran43() TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
