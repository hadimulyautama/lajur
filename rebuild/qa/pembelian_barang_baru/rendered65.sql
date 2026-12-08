-- One reviewed successor: commercial documents, receipt plans and atomic unit recognition.
SET LOCAL ROLE postgres;
DO $before65$BEGIN
 IF lajur.registri_dependensi_aset64()IS DISTINCT FROM'64e298c5e9221dc8a862d9dbe93df42cf9938b48c1ec1cea0125a17864e8c874'
 OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi LIKE'0065%')OR to_regclass('lajur.dokumen_pembelian65')IS NOT NULL
 OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur.simpan_aset_register(uuid,integer,uuid,text,jsonb)'))IS DISTINCT FROM'3e7311baa1c91cfb7693af4d7223e0aa89537d84d8334c1867e9729c7f801e5e'
 OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur.snapshot_nonstok_kandidat(uuid,uuid,text,jsonb,uuid)'))IS DISTINCT FROM'f3aafa6e9c573d12f586f827b0ca39c1cf9a84e0c589ec886f3aff6b88ae998d'
 OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur.buat_perolehan_aset62(uuid,uuid,uuid,uuid,text,date,text,text)'))IS DISTINCT FROM'a56aef1acc58bff0887bd84b83e8af722099f17478675ab870e1de50a247da5a'
 OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur._sumber_nomor_jurnal37(uuid,uuid)'))IS DISTINCT FROM'dc2a9ab175faefdfccbd2908a3678b2a70cefd2ff6fc97df87e14679ad008a8e'
 OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur.registri_dependensi_aset64()'))IS DISTINCT FROM'3c2ddea36e231c8055b1a4debc497505e877a4c7e1087d15b8a4fddd1ed0cc74'
 OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur._snapshot_pembayaran27(uuid,uuid,date,text,bigint,text,uuid)'))IS DISTINCT FROM'ecffc8b163e95b26a16e7f1cef56b043a32f3c8a63ba1ee42528073e8b282f03'
 OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur._simpan_pembayaran27(uuid,uuid,uuid,text,date,text,bigint,text,uuid)'))IS DISTINCT FROM'2dbe95914bae577c70261f718a189b84e971de6124afb2a62ed5b201b27e2fff'
 OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur.saldo_nonstok_kandidat(uuid)'))IS DISTINCT FROM'05f99880631beb53802151ca55402bf6fb40a54bd63abd1e8ace8d6673383763'
 OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur.saldo_perolehan_aset62(uuid)'))IS DISTINCT FROM'3d5af0935553ac13b0abc862916a4970703dac77ff77c7f2628b4d15298cf2f8'
 OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur.simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)'))IS DISTINCT FROM'664a8e36645d647d3a47f347a78550790684fc74dcd10c08aca16efddba86291'
 OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur._selesai_request_keuangan_aset62(uuid,text,jsonb,uuid)'))IS DISTINCT FROM'04d9bc9f66f2cc755df77aafc6154f71300d72a42c4095dcc5c0d91449cfd4b6' THEN RAISE EXCEPTION 'Exact64 and absent65 required; reconcile without retry';END IF;
END $before65$;
SET LOCAL ROLE lajur_pilot_owner;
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
 IF p_rev>0 AND(
 EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_id))
 OR EXISTS(SELECT FROM lajur.penerimaan_pembelian65 x WHERE(x.perusahaan_id,x.dokumen_id)=(t,p_id)AND x.status='diterima'AND x.revisi=(SELECT max(revisi)FROM lajur.penerimaan_pembelian65 z WHERE(z.perusahaan_id,z.dokumen_id)=(t,p_id)))
 OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 x WHERE(x.perusahaan_id,x.dokumen_id)=(t,p_id)AND x.jenis<>'balik'AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 z WHERE(z.perusahaan_id,z.asal_id)=(t,x.id))))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembelian memiliki penerimaan, aset atau keuangan aktif; selesaikan koreksi sumber lebih dahulu';END IF;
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

-- EXPERIMENTAL / HOLD: settlement branches superseded by REUSE-PEMBELIAN.md.
-- Preserve for refactoring; not an approved installer or release candidate.
-- Grouped asset-purchase source. Not installed independently of successor65.
CREATE TABLE lajur.penerimaan_pembelian65(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi>0),id uuid NOT NULL,
 versi_dokumen uuid NOT NULL,revisi_dokumen integer NOT NULL,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 aksi text NOT NULL CHECK(aksi IN('catat','ubah','batal')),status text NOT NULL CHECK(status IN('diterima','dibatalkan')),
 tanggal date NOT NULL,tanggal_penguasaan date NOT NULL,nomor_bukti text NOT NULL,referensi text NOT NULL,
 payload jsonb NOT NULL,snapshot jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,dokumen_id,revisi,versi_dokumen,revisi_dokumen),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi_dokumen,versi_dokumen)REFERENCES lajur.versi_dokumen_pembelian65(perusahaan_id,dokumen_id,revisi,id),
 CHECK(tanggal BETWEEN '0001-01-01'::date AND '9999-12-31'::date AND tanggal_penguasaan>=tanggal),
 CHECK((aksi='batal')=(status='dibatalkan'))
);
CREATE TABLE lajur.unit_penerimaan_pembelian65(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,revisi integer NOT NULL,id uuid NOT NULL,
 urutan integer NOT NULL CHECK(urutan BETWEEN 1 AND 200),versi_dokumen uuid NOT NULL,revisi_dokumen integer NOT NULL,item_id uuid NOT NULL,
 jumlah numeric NOT NULL CHECK(jumlah>0 AND jumlah<=1000000000 AND scale(jumlah)<=6),serial text NOT NULL,lokasi text NOT NULL,snapshot jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi,id),UNIQUE(perusahaan_id,dokumen_id,revisi,urutan),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi,versi_dokumen,revisi_dokumen)REFERENCES lajur.penerimaan_pembelian65(perusahaan_id,dokumen_id,revisi,versi_dokumen,revisi_dokumen),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi_dokumen,versi_dokumen)REFERENCES lajur.versi_dokumen_pembelian65(perusahaan_id,dokumen_id,revisi,id),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi_dokumen,item_id)REFERENCES lajur.item_dokumen_pembelian65(perusahaan_id,dokumen_id,revisi,id)
);

CREATE TABLE lajur.invoice_pembelian_aset65(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,pemasok_id uuid NOT NULL,nomor text NOT NULL,tanggal date NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id),
 FOREIGN KEY(perusahaan_id,dokumen_id)REFERENCES lajur.dokumen_pembelian65(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pemasok_id)REFERENCES lajur.kontak(perusahaan_id,id),
 CHECK(length(btrim(nomor))BETWEEN 1 AND 120 AND nomor!~'[[:cntrl:]]'),
 CHECK(tanggal BETWEEN '0001-01-01'::date AND '9999-12-31'::date)
);
CREATE UNIQUE INDEX invoice_grup_unik65 ON lajur.invoice_pembelian_aset65(perusahaan_id,pemasok_id,lower(nomor));
CREATE TABLE lajur.peristiwa_pembelian_aset65(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,id uuid NOT NULL,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 jenis text NOT NULL CHECK(jenis IN('dp','akui','alokasi','balik')),asal_id uuid,dp_id uuid,tanggal date NOT NULL,
 jumlah bigint NOT NULL CHECK(jumlah>0 AND jumlah<=100000000000000),bisnis text NOT NULL CHECK(length(bisnis)BETWEEN 1 AND 240),
 jurnal_id uuid,payload jsonb NOT NULL,snapshot jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,asal_id),UNIQUE(perusahaan_id,jenis,bisnis),
 FOREIGN KEY(perusahaan_id,dokumen_id)REFERENCES lajur.dokumen_pembelian65(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.peristiwa_pembelian_aset65(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,dp_id)REFERENCES lajur.peristiwa_pembelian_aset65(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK((jenis='balik')=(asal_id IS NOT NULL)),CHECK((jenis='alokasi')=(dp_id IS NOT NULL)),CHECK(id<>permintaan_id),
 CHECK((jenis='akui'AND jurnal_id IS NULL)OR(jenis<>'akui'AND jurnal_id=id)OR(jenis='balik'AND jurnal_id IS NULL))
);
CREATE TABLE lajur.identitas_unit_pembelian65(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,unit_id uuid NOT NULL,revisi_penerimaan integer NOT NULL,aset_id uuid NOT NULL,perolehan_id uuid NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,unit_id),UNIQUE(perusahaan_id,aset_id),UNIQUE(perusahaan_id,perolehan_id),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi_penerimaan,unit_id)REFERENCES lajur.unit_penerimaan_pembelian65(perusahaan_id,dokumen_id,revisi,id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,perolehan_id)REFERENCES lajur.perolehan_nonstok_kandidat(perusahaan_id,id)
);
CREATE TABLE lajur.pengakuan_unit_pembelian65(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,peristiwa_id uuid NOT NULL,unit_id uuid NOT NULL,pengakuan_anak uuid NOT NULL,
 basis bigint NOT NULL CHECK(basis>0 AND basis<=100000000000000),
 PRIMARY KEY(perusahaan_id,peristiwa_id,unit_id),UNIQUE(perusahaan_id,pengakuan_anak),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.peristiwa_pembelian_aset65(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,dokumen_id,unit_id)REFERENCES lajur.identitas_unit_pembelian65(perusahaan_id,dokumen_id,unit_id),
 FOREIGN KEY(perusahaan_id,pengakuan_anak)REFERENCES lajur.event_nonstok_kandidat(perusahaan_id,id)
);
CREATE TABLE lajur.konteks_pembelian_anak65(
 perusahaan_id uuid NOT NULL,backend integer NOT NULL,transaksi bigint NOT NULL,dokumen_id uuid NOT NULL,perolehan_id uuid NOT NULL,
 aksi text NOT NULL CHECK(aksi IN('akui','balik')),PRIMARY KEY(perusahaan_id,backend,transaksi,perolehan_id)
);
DO $scope65$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['penerimaan_pembelian65','unit_penerimaan_pembelian65','invoice_pembelian_aset65','peristiwa_pembelian_aset65','identitas_unit_pembelian65','pengakuan_unit_pembelian65','konteks_pembelian_anak65']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
  IF n<>'konteks_pembelian_anak65'THEN
   EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
   EXECUTE format('GRANT SELECT ON lajur.%I TO lajur_pilot_a,lajur_pilot_b',n);
  END IF;
 END LOOP;
END $scope65$;

CREATE INDEX peristiwa_pembelian_dokumen65 ON lajur.peristiwa_pembelian_aset65(perusahaan_id,dokumen_id,waktu,id);
CREATE INDEX kejadian_perolehan65 ON lajur.event_nonstok_kandidat(perusahaan_id,perolehan_id,waktu,id);


-- Typed source registry for the EXISTING payment27 engine. No second payment table/writer.
-- Every old stock invoice keeps its ID; this adds referential metadata only.
CREATE TABLE lajur.tagihan_pembelian65(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,jenis text NOT NULL CHECK(jenis IN('stok','aset')),
 stok_id uuid,aset_dokumen_id uuid,
 PRIMARY KEY(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,stok_id)REFERENCES lajur.pembelian_barang_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,aset_dokumen_id)REFERENCES lajur.dokumen_pembelian65(perusahaan_id,id),
 CHECK((jenis='stok'AND stok_id IS NOT NULL AND stok_id=id AND aset_dokumen_id IS NULL)
 OR(jenis='aset'AND aset_dokumen_id IS NOT NULL AND aset_dokumen_id=id AND stok_id IS NULL))
);
ALTER TABLE lajur.tagihan_pembelian65 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.tagihan_pembelian65 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.tagihan_pembelian65 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
REVOKE ALL ON lajur.tagihan_pembelian65 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
GRANT SELECT ON lajur.tagihan_pembelian65 TO lajur_pilot_a,lajur_pilot_b;
CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.tagihan_pembelian65
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
-- Install-only reference backfill must cover all tenants, never the caller's RLS subset.
SET LOCAL ROLE postgres;
INSERT INTO lajur.tagihan_pembelian65 SELECT perusahaan_id,id,'stok',id,NULL FROM lajur.pembelian_barang_stok;
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur.daftarkan_tagihan_pembelian65()RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF TG_TABLE_NAME='pembelian_barang_stok'THEN
  INSERT INTO lajur.tagihan_pembelian65 VALUES(NEW.perusahaan_id,NEW.id,'stok',NEW.id,NULL);
 ELSIF TG_TABLE_NAME='peristiwa_pembelian_aset65'AND NEW.jenis='akui'THEN
  INSERT INTO lajur.tagihan_pembelian65 VALUES(NEW.perusahaan_id,NEW.dokumen_id,'aset',NULL,NEW.dokumen_id)ON CONFLICT(perusahaan_id,id)DO NOTHING;
  IF NOT EXISTS(SELECT FROM lajur.tagihan_pembelian65 WHERE(perusahaan_id,id,jenis,aset_dokumen_id)=(NEW.perusahaan_id,NEW.dokumen_id,'aset',NEW.dokumen_id))THEN
   RAISE EXCEPTION USING ERRCODE='23505',MESSAGE='Identitas sumber tagihan telah digunakan sumber lain';END IF;
 ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber pendaftaran tagihan tidak dikenal';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.daftarkan_tagihan_pembelian65()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE TRIGGER sumber_tagihan65 AFTER INSERT ON lajur.pembelian_barang_stok FOR EACH ROW EXECUTE FUNCTION lajur.daftarkan_tagihan_pembelian65();
CREATE TRIGGER sumber_tagihan65 AFTER INSERT ON lajur.peristiwa_pembelian_aset65 FOR EACH ROW WHEN(NEW.jenis='akui')EXECUTE FUNCTION lajur.daftarkan_tagihan_pembelian65();
DO $fk65$DECLARE n text;BEGIN
 SELECT conname INTO STRICT n FROM pg_constraint WHERE conrelid='lajur.pembayaran_pembelian'::regclass
 AND confrelid='lajur.pembelian_barang_stok'::regclass AND contype='f'
 AND pg_get_constraintdef(oid,true)='FOREIGN KEY (perusahaan_id, tagihan_id) REFERENCES lajur.pembelian_barang_stok(perusahaan_id, id)';
 EXECUTE format('ALTER TABLE lajur.pembayaran_pembelian DROP CONSTRAINT %I',n);
END $fk65$;
ALTER TABLE lajur.pembayaran_pembelian ADD CONSTRAINT sumber_tagihan65 FOREIGN KEY(perusahaan_id,tagihan_id)REFERENCES lajur.tagihan_pembelian65(perusahaan_id,id);

CREATE FUNCTION lajur._saldo_pembayaran_pembelian65(p_t uuid,p_tagihan uuid,p_kecuali uuid DEFAULT NULL)
RETURNS TABLE(dibayar numeric,histori text,jumlah_histori bigint)
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT coalesce(sum(CASE WHEN jenis='bayar'THEN jumlah::numeric ELSE-jumlah::numeric END),0),
 encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(id,jenis,asal_id,tanggal,akun_kas,jumlah)ORDER BY tanggal,id),'[]')::text,'UTF8')),'hex'),count(*)
 FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,tagihan_id)=(p_t,p_tagihan)AND(p_kecuali IS NULL OR id<>p_kecuali)
$$;
REVOKE ALL ON FUNCTION lajur._saldo_pembayaran_pembelian65(uuid,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._sumber_tagihan_pembelian65(p_t uuid,p_tagihan uuid)
RETURNS TABLE(id uuid,akar_id uuid,nomor text,total bigint,tanggal date,akun_utang text,snapshot jsonb,alokasi_dp bigint)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE r lajur.tagihan_pembelian65%ROWTYPE;h lajur.pembelian_barang_stok%ROWTYPE;v lajur.versi_dokumen_pembelian65%ROWTYPE;
 e lajur.peristiwa_pembelian_aset65%ROWTYPE;ds lajur.dokumen_pembelian65%ROWTYPE;allocated numeric;allocation_hash text;
BEGIN
 SELECT * INTO r FROM lajur.tagihan_pembelian65 x WHERE(x.perusahaan_id,x.id)=(p_t,p_tagihan);
 IF r.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF r.jenis='stok'THEN
  SELECT * INTO STRICT h FROM lajur.pembelian_barang_stok x WHERE(x.perusahaan_id,x.id)=(p_t,r.stok_id);
  IF h.jenis<>'masuk'OR EXISTS(SELECT FROM lajur.pembelian_barang_stok x WHERE(x.perusahaan_id,x.asal_id)=(p_t,h.id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan tagihan aktif; tagihan sudah dikoreksi atau dihapus';END IF;
  RETURN QUERY SELECT h.id,h.akar_id,h.nomor,h.total,h.tanggal,h.akun_utang,h.snapshot,0::bigint;
 ELSIF r.jenis='aset'THEN
  PERFORM lajur._kontrak_aset62();
  IF NOT EXISTS(SELECT FROM lajur._konteks_nonstok_kandidat()k WHERE k.perusahaan_id=p_t)THEN RAISE NO_DATA_FOUND;END IF;
  SELECT * INTO STRICT ds FROM lajur.dokumen_pembelian65 x WHERE(x.perusahaan_id,x.id)=(p_t,r.aset_dokumen_id);
  SELECT * INTO STRICT v FROM lajur.versi_dokumen_pembelian65 x WHERE(x.perusahaan_id,x.dokumen_id)=(p_t,ds.id)ORDER BY x.revisi DESC LIMIT 1;
  SELECT * INTO STRICT e FROM lajur.peristiwa_pembelian_aset65 x WHERE(x.perusahaan_id,x.dokumen_id,x.jenis)=(p_t,ds.id,'akui')
   AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(p_t,x.id));
  IF v.status<>'disetujui'OR e.jumlah<>(SELECT coalesce(sum(x.basis),0)FROM lajur.pengakuan_unit_pembelian65 x WHERE(x.perusahaan_id,x.peristiwa_id)=(p_t,e.id))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber pengakuan dan basis unit tagihan tidak sesuai';END IF;
  SELECT coalesce(sum(x.jumlah),0),encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(x.id,x.jumlah,x.dp_id)ORDER BY x.id),'[]')::text,'UTF8')),'hex')INTO allocated,allocation_hash
   FROM lajur.peristiwa_pembelian_aset65 x WHERE(x.perusahaan_id,x.dokumen_id,x.jenis)=(p_t,ds.id,'alokasi')
   AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(p_t,x.id));
  IF allocated<0 OR allocated>e.jumlah THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi DP tidak sesuai nilai tagihan';END IF;
  RETURN QUERY SELECT ds.id,ds.id,ds.nomor,e.jumlah,e.tanggal,e.snapshot->>'kredit',
   jsonb_build_object('pemasok',v.snapshot->'pemasok','sumber_tagihan65',jsonb_build_object('jenis','aset','versi',v.id,'pengakuan',e.id,
    'invoice_asli',e.snapshot->'data'->>'nomor_tagihan','tanggal_invoice',e.snapshot->'data'->>'tanggal_tagihan','alokasi_dp',allocated,'histori_alokasi',allocation_hash)),allocated::bigint;
 ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jenis sumber tagihan tidak didukung';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._sumber_tagihan_pembelian65(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._kunci_sumber_tagihan_pembelian65(p_t uuid,p_tagihan uuid)RETURNS void
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$DECLARE r lajur.tagihan_pembelian65%ROWTYPE;BEGIN
 SELECT * INTO STRICT r FROM lajur.tagihan_pembelian65 WHERE(perusahaan_id,id)=(p_t,p_tagihan);
 IF r.jenis='aset'THEN
  -- Allocation, recognition/reversal and payment share this exact document lock.
  PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||p_t::text||'/'||p_tagihan::text,0));
 END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_sumber_tagihan_pembelian65(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur._snapshot_pembayaran27(p_id uuid,p_tagihan uuid,p_hari date,p_kas text,p_jumlah bigint,p_ref text,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h record;s lajur.pembayaran_pembelian%ROWTYPE;
 kas jsonb;utang jsonb;periods jsonb;history text;history_count bigint;paid numeric;after_paid numeric;mode text;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF p_id IS NULL OR p_tagihan IS NULL OR p_id=p_tagihan OR p_ref IS NULL OR p_ref<>btrim(p_ref)
 OR length(p_ref)>240 OR p_ref~'[[:cntrl:]]' OR p_ref~U&'[\007F-\009F]' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau referensi pembayaran tidak sesuai';END IF;
 SELECT * INTO STRICT h FROM lajur._sumber_tagihan_pembelian65(t,p_tagihan);
 mode:=CASE WHEN p_asal IS NULL THEN 'bayar' ELSE 'balik' END;
 IF p_asal IS NOT NULL THEN
  SELECT * INTO s FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,id,tagihan_id)=(t,p_asal,p_tagihan);
  IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF s.jenis<>'bayar' OR s.id=p_id OR EXISTS(SELECT FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,asal_id)=(t,s.id) AND id<>p_id) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran sudah dihapus atau bukan pembayaran yang dapat dihapus';END IF;
  p_hari:=s.tanggal;p_kas:=s.akun_kas;p_jumlah:=s.jumlah;
 END IF;
 IF p_hari IS NULL OR NOT isfinite(p_hari) OR p_hari<h.tanggal OR p_hari>'9999-12-31'::date
 OR p_jumlah IS NULL OR p_jumlah NOT BETWEEN 1 AND 100000000000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal pembayaran tidak boleh sebelum tagihan; isi jumlah positif maksimal batas jurnal';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka) ORDER BY id) INTO periods
 FROM lajur.periode WHERE perusahaan_id=t AND p_hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal pembayaran asal harus berada dalam tepat satu periode terbuka';END IF;
 kas:=lajur._rekening_pembayaran27(t,p_kas,'kas');utang:=lajur._rekening_pembayaran27(t,h.akun_utang,'utang');
 SELECT dibayar,histori,jumlah_histori INTO paid,history,history_count FROM lajur._saldo_pembayaran_pembelian65(t,h.id,p_id);
 IF paid<0 OR paid>h.total-h.alokasi_dp THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Buku pembantu pembayaran tidak sesuai tagihan';END IF;
 after_paid:=paid+CASE WHEN mode='bayar' THEN p_jumlah ELSE -p_jumlah END;
 IF after_paid<0 OR after_paid>h.total-h.alokasi_dp THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah pembayaran melebihi sisa utang atau sumber pembalik tidak sesuai';END IF;
 RETURN jsonb_build_object('id',p_id,'tagihan',h.id,'akar',h.akar_id,'nomor',h.nomor,'total',h.total,
  'perusahaan',t,'pengguna',a,'pemasok',h.snapshot->'pemasok','jenis',mode,'asal',p_asal,
  'tanggal',p_hari,'akun_kas',kas,'akun_utang',utang,'jumlah',p_jumlah,'referensi',p_ref,
  'dibayar_sebelum',paid,'dibayar_sesudah',after_paid,'sisa_sebelum',h.total-h.alokasi_dp-paid,'sisa_sesudah',h.total-h.alokasi_dp-after_paid,
  'periode',periods,'histori_sha256',history,'histori_jumlah',history_count)
 ||CASE WHEN h.snapshot?'sumber_tagihan65'THEN jsonb_build_object('sumber_tagihan',h.snapshot->'sumber_tagihan65','alokasi_dp',h.alokasi_dp)ELSE'{}'::jsonb END;
END $$;

CREATE OR REPLACE FUNCTION lajur._simpan_pembayaran27(p_id uuid,p_tagihan uuid,p_key uuid,p_fp text,p_hari date,p_kas text,p_jumlah bigint,p_ref text,p_asal uuid)
RETURNS uuid LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;snap jsonb;receipt lajur.pembayaran_pembelian%ROWTYPE;src lajur.pembayaran_pembelian%ROWTYPE;ap text;cash text;note text;
BEGIN
 IF p_id IS NULL OR p_tagihan IS NULL OR p_key IS NULL OR p_id=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'
 OR(p_asal IS NOT NULL AND(p_hari IS NOT NULL OR p_kas IS NOT NULL OR p_jumlah IS NOT NULL)) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan atau dampak pembayaran belum lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 payload:=lajur._payload_pembayaran27(p_id,p_tagihan,p_fp,p_hari,p_kas,p_jumlah,p_ref,p_asal);
 SELECT * INTO receipt FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,payload) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request pembayaran sudah dipakai untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 PERFORM lajur.kunci_request_stok26(t,ARRAY[p_key]);
 SELECT * INTO receipt FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,payload) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request pembayaran sudah dipakai untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 PERFORM lajur.validasi_request_stok26(t,ARRAY[p_key]);
 PERFORM lajur._kunci_sumber_tagihan_pembelian65(t,p_tagihan);
 PERFORM lajur.kunci_dokumen_stok26(t,ARRAY[p_id],array_remove(ARRAY[p_tagihan,p_asal],NULL));
 IF EXISTS(SELECT FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,id)=(t,p_id))
 OR EXISTS(SELECT FROM lajur.jurnal WHERE id=p_id) OR EXISTS(SELECT FROM lajur.draf WHERE id=p_id) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas pembayaran sudah digunakan';END IF;
 SELECT akun_utang INTO STRICT ap FROM lajur._sumber_tagihan_pembelian65(t,p_tagihan);
 IF p_asal IS NULL THEN cash:=p_kas;
 ELSE
  SELECT * INTO src FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,id,tagihan_id)=(t,p_asal,p_tagihan);
  IF src.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;cash:=src.akun_kas;
 END IF;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND kode IN(ap,cash) ORDER BY kode FOR SHARE;
 snap:=lajur._snapshot_pembayaran27(p_id,p_tagihan,p_hari,p_kas,p_jumlah,p_ref,p_asal);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sisa, rekening atau periode berubah. Isian tetap; hitung dampak terbaru';END IF;
 note:=CASE WHEN p_asal IS NULL THEN 'Pembayaran pembelian · ' ELSE 'Hapus pembayaran pembelian · ' END||(snap->>'nomor')||CASE WHEN p_ref='' THEN '' ELSE ' · '||p_ref END;
 IF p_asal IS NULL THEN
  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(p_id,t,a,note,
   jsonb_build_array(jsonb_build_object('akun',ap,'debit',p_jumlah,'kredit',0),jsonb_build_object('akun',cash,'debit',0,'kredit',p_jumlah)));
  PERFORM lajur.posting_draf(p_id,1,p_hari,p_key);
 ELSE
  PERFORM lajur.balik_jurnal_berjejak(src.jurnal_id,p_id,p_key,src.tanggal,note);
 END IF;
 INSERT INTO lajur.pembayaran_pembelian(perusahaan_id,id,tagihan_id,asal_id,jenis,tanggal,akun_kas,akun_utang,jumlah,referensi,jurnal_id,permintaan_id,pengguna_id,payload,snapshot)
 VALUES(t,p_id,p_tagihan,p_asal,snap->>'jenis',(snap->>'tanggal')::date,cash,ap,(snap->>'jumlah')::bigint,p_ref,p_id,p_key,a,payload,snap);
 RETURN p_id;
END $$;
-- Generalized existing62 advance/allocation policy. Source adapters supply facts;
-- one engine validates, posts, reverses and records the exact request.
CREATE FUNCTION lajur._kejadian_pengadaan65(p_scope text,p_t uuid,p_root uuid)
RETURNS TABLE(id uuid,jenis text,asal_id uuid,dp_id uuid,tanggal date,jumlah bigint,bisnis text,jurnal_id uuid,snapshot jsonb,payload jsonb)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$BEGIN
 IF p_scope='aset_legacy'THEN
  RETURN QUERY SELECT e.id,e.jenis,e.asal_id,e.dp_id,e.tanggal,e.jumlah,e.bisnis,e.jurnal_id,e.snapshot,e.payload
   FROM lajur.event_nonstok_kandidat e WHERE(e.perusahaan_id,e.perolehan_id)=(p_t,p_root);
 ELSIF p_scope='dokumen'THEN
  RETURN QUERY SELECT e.id,e.jenis,e.asal_id,e.dp_id,e.tanggal,e.jumlah,e.bisnis,e.jurnal_id,e.snapshot,e.payload
   FROM lajur.peristiwa_pembelian_aset65 e WHERE(e.perusahaan_id,e.dokumen_id)=(p_t,p_root);
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis sumber pengadaan tidak dikenal';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._kejadian_pengadaan65(text,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._saldo_pengadaan65(p_scope text,p_t uuid,p_root uuid)RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 WITH history AS(SELECT * FROM lajur._kejadian_pengadaan65(p_scope,p_t,p_root)),
 active AS(SELECT e.* FROM history e WHERE e.jenis NOT IN('buat','balik')AND NOT EXISTS(SELECT FROM history b WHERE b.asal_id=e.id)),
 amounts AS(SELECT coalesce(sum(jumlah)FILTER(WHERE jenis='dp'),0)adv,coalesce(sum(jumlah)FILTER(WHERE jenis='akui'),0)gross,
  coalesce(sum(jumlah)FILTER(WHERE jenis='alokasi'),0)allocated,coalesce(sum(jumlah)FILTER(WHERE jenis='bayar'),0)oldpaid,
  count(*)FILTER(WHERE jenis='akui')ack,count(*)FILTER(WHERE jenis IN('alokasi','bayar'))used FROM active),
 payments AS(SELECT CASE WHEN p_scope='dokumen'THEN dibayar ELSE 0::numeric END dibayar,CASE WHEN p_scope='dokumen'THEN jumlah_histori ELSE 0::bigint END jumlah_histori,CASE WHEN p_scope='dokumen'THEN histori ELSE''END histori FROM lajur._saldo_pembayaran_pembelian65(p_t,p_root,NULL))
 SELECT jsonb_build_object('dp',adv-allocated,'aset',gross,'utang',gross-allocated-oldpaid-dibayar,
 'kas_keluar',adv+oldpaid+dibayar,'akui_aktif',ack,'pemakaian_aktif',used+jumlah_histori,
 'bayar',oldpaid+dibayar,'alokasi',allocated,'histori_bayar',jumlah_histori,'gross',gross,'net_due',gross-allocated,
 'histori',encode(sha256(convert_to(coalesce((SELECT jsonb_agg(to_jsonb(h)ORDER BY h.id)FROM history h),'[]')::text,'UTF8')),'hex'),
 'histori_pembayaran',histori)FROM amounts CROSS JOIN payments
$$;
REVOKE ALL ON FUNCTION lajur._saldo_pengadaan65(text,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_uang_muka_pengadaan65(p_scope text,p_root uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;h lajur.perolehan_nonstok_kandidat%ROWTYPE;
 asset lajur.aset_register%ROWTYPE;profile lajur.profil_akun_aset62%ROWTYPE;src record;dp record;ack record;
 balance jsonb;periods jsonb;allowed text[];k text;day date;n bigint;business text;debit text;credit text;cash text;advance text;ap text;
 earliest date;legacy jsonb:='{}';source jsonb;used numeric;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_root IS NULL OR p_event IS NULL OR p_root=p_event OR p_aksi IS NULL OR p_aksi NOT IN('dp','alokasi','balik')OR jsonb_typeof(p_data)IS DISTINCT FROM'object'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tindakan uang muka/alokasi tidak sesuai';END IF;
 IF p_scope='aset_legacy'THEN
  SELECT * INTO STRICT h FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_root);
  IF EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,perolehan_id)=(t,p_root))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Keuangan unit Pembelian dikelola pada tagihan induk';END IF;
  SELECT * INTO STRICT asset FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,h.aset_id);
  SELECT * INTO STRICT profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,h.aset_id)ORDER BY revisi DESC LIMIT 1;
  IF asset.mode='dengan'AND(profile.akun_beban IS NULL OR profile.akun_akumulasi IS NULL)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Lengkapi pemetaan akun penyusutan';END IF;
  IF NOT lajur._akun_aset_nonkas62(t,profile.akun_aset)OR NOT lajur._akun_aset_nonkas62(t,profile.akun_dp)
   OR NOT lajur.akun_biaya_terutang_sesuai(t,profile.akun_utang,'utang')THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan aset, uang muka atau utang tidak sesuai';END IF;
  advance:=profile.akun_dp;ap:=profile.akun_utang;earliest:=NULL; -- Preserve the legacy date contract, including original-date reversals.
  
  PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,h.pemasok_id)AND aktif AND'pemasok'=ANY(tipe);
  source:=to_jsonb(h);legacy:=jsonb_build_object('perolehan',to_jsonb(h),'aset',to_jsonb(asset),'profil',to_jsonb(profile),'profil_revisi',profile.revisi,'penerimaan',NULL);
 ELSIF p_scope='dokumen'THEN
  SELECT * INTO STRICT v FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_root)ORDER BY revisi DESC LIMIT 1;
  IF v.status<>'disetujui'OR NOT EXISTS(SELECT FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_root)AND jenis IN('pesanan','pembelian'))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan Pembelian yang disetujui dan masih aktif';END IF;
  earliest:=v.tanggal;advance:=p_data->>'akun_dp';
  PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,v.pemasok_id)AND aktif AND'pemasok'=ANY(tipe);
  source:=v.snapshot;legacy:=jsonb_build_object('dokumen',p_root,'versi_dokumen',v.id,'revisi_dokumen',v.revisi,'sumber',v.snapshot,'kontrak',65);
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis sumber pengadaan tidak dikenal';END IF;
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok tidak aktif';END IF;
 allowed:=CASE p_aksi WHEN'dp'THEN CASE WHEN p_scope='dokumen'THEN ARRAY['tanggal','jumlah','akun_kas','akun_dp','bukti']ELSE ARRAY['tanggal','jumlah','akun_kas','bukti']END
  WHEN'alokasi'THEN ARRAY['tanggal','jumlah','bukti','dp_sumber']ELSE ARRAY['bukti']END;
 IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom uang muka/alokasi tidak sesuai';END IF;
 FOREACH k IN ARRAY allowed LOOP
  IF jsonb_typeof(p_data->k)IS DISTINCT FROM'string'OR length(p_data->>k)>240 OR(p_data->>k)~'[[:cntrl:]]'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian uang muka harus berupa teks yang sah';END IF;
 END LOOP;
 business:=btrim(p_data->>'bukti');IF business=''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bukti kejadian wajib';END IF;
 balance:=lajur._saldo_pengadaan65(p_scope,t,p_root);
 IF(balance->>'dp')::numeric<0 OR(balance->>'utang')::numeric<0 OR(balance->>'akui_aktif')::integer>1 THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rekonsiliasi pengadaan tidak sesuai';END IF;
 IF p_aksi='balik'THEN
  SELECT * INTO STRICT src FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)WHERE id=p_asal;
  IF src.jenis NOT IN('dp','alokasi')OR EXISTS(SELECT FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)WHERE asal_id=src.id)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber bukan uang muka/alokasi aktif';END IF;
  IF src.jenis='dp'AND EXISTS(SELECT FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)e WHERE e.dp_id=src.id AND e.jenis='alokasi'
   AND NOT EXISTS(SELECT FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)b WHERE b.asal_id=e.id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP masih terpakai; balik alokasi dahulu';END IF;
  day:=src.tanggal;n:=src.jumlah;debit:=src.snapshot->>'kredit';credit:=src.snapshot->>'debit';
 ELSE
  IF p_asal IS NOT NULL OR p_data->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p_data->>'jumlah'!~'^[1-9][0-9]{0,14}$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal dan nilai minor harus eksplisit';END IF;
  day:=(p_data->>'tanggal')::date;n:=(p_data->>'jumlah')::bigint;
  IF p_aksi='dp'THEN
   IF NOT lajur._akun_aset_nonkas62(t,advance)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun uang muka nonkas yang sah';END IF;
   cash:=p_data->>'akun_kas';debit:=advance;credit:=cash;
  ELSE
   SELECT * INTO STRICT ack FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)e WHERE e.jenis='akui'AND NOT EXISTS(SELECT FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)b WHERE b.asal_id=e.id);
   IF n>(balance->>'utang')::bigint OR day<ack.tanggal THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi melebihi sisa utang atau mendahului pengakuan';END IF;
   SELECT * INTO STRICT dp FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)WHERE id=(p_data->>'dp_sumber')::uuid AND jenis='dp';
   IF day<dp.tanggal OR EXISTS(SELECT FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)WHERE asal_id=dp.id)THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber DP tidak aktif atau tanggal tidak sesuai';END IF;
   SELECT coalesce(sum(e.jumlah),0)INTO used FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)e WHERE e.jenis='alokasi'AND e.dp_id=dp.id
    AND NOT EXISTS(SELECT FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)b WHERE b.asal_id=e.id);
   IF n>dp.jumlah-used THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber DP tidak cukup';END IF;
   debit:=ack.snapshot->>'kredit';credit:=dp.snapshot->>'debit';
  END IF;
 END IF;
 IF n IS NULL OR n NOT BETWEEN 1 AND 100000000000000 OR day IS NULL OR NOT isfinite(day)OR day>CURRENT_DATE OR(earliest IS NOT NULL AND day<earliest)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau nominal pengadaan tidak sah';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods FROM lajur.periode WHERE perusahaan_id=t AND day BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal sumber harus dalam tepat satu periode terbuka; tidak digeser';END IF;
 IF p_aksi='dp'AND NOT lajur.akun_biaya_terutang_sesuai(t,cash,'kas')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih kas/bank kanonis aktif';END IF;
 IF p_aksi='alokasi'AND(NOT lajur.akun_biaya_terutang_sesuai(t,debit,'utang')OR NOT lajur._akun_aset_nonkas62(t,credit))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun utang atau DP asal tidak dapat diposting';END IF;
 IF debit IS NULL OR credit IS NULL OR debit=credit THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pemetaan jurnal pengadaan tidak sesuai';END IF;
 RETURN legacy||jsonb_build_object('perusahaan',t,'aktor',a,'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,
  'tanggal',day,'jumlah',n,'bisnis',business,'debit',debit,'kredit',credit,'saldo',balance,'sumber_dp',CASE WHEN p_aksi='alokasi'THEN to_jsonb(dp)END,
  'sumber_pembalik',CASE WHEN p_aksi='balik'THEN to_jsonb(src)END,'periode',periods,'histori',balance->>'histori','lingkup_pengadaan',p_scope);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_uang_muka_pengadaan65(text,uuid,uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._simpan_uang_muka_pengadaan65(p_scope text,p_root uuid,p_event uuid,p_key uuid,p_aksi text,p_data jsonb,p_asal uuid,p_fp text)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;snap jsonb;known record;src record;fresh boolean;note text;supplier uuid;
BEGIN
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_scope IS NULL OR p_scope NOT IN('aset_legacy','dokumen')OR p_key IS NULL OR p_event IS NULL OR p_event=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas dan pratinjau permintaan wajib';END IF;
 payload:=CASE WHEN p_scope='aset_legacy'THEN jsonb_build_object('perolehan',p_root,'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,'fingerprint',p_fp)
 ELSE jsonb_build_object('dokumen',p_root,'event',p_event,'aksi',p_aksi,'isian',p_data,'asal',p_asal,'fingerprint',p_fp,'kontrak',65)END;
 fresh:=lajur._mulai_request_keuangan_aset62(p_key,'nonstok',payload,p_event);
 IF p_scope='aset_legacy'THEN
  SELECT e.id,e.perolehan_id root,e.pengguna_id,e.payload INTO known FROM lajur.event_nonstok_kandidat e WHERE(e.perusahaan_id,e.permintaan_id)=(t,p_key);
 ELSE SELECT e.id,e.dokumen_id root,e.pengguna_id,e.payload INTO known FROM lajur.peristiwa_pembelian_aset65 e WHERE(e.perusahaan_id,e.permintaan_id)=(t,p_key);END IF;
 IF FOUND THEN
  IF fresh OR(known.id,known.root,known.pengguna_id,known.payload)IS DISTINCT FROM(p_event,p_root,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request dipakai isian atau pengguna lain';END IF;
  RETURN p_event;
 END IF;
 IF NOT fresh THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request dipakai jalur lain';END IF;
 IF current_setting('transaction_isolation')<>'read committed'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Posting baru memerlukan READ COMMITTED';END IF;
 IF p_aksi IS NULL OR p_aksi NOT IN('dp','alokasi','balik')OR jsonb_typeof(p_data)IS DISTINCT FROM'object'
 OR jsonb_typeof(p_data->'bukti')IS DISTINCT FROM'string'OR length(btrim(p_data->>'bukti'))NOT BETWEEN 1 AND 240 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bukti kejadian pengadaan wajib';END IF;
 -- One business-event lock spans both storage adapters, before either source document.
 PERFORM pg_advisory_xact_lock(hashtextextended('pengadaan65/business/'||t::text||'/'||p_aksi||'/'||btrim(p_data->>'bukti'),0));
 IF p_scope='aset_legacy'THEN
  PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
  PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p_root::text,0));
  PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_root)FOR UPDATE;
  PERFORM 1 FROM lajur.aset_register a JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.aset_id)=(a.perusahaan_id,a.id)WHERE(h.perusahaan_id,h.id)=(t,p_root)FOR SHARE OF a;
  PERFORM 1 FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,(SELECT aset_id FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_root)))ORDER BY revisi FOR SHARE;
 ELSE
  PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||p_root::text,0));
 END IF;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 IF p_scope='aset_legacy'THEN SELECT pemasok_id INTO STRICT supplier FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_root);
 ELSE SELECT pemasok_id INTO STRICT supplier FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_root)ORDER BY revisi DESC LIMIT 1;END IF;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,supplier)FOR SHARE;
 snap:=lajur._snapshot_uang_muka_pengadaan65(p_scope,p_root,p_event,p_aksi,p_data,p_asal);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo/bukti/akun/periode berubah; isian tetap';END IF;
 IF EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_event))OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,id)=(t,p_event))
 OR EXISTS(SELECT FROM lajur.jurnal WHERE id=p_event)OR EXISTS(SELECT FROM lajur.draf WHERE id=p_event)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas event telah dipakai';END IF;
 IF EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,jenis,bisnis)=(t,p_aksi,snap->>'bisnis'))
 OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,jenis,bisnis)=(t,p_aksi,snap->>'bisnis'))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti event bisnis sudah dipakai';END IF;
 note:=CASE WHEN p_scope='aset_legacy'THEN'Aset nonstok sintetis'ELSE'Pembelian'END||' · '||p_aksi||' · '||(snap->>'bisnis');
 IF p_aksi='balik'THEN
  SELECT * INTO STRICT src FROM lajur._kejadian_pengadaan65(p_scope,t,p_root)WHERE id=p_asal;
  PERFORM lajur.balik_jurnal_berjejak(src.jurnal_id,p_event,p_key,src.tanggal,'Pembalik '||note);
 ELSE
  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(p_event,t,a,note,
   jsonb_build_array(jsonb_build_object('akun',snap->>'debit','debit',(snap->>'jumlah')::bigint,'kredit',0),jsonb_build_object('akun',snap->>'kredit','debit',0,'kredit',(snap->>'jumlah')::bigint)));
  PERFORM lajur.posting_draf(p_event,1,(snap->>'tanggal')::date,p_key);
 END IF;
 IF p_scope='aset_legacy'THEN
  INSERT INTO lajur.event_nonstok_kandidat(perusahaan_id,id,perolehan_id,permintaan_id,pengguna_id,jenis,asal_id,dp_id,tanggal,jumlah,bisnis,jurnal_id,payload,snapshot)
   VALUES(t,p_event,p_root,p_key,a,p_aksi,p_asal,CASE WHEN p_aksi='alokasi'THEN(p_data->>'dp_sumber')::uuid END,(snap->>'tanggal')::date,(snap->>'jumlah')::bigint,snap->>'bisnis',p_event,payload,snap);
 ELSE
  INSERT INTO lajur.peristiwa_pembelian_aset65(perusahaan_id,dokumen_id,id,permintaan_id,pengguna_id,jenis,asal_id,dp_id,tanggal,jumlah,bisnis,jurnal_id,payload,snapshot)
   VALUES(t,p_root,p_event,p_key,a,p_aksi,p_asal,CASE WHEN p_aksi='alokasi'THEN(p_data->>'dp_sumber')::uuid END,(snap->>'tanggal')::date,(snap->>'jumlah')::bigint,snap->>'bisnis',p_event,payload,snap);
 END IF;
 PERFORM lajur._selesai_request_keuangan_aset62(p_key,'nonstok',payload,p_event);
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur._simpan_uang_muka_pengadaan65(text,uuid,uuid,uuid,text,jsonb,uuid,text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.saldo_pengadaan65(p_scope text,p_root uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE t uuid;BEGIN
 PERFORM lajur._kontrak_aset62();SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_nonstok_kandidat();
 IF p_scope='dokumen'THEN
  IF NOT EXISTS(SELECT FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_root))THEN RAISE NO_DATA_FOUND;END IF;
 ELSIF p_scope='aset_legacy'THEN
  IF NOT EXISTS(SELECT FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_root))THEN RAISE NO_DATA_FOUND;END IF;
  IF EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,perolehan_id)=(t,p_root))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Keuangan unit mengikuti tagihan induk Pembelian';END IF;
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis sumber pengadaan tidak dikenal';END IF;
 RETURN lajur._saldo_pengadaan65(p_scope,t,p_root);
END $$;
REVOKE ALL ON FUNCTION lajur.saldo_pengadaan65(text,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.saldo_pengadaan65(text,uuid)TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur._kunci_invoice_aset65(t uuid,pemasok uuid,nomor text)RETURNS void
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$BEGIN
 PERFORM pg_advisory_xact_lock(hashtextextended('aset/invoice65/'||t::text||'/'||pemasok::text||'/'||lower(btrim(nomor)),0));
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_invoice_aset65(uuid,uuid,text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.jaga_invoice_aset65()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE grup uuid;
BEGIN
 IF NEW.nomor_tagihan IS NULL THEN RETURN NULL;END IF;
 PERFORM lajur._kunci_invoice_aset65(NEW.perusahaan_id,NEW.pemasok_id,NEW.nomor_tagihan);
 SELECT dokumen_id INTO grup FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,perolehan_id)=(NEW.perusahaan_id,NEW.id);
 IF grup IS NULL THEN
  IF EXISTS(SELECT FROM lajur.invoice_pembelian_aset65 WHERE(perusahaan_id,pemasok_id,lower(nomor))=(NEW.perusahaan_id,NEW.pemasok_id,lower(NEW.nomor_tagihan)))
  OR EXISTS(SELECT FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,pemasok_id,lower(nomor_tagihan))=(NEW.perusahaan_id,NEW.pemasok_id,lower(NEW.nomor_tagihan))AND id<>NEW.id)THEN
   RAISE EXCEPTION USING ERRCODE='23505',MESSAGE='Nomor tagihan pemasok sudah dipakai pembelian lain';END IF;
 ELSE
  IF NOT EXISTS(SELECT FROM lajur.invoice_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,pemasok_id,lower(nomor),tanggal)=(NEW.perusahaan_id,grup,NEW.pemasok_id,lower(NEW.nomor_tagihan),NEW.tanggal_tagihan))
  OR EXISTS(SELECT FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.pemasok_id,lower(h.nomor_tagihan))=(NEW.perusahaan_id,NEW.pemasok_id,lower(NEW.nomor_tagihan))
   AND NOT EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 u WHERE(u.perusahaan_id,u.perolehan_id,u.dokumen_id)=(h.perusahaan_id,h.id,grup)))THEN
   RAISE EXCEPTION USING ERRCODE='23505',MESSAGE='Kepemilikan invoice grup dan unit tidak sesuai';END IF;
 END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_invoice_aset65()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
-- The reviewed source renderer replaces the predecessor unique index atomically
-- with this serialized ownership constraint. This file is not a standalone migration.
DROP INDEX lajur.nomor_invoice_nonstok_kandidat;
CREATE INDEX nomor_invoice_nonstok_kandidat ON lajur.perolehan_nonstok_kandidat(perusahaan_id,pemasok_id,lower(nomor_tagihan))WHERE nomor_tagihan IS NOT NULL;
CREATE CONSTRAINT TRIGGER pemilik_invoice65 AFTER INSERT OR UPDATE ON lajur.perolehan_nonstok_kandidat DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_invoice_aset65();

CREATE FUNCTION lajur.simpan_penerimaan_pembelian65(p_doc uuid,p_event uuid,p_key uuid,p_doc_rev integer,p_rev integer,p_aksi text,p_raw jsonb)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;old lajur.penerimaan_pembelian65%ROWTYPE;known lajur.penerimaan_pembelian65%ROWTYPE;
 body jsonb;isi jsonb;units jsonb:='[]';item jsonb;u jsonb;k text;keys uuid[]:='{}';id_unit uuid;q numeric;jumlah numeric;hari date;kontrol date;state text;n integer:=0;fresh boolean;
BEGIN
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_doc IS NULL OR p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_doc=p_key OR p_doc=p_event OR p_doc_rev IS NULL OR p_doc_rev<1 OR p_rev IS NULL OR p_rev NOT BETWEEN 0 AND 2147483646
 OR p_aksi IS NULL OR p_aksi NOT IN('catat','ubah','batal')OR jsonb_typeof(p_raw)IS DISTINCT FROM'object'OR octet_length(p_raw::text)>262144 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, revisi atau isian penerimaan tidak sesuai';END IF;
 body:=jsonb_build_object('dokumen',p_doc,'event',p_event,'revisi_dokumen',p_doc_rev,'basis_revisi',p_rev,'aksi',p_aksi,'isian',p_raw,'kontrak',65);
 fresh:=lajur.klaim_request_aset_kandidat(p_key,'penerimaan',body,p_event);
 SELECT * INTO known FROM lajur.penerimaan_pembelian65 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF fresh OR(known.id,known.dokumen_id,known.pengguna_id,known.payload)IS DISTINCT FROM(p_event,p_doc,a,body)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request penerimaan dipakai isian lain';END IF;
  RETURN p_event;
 END IF;
 IF NOT fresh THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai jalur lain';END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||p_doc::text,0));
 SELECT * INTO STRICT v FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)ORDER BY revisi DESC LIMIT 1;
 IF v.revisi<>p_doc_rev OR v.status<>'disetujui'OR NOT EXISTS(SELECT FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_doc)AND jenis IN('pesanan','pembelian'))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembelian berubah atau belum disetujui; buka dokumen terbaru';END IF;
 SELECT * INTO old FROM lajur.penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)ORDER BY revisi DESC LIMIT 1;
 IF coalesce(old.revisi,0)<>p_rev
 OR(p_aksi='catat'AND NOT(p_rev=0 OR old.status='dibatalkan'))
 OR(p_aksi IN('ubah','batal')AND(p_rev=0 OR old.status IS DISTINCT FROM'diterima'))
 OR EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penerimaan berubah atau sudah menjadi sumber aset; koreksi harus berjejak';END IF;
 IF p_aksi='batal'THEN
  IF NOT(p_raw?'alasan')OR p_raw-'alasan'<>'{}'::jsonb OR jsonb_typeof(p_raw->'alasan')<>'string'OR length(btrim(p_raw->>'alasan'))NOT BETWEEN 1 AND 240 OR(p_raw->>'alasan')~'[[:cntrl:]]'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alasan pembatalan penerimaan wajib';END IF;
  isi:=old.snapshot->'isian';state:='dibatalkan';
 ELSE
  IF NOT(p_raw?&ARRAY['tanggal','tanggal_penguasaan','nomor_bukti','referensi','penguasaan','unit'])OR p_raw-ARRAY['tanggal','tanggal_penguasaan','nomor_bukti','referensi','penguasaan','unit']::text[]<>'{}'::jsonb
  OR jsonb_typeof(p_raw->'unit')IS DISTINCT FROM'array'OR jsonb_array_length(p_raw->'unit')NOT BETWEEN 1 AND 200 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Lengkapi tanggal, bukti dan rincian unit penerimaan';END IF;
  FOREACH k IN ARRAY ARRAY['tanggal','tanggal_penguasaan','nomor_bukti','referensi','penguasaan']LOOP
   IF jsonb_typeof(p_raw->k)IS DISTINCT FROM'string'OR length(p_raw->>k)>240 OR(p_raw->>k)~'[[:cntrl:]]'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom penerimaan harus berupa teks yang sah';END IF;
  END LOOP;
  IF p_raw->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p_raw->>'tanggal_penguasaan'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p_raw->>'penguasaan'<>'terverifikasi'OR length(btrim(p_raw->>'nomor_bukti'))NOT BETWEEN 1 AND 120 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi tanggal dan nomor bukti serta konfirmasi penguasaan';END IF;
  hari:=(p_raw->>'tanggal')::date;kontrol:=(p_raw->>'tanggal_penguasaan')::date;
  IF NOT isfinite(hari)OR NOT isfinite(kontrol)OR hari<v.tanggal OR kontrol<hari OR kontrol>CURRENT_DATE THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tanggal penerimaan dan penguasaan; tidak digeser otomatis';END IF;
  FOR u IN SELECT value FROM jsonb_array_elements(p_raw->'unit')LOOP
   IF jsonb_typeof(u)IS DISTINCT FROM'object'OR NOT(u?&ARRAY['id','item','jumlah','serial','lokasi'])OR u-ARRAY['id','item','jumlah','serial','lokasi']::text[]<>'{}'::jsonb
   OR EXISTS(SELECT FROM jsonb_each(u)x WHERE jsonb_typeof(x.value)<>'string')OR u->>'jumlah'!~'^[0-9]{1,16}([.][0-9]{1,6})?$'
   OR length(u->>'serial')>160 OR length(u->>'lokasi')>240 OR(u->>'serial')~'[[:cntrl:]]'OR(u->>'lokasi')~'[[:cntrl:]]'THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa identitas, jumlah, serial atau lokasi unit';END IF;
   id_unit:=(u->>'id')::uuid;q:=(u->>'jumlah')::numeric;
   IF id_unit=ANY(keys)OR q<=0 OR q>1000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah unit harus positif dan identitas tidak berulang';END IF;
   SELECT value INTO item FROM jsonb_array_elements(v.snapshot->'isian'->'item')WHERE value->>'id'=(u->>'item')::uuid::text;
   IF item IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Unit harus berasal dari baris Pembelian perusahaan ini';END IF;
   keys:=array_append(keys,id_unit);units:=units||jsonb_build_array(u||jsonb_build_object('id',id_unit,'item',(u->>'item')::uuid,'jumlah',trim_scale(q)::text,'serial',btrim(u->>'serial'),'lokasi',btrim(u->>'lokasi')));
  END LOOP;
  isi:=p_raw||jsonb_build_object('unit',units,'nomor_bukti',btrim(p_raw->>'nomor_bukti'),'referensi',btrim(p_raw->>'referensi'));state:='diterima';
 END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(v.snapshot->'isian'->'item')LOOP
  SELECT coalesce(sum((value->>'jumlah')::numeric),0)INTO jumlah FROM jsonb_array_elements(isi->'unit')WHERE value->>'item'=item->>'id';
  IF jumlah<>(item->>'jumlah')::numeric THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penerimaan sebagian belum tersedia; jumlah unit setiap baris harus tepat seluruh Pesanan, tidak dibulatkan';END IF;
 END LOOP;
 INSERT INTO lajur.penerimaan_pembelian65(perusahaan_id,dokumen_id,revisi,id,versi_dokumen,revisi_dokumen,permintaan_id,pengguna_id,aksi,status,tanggal,tanggal_penguasaan,nomor_bukti,referensi,payload,snapshot)
 VALUES(t,p_doc,p_rev+1,p_event,v.id,v.revisi,p_key,a,p_aksi,state,(isi->>'tanggal')::date,(isi->>'tanggal_penguasaan')::date,isi->>'nomor_bukti',isi->>'referensi',body,
  jsonb_build_object('isian',isi,'sumber',v.snapshot,'versi_dokumen',v.id,'revisi_dokumen',v.revisi,'nilai_buku','belum_diakui','kontrak',65));
 FOR u IN SELECT value FROM jsonb_array_elements(isi->'unit')LOOP
  n:=n+1;SELECT value INTO STRICT item FROM jsonb_array_elements(v.snapshot->'isian'->'item')WHERE value->>'id'=u->>'item';
  INSERT INTO lajur.unit_penerimaan_pembelian65 VALUES(t,p_doc,p_rev+1,(u->>'id')::uuid,n,v.id,v.revisi,(u->>'item')::uuid,(u->>'jumlah')::numeric,u->>'serial',u->>'lokasi',jsonb_build_object('sumber',item,'isian',u));
 END LOOP;
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_penerimaan_pembelian65(uuid,uuid,uuid,integer,integer,text,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.simpan_penerimaan_pembelian65(uuid,uuid,uuid,integer,integer,text,jsonb)TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur._saldo_pembelian_aset65(t uuid,p_doc uuid)RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$SELECT lajur._saldo_pengadaan65('dokumen',t,p_doc)$$;
REVOKE ALL ON FUNCTION lajur._saldo_pembelian_aset65(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._pembayaran_grup_pembelian65(p_doc uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS TABLE(tanggal date,kas text,jumlah bigint,referensi text,asal uuid)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE t uuid;k text;expected text[];BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_nonstok_kandidat();
 IF NOT EXISTS(SELECT FROM lajur.tagihan_pembelian65 WHERE(perusahaan_id,id,jenis)=(t,p_doc,'aset'))THEN RAISE NO_DATA_FOUND;END IF;
 IF p_aksi='bayar'THEN expected:=ARRAY['tanggal','jumlah','akun_kas','bukti'];
 ELSIF p_aksi='balik'AND EXISTS(SELECT FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,tagihan_id,id,jenis)=(t,p_doc,p_asal,'bayar'))THEN expected:=ARRAY['bukti'];
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tindakan bukan pembayaran Pembelian';END IF;
 IF p_event IS NULL OR p_event=p_doc OR jsonb_typeof(p_data)IS DISTINCT FROM'object'
 OR(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(expected)x)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian pembayaran tidak sesuai';END IF;
 FOREACH k IN ARRAY expected LOOP
  IF jsonb_typeof(p_data->k)IS DISTINCT FROM'string'OR length(p_data->>k)>240 OR(p_data->>k)~'[[:cntrl:]]'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian pembayaran harus berupa teks yang sah';END IF;
 END LOOP;
 IF p_aksi='bayar'THEN
  IF p_asal IS NOT NULL OR p_data->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p_data->>'jumlah'!~'^[1-9][0-9]{0,14}$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal dan jumlah pembayaran harus sah';END IF;
  tanggal:=(p_data->>'tanggal')::date;kas:=p_data->>'akun_kas';jumlah:=(p_data->>'jumlah')::bigint;
 END IF;
 referensi:=btrim(p_data->>'bukti');IF referensi=''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Referensi pembayaran wajib';END IF;
 asal:=p_asal;RETURN NEXT;
END $$;
REVOKE ALL ON FUNCTION lajur._pembayaran_grup_pembelian65(uuid,uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_keuangan_pembelian65(p_doc uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;r lajur.penerimaan_pembelian65%ROWTYPE;src lajur.peristiwa_pembelian_aset65%ROWTYPE;dp lajur.peristiwa_pembelian_aset65%ROWTYPE;
 balance jsonb;allowed text[];k text;hari date;invoice_day date;n bigint;debit text;credit text;business text;periods jsonb;proof jsonb;unit_basis jsonb:='[]';items jsonb;item jsonb;price jsonb;u record;
 line_total bigint;line_used bigint;unit_value bigint;total bigint:=0;last_unit uuid;source_qty numeric;cash text;ap text;advance text;recognized jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_aksi IN('dp','alokasi')OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,id)=(t,p_doc,p_asal)AND jenis IN('dp','alokasi')))THEN
  RETURN lajur._snapshot_uang_muka_pengadaan65('dokumen',p_doc,p_event,p_aksi,p_data,p_asal);
 END IF;
 IF p_aksi='bayar'OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,tagihan_id,id)=(t,p_doc,p_asal)))THEN
  SELECT * INTO STRICT u FROM lajur._pembayaran_grup_pembelian65(p_doc,p_event,p_aksi,p_data,p_asal);
  RETURN lajur._snapshot_pembayaran27(p_event,p_doc,u.tanggal,u.kas,u.jumlah,u.referensi,u.asal);
 END IF;
 SELECT * INTO v FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)ORDER BY revisi DESC LIMIT 1;
 IF v.id IS NULL OR v.status<>'disetujui'OR NOT EXISTS(SELECT FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_doc)AND jenis IN('pesanan','pembelian'))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembelian belum disetujui atau sudah berubah';END IF;
 IF p_event IS NULL OR p_event=p_doc OR p_aksi IS NULL OR p_aksi NOT IN('akui','balik')OR jsonb_typeof(p_data)IS DISTINCT FROM'object'OR octet_length(p_data::text)>262144 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tindakan atau isian keuangan Pembelian tidak sesuai';END IF;
 allowed:=CASE p_aksi WHEN'dp'THEN ARRAY['tanggal','jumlah','akun_dp','akun_kas','bukti']WHEN'bayar'THEN ARRAY['tanggal','jumlah','akun_kas','bukti']
 WHEN'alokasi'THEN ARRAY['tanggal','jumlah','dp_sumber','bukti']WHEN'akui'THEN ARRAY['tanggal','tanggal_tagihan','nomor_tagihan','penerimaan','scope_pajak','biaya','bunga','akun_utang','akun_dp','item','bukti']ELSE ARRAY['bukti']END;
 IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom keuangan tidak sesuai';END IF;
 FOREACH k IN ARRAY allowed LOOP
  IF k='item'THEN CONTINUE;END IF;
  IF jsonb_typeof(p_data->k)IS DISTINCT FROM'string'OR length(p_data->>k)>240 OR(p_data->>k)~'[[:cntrl:]]'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian keuangan harus berupa teks yang sah';END IF;
 END LOOP;
 business:=btrim(p_data->>'bukti');IF business=''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Referensi bukti kejadian wajib';END IF;
 balance:=lajur._saldo_pembelian_aset65(t,p_doc);
 IF(balance->>'dp')::numeric<0 OR(balance->>'utang')::numeric<0 OR(balance->>'akui_aktif')::integer>1 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo Pembelian tidak dapat direkonsiliasi';END IF;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,v.pemasok_id)AND aktif AND'pemasok'=ANY(tipe);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok tidak aktif';END IF;
 IF p_aksi='balik'THEN
  SELECT * INTO src FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,id)=(t,p_doc,p_asal);
  IF src.id IS NULL OR src.jenis='balik'OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,asal_id)=(t,src.id))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber tidak tersedia atau sudah dibalik';END IF;
  hari:=src.tanggal;n:=src.jumlah;
  IF src.jenis='dp'AND EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 x WHERE(x.perusahaan_id,x.dp_id,x.jenis)=(t,src.id,'alokasi')AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(t,x.id)))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP masih dialokasikan; balik alokasi terlebih dahulu';END IF;
  IF src.jenis='akui'THEN
   IF(balance->>'histori_bayar')::bigint>0 OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 x WHERE(x.perusahaan_id,x.dokumen_id,x.jenis)=(t,p_doc,'alokasi'))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan memiliki riwayat pembayaran atau alokasi DP; koreksi pengakuan setelah settlement belum didukung';END IF;
   IF EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 u JOIN lajur.rencana_susut_aset_kandidat p ON(p.perusahaan_id,p.aset_id)=(u.perusahaan_id,u.aset_id)WHERE(u.perusahaan_id,u.dokumen_id)=(t,p_doc))THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan menjadi dasar rencana penyusutan; penghentian tidak membatalkan rencana';END IF;
  ELSE debit:=src.snapshot->>'kredit';credit:=src.snapshot->>'debit';END IF;
 ELSE
  IF p_asal IS NOT NULL OR p_data->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal kejadian wajib diisi secara eksplisit';END IF;
  hari:=(p_data->>'tanggal')::date;
  IF p_aksi<>'akui'THEN
   IF p_data->>'jumlah'!~'^[1-9][0-9]{0,14}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nominal harus positif dalam nilai minor';END IF;
   n:=(p_data->>'jumlah')::bigint;
  END IF;
 END IF;
 IF NOT isfinite(hari)OR hari>CURRENT_DATE OR hari<v.tanggal THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal kejadian tidak sah atau mendahului Pembelian';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods FROM lajur.periode WHERE perusahaan_id=t AND hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal sumber harus dalam tepat satu periode terbuka; tidak digeser';END IF;
 IF p_aksi='akui'THEN
  IF(balance->>'akui_aktif')::integer<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembelian sudah memiliki pengakuan aktif';END IF;
  SELECT * INTO r FROM lajur.penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)ORDER BY revisi DESC LIMIT 1;
  IF r.id IS NULL OR r.id<>(p_data->>'penerimaan')::uuid OR r.status<>'diterima'OR r.versi_dokumen<>v.id OR hari<r.tanggal_penguasaan THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Butuh penerimaan penuh dan penguasaan terverifikasi pada versi Pembelian yang sama';END IF;
  IF p_data->>'scope_pajak'<>'tanpa_ppn_biaya_bunga'OR p_data->>'biaya'<>'0'OR p_data->>'bunga'<>'0'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='PPN, biaya atau bunga aset belum dipetakan; bukan dianggap bebas pajak';END IF;
  IF p_data->>'tanggal_tagihan'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR length(btrim(p_data->>'nomor_tagihan'))NOT BETWEEN 1 AND 120 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nomor dan tanggal tagihan pemasok wajib';END IF;
  invoice_day:=(p_data->>'tanggal_tagihan')::date;
  IF invoice_day<r.tanggal OR hari<invoice_day THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan sebelum penerimaan atau pengakuan sebelum tagihan belum didukung';END IF;
  IF EXISTS(SELECT FROM lajur.invoice_pembelian_aset65 x WHERE(x.perusahaan_id,x.dokumen_id)=(t,p_doc)AND(x.pemasok_id,x.nomor,x.tanggal)IS DISTINCT FROM(v.pemasok_id,btrim(p_data->>'nomor_tagihan'),invoice_day))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas invoice historis tidak ditulis ulang; gunakan koreksi yang sah';END IF;
  ap:=p_data->>'akun_utang';advance:=p_data->>'akun_dp';
  IF NOT lajur.akun_biaya_terutang_sesuai(t,ap,'utang')OR NOT lajur._akun_aset_nonkas62(t,advance)OR ap=advance THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun utang dan uang muka yang berbeda dan sah';END IF;
  IF jsonb_typeof(p_data->'item')IS DISTINCT FROM'array'OR jsonb_array_length(p_data->'item')<>jsonb_array_length(v.snapshot->'isian'->'item')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Harga aktual dan akun harus mencakup seluruh baris Pembelian';END IF;
  IF EXISTS(SELECT FROM jsonb_array_elements(p_data->'item')x GROUP BY x->>'id'HAVING count(*)>1)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas baris harga aktual berulang';END IF;
  FOR item IN SELECT value FROM jsonb_array_elements(v.snapshot->'isian'->'item')LOOP
   SELECT value INTO price FROM jsonb_array_elements(p_data->'item')WHERE value->>'id'=item->>'id';
   IF price IS NULL OR jsonb_typeof(price)<>'object'OR NOT(price?&ARRAY['id','harga','akun_aset'])OR price-ARRAY['id','harga','akun_aset']::text[]<>'{}'::jsonb
   OR EXISTS(SELECT FROM jsonb_each(price)x WHERE jsonb_typeof(x.value)<>'string')OR price->>'harga'!~'^[0-9]{1,16}([.][0-9]{1,2})?$'
   OR(price->>'harga')::numeric>9999999999999.99 OR NOT lajur._akun_aset_nonkas62(t,price->>'akun_aset')OR price->>'akun_aset'=ANY(ARRAY[ap,advance])THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa harga tagihan dan akun aset pada setiap baris';END IF;
   line_total:=round((item->>'jumlah')::numeric*(price->>'harga')::numeric*100);line_used:=0;
   SELECT id INTO STRICT last_unit FROM lajur.unit_penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,revisi,item_id)=(t,p_doc,r.revisi,(item->>'id')::uuid)ORDER BY urutan DESC LIMIT 1;
   FOR u IN SELECT * FROM lajur.unit_penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,revisi,item_id)=(t,p_doc,r.revisi,(item->>'id')::uuid)ORDER BY urutan LOOP
    unit_value:=CASE WHEN u.id=last_unit THEN line_total-line_used ELSE round(u.jumlah*(price->>'harga')::numeric*100)END;
    IF unit_value<=0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Basis unit harus positif; nilai nol tidak dinaikkan otomatis';END IF;
    line_used:=line_used+unit_value;
    unit_basis:=unit_basis||jsonb_build_array(jsonb_build_object('unit',u.id,'item',u.item_id,'jumlah',trim_scale(u.jumlah)::text,'basis',unit_value,'akun_aset',price->>'akun_aset','akun_dp',advance,'akun_utang',ap,'sumber',u.snapshot,'revisi_penerimaan',r.revisi));
   END LOOP;
   IF line_used<>line_total THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi basis unit tidak sama dengan tagihan';END IF;
   total:=total+line_total;
  END LOOP;
  n:=total;proof:=to_jsonb(r);debit:=NULL;credit:=ap;
 END IF;
 IF n IS NULL OR n<=0 OR n>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai kejadian di luar batas jurnal';END IF;
 IF cash IS NOT NULL AND NOT lajur.akun_biaya_terutang_sesuai(t,cash,'kas')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih rekening Kas atau Bank yang aktif';END IF;
 RETURN jsonb_build_object('perusahaan',t,'aktor',a,'dokumen',p_doc,'versi_dokumen',v.id,'revisi_dokumen',v.revisi,'sumber',v.snapshot,'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,
 'tanggal',hari,'jumlah',n,'bisnis',business,'debit',debit,'kredit',credit,'saldo',balance,'penerimaan',proof,'basis_unit',unit_basis,'sumber_dp',to_jsonb(dp),'sumber_pembalik',to_jsonb(src),'periode',periods,'kontrak',65);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_keuangan_pembelian65(uuid,uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_keuangan_pembelian65(uuid,uuid,text,jsonb,uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 PERFORM lajur._kontrak_aset62();RETURN lajur._snapshot_keuangan_pembelian65($1,$2,$3,$4,$5);
END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_keuangan_pembelian65(uuid,uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.pratinjau_keuangan_pembelian65(uuid,uuid,text,jsonb,uuid)TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur._kunci_anak_pembelian65(p_key uuid,p_unit uuid,p_slot text)RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$SELECT md5('lajur/pembelian65/key/'||p_key::text||'/'||p_unit::text||'/'||p_slot)::uuid$$;
REVOKE ALL ON FUNCTION lajur._kunci_anak_pembelian65(uuid,uuid,text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.simpan_keuangan_pembelian65(p_doc uuid,p_event uuid,p_key uuid,p_aksi text,p_data jsonb,p_asal uuid,p_fp text)RETURNS uuid
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;r lajur.penerimaan_pembelian65%ROWTYPE;known lajur.peristiwa_pembelian_aset65%ROWTYPE;src lajur.peristiwa_pembelian_aset65%ROWTYPE;
 snap jsonb;body jsonb;keys uuid[];u record;b jsonb;k text;asset uuid;acquisition uuid;proof_id uuid;child_event uuid;child_key uuid;child_data jsonb;child_snap jsonb;child_fp text;
 existing lajur.identitas_unit_pembelian65%ROWTYPE;profile lajur.profil_akun_aset62%ROWTYPE;meta_only boolean;fresh boolean;actual_sum bigint:=0;back_count integer:=0;ds jsonb;event_kind text;
BEGIN
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_aksi IN('dp','alokasi')OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,id)=(t,p_doc,p_asal)AND jenis IN('dp','alokasi')))THEN
  RETURN lajur._simpan_uang_muka_pengadaan65('dokumen',p_doc,p_event,p_key,p_aksi,p_data,p_asal,p_fp);
 END IF;
 IF p_aksi='bayar'OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,tagihan_id,id)=(t,p_doc,p_asal)))THEN
  SELECT * INTO STRICT u FROM lajur._pembayaran_grup_pembelian65(p_doc,p_event,p_aksi,p_data,p_asal);
  RETURN lajur._simpan_pembayaran27(p_event,p_doc,p_key,p_fp,u.tanggal,u.kas,u.jumlah,u.referensi,u.asal);
 END IF;
 IF p_doc IS NULL OR p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_doc=p_key OR p_doc=p_event OR p_aksi IS NULL OR p_aksi NOT IN('akui','balik')
 OR p_fp IS NULL OR(p_fp<>''AND p_fp!~'^[0-9a-f]{64}$')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan keuangan tidak sesuai';END IF;
 body:=jsonb_build_object('dokumen',p_doc,'event',p_event,'aksi',p_aksi,'isian',p_data,'asal',p_asal,'fingerprint',p_fp,'kontrak',65);
 keys:=ARRAY[p_key];
 IF p_aksi='akui'THEN
  FOR u IN SELECT x.id FROM lajur.unit_penerimaan_pembelian65 x JOIN lajur.penerimaan_pembelian65 z ON(z.perusahaan_id,z.dokumen_id,z.revisi)=(x.perusahaan_id,x.dokumen_id,x.revisi)
   WHERE(x.perusahaan_id,x.dokumen_id,z.id)=(t,p_doc,(p_data->>'penerimaan')::uuid)ORDER BY x.urutan LOOP
   FOREACH k IN ARRAY ARRAY['register','tiba','akun','perolehan','bukti','review','uang']LOOP keys:=array_append(keys,lajur._kunci_anak_pembelian65(p_key,u.id,k));END LOOP;
  END LOOP;
 ELSIF p_aksi='balik'THEN
  SELECT * INTO src FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,id)=(t,p_doc,p_asal);
  IF src.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF src.jenis='akui'THEN
   FOR u IN SELECT unit_id FROM lajur.pengakuan_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,peristiwa_id)=(t,p_doc,src.id)ORDER BY unit_id LOOP
    keys:=array_append(keys,lajur._kunci_anak_pembelian65(p_key,u.unit_id,'balik'));
   END LOOP;
  END IF;
 END IF;
 IF cardinality(keys)<>(SELECT count(DISTINCT x)FROM unnest(keys)x)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan anak berulang';END IF;
 -- Effective62/63 request contract: all7146071 keys precede documents and AST numbers.
 PERFORM lajur._kunci_request_aset62(t,keys);
 IF p_aksi='balik'AND src.jenis<>'akui'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber bukan pengakuan';END IF;
 meta_only:=true;fresh:=lajur.klaim_request_aset_kandidat(p_key,'perolehan',body,p_event);
 SELECT * INTO known FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF fresh OR(known.id,known.dokumen_id,known.pengguna_id,known.payload)IS DISTINCT FROM(p_event,p_doc,a,body)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request keuangan dipakai isian lain';END IF;
  RETURN p_event;
 END IF;
 IF NOT fresh THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request dipakai jalur lain';END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||p_doc::text,0));
 SELECT * INTO STRICT v FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)ORDER BY revisi DESC LIMIT 1;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,v.pemasok_id)FOR SHARE;
 snap:=lajur._snapshot_keuangan_pembelian65(p_doc,p_event,p_aksi,p_data,p_asal);
 IF p_fp<>''AND p_fp<>encode(sha256(convert_to(snap::text,'UTF8')),'hex')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dampak keuangan berubah; periksa ulang isian yang tetap tersimpan';END IF;
 IF EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,jenis,bisnis)=(t,p_aksi,snap->>'bisnis'))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti kejadian keuangan sudah dipakai';END IF;
 IF p_aksi='akui'THEN
  SELECT * INTO STRICT r FROM lajur.penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,id)=(t,p_doc,(p_data->>'penerimaan')::uuid);
  PERFORM lajur._kunci_invoice_aset65(t,v.pemasok_id,p_data->>'nomor_tagihan');
  IF EXISTS(SELECT FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.pemasok_id,lower(h.nomor_tagihan))=(t,v.pemasok_id,lower(btrim(p_data->>'nomor_tagihan')))
   AND NOT EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 x WHERE(x.perusahaan_id,x.perolehan_id,x.dokumen_id)=(t,h.id,p_doc)))THEN RAISE EXCEPTION USING ERRCODE='23505',MESSAGE='Invoice pemasok telah dimiliki Pembelian lain';END IF;
  INSERT INTO lajur.invoice_pembelian_aset65 VALUES(t,p_doc,v.pemasok_id,btrim(p_data->>'nomor_tagihan'),(p_data->>'tanggal_tagihan')::date)ON CONFLICT(perusahaan_id,dokumen_id)DO NOTHING;
  FOR b IN SELECT value FROM jsonb_array_elements(snap->'basis_unit')LOOP
   SELECT * INTO STRICT u FROM lajur.unit_penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,revisi,id)=(t,p_doc,r.revisi,(b->>'unit')::uuid);
   SELECT * INTO existing FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,unit_id)=(t,p_doc,u.id);
   asset:=coalesce(existing.aset_id,md5('lajur/pembelian65/asset/'||t::text||'/'||p_doc::text||'/'||u.id::text)::uuid);
   acquisition:=coalesce(existing.perolehan_id,md5('lajur/pembelian65/acquisition/'||asset::text)::uuid);
   proof_id:=md5('lajur/pembelian65/proof/'||asset::text||'/'||r.id::text)::uuid;
   IF existing.aset_id IS NULL THEN
    PERFORM lajur.simpan_aset_register62(asset,0,lajur._kunci_anak_pembelian65(p_key,u.id,'register'),'tambah',jsonb_build_object('nomor','','nama',u.snapshot->'sumber'->>'nama','kategori',u.snapshot->'sumber'->>'jenis','catatan','Dari Pembelian '||p_doc::text,'mode','belum_ditentukan'));
    PERFORM lajur.simpan_aset_register62(asset,1,lajur._kunci_anak_pembelian65(p_key,u.id,'tiba'),'catat_tiba',jsonb_build_object('tanggal',r.tanggal::text));
    PERFORM lajur.simpan_profil_akun_aset62(asset,lajur._kunci_anak_pembelian65(p_key,u.id,'akun'),0,jsonb_build_object('akun_aset',b->>'akun_aset','akun_dp',b->>'akun_dp','akun_utang',b->>'akun_utang','akun_beban',NULL,'akun_akumulasi',NULL,'referensi','Pembelian '||p_doc::text));
    PERFORM lajur.buat_perolehan_aset62(acquisition,lajur._kunci_anak_pembelian65(p_key,u.id,'perolehan'),asset,v.pemasok_id,
     CASE WHEN(SELECT jenis FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_doc))='pembelian'THEN'langsung'ELSE'pesanan'END,
     CASE WHEN(SELECT jenis FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_doc))='pembelian'THEN NULL ELSE v.tanggal END,
     'Pembelian '||p_doc::text,'IDR');
    INSERT INTO lajur.identitas_unit_pembelian65 VALUES(t,p_doc,u.id,r.revisi,asset,acquisition);
    child_data:=jsonb_build_object('jenis','bast','nomor',r.nomor_bukti,'digest',encode(sha256(convert_to(jsonb_build_object('penerimaan',r.id,'snapshot',r.snapshot,'unit',u.id)::text,'UTF8')),'hex'),
     'tanggal_serah_terima',r.tanggal::text,'tanggal_diterima',r.tanggal::text,'referensi','Turunan data penerimaan '||r.id::text,'mengganti','');
    PERFORM lajur.simpan_penerimaan_aset62(acquisition,proof_id,md5('lajur/pembelian65/proof-record/'||proof_id::text)::uuid,lajur._kunci_anak_pembelian65(p_key,u.id,'bukti'),0,'catat',child_data);
    PERFORM lajur.simpan_penerimaan_aset62(acquisition,proof_id,md5('lajur/pembelian65/proof-review/'||proof_id::text)::uuid,lajur._kunci_anak_pembelian65(p_key,u.id,'review'),1,'terima',
     jsonb_build_object('penguasaan','terverifikasi','tanggal_penguasaan',r.tanggal_penguasaan::text,'referensi_review','Pengakuan berdasar review penerimaan '||r.id::text));
   ELSE
    SELECT * INTO STRICT profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,asset)ORDER BY revisi DESC LIMIT 1;
    IF(profile.akun_aset,profile.akun_dp,profile.akun_utang)IS DISTINCT FROM(b->>'akun_aset',b->>'akun_dp',b->>'akun_utang')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan akun unit historis berubah; koreksi akun memerlukan jalur berjejak';END IF;
   END IF;
   INSERT INTO lajur.konteks_pembelian_anak65 VALUES(t,pg_backend_pid(),txid_current(),p_doc,acquisition,'akui');
   child_event:=md5('lajur/pembelian65/recognition/'||p_event::text||'/'||u.id::text)::uuid;child_key:=lajur._kunci_anak_pembelian65(p_key,u.id,'uang');
   child_data:=jsonb_build_object('tanggal',p_data->>'tanggal','jumlah',b->>'basis','nomor_tagihan',btrim(p_data->>'nomor_tagihan'),'tanggal_tagihan',p_data->>'tanggal_tagihan',
    'bukti','Alokasi unit '||child_event::text,'scope_pajak','tanpa_ppn_biaya_bunga','bunga','0','biaya','0','penerimaan_id',proof_id);
   child_snap:=lajur.snapshot_perolehan_aset62(acquisition,child_event,'akui',child_data,NULL);child_fp:=encode(sha256(convert_to(child_snap::text,'UTF8')),'hex');
   PERFORM lajur.simpan_perolehan_aset62(acquisition,child_event,child_key,'akui',child_data,NULL,child_fp);
   DELETE FROM lajur.konteks_pembelian_anak65 WHERE(perusahaan_id,backend,transaksi,perolehan_id)=(t,pg_backend_pid(),txid_current(),acquisition);
   INSERT INTO lajur.pengakuan_unit_pembelian65 VALUES(t,p_doc,p_event,u.id,child_event,(b->>'basis')::bigint);
   actual_sum:=actual_sum+(b->>'basis')::bigint;
  END LOOP;
  IF actual_sum<>(snap->>'jumlah')::bigint THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah pengakuan unit berbeda dari invoice induk';END IF;
 ELSIF meta_only THEN
  FOR u IN SELECT x.unit_id,x.pengakuan_anak,i.perolehan_id FROM lajur.pengakuan_unit_pembelian65 x JOIN lajur.identitas_unit_pembelian65 i ON(i.perusahaan_id,i.dokumen_id,i.unit_id)=(x.perusahaan_id,x.dokumen_id,x.unit_id)
   WHERE(x.perusahaan_id,x.dokumen_id,x.peristiwa_id)=(t,p_doc,p_asal)ORDER BY x.unit_id LOOP
   INSERT INTO lajur.konteks_pembelian_anak65 VALUES(t,pg_backend_pid(),txid_current(),p_doc,u.perolehan_id,'balik');
   child_event:=md5('lajur/pembelian65/reverse/'||p_event::text||'/'||u.unit_id::text)::uuid;child_key:=lajur._kunci_anak_pembelian65(p_key,u.unit_id,'balik');child_data:=jsonb_build_object('bukti','Pembalik alokasi unit '||child_event::text);
   child_snap:=lajur.snapshot_perolehan_aset62(u.perolehan_id,child_event,'balik',child_data,u.pengakuan_anak);child_fp:=encode(sha256(convert_to(child_snap::text,'UTF8')),'hex');
   PERFORM lajur.simpan_perolehan_aset62(u.perolehan_id,child_event,child_key,'balik',child_data,u.pengakuan_anak,child_fp);
   DELETE FROM lajur.konteks_pembelian_anak65 WHERE(perusahaan_id,backend,transaksi,perolehan_id)=(t,pg_backend_pid(),txid_current(),u.perolehan_id);
   back_count:=back_count+1;
  END LOOP;
  IF back_count=0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pengakuan anak sumber tidak ditemukan';END IF;
 END IF;
 INSERT INTO lajur.peristiwa_pembelian_aset65(perusahaan_id,dokumen_id,id,permintaan_id,pengguna_id,jenis,asal_id,dp_id,tanggal,jumlah,bisnis,jurnal_id,payload,snapshot)
 VALUES(t,p_doc,p_event,p_key,a,p_aksi,p_asal,CASE WHEN p_aksi='alokasi'THEN(p_data->>'dp_sumber')::uuid END,(snap->>'tanggal')::date,(snap->>'jumlah')::bigint,snap->>'bisnis',CASE WHEN NOT meta_only THEN p_event END,body,snap);
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_keuangan_pembelian65(uuid,uuid,uuid,text,jsonb,uuid,text)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.simpan_keuangan_pembelian65(uuid,uuid,uuid,text,jsonb,uuid,text)TO lajur_pilot_a,lajur_pilot_b;

-- AP is projected from the canonical journal legs, never copied unit liabilities.
CREATE FUNCTION lajur.posisi_utang_aset65(p_cutoff date)
RETURNS TABLE(modul text,id uuid,item integer,pemasok_id uuid,nama_pemasok text,tanggal date,jatuh_tempo date,nomor text,jumlah numeric,dibayar numeric,sisa numeric,akun_utang text)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;BEGIN
 PERFORM lajur._kontrak_aset62();SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 IF p_cutoff IS NULL OR NOT isfinite(p_cutoff)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal laporan tidak sah';END IF;
 RETURN QUERY WITH roots AS(
  SELECT 'aset'::text module,d.id root,v.pemasok_id supplier,v.snapshot->'pemasok'->>'nama' supplier_name,
   d.nomor||' · '||i.nomor number FROM lajur.dokumen_pembelian65 d
   JOIN lajur.invoice_pembelian_aset65 i ON(i.perusahaan_id,i.dokumen_id)=(d.perusahaan_id,d.id)
   JOIN LATERAL(SELECT x.* FROM lajur.versi_dokumen_pembelian65 x WHERE(x.perusahaan_id,x.dokumen_id)=(d.perusahaan_id,d.id)ORDER BY x.revisi DESC LIMIT 1)v ON true
   WHERE d.perusahaan_id=t
  UNION ALL
  SELECT 'aset_lama',h.id,h.pemasok_id,k.nama,coalesce(h.nomor_tagihan,h.referensi)
   FROM lajur.perolehan_nonstok_kandidat h JOIN lajur.kontak k ON(k.perusahaan_id,k.id)=(h.perusahaan_id,h.pemasok_id)
   WHERE h.perusahaan_id=t AND NOT EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 u WHERE(u.perusahaan_id,u.perolehan_id)=(t,h.id))
 ), events AS(
  -- Unit recognition/reversal carries the cost and AP, exactly once per unit.
  SELECT r.module,r.root,e.jurnal_id journal,CASE WHEN e.jenis='balik'THEN b.snapshot->>'kredit'ELSE e.snapshot->>'kredit'END account,'akui'::text kind
   FROM roots r JOIN lajur.identitas_unit_pembelian65 u ON u.perusahaan_id=t AND u.dokumen_id=r.root AND r.module='aset'
   JOIN lajur.event_nonstok_kandidat e ON(e.perusahaan_id,e.perolehan_id)=(t,u.perolehan_id)
   LEFT JOIN lajur.event_nonstok_kandidat b ON(b.perusahaan_id,b.id)=(t,e.asal_id)
   WHERE e.jenis='akui'OR(e.jenis='balik'AND b.jenis='akui')
  UNION ALL
  -- Parent allocation uses the original DP; it is not repeated for each unit.
  SELECT r.module,r.root,e.jurnal_id,CASE WHEN e.jenis='balik'THEN b.snapshot->>'debit'ELSE e.snapshot->>'debit'END,'alokasi'
   FROM roots r JOIN lajur.peristiwa_pembelian_aset65 e ON(e.perusahaan_id,e.dokumen_id)=(t,r.root)AND r.module='aset'
   LEFT JOIN lajur.peristiwa_pembelian_aset65 b ON(b.perusahaan_id,b.id)=(t,e.asal_id)
   WHERE e.jenis='alokasi'OR(e.jenis='balik'AND b.jenis='alokasi')
  UNION ALL
  -- Existing legacy asset invoices retain their own immutable historical events.
  SELECT r.module,r.root,e.jurnal_id,
   CASE coalesce(b.jenis,e.jenis)WHEN'akui'THEN coalesce(b.snapshot,e.snapshot)->>'kredit'ELSE coalesce(b.snapshot,e.snapshot)->>'debit'END,
   coalesce(b.jenis,e.jenis)
   FROM roots r JOIN lajur.event_nonstok_kandidat e ON(e.perusahaan_id,e.perolehan_id)=(t,r.root)AND r.module='aset_lama'
   LEFT JOIN lajur.event_nonstok_kandidat b ON(b.perusahaan_id,b.id)=(t,e.asal_id)
   WHERE e.jenis IN('akui','alokasi','bayar')OR(e.jenis='balik'AND b.jenis IN('akui','alokasi','bayar'))
  UNION ALL
  -- The same payment27 record used by stock purchases; no copied asset payment.
  SELECT r.module,r.root,p.jurnal_id,p.akun_utang,'bayar' FROM roots r JOIN lajur.pembayaran_pembelian p ON(p.perusahaan_id,p.tagihan_id)=(t,r.root)AND r.module='aset'
 ), ledger AS(
  SELECT e.module,e.root,e.account,e.kind,j.tanggal AS hari_jurnal,sum(b.kredit::numeric-b.debit::numeric)delta
   FROM events e JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(t,e.journal)
   JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id,b.akun)=(t,j.id,e.account)
   WHERE j.tanggal<=p_cutoff GROUP BY e.module,e.root,e.account,e.kind,j.id,j.tanggal
 ), grouped AS(
  SELECT l.module,l.root,l.account,min(l.hari_jurnal)FILTER(WHERE l.kind='akui')first_day,
   coalesce(sum(l.delta)FILTER(WHERE l.kind='akui'),0)gross,sum(l.delta)remaining FROM ledger l GROUP BY l.module,l.root,l.account
 )
 SELECT r.module,r.root,row_number()OVER(PARTITION BY r.module,r.root ORDER BY g.account)::integer,r.supplier,r.supplier_name,g.first_day,NULL::date,r.number,
  g.gross,g.gross-g.remaining,g.remaining,g.account FROM grouped g JOIN roots r ON(r.module,r.root)=(g.module,g.root);
END $$;
REVOKE ALL ON FUNCTION lajur.posisi_utang_aset65(date)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.posisi_utang_aset65(date)TO lajur_pilot_a,lajur_pilot_b;

ALTER TABLE lajur.aset_register DROP CONSTRAINT aset_register_mode_check;
ALTER TABLE lajur.aset_register ADD CONSTRAINT aset_register_mode_check CHECK(mode IN('dengan','tanpa','belum_ditentukan'));
CREATE OR REPLACE FUNCTION lajur.simpan_aset_register(p_id uuid,p_rev integer,p_key uuid,p_aksi text,p_data jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;old lajur.aset_register%ROWTYPE;item lajur.aset_register%ROWTYPE;
 rec lajur.audit_aset_register%ROWTYPE;payload jsonb;before_value jsonb;day_value date;k text;allowed text[];blocked boolean;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur.konteks() k
 JOIN lajur.pengguna u ON u.id=k.pengguna_id WHERE coalesce(to_jsonb(u)->>'jenis_subjek','manusia')='manusia';
 IF p_id IS NULL OR p_key IS NULL OR p_id=p_key OR p_rev IS NULL OR p_rev<0
 OR p_aksi NOT IN('tambah','ubah_info','catat_tiba','catat_siap') OR p_aksi IS NULL
 OR p_data IS NULL OR jsonb_typeof(p_data)<>'object' THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau tindakan register tidak sah';END IF;
 payload:=jsonb_build_object('aset',p_id,'revisi',p_rev,'aksi',p_aksi,'data',p_data);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'register',payload,p_id);
 -- Per-document receipt lock follows the shared candidate request lock.
 PERFORM pg_advisory_xact_lock(hashtextextended('aset-register/request/'||t::text||'/'||p_key::text,0));
 SELECT * INTO rec FROM lajur.audit_aset_register WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF (rec.pengguna_id,rec.payload) IS DISTINCT FROM(a,payload) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah digunakan untuk isian lain';END IF;
  RETURN rec.aset_id;
 END IF;
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
 PERFORM pg_advisory_xact_lock(hashtextextended('aset-register/asset/'||t::text||'/'||p_id::text,0));
 SELECT * INTO old FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_id) FOR UPDATE;
 IF p_aksi='tambah' THEN
  IF old.id IS NOT NULL OR p_rev<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas aset sudah digunakan';END IF;
 ELSE
  IF old.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF p_rev<>old.revisi THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Data berubah. Muat ulang sebelum melanjutkan';END IF;
  before_value:=to_jsonb(old);
 END IF;
 allowed:=CASE WHEN p_aksi IN('tambah','ubah_info') THEN ARRAY['nomor','nama','kategori','catatan','mode'] ELSE ARRAY['tanggal'] END;
 IF (SELECT array_agg(x ORDER BY x) FROM jsonb_object_keys(p_data)x) IS DISTINCT FROM
    (SELECT array_agg(x ORDER BY x) FROM unnest(allowed)x) THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field register tidak sesuai. Tanggal penyusutan tidak diterima';END IF;
 FOREACH k IN ARRAY allowed LOOP
  IF jsonb_typeof(p_data->k)<>'string' OR(p_data->>k)~'[[:cntrl:]]' OR(p_data->>k)~U&'[\007F-\009F]' THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi register harus teks yang sah';END IF;
 END LOOP;
 IF p_aksi IN('tambah','ubah_info') THEN
  IF length(btrim(p_data->>'nomor')) NOT BETWEEN 1 AND 80 OR length(btrim(p_data->>'nama')) NOT BETWEEN 1 AND 160
  OR length(p_data->>'kategori')>80 OR length(p_data->>'catatan')>1000 OR p_data->>'mode' NOT IN('dengan','tanpa','belum_ditentukan') THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa informasi dan pilihan penyusutan';END IF;
  IF p_aksi='ubah_info'AND old.mode IS DISTINCT FROM p_data->>'mode'
  AND EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilihan penyusutan menjadi dasar rencana; tidak diubah atau dijeda melalui informasi aset';END IF;
  IF p_aksi='ubah_info'AND old.mode IS DISTINCT FROM p_data->>'mode'AND to_regclass('lajur.entry_susut_kandidat')IS NOT NULL THEN
   EXECUTE 'SELECT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE perusahaan_id=$1 AND aset_id=$2)'INTO blocked USING t,p_id;
   IF blocked THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilihan buku punya entry; perlu koreksi berotorisasi';END IF;
  END IF;
  IF p_aksi='tambah' THEN
   INSERT INTO lajur.aset_register(perusahaan_id,id,revisi,nomor,nama,kategori,catatan,mode)
   VALUES(t,p_id,1,btrim(p_data->>'nomor'),btrim(p_data->>'nama'),p_data->>'kategori',p_data->>'catatan',p_data->>'mode');
  ELSE
   UPDATE lajur.aset_register SET revisi=revisi+1,nomor=btrim(p_data->>'nomor'),nama=btrim(p_data->>'nama'),
    kategori=p_data->>'kategori',catatan=p_data->>'catatan',mode=p_data->>'mode' WHERE(perusahaan_id,id)=(t,p_id);
  END IF;
 ELSE
  IF(p_data->>'tanggal')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal nyata harus diisi eksplisit';END IF;
  day_value:=(p_data->>'tanggal')::date;
  IF NOT isfinite(day_value) OR day_value>CURRENT_DATE THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal fakta belum boleh di masa depan';END IF;
  IF p_aksi='catat_tiba' THEN
   IF old.tanggal_tiba IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal tiba sudah ada; perubahan memerlukan jalur koreksi berjejak';END IF;
   UPDATE lajur.aset_register SET tanggal_tiba=day_value,revisi=revisi+1 WHERE(perusahaan_id,id)=(t,p_id);
  ELSE
   IF old.tanggal_tiba IS NULL OR day_value<old.tanggal_tiba OR old.tanggal_siap IS NOT NULL THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kesiapan harus setelah kedatangan; koreksi memakai jalur berjejak';END IF;
   UPDATE lajur.aset_register SET tanggal_siap=day_value,revisi=revisi+1 WHERE(perusahaan_id,id)=(t,p_id);
  END IF;
 END IF;
 SELECT * INTO STRICT item FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_id);
 INSERT INTO lajur.audit_aset_register(perusahaan_id,id,aset_id,revisi,permintaan_id,pengguna_id,aksi,payload,sebelum,sesudah)
 VALUES(t,p_key,p_id,item.revisi,p_key,a,p_aksi,payload,before_value,to_jsonb(item));
 RETURN p_id;
END $$;

CREATE OR REPLACE FUNCTION lajur.saldo_nonstok_kandidat(p_id uuid)RETURNS jsonb LANGUAGE sql STABLE SET search_path=pg_catalog AS $$SELECT lajur._saldo_pengadaan65('aset_legacy',(SELECT perusahaan_id FROM lajur.konteks()),p_id)$$;

CREATE OR REPLACE FUNCTION lajur.saldo_perolehan_aset62(uuid)RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 IF EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,perolehan_id)=((SELECT perusahaan_id FROM lajur.konteks()),$1))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Unit aset memakai tagihan induk Pembelian; saldo utang tidak dihitung per unit';END IF;
 RETURN lajur.saldo_nonstok_kandidat($1);
END $$;

CREATE OR REPLACE FUNCTION lajur.simpan_nonstok_kandidat(p_id uuid,p_event uuid,p_key uuid,p_aksi text,p_data jsonb,p_asal uuid,p_fp text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;snap jsonb;r lajur.event_nonstok_kandidat%ROWTYPE;src lajur.event_nonstok_kandidat%ROWTYPE;profile lajur.profil_nonstok_kandidat%ROWTYPE;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_aksi IN('dp','alokasi')OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,perolehan_id,id)=(t,p_id,p_asal)AND jenis IN('dp','alokasi')))THEN
  RETURN lajur._simpan_uang_muka_pengadaan65('aset_legacy',p_id,p_event,p_key,p_aksi,p_data,p_asal,p_fp);
 END IF;
 IF p_key IS NULL OR p_event IS NULL OR p_event=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Request dan fingerprint wajib';END IF;
 payload:=jsonb_build_object('perolehan',p_id,'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,'fingerprint',p_fp);
 PERFORM lajur._mulai_request_keuangan_aset62(p_key,'nonstok',payload,p_event);
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/request/'||t::text||'/'||p_key::text,0));
 SELECT * INTO r FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.pengguna_id,r.payload)IS DISTINCT FROM(a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN r.id;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed' THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Posting baru memerlukan READ COMMITTED; snapshot lama ditolak';
 END IF;
 PERFORM lajur._kontrak_aset62();
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p_id::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id)FOR UPDATE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 -- Lock the same source/master/account/period objects used in snapshot and canonical posting.
 PERFORM 1 FROM lajur.aset_register a JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.aset_id)=(a.perusahaan_id,a.id)
 WHERE(h.perusahaan_id,h.id)=(t,p_id)FOR SHARE OF a;
 PERFORM 1 FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,(SELECT aset_id FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id)))ORDER BY revisi FOR SHARE;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(SELECT pemasok_id FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id)))FOR SHARE;
 snap:=lajur.snapshot_nonstok_kandidat(p_id,p_event,p_aksi,p_data,p_asal);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo/bukti/akun/periode berubah. Tinjau ulang; isian tetap';END IF;
 IF EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_event))OR EXISTS(SELECT FROM lajur.jurnal WHERE id=p_event)OR EXISTS(SELECT FROM lajur.draf WHERE id=p_event)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas event telah dipakai';END IF;
 -- A new nonce cannot repeat an already-recorded cash/business event.
 IF EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,jenis,bisnis)=(t,p_aksi,snap->>'bisnis'))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti event bisnis sudah dipakai';END IF;
 IF p_aksi='balik'THEN
  SELECT * INTO STRICT src FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_asal);
  PERFORM lajur.balik_jurnal_berjejak(src.jurnal_id,p_event,p_key,src.tanggal,'Pembalik aset nonstok sintetis · '||(snap->>'bisnis'));
 ELSE
  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(p_event,t,a,'Aset nonstok sintetis · '||p_aksi||' · '||(snap->>'bisnis'),
  jsonb_build_array(jsonb_build_object('akun',snap->>'debit','debit',(snap->>'jumlah')::bigint,'kredit',0),jsonb_build_object('akun',snap->>'kredit','debit',0,'kredit',(snap->>'jumlah')::bigint)));
  PERFORM lajur.posting_draf(p_event,1,(snap->>'tanggal')::date,p_key);
 END IF;
 IF p_aksi='akui'THEN
  UPDATE lajur.perolehan_nonstok_kandidat SET nomor_tagihan=btrim(p_data->>'nomor_tagihan'),tanggal_tagihan=(p_data->>'tanggal_tagihan')::date
  WHERE(perusahaan_id,id)=(t,p_id)AND nomor_tagihan IS NULL;
 END IF;
 INSERT INTO lajur.event_nonstok_kandidat(perusahaan_id,id,perolehan_id,permintaan_id,pengguna_id,jenis,asal_id,dp_id,tanggal,jumlah,bisnis,jurnal_id,payload,snapshot,penerimaan_id,penerimaan_audit_id)
 VALUES(t,p_event,p_id,p_key,a,p_aksi,p_asal,CASE WHEN p_aksi='alokasi'THEN(p_data->>'dp_sumber')::uuid END,(snap->>'tanggal')::date,(snap->>'jumlah')::bigint,snap->>'bisnis',p_event,payload,snap,CASE WHEN p_aksi='akui'THEN(p_data->>'penerimaan_id')::uuid END,CASE WHEN p_aksi='akui'THEN(snap->'penerimaan'->'audit'->>'id')::uuid END);
 PERFORM lajur._selesai_request_keuangan_aset62(p_key,'nonstok',payload,p_event);
 RETURN p_event;
END $$;

CREATE OR REPLACE FUNCTION lajur._selesai_request_keuangan_aset62(p_key uuid,p_jalur text,p_payload jsonb,p_hasil uuid)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h integer;valid boolean;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63(CASE WHEN p_jalur='posting_susut'THEN NULL ELSE'manusia'END);h:=hashtext(t::text||'/'||p_key::text);
 IF NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND objsubid=2 AND classid=7146071
  AND objid=((h::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci permintaan finansial tidak dimiliki';END IF;
 SELECT EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.audit_posting ap ON(ap.perusahaan_id,ap.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE(j.perusahaan_id,j.id,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf,ap.pengguna_id)=(t,p_hasil,p_key,a,p_hasil,1,a))INTO valid;
 IF valid IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal kanonis dan audit hasil aset tidak sesuai';END IF;
 IF p_jalur='nonstok'THEN
  SELECT EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload))
  OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload)
   AND jenis IN('dp','alokasi','balik'))INTO valid;
 ELSIF p_jalur='posting_susut'THEN
  SELECT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload))INTO valid;
 ELSIF p_jalur='koreksi_susut'THEN
  SELECT EXISTS(SELECT FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload))INTO valid;
 ELSE valid:=false;END IF;
 IF valid IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber bertipe finansial aset tidak sesuai';END IF;
 INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id)VALUES(t,p_key,a,p_jalur,p_payload,p_hasil);
END $$;

CREATE OR REPLACE FUNCTION lajur.snapshot_nonstok_kandidat(p_id uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h lajur.perolehan_nonstok_kandidat%ROWTYPE;asset lajur.aset_register%ROWTYPE;
 profile lajur.profil_nonstok_kandidat%ROWTYPE;src lajur.event_nonstok_kandidat%ROWTYPE;dp_src lajur.event_nonstok_kandidat%ROWTYPE;used_dp numeric;
 balance jsonb;periods jsonb;history jsonb;hari date;nominal bigint;cash text;business text;debit text;credit text;allowed text[];k text;invoice_day date;proof jsonb;control_day date;blocked boolean;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 SELECT * INTO h FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id);
 IF h.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF p_aksi IN('dp','alokasi')OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,perolehan_id,id)=(t,p_id,p_asal)AND jenis IN('dp','alokasi')))THEN
  RETURN lajur._snapshot_uang_muka_pengadaan65('aset_legacy',p_id,p_event,p_aksi,p_data,p_asal);
 END IF;
 IF EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 u WHERE(u.perusahaan_id,u.perolehan_id)=(t,p_id))
 AND NOT EXISTS(SELECT FROM lajur.konteks_pembelian_anak65 c JOIN lajur.identitas_unit_pembelian65 u
 ON(u.perusahaan_id,u.dokumen_id,u.perolehan_id)=(c.perusahaan_id,c.dokumen_id,c.perolehan_id)
 WHERE(c.perusahaan_id,c.backend,c.transaksi,c.perolehan_id,c.aksi)=(t,pg_backend_pid(),pg_current_xact_id_if_assigned()::text::bigint,p_id,p_aksi))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Unit berasal dari Pembelian bersama; keuangan dan pembalik dicatat melalui dokumen induk, bukan per unit';END IF;

 SELECT * INTO STRICT asset FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,h.aset_id);
 SELECT perusahaan_id,akun_aset,akun_dp,akun_utang,'tanpa_ppn_biaya_bunga',referensi INTO profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,h.aset_id)ORDER BY revisi DESC LIMIT 1;
 IF profile.perusahaan_id IS NULL OR profile.scope<>'tanpa_ppn_biaya_bunga' THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan dan lingkup pokok sintetis belum tersedia; bukan bebas PPN';END IF;
 IF asset.mode='dengan'AND coalesce((SELECT akun_beban IS NOT NULL AND akun_akumulasi IS NOT NULL FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,h.aset_id)ORDER BY revisi DESC LIMIT 1),false)IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Lengkapi akun penyusutan untuk aset Dengan Penyusutan sebelum transaksi';END IF;
 IF p_event IS NULL OR p_event=p_id OR p_aksi IS NULL OR p_aksi NOT IN('dp','akui','alokasi','bayar','balik')OR p_data IS NULL OR jsonb_typeof(p_data)<>'object'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tindakan nonstok tidak sesuai';END IF;
 allowed:=CASE WHEN p_aksi IN('dp','bayar')THEN ARRAY['tanggal','jumlah','akun_kas','bukti']
 WHEN p_aksi='akui'THEN ARRAY['tanggal','jumlah','nomor_tagihan','tanggal_tagihan','bukti','scope_pajak','bunga','biaya','penerimaan_id']
 WHEN p_aksi='alokasi'THEN ARRAY['tanggal','jumlah','bukti','dp_sumber']ELSE ARRAY['bukti']END;
 IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field tidak sesuai; tidak ada field jadwal buku atau fiskal';END IF;
 FOREACH k IN ARRAY allowed LOOP
 IF jsonb_typeof(p_data->k)<>'string' OR(p_data->>k)~'[[:cntrl:]]' OR length(p_data->>k)>240 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian harus teks terkontrol';END IF;END LOOP;
 business:=btrim(p_data->>'bukti');IF business=''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bukti kejadian wajib';END IF;
 balance:=lajur.saldo_nonstok_kandidat(p_id);
 IF(balance->>'dp')::numeric<0 OR(balance->>'utang')::numeric<0 OR(balance->>'akui_aktif')::int>1 THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rekonsiliasi subledger tidak sesuai';END IF;
 IF p_aksi='balik' THEN
  SELECT * INTO src FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id,perolehan_id)=(t,p_asal,p_id);
  IF src.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF src.jenis IN('buat','balik')OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,asal_id)=(t,src.id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber sudah dibalik atau tidak dapat dibalik';END IF;
  IF src.jenis='akui'AND to_regclass('lajur.entry_susut_kandidat')IS NOT NULL THEN
   EXECUTE 'SELECT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE perusahaan_id=$1 AND aset_id=$2)'INTO blocked USING t,asset.id;
   IF blocked THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan punya entry penyusutan; koreksi berotorisasi diperlukan';END IF;
  END IF;
  -- A persisted plan remains a dependency before the first entry, after stop,
  -- and after a zero occurrence. Register.tanggal_mulai is deliberately NULL.
  IF src.jenis='akui'AND EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat p WHERE(p.perusahaan_id,p.aset_id)=(t,asset.id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan menjadi dasar rencana penyusutan. Pembalik pengakuan belum tersedia untuk rencana yang sudah diaktifkan; penghentian tidak membatalkan rencana';END IF;
  IF src.jenis='akui'AND(balance->>'pemakaian_aktif')::int>0 THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Selesaikan dependensi pengakuan melalui pembalik berjejak dahulu';END IF;
  IF src.jenis='dp'AND EXISTS(SELECT FROM lajur.event_nonstok_kandidat e WHERE(e.perusahaan_id,e.dp_id,e.jenis)=(t,src.id,'alokasi')AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat z WHERE(z.perusahaan_id,z.asal_id)=(t,e.id))) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP masih terpakai; balik alokasi dahulu';END IF;
  hari:=src.tanggal;nominal:=src.jumlah;
 ELSE
  IF p_asal IS NOT NULL OR(p_data->>'tanggal')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR(p_data->>'jumlah')!~'^[1-9][0-9]{0,14}$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal dan nilai minor harus eksplisit';END IF;
  hari:=(p_data->>'tanggal')::date;nominal:=(p_data->>'jumlah')::bigint;
  IF nominal>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai melampaui batas jurnal';END IF;
 END IF;
 IF NOT isfinite(hari)OR hari>CURRENT_DATE THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal kejadian tidak sah';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods
 FROM lajur.periode WHERE perusahaan_id=t AND hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal sumber harus dalam tepat satu periode terbuka; tidak dipindahkan';END IF;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,h.pemasok_id)AND aktif AND 'pemasok'=ANY(tipe);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok tidak aktif';END IF;
 IF p_aksi='akui' THEN
  IF EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat p WHERE(p.perusahaan_id,p.aset_id)=(t,asset.id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aset sudah memiliki rencana penyusutan. Pengakuan pengganti memerlukan penyelesaian koreksi rencana berjejak';END IF;
  IF asset.tanggal_tiba IS NULL OR(balance->>'akui_aktif')::int<>0 THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Butuh bukti aset diterima/dikuasai dan belum ada pengakuan aktif';END IF;
  proof:=lajur.bukti_aktif_aset_kandidat(p_id,(p_data->>'penerimaan_id')::uuid);
  IF proof IS NULL OR proof->'audit'->>'status'IS DISTINCT FROM 'diterima'
   OR proof->'audit'->'payload'->'data'->>'penguasaan'IS DISTINCT FROM 'terverifikasi'
   OR(proof->'bukti'->>'aset_id')::uuid IS DISTINCT FROM h.aset_id OR(proof->'bukti'->>'pemasok_id')::uuid IS DISTINCT FROM h.pemasok_id THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Butuh bukti serah terima diterima dan penguasaan terverifikasi; tanggal tiba saja tidak cukup';END IF;
  control_day:=(proof->'audit'->'payload'->'data'->>'tanggal_penguasaan')::date;
  IF control_day IS NULL OR hari<control_day THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal pengakuan harus eksplisit dan tidak mendahului penguasaan pada skenario';END IF;
  IF p_data->>'scope_pajak' IS DISTINCT FROM 'tanpa_ppn_biaya_bunga' OR p_data->>'bunga' IS DISTINCT FROM '0' OR p_data->>'biaya' IS DISTINCT FROM '0' THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pajak/bunga/biaya belum dipetakan. Ditahan, bukan bebas PPN';END IF;
  IF(p_data->>'tanggal_tagihan')!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR length(btrim(p_data->>'nomor_tagihan')) NOT BETWEEN 1 AND 120 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bukti tagihan pokok diperlukan';END IF;
  invoice_day:=(p_data->>'tanggal_tagihan')::date;
  IF invoice_day<asset.tanggal_tiba OR hari<greatest(invoice_day,asset.tanggal_tiba) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan sebelum barang atau tanggal pengakuan salah ditahan';END IF;
  IF h.nomor_tagihan IS NOT NULL AND(h.nomor_tagihan,h.tanggal_tagihan)IS DISTINCT FROM(btrim(p_data->>'nomor_tagihan'),invoice_day)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perubahan identitas/tanggal invoice memerlukan kontrak koreksi lain';END IF;
  debit:=profile.akun_aset;credit:=profile.akun_utang;
 ELSIF p_aksi IN('alokasi','bayar')THEN
  IF(balance->>'akui_aktif')::int<>1 OR nominal>(balance->>'utang')::bigint THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi/pembayaran harus ke pengakuan aktif dan tidak melebihi sisa utang';END IF;
  SELECT * INTO STRICT src FROM lajur.event_nonstok_kandidat e WHERE(e.perusahaan_id,e.perolehan_id,e.jenis)=(t,p_id,'akui')
   AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat z WHERE(z.perusahaan_id,z.asal_id)=(t,e.id));
  IF hari<src.tanggal THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Settlement mendahului pengakuan ditahan';END IF;
  debit:=profile.akun_utang;
  cash:=p_data->>'akun_kas';credit:=cash;
 END IF;
 -- Reuse canonical account validator for cash/AP. Asset/advance must be distinct noncash debit leaves.
 IF NOT lajur.akun_biaya_terutang_sesuai(t,profile.akun_utang,'utang')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun utang tidak sesuai';END IF;
 IF cash IS NOT NULL AND NOT lajur.akun_biaya_terutang_sesuai(t,cash,'kas')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilih kas/bank kanonis aktif';END IF;
 FOREACH k IN ARRAY ARRAY[profile.akun_aset,profile.akun_dp]LOOP
  IF NOT lajur._akun_aset_nonkas62(t,k)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan aset/uang muka tidak sesuai';END IF;
 END LOOP;
 SELECT coalesce(jsonb_agg(jsonb_build_array(id,jenis,asal_id,jumlah,tanggal,payload,snapshot)ORDER BY waktu,id),'[]')INTO history
 FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,perolehan_id)=(t,p_id);
 RETURN jsonb_build_object('perusahaan',t,'aktor',a,'perolehan',to_jsonb(h),'aset',to_jsonb(asset),'profil',to_jsonb(profile),'profil_revisi',(SELECT max(revisi)FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,h.aset_id)),
 'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,'tanggal',hari,'jumlah',nominal,'bisnis',business,'debit',debit,'kredit',credit,
 'penerimaan',proof,'saldo',balance,'sumber_dp',to_jsonb(dp_src),'periode',periods,'histori',encode(sha256(convert_to(history::text,'UTF8')),'hex'));
END $$;

CREATE OR REPLACE FUNCTION lajur.buat_perolehan_aset62(uuid,uuid,uuid,uuid,text,date,text,text)RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._kontrak_aset62();
 IF EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,aset_id)=((SELECT perusahaan_id FROM lajur.konteks()),$3))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aset sudah berasal dari Pembelian bersama; buka dokumen induk';END IF;

 RETURN lajur.buat_perolehan_nonstok_kandidat($1,$2,$3,$4,$5,$6,$7,$8);
END $$;

CREATE OR REPLACE FUNCTION lajur._sumber_nomor_jurnal37(p_perusahaan uuid,p_jurnal uuid)
RETURNS TABLE(mesin text,peristiwa_id uuid,kaki text,asal_jurnal uuid)
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE old_source record;new_count integer;group_event lajur.peristiwa_pembelian_aset65%ROWTYPE;original lajur.peristiwa_pembelian_aset65%ROWTYPE;
BEGIN
 SELECT * INTO STRICT old_source FROM lajur._sumber_jurnal61_aset62(p_perusahaan,p_jurnal);
 SELECT * INTO group_event FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal);
 IF FOUND THEN
  IF old_source.mesin<>'LAMA'OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal))
  OR EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal))THEN
   RAISE EXCEPTION 'Satu jurnal memiliki beberapa sumber Pembelian';END IF;
  SELECT * INTO original FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,id)=(p_perusahaan,group_event.asal_id);
  RETURN QUERY SELECT CASE coalesce(original.jenis,group_event.jenis)WHEN'dp'THEN'DPA'WHEN'alokasi'THEN'AAP'WHEN'bayar'THEN'BAT'END,
   group_event.id,CASE WHEN group_event.jenis='balik'THEN'balik'ELSE'catat'END,original.jurnal_id;
  RETURN;
 END IF;

 SELECT count(*)INTO new_count FROM(
  SELECT id FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal)AND jenis<>'buat'
  UNION ALL SELECT id FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal)
  UNION ALL SELECT id FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal)
 )s;
 IF new_count>1 OR(new_count>0 AND old_source.mesin<>'LAMA')THEN RAISE EXCEPTION 'Satu jurnal memiliki beberapa sumber aset/kanonis';END IF;
 IF new_count=0 THEN RETURN QUERY SELECT old_source.mesin,old_source.peristiwa_id,old_source.kaki,old_source.asal_jurnal;RETURN;END IF;
 RETURN QUERY
 SELECT CASE coalesce(b.jenis,e.jenis)WHEN'dp'THEN'DPA'WHEN'akui'THEN'AT'WHEN'alokasi'THEN'AAP'WHEN'bayar'THEN'BAT'END,
 e.id,CASE WHEN e.jenis='balik'THEN'balik'ELSE'catat'END,b.jurnal_id
 FROM lajur.event_nonstok_kandidat e LEFT JOIN lajur.event_nonstok_kandidat b ON(b.perusahaan_id,b.id)=(e.perusahaan_id,e.asal_id)
 WHERE(e.perusahaan_id,e.jurnal_id)=(p_perusahaan,p_jurnal)AND e.jenis<>'buat'
 UNION ALL SELECT 'SUSUT',e.id,'catat',NULL::uuid FROM lajur.entry_susut_kandidat e WHERE(e.perusahaan_id,e.jurnal_id)=(p_perusahaan,p_jurnal)
 UNION ALL SELECT 'SUSUT',e.id,'balik',s.jurnal_id FROM lajur.koreksi_susut_kandidat e JOIN lajur.entry_susut_kandidat s ON(s.perusahaan_id,s.id)=(e.perusahaan_id,e.asal_id)
 WHERE(e.perusahaan_id,e.jurnal_id)=(p_perusahaan,p_jurnal);
END $$;
CREATE FUNCTION lajur.registri_pembelian_aset65()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0065_pembelian_aset_berunit'
 AND(SELECT count(*)FROM lajur.migrasi_modul)=62
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES ('0004_kontak','615b95504c9a629af69b2881ea84756686838a58037bc33745c37c6dd7d872d4'),('0005_produk','b8b2dec1afcf7e064dfd929aef3dbde0956c1a4c641ddb2826ba1e7d61092448'),('0006_pajak','42f9ad176542865b3cd1f3afc2adb9a8c8e79ced7d6bb1a268528aba5395a4b4'),('0007_biaya_terutang','501d9168382eddd31ba1c37ab73b3417c733252d7f6a848095baa4d4686452ed'),('0008_draf_dokumen_biaya','9c28d05181536fd05f88702153e6397705211367a144bf30d3494ff79dc6fd65'),('0009_posting_dokumen_biaya','5a477fbc72bbac3e5a1822e49720b926c6c60fdb410828445bdd96601fa983fb'),('0010_pelunasan_item_biaya','e2b901d31bd51f8d98855b1fb71ec2f353301c4f580d13e77eeace95c98228b5'),('0011_koreksi_pembayaran_item','74367f96d224104867abbfdd36f1036424db0be14492a179e569a923b9865aaa'),('0012_faktur_jasa','b240860c1ce5016142cff62d05fd7cad15468d26a41f293b4c03cbe4774e5f59'),('0013_ppn_faktur_jasa','e6518ce7d97cddfe91987eee3cd6604db3309cd7589704034350e4d54702c74f'),('0014_koreksi_dokumen_biaya','14626396dc5c847e8a52e8c5e0ef9eeb804220ca629802ef83446ed41070e797'),('0015_koreksi_biaya_campuran','83e39e9c7c9dca37942429215740dcde98d9c04d38a05f46a5ba54fae741885e'),('0016_koreksi_biaya_parsial','627f9d3f1f08b1166cc142de689b832a63acbe4fd757208585af0bff475791c8'),('0017_koreksi_biaya_langsung','b698ff14e7d3aed183894637ee6e40d3b5d69efd3c53c3c1ef358711189da319'),('0018_hapus_biaya','0ea44d0a67ac99ac16095aad9a13e7ce0749dc2564ab9042b33e77fa3ce3e69f'),('0019_koreksi_penerimaan_jasa','eb04f2c85a21970f38e31c1c88feda3efd14082e8ffbf5c72c293708b31f6b40'),('0020_koreksi_faktur_jasa','5b05ba89c8d4e07073c625ee2dab0989748e42087e647399fe3a7d5af4b9f4cb'),('0021_hapus_faktur_jasa','f6e968123c09e6b4fc119a5041c0c1e746c90f64c50d8ef929c9ae4885f22229'),('0022_gudang_profil_persediaan','6c178d6499bc50892b8af60d29aefa910b419109206fcf024f1aab86734686e1'),('0023_saldo_awal_stok','5354fc67feb81ef76d58fb59a7581944d15cf307e21c39bb6ddbefb3fa6e31e6'),('0024_transfer_stok','ac77a90563e7596f267d6edefb185a24b9fa5a737b0da2499f8d4da4885a9ad7'),('0025_transfer_sebagian','c8277d922fb9a6e5bb27253e8c5282fbae516ffd16333aeb7194129b78e6b5fd'),('0026_pembelian_barang','9514af351354e8976effd9a8e2acc8960605ed81f4f8c07a62b6fd39f7bd6ed9'),('0027_pembayaran_pembelian','7532e091a8d9d538182e9a7dec02134aa461b39b62885a465d10bc8403cc2988'),('0028_produk_manufaktur','d0a480e95c81e7d1ee626c985dcfdff5f231b4f0344ff891b0e105a9ae978b29'),('0029_konversi_produk','7c6315cc52932230a8108d9493815c2814be37104cb7bae31bf84fb3474f0abb'),('0030_konversi_hasil_samping','d4af212b038bcd945fb0d585c8bf6b6e6631ecd88be0b24670df3cf66dd24751'),('0031_faktur_barang','ea565b209c12e652eb56c111bd6dd596c24d10acc1d26580d71f2ef1e01fdb08'),('0032_indeks_buku_besar','5ac80c472aa45c2f45f82c892e464bf174401a1893efac629216f56a030be9da'),('0033_koreksi_konversi','622d659b732a6e038ef306c7f593a989034defc5153a5d029bdb6cb1df13484e'),('0034_formula_opsional','6b145f166530ec1fb8b9877d5ef2d17afd7fc38edbe4f5974e5f4f635f5c9f76'),('0035_jurnal_manual','710f251e1fccace5c86eb57ec94f16fb2d32ba7ec8f5b241e0a48daf668b386c'),('0036_jurnal_berulang','c61e2f590da8e3887770a3d71cccf36ca855a89356840f41be21c87b3e5a2bc1'),('0037_nomor_jurnal','dda5ef5faee46859273f2087de08f9586a282149c09be9ed59f55f38b6d3e648'),('0038_biaya_dimuka','8aaa0e5b6f2724f175bb134cc37732f7cbbdd8a79fb9373fdbb6d927991a3593'),('0039_koreksi_biaya_dimuka','92ff72d000f73de60dfa0a592943c6daf217222ad62727b1c06552b4e643965f'),('0040_penanggung_biaya_dimuka','937934d4a6e8df49960cd79b5346e1d3c94d46d5df54ce8e616a52cd65ba7406'),('0041_otomasi_perusahaan','640a701b541a590b2a621027879dec1648b6515c28e4cdaffad56ef233ee7a91'),('0042_berulang_perusahaan','fbfb04cdfc055da3702ecb5172d1fd16a0ce7f18dceeaa5513ccd251924e5b08'),('0043_penawaran','f811ca26743cc793922675a5f8c9dd0ca3ddaa4f1a1d6c6c28a8fb88a08157a0'),('0044_pemesanan','985bd23bed1010a6c264f6312ee111d464a4c982dd0b0d9ae96db9226e1fd70f'),('0045_dp_pemesanan','ea7d72053c3628f9bbac3efa5f6005543747c7c2aab3cc6b65a0422213e8a7da'),('0046_pengiriman','153dd4c07dbb75e576adab07df1e797c527170b8e41cafea9bfdd30162ed74d7'),('0047_penjualan_fondasi','7d03dc005715b0ced60d312ae65c332262db173ff907d864667e85b5c25a0b64'),('0048_tagihan_barang','f1b05082c32dfa52b72a48a5b9529ec2839b1e5ba97e1c9e80a9049217198e48'),('0049_penyelesaian_penjualan','c9dc7eca03a8b6fdb09ab58d75c2e6e260280647d68dcf42eda2b3f466f5754a'),('0050_koreksi_retur_penjualan','679275e2861510fccb99455195c13803a5c8d96a195bc15f86d09b91a9e363e5'),('0051_penjualan_kontrak','f223ff17963a3d807e3cd4bb785de04f0ebf3e8985e34c493409b50ab544be9c'),('0052_penjualan_proof','ba0bc8630d5341a211b01de26253c4831b7e4697c1e45ce9dfdee26ef2da287e'),('0053_penjualan_baca','6e2485334adde95908174dcd0f5f1fceffd1dca4f19137ee87b6837f55b43a8b'),('0054_pengiriman_pajak','f7e9cb975e350b398794038f8c859d3f06a069184b4039b153ab8d9b346394e7'),('0055_penjualan_keuangan_proof','71dd82b70f8537f3abcf7811d00e5605f26ddbdd726a13e0b17aa957484fe8d6'),('0056_penjualan_entrypoint','2c9fcf03e6772fd5eacbc789a7a12889af7931f3e245d84ad0b3435f10edc179'),('0057_biaya_lunas','99262d201def69e4ea532a8e239f344685720f5736520cc9ebe8b5dd31856916'),('0058_biaya_berulang','f278695defeda4bc1709715d104321b901d3baad37381e7090dd340f0ca927fc'),('0059_biaya_berulang_ppn','b79f82daf246f90f5a7c981d2947f3632b0c323781da0861f57e8526a487d9af'),('0060_ppn_pembelian','1420b1c54064729cd54fc8878f8e57020ecf833d87664816db60f84704a3e1fb'),('0061_rekonsiliasi_bank_manual','bae445211c261105015615ede952592bbf7348a3522bb4080f3aef661fbe3a53'),('0062_aset_tetap','0b518db1cb23dbb0c3914c212b1d2cacf7f7c9854b388d44d408863140f767a0'),('0063_otomasi_aset','ff89734cd36af0c3c6198e923aa8d46c9412b6ad3348bcb4779fd65a0210aee6'),('0064_dependensi_pengakuan_aset','64e298c5e9221dc8a862d9dbe93df42cf9938b48c1ec1cea0125a17864e8c874')),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0065_pembelian_aset_berunit')
 SELECT FROM expected e FULL JOIN observed o USING(versi)WHERE e.sha256 IS DISTINCT FROM o.sha256)
$$;
REVOKE ALL ON FUNCTION lajur.registri_pembelian_aset65()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_pembelian_aset65()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur.registri_dependensi_aset64()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT '64e298c5e9221dc8a862d9dbe93df42cf9938b48c1ec1cea0125a17864e8c874'::text WHERE lajur.registri_pembelian_aset65()IS NOT NULL
$$;
CREATE FUNCTION lajur.jaga_konteks_pembelian65()RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 IF EXISTS(SELECT FROM lajur.konteks_pembelian_anak65 WHERE(perusahaan_id,backend,transaksi)=(NEW.perusahaan_id,NEW.backend,NEW.transaksi))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Konteks pengakuan unit belum ditutup; transaksi dibatalkan';END IF;RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_konteks_pembelian65()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER konteks_selesai65 AFTER INSERT ON lajur.konteks_pembelian_anak65 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_konteks_pembelian65();
