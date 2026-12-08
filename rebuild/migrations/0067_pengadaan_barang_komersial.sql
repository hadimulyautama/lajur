-- Nonposting goods purchasing67. Apply only sealed, backed-up successor operator.
SET LOCAL ROLE postgres;
DO $pre67$BEGIN
 IF lajur.registri_ppn_aset66()IS DISTINCT FROM'80a64a5e09d6597234c2088cc6670d51caf06e67cb75cdfe37f4d4aeef36ebba'OR to_regprocedure('lajur.registri_pengadaan67()')IS NOT NULL
 OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi LIKE'0067%')OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='_isian_dokumen_pembelian65')IS DISTINCT FROM'acdeee88a16aee4a6d302dc261aded3bd7b96eb965475541bf431255735a0f1d' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='_snapshot_dokumen_pembelian65')IS DISTINCT FROM'd337790e0875f5567274e51020d4c54080ff5c1b819bdca6e43f3b0e041d4b16' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='simpan_dokumen_pembelian65')IS DISTINCT FROM'c2904fcdc5986bc54c85ceed11242623bd3637195e689aa338b7584956921a25' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='jaga_dokumen_pembelian65')IS DISTINCT FROM'18ea8fb23e615b94e2175d1b8a081598f9eb6f8f3c9c07ba83f564ea9eff3555' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='_pajak_item_pembelian66')IS DISTINCT FROM'09a8aa0bb4eb5461fb6d9c5c656133cb2e70b54dab41fed45de017c8d1d78a08' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='simpan_penerimaan_pembelian65')IS DISTINCT FROM'a937ab2be287a112bb87f2906c1816a945e37ee9503abfe38c663f7b98548817' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='_snapshot_keuangan_pembelian65')IS DISTINCT FROM'b0d2a369d25be2e5b05d5f7172018074cc00e74c230e66ccee641ec5c5a1f065' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='simpan_keuangan_pembelian65')IS DISTINCT FROM'1cb85c39a59d6c29ce0778d677fb2cfea6cfc704b8f73637402a0095cd31151f' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='_snapshot_uang_muka_pengadaan65')IS DISTINCT FROM'3473ddd6613603998b4d54549828455487f99d62dc3de07c75dd5a46e5dfc49e' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='_simpan_uang_muka_pengadaan65')IS DISTINCT FROM'ba4faf1efcebffd0539533dd17041f8d8b3ffdaec1be18a4ddb188f4ce2ec087' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='_pembayaran_grup_pembelian65')IS DISTINCT FROM'eb9492361aeb60410a55818fd152635af9b88a57807581a7cab5f28d3352cb52' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='lajur'AND p.proname='_sumber_tagihan_pembelian65')IS DISTINCT FROM'761e75e18bdef3952538d68cc16574481b75c4a1455e363bfdef3d470cf433fd' THEN RAISE EXCEPTION 'Exact66 source and absent67 required';END IF;
END $pre67$;
SET LOCAL ROLE lajur_pilot_owner;
-- Pure arithmetic shared by commercial estimates and the unchanged invoice validator.
CREATE FUNCTION lajur._ppn_angka67(p_nilai bigint,p_tarif numeric,p_mode text)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE net numeric:=p_nilai;vat numeric;gross numeric;
BEGIN
 IF p_nilai IS NULL OR p_nilai<0 OR p_nilai>100000000000000 OR p_tarif IS NULL OR p_tarif<0 OR p_tarif>100
 OR p_mode IS NULL OR p_mode NOT IN('termasuk','belum_termasuk')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai, tarif atau mode estimasi PPN tidak sah';END IF;
 IF p_mode='termasuk'THEN vat:=round(p_nilai::numeric*p_tarif/(100+p_tarif));net:=p_nilai-vat;
 ELSE vat:=round(p_nilai::numeric*p_tarif/100);END IF;
 gross:=net+vat;
 IF net<0 OR vat<0 OR gross>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Estimasi PPN melebihi batas dokumen';END IF;
 RETURN jsonb_build_object('neto',net::bigint,'ppn',vat::bigint,'bruto',gross::bigint);
END $$;
REVOKE ALL ON FUNCTION lajur._ppn_angka67(bigint,numeric,text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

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

-- Shared nonposting procurement67 preview. No mutation, row/advisory lock,
-- register, posting, stock, request claim or number allocation is permitted here.
-- The release owner assembles this fragment after the canonical goods helpers.

CREATE FUNCTION lajur._tujuan_dokumen_pengadaan67(t uuid,p_doc uuid)
RETURNS text LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE first_snapshot jsonb;
BEGIN
 IF t IS NULL OR p_doc IS NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas perusahaan dan dokumen wajib';
 END IF;
 SELECT v.snapshot INTO first_snapshot
 FROM lajur.dokumen_pembelian65 d
 JOIN lajur.versi_dokumen_pembelian65 v
  ON(v.perusahaan_id,v.dokumen_id,v.revisi)=(d.perusahaan_id,d.id,1)
 WHERE(d.perusahaan_id,d.id)=(t,p_doc);
 IF NOT FOUND OR jsonb_typeof(first_snapshot)IS DISTINCT FROM'object'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen atau versi awal tidak tersedia';
 END IF;
 -- Absence alone denotes the unchanged legacy asset contract. JSON null,
 -- an explicit alternative value or a malformed marker must never default.
 IF NOT(first_snapshot?'tujuan')THEN RETURN'aset';END IF;
 IF jsonb_typeof(first_snapshot->'tujuan')IS DISTINCT FROM'string'
 OR first_snapshot->>'tujuan'IS DISTINCT FROM'stok'THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Tujuan versi awal dokumen tidak sah';
 END IF;
 RETURN'stok';
END $$;
REVOKE ALL ON FUNCTION lajur._tujuan_dokumen_pengadaan67(uuid,uuid)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_dokumen_pengadaan67(p_id uuid,p_rev integer,p_jenis text,p_raw jsonb,p_sumber uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;root lajur.dokumen_pembelian65%ROWTYPE;
 prior lajur.versi_dokumen_pembelian65%ROWTYPE;src lajur.versi_dokumen_pembelian65%ROWTYPE;
 isi jsonb;snap jsonb;
BEGIN
 -- The same human/admin context as document65; automation cannot use this
 -- entry point. Preview deliberately omits the write-transaction/lock gate.
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_id IS NULL OR p_rev IS NULL OR p_rev NOT BETWEEN 0 AND 2147483646
 OR p_jenis IS NULL OR p_jenis NOT IN('penawaran','pesanan')
 OR jsonb_typeof(p_raw)IS DISTINCT FROM'object'
 OR(p_sumber IS NOT NULL AND(p_rev<>0 OR p_jenis<>'pesanan'))THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa jenis, revisi dan sumber dokumen barang';
 END IF;
 IF p_raw?'_pratinjau'THEN
  IF jsonb_typeof(p_raw->'_pratinjau')IS DISTINCT FROM'string'
  OR p_raw->>'_pratinjau'!~'^[0-9a-f]{64}$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pratinjau tidak sah';
  END IF;
  p_raw:=p_raw-'_pratinjau';
 END IF;

 SELECT * INTO root FROM lajur.dokumen_pembelian65
 WHERE(perusahaan_id,id)=(t,p_id);
 IF FOUND THEN
  IF root.jenis<>p_jenis OR lajur._tujuan_dokumen_pengadaan67(t,p_id)<>'stok'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jenis atau tujuan dokumen berbeda';
  END IF;
 END IF;
 SELECT * INTO prior FROM lajur.versi_dokumen_pembelian65
 WHERE(perusahaan_id,dokumen_id)=(t,p_id)ORDER BY revisi DESC LIMIT 1;
 IF coalesce(prior.revisi,0)<>p_rev
 OR(root.id IS NOT NULL AND prior.id IS NULL)
 OR prior.status IN('dihapus','dibatalkan')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen sudah berubah atau ditutup; buka versi terbaru';
 END IF;
 IF p_rev>0 AND(
  EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_id))
  OR EXISTS(SELECT FROM lajur.penerimaan_pembelian65 x
   WHERE(x.perusahaan_id,x.dokumen_id)=(t,p_id)AND x.status='diterima'
   AND x.revisi=(SELECT max(z.revisi)FROM lajur.penerimaan_pembelian65 z
    WHERE(z.perusahaan_id,z.dokumen_id)=(t,p_id)))
  OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 x
   WHERE(x.perusahaan_id,x.dokumen_id)=(t,p_id)AND x.jenis<>'balik'
   AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 z
    WHERE(z.perusahaan_id,z.asal_id)=(t,x.id))))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen memiliki aktivitas lanjutan; koreksi sumber terlebih dahulu';
 END IF;
 IF EXISTS(SELECT FROM lajur.asal_pesanan_pembelian65
  WHERE(perusahaan_id,penawaran_id)=(t,p_id))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan sudah dibuat; sumber Penawaran tetap. Buka Pesanan terkait';
 END IF;

 IF p_sumber IS NOT NULL THEN
  IF p_raw?'item'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemesanan sebagian belum tersedia; konversi hanya seluruh baris Penawaran';
  END IF;
  IF NOT(p_raw?&ARRAY['tujuan','tanggal','referensi'])
  OR p_raw-ARRAY['tujuan','tanggal','referensi']::text[]<>'{}'::jsonb
  OR p_raw->>'tujuan'IS DISTINCT FROM'stok'
  OR EXISTS(SELECT FROM jsonb_each(p_raw)x WHERE jsonb_typeof(x.value)<>'string')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tujuan, tanggal dan referensi Pesanan';
  END IF;
  SELECT * INTO STRICT src FROM lajur.versi_dokumen_pembelian65
  WHERE(perusahaan_id,id)=(t,p_sumber);
  IF src.dokumen_id=p_id OR src.status<>'disetujui'
  OR lajur._tujuan_dokumen_pengadaan67(t,src.dokumen_id)<>'stok'
  OR NOT EXISTS(SELECT FROM lajur.dokumen_pembelian65
   WHERE(perusahaan_id,id,jenis)=(t,src.dokumen_id,'penawaran'))
  OR src.revisi<>(SELECT max(revisi)FROM lajur.versi_dokumen_pembelian65
   WHERE(perusahaan_id,dokumen_id)=(t,src.dokumen_id))
  OR EXISTS(SELECT FROM lajur.asal_pesanan_pembelian65
   WHERE(perusahaan_id,penawaran_id)=(t,src.dokumen_id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber belum disetujui, sudah berubah atau sudah dipesan';
  END IF;
  isi:=lajur._isian_barang_pengadaan67(src.snapshot->'isian'||jsonb_build_object(
   'tanggal',p_raw->>'tanggal','referensi',p_raw->>'referensi','berlaku_sampai',''));
  IF(isi->>'tanggal')::date<src.tanggal
  OR(nullif(src.snapshot->'isian'->>'berlaku_sampai','')IS NOT NULL
   AND(isi->>'tanggal')::date>(src.snapshot->'isian'->>'berlaku_sampai')::date)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal Pesanan di luar tanggal dan masa berlaku Penawaran';
  END IF;
  IF NOT EXISTS(SELECT FROM lajur.kontak
   WHERE(perusahaan_id,id)=(t,src.pemasok_id)AND aktif AND'pemasok'=ANY(tipe))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok sumber tidak lagi aktif untuk Pesanan';
  END IF;
  IF EXISTS(SELECT FROM jsonb_array_elements(src.snapshot->'isian'->'item')x
   WHERE NOT EXISTS(SELECT FROM lajur.produk p
    WHERE(p.perusahaan_id,p.id)=(t,(x->>'produk')::uuid)
    AND p.aktif AND p.jenis='barang'AND p.dibeli))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Produk sumber harus tetap aktif dan boleh dibeli pada perusahaan ini';
  END IF;
  -- Copy the approved commercial/physical/tax snapshot without resolving
  -- current product revision, conversion ratio or tax version again.
  RETURN src.snapshot||jsonb_build_object('isian',isi,'asal_penawaran',jsonb_build_object(
   'id',src.dokumen_id,'versi',src.id,'revisi',src.revisi,'snapshot',src.snapshot));
 END IF;

 isi:=lajur._isian_barang_pengadaan67(p_raw);
 snap:=lajur._snapshot_barang_pengadaan67(t,isi,CASE WHEN prior.snapshot?'asal_penawaran'THEN prior.snapshot ELSE NULL END);
 IF prior.snapshot?'asal_penawaran'THEN
  IF isi->>'pemasok'IS DISTINCT FROM prior.snapshot->'asal_penawaran'->'snapshot'->'isian'->>'pemasok'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok Pesanan bersumber harus sama dengan Penawaran yang disetujui';
  END IF;
  snap:=snap||jsonb_build_object('asal_penawaran',prior.snapshot->'asal_penawaran');
 END IF;
 RETURN snap;
END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_dokumen_pengadaan67(uuid,integer,text,jsonb,uuid)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.pratinjau_dokumen_pengadaan67(uuid,integer,text,jsonb,uuid)
 TO lajur_pilot_a,lajur_pilot_b;

CREATE OR REPLACE FUNCTION lajur._isian_dokumen_pembelian65(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE r jsonb;k text;v text;rows jsonb:='[]';keys uuid[]:='{}';line uuid;q numeric;h numeric;day date;expiry date;total numeric:=0;
BEGIN
 IF p?'tujuan'THEN RETURN lajur._isian_barang_pengadaan67(p);END IF;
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

CREATE OR REPLACE FUNCTION lajur._snapshot_dokumen_pembelian65(t uuid,p jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE supplier lajur.kontak%ROWTYPE;product lajur.produk%ROWTYPE;r jsonb;rows jsonb:='[]';amount numeric;total numeric:=0;master jsonb;
BEGIN
 IF p?'tujuan'THEN RETURN lajur._snapshot_barang_pengadaan67(t,p,NULL);END IF;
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

CREATE OR REPLACE FUNCTION lajur.simpan_dokumen_pembelian65(p_id uuid,p_event uuid,p_key uuid,p_rev integer,p_aksi text,p_jenis text,p_raw jsonb,p_sumber uuid,p_alasan text)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;body jsonb;known lajur.versi_dokumen_pembelian65%ROWTYPE;prior lajur.versi_dokumen_pembelian65%ROWTYPE;
 root lajur.dokumen_pembelian65%ROWTYPE;src lajur.versi_dokumen_pembelian65%ROWTYPE;isi jsonb;snap jsonb;state text;
 yr integer;seq bigint;number text;row jsonb;item jsonb;n integer:=0;lock_id uuid;fresh boolean;source_id uuid;purpose text;source_purpose text;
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
 IF p_rev>0 THEN
  purpose:=lajur._tujuan_dokumen_pengadaan67(t,p_id);
  IF(CASE WHEN p_raw?'tujuan'THEN p_raw->>'tujuan'ELSE'aset'END)IS DISTINCT FROM purpose THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tujuan dokumen tidak dapat diubah';END IF;
 ELSIF p_sumber IS NULL THEN
  purpose:=CASE WHEN p_raw?'tujuan'THEN p_raw->>'tujuan'ELSE'aset'END;
  IF purpose IS NULL OR purpose NOT IN('stok','aset')OR(p_raw?'tujuan'AND purpose<>'stok')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tujuan dokumen tidak sah';END IF;
 END IF;
 IF purpose='stok'AND p_jenis NOT IN('penawaran','pesanan')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tahap barang ini hanya Penawaran dan Pemesanan tanpa posting';END IF;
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
  source_purpose:=lajur._tujuan_dokumen_pengadaan67(t,src.dokumen_id);purpose:=source_purpose;
  IF(CASE WHEN p_raw?'tujuan'THEN p_raw->>'tujuan'ELSE'aset'END)IS DISTINCT FROM purpose THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tujuan Pesanan harus sama dengan Penawaran';END IF;
  IF src.status<>'disetujui'OR NOT EXISTS(SELECT FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id,jenis)=(t,src.dokumen_id,'penawaran'))
  OR src.revisi<>(SELECT max(revisi)FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,src.dokumen_id))
  OR EXISTS(SELECT FROM lajur.asal_pesanan_pembelian65 WHERE(perusahaan_id,penawaran_id)=(t,src.dokumen_id))
  OR jsonb_typeof(p_raw)IS DISTINCT FROM'object'OR NOT(p_raw?&ARRAY['tanggal','referensi'])OR p_raw-(CASE WHEN purpose='stok'THEN ARRAY['tanggal','referensi','tujuan','_pratinjau']ELSE ARRAY['tanggal','referensi']END)::text[]<>'{}'::jsonb
  OR jsonb_typeof(p_raw->'tanggal')IS DISTINCT FROM'string'OR jsonb_typeof(p_raw->'referensi')IS DISTINCT FROM'string'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber belum disetujui, sudah berubah atau sudah dipesan';END IF;
  isi:=lajur._isian_dokumen_pembelian65(src.snapshot->'isian'||jsonb_build_object('tanggal',p_raw->>'tanggal','referensi',p_raw->>'referensi','berlaku_sampai',''));
  IF(isi->>'tanggal')::date<src.tanggal OR(nullif(src.snapshot->'isian'->>'berlaku_sampai','')IS NOT NULL AND(isi->>'tanggal')::date>(src.snapshot->'isian'->>'berlaku_sampai')::date)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal Pesanan di luar tanggal dan masa berlaku Penawaran';END IF;
  PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,src.pemasok_id)AND aktif AND'pemasok'=ANY(tipe)FOR SHARE;
  IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok sumber tidak lagi aktif untuk Pesanan';END IF;
  IF purpose='stok'THEN
   PERFORM lajur._kunci_barang_pengadaan67(t,isi);
   IF EXISTS(SELECT FROM jsonb_array_elements(src.snapshot->'item')i WHERE NOT EXISTS(
    SELECT FROM lajur.produk m WHERE(m.perusahaan_id,m.id)=(t,(i->'isian'->>'produk')::uuid)AND m.aktif AND m.dibeli AND m.jenis='barang'))THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Barang sumber tidak lagi aktif atau dapat dibeli';END IF;
  END IF;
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
   IF purpose='stok'THEN
    PERFORM lajur._kunci_barang_pengadaan67(t,isi);
    snap:=lajur._snapshot_barang_pengadaan67(t,isi,CASE WHEN prior.snapshot?'asal_penawaran'THEN prior.snapshot ELSE NULL END);
    isi:=snap->'isian';
   ELSE snap:=lajur._snapshot_dokumen_pembelian65(t,isi);END IF;
   state:=CASE WHEN p_jenis IN('pesanan','pembelian')THEN'disetujui'ELSE'tercatat'END;
   IF prior.snapshot?'asal_penawaran'THEN
    IF isi->>'pemasok'IS DISTINCT FROM prior.snapshot->'asal_penawaran'->'snapshot'->'isian'->>'pemasok'THEN
     RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok Pesanan bersumber harus sama dengan Penawaran yang disetujui';END IF;
    -- Partial ordering is not supported by this contract. Never let an edit silently
    -- turn a full conversion into a partial order while retaining a completed source.
    IF(SELECT jsonb_agg(jsonb_build_array(x->>'id',x->>'jumlah',x->>'satuan')ORDER BY x->>'id')FROM jsonb_array_elements(isi->'item')x)
    IS DISTINCT FROM(SELECT jsonb_agg(jsonb_build_array(x->>'id',x->>'jumlah',x->>'satuan')ORDER BY x->>'id')FROM jsonb_array_elements(prior.snapshot->'asal_penawaran'->'snapshot'->'isian'->'item')x)THEN
     RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan dari Penawaran saat ini harus mempertahankan seluruh baris, jumlah dan satuan sumber; pemesanan sebagian belum tersedia';END IF;
    IF purpose='stok'AND(SELECT jsonb_agg(jsonb_build_array(x->'isian'->>'id',x->'produk_referensi')ORDER BY x->'isian'->>'id')FROM jsonb_array_elements(snap->'item')x)
    IS DISTINCT FROM(SELECT jsonb_agg(jsonb_build_array(x->'isian'->>'id',x->'produk_referensi')ORDER BY x->'isian'->>'id')FROM jsonb_array_elements(prior.snapshot->'item')x)THEN
     RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Barang, satuan dan jumlah dasar Pesanan harus tetap mengikuti sumber';END IF;
    -- Source remains historical even when a permitted order edit changes commercial terms.
    snap:=snap||jsonb_build_object('asal_penawaran',prior.snapshot->'asal_penawaran');
   END IF;
  END IF;
 END IF;
 IF purpose='stok'AND p_raw?'_pratinjau'AND(p_raw->>'_pratinjau'IS NULL OR p_raw->>'_pratinjau'!~'^[0-9a-f]{64}$'
 OR p_raw->>'_pratinjau'IS DISTINCT FROM encode(sha256(convert_to(snap::text,'UTF8')),'hex'))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dampak dokumen berubah; periksa pratinjau terbaru sebelum Simpan';END IF;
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

CREATE OR REPLACE FUNCTION lajur.jaga_dokumen_pembelian65()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE root lajur.dokumen_pembelian65%ROWTYPE;prior lajur.versi_dokumen_pembelian65%ROWTYPE;t uuid;a uuid;n integer;amount numeric;purpose text;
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
 purpose:=lajur._tujuan_dokumen_pengadaan67(t,NEW.dokumen_id);
 IF(CASE WHEN NEW.snapshot?'tujuan'THEN NEW.snapshot->>'tujuan'ELSE'aset'END)IS DISTINCT FROM purpose
 OR(CASE WHEN NEW.snapshot->'isian'?'tujuan'THEN NEW.snapshot->'isian'->>'tujuan'ELSE'aset'END)IS DISTINCT FROM purpose
 OR(CASE WHEN NEW.payload->'isian'?'tujuan'THEN NEW.payload->'isian'->>'tujuan'ELSE'aset'END)IS DISTINCT FROM purpose
 OR(purpose='stok'AND(root.jenis NOT IN('penawaran','pesanan')OR NEW.snapshot->>'kontrak_komersial'IS DISTINCT FROM'67'))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Tujuan dan kontrak setiap versi harus sama dengan dokumen awal';END IF;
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
  OR(purpose='aset'AND i.jumlah_minor<>round(i.jumlah*i.harga*100))
  OR(purpose='stok'AND((x.v->'komersial'->>'nilai_input')::numeric IS DISTINCT FROM round(i.jumlah*i.harga*100)
   OR i.jumlah_minor IS DISTINCT FROM(x.v->'komersial'->>'bruto')::numeric
   OR x.v->'produk_referensi'->>'id'IS DISTINCT FROM i.produk_id::text
   OR(x.v->'produk_referensi'->>'jumlah_dasar')::numeric IS DISTINCT FROM lajur.konversi_jumlah_stok26(i.jumlah,(x.v->'produk_referensi'->>'rasio_satuan')::numeric,(x.v->'produk_referensi'->>'rasio_dasar')::numeric)
   OR(x.v->'komersial'->>'belum_ditetapkan')::boolean IS DISTINCT FROM(i.snapshot->'isian'->>'mode_pajak'='belum_ditetapkan')
   OR(NOT(x.v->'komersial'->>'belum_ditetapkan')::boolean AND(x.v->'komersial'->>'neto')::numeric+(x.v->'komersial'->>'ppn')::numeric IS DISTINCT FROM i.jumlah_minor)))
  OR i.produk_id IS DISTINCT FROM nullif(x.v->'isian'->>'produk','')::uuid)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti setiap baris barang baru tidak sesuai';END IF;
 IF NEW.aksi='pesan'AND NOT EXISTS(SELECT FROM lajur.asal_pesanan_pembelian65 s JOIN lajur.versi_dokumen_pembelian65 v ON(v.perusahaan_id,v.dokumen_id,v.id)=(s.perusahaan_id,s.penawaran_id,s.versi_penawaran)
  WHERE(s.perusahaan_id,s.pesanan_id)=(t,NEW.dokumen_id)AND s.snapshot=v.snapshot AND NEW.snapshot->'asal_penawaran'->'snapshot'=s.snapshot
  AND NEW.snapshot->'item'=s.snapshot->'item'AND NEW.total_minor=v.total_minor AND NEW.pemasok_id=v.pemasok_id AND v.status='disetujui')THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot sumber Penawaran ke Pesanan tidak sesuai';END IF;
 RETURN NULL;
END $$;

CREATE OR REPLACE FUNCTION lajur._pajak_item_pembelian66(t uuid,p_faktur date,p_ref text,p_nilai bigint,p_mode text,p_pajak uuid,p_pencatatan text)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE m lajur.pajak%ROWTYPE;v lajur.versi_pajak%ROWTYPE;akhir date;account text;tax jsonb;
 net numeric:=p_nilai;vat numeric;gross numeric;cost numeric;
BEGIN
 IF p_faktur IS NULL OR NOT isfinite(p_faktur)OR p_nilai IS NULL OR p_nilai<=0 OR p_nilai>100000000000000
 OR p_ref IS NULL OR btrim(p_ref)=''OR p_mode IS NULL OR p_mode NOT IN('termasuk','belum_termasuk')
 OR p_pencatatan IS NULL OR p_pencatatan NOT IN('masukan','persediaan','aset')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih mode, katalog dan pencatatan PPN item';END IF;
 SELECT * INTO m FROM lajur.pajak WHERE(perusahaan_id,id)=(t,p_pajak);
 IF m.id IS NULL OR NOT m.aktif OR m.arah<>'beli'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih katalog PPN pembelian aktif milik perusahaan';END IF;
 SELECT * INTO v FROM lajur.versi_pajak WHERE(perusahaan_id,pajak_id)=(t,m.id)AND mulai<=p_faktur ORDER BY mulai DESC LIMIT 1;
 IF v.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi PPN belum tersedia pada tanggal faktur';END IF;
 SELECT coalesce(v.sampai,min(x.mulai)-1)INTO akhir FROM lajur.versi_pajak x WHERE(x.perusahaan_id,x.pajak_id)=(t,m.id)AND x.mulai>v.mulai;
 IF akhir IS NOT NULL AND p_faktur>akhir THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tidak ada versi PPN efektif pada tanggal faktur';END IF;
 IF v.metode<>'umum'OR v.perlakuan NOT IN('terutang','nol')OR v.tarif IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi PPN efektif belum didukung Tagihan Pembelian';END IF;
 SELECT(x->>'neto')::numeric,(x->>'ppn')::numeric INTO net,vat FROM(SELECT lajur._ppn_angka67(p_nilai,v.tarif,p_mode)x)s;
 IF p_pencatatan='masukan'THEN
  account:=v.akun;
  IF NOT lajur._akun_masukan_pembelian60(t,account)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='PPN Masukan memerlukan akun aset debit aktif yang terpisah dari persediaan dan Kas & Bank';END IF;
 END IF;
 tax:=jsonb_build_object('pajak_id',m.id,'kode',m.kode,'nama',m.nama,'id_versi',v.id,'mulai',v.mulai,'sampai',akhir,'tarif',v.tarif,'metode',v.metode,'perlakuan',v.perlakuan,
 'dasar_hukum',v.referensi,'pasal',v.pasal,'referensi_bukti',p_ref,'mode',p_mode,'pencatatan',p_pencatatan,'akun',account);
 gross:=net+vat;cost:=CASE WHEN account IS NULL THEN gross ELSE net END;
 IF net<1 OR vat<0 OR gross<1 OR cost<1 OR gross>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai neto dan bruto setiap item harus positif dan dalam batas jurnal';END IF;
 RETURN jsonb_build_object('nilai_input',p_nilai,'nilai_dasar',net::bigint,'ppn',vat::bigint,'bruto',gross::bigint,'nilai',cost::bigint,'akun_pajak',account,'data_pajak',tax);
END $$;

CREATE OR REPLACE FUNCTION lajur.simpan_penerimaan_pembelian65(p_doc uuid,p_event uuid,p_key uuid,p_doc_rev integer,p_rev integer,p_aksi text,p_raw jsonb)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;old lajur.penerimaan_pembelian65%ROWTYPE;known lajur.penerimaan_pembelian65%ROWTYPE;
 body jsonb;isi jsonb;units jsonb:='[]';item jsonb;u jsonb;k text;keys uuid[]:='{}';id_unit uuid;q numeric;jumlah numeric;hari date;kontrol date;state text;n integer:=0;fresh boolean;
BEGIN
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF lajur._tujuan_dokumen_pengadaan67(t,p_doc)<>'aset'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen barang belum mendukung penerimaan atau keuangan melalui alur aset';END IF;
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

CREATE OR REPLACE FUNCTION lajur._snapshot_keuangan_pembelian65(p_doc uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;r lajur.penerimaan_pembelian65%ROWTYPE;src lajur.peristiwa_pembelian_aset65%ROWTYPE;dp lajur.peristiwa_pembelian_aset65%ROWTYPE;
 balance jsonb;allowed text[];k text;hari date;invoice_day date;n bigint;debit text;credit text;business text;periods jsonb;proof jsonb;unit_basis jsonb:='[]';items jsonb;item jsonb;price jsonb;u record;
 tax_contract boolean:=p_data->>'scope_pajak'='ppn_aset66';tax jsonb;tax_items jsonb:='[]';unit_tax jsonb;
 net_total bigint;vat_total bigint;line_gross bigint;net_used bigint;vat_used bigint;unit_net bigint;unit_vat bigint;unit_gross bigint;unit_input bigint;
 qty_used numeric;total_asset bigint:=0;total_vat bigint:=0;total_input bigint:=0;total_net bigint:=0;
 line_total bigint;line_used bigint;unit_value bigint;total bigint:=0;last_unit uuid;source_qty numeric;cash text;ap text;advance text;recognized jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF lajur._tujuan_dokumen_pengadaan67(t,p_doc)<>'aset'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen barang belum mendukung penerimaan atau keuangan melalui alur aset';END IF;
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
 IF p_aksi='akui'AND tax_contract THEN allowed:=array_append(allowed,'konfirmasi_ppn');END IF;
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
   IF EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 identity_unit JOIN lajur.rencana_susut_aset_kandidat p ON(p.perusahaan_id,p.aset_id)=(identity_unit.perusahaan_id,identity_unit.aset_id)WHERE(identity_unit.perusahaan_id,identity_unit.dokumen_id)=(t,p_doc))THEN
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
  IF p_data->>'scope_pajak'NOT IN('tanpa_ppn_biaya_bunga','ppn_aset66')OR p_data->>'biaya'<>'0'OR p_data->>'bunga'<>'0'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='PPN, biaya atau bunga aset belum dipetakan; bukan dianggap bebas pajak';END IF;
  IF p_data->>'tanggal_tagihan'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR length(btrim(p_data->>'nomor_tagihan'))NOT BETWEEN 1 AND 120 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nomor dan tanggal tagihan pemasok wajib';END IF;
  invoice_day:=(p_data->>'tanggal_tagihan')::date;
  IF tax_contract AND(invoice_day<>hari OR p_data->>'konfirmasi_ppn'IS DISTINCT FROM'belum_dicatat')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='PPN memerlukan tanggal faktur sama dengan tanggal pengakuan dan konfirmasi belum dibukukan termasuk atas DP/termin; tanggal tidak digeser';END IF;
  IF invoice_day<r.tanggal OR hari<invoice_day THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan sebelum penerimaan atau pengakuan sebelum tagihan belum didukung';END IF;
  IF EXISTS(SELECT FROM lajur.invoice_pembelian_aset65 x WHERE(x.perusahaan_id,x.dokumen_id)=(t,p_doc)AND(x.pemasok_id,x.nomor,x.tanggal)IS DISTINCT FROM(v.pemasok_id,btrim(p_data->>'nomor_tagihan'),invoice_day))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas invoice historis tidak ditulis ulang; gunakan koreksi yang sah';END IF;
  ap:=p_data->>'akun_utang';advance:=p_data->>'akun_dp';
  IF NOT lajur.akun_biaya_terutang_sesuai(t,ap,'utang')OR NOT lajur._akun_aset_nonkas62(t,advance)OR ap=advance THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun utang dan uang muka yang berbeda dan sah';END IF;
  IF jsonb_typeof(p_data->'item')IS DISTINCT FROM'array'OR jsonb_array_length(p_data->'item')<>jsonb_array_length(v.snapshot->'isian'->'item')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Harga aktual dan akun harus mencakup seluruh baris Pembelian';END IF;
  IF EXISTS(SELECT FROM jsonb_array_elements(p_data->'item')x GROUP BY x->>'id'HAVING count(*)>1)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas baris harga aktual berulang';END IF;
  FOR item IN SELECT value FROM jsonb_array_elements(v.snapshot->'isian'->'item')LOOP
   SELECT value INTO price FROM jsonb_array_elements(p_data->'item')WHERE value->>'id'=item->>'id';
   IF price IS NULL OR jsonb_typeof(price)<>'object'OR NOT(price?&ARRAY['id','harga','akun_aset'])
   OR price-(CASE WHEN tax_contract THEN ARRAY['id','harga','akun_aset','mode_pajak','pajak_id','kredit_ppn']ELSE ARRAY['id','harga','akun_aset']END)::text[]<>'{}'::jsonb
   OR(tax_contract AND NOT(price?&ARRAY['mode_pajak','pajak_id','kredit_ppn']))
   OR EXISTS(SELECT FROM jsonb_each(price)x WHERE jsonb_typeof(x.value)<>'string')OR price->>'harga'!~'^[0-9]{1,16}([.][0-9]{1,2})?$'
   OR(price->>'harga')::numeric>9999999999999.99 OR NOT lajur._akun_aset_nonkas62(t,price->>'akun_aset')OR price->>'akun_aset'=ANY(ARRAY[ap,advance])THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa harga tagihan, akun aset dan pilihan pajak pada setiap baris';END IF;
   line_total:=round((item->>'jumlah')::numeric*(price->>'harga')::numeric*100);line_used:=0;
   IF tax_contract THEN
    IF price->>'mode_pajak'='tanpa_pajak'THEN
     IF price->>'pajak_id'<>''OR price->>'kredit_ppn'<>''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Item tanpa PPN tidak membawa katalog atau pencatatan pajak';END IF;
     tax:=jsonb_build_object('nilai_input',line_total,'nilai_dasar',line_total,'ppn',0,'bruto',line_total,'nilai',line_total,'akun_pajak',NULL,'data_pajak',NULL);
    ELSE
     IF price->>'mode_pajak'NOT IN('termasuk','belum_termasuk')OR price->>'kredit_ppn'NOT IN('masukan','aset')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih PPN Masukan atau tambahkan PPN ke nilai aset pada setiap barang';END IF;
     tax:=lajur._pajak_item_pembelian66(t,invoice_day,business,line_total,price->>'mode_pajak',(price->>'pajak_id')::uuid,price->>'kredit_ppn');
     IF tax->>'akun_pajak'IS NOT NULL AND((tax->>'akun_pajak')=ANY(ARRAY[ap,advance])
      OR EXISTS(SELECT FROM jsonb_array_elements(p_data->'item')x WHERE x->>'akun_aset'=tax->>'akun_pajak')
      OR EXISTS(SELECT FROM lajur.profil_akun_aset62 x WHERE x.perusahaan_id=t AND(tax->>'akun_pajak')=ANY(ARRAY[x.akun_aset,x.akun_dp])))THEN
      RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun PPN Masukan harus terpisah dari seluruh akun aset, uang muka dan utang';END IF;
    END IF;
    net_total:=(tax->>'nilai_dasar')::bigint;vat_total:=(tax->>'ppn')::bigint;line_gross:=(tax->>'bruto')::bigint;
    tax_items:=tax_items||jsonb_build_array((tax-'nilai')||jsonb_build_object('id',item->>'id','nama',item->>'nama','harga',price->>'harga','nilai_aset',tax->'nilai','mode_pajak',price->>'mode_pajak','pajak_id',price->>'pajak_id','kredit_ppn',price->>'kredit_ppn'));
    total_asset:=total_asset+(tax->>'nilai')::bigint;total_vat:=total_vat+vat_total;total_net:=total_net+net_total;
    IF price->>'kredit_ppn'='masukan'THEN total_input:=total_input+vat_total;END IF;
    net_used:=0;vat_used:=0;qty_used:=0;
   END IF;
   SELECT id INTO STRICT last_unit FROM lajur.unit_penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,revisi,item_id)=(t,p_doc,r.revisi,(item->>'id')::uuid)ORDER BY urutan DESC LIMIT 1;
   FOR u IN SELECT * FROM lajur.unit_penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,revisi,item_id)=(t,p_doc,r.revisi,(item->>'id')::uuid)ORDER BY urutan LOOP
    IF tax_contract THEN
     qty_used:=qty_used+u.jumlah;
     unit_net:=CASE WHEN u.id=last_unit THEN net_total-net_used ELSE round(net_total::numeric*qty_used/(item->>'jumlah')::numeric)-net_used END;
     unit_vat:=CASE WHEN u.id=last_unit THEN vat_total-vat_used ELSE round(vat_total::numeric*qty_used/(item->>'jumlah')::numeric)-vat_used END;
     net_used:=net_used+unit_net;vat_used:=vat_used+unit_vat;unit_gross:=unit_net+unit_vat;
     unit_input:=CASE WHEN price->>'kredit_ppn'='masukan'THEN unit_vat ELSE 0 END;unit_value:=unit_gross-unit_input;
     IF unit_net<0 OR unit_vat<0 OR unit_gross<>unit_value+unit_input THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi pajak unit tidak dapat direkonsiliasi';END IF;
    ELSE unit_value:=CASE WHEN u.id=last_unit THEN line_total-line_used ELSE round(u.jumlah*(price->>'harga')::numeric*100)END;
    END IF;
    IF unit_value<=0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Basis unit harus positif; nilai nol tidak dinaikkan otomatis';END IF;
    line_used:=line_used+unit_value;
    unit_tax:=jsonb_build_object('unit',u.id,'item',u.item_id,'jumlah',trim_scale(u.jumlah)::text,'basis',unit_value,'akun_aset',price->>'akun_aset','akun_dp',advance,'akun_utang',ap,'sumber',u.snapshot,'revisi_penerimaan',r.revisi);
    IF tax_contract THEN unit_tax:=unit_tax||jsonb_build_object('bruto',unit_gross,'neto',unit_net,'ppn',unit_vat,'ppn_masukan',unit_input,'akun_pajak',tax->'akun_pajak','data_pajak',tax->'data_pajak','mode_pajak',price->>'mode_pajak','kredit_ppn',price->>'kredit_ppn');END IF;
    unit_basis:=unit_basis||jsonb_build_array(unit_tax);
   END LOOP;
   IF(tax_contract AND(line_used<>(tax->>'nilai')::bigint OR net_used<>net_total OR vat_used<>vat_total))OR(NOT tax_contract AND line_used<>line_total)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi basis unit tidak sama dengan tagihan';END IF;
   total:=total+CASE WHEN tax_contract THEN line_gross ELSE line_total END;
  END LOOP;
  n:=total;proof:=to_jsonb(r);debit:=NULL;credit:=ap;
 END IF;
 IF n IS NULL OR n<=0 OR n>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai kejadian di luar batas jurnal';END IF;
 IF cash IS NOT NULL AND NOT lajur.akun_biaya_terutang_sesuai(t,cash,'kas')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih rekening Kas atau Bank yang aktif';END IF;
 RETURN jsonb_build_object('perusahaan',t,'aktor',a,'dokumen',p_doc,'versi_dokumen',v.id,'revisi_dokumen',v.revisi,'sumber',v.snapshot,'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,
 'tanggal',hari,'jumlah',n,'bisnis',business,'debit',debit,'kredit',credit,'saldo',balance,'penerimaan',proof,'basis_unit',unit_basis,'sumber_dp',to_jsonb(dp),'sumber_pembalik',to_jsonb(src),'periode',periods,'kontrak',65)||CASE WHEN tax_contract THEN jsonb_build_object('kontrak_ppn',66,'item_pajak',tax_items,'total_aset',total_asset,'total_ppn',total_vat,'total_dasar',total_net,'total_ppn_masukan',total_input)ELSE'{}'::jsonb END;
END $$;

CREATE OR REPLACE FUNCTION lajur.simpan_keuangan_pembelian65(p_doc uuid,p_event uuid,p_key uuid,p_aksi text,p_data jsonb,p_asal uuid,p_fp text)RETURNS uuid
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;r lajur.penerimaan_pembelian65%ROWTYPE;known lajur.peristiwa_pembelian_aset65%ROWTYPE;src lajur.peristiwa_pembelian_aset65%ROWTYPE;
 snap jsonb;body jsonb;keys uuid[];u record;b jsonb;k text;asset uuid;acquisition uuid;proof_id uuid;child_event uuid;child_key uuid;child_data jsonb;child_snap jsonb;child_fp text;
 existing lajur.identitas_unit_pembelian65%ROWTYPE;profile lajur.profil_akun_aset62%ROWTYPE;meta_only boolean;fresh boolean;actual_sum bigint:=0;back_count integer:=0;ds jsonb;event_kind text;
BEGIN
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF lajur._tujuan_dokumen_pengadaan67(t,p_doc)<>'aset'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen barang belum mendukung penerimaan atau keuangan melalui alur aset';END IF;
 IF p_aksi='akui'THEN PERFORM pg_advisory_xact_lock(hashtextextended('lajur/ppn-aset66/profil/'||t::text,0));END IF;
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
 IF p_aksi='akui'AND p_data->>'scope_pajak'='ppn_aset66'THEN
  PERFORM lajur._kunci_pajak_pembelian60(t,(SELECT coalesce(jsonb_agg(x),'[]')FROM jsonb_array_elements(p_data->'item')x WHERE x->>'mode_pajak'IN('termasuk','belum_termasuk')));
 END IF;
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
   IF snap->>'kontrak_ppn'='66'THEN INSERT INTO lajur.konteks_pajak_anak66 VALUES(t,pg_backend_pid(),txid_current(),acquisition,b);END IF;
   child_event:=md5('lajur/pembelian65/recognition/'||p_event::text||'/'||u.id::text)::uuid;child_key:=lajur._kunci_anak_pembelian65(p_key,u.id,'uang');
   child_data:=jsonb_build_object('tanggal',p_data->>'tanggal','jumlah',b->>'basis','nomor_tagihan',btrim(p_data->>'nomor_tagihan'),'tanggal_tagihan',p_data->>'tanggal_tagihan',
    'bukti','Alokasi unit '||child_event::text,'scope_pajak',CASE WHEN snap->>'kontrak_ppn'='66'THEN'ppn_aset66'ELSE'tanpa_ppn_biaya_bunga'END,'bunga','0','biaya','0','penerimaan_id',proof_id);
   child_snap:=lajur.snapshot_perolehan_aset62(acquisition,child_event,'akui',child_data,NULL);child_fp:=encode(sha256(convert_to(child_snap::text,'UTF8')),'hex');
   PERFORM lajur.simpan_perolehan_aset62(acquisition,child_event,child_key,'akui',child_data,NULL,child_fp);
   DELETE FROM lajur.konteks_pembelian_anak65 WHERE(perusahaan_id,backend,transaksi,perolehan_id)=(t,pg_backend_pid(),txid_current(),acquisition);
   INSERT INTO lajur.pengakuan_unit_pembelian65 VALUES(t,p_doc,p_event,u.id,child_event,(b->>'basis')::bigint);
   actual_sum:=actual_sum+coalesce(b->>'bruto',b->>'basis')::bigint;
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

CREATE OR REPLACE FUNCTION lajur._snapshot_uang_muka_pengadaan65(p_scope text,p_root uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;h lajur.perolehan_nonstok_kandidat%ROWTYPE;
 asset lajur.aset_register%ROWTYPE;profile lajur.profil_akun_aset62%ROWTYPE;src record;dp record;ack record;
 balance jsonb;periods jsonb;allowed text[];k text;day date;n bigint;business text;debit text;credit text;cash text;advance text;ap text;
 earliest date;legacy jsonb:='{}';source jsonb;used numeric;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_scope='dokumen'AND lajur._tujuan_dokumen_pengadaan67(t,p_root)<>'aset'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen barang belum mendukung penerimaan atau keuangan melalui alur aset';END IF;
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

CREATE OR REPLACE FUNCTION lajur._simpan_uang_muka_pengadaan65(p_scope text,p_root uuid,p_event uuid,p_key uuid,p_aksi text,p_data jsonb,p_asal uuid,p_fp text)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;snap jsonb;known record;src record;fresh boolean;note text;supplier uuid;
BEGIN
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_scope='dokumen'AND lajur._tujuan_dokumen_pengadaan67(t,p_root)<>'aset'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen barang belum mendukung penerimaan atau keuangan melalui alur aset';END IF;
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

CREATE OR REPLACE FUNCTION lajur._pembayaran_grup_pembelian65(p_doc uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS TABLE(tanggal date,kas text,jumlah bigint,referensi text,asal uuid)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE t uuid;k text;expected text[];BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_nonstok_kandidat();
 IF lajur._tujuan_dokumen_pengadaan67(t,p_doc)<>'aset'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen barang belum mendukung penerimaan atau keuangan melalui alur aset';END IF;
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

CREATE OR REPLACE FUNCTION lajur._sumber_tagihan_pembelian65(p_t uuid,p_tagihan uuid)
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
 IF lajur._tujuan_dokumen_pengadaan67(p_t,r.aset_dokumen_id)<>'aset'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen barang belum mendukung penerimaan atau keuangan melalui alur aset';END IF;
  PERFORM lajur._kontrak_aset62();
  IF NOT EXISTS(SELECT FROM lajur._konteks_nonstok_kandidat()k WHERE k.perusahaan_id=p_t)THEN RAISE NO_DATA_FOUND;END IF;
  SELECT * INTO STRICT ds FROM lajur.dokumen_pembelian65 x WHERE(x.perusahaan_id,x.id)=(p_t,r.aset_dokumen_id);
  SELECT * INTO STRICT v FROM lajur.versi_dokumen_pembelian65 x WHERE(x.perusahaan_id,x.dokumen_id)=(p_t,ds.id)ORDER BY x.revisi DESC LIMIT 1;
  SELECT * INTO STRICT e FROM lajur.peristiwa_pembelian_aset65 x WHERE(x.perusahaan_id,x.dokumen_id,x.jenis)=(p_t,ds.id,'akui')
   AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(p_t,x.id));
  IF v.status<>'disetujui'OR e.jumlah<>(SELECT coalesce(sum(coalesce(b->>'bruto',b->>'basis')::numeric),0)FROM jsonb_array_elements(e.snapshot->'basis_unit')b)
   OR(SELECT count(*)FROM lajur.pengakuan_unit_pembelian65 x WHERE(x.perusahaan_id,x.peristiwa_id)=(p_t,e.id))<>jsonb_array_length(e.snapshot->'basis_unit')
   OR EXISTS(SELECT FROM lajur.pengakuan_unit_pembelian65 x LEFT JOIN lajur.event_nonstok_kandidat c ON(c.perusahaan_id,c.id,c.jenis)=(x.perusahaan_id,x.pengakuan_anak,'akui')
    LEFT JOIN LATERAL(SELECT b FROM jsonb_array_elements(e.snapshot->'basis_unit')b WHERE(b->>'unit')::uuid=x.unit_id)z ON true
    WHERE(x.perusahaan_id,x.peristiwa_id)=(p_t,e.id)AND(c.id IS NULL OR z.b IS NULL OR x.basis<>c.jumlah OR x.basis<>(z.b->>'basis')::bigint))THEN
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
CREATE FUNCTION lajur.registri_pengadaan67()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0067_pengadaan_barang_komersial'AND(SELECT count(*)FROM lajur.migrasi_modul)=64
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES ('0004_kontak','615b95504c9a629af69b2881ea84756686838a58037bc33745c37c6dd7d872d4'),('0005_produk','b8b2dec1afcf7e064dfd929aef3dbde0956c1a4c641ddb2826ba1e7d61092448'),('0006_pajak','42f9ad176542865b3cd1f3afc2adb9a8c8e79ced7d6bb1a268528aba5395a4b4'),('0007_biaya_terutang','501d9168382eddd31ba1c37ab73b3417c733252d7f6a848095baa4d4686452ed'),('0008_draf_dokumen_biaya','9c28d05181536fd05f88702153e6397705211367a144bf30d3494ff79dc6fd65'),('0009_posting_dokumen_biaya','5a477fbc72bbac3e5a1822e49720b926c6c60fdb410828445bdd96601fa983fb'),('0010_pelunasan_item_biaya','e2b901d31bd51f8d98855b1fb71ec2f353301c4f580d13e77eeace95c98228b5'),('0011_koreksi_pembayaran_item','74367f96d224104867abbfdd36f1036424db0be14492a179e569a923b9865aaa'),('0012_faktur_jasa','b240860c1ce5016142cff62d05fd7cad15468d26a41f293b4c03cbe4774e5f59'),('0013_ppn_faktur_jasa','e6518ce7d97cddfe91987eee3cd6604db3309cd7589704034350e4d54702c74f'),('0014_koreksi_dokumen_biaya','14626396dc5c847e8a52e8c5e0ef9eeb804220ca629802ef83446ed41070e797'),('0015_koreksi_biaya_campuran','83e39e9c7c9dca37942429215740dcde98d9c04d38a05f46a5ba54fae741885e'),('0016_koreksi_biaya_parsial','627f9d3f1f08b1166cc142de689b832a63acbe4fd757208585af0bff475791c8'),('0017_koreksi_biaya_langsung','b698ff14e7d3aed183894637ee6e40d3b5d69efd3c53c3c1ef358711189da319'),('0018_hapus_biaya','0ea44d0a67ac99ac16095aad9a13e7ce0749dc2564ab9042b33e77fa3ce3e69f'),('0019_koreksi_penerimaan_jasa','eb04f2c85a21970f38e31c1c88feda3efd14082e8ffbf5c72c293708b31f6b40'),('0020_koreksi_faktur_jasa','5b05ba89c8d4e07073c625ee2dab0989748e42087e647399fe3a7d5af4b9f4cb'),('0021_hapus_faktur_jasa','f6e968123c09e6b4fc119a5041c0c1e746c90f64c50d8ef929c9ae4885f22229'),('0022_gudang_profil_persediaan','6c178d6499bc50892b8af60d29aefa910b419109206fcf024f1aab86734686e1'),('0023_saldo_awal_stok','5354fc67feb81ef76d58fb59a7581944d15cf307e21c39bb6ddbefb3fa6e31e6'),('0024_transfer_stok','ac77a90563e7596f267d6edefb185a24b9fa5a737b0da2499f8d4da4885a9ad7'),('0025_transfer_sebagian','c8277d922fb9a6e5bb27253e8c5282fbae516ffd16333aeb7194129b78e6b5fd'),('0026_pembelian_barang','9514af351354e8976effd9a8e2acc8960605ed81f4f8c07a62b6fd39f7bd6ed9'),('0027_pembayaran_pembelian','7532e091a8d9d538182e9a7dec02134aa461b39b62885a465d10bc8403cc2988'),('0028_produk_manufaktur','d0a480e95c81e7d1ee626c985dcfdff5f231b4f0344ff891b0e105a9ae978b29'),('0029_konversi_produk','7c6315cc52932230a8108d9493815c2814be37104cb7bae31bf84fb3474f0abb'),('0030_konversi_hasil_samping','d4af212b038bcd945fb0d585c8bf6b6e6631ecd88be0b24670df3cf66dd24751'),('0031_faktur_barang','ea565b209c12e652eb56c111bd6dd596c24d10acc1d26580d71f2ef1e01fdb08'),('0032_indeks_buku_besar','5ac80c472aa45c2f45f82c892e464bf174401a1893efac629216f56a030be9da'),('0033_koreksi_konversi','622d659b732a6e038ef306c7f593a989034defc5153a5d029bdb6cb1df13484e'),('0034_formula_opsional','6b145f166530ec1fb8b9877d5ef2d17afd7fc38edbe4f5974e5f4f635f5c9f76'),('0035_jurnal_manual','710f251e1fccace5c86eb57ec94f16fb2d32ba7ec8f5b241e0a48daf668b386c'),('0036_jurnal_berulang','c61e2f590da8e3887770a3d71cccf36ca855a89356840f41be21c87b3e5a2bc1'),('0037_nomor_jurnal','dda5ef5faee46859273f2087de08f9586a282149c09be9ed59f55f38b6d3e648'),('0038_biaya_dimuka','8aaa0e5b6f2724f175bb134cc37732f7cbbdd8a79fb9373fdbb6d927991a3593'),('0039_koreksi_biaya_dimuka','92ff72d000f73de60dfa0a592943c6daf217222ad62727b1c06552b4e643965f'),('0040_penanggung_biaya_dimuka','937934d4a6e8df49960cd79b5346e1d3c94d46d5df54ce8e616a52cd65ba7406'),('0041_otomasi_perusahaan','640a701b541a590b2a621027879dec1648b6515c28e4cdaffad56ef233ee7a91'),('0042_berulang_perusahaan','fbfb04cdfc055da3702ecb5172d1fd16a0ce7f18dceeaa5513ccd251924e5b08'),('0043_penawaran','f811ca26743cc793922675a5f8c9dd0ca3ddaa4f1a1d6c6c28a8fb88a08157a0'),('0044_pemesanan','985bd23bed1010a6c264f6312ee111d464a4c982dd0b0d9ae96db9226e1fd70f'),('0045_dp_pemesanan','ea7d72053c3628f9bbac3efa5f6005543747c7c2aab3cc6b65a0422213e8a7da'),('0046_pengiriman','153dd4c07dbb75e576adab07df1e797c527170b8e41cafea9bfdd30162ed74d7'),('0047_penjualan_fondasi','7d03dc005715b0ced60d312ae65c332262db173ff907d864667e85b5c25a0b64'),('0048_tagihan_barang','f1b05082c32dfa52b72a48a5b9529ec2839b1e5ba97e1c9e80a9049217198e48'),('0049_penyelesaian_penjualan','c9dc7eca03a8b6fdb09ab58d75c2e6e260280647d68dcf42eda2b3f466f5754a'),('0050_koreksi_retur_penjualan','679275e2861510fccb99455195c13803a5c8d96a195bc15f86d09b91a9e363e5'),('0051_penjualan_kontrak','f223ff17963a3d807e3cd4bb785de04f0ebf3e8985e34c493409b50ab544be9c'),('0052_penjualan_proof','ba0bc8630d5341a211b01de26253c4831b7e4697c1e45ce9dfdee26ef2da287e'),('0053_penjualan_baca','6e2485334adde95908174dcd0f5f1fceffd1dca4f19137ee87b6837f55b43a8b'),('0054_pengiriman_pajak','f7e9cb975e350b398794038f8c859d3f06a069184b4039b153ab8d9b346394e7'),('0055_penjualan_keuangan_proof','71dd82b70f8537f3abcf7811d00e5605f26ddbdd726a13e0b17aa957484fe8d6'),('0056_penjualan_entrypoint','2c9fcf03e6772fd5eacbc789a7a12889af7931f3e245d84ad0b3435f10edc179'),('0057_biaya_lunas','99262d201def69e4ea532a8e239f344685720f5736520cc9ebe8b5dd31856916'),('0058_biaya_berulang','f278695defeda4bc1709715d104321b901d3baad37381e7090dd340f0ca927fc'),('0059_biaya_berulang_ppn','b79f82daf246f90f5a7c981d2947f3632b0c323781da0861f57e8526a487d9af'),('0060_ppn_pembelian','1420b1c54064729cd54fc8878f8e57020ecf833d87664816db60f84704a3e1fb'),('0061_rekonsiliasi_bank_manual','bae445211c261105015615ede952592bbf7348a3522bb4080f3aef661fbe3a53'),('0062_aset_tetap','0b518db1cb23dbb0c3914c212b1d2cacf7f7c9854b388d44d408863140f767a0'),('0063_otomasi_aset','ff89734cd36af0c3c6198e923aa8d46c9412b6ad3348bcb4779fd65a0210aee6'),('0064_dependensi_pengakuan_aset','64e298c5e9221dc8a862d9dbe93df42cf9938b48c1ec1cea0125a17864e8c874'),('0065_pembelian_aset_berunit','aeba7ec71962376dd95b37dd13c68182683491e860e54f498ad2a87d77988a01'),('0066_ppn_pembelian_aset','80a64a5e09d6597234c2088cc6670d51caf06e67cb75cdfe37f4d4aeef36ebba')),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0067_pengadaan_barang_komersial')
 SELECT FROM expected e FULL JOIN observed o USING(versi)WHERE e.sha256 IS DISTINCT FROM o.sha256)
$$;
REVOKE ALL ON FUNCTION lajur.registri_pengadaan67()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_pengadaan67()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur.registri_ppn_aset66()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT '80a64a5e09d6597234c2088cc6670d51caf06e67cb75cdfe37f4d4aeef36ebba'::text WHERE lajur.registri_pengadaan67()IS NOT NULL
$$;
