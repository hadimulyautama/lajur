-- PPN Tagihan Pembelian60. Atomic successor59; no rewrite of old facts.
-- Same actual receipt/invoice date for VAT is a temporary capability boundary,
-- not a tax rule. Do not change supplied dates. No new business EXECUTE grants.
DO $pre60$ BEGIN
 IF current_user<>'lajur_pilot_owner'OR(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0059_biaya_berulang_ppn')
 IS DISTINCT FROM'b79f82daf246f90f5a7c981d2947f3632b0c323781da0861f57e8526a487d9af'THEN
 RAISE EXCEPTION 'Prasyarat PPN Pembelian60 berbeda';END IF;
END $pre60$;
CREATE FUNCTION lajur._normalisasi_pembelian60(p_item jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE i jsonb;plain jsonb:='[]';canon jsonb;rows jsonb:='[]';n integer:=0;pid uuid;
BEGIN
 IF jsonb_typeof(p_item)IS DISTINCT FROM'array'OR jsonb_array_length(p_item)NOT BETWEEN 1 AND 20 OR octet_length(p_item::text)>65536 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi satu sampai20 barang pembelian';END IF;
 FOR i IN SELECT value FROM jsonb_array_elements(p_item)LOOP
  IF jsonb_typeof(i)IS DISTINCT FROM'object'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Item pembelian tidak valid';END IF;
  IF i?'mode_pajak'THEN
   IF jsonb_typeof(i->'mode_pajak')IS DISTINCT FROM'string'OR i->>'mode_pajak'NOT IN('termasuk','belum_termasuk')
   OR jsonb_typeof(i->'pajak_id')IS DISTINCT FROM'string'OR jsonb_typeof(i->'kredit_ppn')IS DISTINCT FROM'string'
   OR i->>'kredit_ppn'NOT IN('masukan','persediaan')OR i-ARRAY['produk','satuan','jumlah','nilai','mode_pajak','pajak_id','kredit_ppn']::text[]<>'{}'THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih mode, katalog dan pencatatan PPN item';END IF;
   pid:=(i->>'pajak_id')::uuid;IF pid IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih katalog PPN item';END IF;
  ELSIF i?'pajak_id'OR i?'kredit_ppn'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Item tanpa PPN tidak boleh membawa pengaturan pajak';END IF;
  plain:=plain||jsonb_build_array(i-ARRAY['mode_pajak','pajak_id','kredit_ppn']::text[]);
 END LOOP;
 -- Legacy four-field canonical form stays byte-for-byte unchanged.
 canon:=lajur.normalisasi_saldo_awal(plain);
 FOR i IN SELECT value FROM jsonb_array_elements(p_item)LOOP
  IF i?'mode_pajak'THEN
   rows:=rows||jsonb_build_array((canon->n)||jsonb_build_object('mode_pajak',i->>'mode_pajak','pajak_id',(i->>'pajak_id')::uuid,'kredit_ppn',i->>'kredit_ppn'));
  ELSE rows:=rows||jsonb_build_array(canon->n);END IF;n:=n+1;
 END LOOP;RETURN rows;
END $$;
CREATE FUNCTION lajur._akun_masukan_pembelian60(t uuid,p_akun text)RETURNS boolean
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,p_akun)AND r.aktif AND r.kategori='aset'AND r.saldo_normal='debit'
 AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE c.perusahaan_id=t AND c.induk_kode=r.kode AND c.aktif))
 AND NOT EXISTS(SELECT FROM lajur.profil_persediaan WHERE perusahaan_id=t AND akun_persediaan=p_akun)
 AND NOT EXISTS(SELECT FROM lajur.peristiwa_stok WHERE perusahaan_id=t AND akun_persediaan=p_akun)
 AND NOT EXISTS(WITH RECURSIVE kas(kode)AS(
 SELECT kode FROM lajur.rekening WHERE perusahaan_id=t AND kode='1100'AND kategori='aset'
 UNION SELECT r.kode FROM lajur.rekening r JOIN kas k ON r.induk_kode=k.kode WHERE r.perusahaan_id=t AND r.kategori='aset')SELECT FROM kas WHERE kode=p_akun)
$$;
CREATE FUNCTION lajur._kunci_pajak_pembelian60(t uuid,p_item jsonb)RETURNS void
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE m lajur.pajak%ROWTYPE;BEGIN
 -- All relevant product/profile row locks are ALREADY owned by26. NOWAIT
 -- never waits while holding them for an unrelated profile writer's table
 -- upgrade. This stabilizes mapping until this purchase commits; a later
 -- master remap remains a separate existing capability, not silently banned.
 IF EXISTS(SELECT FROM jsonb_array_elements(p_item)v WHERE v->>'kredit_ppn'='masukan')THEN
  LOCK TABLE lajur.profil_persediaan IN SHARE MODE NOWAIT;
 END IF;
 FOR m IN SELECT x.* FROM lajur.pajak x WHERE x.perusahaan_id=t AND x.id IN(
 SELECT(v->>'pajak_id')::uuid FROM jsonb_array_elements(p_item)v WHERE v?'mode_pajak')ORDER BY x.id FOR SHARE LOOP NULL;END LOOP;
END $$;
CREATE FUNCTION lajur._snapshot_pembelian60(p_id uuid,p_gudang uuid,p_pemasok uuid,p_hari date,p_faktur date,p_jatuh date,p_no text,p_ap text,p_ref text,p_item jsonb,p_abaikan uuid,p_sebelum bigint)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;canon jsonb;plain jsonb:='[]';rows jsonb:='[]';taxes jsonb:='[]';i jsonb;meta jsonb;base jsonb;m lajur.pajak%ROWTYPE;v lajur.versi_pajak%ROWTYPE;
 n integer:=0;masuk numeric;net numeric;vat numeric;gross numeric;cost numeric;akhir date;account text;tax jsonb;
 total_net numeric:=0;total_vat numeric:=0;total_cost numeric:=0;total_input numeric:=0;total_gross numeric:=0;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();canon:=lajur.normalisasi_pembelian_barang(p_item);
 IF p_hari IS DISTINCT FROM p_faktur THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Barang dan faktur bertanggal berbeda. Alur penerimaan barang dan penagihan terpisah dengan PPN belum tersedia; transaksi belum disimpan.';END IF;
 IF p_ref IS NULL OR btrim(p_ref)=''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi referensi/bukti PPN Pembelian';END IF;
 FOR i IN SELECT value FROM jsonb_array_elements(canon)LOOP
  masuk:=(i->>'nilai')::numeric;net:=masuk;vat:=0;account:=NULL;tax:=NULL;
  IF i?'mode_pajak'THEN
   SELECT * INTO m FROM lajur.pajak WHERE(perusahaan_id,id)=(t,(i->>'pajak_id')::uuid);
   IF m.id IS NULL OR NOT m.aktif OR m.arah<>'beli'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih katalog PPN pembelian aktif milik perusahaan';END IF;
   -- Latest FIRST, support validation AFTER: never fall back to an old rate.
   SELECT * INTO v FROM lajur.versi_pajak WHERE(perusahaan_id,pajak_id)=(t,m.id)AND mulai<=p_faktur ORDER BY mulai DESC LIMIT 1;
   IF v.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi PPN belum tersedia pada tanggal faktur';END IF;
   SELECT coalesce(v.sampai,min(x.mulai)-1)INTO akhir FROM lajur.versi_pajak x WHERE(x.perusahaan_id,x.pajak_id)=(t,m.id)AND x.mulai>v.mulai;
   IF akhir IS NOT NULL AND p_faktur>akhir THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tidak ada versi PPN efektif pada tanggal faktur';END IF;
   IF v.metode<>'umum'OR v.perlakuan NOT IN('terutang','nol')OR v.tarif IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi PPN efektif belum didukung Tagihan Pembelian';END IF;
   IF i->>'mode_pajak'='termasuk'THEN vat:=round(masuk*v.tarif/(100+v.tarif));net:=masuk-vat;ELSE vat:=round(masuk*v.tarif/100);END IF;
   IF i->>'kredit_ppn'='masukan'THEN
    account:=v.akun;
    IF NOT lajur._akun_masukan_pembelian60(t,account)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='PPN Masukan memerlukan akun aset debit aktif yang terpisah dari persediaan dan Kas & Bank';END IF;
   END IF;
   tax:=jsonb_build_object('pajak_id',m.id,'kode',m.kode,'nama',m.nama,'id_versi',v.id,'mulai',v.mulai,'sampai',akhir,'tarif',v.tarif,'metode',v.metode,'perlakuan',v.perlakuan,
    'dasar_hukum',v.referensi,'pasal',v.pasal,'referensi_bukti',p_ref,'mode',i->>'mode_pajak','pencatatan',i->>'kredit_ppn','akun',account);
  END IF;
  gross:=net+vat;cost:=CASE WHEN account IS NULL THEN gross ELSE net END;
  IF net<1 OR vat<0 OR gross<1 OR cost<1 OR gross>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai neto dan bruto setiap item harus positif dan dalam batas jurnal';END IF;
  total_net:=total_net+net;total_vat:=total_vat+vat;total_cost:=total_cost+cost;total_gross:=total_gross+gross;
  IF account IS NOT NULL THEN total_input:=total_input+vat;END IF;
  plain:=plain||jsonb_build_array((i-ARRAY['mode_pajak','pajak_id','kredit_ppn']::text[])||jsonb_build_object('nilai',cost::bigint));
  taxes:=taxes||jsonb_build_array(CASE WHEN tax IS NULL THEN '{}'::jsonb ELSE jsonb_build_object('nilai_input',masuk::bigint,'nilai_dasar',net::bigint,'ppn',vat::bigint,'bruto',gross::bigint,
   'mode_pajak',i->>'mode_pajak','pajak_id',i->>'pajak_id','kredit_ppn',i->>'kredit_ppn','akun_pajak',account,'data_pajak',tax)END);
 END LOOP;
 IF total_gross>100000000000000 OR total_cost>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total Tagihan Pembelian melebihi batas jurnal';END IF;
 -- The unchanged effective26+29 core performs stock/cutoff/master validation.
 -- It receives cost, not gross AP, and therefore keeps FIFO/average unmodified.
 base:=lajur._snapshot_pembelian26(p_id,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,plain,p_abaikan,p_sebelum);
 FOR meta IN SELECT value FROM jsonb_array_elements(base->'item')LOOP rows:=rows||jsonb_build_array(meta||(taxes->n));n:=n+1;END LOOP;
 RETURN base||jsonb_build_object('kontrak_ppn',60,'tanpa_ppn',false,'input',canon,'item',rows,'total',total_gross::bigint,
 'total_dasar',total_net::bigint,'total_ppn',total_vat::bigint,'total_persediaan',total_cost::bigint,'total_ppn_masukan',total_input::bigint);
END $$;
CREATE FUNCTION lajur._baris_pembelian60(p_snapshot jsonb,p_ap text)RETURNS jsonb
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 WITH parts AS(
 SELECT v->>'akun_persediaan'akun,(v->>'nilai')::numeric debit,0::numeric kredit FROM jsonb_array_elements(p_snapshot->'item')v
 UNION ALL SELECT v->>'akun_pajak',(v->>'ppn')::numeric,0::numeric FROM jsonb_array_elements(p_snapshot->'item')v WHERE v->>'akun_pajak'IS NOT NULL AND(v->>'ppn')::numeric>0
 ),grouped AS(SELECT akun,sum(debit)::bigint debit,sum(kredit)::bigint kredit FROM parts GROUP BY akun)
 SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',debit,'kredit',kredit)ORDER BY ord,akun)FROM(
 SELECT 0 ord,akun,debit,kredit FROM grouped UNION ALL SELECT 1,p_ap,0::bigint,(p_snapshot->>'total')::bigint)z
$$;
CREATE FUNCTION lajur.registri_ppn_pembelian60()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0060_ppn_pembelian'
$$;
REVOKE ALL ON FUNCTION lajur._normalisasi_pembelian60(jsonb),lajur._akun_masukan_pembelian60(uuid,text),lajur._kunci_pajak_pembelian60(uuid,jsonb),
 lajur._snapshot_pembelian60(uuid,uuid,uuid,date,date,date,text,text,text,jsonb,uuid,bigint),lajur._baris_pembelian60(jsonb,text),lajur.registri_ppn_pembelian60()
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.registri_ppn_pembelian60()TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Preserve OID, attributes and ACL; reject unknown predecessor bodies.
DO $patch60_normalisasi_pembelian_barang$
DECLARE src text;decl text;attrs jsonb;nowattrs jsonb;replacement text:=$body60$
 SELECT lajur._normalisasi_pembelian60(p_item)
$body60$;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-ARRAY['prosrc','prosqlbody']::text[] INTO STRICT src,decl,attrs FROM pg_proc p WHERE oid=to_regprocedure('lajur.normalisasi_pembelian_barang(jsonb)');
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'a4f8fd9be2f7dcb4efdc6ce47901a64c9aa08856f6766e8829d0a8258c880469'THEN RAISE EXCEPTION 'Predecessor body differs: normalisasi_pembelian_barang';END IF;
 IF strpos(decl,src)=0 THEN RAISE EXCEPTION 'Predecessor definition differs: normalisasi_pembelian_barang';END IF;
 EXECUTE replace(decl,src,replacement);
 SELECT to_jsonb(p)-ARRAY['prosrc','prosqlbody']::text[] INTO STRICT nowattrs FROM pg_proc p WHERE oid=to_regprocedure('lajur.normalisasi_pembelian_barang(jsonb)');
 IF attrs IS DISTINCT FROM nowattrs THEN RAISE EXCEPTION 'Attributes or ACL changed: normalisasi_pembelian_barang';END IF;
END $patch60_normalisasi_pembelian_barang$;

-- Preserve OID, attributes and ACL; reject unknown predecessor bodies.
DO $patch60__snapshot_pembelian26$
DECLARE src text;decl text;attrs jsonb;nowattrs jsonb;replacement text:=$body60$
DECLARE t uuid;a uuid;g lajur.gudang%ROWTYPE;c lajur.kontak%ROWTYPE;r lajur.rekening%ROWTYPE;periode jsonb;canon jsonb;
 item jsonb;meta jsonb;bs jsonb;items jsonb:='[]';idx integer:=0;qb numeric;q numeric;v bigint;total numeric:=0;sq numeric;sv numeric;
BEGIN
 IF EXISTS(SELECT FROM jsonb_array_elements(p_item)AS entry(value) WHERE entry.value?'mode_pajak')THEN
  RETURN lajur._snapshot_pembelian60(p_id,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,p_item,p_abaikan,p_sebelum);END IF;
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 PERFORM lajur._batas_biaya29(t,p_hari,NULL,'pembelian',p_sebelum);
 canon:=lajur.normalisasi_pembelian_barang(p_item);
 IF p_id IS NULL OR p_gudang IS NULL OR p_pemasok IS NULL OR p_hari IS NULL OR NOT isfinite(p_hari) OR p_hari<'0001-01-01'::date OR p_hari>'9999-12-31'::date
 OR p_faktur IS NULL OR NOT isfinite(p_faktur) OR p_faktur<'0001-01-01'::date OR p_faktur>p_hari
 OR(p_jatuh IS NOT NULL AND(NOT isfinite(p_jatuh) OR p_jatuh<p_faktur OR p_jatuh>'9999-12-31'::date))
 OR p_no IS NULL OR length(p_no)>120 OR length(btrim(p_no))=0 OR p_no~'[[:cntrl:]]' OR p_no~U&'[\007F-\009F]'
 OR p_ap IS NULL OR p_ref IS NULL OR length(p_ref)>240 OR p_ref<>btrim(p_ref) OR p_ref~'[[:cntrl:]]' OR p_ref~U&'[\007F-\009F]' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tanggal transaksi/faktur/jatuh tempo, nomor faktur pemasok, akun dan referensi pembelian';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka) ORDER BY id) INTO periode
 FROM lajur.periode WHERE perusahaan_id=t AND p_hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periode,'[]'))<>1 OR(periode->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal transaksi harus dalam tepat satu periode terbuka';END IF;
 SELECT * INTO g FROM lajur.gudang WHERE(perusahaan_id,id)=(t,p_gudang);
 SELECT * INTO c FROM lajur.kontak WHERE(perusahaan_id,id)=(t,p_pemasok);
 SELECT * INTO r FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,p_ap) AND aktif AND kategori='liabilitas' AND saldo_normal='kredit'
 AND NOT EXISTS(SELECT FROM lajur.rekening ch WHERE ch.perusahaan_id=t AND ch.induk_kode=p_ap AND ch.aktif);
 IF g.id IS NULL OR c.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF NOT g.aktif OR NOT c.aktif OR NOT('pemasok'=ANY(c.tipe)) OR r.kode IS NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih gudang/pemasok aktif dan akun utang kredit yang dapat diposting';END IF;
 IF EXISTS(SELECT FROM lajur.pembelian_barang_stok h WHERE h.perusahaan_id=t AND h.pemasok_id=p_pemasok AND lower(btrim(h.nomor_faktur))=lower(btrim(p_no))
 AND h.jenis='masuk' AND h.id IS DISTINCT FROM p_abaikan AND(p_sebelum IS NULL OR h.ordinal<p_sebelum)
 AND NOT EXISTS(SELECT FROM lajur.pembelian_barang_stok z WHERE(z.perusahaan_id,z.asal_id)=(h.perusahaan_id,h.id) AND(p_sebelum IS NULL OR z.ordinal<p_sebelum))) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Nomor faktur pemasok sudah dipakai dokumen aktif (tidak membedakan huruf besar/kecil)';END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(canon) LOOP
  idx:=idx+1;q:=(item->>'jumlah')::numeric;v:=(item->>'nilai')::bigint;
  meta:=lajur.snapshot_barang_stok26(t,(item->>'produk')::uuid,item->>'satuan');
  qb:=lajur.konversi_jumlah_stok26(q,(meta->>'rasio_satuan')::numeric,(meta->>'rasio_dasar')::numeric);
  bs:=lajur._saldo_transfer25(t,p_gudang,(item->>'produk')::uuid,p_abaikan,p_sebelum);
  sq:=(bs->>'jumlah')::numeric;sv:=(bs->>'nilai')::numeric;
  IF sq IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR sv IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
  OR sq<0 OR sv<0 OR(sq=0 AND sv<>0) OR scale(sq)>6 OR sv<>trunc(sv) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Saldo stok tidak sesuai jejak; periksa Kartu Stok';END IF;
  IF(bs->>'terakhir')::date>p_hari THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada aktivitas stok setelah tanggal transaksi; penerimaan tidak menghitung ulang biaya historis';END IF;
  total:=total+v;
  items:=items||jsonb_build_array(meta||jsonb_build_object('urutan',idx,'jumlah',trim_scale(q)::text,'jumlah_dasar',qb::text,'nilai',v,
   'saldo',bs,'sesudah_jumlah',(sq+qb)::text,'sesudah_nilai',(sv+v)::text));
 END LOOP;
 IF total<1 OR total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total dokumen melebihi batas jurnal';END IF;
 RETURN jsonb_build_object('id',p_id,'perusahaan',t,'pengguna',a,'tanggal',p_hari,'tanggal_faktur',p_faktur,'jatuh_tempo',p_jatuh,
  'nomor_faktur',p_no,'referensi',p_ref,'periode',periode,'tanpa_ppn',true,
  'gudang',jsonb_build_object('id',g.id,'revisi',g.revisi,'kode',g.kode,'nama',g.nama,'lokasi_fisik',g.lokasi_fisik),
  'pemasok',jsonb_build_object('id',c.id,'revisi',c.revisi,'nama',c.nama),
  'akun_utang',jsonb_build_object('kode',r.kode,'nama',r.nama),'input',canon,'item',items,'total',total::bigint);
END $body60$;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-ARRAY['prosrc','prosqlbody']::text[] INTO STRICT src,decl,attrs FROM pg_proc p WHERE oid=to_regprocedure('lajur._snapshot_pembelian26(uuid,uuid,uuid,date,date,date,text,text,text,jsonb,uuid,bigint)');
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'83a172bb949a34d47b50dc6ff502fbb82613a9622f4ce5522820eaa038723d38'THEN RAISE EXCEPTION 'Predecessor body differs: _snapshot_pembelian26';END IF;
 IF strpos(decl,src)=0 THEN RAISE EXCEPTION 'Predecessor definition differs: _snapshot_pembelian26';END IF;
 EXECUTE replace(decl,src,replacement);
 SELECT to_jsonb(p)-ARRAY['prosrc','prosqlbody']::text[] INTO STRICT nowattrs FROM pg_proc p WHERE oid=to_regprocedure('lajur._snapshot_pembelian26(uuid,uuid,uuid,date,date,date,text,text,text,jsonb,uuid,bigint)');
 IF attrs IS DISTINCT FROM nowattrs THEN RAISE EXCEPTION 'Attributes or ACL changed: _snapshot_pembelian26';END IF;
END $patch60__snapshot_pembelian26$;

-- Preserve OID, attributes and ACL; reject unknown predecessor bodies.
DO $patch60__payload_pembelian26$
DECLARE src text;decl text;attrs jsonb;nowattrs jsonb;replacement text:=$body60$
 SELECT jsonb_build_object('id',p_id,'fingerprint',p_fp,'gudang',p_gudang,'pemasok',p_pemasok,'tanggal',p_hari,
 'tanggal_faktur',p_faktur,'jatuh_tempo',p_jatuh,'nomor_faktur',p_no,'akun_utang',p_ap,'referensi',p_ref,'item',p_item,'tanpa_ppn',NOT EXISTS(SELECT FROM jsonb_array_elements(p_item)v WHERE v?'mode_pajak'))
$body60$;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-ARRAY['prosrc','prosqlbody']::text[] INTO STRICT src,decl,attrs FROM pg_proc p WHERE oid=to_regprocedure('lajur._payload_pembelian26(uuid,text,uuid,uuid,date,date,date,text,text,text,jsonb)');
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'739749a72477370e3f9a2d826bf8101680ad3a945e2b34ca2e5171e7553a5e82'THEN RAISE EXCEPTION 'Predecessor body differs: _payload_pembelian26';END IF;
 IF strpos(decl,src)=0 THEN RAISE EXCEPTION 'Predecessor definition differs: _payload_pembelian26';END IF;
 EXECUTE replace(decl,src,replacement);
 SELECT to_jsonb(p)-ARRAY['prosrc','prosqlbody']::text[] INTO STRICT nowattrs FROM pg_proc p WHERE oid=to_regprocedure('lajur._payload_pembelian26(uuid,text,uuid,uuid,date,date,date,text,text,text,jsonb)');
 IF attrs IS DISTINCT FROM nowattrs THEN RAISE EXCEPTION 'Attributes or ACL changed: _payload_pembelian26';END IF;
END $patch60__payload_pembelian26$;

-- Preserve OID, attributes and ACL; reject unknown predecessor bodies.
DO $patch60__catat_pembelian26$
DECLARE src text;decl text;attrs jsonb;nowattrs jsonb;replacement text:=$body60$
DECLARE t uuid;a uuid;s lajur.pembelian_barang_stok%ROWTYPE;snap jsonb;n bigint;number text;year_seq smallint;no_seq bigint;lines jsonb;line_item jsonb;fp text;canon jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 canon:=lajur.normalisasi_pembelian_barang(p_item);
 IF p_source IS NOT NULL THEN
  SELECT * INTO STRICT s FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,p_source);
  IF s.versi>=1000000 OR(s.gudang_id,s.pemasok_id,s.tanggal,s.tanggal_faktur,s.jatuh_tempo,s.nomor_faktur,s.akun_utang)
  IS DISTINCT FROM(p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas dan tanggal sumber pembelian tetap pada koreksi';END IF;
 END IF;
 snap:=lajur._snapshot_pembelian26(p_id,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,canon,p_id,NULL);
 lines:=lajur._baris_pembelian60(snap,p_ap);
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(p_id,t,a,'Pembelian barang · Faktur pemasok '||p_no,lines);
 PERFORM lajur.posting_draf(p_id,1,p_hari,p_key);
 -- Counters are acquired after all requests/documents/masters/pairs and journal posting.
 INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1) ON CONFLICT(perusahaan_id) DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO n;
 IF snap IS DISTINCT FROM lajur._snapshot_pembelian26(p_id,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,canon,p_id,n) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo atau urutan berubah sebelum pembelian dicatat';END IF;
 IF p_source IS NULL THEN
  year_seq:=extract(year FROM p_hari)::smallint;
  INSERT INTO lajur.nomor_pembelian_barang AS c VALUES(t,year_seq,1) ON CONFLICT(perusahaan_id,tahun) DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO no_seq;
  number:='PB-'||lpad(year_seq::text,4,'0')||'-'||no_seq::text;
 ELSE number:=s.nomor;
 END IF;
 fp:=encode(sha256(convert_to(snap::text,'UTF8')),'hex');
 INSERT INTO lajur.pembelian_barang_stok(perusahaan_id,id,akar_id,asal_id,jenis,versi,nomor,ordinal,gudang_id,pemasok_id,tanggal,tanggal_faktur,jatuh_tempo,nomor_faktur,akun_utang,referensi,total,jurnal_id,permintaan_id,pengguna_id,payload,snapshot)
 VALUES(t,p_id,coalesce(s.akar_id,p_id),NULL,'masuk',coalesce(s.versi,0)+1,number,n,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,(snap->>'total')::bigint,p_id,p_key,a,
 lajur._payload_pembelian26(p_id,fp,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,canon),snap);
 FOR line_item IN SELECT value FROM jsonb_array_elements(snap->'item') LOOP
  INSERT INTO lajur.item_pembelian_barang_stok VALUES(t,p_id,(line_item->>'urutan')::smallint,(line_item->>'produk')::uuid,line_item->>'satuan',
   (line_item->>'jumlah')::numeric,(line_item->>'rasio_satuan')::numeric,(line_item->>'rasio_dasar')::numeric,(line_item->>'jumlah_dasar')::numeric,
   (line_item->>'nilai')::bigint,line_item->>'akun_persediaan',line_item->>'akun_hpp',line_item);
 END LOOP;
 RETURN p_id;
END $body60$;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-ARRAY['prosrc','prosqlbody']::text[] INTO STRICT src,decl,attrs FROM pg_proc p WHERE oid=to_regprocedure('lajur._catat_pembelian26(uuid,uuid,uuid,uuid,uuid,date,date,date,text,text,text,jsonb)');
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'4d525cc9fe7f875b54fd13cbf7141a3e0f7a4c0aeb8bd4a8c1031d0d6f488780'THEN RAISE EXCEPTION 'Predecessor body differs: _catat_pembelian26';END IF;
 IF strpos(decl,src)=0 THEN RAISE EXCEPTION 'Predecessor definition differs: _catat_pembelian26';END IF;
 EXECUTE replace(decl,src,replacement);
 SELECT to_jsonb(p)-ARRAY['prosrc','prosqlbody']::text[] INTO STRICT nowattrs FROM pg_proc p WHERE oid=to_regprocedure('lajur._catat_pembelian26(uuid,uuid,uuid,uuid,uuid,date,date,date,text,text,text,jsonb)');
 IF attrs IS DISTINCT FROM nowattrs THEN RAISE EXCEPTION 'Attributes or ACL changed: _catat_pembelian26';END IF;
END $patch60__catat_pembelian26$;

-- Preserve OID, attributes and ACL; reject unknown predecessor bodies.
DO $patch60_simpan_pembelian_barang$
DECLARE src text;decl text;attrs jsonb;nowattrs jsonb;replacement text:=$body60$
DECLARE t uuid;a uuid;canon jsonb;payload jsonb;receipt lajur.pembelian_barang_stok%ROWTYPE;snap jsonb;products uuid[];
BEGIN
 IF p_id IS NULL OR p_key IS NULL OR p_id=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan atau dampak belum lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 canon:=lajur.normalisasi_pembelian_barang(p_item);
 payload:=lajur._payload_pembelian26(p_id,p_fp,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,canon);
 SELECT * INTO receipt FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,payload) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 PERFORM lajur.kunci_request_stok26(t,ARRAY[p_key]);
 SELECT * INTO receipt FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,payload) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 PERFORM lajur.validasi_request_stok26(t,ARRAY[p_key]);
 SELECT array_agg((v->>'produk')::uuid ORDER BY(v->>'produk')::uuid) INTO products FROM jsonb_array_elements(canon)v;
 PERFORM lajur._kunci_pembelian26(t,ARRAY[p_id],ARRAY[]::uuid[],p_gudang,p_pemasok,p_no,products);
 PERFORM lajur._kunci_pajak_pembelian60(t,canon);
 snap:=lajur._snapshot_pembelian26(p_id,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,canon,p_id,NULL);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Master, saldo atau dampak berubah. Isian tetap; hitung dampak terbaru sebelum Simpan';END IF;
 RETURN lajur._catat_pembelian26(p_id,NULL,p_key,p_gudang,p_pemasok,p_hari,p_faktur,p_jatuh,p_no,p_ap,p_ref,canon);
END $body60$;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-ARRAY['prosrc','prosqlbody']::text[] INTO STRICT src,decl,attrs FROM pg_proc p WHERE oid=to_regprocedure('lajur.simpan_pembelian_barang(uuid,uuid,text,uuid,uuid,date,date,date,text,text,text,jsonb)');
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'76ceee2bd18f258f5bfa2ef4177d18b7c9788e519b84e2b980f5839d73ac5a3b'THEN RAISE EXCEPTION 'Predecessor body differs: simpan_pembelian_barang';END IF;
 IF strpos(decl,src)=0 THEN RAISE EXCEPTION 'Predecessor definition differs: simpan_pembelian_barang';END IF;
 EXECUTE replace(decl,src,replacement);
 SELECT to_jsonb(p)-ARRAY['prosrc','prosqlbody']::text[] INTO STRICT nowattrs FROM pg_proc p WHERE oid=to_regprocedure('lajur.simpan_pembelian_barang(uuid,uuid,text,uuid,uuid,date,date,date,text,text,text,jsonb)');
 IF attrs IS DISTINCT FROM nowattrs THEN RAISE EXCEPTION 'Attributes or ACL changed: simpan_pembelian_barang';END IF;
END $patch60_simpan_pembelian_barang$;

-- Preserve OID, attributes and ACL; reject unknown predecessor bodies.
DO $patch60_simpan_koreksi_pembelian_barang$
DECLARE src text;decl text;attrs jsonb;nowattrs jsonb;replacement text:=$body60$
DECLARE t uuid;a uuid;ids uuid[];keys uuid[];canon jsonb;payload jsonb;receipt lajur.koreksi_pembelian_barang_stok%ROWTYPE;
 s lajur.pembelian_barang_stok%ROWTYPE;snap jsonb;products uuid[];
BEGIN
 IF p_id IS NULL OR p_asal IS NULL OR p_key IS NULL OR p_id=p_asal OR p_id=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan atau dampak belum lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 canon:=lajur.normalisasi_pembelian_barang(p_item);ids:=lajur._ids_pembelian26(p_id,p_key);keys:=ARRAY[p_key,ids[3],ids[4]];
 IF(SELECT count(DISTINCT x) FROM unnest(keys)x)<>3 OR(SELECT count(DISTINCT x) FROM unnest(ARRAY[p_id,p_asal,ids[1],ids[2]])x)<>4 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas koreksi harus terpisah';END IF;
 payload:=jsonb_build_object('id',p_id,'asal',p_asal,'fingerprint',p_fp,'referensi',p_ref,'item',canon);
 SELECT * INTO receipt FROM lajur.koreksi_pembelian_barang_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,payload) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN receipt.pengganti_id;
 END IF;
 PERFORM lajur.kunci_request_stok26(t,keys);
 SELECT * INTO receipt FROM lajur.koreksi_pembelian_barang_stok WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,payload) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN receipt.pengganti_id;
 END IF;
 PERFORM lajur.validasi_request_stok26(t,keys);
 SELECT * INTO s FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,p_asal);
 IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 SELECT array_agg(id ORDER BY id) INTO products FROM(
  SELECT produk_id id FROM lajur.item_pembelian_barang_stok WHERE(perusahaan_id,dokumen_id)=(t,p_asal)
  UNION SELECT(v->>'produk')::uuid FROM jsonb_array_elements(canon)v)x;
 PERFORM lajur._kunci_pembelian26(t,ARRAY[p_id,ids[1],ids[2]],ARRAY[p_asal],s.gudang_id,s.pemasok_id,s.nomor_faktur,products);
 PERFORM lajur._kunci_pajak_pembelian60(t,canon);
 snap:=lajur._snapshot_koreksi_pembelian26(p_id,p_asal,p_ref,canon,NULL);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo, master atau dampak berubah. Periksa dampak terbaru; isian tetap';END IF;
 PERFORM lajur._catat_balik_pembelian26(ids[1],s.id,ids[3],p_ref);
 PERFORM lajur._catat_pembelian26(ids[2],s.id,ids[4],s.gudang_id,s.pemasok_id,s.tanggal,s.tanggal_faktur,s.jatuh_tempo,s.nomor_faktur,s.akun_utang,p_ref,canon);
 INSERT INTO lajur.koreksi_pembelian_barang_stok VALUES(t,p_id,s.id,ids[1],ids[2],p_key,a,payload,snap,CURRENT_TIMESTAMP);
 RETURN ids[2];
END $body60$;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-ARRAY['prosrc','prosqlbody']::text[] INTO STRICT src,decl,attrs FROM pg_proc p WHERE oid=to_regprocedure('lajur.simpan_koreksi_pembelian_barang(uuid,uuid,uuid,text,text,jsonb)');
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'f4d43c7abc9d63718ee51e030c73d10ac39e9011a253ede3819d7366f5f7d925'THEN RAISE EXCEPTION 'Predecessor body differs: simpan_koreksi_pembelian_barang';END IF;
 IF strpos(decl,src)=0 THEN RAISE EXCEPTION 'Predecessor definition differs: simpan_koreksi_pembelian_barang';END IF;
 EXECUTE replace(decl,src,replacement);
 SELECT to_jsonb(p)-ARRAY['prosrc','prosqlbody']::text[] INTO STRICT nowattrs FROM pg_proc p WHERE oid=to_regprocedure('lajur.simpan_koreksi_pembelian_barang(uuid,uuid,uuid,text,text,jsonb)');
 IF attrs IS DISTINCT FROM nowattrs THEN RAISE EXCEPTION 'Attributes or ACL changed: simpan_koreksi_pembelian_barang';END IF;
END $patch60_simpan_koreksi_pembelian_barang$;

-- Preserve OID, attributes and ACL; reject unknown predecessor bodies.
DO $patch60_jaga_pembelian_barang26$
DECLARE src text;decl text;attrs jsonb;nowattrs jsonb;replacement text:=$body60$
DECLARE t uuid;a uuid;doc uuid;h lajur.pembelian_barang_stok%ROWTYPE;s lajur.pembelian_barang_stok%ROWTYPE;
 audit lajur.koreksi_pembelian_barang_stok%ROWTYPE;expected jsonb;actual jsonb;lines jsonb;fp text;cnt integer;seq bigint;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF TG_TABLE_NAME='item_pembelian_barang_stok' THEN doc:=NEW.dokumen_id;ELSE doc:=NEW.id;END IF;
 SELECT * INTO STRICT h FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(NEW.perusahaan_id,doc);
 PERFORM lajur.cek_identitas_stok26(t,ARRAY[h.id],false);PERFORM lajur.jaga_urutan_fisik26(t,h.ordinal);
 IF h.jenis='masuk' THEN
  expected:=lajur._snapshot_pembelian26(h.id,h.gudang_id,h.pemasok_id,h.tanggal,h.tanggal_faktur,h.jatuh_tempo,h.nomor_faktur,h.akun_utang,h.referensi,h.snapshot->'input',h.id,h.ordinal);
  fp:=encode(sha256(convert_to(expected::text,'UTF8')),'hex');
  IF h.payload IS DISTINCT FROM lajur._payload_pembelian26(h.id,fp,h.gudang_id,h.pemasok_id,h.tanggal,h.tanggal_faktur,h.jatuh_tempo,h.nomor_faktur,h.akun_utang,h.referensi,h.snapshot->'input') THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Payload pembelian tidak sesuai bukti';END IF;
  IF h.versi=1 THEN
   IF h.akar_id<>h.id OR h.nomor!~('^PB-'||lpad(extract(year FROM h.tanggal)::integer::text,4,'0')||'-[1-9][0-9]*$') THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nomor akar pembelian tidak sesuai';END IF;
  ELSE
   SELECT * INTO STRICT audit FROM lajur.koreksi_pembelian_barang_stok WHERE(perusahaan_id,pengganti_id)=(t,h.id);
   SELECT * INTO STRICT s FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,audit.asal_id);
   IF(h.akar_id,h.versi,h.nomor,h.gudang_id,h.pemasok_id,h.tanggal,h.tanggal_faktur,h.jatuh_tempo,h.nomor_faktur,h.akun_utang)
   IS DISTINCT FROM(s.akar_id,s.versi+1,s.nomor,s.gudang_id,s.pemasok_id,s.tanggal,s.tanggal_faktur,s.jatuh_tempo,s.nomor_faktur,s.akun_utang) THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas pengganti pembelian berubah';END IF;
  END IF;
 ELSE
  SELECT * INTO STRICT s FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,h.asal_id);
  expected:=lajur._snapshot_balik_pembelian26(h.id,s.id,h.referensi,h.ordinal);
  fp:=encode(sha256(convert_to(expected::text,'UTF8')),'hex');
  IF h.payload IS DISTINCT FROM jsonb_build_object('id',h.id,'asal',s.id,'referensi',h.referensi,'fingerprint',fp)
  OR(h.akar_id,h.versi,h.nomor,h.gudang_id,h.pemasok_id,h.tanggal,h.tanggal_faktur,h.jatuh_tempo,h.nomor_faktur,h.akun_utang,h.total)
  IS DISTINCT FROM(s.akar_id,s.versi,s.nomor,s.gudang_id,s.pemasok_id,s.tanggal,s.tanggal_faktur,s.jatuh_tempo,s.nomor_faktur,s.akun_utang,s.total) THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik harus mempertahankan identitas dan nilai pembelian asal';END IF;
 END IF;
 SELECT count(*),jsonb_agg(i.snapshot ORDER BY i.urutan) INTO cnt,actual FROM lajur.item_pembelian_barang_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(t,h.id);
 IF h.perusahaan_id<>t OR h.pengguna_id<>a OR h.waktu<>CURRENT_TIMESTAMP OR h.snapshot IS DISTINCT FROM expected
 OR cnt NOT BETWEEN 1 AND 20 OR actual IS DISTINCT FROM expected->'item'
 OR(SELECT array_agg(urutan::integer ORDER BY urutan) FROM lajur.item_pembelian_barang_stok WHERE(perusahaan_id,dokumen_id)=(t,h.id)) IS DISTINCT FROM ARRAY(SELECT generate_series(1,cnt))
 OR(SELECT sum(coalesce((snapshot->>'bruto')::numeric,nilai::numeric)) FROM lajur.item_pembelian_barang_stok WHERE(perusahaan_id,dokumen_id)=(t,h.id)) IS DISTINCT FROM h.total::numeric
 OR EXISTS(SELECT FROM lajur.item_pembelian_barang_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(t,h.id) AND
 ROW(i.produk_id,i.satuan_input,i.jumlah_input,i.rasio_satuan,i.rasio_dasar,i.jumlah_dasar,i.nilai,i.akun_persediaan,i.akun_hpp,i.urutan) IS DISTINCT FROM
 ROW((i.snapshot->>'produk')::uuid,i.snapshot->>'satuan',(i.snapshot->>'jumlah')::numeric,(i.snapshot->>'rasio_satuan')::numeric,
 (i.snapshot->>'rasio_dasar')::numeric,(i.snapshot->>'jumlah_dasar')::numeric,(i.snapshot->>'nilai')::bigint,i.snapshot->>'akun_persediaan',i.snapshot->>'akun_hpp',(i.snapshot->>'urutan')::smallint))
 OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id,tanggal,diposting_oleh,permintaan_id)=(t,h.jurnal_id,h.tanggal,a,h.permintaan_id)) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Header, item, jurnal atau bukti pembelian tidak lengkap';END IF;
 IF h.jenis='masuk' THEN
  SELECT jsonb_agg(jsonb_build_array(v->>'akun',(v->>'debit')::numeric,(v->>'kredit')::numeric)ORDER BY ord)INTO lines FROM jsonb_array_elements(lajur._baris_pembelian60(h.snapshot,h.akun_utang))WITH ORDINALITY z(v,ord);
 ELSE
  SELECT jsonb_agg(jsonb_build_array(akun,kredit,debit) ORDER BY urutan) INTO lines FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,s.jurnal_id);
 END IF;
 SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit) ORDER BY urutan) INTO actual FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,h.jurnal_id);
 IF actual IS DISTINCT FROM lines THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal pembelian tidak cocok dengan nilai persediaan/utang';END IF;
 SELECT terakhir INTO seq FROM lajur.nomor_pembelian_barang WHERE perusahaan_id=t AND tahun=extract(year FROM h.tanggal)::smallint;
 IF seq IS DISTINCT FROM(SELECT max(split_part(nomor,'-',3)::bigint) FROM lajur.pembelian_barang_stok WHERE perusahaan_id=t AND jenis='masuk' AND versi=1 AND extract(year FROM tanggal)=extract(year FROM h.tanggal)) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Counter nomor pembelian tidak sesuai';END IF;
 RETURN NULL;
END $body60$;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-ARRAY['prosrc','prosqlbody']::text[] INTO STRICT src,decl,attrs FROM pg_proc p WHERE oid=to_regprocedure('lajur.jaga_pembelian_barang26()');
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'87324803b27b806259013128443d6d2eb0de501827b8d7c568fe5aee839b0808'THEN RAISE EXCEPTION 'Predecessor body differs: jaga_pembelian_barang26';END IF;
 IF strpos(decl,src)=0 THEN RAISE EXCEPTION 'Predecessor definition differs: jaga_pembelian_barang26';END IF;
 EXECUTE replace(decl,src,replacement);
 SELECT to_jsonb(p)-ARRAY['prosrc','prosqlbody']::text[] INTO STRICT nowattrs FROM pg_proc p WHERE oid=to_regprocedure('lajur.jaga_pembelian_barang26()');
 IF attrs IS DISTINCT FROM nowattrs THEN RAISE EXCEPTION 'Attributes or ACL changed: jaga_pembelian_barang26';END IF;
END $patch60_jaga_pembelian_barang26$;
