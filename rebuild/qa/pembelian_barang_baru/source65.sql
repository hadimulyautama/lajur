-- Candidate only: additive commercial supplier documents. No register/financial writer.
-- Not an installer. Requires formal successor65 registry/startup and reviewed rollout.
CREATE TABLE lajur.nomor_dokumen_pembelian65(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),jenis text NOT NULL CHECK(jenis IN('penawaran','pesanan','pembelian')),
 tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),terakhir bigint NOT NULL CHECK(terakhir>0),
 PRIMARY KEY(perusahaan_id,jenis,tahun)
);
CREATE TABLE lajur.dokumen_pembelian65(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,jenis text NOT NULL CHECK(jenis IN('penawaran','pesanan','pembelian')),
 tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),urutan bigint NOT NULL CHECK(urutan>0),nomor text NOT NULL,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,jenis,tahun,urutan),UNIQUE(perusahaan_id,nomor)
);
CREATE TABLE lajur.versi_dokumen_pembelian65(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi BETWEEN 1 AND 2147483647),id uuid NOT NULL,
 asal_id uuid,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,aksi text NOT NULL CHECK(aksi IN('buat','ubah','setujui','tolak','batal','hapus','pesan')),
 status text NOT NULL CHECK(status IN('tercatat','disetujui','ditolak','dibatalkan','dihapus')),pemasok_id uuid NOT NULL,tanggal date NOT NULL,
 total_minor numeric NOT NULL CHECK(total_minor>=0 AND total_minor<=100000000000000 AND scale(total_minor)=0),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,dokumen_id,id),UNIQUE(perusahaan_id,dokumen_id,revisi,id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,dokumen_id)REFERENCES lajur.dokumen_pembelian65(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.versi_dokumen_pembelian65(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pemasok_id)REFERENCES lajur.kontak(perusahaan_id,id),
 CHECK((aksi IN('buat','pesan'))=(revisi=1)),CHECK((aksi='hapus')=(status='dihapus')),
 CHECK(tanggal BETWEEN '0001-01-01'::date AND '9999-12-31'::date)
);
CREATE TABLE lajur.item_dokumen_pembelian65(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,revisi integer NOT NULL,id uuid NOT NULL,urutan integer NOT NULL CHECK(urutan BETWEEN 1 AND 40),
 produk_id uuid,nama text NOT NULL CHECK(length(nama)BETWEEN 1 AND 160),jenis text NOT NULL,merek text NOT NULL,model text NOT NULL,
 spesifikasi text NOT NULL,deskripsi text NOT NULL,satuan text NOT NULL CHECK(length(satuan)BETWEEN 1 AND 40),
 jumlah numeric NOT NULL CHECK(jumlah>0 AND jumlah<=1000000000 AND scale(jumlah)<=6),
 harga numeric NOT NULL CHECK(harga>=0 AND harga<=9999999999999.99 AND scale(harga)<=2),
 jumlah_minor numeric NOT NULL CHECK(jumlah_minor>=0 AND jumlah_minor<=100000000000000 AND scale(jumlah_minor)=0),snapshot jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi,id),UNIQUE(perusahaan_id,dokumen_id,revisi,urutan),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi)REFERENCES lajur.versi_dokumen_pembelian65(perusahaan_id,dokumen_id,revisi),
 FOREIGN KEY(perusahaan_id,produk_id)REFERENCES lajur.produk(perusahaan_id,id)
);
CREATE TABLE lajur.asal_pesanan_pembelian65(
 perusahaan_id uuid NOT NULL,pesanan_id uuid NOT NULL,penawaran_id uuid NOT NULL,versi_penawaran uuid NOT NULL,snapshot jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,pesanan_id),UNIQUE(perusahaan_id,penawaran_id),
 FOREIGN KEY(perusahaan_id,pesanan_id)REFERENCES lajur.dokumen_pembelian65(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,penawaran_id)REFERENCES lajur.dokumen_pembelian65(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,penawaran_id,versi_penawaran)REFERENCES lajur.versi_dokumen_pembelian65(perusahaan_id,dokumen_id,id)
);
CREATE INDEX daftar_dokumen_pembelian65 ON lajur.versi_dokumen_pembelian65(perusahaan_id,tanggal DESC,dokumen_id,revisi DESC);
DO $scope$
DECLARE n text;
BEGIN
 FOREACH n IN ARRAY ARRAY['nomor_dokumen_pembelian65','dokumen_pembelian65','versi_dokumen_pembelian65','item_dokumen_pembelian65','asal_pesanan_pembelian65']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
  IF n<>'nomor_dokumen_pembelian65'THEN
   EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
   EXECUTE format('GRANT SELECT ON lajur.%I TO lajur_pilot_a,lajur_pilot_b',n);
  END IF;
 END LOOP;
END $scope$;

CREATE FUNCTION lajur._isian_dokumen_pembelian65(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE r jsonb;k text;v text;rows jsonb:='[]';keys uuid[]:='{}';line uuid;q numeric;h numeric;day date;expiry date;total numeric:=0;
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['pemasok','tanggal','berlaku_sampai','nomor_pemasok','termin','referensi','pesan','item'])
 OR p-ARRAY['pemasok','tanggal','berlaku_sampai','nomor_pemasok','termin','referensi','pesan','item']::text[]<>'{}'::jsonb
 OR octet_length(p::text)>262144 OR jsonb_typeof(p->'item')IS DISTINCT FROM'array'OR jsonb_array_length(p->'item')NOT BETWEEN 1 AND 40 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi pemasok dan1sampai40baris barang baru';END IF;
 FOREACH k IN ARRAY ARRAY['pemasok','tanggal','berlaku_sampai','nomor_pemasok','termin','referensi','pesan']LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian header harus berupa teks';END IF;
 END LOOP;
 IF p->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR(p->>'berlaku_sampai'<>''AND p->>'berlaku_sampai'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal dokumen atau masa berlaku tidak sah';END IF;
 day:=(p->>'tanggal')::date;expiry:=nullif(p->>'berlaku_sampai','')::date;
 IF day NOT BETWEEN '0001-01-01'::date AND '9999-12-31'::date OR(expiry IS NOT NULL AND(expiry<day OR expiry>'9999-12-31'::date))
 OR length(p->>'nomor_pemasok')>160 OR length(p->>'termin')>80 OR length(p->>'referensi')>160 OR length(p->>'pesan')>2000
 OR(p->>'nomor_pemasok')~'[[:cntrl:]]'OR(p->>'termin')~'[[:cntrl:]]'OR(p->>'referensi')~'[[:cntrl:]]'
 OR regexp_replace(p->>'pesan',E'[\\n\\r\\t]','','g')~'[[:cntrl:]]'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tanggal, referensi atau pesan';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(p->'item')LOOP
  IF jsonb_typeof(r)IS DISTINCT FROM'object'OR NOT(r?&ARRAY['id','produk','nama','jenis','merek','model','spesifikasi','deskripsi','jumlah','satuan','harga'])
  OR r-ARRAY['id','produk','nama','jenis','merek','model','spesifikasi','deskripsi','jumlah','satuan','harga']::text[]<>'{}'::jsonb
  OR EXISTS(SELECT FROM jsonb_each(r)x WHERE jsonb_typeof(x.value)<>'string')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom barang baru tidak lengkap';END IF;
  FOREACH k IN ARRAY ARRAY['nama','jenis','merek','model','spesifikasi','deskripsi','satuan']LOOP
   v:=btrim(r->>k,E' \n\r\t');
   IF length(v)>(CASE WHEN k='nama'THEN 160 WHEN k='satuan'THEN 40 WHEN k IN('spesifikasi','deskripsi')THEN 1000 ELSE 80 END)
   OR(k IN('nama','satuan')AND v='')OR(regexp_replace(v,CASE WHEN k IN('spesifikasi','deskripsi')THEN E'[\\n\\r\\t]'ELSE '$^'END,'','g'))~'[[:cntrl:]]'THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa '||k;END IF;
   r:=jsonb_set(r,ARRAY[k],to_jsonb(v));
  END LOOP;
  IF r->>'jumlah'!~'^[0-9]{1,16}([.][0-9]{1,6})?$'OR r->>'harga'!~'^[0-9]{1,16}([.][0-9]{1,2})?$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah maksimal6desimal dan harga2desimal';END IF;
  line:=(r->>'id')::uuid;q:=(r->>'jumlah')::numeric;h:=(r->>'harga')::numeric;
  IF line=ANY(keys)OR q<=0 OR q>1000000000 OR h>9999999999999.99 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa identitas baris, jumlah atau harga';END IF;
  total:=total+round(q*h*100);IF total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total Penawaran melebihi batas';END IF;
  keys:=array_append(keys,line);rows:=rows||jsonb_build_array(r||jsonb_build_object('id',line,'produk',coalesce(nullif(r->>'produk','')::uuid::text,''),'jumlah',trim_scale(q)::text,'harga',trim_scale(h)::text));
 END LOOP;
 RETURN p||jsonb_build_object('pemasok',(p->>'pemasok')::uuid,'tanggal',to_char(day,'YYYY-MM-DD'),'berlaku_sampai',CASE WHEN expiry IS NULL THEN''ELSE to_char(expiry,'YYYY-MM-DD')END,
 'nomor_pemasok',btrim(p->>'nomor_pemasok'),'termin',btrim(p->>'termin'),'referensi',btrim(p->>'referensi'),'pesan',btrim(p->>'pesan'),'item',rows);
END $$;
REVOKE ALL ON FUNCTION lajur._isian_dokumen_pembelian65(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_dokumen_pembelian65(t uuid,p jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE supplier lajur.kontak%ROWTYPE;product lajur.produk%ROWTYPE;r jsonb;rows jsonb:='[]';amount numeric;total numeric:=0;master jsonb;
BEGIN
 SELECT * INTO STRICT supplier FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(p->>'pemasok')::uuid)AND aktif AND'pemasok'=ANY(tipe)FOR SHARE;
 FOR r IN SELECT value FROM jsonb_array_elements(p->'item')LOOP
  master:=NULL;
  IF r->>'produk'<>''THEN
   SELECT * INTO STRICT product FROM lajur.produk WHERE(perusahaan_id,id)=(t,(r->>'produk')::uuid)AND aktif FOR SHARE;
   master:=jsonb_build_object('id',product.id,'revisi',product.revisi,'sku',product.sku,'nama',product.nama);
  END IF;
  amount:=round((r->>'jumlah')::numeric*(r->>'harga')::numeric*100);total:=total+amount;
  rows:=rows||jsonb_build_array(jsonb_build_object('isian',r,'jumlah_minor',amount,'produk_referensi',master));
 END LOOP;
 RETURN jsonb_build_object('isian',p,'pemasok',jsonb_build_object('id',supplier.id,'revisi',supplier.revisi,'nama',supplier.nama,'alamat',supplier.alamat),
 'item',rows,'total_minor',total,'pembulatan','half_up_minor_per_item','dasar','harga_penawaran_bukan_penetapan_pajak_atau_kapitalisasi','kontrak',65);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_dokumen_pembelian65(uuid,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.simpan_dokumen_pembelian65(p_id uuid,p_event uuid,p_key uuid,p_rev integer,p_aksi text,p_jenis text,p_raw jsonb,p_sumber uuid,p_alasan text)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;body jsonb;known lajur.versi_dokumen_pembelian65%ROWTYPE;prior lajur.versi_dokumen_pembelian65%ROWTYPE;
 root lajur.dokumen_pembelian65%ROWTYPE;src lajur.versi_dokumen_pembelian65%ROWTYPE;isi jsonb;snap jsonb;state text;
 yr integer;seq bigint;number text;row jsonb;item jsonb;n integer:=0;lock_id uuid;fresh boolean;source_id uuid;
BEGIN
 PERFORM lajur._kontrak_aset62();PERFORM lajur.awal_manufaktur28();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_id IS NULL OR p_event IS NULL OR p_key IS NULL OR p_rev IS NULL OR p_rev NOT BETWEEN 0 AND 2147483646
 OR p_id=p_event OR p_id=p_key OR p_event=p_key OR p_jenis IS NULL OR p_jenis NOT IN('penawaran','pesanan','pembelian')
 OR p_aksi IS NULL OR p_aksi NOT IN('buat','ubah','setujui','tolak','batal','hapus','pesan')
 OR(p_aksi='pesan')IS DISTINCT FROM(p_sumber IS NOT NULL)OR(p_aksi='pesan'AND p_jenis<>'pesanan')
 OR p_alasan IS NULL OR length(btrim(p_alasan))>500 OR p_alasan~'[[:cntrl:]]'
 OR(p_aksi IN('tolak','batal','hapus')AND btrim(p_alasan)='')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tindakan, revisi dan alasan dokumen pembelian';END IF;
 body:=jsonb_build_object('dokumen',p_id,'event',p_event,'basis_revisi',p_rev,'aksi',p_aksi,'jenis',p_jenis,'isian',p_raw,'sumber',p_sumber,'alasan',btrim(p_alasan),'kontrak',65);
 fresh:=lajur.klaim_request_aset_kandidat(p_key,'penawaran',body,p_event);
 SELECT * INTO known FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF fresh OR(known.id,known.dokumen_id,known.pengguna_id,known.prinsipal,known.prinsipal_oid,known.payload)IS DISTINCT FROM(p_event,p_id,a,session_user::name,(SELECT oid FROM pg_roles WHERE rolname=session_user),body)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk dokumen atau isian lain';END IF;
  RETURN p_id;
 END IF;
 IF NOT fresh THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai jalur lain';END IF;
 IF p_sumber IS NOT NULL THEN
  SELECT dokumen_id INTO STRICT source_id FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_sumber);
 END IF;
 FOR lock_id IN SELECT DISTINCT unnest(array_remove(ARRAY[p_id,source_id],NULL))ORDER BY 1 LOOP
  PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||lock_id::text,0));
 END LOOP;
 SELECT * INTO root FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_id);
 IF FOUND AND root.jenis<>p_jenis THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jenis dokumen berbeda';END IF;
 SELECT * INTO prior FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_id)ORDER BY revisi DESC LIMIT 1;
 IF coalesce(prior.revisi,0)<>p_rev OR(p_aksi IN('buat','pesan'))IS DISTINCT FROM(p_rev=0)
 OR prior.status IN('dihapus','dibatalkan')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sudah berubah atau ditutup; buka versi terbaru';END IF;
 IF EXISTS(SELECT FROM lajur.asal_pesanan_pembelian65 WHERE(perusahaan_id,penawaran_id)=(t,p_id))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan sudah dibuat; sumber Penawaran tetap. Buka Pesanan terkait';END IF;
 IF p_aksi='pesan'THEN
  IF jsonb_typeof(p_raw)='object'AND p_raw?'item'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemesanan sebagian belum tersedia; konversi saat ini hanya seluruh jumlah setiap baris Penawaran';END IF;
  SELECT * INTO STRICT src FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_sumber);
  IF src.status<>'disetujui'OR NOT EXISTS(SELECT FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id,jenis)=(t,src.dokumen_id,'penawaran'))
  OR src.revisi<>(SELECT max(revisi)FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,src.dokumen_id))
  OR EXISTS(SELECT FROM lajur.asal_pesanan_pembelian65 WHERE(perusahaan_id,penawaran_id)=(t,src.dokumen_id))
  OR jsonb_typeof(p_raw)IS DISTINCT FROM'object'OR NOT(p_raw?&ARRAY['tanggal','referensi'])OR p_raw-ARRAY['tanggal','referensi']::text[]<>'{}'::jsonb
  OR jsonb_typeof(p_raw->'tanggal')IS DISTINCT FROM'string'OR jsonb_typeof(p_raw->'referensi')IS DISTINCT FROM'string'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber belum disetujui, sudah berubah atau sudah dipesan';END IF;
  isi:=lajur._isian_dokumen_pembelian65(src.snapshot->'isian'||jsonb_build_object('tanggal',p_raw->>'tanggal','referensi',p_raw->>'referensi','berlaku_sampai',''));
  IF(isi->>'tanggal')::date<src.tanggal OR(nullif(src.snapshot->'isian'->>'berlaku_sampai','')IS NOT NULL AND(isi->>'tanggal')::date>(src.snapshot->'isian'->>'berlaku_sampai')::date)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal Pesanan di luar tanggal dan masa berlaku Penawaran';END IF;
  PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,src.pemasok_id)AND aktif AND'pemasok'=ANY(tipe)FOR SHARE;
  IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok sumber tidak lagi aktif untuk Pesanan';END IF;
  -- Exact commercial source copied, including per-line optional descriptions and prices.
  snap:=src.snapshot||jsonb_build_object('isian',isi,'asal_penawaran',jsonb_build_object('id',src.dokumen_id,'versi',src.id,'revisi',src.revisi,'snapshot',src.snapshot));
  state:='disetujui';
 ELSE
  isi:=lajur._isian_dokumen_pembelian65(p_raw);
  IF p_aksi IN('setujui','tolak','batal','hapus')THEN
   IF isi IS DISTINCT FROM prior.snapshot->'isian'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Isian tindakan berbeda dari versi dokumen';END IF;
   IF p_aksi IN('setujui','tolak')AND(p_jenis<>'penawaran'OR prior.status NOT IN('tercatat','disetujui'))THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Status tidak sesuai untuk tindakan ini';END IF;
   snap:=prior.snapshot;state:=CASE p_aksi WHEN'setujui'THEN'disetujui'WHEN'tolak'THEN'ditolak'WHEN'batal'THEN'dibatalkan'ELSE'dihapus'END;
  ELSE
   snap:=lajur._snapshot_dokumen_pembelian65(t,isi);state:=CASE WHEN p_jenis IN('pesanan','pembelian')THEN'disetujui'ELSE'tercatat'END;
   IF prior.snapshot?'asal_penawaran'THEN
    IF isi->>'pemasok'IS DISTINCT FROM prior.snapshot->'asal_penawaran'->'snapshot'->'isian'->>'pemasok'THEN
     RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok Pesanan bersumber harus sama dengan Penawaran yang disetujui';END IF;
    -- Partial ordering is not supported by this contract. Never let an edit silently
    -- turn a full conversion into a partial order while retaining a completed source.
    IF(SELECT jsonb_agg(jsonb_build_array(x->>'id',x->>'jumlah',x->>'satuan')ORDER BY x->>'id')FROM jsonb_array_elements(isi->'item')x)
    IS DISTINCT FROM(SELECT jsonb_agg(jsonb_build_array(x->>'id',x->>'jumlah',x->>'satuan')ORDER BY x->>'id')FROM jsonb_array_elements(prior.snapshot->'asal_penawaran'->'snapshot'->'isian'->'item')x)THEN
     RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan dari Penawaran saat ini harus mempertahankan seluruh baris, jumlah dan satuan sumber; pemesanan sebagian belum tersedia';END IF;
    -- Source remains historical even when a permitted order edit changes commercial terms.
    snap:=snap||jsonb_build_object('asal_penawaran',prior.snapshot->'asal_penawaran');
   END IF;
  END IF;
 END IF;
 IF p_rev=0 THEN
  yr:=extract(year FROM(isi->>'tanggal')::date)::integer;
  INSERT INTO lajur.nomor_dokumen_pembelian65 AS c VALUES(t,p_jenis,yr,1)
   ON CONFLICT(perusahaan_id,jenis,tahun)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO seq;
  number:=CASE p_jenis WHEN'penawaran'THEN'PP-'WHEN'pesanan'THEN'PB-'ELSE'PA-'END||lpad(yr::text,4,'0')||'-'||lpad(seq::text,greatest(6,length(seq::text)),'0');
  INSERT INTO lajur.dokumen_pembelian65 VALUES(t,p_id,p_jenis,yr,seq,number);
 END IF;
 INSERT INTO lajur.versi_dokumen_pembelian65(perusahaan_id,dokumen_id,revisi,id,asal_id,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,aksi,status,pemasok_id,tanggal,total_minor,payload,snapshot)
 VALUES(t,p_id,p_rev+1,p_event,prior.id,p_key,a,session_user,(SELECT oid FROM pg_roles WHERE rolname=session_user),p_aksi,state,(isi->>'pemasok')::uuid,(isi->>'tanggal')::date,(snap->>'total_minor')::numeric,body,snap);
 FOR row IN SELECT value FROM jsonb_array_elements(snap->'item')LOOP
  n:=n+1;item:=row->'isian';
  INSERT INTO lajur.item_dokumen_pembelian65 VALUES(t,p_id,p_rev+1,(item->>'id')::uuid,n,nullif(item->>'produk','')::uuid,
   item->>'nama',item->>'jenis',item->>'merek',item->>'model',item->>'spesifikasi',item->>'deskripsi',item->>'satuan',
   (item->>'jumlah')::numeric,(item->>'harga')::numeric,(row->>'jumlah_minor')::numeric,row);
 END LOOP;
 IF p_aksi='pesan'THEN INSERT INTO lajur.asal_pesanan_pembelian65 VALUES(t,p_id,src.dokumen_id,src.id,src.snapshot);END IF;
 RETURN p_id;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_dokumen_pembelian65(uuid,uuid,uuid,integer,text,text,jsonb,uuid,text)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.simpan_dokumen_pembelian65(uuid,uuid,uuid,integer,text,text,jsonb,uuid,text)TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.jaga_dokumen_pembelian65()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE root lajur.dokumen_pembelian65%ROWTYPE;prior lajur.versi_dokumen_pembelian65%ROWTYPE;t uuid;a uuid;n integer;amount numeric;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 SELECT * INTO STRICT root FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.dokumen_id);
 IF(NEW.perusahaan_id,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid,NEW.waktu)IS DISTINCT FROM(t,a,session_user::name,(SELECT oid FROM pg_roles WHERE rolname=session_user),CURRENT_TIMESTAMP)
 OR NEW.payload->>'dokumen'IS DISTINCT FROM NEW.dokumen_id::text OR NEW.payload->>'event'IS DISTINCT FROM NEW.id::text
 OR NEW.payload->>'aksi'IS DISTINCT FROM NEW.aksi OR NEW.payload->>'jenis'IS DISTINCT FROM root.jenis
 OR(NEW.payload->>'basis_revisi')::integer IS DISTINCT FROM NEW.revisi-1 OR(NEW.payload->>'kontrak')::integer IS DISTINCT FROM 65
 OR NEW.snapshot->>'kontrak'IS DISTINCT FROM'65'OR(NEW.snapshot->>'total_minor')::numeric IS DISTINCT FROM NEW.total_minor
 OR(NEW.snapshot->'isian'->>'pemasok')::uuid IS DISTINCT FROM NEW.pemasok_id OR(NEW.snapshot->'isian'->>'tanggal')::date IS DISTINCT FROM NEW.tanggal
 OR NOT EXISTS(SELECT FROM lajur.request_aset_kandidat r WHERE(r.perusahaan_id,r.permintaan_id,r.pengguna_id,r.jalur,r.payload,r.hasil_id)=(t,NEW.permintaan_id,a,'penawaran',NEW.payload,NEW.id))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas atau receipt dokumen pembelian tidak sesuai';END IF;
 IF NEW.revisi=1 THEN
  IF NEW.asal_id IS NOT NULL OR root.tahun<>extract(year FROM NEW.tanggal)::integer THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Versi awal tidak sesuai';END IF;
 ELSE
  SELECT * INTO STRICT prior FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id,revisi)=(t,NEW.dokumen_id,NEW.revisi-1);
  IF NEW.asal_id IS DISTINCT FROM prior.id OR prior.status IN('dibatalkan','dihapus')THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rantai versi dokumen pembelian tidak sesuai';END IF;
 END IF;
 IF root.nomor<>(CASE root.jenis WHEN'penawaran'THEN'PP-'WHEN'pesanan'THEN'PB-'ELSE'PA-'END)||lpad(root.tahun::text,4,'0')||'-'||lpad(root.urutan::text,greatest(6,length(root.urutan::text)),'0')
 OR NOT EXISTS(SELECT FROM lajur.nomor_dokumen_pembelian65 WHERE(perusahaan_id,jenis,tahun)=(t,root.jenis,root.tahun)AND terakhir>=root.urutan)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti nomor otomatis tidak sesuai';END IF;
 SELECT count(*),coalesce(sum(jumlah_minor),0)INTO n,amount FROM lajur.item_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id,revisi)=(t,NEW.dokumen_id,NEW.revisi);
 IF n<>jsonb_array_length(NEW.snapshot->'item')OR n<>jsonb_array_length(NEW.snapshot->'isian'->'item')OR amount<>NEW.total_minor THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah rincian atau total dokumen tidak sesuai';END IF;
 IF EXISTS(SELECT FROM jsonb_array_elements(NEW.snapshot->'item')WITH ORDINALITY x(v,k)
  LEFT JOIN lajur.item_dokumen_pembelian65 i ON(i.perusahaan_id,i.dokumen_id,i.revisi,i.id)=(t,NEW.dokumen_id,NEW.revisi,(x.v->'isian'->>'id')::uuid)
  WHERE i.id IS NULL OR i.urutan<>x.k OR i.snapshot IS DISTINCT FROM x.v
  OR NEW.snapshot->'isian'->'item'->((x.k-1)::integer)IS DISTINCT FROM x.v->'isian'
  OR(i.nama,i.jenis,i.merek,i.model,i.spesifikasi,i.deskripsi,i.satuan,i.jumlah,i.harga,i.jumlah_minor)IS DISTINCT FROM
   (x.v->'isian'->>'nama',x.v->'isian'->>'jenis',x.v->'isian'->>'merek',x.v->'isian'->>'model',x.v->'isian'->>'spesifikasi',x.v->'isian'->>'deskripsi',x.v->'isian'->>'satuan',(x.v->'isian'->>'jumlah')::numeric,(x.v->'isian'->>'harga')::numeric,(x.v->>'jumlah_minor')::numeric)
  OR i.jumlah_minor<>round(i.jumlah*i.harga*100)OR i.produk_id IS DISTINCT FROM nullif(x.v->'isian'->>'produk','')::uuid)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti setiap baris barang baru tidak sesuai';END IF;
 IF NEW.aksi='pesan'AND NOT EXISTS(SELECT FROM lajur.asal_pesanan_pembelian65 s JOIN lajur.versi_dokumen_pembelian65 v ON(v.perusahaan_id,v.dokumen_id,v.id)=(s.perusahaan_id,s.penawaran_id,s.versi_penawaran)
  WHERE(s.perusahaan_id,s.pesanan_id)=(t,NEW.dokumen_id)AND s.snapshot=v.snapshot AND NEW.snapshot->'asal_penawaran'->'snapshot'=s.snapshot
  AND NEW.snapshot->'item'=s.snapshot->'item'AND NEW.total_minor=v.total_minor AND NEW.pemasok_id=v.pemasok_id AND v.status='disetujui')THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot sumber Penawaran ke Pesanan tidak sesuai';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_dokumen_pembelian65()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER bukti_dokumen_pembelian65 AFTER INSERT ON lajur.versi_dokumen_pembelian65 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_dokumen_pembelian65();
