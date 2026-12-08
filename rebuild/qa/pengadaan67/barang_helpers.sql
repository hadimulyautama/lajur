-- Integration source only. Root installs these private functions in migration67.
-- Dependency: _ppn_angka67(bigint,numeric,text) -> {neto,ppn,bruto} (minor units).
-- The existing normalizer65 must delegate only a *present* tujuan='stok' here.
-- Projection back into65 deliberately has no tujuan, preventing recursion.
CREATE FUNCTION lajur._isian_barang_pengadaan67(p jsonb) RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE plain jsonb;canon jsonb;r jsonb;core jsonb;extra jsonb;rows jsonb:='[]';idx integer:=0;
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object' OR jsonb_typeof(p->'tujuan')IS DISTINCT FROM'string' OR p->>'tujuan'<>'stok'
 OR NOT(p?&ARRAY['tujuan','pemasok','tanggal','berlaku_sampai','nomor_pemasok','termin','referensi','pesan','item'])
 OR p-ARRAY['tujuan','pemasok','tanggal','berlaku_sampai','nomor_pemasok','termin','referensi','pesan','item','_pratinjau']::text[]<>'{}'::jsonb
 OR octet_length(p::text)>262144 OR jsonb_typeof(p->'item')IS DISTINCT FROM'array' OR jsonb_array_length(p->'item')NOT BETWEEN 1 AND 40
 OR(p?'_pratinjau'AND(jsonb_typeof(p->'_pratinjau')IS DISTINCT FROM'string'OR p->>'_pratinjau'!~'^[0-9a-f]{64}$'))THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tujuan dan isian Penawaran/Pemesanan barang';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(p->'item')LOOP
  IF jsonb_typeof(r)IS DISTINCT FROM'object'
  OR NOT(r?&ARRAY['id','produk','nama','jenis','merek','model','spesifikasi','deskripsi','jumlah','satuan','harga','produk_revisi','mode_pajak','pajak_id','versi_pajak'])
  OR r-ARRAY['id','produk','nama','jenis','merek','model','spesifikasi','deskripsi','jumlah','satuan','harga','produk_revisi','mode_pajak','pajak_id','versi_pajak']::text[]<>'{}'::jsonb
  OR EXISTS(SELECT FROM jsonb_each(r)x WHERE jsonb_typeof(x.value)IS DISTINCT FROM'string')
  OR r->>'produk'='' OR r->>'produk_revisi'!~'^[1-9][0-9]{0,8}$'
  OR r->>'satuan'!~'^[a-z0-9][a-z0-9_-]{0,23}$'
  OR r->>'mode_pajak'NOT IN('belum_ditetapkan','tanpa_pajak','belum_termasuk','termasuk')
  OR btrim(r->>'jenis')<>''OR btrim(r->>'merek')<>''OR btrim(r->>'model')<>''OR btrim(r->>'spesifikasi')<>''THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih produk barang, revisi, satuan dan estimasi pajak; rincian aset tidak dipakai di sini';END IF;
  PERFORM (r->>'produk')::uuid;
  IF r->>'mode_pajak'IN('termasuk','belum_termasuk')THEN
   IF r->>'pajak_id'=''OR r->>'versi_pajak'=''THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih katalog dan versi pajak untuk estimasi';END IF;
   PERFORM (r->>'pajak_id')::uuid,(r->>'versi_pajak')::uuid;
  ELSIF r->>'pajak_id'<>''OR r->>'versi_pajak'<>''THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Mode tanpa katalog tidak membawa identitas pajak';END IF;
  core:=r-ARRAY['produk_revisi','mode_pajak','pajak_id','versi_pajak']::text[];
  rows:=rows||jsonb_build_array(core);
 END LOOP;
 plain:=(p-ARRAY['tujuan','_pratinjau']::text[])||jsonb_build_object('item',rows);
 canon:=lajur._isian_dokumen_pembelian65(plain);rows:='[]';
 FOR r IN SELECT value FROM jsonb_array_elements(canon->'item')LOOP
  extra:=(p->'item'->idx)-ARRAY['id','produk','nama','jenis','merek','model','spesifikasi','deskripsi','jumlah','satuan','harga']::text[];
  extra:=extra||jsonb_build_object('produk_revisi',((extra->>'produk_revisi')::integer)::text,
   'pajak_id',coalesce(nullif(extra->>'pajak_id','')::uuid::text,''),
   'versi_pajak',coalesce(nullif(extra->>'versi_pajak','')::uuid::text,''));
  rows:=rows||jsonb_build_array(r||extra);idx:=idx+1;
 END LOOP;
 RETURN canon||jsonb_build_object('tujuan','stok','item',rows);
END $$;
REVOKE ALL ON FUNCTION lajur._isian_barang_pengadaan67(jsonb)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Read-only snapshot. Caller uses a consistent read transaction for preview.
-- p_prior is a server-trusted *sourced PO* snapshot, never a client parameter.
CREATE FUNCTION lajur._snapshot_barang_pengadaan67(t uuid,p jsonb,p_prior jsonb DEFAULT NULL) RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE canon jsonb;r jsonb;oldrow jsonb;oldinput jsonb;meta jsonb;tax jsonb;commercial jsonb;math jsonb;
 product lajur.produk%ROWTYPE;supplier lajur.kontak%ROWTYPE;unit lajur.satuan%ROWTYPE;
 catalog lajur.pajak%ROWTYPE;version lajur.versi_pajak%ROWTYPE;
 rs numeric;rd numeric;qb numeric;amount numeric;total numeric:=0;vat_total numeric:=0;
 rows jsonb:='[]';inputs jsonb:='[]';unknown boolean:=false;same_tax boolean;expiry date;basis date;
BEGIN
 canon:=lajur._isian_barang_pengadaan67(p);basis:=(canon->>'tanggal')::date;
 SELECT * INTO supplier FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(canon->>'pemasok')::uuid)AND aktif AND'pemasok'=ANY(tipe);
 IF supplier.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih pemasok aktif milik perusahaan';END IF;
 IF p_prior IS NOT NULL AND(jsonb_typeof(p_prior)IS DISTINCT FROM'object'OR p_prior->>'tujuan'IS DISTINCT FROM'stok'
 OR NOT(p_prior?'asal_penawaran')OR p_prior->'isian'->>'pemasok'IS DISTINCT FROM canon->>'pemasok'
 OR jsonb_array_length(p_prior->'item')IS DISTINCT FROM jsonb_array_length(canon->'item'))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan bersumber harus mempertahankan pemasok dan seluruh baris sumber';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(canon->'item')LOOP
  SELECT * INTO product FROM lajur.produk WHERE(perusahaan_id,id)=(t,(r->>'produk')::uuid)AND aktif AND jenis='barang'AND dibeli;
  IF product.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih produk barang aktif yang boleh dibeli milik perusahaan';END IF;
  oldrow:=NULL;oldinput:=NULL;meta:=NULL;tax:=NULL;
  IF p_prior IS NOT NULL THEN
   SELECT value INTO oldrow FROM jsonb_array_elements(p_prior->'item')x WHERE x.value->'isian'->>'id'=r->>'id';
   oldinput:=oldrow->'isian';
   IF oldrow IS NULL OR ROW(r->>'produk',r->>'produk_revisi',r->>'jumlah',r->>'satuan')
   IS DISTINCT FROM ROW(oldinput->>'produk',oldinput->>'produk_revisi',oldinput->>'jumlah',oldinput->>'satuan')THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Produk, jumlah, satuan dan revisi fisik Pesanan harus tetap dari Penawaran';END IF;
   meta:=oldrow->'produk_referensi';
   IF jsonb_typeof(meta)IS DISTINCT FROM'object'OR meta->>'produk'IS DISTINCT FROM r->>'produk'
   OR meta->>'satuan'IS DISTINCT FROM r->>'satuan'OR meta->>'jumlah_dasar'IS NULL THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Snapshot satuan sumber tidak lengkap; periksa dokumen sumber';END IF;
  ELSE
   IF product.revisi<>(r->>'produk_revisi')::integer THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Produk berubah; pilih kembali versi dan satuan terbaru';END IF;
   SELECT * INTO unit FROM lajur.satuan WHERE(perusahaan_id,kode)=(t,r->>'satuan');
   IF unit.kode IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih satuan yang tersedia di perusahaan';END IF;
   rs:=NULL;rd:=NULL;
   IF unit.kode=product.dasar THEN rs:=1;rd:=1;
   ELSE SELECT qty_satuan,qty_dasar INTO rs,rd FROM lajur.konversi_satuan WHERE(perusahaan_id,produk_id,satuan)=(t,product.id,unit.kode);END IF;
   IF rs IS NULL OR rd IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Satuan bukan satuan produk ini';END IF;
   qb:=lajur.konversi_jumlah_stok26((r->>'jumlah')::numeric,rs,rd);
   meta:=jsonb_build_object('id',product.id,'produk',product.id,'revisi',product.revisi,'produk_revisi',product.revisi,
    'sku',product.sku,'nama',product.nama,'dasar',product.dasar,'satuan',unit.kode,'nama_satuan',unit.nama,
    'rasio_satuan',trim_scale(rs)::text,'rasio_dasar',trim_scale(rd)::text,'jumlah_dasar',trim_scale(qb)::text);
  END IF;
  -- A client label never becomes the canonical product name.
  r:=r||jsonb_build_object('nama',meta->>'nama');
  amount:=round((r->>'jumlah')::numeric*(r->>'harga')::numeric*100);
  same_tax:=oldrow IS NOT NULL AND ROW(r->>'mode_pajak',r->>'pajak_id',r->>'versi_pajak')
   IS NOT DISTINCT FROM ROW(oldinput->>'mode_pajak',oldinput->>'pajak_id',oldinput->>'versi_pajak');
  IF r->>'mode_pajak'IN('termasuk','belum_termasuk')THEN
   IF same_tax THEN
    tax:=oldrow->'komersial'->'data_pajak';
    IF jsonb_typeof(tax)IS DISTINCT FROM'object'OR tax->>'pajak_id'IS DISTINCT FROM r->>'pajak_id'
    OR tax->>'versi'IS DISTINCT FROM r->>'versi_pajak'OR tax->>'metode'IS DISTINCT FROM'umum'
    OR tax->>'perlakuan'NOT IN('terutang','nol')OR tax->>'tarif'IS NULL THEN
     RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Snapshot estimasi pajak sumber tidak lengkap';END IF;
   ELSE
    SELECT * INTO catalog FROM lajur.pajak WHERE(perusahaan_id,id)=(t,(r->>'pajak_id')::uuid)AND aktif AND arah='beli';
    IF catalog.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih katalog PPN pembelian aktif milik perusahaan';END IF;
    SELECT * INTO version FROM lajur.versi_pajak WHERE(perusahaan_id,pajak_id)=(t,catalog.id)AND mulai<=basis ORDER BY mulai DESC LIMIT 1;
    IF version.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi PPN belum tersedia pada tanggal estimasi';END IF;
    SELECT coalesce(version.sampai,min(x.mulai)-1)INTO expiry FROM lajur.versi_pajak x
     WHERE(x.perusahaan_id,x.pajak_id)=(t,catalog.id)AND x.mulai>version.mulai;
    IF expiry IS NOT NULL AND basis>expiry THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tidak ada versi PPN efektif pada tanggal estimasi';END IF;
    IF version.id<>(r->>'versi_pajak')::uuid THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi pajak berubah; pilih kembali katalog pada tanggal estimasi';END IF;
    IF version.metode<>'umum'OR version.perlakuan NOT IN('terutang','nol')OR version.tarif IS NULL THEN
     RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi PPN efektif belum didukung estimasi komersial; tidak memakai versi lama';END IF;
    tax:=jsonb_build_object('pajak_id',catalog.id,'kode',catalog.kode,'nama',catalog.nama,'versi',version.id,
     'mulai',version.mulai,'sampai',expiry,'tarif',version.tarif,'metode',version.metode,'perlakuan',version.perlakuan,
     'tanggal',basis,'dasar_hukum',version.referensi,'pasal',version.pasal);
   END IF;
   math:=lajur._ppn_angka67(amount::bigint,(tax->>'tarif')::numeric,r->>'mode_pajak');
  ELSE
   math:=jsonb_build_object('neto',amount::bigint,'ppn',CASE WHEN r->>'mode_pajak'='belum_ditetapkan'THEN NULL::bigint ELSE 0::bigint END,'bruto',amount::bigint);
  END IF;
  commercial:=math||jsonb_build_object('nilai_input',amount::bigint,'mode_pajak',r->>'mode_pajak',
   'belum_ditetapkan',r->>'mode_pajak'='belum_ditetapkan','data_pajak',tax);
  total:=total+(math->>'bruto')::numeric;vat_total:=vat_total+coalesce((math->>'ppn')::numeric,0);
  unknown:=unknown OR r->>'mode_pajak'='belum_ditetapkan';
  IF total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total komersial termasuk estimasi PPN melebihi batas dokumen';END IF;
  rows:=rows||jsonb_build_array(jsonb_build_object('isian',r,'jumlah_minor',(math->>'bruto')::bigint,'produk_referensi',meta,'komersial',commercial));
  inputs:=inputs||jsonb_build_array(r);
 END LOOP;
 canon:=canon||jsonb_build_object('item',inputs);
 RETURN jsonb_build_object('tujuan','stok','isian',canon,'pemasok',jsonb_build_object('id',supplier.id,'revisi',supplier.revisi,'nama',supplier.nama,'alamat',supplier.alamat),
  'item',rows,'total_minor',total::bigint,'estimasi_ppn',vat_total::bigint,'belum_ditetapkan',unknown,
  'pembulatan','half_up_minor_per_item','dasar','estimasi_komersial_bukan_pajak_buku_atau_pengakuan_stok','kontrak',65,'kontrak_komersial',67);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_barang_pengadaan67(uuid,jsonb,jsonb)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Writer-only lock stage. Product writer5 locks the product before replacing
-- unit ratios; tax writer6 locks the catalog before appending a version.
-- Hold those parent rows in global UUID order before the stable snapshot.
CREATE FUNCTION lajur._kunci_barang_pengadaan67(t uuid,p jsonb) RETURNS void
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE canon jsonb;k uuid;
BEGIN
 canon:=lajur._isian_barang_pengadaan67(p);
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(canon->>'pemasok')::uuid)FOR SHARE;
 FOR k IN SELECT DISTINCT(value->>'produk')::uuid FROM jsonb_array_elements(canon->'item')ORDER BY 1 LOOP
  PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(t,k)FOR SHARE;
 END LOOP;
 FOR k IN SELECT DISTINCT(value->>'pajak_id')::uuid FROM jsonb_array_elements(canon->'item')WHERE value->>'pajak_id'<>''ORDER BY 1 LOOP
  PERFORM 1 FROM lajur.pajak WHERE(perusahaan_id,id)=(t,k)FOR SHARE;
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_barang_pengadaan67(uuid,jsonb)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
