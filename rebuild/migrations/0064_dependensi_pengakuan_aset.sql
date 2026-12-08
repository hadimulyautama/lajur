-- Guard-only successor64. No history, schedule, amount, ACL of existing functions or policy rewrite.
-- Apply only through the reviewed maintenance/backup operator.
SET LOCAL ROLE postgres;
DO $preflight64$
BEGIN
 IF lajur.registri_otomasi_aset63()IS DISTINCT FROM 'ff89734cd36af0c3c6198e923aa8d46c9412b6ad3348bcb4779fd65a0210aee6'
 OR to_regprocedure('lajur.registri_dependensi_aset64()')IS NOT NULL
 OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi LIKE '0064%')
 OR (SELECT encode(sha256(convert_to(p.prosrc,'UTF8')),'hex') FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.snapshot_nonstok_kandidat(uuid,uuid,text,jsonb,uuid)'))IS DISTINCT FROM '3ef168c0be21d16e1d4f7ce963d5e90b82a3c839e09872a2d98c7bc372d89305'
 OR (SELECT encode(sha256(convert_to(p.prosrc,'UTF8')),'hex') FROM pg_proc p WHERE p.oid=to_regprocedure('lajur._kontrak_aset62()'))IS DISTINCT FROM '9642b39ba62981d04ebd8aa2656b81c0a1982a4ff25a567d605ce2c0d516093f'
 THEN RAISE EXCEPTION 'Exact63 source and absent64 required; reconcile without retry';END IF;
END $preflight64$;
SET LOCAL ROLE lajur_pilot_owner;
CREATE OR REPLACE FUNCTION lajur.snapshot_nonstok_kandidat(p_id uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h lajur.perolehan_nonstok_kandidat%ROWTYPE;asset lajur.aset_register%ROWTYPE;
 profile lajur.profil_nonstok_kandidat%ROWTYPE;src lajur.event_nonstok_kandidat%ROWTYPE;dp_src lajur.event_nonstok_kandidat%ROWTYPE;used_dp numeric;
 balance jsonb;periods jsonb;history jsonb;hari date;nominal bigint;cash text;business text;debit text;credit text;allowed text[];k text;invoice_day date;proof jsonb;control_day date;blocked boolean;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 SELECT * INTO h FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id);
 IF h.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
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
 IF p_aksi='dp' THEN debit:=profile.akun_dp;cash:=p_data->>'akun_kas';credit:=cash;
 ELSIF p_aksi='akui' THEN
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
  IF p_aksi='alokasi'THEN
   IF nominal>(balance->>'dp')::bigint THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP tidak cukup atau telah dialokasikan';END IF;
   SELECT * INTO dp_src FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id,perolehan_id,jenis)=(t,(p_data->>'dp_sumber')::uuid,p_id,'dp');
   IF dp_src.id IS NULL OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,asal_id)=(t,dp_src.id))OR hari<dp_src.tanggal THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber DP aktif/tanggal tidak sesuai';END IF;
   SELECT coalesce(sum(e.jumlah),0)INTO used_dp FROM lajur.event_nonstok_kandidat e WHERE(e.perusahaan_id,e.dp_id,e.jenis)=(t,dp_src.id,'alokasi')AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat z WHERE(z.perusahaan_id,z.asal_id)=(t,e.id));
   IF nominal>dp_src.jumlah-used_dp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber DP sudah terpakai';END IF;
   credit:=profile.akun_dp;
  ELSE cash:=p_data->>'akun_kas';credit:=cash;END IF;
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

CREATE OR REPLACE FUNCTION lajur._kontrak_aset62()RETURNS void LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
BEGIN
 IF lajur.registri_dependensi_aset64()IS NULL OR to_regclass('lajur.antrean_nomor_jurnal37')IS NULL THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kontrak dependensi aset dan penomoran kanonis belum siap';END IF;
END $$;

CREATE FUNCTION lajur.registri_dependensi_aset64()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0064_dependensi_pengakuan_aset'
 AND(SELECT count(*)FROM lajur.migrasi_modul)=61
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES ('0004_kontak','615b95504c9a629af69b2881ea84756686838a58037bc33745c37c6dd7d872d4'),('0005_produk','b8b2dec1afcf7e064dfd929aef3dbde0956c1a4c641ddb2826ba1e7d61092448'),('0006_pajak','42f9ad176542865b3cd1f3afc2adb9a8c8e79ced7d6bb1a268528aba5395a4b4'),('0007_biaya_terutang','501d9168382eddd31ba1c37ab73b3417c733252d7f6a848095baa4d4686452ed'),('0008_draf_dokumen_biaya','9c28d05181536fd05f88702153e6397705211367a144bf30d3494ff79dc6fd65'),('0009_posting_dokumen_biaya','5a477fbc72bbac3e5a1822e49720b926c6c60fdb410828445bdd96601fa983fb'),('0010_pelunasan_item_biaya','e2b901d31bd51f8d98855b1fb71ec2f353301c4f580d13e77eeace95c98228b5'),('0011_koreksi_pembayaran_item','74367f96d224104867abbfdd36f1036424db0be14492a179e569a923b9865aaa'),('0012_faktur_jasa','b240860c1ce5016142cff62d05fd7cad15468d26a41f293b4c03cbe4774e5f59'),('0013_ppn_faktur_jasa','e6518ce7d97cddfe91987eee3cd6604db3309cd7589704034350e4d54702c74f'),('0014_koreksi_dokumen_biaya','14626396dc5c847e8a52e8c5e0ef9eeb804220ca629802ef83446ed41070e797'),('0015_koreksi_biaya_campuran','83e39e9c7c9dca37942429215740dcde98d9c04d38a05f46a5ba54fae741885e'),('0016_koreksi_biaya_parsial','627f9d3f1f08b1166cc142de689b832a63acbe4fd757208585af0bff475791c8'),('0017_koreksi_biaya_langsung','b698ff14e7d3aed183894637ee6e40d3b5d69efd3c53c3c1ef358711189da319'),('0018_hapus_biaya','0ea44d0a67ac99ac16095aad9a13e7ce0749dc2564ab9042b33e77fa3ce3e69f'),('0019_koreksi_penerimaan_jasa','eb04f2c85a21970f38e31c1c88feda3efd14082e8ffbf5c72c293708b31f6b40'),('0020_koreksi_faktur_jasa','5b05ba89c8d4e07073c625ee2dab0989748e42087e647399fe3a7d5af4b9f4cb'),('0021_hapus_faktur_jasa','f6e968123c09e6b4fc119a5041c0c1e746c90f64c50d8ef929c9ae4885f22229'),('0022_gudang_profil_persediaan','6c178d6499bc50892b8af60d29aefa910b419109206fcf024f1aab86734686e1'),('0023_saldo_awal_stok','5354fc67feb81ef76d58fb59a7581944d15cf307e21c39bb6ddbefb3fa6e31e6'),('0024_transfer_stok','ac77a90563e7596f267d6edefb185a24b9fa5a737b0da2499f8d4da4885a9ad7'),('0025_transfer_sebagian','c8277d922fb9a6e5bb27253e8c5282fbae516ffd16333aeb7194129b78e6b5fd'),('0026_pembelian_barang','9514af351354e8976effd9a8e2acc8960605ed81f4f8c07a62b6fd39f7bd6ed9'),('0027_pembayaran_pembelian','7532e091a8d9d538182e9a7dec02134aa461b39b62885a465d10bc8403cc2988'),('0028_produk_manufaktur','d0a480e95c81e7d1ee626c985dcfdff5f231b4f0344ff891b0e105a9ae978b29'),('0029_konversi_produk','7c6315cc52932230a8108d9493815c2814be37104cb7bae31bf84fb3474f0abb'),('0030_konversi_hasil_samping','d4af212b038bcd945fb0d585c8bf6b6e6631ecd88be0b24670df3cf66dd24751'),('0031_faktur_barang','ea565b209c12e652eb56c111bd6dd596c24d10acc1d26580d71f2ef1e01fdb08'),('0032_indeks_buku_besar','5ac80c472aa45c2f45f82c892e464bf174401a1893efac629216f56a030be9da'),('0033_koreksi_konversi','622d659b732a6e038ef306c7f593a989034defc5153a5d029bdb6cb1df13484e'),('0034_formula_opsional','6b145f166530ec1fb8b9877d5ef2d17afd7fc38edbe4f5974e5f4f635f5c9f76'),('0035_jurnal_manual','710f251e1fccace5c86eb57ec94f16fb2d32ba7ec8f5b241e0a48daf668b386c'),('0036_jurnal_berulang','c61e2f590da8e3887770a3d71cccf36ca855a89356840f41be21c87b3e5a2bc1'),('0037_nomor_jurnal','dda5ef5faee46859273f2087de08f9586a282149c09be9ed59f55f38b6d3e648'),('0038_biaya_dimuka','8aaa0e5b6f2724f175bb134cc37732f7cbbdd8a79fb9373fdbb6d927991a3593'),('0039_koreksi_biaya_dimuka','92ff72d000f73de60dfa0a592943c6daf217222ad62727b1c06552b4e643965f'),('0040_penanggung_biaya_dimuka','937934d4a6e8df49960cd79b5346e1d3c94d46d5df54ce8e616a52cd65ba7406'),('0041_otomasi_perusahaan','640a701b541a590b2a621027879dec1648b6515c28e4cdaffad56ef233ee7a91'),('0042_berulang_perusahaan','fbfb04cdfc055da3702ecb5172d1fd16a0ce7f18dceeaa5513ccd251924e5b08'),('0043_penawaran','f811ca26743cc793922675a5f8c9dd0ca3ddaa4f1a1d6c6c28a8fb88a08157a0'),('0044_pemesanan','985bd23bed1010a6c264f6312ee111d464a4c982dd0b0d9ae96db9226e1fd70f'),('0045_dp_pemesanan','ea7d72053c3628f9bbac3efa5f6005543747c7c2aab3cc6b65a0422213e8a7da'),('0046_pengiriman','153dd4c07dbb75e576adab07df1e797c527170b8e41cafea9bfdd30162ed74d7'),('0047_penjualan_fondasi','7d03dc005715b0ced60d312ae65c332262db173ff907d864667e85b5c25a0b64'),('0048_tagihan_barang','f1b05082c32dfa52b72a48a5b9529ec2839b1e5ba97e1c9e80a9049217198e48'),('0049_penyelesaian_penjualan','c9dc7eca03a8b6fdb09ab58d75c2e6e260280647d68dcf42eda2b3f466f5754a'),('0050_koreksi_retur_penjualan','679275e2861510fccb99455195c13803a5c8d96a195bc15f86d09b91a9e363e5'),('0051_penjualan_kontrak','f223ff17963a3d807e3cd4bb785de04f0ebf3e8985e34c493409b50ab544be9c'),('0052_penjualan_proof','ba0bc8630d5341a211b01de26253c4831b7e4697c1e45ce9dfdee26ef2da287e'),('0053_penjualan_baca','6e2485334adde95908174dcd0f5f1fceffd1dca4f19137ee87b6837f55b43a8b'),('0054_pengiriman_pajak','f7e9cb975e350b398794038f8c859d3f06a069184b4039b153ab8d9b346394e7'),('0055_penjualan_keuangan_proof','71dd82b70f8537f3abcf7811d00e5605f26ddbdd726a13e0b17aa957484fe8d6'),('0056_penjualan_entrypoint','2c9fcf03e6772fd5eacbc789a7a12889af7931f3e245d84ad0b3435f10edc179'),('0057_biaya_lunas','99262d201def69e4ea532a8e239f344685720f5736520cc9ebe8b5dd31856916'),('0058_biaya_berulang','f278695defeda4bc1709715d104321b901d3baad37381e7090dd340f0ca927fc'),('0059_biaya_berulang_ppn','b79f82daf246f90f5a7c981d2947f3632b0c323781da0861f57e8526a487d9af'),('0060_ppn_pembelian','1420b1c54064729cd54fc8878f8e57020ecf833d87664816db60f84704a3e1fb'),('0061_rekonsiliasi_bank_manual','bae445211c261105015615ede952592bbf7348a3522bb4080f3aef661fbe3a53'),('0062_aset_tetap','0b518db1cb23dbb0c3914c212b1d2cacf7f7c9854b388d44d408863140f767a0'),('0063_otomasi_aset','ff89734cd36af0c3c6198e923aa8d46c9412b6ad3348bcb4779fd65a0210aee6')),
 observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0064_dependensi_pengakuan_aset')
 SELECT FROM expected e FULL JOIN observed o USING(versi)WHERE e.sha256 IS DISTINCT FROM o.sha256)
$$;
REVOKE ALL ON FUNCTION lajur.registri_dependensi_aset64()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_dependensi_aset64()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
