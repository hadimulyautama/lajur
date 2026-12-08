-- Purchase-VAT asset successor66, canonical posting/payment reused. Apply only sealed operator.
SET LOCAL ROLE postgres;
DO $pre66$BEGIN
 IF lajur.registri_pembelian_aset65()IS DISTINCT FROM'aeba7ec71962376dd95b37dd13c68182683491e860e54f498ad2a87d77988a01'OR to_regprocedure('lajur.registri_ppn_aset66()')IS NOT NULL
 OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi LIKE'0066%')OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur._snapshot_pembelian60(uuid,uuid,uuid,date,date,date,text,text,text,jsonb,uuid,bigint)'))IS DISTINCT FROM'1a3370793bee5ca7c529ed9c0b308abdd84155cae238932a8957b47b08e55504' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur._snapshot_keuangan_pembelian65(uuid,uuid,text,jsonb,uuid)'))IS DISTINCT FROM'1f792a47b68c2a47be9e5b53c00c19c441bcaae24745431e534b2af78522a460' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur.snapshot_nonstok_kandidat(uuid,uuid,text,jsonb,uuid)'))IS DISTINCT FROM'3adbe70ae153f243a98db71f0cdae0f7ab98663c053e3075df067769864612a5' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur.simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)'))IS DISTINCT FROM'0c0cb6b37314f16c34a79d63f942ac2025b439d5caad76c6edff013247b598f9' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur.simpan_keuangan_pembelian65(uuid,uuid,uuid,text,jsonb,uuid,text)'))IS DISTINCT FROM'b5e713cf2c153c36ba87d43f7f21fcade3bda7f2f901ecf69c82ce324bb56c9a' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur._sumber_tagihan_pembelian65(uuid,uuid)'))IS DISTINCT FROM'67de0eccc57bfd22e61d1727e21e18d8a54413ec241e1c0262a310104c36ca42' OR (SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=to_regprocedure('lajur.simpan_profil_akun_aset62(uuid,uuid,integer,jsonb)'))IS DISTINCT FROM'73e9fc0e9c008dee20d81d395527f4b81bde5319f72be086e00031390429d726' THEN RAISE EXCEPTION 'Exact65 source and absent66 required';END IF;
END $pre66$;
SET LOCAL ROLE lajur_pilot_owner;
-- One neutral purchase-VAT calculator; stock60 and asset66 call this same helper.
CREATE FUNCTION lajur._pajak_item_pembelian66(t uuid,p_faktur date,p_ref text,p_nilai bigint,p_mode text,p_pajak uuid,p_pencatatan text)RETURNS jsonb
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
 IF p_mode='termasuk'THEN vat:=round(p_nilai::numeric*v.tarif/(100+v.tarif));net:=p_nilai-vat;ELSE vat:=round(p_nilai::numeric*v.tarif/100);END IF;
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
REVOKE ALL ON FUNCTION lajur._pajak_item_pembelian66(uuid,date,text,bigint,text,uuid,text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Ephemeral server-only context. Existing context65 owns its lifetime and scope.
CREATE TABLE lajur.konteks_pajak_anak66(
 perusahaan_id uuid NOT NULL,backend integer NOT NULL,transaksi bigint NOT NULL,perolehan_id uuid NOT NULL,pajak jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,backend,transaksi,perolehan_id),
 FOREIGN KEY(perusahaan_id,backend,transaksi,perolehan_id)REFERENCES lajur.konteks_pembelian_anak65(perusahaan_id,backend,transaksi,perolehan_id)ON DELETE CASCADE,
 CHECK(jsonb_typeof(pajak)='object')
);
ALTER TABLE lajur.konteks_pajak_anak66 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.konteks_pajak_anak66 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.konteks_pajak_anak66 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
REVOKE ALL ON lajur.konteks_pajak_anak66 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur._snapshot_pembelian60(p_id uuid,p_gudang uuid,p_pemasok uuid,p_hari date,p_faktur date,p_jatuh date,p_no text,p_ap text,p_ref text,p_item jsonb,p_abaikan uuid,p_sebelum bigint)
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
   meta:=lajur._pajak_item_pembelian66(t,p_faktur,p_ref,masuk::bigint,i->>'mode_pajak',(i->>'pajak_id')::uuid,i->>'kredit_ppn');
   net:=(meta->>'nilai_dasar')::numeric;vat:=(meta->>'ppn')::numeric;account:=meta->>'akun_pajak';tax:=meta->'data_pajak';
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

CREATE OR REPLACE FUNCTION lajur.snapshot_nonstok_kandidat(p_id uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h lajur.perolehan_nonstok_kandidat%ROWTYPE;asset lajur.aset_register%ROWTYPE;
 profile lajur.profil_nonstok_kandidat%ROWTYPE;src lajur.event_nonstok_kandidat%ROWTYPE;dp_src lajur.event_nonstok_kandidat%ROWTYPE;used_dp numeric;
 balance jsonb;periods jsonb;history jsonb;hari date;nominal bigint;cash text;business text;debit text;credit text;allowed text[];k text;invoice_day date;proof jsonb;control_day date;blocked boolean;tax_context jsonb;tax_lines jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 SELECT * INTO h FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id);
 IF h.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF p_aksi='akui'THEN
  SELECT x.pajak INTO tax_context FROM lajur.konteks_pajak_anak66 x JOIN lajur.konteks_pembelian_anak65 c USING(perusahaan_id,backend,transaksi,perolehan_id)
  JOIN lajur.identitas_unit_pembelian65 u ON(u.perusahaan_id,u.dokumen_id,u.perolehan_id)=(c.perusahaan_id,c.dokumen_id,c.perolehan_id)
  WHERE(x.perusahaan_id,x.backend,x.transaksi,x.perolehan_id,c.aksi)=(t,pg_backend_pid(),txid_current_if_assigned(),p_id,'akui')
   AND u.unit_id=(x.pajak->>'unit')::uuid;
 END IF;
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
  IF(p_data->>'scope_pajak'IS DISTINCT FROM'tanpa_ppn_biaya_bunga'AND NOT(p_data->>'scope_pajak'='ppn_aset66'AND tax_context IS NOT NULL))OR p_data->>'bunga'IS DISTINCT FROM'0'OR p_data->>'biaya'IS DISTINCT FROM'0'THEN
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
 IF tax_context IS NOT NULL THEN
  IF p_data->>'scope_pajak'IS DISTINCT FROM'ppn_aset66'OR(tax_context->>'basis')::bigint<>nominal
  OR(tax_context->>'bruto')::bigint<>nominal+(tax_context->>'ppn_masukan')::bigint
  OR(tax_context->>'bruto')::bigint<>(tax_context->>'neto')::bigint+(tax_context->>'ppn')::bigint
  OR(tax_context->>'neto')::bigint<0 OR(tax_context->>'ppn')::bigint<0 OR(tax_context->>'ppn_masukan')::bigint<0
  OR(tax_context->>'akun_aset',tax_context->>'akun_dp',tax_context->>'akun_utang')IS DISTINCT FROM(profile.akun_aset,profile.akun_dp,profile.akun_utang)
  OR(CASE WHEN tax_context->>'kredit_ppn'='masukan'THEN(tax_context->>'neto')::bigint<>nominal OR tax_context->>'ppn_masukan'IS DISTINCT FROM tax_context->>'ppn'
   ELSE(tax_context->>'bruto')::bigint<>nominal OR(tax_context->>'ppn_masukan')::bigint<>0 END)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Context pengakuan pajak unit tidak sesuai sumber dan profil';END IF;
  IF tax_context->>'akun_pajak'IS NOT NULL AND(NOT lajur._akun_masukan_pembelian60(t,tax_context->>'akun_pajak')OR(tax_context->>'akun_pajak')=ANY(ARRAY[profile.akun_aset,profile.akun_dp,profile.akun_utang]))THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun pajak unit harus terpisah dan sah';END IF;
  tax_lines:=jsonb_build_array(jsonb_build_object('akun',debit,'debit',nominal,'kredit',0));
  IF(tax_context->>'ppn_masukan')::bigint>0 THEN tax_lines:=tax_lines||jsonb_build_array(jsonb_build_object('akun',tax_context->>'akun_pajak','debit',(tax_context->>'ppn_masukan')::bigint,'kredit',0));END IF;
  tax_lines:=tax_lines||jsonb_build_array(jsonb_build_object('akun',credit,'debit',0,'kredit',(tax_context->>'bruto')::bigint));
 END IF;
 SELECT coalesce(jsonb_agg(jsonb_build_array(id,jenis,asal_id,jumlah,tanggal,payload,snapshot)ORDER BY waktu,id),'[]')INTO history
 FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,perolehan_id)=(t,p_id);
 RETURN jsonb_build_object('perusahaan',t,'aktor',a,'perolehan',to_jsonb(h),'aset',to_jsonb(asset),'profil',to_jsonb(profile),'profil_revisi',(SELECT max(revisi)FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,h.aset_id)),
 'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,'tanggal',hari,'jumlah',nominal,'bisnis',business,'debit',debit,'kredit',credit,
 'penerimaan',proof,'saldo',balance,'sumber_dp',to_jsonb(dp_src),'periode',periods,'histori',encode(sha256(convert_to(history::text,'UTF8')),'hex'))||CASE WHEN tax_context IS NOT NULL THEN jsonb_build_object('kontrak_ppn',66,'ppn_unit',tax_context,'baris',tax_lines,'bruto',tax_context->'bruto')ELSE'{}'::jsonb END;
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
  CASE WHEN p_aksi='akui'AND snap->>'kontrak_ppn'='66'THEN snap->'baris'ELSE jsonb_build_array(jsonb_build_object('akun',snap->>'debit','debit',(snap->>'jumlah')::bigint,'kredit',0),jsonb_build_object('akun',snap->>'kredit','debit',0,'kredit',(snap->>'jumlah')::bigint)) END);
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

CREATE OR REPLACE FUNCTION lajur.simpan_keuangan_pembelian65(p_doc uuid,p_event uuid,p_key uuid,p_aksi text,p_data jsonb,p_asal uuid,p_fp text)RETURNS uuid
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;r lajur.penerimaan_pembelian65%ROWTYPE;known lajur.peristiwa_pembelian_aset65%ROWTYPE;src lajur.peristiwa_pembelian_aset65%ROWTYPE;
 snap jsonb;body jsonb;keys uuid[];u record;b jsonb;k text;asset uuid;acquisition uuid;proof_id uuid;child_event uuid;child_key uuid;child_data jsonb;child_snap jsonb;child_fp text;
 existing lajur.identitas_unit_pembelian65%ROWTYPE;profile lajur.profil_akun_aset62%ROWTYPE;meta_only boolean;fresh boolean;actual_sum bigint:=0;back_count integer:=0;ds jsonb;event_kind text;
BEGIN
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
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

CREATE OR REPLACE FUNCTION lajur.simpan_profil_akun_aset62(p_asset uuid,p_key uuid,p_rev integer,p_data jsonb)RETURNS integer
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;receipt_profile lajur.profil_akun_aset62%ROWTYPE;h uuid;rev integer;k text;expense text;accum text;prior_profile lajur.profil_akun_aset62%ROWTYPE;asset_mode text;finance boolean;lock_id integer;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/ppn-aset66/profil/'||t::text,0));
 IF p_asset IS NULL OR p_key IS NULL OR p_rev IS NULL OR p_rev<0 OR jsonb_typeof(p_data)IS DISTINCT FROM'object'
 OR(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM ARRAY['akun_akumulasi','akun_aset','akun_beban','akun_dp','akun_utang','referensi']THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pemetaan akun aset tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['akun_aset','akun_dp','akun_utang','akun_beban','akun_akumulasi','referensi']LOOP
  IF(jsonb_typeof(p_data->k)IS DISTINCT FROM'string'AND NOT(k IN('akun_beban','akun_akumulasi')AND jsonb_typeof(p_data->k)='null'))OR length(p_data->>k)>240 OR(p_data->>k)~'[[:cntrl:]]'OR(p_data->>k)~U&'[\007F-\009F]'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa isian akun dan referensi';END IF;
 END LOOP;
 payload:=jsonb_build_object('aset',p_asset,'revisi',p_rev,'data',p_data);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'profil_akun',payload,p_asset);
 SELECT * INTO receipt_profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN RETURN receipt_profile.revisi;END IF;
 SELECT id INTO h FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text||'/'||p_asset::text));
 IF h IS NOT NULL THEN
  PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||h::text,0));
  PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,h)FOR UPDATE;
 END IF;
 SELECT mode INTO asset_mode FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR UPDATE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 SELECT EXISTS(SELECT FROM lajur.event_nonstok_kandidat e JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.id)=(e.perusahaan_id,e.perolehan_id)
 WHERE(h.perusahaan_id,h.aset_id)=(t,p_asset)AND e.jenis<>'buat')INTO finance;
 SELECT * INTO prior_profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,p_asset)ORDER BY revisi DESC LIMIT 1;
 expense:=nullif(p_data->>'akun_beban','');accum:=nullif(p_data->>'akun_akumulasi','');
 IF finance AND NOT(prior_profile.perusahaan_id IS NOT NULL AND prior_profile.akun_beban IS NULL AND prior_profile.akun_akumulasi IS NULL
 AND expense IS NOT NULL AND accum IS NOT NULL
 AND(prior_profile.akun_aset,prior_profile.akun_dp,prior_profile.akun_utang)IS NOT DISTINCT FROM(p_data->>'akun_aset',p_data->>'akun_dp',p_data->>'akun_utang')
 AND NOT EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset))
 AND NOT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset)))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun perolehan telah digunakan. Hanya melengkapi akun penyusutan yang kosong sebelum rencana diperbolehkan; saldo tidak dipindah';END IF;
 IF asset_mode='dengan'AND(expense IS NULL OR accum IS NULL)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Lengkapi akun beban dan akumulasi untuk aset Dengan Penyusutan sebelum transaksi';END IF;
 SELECT coalesce(max(revisi),0)INTO rev FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,p_asset);
 IF rev<>p_rev THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi pemetaan akun berubah. Tinjau ulang';END IF;
 FOR lock_id IN SELECT DISTINCT hashtext(t::text||'/'||account)n FROM unnest(ARRAY[p_data->>'akun_aset',p_data->>'akun_dp'])account ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146099,lock_id);
 END LOOP;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 IF NOT lajur._akun_aset_nonkas62(t,p_data->>'akun_aset')OR NOT lajur._akun_aset_nonkas62(t,p_data->>'akun_dp')
 OR NOT lajur.akun_biaya_terutang_sesuai(t,p_data->>'akun_utang','utang')THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilih aset tetap/uang muka nonkas bukan kontrol persediaan, serta utang aktif yang sah';END IF;
 expense:=nullif(p_data->>'akun_beban','');accum:=nullif(p_data->>'akun_akumulasi','');
 IF(expense IS NULL)<>(accum IS NULL)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun beban dan akumulasi diisi berpasangan';END IF;
 IF expense IS NOT NULL AND(NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode,r.kategori,r.saldo_normal,r.aktif)=(t,expense,'beban','debit',true)
 AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(t,expense)AND z.aktif))
 OR NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode,r.kategori,r.saldo_normal,r.aktif)=(t,accum,'aset','kredit',true)
 AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(t,accum)AND z.aktif)))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilih beban penyusutan/debit dan akumulasi/aset kredit aktif yang dapat diposting';END IF;
 INSERT INTO lajur.profil_akun_aset62 VALUES(t,p_asset,rev+1,p_key,a,p_data->>'akun_aset',p_data->>'akun_dp',p_data->>'akun_utang',expense,accum,btrim(p_data->>'referensi'),clock_timestamp());
 RETURN rev+1;
END $$;
CREATE FUNCTION lajur.registri_ppn_aset66()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0066_ppn_pembelian_aset'AND(SELECT count(*)FROM lajur.migrasi_modul)=63
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES ('0004_kontak','615b95504c9a629af69b2881ea84756686838a58037bc33745c37c6dd7d872d4'),('0005_produk','b8b2dec1afcf7e064dfd929aef3dbde0956c1a4c641ddb2826ba1e7d61092448'),('0006_pajak','42f9ad176542865b3cd1f3afc2adb9a8c8e79ced7d6bb1a268528aba5395a4b4'),('0007_biaya_terutang','501d9168382eddd31ba1c37ab73b3417c733252d7f6a848095baa4d4686452ed'),('0008_draf_dokumen_biaya','9c28d05181536fd05f88702153e6397705211367a144bf30d3494ff79dc6fd65'),('0009_posting_dokumen_biaya','5a477fbc72bbac3e5a1822e49720b926c6c60fdb410828445bdd96601fa983fb'),('0010_pelunasan_item_biaya','e2b901d31bd51f8d98855b1fb71ec2f353301c4f580d13e77eeace95c98228b5'),('0011_koreksi_pembayaran_item','74367f96d224104867abbfdd36f1036424db0be14492a179e569a923b9865aaa'),('0012_faktur_jasa','b240860c1ce5016142cff62d05fd7cad15468d26a41f293b4c03cbe4774e5f59'),('0013_ppn_faktur_jasa','e6518ce7d97cddfe91987eee3cd6604db3309cd7589704034350e4d54702c74f'),('0014_koreksi_dokumen_biaya','14626396dc5c847e8a52e8c5e0ef9eeb804220ca629802ef83446ed41070e797'),('0015_koreksi_biaya_campuran','83e39e9c7c9dca37942429215740dcde98d9c04d38a05f46a5ba54fae741885e'),('0016_koreksi_biaya_parsial','627f9d3f1f08b1166cc142de689b832a63acbe4fd757208585af0bff475791c8'),('0017_koreksi_biaya_langsung','b698ff14e7d3aed183894637ee6e40d3b5d69efd3c53c3c1ef358711189da319'),('0018_hapus_biaya','0ea44d0a67ac99ac16095aad9a13e7ce0749dc2564ab9042b33e77fa3ce3e69f'),('0019_koreksi_penerimaan_jasa','eb04f2c85a21970f38e31c1c88feda3efd14082e8ffbf5c72c293708b31f6b40'),('0020_koreksi_faktur_jasa','5b05ba89c8d4e07073c625ee2dab0989748e42087e647399fe3a7d5af4b9f4cb'),('0021_hapus_faktur_jasa','f6e968123c09e6b4fc119a5041c0c1e746c90f64c50d8ef929c9ae4885f22229'),('0022_gudang_profil_persediaan','6c178d6499bc50892b8af60d29aefa910b419109206fcf024f1aab86734686e1'),('0023_saldo_awal_stok','5354fc67feb81ef76d58fb59a7581944d15cf307e21c39bb6ddbefb3fa6e31e6'),('0024_transfer_stok','ac77a90563e7596f267d6edefb185a24b9fa5a737b0da2499f8d4da4885a9ad7'),('0025_transfer_sebagian','c8277d922fb9a6e5bb27253e8c5282fbae516ffd16333aeb7194129b78e6b5fd'),('0026_pembelian_barang','9514af351354e8976effd9a8e2acc8960605ed81f4f8c07a62b6fd39f7bd6ed9'),('0027_pembayaran_pembelian','7532e091a8d9d538182e9a7dec02134aa461b39b62885a465d10bc8403cc2988'),('0028_produk_manufaktur','d0a480e95c81e7d1ee626c985dcfdff5f231b4f0344ff891b0e105a9ae978b29'),('0029_konversi_produk','7c6315cc52932230a8108d9493815c2814be37104cb7bae31bf84fb3474f0abb'),('0030_konversi_hasil_samping','d4af212b038bcd945fb0d585c8bf6b6e6631ecd88be0b24670df3cf66dd24751'),('0031_faktur_barang','ea565b209c12e652eb56c111bd6dd596c24d10acc1d26580d71f2ef1e01fdb08'),('0032_indeks_buku_besar','5ac80c472aa45c2f45f82c892e464bf174401a1893efac629216f56a030be9da'),('0033_koreksi_konversi','622d659b732a6e038ef306c7f593a989034defc5153a5d029bdb6cb1df13484e'),('0034_formula_opsional','6b145f166530ec1fb8b9877d5ef2d17afd7fc38edbe4f5974e5f4f635f5c9f76'),('0035_jurnal_manual','710f251e1fccace5c86eb57ec94f16fb2d32ba7ec8f5b241e0a48daf668b386c'),('0036_jurnal_berulang','c61e2f590da8e3887770a3d71cccf36ca855a89356840f41be21c87b3e5a2bc1'),('0037_nomor_jurnal','dda5ef5faee46859273f2087de08f9586a282149c09be9ed59f55f38b6d3e648'),('0038_biaya_dimuka','8aaa0e5b6f2724f175bb134cc37732f7cbbdd8a79fb9373fdbb6d927991a3593'),('0039_koreksi_biaya_dimuka','92ff72d000f73de60dfa0a592943c6daf217222ad62727b1c06552b4e643965f'),('0040_penanggung_biaya_dimuka','937934d4a6e8df49960cd79b5346e1d3c94d46d5df54ce8e616a52cd65ba7406'),('0041_otomasi_perusahaan','640a701b541a590b2a621027879dec1648b6515c28e4cdaffad56ef233ee7a91'),('0042_berulang_perusahaan','fbfb04cdfc055da3702ecb5172d1fd16a0ce7f18dceeaa5513ccd251924e5b08'),('0043_penawaran','f811ca26743cc793922675a5f8c9dd0ca3ddaa4f1a1d6c6c28a8fb88a08157a0'),('0044_pemesanan','985bd23bed1010a6c264f6312ee111d464a4c982dd0b0d9ae96db9226e1fd70f'),('0045_dp_pemesanan','ea7d72053c3628f9bbac3efa5f6005543747c7c2aab3cc6b65a0422213e8a7da'),('0046_pengiriman','153dd4c07dbb75e576adab07df1e797c527170b8e41cafea9bfdd30162ed74d7'),('0047_penjualan_fondasi','7d03dc005715b0ced60d312ae65c332262db173ff907d864667e85b5c25a0b64'),('0048_tagihan_barang','f1b05082c32dfa52b72a48a5b9529ec2839b1e5ba97e1c9e80a9049217198e48'),('0049_penyelesaian_penjualan','c9dc7eca03a8b6fdb09ab58d75c2e6e260280647d68dcf42eda2b3f466f5754a'),('0050_koreksi_retur_penjualan','679275e2861510fccb99455195c13803a5c8d96a195bc15f86d09b91a9e363e5'),('0051_penjualan_kontrak','f223ff17963a3d807e3cd4bb785de04f0ebf3e8985e34c493409b50ab544be9c'),('0052_penjualan_proof','ba0bc8630d5341a211b01de26253c4831b7e4697c1e45ce9dfdee26ef2da287e'),('0053_penjualan_baca','6e2485334adde95908174dcd0f5f1fceffd1dca4f19137ee87b6837f55b43a8b'),('0054_pengiriman_pajak','f7e9cb975e350b398794038f8c859d3f06a069184b4039b153ab8d9b346394e7'),('0055_penjualan_keuangan_proof','71dd82b70f8537f3abcf7811d00e5605f26ddbdd726a13e0b17aa957484fe8d6'),('0056_penjualan_entrypoint','2c9fcf03e6772fd5eacbc789a7a12889af7931f3e245d84ad0b3435f10edc179'),('0057_biaya_lunas','99262d201def69e4ea532a8e239f344685720f5736520cc9ebe8b5dd31856916'),('0058_biaya_berulang','f278695defeda4bc1709715d104321b901d3baad37381e7090dd340f0ca927fc'),('0059_biaya_berulang_ppn','b79f82daf246f90f5a7c981d2947f3632b0c323781da0861f57e8526a487d9af'),('0060_ppn_pembelian','1420b1c54064729cd54fc8878f8e57020ecf833d87664816db60f84704a3e1fb'),('0061_rekonsiliasi_bank_manual','bae445211c261105015615ede952592bbf7348a3522bb4080f3aef661fbe3a53'),('0062_aset_tetap','0b518db1cb23dbb0c3914c212b1d2cacf7f7c9854b388d44d408863140f767a0'),('0063_otomasi_aset','ff89734cd36af0c3c6198e923aa8d46c9412b6ad3348bcb4779fd65a0210aee6'),('0064_dependensi_pengakuan_aset','64e298c5e9221dc8a862d9dbe93df42cf9938b48c1ec1cea0125a17864e8c874'),('0065_pembelian_aset_berunit','aeba7ec71962376dd95b37dd13c68182683491e860e54f498ad2a87d77988a01')),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0066_ppn_pembelian_aset')
 SELECT FROM expected e FULL JOIN observed o USING(versi)WHERE e.sha256 IS DISTINCT FROM o.sha256)
$$;
REVOKE ALL ON FUNCTION lajur.registri_ppn_aset66()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_ppn_aset66()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur.registri_pembelian_aset65()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT 'aeba7ec71962376dd95b37dd13c68182683491e860e54f498ad2a87d77988a01'::text WHERE lajur.registri_ppn_aset66()IS NOT NULL
$$;
