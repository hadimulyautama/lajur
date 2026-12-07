-- Successor63; core62 remains immutable. One combined release72, switches off until verified.


-- Never reinterpret or rewrite any already-posted month-end depreciation.
SET LOCAL ROLE postgres;
DO $$DECLARE c text;BEGIN
 IF(SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0062_aset_tetap')IS DISTINCT FROM'0b518db1cb23dbb0c3914c212b1d2cacf7f7c9854b388d44d408863140f767a0'
 OR EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat)OR EXISTS(SELECT FROM lajur.entry_susut_kandidat)
 OR EXISTS(SELECT FROM lajur.review_susut_posting_kandidat)OR EXISTS(SELECT FROM lajur.koreksi_susut_kandidat)THEN
 RAISE EXCEPTION 'Successor63 requires exact62 with no legacy depreciation plan or entry; no historical rewriting';END IF;
 SELECT conname INTO STRICT c FROM pg_constraint WHERE conrelid='lajur.entry_susut_kandidat'::regclass AND contype='c'
 AND pg_get_expr(conbin,conrelid)LIKE'%tanggal%'AND pg_get_expr(conbin,conrelid)LIKE'%periode%'
 AND pg_get_expr(conbin,conrelid)LIKE'%1 mon%'AND pg_get_expr(conbin,conrelid)LIKE'%1 day%';
 EXECUTE format('ALTER TABLE lajur.entry_susut_kandidat DROP CONSTRAINT %I',c);
END $$;
SET LOCAL ROLE lajur_pilot_owner;
ALTER TABLE lajur.entry_susut_kandidat ADD CONSTRAINT tanggal_buku20 CHECK(tanggal=periode+19);

CREATE FUNCTION lajur._konteks_susut63(p_asal text DEFAULT NULL)
RETURNS TABLE(pengguna_id uuid,perusahaan_id uuid,prinsipal_oid oid)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF(p_asal IS NOT NULL AND p_asal NOT IN('manusia','sistem'))OR(p_asal IS NOT NULL AND lajur.asal_aktor41()IS DISTINCT FROM p_asal)THEN
 RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Pelaksana penyusutan tidak sesuai';END IF;
 SELECT k.pengguna_id,k.perusahaan_id,r.oid INTO pengguna_id,perusahaan_id,prinsipal_oid
 FROM lajur.konteks()k JOIN pg_roles r ON(r.rolname,r.oid)=(session_user,lajur.oid_aktor41())
 WHERE r.rolcanlogin AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT r.rolcreatedb AND NOT r.rolcreaterole;
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Pelaksana aset tidak lagi sah';END IF;
 RETURN NEXT;
END $$;
REVOKE ALL ON FUNCTION lajur._konteks_susut63(text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.tanggal_susut63(p_mulai date,p_ordinal integer)RETURNS date
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE first_day date;BEGIN
 IF p_mulai IS NULL OR NOT isfinite(p_mulai)OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 1200 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal mulai dan ordinal penyusutan tidak sah';END IF;
 first_day:=date_trunc('month',p_mulai)::date+19;
 IF first_day<p_mulai THEN first_day:=(first_day+interval'1 month')::date;END IF;
 RETURN(first_day+make_interval(months=>p_ordinal-1))::date;
END $$;
REVOKE ALL ON FUNCTION lajur.tanggal_susut63(date,integer)FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.tanggal_susut63(date,integer)TO lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

CREATE FUNCTION lajur._identitas_susut63(t uuid,asset uuid,p_period date,p_kaki text)RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur/aset63/'||t::text||'/'||asset::text||'/'||
  lpad(extract(year FROM p_period)::integer::text,4,'0')||'-'||
  lpad(extract(month FROM p_period)::integer::text,2,'0')||'-'||
  lpad(extract(day FROM p_period)::integer::text,2,'0')||'/'||p_kaki)::uuid
$$;
REVOKE ALL ON FUNCTION lajur._identitas_susut63(uuid,uuid,date,text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE TABLE lajur.jadwal_susut63(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,id uuid NOT NULL,versi integer NOT NULL CHECK(versi=1),
 rencana_id uuid NOT NULL,review_id uuid NOT NULL,diaktifkan_oleh uuid NOT NULL REFERENCES lajur.pengguna(id),
 aturan text NOT NULL CHECK(aturan='tanggal20_bulan_berjalan_v1'),hari smallint NOT NULL CHECK(hari=20),
 pertama date NOT NULL CHECK(extract(day FROM pertama)=20),jumlah_bulan integer NOT NULL CHECK(jumlah_bulan BETWEEN 1 AND 1200),
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,aset_id),UNIQUE(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,rencana_id)REFERENCES lajur.rencana_susut_aset_kandidat(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,aset_id,review_id)REFERENCES lajur.review_susut_posting_kandidat(perusahaan_id,aset_id,id)
);
CREATE TABLE lajur.pelaksanaan_susut63(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,aset_id uuid NOT NULL,jadwal_id uuid NOT NULL,
 versi integer NOT NULL CHECK(versi=1),ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 1200),tanggal date NOT NULL,
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('berhasil','nol','gagal','ulang')),alasan text NOT NULL CHECK(length(alasan)<=240),
 jurnal_id uuid,jumlah bigint NOT NULL CHECK(jumlah>=0),snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.jadwal_susut63(perusahaan_id,aset_id),
 FOREIGN KEY(perusahaan_id,jadwal_id)REFERENCES lajur.jadwal_susut63(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK(extract(day FROM tanggal)=20),CHECK((jenis='berhasil'AND jumlah>0 AND jurnal_id IS NOT NULL)OR(jenis='ulang'AND((jumlah>0 AND jurnal_id IS NOT NULL)OR(jumlah=0 AND jurnal_id IS NULL)))OR(jenis IN('nol','gagal')AND jumlah=0 AND jurnal_id IS NULL))
);
CREATE UNIQUE INDEX susut63_satu_kejadian ON lajur.pelaksanaan_susut63(perusahaan_id,aset_id,ordinal)WHERE jenis IN('berhasil','nol');
CREATE INDEX susut63_antrean ON lajur.pelaksanaan_susut63(perusahaan_id,aset_id,ordinal,waktu DESC);
CREATE TABLE lajur.kesehatan_aset63(
 perusahaan_id uuid PRIMARY KEY REFERENCES lajur.perusahaan(id),status text NOT NULL CHECK(status IN('siap','gangguan')),
 alasan text NOT NULL CHECK(alasan IN('','transport','konfigurasi','metadata')),diperiksa_pada timestamptz NOT NULL,
 CHECK((status='siap')=(alasan=''))
);
DO $$DECLARE n text;BEGIN FOREACH n IN ARRAY ARRAY['jadwal_susut63','pelaksanaan_susut63','kesehatan_aset63']LOOP
 EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
 EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
 EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
 EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
 EXECUTE format('GRANT SELECT ON lajur.%I TO lajur_pilot_a,lajur_pilot_b',n);
 IF n<>'kesehatan_aset63'THEN
  EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
 END IF;
END LOOP;END $$;
-- Identity has no business tenant context. Only the narrowly scoped health RPC
-- runs as this NOLOGIN owner with the real identity session_user; direct table
-- DML remains denied. Staff reads continue to use the separate tenant policy.
CREATE POLICY catat_kesehatan_identity63 ON lajur.kesehatan_aset63 TO lajur_pilot_owner
 USING(session_user='lajur_pilot_identity')WITH CHECK(session_user='lajur_pilot_identity');


CREATE FUNCTION lajur.registri_otomasi_aset63()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0063_otomasi_aset'
 AND(SELECT count(*)FROM lajur.migrasi_modul)=60
 AND NOT EXISTS(WITH expected(versi,sha256)AS(VALUES ('0004_kontak','615b95504c9a629af69b2881ea84756686838a58037bc33745c37c6dd7d872d4'),('0005_produk','b8b2dec1afcf7e064dfd929aef3dbde0956c1a4c641ddb2826ba1e7d61092448'),('0006_pajak','42f9ad176542865b3cd1f3afc2adb9a8c8e79ced7d6bb1a268528aba5395a4b4'),('0007_biaya_terutang','501d9168382eddd31ba1c37ab73b3417c733252d7f6a848095baa4d4686452ed'),('0008_draf_dokumen_biaya','9c28d05181536fd05f88702153e6397705211367a144bf30d3494ff79dc6fd65'),('0009_posting_dokumen_biaya','5a477fbc72bbac3e5a1822e49720b926c6c60fdb410828445bdd96601fa983fb'),('0010_pelunasan_item_biaya','e2b901d31bd51f8d98855b1fb71ec2f353301c4f580d13e77eeace95c98228b5'),('0011_koreksi_pembayaran_item','74367f96d224104867abbfdd36f1036424db0be14492a179e569a923b9865aaa'),('0012_faktur_jasa','b240860c1ce5016142cff62d05fd7cad15468d26a41f293b4c03cbe4774e5f59'),('0013_ppn_faktur_jasa','e6518ce7d97cddfe91987eee3cd6604db3309cd7589704034350e4d54702c74f'),('0014_koreksi_dokumen_biaya','14626396dc5c847e8a52e8c5e0ef9eeb804220ca629802ef83446ed41070e797'),('0015_koreksi_biaya_campuran','83e39e9c7c9dca37942429215740dcde98d9c04d38a05f46a5ba54fae741885e'),('0016_koreksi_biaya_parsial','627f9d3f1f08b1166cc142de689b832a63acbe4fd757208585af0bff475791c8'),('0017_koreksi_biaya_langsung','b698ff14e7d3aed183894637ee6e40d3b5d69efd3c53c3c1ef358711189da319'),('0018_hapus_biaya','0ea44d0a67ac99ac16095aad9a13e7ce0749dc2564ab9042b33e77fa3ce3e69f'),('0019_koreksi_penerimaan_jasa','eb04f2c85a21970f38e31c1c88feda3efd14082e8ffbf5c72c293708b31f6b40'),('0020_koreksi_faktur_jasa','5b05ba89c8d4e07073c625ee2dab0989748e42087e647399fe3a7d5af4b9f4cb'),('0021_hapus_faktur_jasa','f6e968123c09e6b4fc119a5041c0c1e746c90f64c50d8ef929c9ae4885f22229'),('0022_gudang_profil_persediaan','6c178d6499bc50892b8af60d29aefa910b419109206fcf024f1aab86734686e1'),('0023_saldo_awal_stok','5354fc67feb81ef76d58fb59a7581944d15cf307e21c39bb6ddbefb3fa6e31e6'),('0024_transfer_stok','ac77a90563e7596f267d6edefb185a24b9fa5a737b0da2499f8d4da4885a9ad7'),('0025_transfer_sebagian','c8277d922fb9a6e5bb27253e8c5282fbae516ffd16333aeb7194129b78e6b5fd'),('0026_pembelian_barang','9514af351354e8976effd9a8e2acc8960605ed81f4f8c07a62b6fd39f7bd6ed9'),('0027_pembayaran_pembelian','7532e091a8d9d538182e9a7dec02134aa461b39b62885a465d10bc8403cc2988'),('0028_produk_manufaktur','d0a480e95c81e7d1ee626c985dcfdff5f231b4f0344ff891b0e105a9ae978b29'),('0029_konversi_produk','7c6315cc52932230a8108d9493815c2814be37104cb7bae31bf84fb3474f0abb'),('0030_konversi_hasil_samping','d4af212b038bcd945fb0d585c8bf6b6e6631ecd88be0b24670df3cf66dd24751'),('0031_faktur_barang','ea565b209c12e652eb56c111bd6dd596c24d10acc1d26580d71f2ef1e01fdb08'),('0032_indeks_buku_besar','5ac80c472aa45c2f45f82c892e464bf174401a1893efac629216f56a030be9da'),('0033_koreksi_konversi','622d659b732a6e038ef306c7f593a989034defc5153a5d029bdb6cb1df13484e'),('0034_formula_opsional','6b145f166530ec1fb8b9877d5ef2d17afd7fc38edbe4f5974e5f4f635f5c9f76'),('0035_jurnal_manual','710f251e1fccace5c86eb57ec94f16fb2d32ba7ec8f5b241e0a48daf668b386c'),('0036_jurnal_berulang','c61e2f590da8e3887770a3d71cccf36ca855a89356840f41be21c87b3e5a2bc1'),('0037_nomor_jurnal','dda5ef5faee46859273f2087de08f9586a282149c09be9ed59f55f38b6d3e648'),('0038_biaya_dimuka','8aaa0e5b6f2724f175bb134cc37732f7cbbdd8a79fb9373fdbb6d927991a3593'),('0039_koreksi_biaya_dimuka','92ff72d000f73de60dfa0a592943c6daf217222ad62727b1c06552b4e643965f'),('0040_penanggung_biaya_dimuka','937934d4a6e8df49960cd79b5346e1d3c94d46d5df54ce8e616a52cd65ba7406'),('0041_otomasi_perusahaan','640a701b541a590b2a621027879dec1648b6515c28e4cdaffad56ef233ee7a91'),('0042_berulang_perusahaan','fbfb04cdfc055da3702ecb5172d1fd16a0ce7f18dceeaa5513ccd251924e5b08'),('0043_penawaran','f811ca26743cc793922675a5f8c9dd0ca3ddaa4f1a1d6c6c28a8fb88a08157a0'),('0044_pemesanan','985bd23bed1010a6c264f6312ee111d464a4c982dd0b0d9ae96db9226e1fd70f'),('0045_dp_pemesanan','ea7d72053c3628f9bbac3efa5f6005543747c7c2aab3cc6b65a0422213e8a7da'),('0046_pengiriman','153dd4c07dbb75e576adab07df1e797c527170b8e41cafea9bfdd30162ed74d7'),('0047_penjualan_fondasi','7d03dc005715b0ced60d312ae65c332262db173ff907d864667e85b5c25a0b64'),('0048_tagihan_barang','f1b05082c32dfa52b72a48a5b9529ec2839b1e5ba97e1c9e80a9049217198e48'),('0049_penyelesaian_penjualan','c9dc7eca03a8b6fdb09ab58d75c2e6e260280647d68dcf42eda2b3f466f5754a'),('0050_koreksi_retur_penjualan','679275e2861510fccb99455195c13803a5c8d96a195bc15f86d09b91a9e363e5'),('0051_penjualan_kontrak','f223ff17963a3d807e3cd4bb785de04f0ebf3e8985e34c493409b50ab544be9c'),('0052_penjualan_proof','ba0bc8630d5341a211b01de26253c4831b7e4697c1e45ce9dfdee26ef2da287e'),('0053_penjualan_baca','6e2485334adde95908174dcd0f5f1fceffd1dca4f19137ee87b6837f55b43a8b'),('0054_pengiriman_pajak','f7e9cb975e350b398794038f8c859d3f06a069184b4039b153ab8d9b346394e7'),('0055_penjualan_keuangan_proof','71dd82b70f8537f3abcf7811d00e5605f26ddbdd726a13e0b17aa957484fe8d6'),('0056_penjualan_entrypoint','2c9fcf03e6772fd5eacbc789a7a12889af7931f3e245d84ad0b3435f10edc179'),('0057_biaya_lunas','99262d201def69e4ea532a8e239f344685720f5736520cc9ebe8b5dd31856916'),('0058_biaya_berulang','f278695defeda4bc1709715d104321b901d3baad37381e7090dd340f0ca927fc'),('0059_biaya_berulang_ppn','b79f82daf246f90f5a7c981d2947f3632b0c323781da0861f57e8526a487d9af'),('0060_ppn_pembelian','1420b1c54064729cd54fc8878f8e57020ecf833d87664816db60f84704a3e1fb'),('0061_rekonsiliasi_bank_manual','bae445211c261105015615ede952592bbf7348a3522bb4080f3aef661fbe3a53'),('0062_aset_tetap','0b518db1cb23dbb0c3914c212b1d2cacf7f7c9854b388d44d408863140f767a0')),observed AS(SELECT versi,sha256 FROM lajur.migrasi_modul WHERE versi<>'0063_otomasi_aset')
 SELECT FROM expected e FULL JOIN observed o USING(versi)WHERE e.sha256 IS DISTINCT FROM o.sha256)
$$;
REVOKE ALL ON FUNCTION lajur.registri_otomasi_aset63()FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.registri_otomasi_aset63()TO lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur._kontrak_aset62()RETURNS void LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
BEGIN
 IF lajur.registri_otomasi_aset63()IS NULL OR to_regclass('lajur.antrean_nomor_jurnal37')IS NULL THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kontrak otomasi aset dan penomoran kanonis belum siap';END IF;
END $$;


CREATE OR REPLACE FUNCTION lajur._mulai_request_keuangan_aset62(p_key uuid,p_jalur text,p_payload jsonb,p_hasil uuid)RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;r lajur.request_aset_kandidat%ROWTYPE;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63(CASE WHEN p_jalur='posting_susut'THEN NULL ELSE'manusia'END);
 IF p_key IS NULL OR p_hasil IS NULL OR p_jalur IS NULL OR p_jalur NOT IN('register','penawaran','perolehan','nonstok','penerimaan','penyusutan','posting_susut','koreksi_susut','profil_akun')OR jsonb_typeof(p_payload)IS DISTINCT FROM'object'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan aset tidak sah';END IF;
 PERFORM lajur._kunci_request_aset62(t,ARRAY[p_key]);
 SELECT * INTO r FROM lajur.request_aset_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.pengguna_id,r.jalur,r.payload,r.hasil_id)IS DISTINCT FROM(a,p_jalur,p_payload,p_hasil)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan dengan tindakan, pengguna atau isi berbeda';END IF;
  RETURN false;
 END IF;
 PERFORM lajur.kunci_request_biaya(t,ARRAY[p_key]);
 PERFORM lajur.cek_request_baru_biaya(t,p_key);
 RETURN true;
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
  SELECT EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload))INTO valid;
 ELSIF p_jalur='posting_susut'THEN
  SELECT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload))INTO valid;
 ELSIF p_jalur='koreksi_susut'THEN
  SELECT EXISTS(SELECT FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,id,permintaan_id,pengguna_id,jurnal_id,payload)=(t,p_hasil,p_key,a,p_hasil,p_payload))INTO valid;
 ELSE valid:=false;END IF;
 IF valid IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber bertipe finansial aset tidak sesuai';END IF;
 INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id)VALUES(t,p_key,a,p_jalur,p_payload,p_hasil);
END $$;

CREATE OR REPLACE FUNCTION lajur.simpan_rencana_susut_kandidat(p_asset uuid,p_event uuid,p_key uuid,p_action text,p_data jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;receipt lajur.audit_rencana_susut_kandidat%ROWTYPE;
 asset lajur.aset_register%ROWTYPE;source lajur.event_nonstok_kandidat%ROWTYPE;
 plan lajur.rencana_susut_aset_kandidat%ROWTYPE;allowed text[];k text;start_day date;effective date;life int;residual bigint;blocked boolean;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_asset IS NULL OR p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_action IS NULL OR p_action NOT IN('mulai','hentikan')OR p_data IS NULL OR jsonb_typeof(p_data)<>'object'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas rencana tidak sah';END IF;
 payload:=jsonb_build_object('aset',p_asset,'aksi',p_action,'data',p_data);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'penyusutan',payload,p_event);
 SELECT * INTO receipt FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.id,receipt.pengguna_id,receipt.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request rencana berbeda';END IF;
  RETURN receipt.id;
 END IF;
 allowed:=CASE WHEN p_action='mulai'THEN ARRAY['pengakuan_id','mulai','metode','umur_bulan','residu','prorata','kebijakan','alasan']ELSE ARRAY['efektif','kejadian','referensi','alasan','prorata']END;
 IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field rencana berbeda';END IF;
 FOREACH k IN ARRAY allowed LOOP
  IF jsonb_typeof(p_data->k)<>'string'OR length(p_data->>k)>240 OR(p_data->>k)~'[[:cntrl:]]'OR(p_data->>k)~U&'[\007F-\009F]'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian rencana wajib teks sah';END IF;
 END LOOP;
 IF length(btrim(p_data->>'alasan'))=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alasan wajib';END IF;
 -- Discover source, then take the same acquisition lock as recognition/reversal.
 IF p_action='mulai'THEN
  SELECT * INTO STRICT source FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,(p_data->>'pengakuan_id')::uuid);
 ELSE
  SELECT * INTO STRICT plan FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
  SELECT * INTO STRICT source FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,plan.pengakuan_id);
 END IF;
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||source.perolehan_id::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id,aset_id)=(t,source.perolehan_id,p_asset)FOR UPDATE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 SELECT * INTO STRICT asset FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;
 IF asset.mode<>'dengan'OR asset.tanggal_siap IS NULL OR source.jenis<>'akui'OR source.penerimaan_id IS NULL OR source.penerimaan_audit_id IS NULL
 OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,asal_id)=(t,source.id))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perlu pilihan Dengan, siap faktual dan pengakuan aktif berjejak';END IF;
 IF p_action='mulai'THEN
  IF EXISTS(SELECT FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Mulai sudah ditetapkan; koreksi memerlukan jalur audit baru';END IF;
  IF p_data->>'mulai'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p_data->>'umur_bulan'!~'^[0-9]{1,4}$'OR p_data->>'residu'!~'^[0-9]{1,15}$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal, umur dan residu eksplisit wajib';END IF;
  start_day:=(p_data->>'mulai')::date;life:=(p_data->>'umur_bulan')::int;residual:=(p_data->>'residu')::bigint;
  IF p_data->>'metode'<>'garis_lurus'OR p_data->>'prorata'<>'bulan_penuh'OR p_data->>'kebijakan'<>'buku_eksplisit'
  OR life NOT BETWEEN 1 AND 1200 OR residual<0 OR residual>=source.jumlah OR NOT isfinite(start_day)
  OR start_day<source.tanggal OR start_day<asset.tanggal_siap OR extract(year FROM lajur.tanggal_susut63(start_day,life))>9999 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kombinasi fixture atau tanggal belum didukung; tanpa default HMU';END IF;
  IF(SELECT count(*)=1 AND bool_and(terbuka)FROM lajur.periode WHERE perusahaan_id=t AND awal<=start_day AND akhir>=start_day)IS NOT TRUE THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode mulai tertutup atau belum dibuat; jangan geser tanggal';END IF;
  INSERT INTO lajur.rencana_susut_aset_kandidat VALUES(t,p_asset,p_event,source.id,source.perolehan_id,source.jumlah,source.tanggal,asset.tanggal_siap,start_day,p_data);
 ELSE
  IF EXISTS(SELECT FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,aset_id,aksi)=(t,p_asset,'hentikan'))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penghentian permanen sudah ada; tidak ada lanjut/jeda';END IF;
  IF p_data->>'efektif'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal efektif eksplisit wajib';END IF;
  effective:=(p_data->>'efektif')::date;life:=(plan.konfigurasi->>'umur_bulan')::int;
  IF NOT isfinite(effective)OR effective<plan.tanggal_mulai OR p_data->>'prorata'<>'batas_jadwal'
  OR p_data->>'kejadian'<>'penghentian_permanen'OR length(btrim(p_data->>'referensi'))=0 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kejadian penghentian fixture tidak sah; perlu review Finance';END IF;
  IF to_regclass('lajur.entry_susut_kandidat')IS NOT NULL THEN
   EXECUTE 'SELECT EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE perusahaan_id=$1 AND aset_id=$2 AND tanggal>=$3)'INTO blocked USING t,p_asset,effective;
   IF blocked THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penghentian melintasi entry; perlu koreksi berotorisasi, jurnal asli tetap';END IF;
  END IF;
  IF(SELECT count(*)=1 AND bool_and(terbuka)FROM lajur.periode WHERE perusahaan_id=t AND awal<=effective AND akhir>=effective)IS NOT TRUE THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode penghentian tertutup; jangan backdate';END IF;
 END IF;
 INSERT INTO lajur.audit_rencana_susut_kandidat VALUES(t,p_asset,p_event,p_key,a,p_action,payload,current_timestamp);
 RETURN p_event;
END $$;

CREATE OR REPLACE FUNCTION lajur.binding_susut_posting_kandidat(p_asset uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;p lajur.rencana_susut_aset_kandidat%ROWTYPE;s lajur.event_nonstok_kandidat%ROWTYPE;
 asset lajur.aset_register%ROWTYPE;profile lajur.profil_susut_posting_kandidat%ROWTYPE;activation jsonb;proof jsonb;source_gl jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63(NULL);
 SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 SELECT * INTO STRICT asset FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset);
 SELECT * INTO STRICT s FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p.pengakuan_id);
 IF asset.mode<>'dengan'OR asset.tanggal_siap IS DISTINCT FROM p.tanggal_siap OR s.jenis<>'akui'OR s.penerimaan_id IS NULL OR s.penerimaan_audit_id IS NULL
 OR(s.jumlah,s.tanggal,s.perolehan_id)IS DISTINCT FROM(p.basis,p.tanggal_pengakuan,p.perolehan_id)
 OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,asal_id)=(t,s.id))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan, pilihan atau kesiapan berubah; review Finance diperlukan';END IF;
 IF NOT EXISTS(SELECT FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id,aset_id,mata_uang)=(t,s.perolehan_id,p_asset,'IDR'))THEN RAISE NO_DATA_FOUND;END IF;
 proof:=lajur.bukti_aktif_aset_kandidat(s.perolehan_id,s.penerimaan_id);
 IF proof IS NULL OR(proof->'audit'->>'id')::uuid IS DISTINCT FROM s.penerimaan_audit_id OR proof->'audit'->>'status'IS DISTINCT FROM'diterima'THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti pengakuan berubah; posting ditahan';END IF;
 SELECT perusahaan_id,akun_beban,akun_akumulasi,'garis_lurus_bulan_penuh',referensi INTO profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,p_asset)ORDER BY revisi DESC LIMIT 1;
 IF profile.perusahaan_id IS NULL OR profile.scope<>'garis_lurus_bulan_penuh'THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kebijakan/akun belum ditetapkan; bukan default HMU';END IF;
 IF NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode,r.kategori,r.saldo_normal)=(t,profile.akun_beban,'beban','debit')AND r.aktif
 AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(t,r.kode)AND z.aktif))OR NOT EXISTS(
 SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode,r.kategori,r.saldo_normal)=(t,profile.akun_akumulasi,'aset','kredit')AND r.aktif
 AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(t,r.kode)AND z.aktif))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan beban/akumulasi aktif dan leaf diperlukan';END IF;
 SELECT to_jsonb(x)INTO STRICT activation FROM lajur.audit_rencana_susut_kandidat x WHERE(perusahaan_id,aset_id,aksi)=(t,p_asset,'mulai');
 SELECT jsonb_build_object('header',to_jsonb(j),'baris',(SELECT jsonb_agg(to_jsonb(b)ORDER BY urutan)FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,j.id)))INTO STRICT source_gl FROM lajur.jurnal j WHERE(j.perusahaan_id,j.id)=(t,s.jurnal_id);
 RETURN jsonb_build_object('plan',to_jsonb(p),'aset',jsonb_build_object('mode',asset.mode,'tanggal_tiba',asset.tanggal_tiba,'tanggal_siap',asset.tanggal_siap),'sumber',to_jsonb(s),'bukti',proof,'profil',to_jsonb(profile),'profil_revisi',(SELECT max(revisi)FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,p_asset)),'aktivasi_manual',activation,'jurnal_pengakuan',source_gl);
END $$;

CREATE OR REPLACE FUNCTION lajur.snapshot_susut_posting_kandidat(p_asset uuid,p_period date)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;b jsonb;first_day date;p lajur.rencana_susut_aset_kandidat%ROWTYPE;r lajur.review_susut_posting_kandidat%ROWTYPE;
 n int;life int;depreciable numeric;prev bigint;nominal bigint;bookday date;cutoff date;history jsonb;periods jsonb;expected_count int;actual_sum numeric;actual_count int;blocked boolean;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63(NULL);
 IF to_regclass('lajur.koreksi_susut_kandidat')IS NOT NULL THEN
  EXECUTE 'SELECT EXISTS(SELECT FROM lajur.koreksi_susut_kandidat WHERE perusahaan_id=$1 AND aset_id=$2)'INTO blocked USING t,p_asset;
  IF blocked THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada koreksi penyusutan; perlu rencana pengganti berotorisasi, tanpa lanjut otomatis';END IF;
 END IF;
 b:=lajur.binding_susut_posting_kandidat(p_asset);
 SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 SELECT * INTO r FROM lajur.review_susut_posting_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset)ORDER BY revisi DESC LIMIT 1;
 IF r.id IS NULL OR r.binding IS DISTINCT FROM b THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aktivasi atau sumber aset berubah; otomatisasi ditahan tanpa menggeser tanggal';END IF;
 IF p_period IS NULL OR NOT isfinite(p_period)OR extract(day FROM p_period)<>1 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periode bulan eksplisit wajib';END IF;
 first_day:=lajur.tanggal_susut63(p.tanggal_mulai,1);
 n:=(extract(year FROM p_period)::int-extract(year FROM first_day)::int)*12+extract(month FROM p_period)::int-extract(month FROM first_day)::int;
 life:=(p.konfigurasi->>'umur_bulan')::int;depreciable:=p.basis-(p.konfigurasi->>'residu')::bigint;bookday:=p_period+19;
 IF n<0 OR n>=life OR p.tanggal_mulai>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date OR bookday>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Belum jatuh tempo atau di luar jadwal buku; tanpa entry';END IF;
 SELECT(payload->'data'->>'efektif')::date INTO cutoff FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,aset_id,aksi)=(t,p_asset,'hentikan');
 IF cutoff IS NOT NULL AND bookday>=cutoff THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode setelah penghentian permanen; tanpa entry';END IF;
 IF EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,aset_id,periode)=(t,p_asset,p_period))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode sudah dibukukan; periksa receipt/jurnal asli';END IF;
 prev:=round(depreciable*n/life)::bigint;nominal:=round(depreciable*(n+1)/life)::bigint-prev;
 IF nominal<=0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Estimasi nol; tidak membuat entry atau jurnal nol';END IF;
 SELECT count(*)INTO expected_count FROM generate_series(0,n-1)x WHERE round(depreciable*(x+1)/life)-round(depreciable*x/life)>0;
 SELECT count(*),coalesce(sum(jumlah),0)INTO actual_count,actual_sum FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset)AND periode<p_period;
 IF(actual_count,actual_sum)IS DISTINCT FROM(expected_count,prev::numeric)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode positif sebelumnya belum direkonsiliasi; posting harus urut';END IF;
 IF EXISTS(SELECT FROM lajur.entry_susut_kandidat e WHERE(e.perusahaan_id,e.aset_id)=(t,p_asset)AND(
  NOT EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.audit_posting ap ON(ap.perusahaan_id,ap.jurnal_id)=(j.perusahaan_id,j.id)WHERE(j.perusahaan_id,j.id,j.tanggal,j.permintaan_id,j.diposting_oleh)=(t,e.jurnal_id,e.tanggal,e.permintaan_id,e.pengguna_id)AND j.draf_id=e.id AND j.revisi_draf=1 AND ap.pengguna_id=e.pengguna_id)
  OR(SELECT count(*)FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id)=(t,e.jurnal_id))<>2
  OR NOT EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)=(t,e.jurnal_id,b->'profil'->>'akun_beban',e.jumlah,0))
  OR NOT EXISTS(SELECT FROM lajur.baris_jurnal z WHERE(z.perusahaan_id,z.jurnal_id,z.akun,z.debit,z.kredit)=(t,e.jurnal_id,b->'profil'->>'akun_akumulasi',0,e.jumlah))
 ))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Rekonsiliasi entry dan jurnal asli tidak sesuai';END IF;
 SELECT coalesce(jsonb_agg(to_jsonb(e)ORDER BY periode),'[]')INTO history FROM lajur.entry_susut_kandidat e WHERE(e.perusahaan_id,e.aset_id)=(t,p_asset);
 SELECT coalesce(jsonb_agg(to_jsonb(x)ORDER BY id),'[]')INTO periods FROM lajur.periode x WHERE perusahaan_id=t AND akhir>=bookday AND awal<=bookday;
 IF jsonb_array_length(periods)<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true OR(periods->0->>'awal')::date>bookday OR(periods->0->>'akhir')::date<bookday THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal20 harus dalam tepat satu periode terbuka; urutan ditahan tanpa menggeser tanggal';END IF;
 RETURN jsonb_build_object('aktor',a,'binding',b,'review',to_jsonb(r),'periode',p_period,'tanggal_buku',bookday,'jumlah',nominal,'akumulasi_sebelum',prev,'nilai_buku_setelah',p.basis-prev-nominal,'periode_buku',periods,'penghentian',cutoff,'history',history);
END $$;

CREATE OR REPLACE FUNCTION lajur.posting_susut_fixture(p_asset uuid,p_period date,p_event uuid,p_key uuid,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;p lajur.rencana_susut_aset_kandidat%ROWTYPE;e lajur.entry_susut_kandidat%ROWTYPE;payload jsonb;snap jsonb;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('sistem');
 IF p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas/fingerprint posting tidak sah';END IF;
 payload:=jsonb_build_object('aset',p_asset,'aksi','posting_susut','periode',p_period,'event',p_event,'fingerprint',p_fp);
 PERFORM lajur._mulai_request_keuangan_aset62(p_key,'posting_susut',payload,p_event);
 SELECT * INTO e FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(e.id,e.pengguna_id,e.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request posting berbeda';END IF;RETURN e.id;
 END IF;
 PERFORM lajur._kontrak_aset62();
 SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p.perolehan_id::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p.perolehan_id)FOR UPDATE;
 PERFORM 1 FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 snap:=lajur.snapshot_susut_posting_kandidat(p_asset,p_period);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber/review/jadwal/jurnal berubah; tinjau ulang';END IF;
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(p_event,t,a,'Penyusutan otomatis Sistem · '||p_asset::text||' · '||p_period::text,
 jsonb_build_array(jsonb_build_object('akun',snap->'binding'->'profil'->>'akun_beban','debit',(snap->>'jumlah')::bigint,'kredit',0),jsonb_build_object('akun',snap->'binding'->'profil'->>'akun_akumulasi','debit',0,'kredit',(snap->>'jumlah')::bigint)));
 PERFORM lajur.posting_draf(p_event,1,(snap->>'tanggal_buku')::date,p_key);
 INSERT INTO lajur.entry_susut_kandidat VALUES(t,p_asset,p_period,p_event,p_key,a,(snap->'review'->>'id')::uuid,p_event,(snap->>'tanggal_buku')::date,(snap->>'jumlah')::bigint,payload,snap,current_timestamp);
 PERFORM lajur._selesai_request_keuangan_aset62(p_key,'posting_susut',payload,p_event);
 RETURN p_event;
END $$;

CREATE OR REPLACE FUNCTION lajur.snapshot_koreksi_susut_kandidat(p_asset uuid,p_source uuid,p_data jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;e lajur.entry_susut_kandidat%ROWTYPE;header jsonb;lines jsonb;history jsonb;periods jsonb;k text;profile jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_data IS NULL OR jsonb_typeof(p_data)<>'object'OR(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM ARRAY['alasan','konfirmasi','referensi','scope']THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field koreksi tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['alasan','konfirmasi','referensi','scope']LOOP
  IF jsonb_typeof(p_data->k)<>'string'OR length(btrim(p_data->>k))NOT BETWEEN 1 AND 240 OR(p_data->>k)~'[[:cntrl:]]'OR(p_data->>k)~U&'[\007F-\009F]'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alasan/referensi koreksi wajib eksplisit';END IF;
 END LOOP;
 IF p_data->>'scope'<>'balik_penuh'OR p_data->>'konfirmasi'<>'ditinjau'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Koreksi belum disahkan; bukan default kebijakan HMU';END IF;
 SELECT * INTO STRICT e FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,aset_id,id)=(t,p_asset,p_source);
 IF EXISTS(SELECT FROM lajur.koreksi_susut_kandidat WHERE(perusahaan_id,asal_id)=(t,e.id))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Entry sudah dibalik; gunakan receipt asli';END IF;
 IF EXISTS(SELECT FROM lajur.entry_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset)AND x.periode>e.periode AND NOT EXISTS(SELECT FROM lajur.koreksi_susut_kandidat r WHERE(r.perusahaan_id,r.asal_id)=(t,x.id)))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Balik periode aktif paling akhir dahulu; tanpa mengubah histori';END IF;
 profile:=e.snapshot->'binding'->'profil';
 SELECT to_jsonb(j)INTO STRICT header FROM lajur.jurnal j WHERE(j.perusahaan_id,j.id,j.tanggal,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf)=(t,e.id,e.tanggal,e.permintaan_id,e.pengguna_id,e.id,1)
 AND EXISTS(SELECT FROM lajur.audit_posting ap WHERE(ap.perusahaan_id,ap.jurnal_id,ap.pengguna_id)=(t,j.id,e.pengguna_id));
 SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit)ORDER BY urutan)INTO lines FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,e.jurnal_id);
 IF jsonb_array_length(lines)IS DISTINCT FROM 2 OR NOT EXISTS(SELECT FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id,akun,debit,kredit)=(t,e.id,profile->>'akun_beban',e.jumlah,0))
 OR NOT EXISTS(SELECT FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id,akun,debit,kredit)=(t,e.id,profile->>'akun_akumulasi',0,e.jumlah))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal sumber tidak sesuai entry; rekonsiliasi dahulu';END IF;
 SELECT coalesce(jsonb_agg(to_jsonb(p)ORDER BY id),'[]')INTO periods FROM lajur.periode p WHERE perusahaan_id=t AND akhir>=e.tanggal AND awal<=e.tanggal;
 IF jsonb_array_length(periods)<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true OR(periods->0->>'awal')::date>e.tanggal OR(periods->0->>'akhir')::date<e.tanggal THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode asal tertutup/tidak tunggal; jangan geser tanggal pembalik';END IF;
 SELECT coalesce(jsonb_agg(to_jsonb(r)ORDER BY waktu,id),'[]')INTO history FROM lajur.koreksi_susut_kandidat r WHERE(perusahaan_id,aset_id)=(t,p_asset);
 RETURN jsonb_build_object('aktor',a,'entry',to_jsonb(e),'header',header,'baris',lines,'data',p_data,'periode',periods,'history',history);
END $$;

-- Activation is one human action. The immutable review records that action;
-- it is not a recurring Finance approval or a monthly prerequisite.
CREATE OR REPLACE FUNCTION lajur.simpan_rencana_susut62(p_asset uuid,p_event uuid,p_key uuid,p_action text,p_data jsonb)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;review_key uuid;review_event uuid;job uuid;first_day date;snap jsonb;answer uuid;BEGIN
 PERFORM lajur._kontrak_aset62();
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 IF p_asset IS NULL OR p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_action IS NULL OR p_action NOT IN('mulai','hentikan')THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas aktivasi tidak sah';END IF;
 review_key:=md5('aset63/activation/request/'||t::text||'/'||p_asset::text)::uuid;
 review_event:=md5('aset63/activation/review/'||t::text||'/'||p_asset::text)::uuid;
 job:=md5('aset63/activation/job/'||t::text||'/'||p_asset::text)::uuid;
 IF p_key IN(review_key,review_event,job)OR p_event IN(review_key,review_event,job)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas aktivasi bertabrakan';END IF;
 PERFORM lajur._kunci_request_aset62(t,CASE WHEN p_action='mulai'THEN ARRAY[p_key,review_key]ELSE ARRAY[p_key]END);
 -- Known replay is validated by the original writer before inspecting today's clock.
 IF p_action='mulai'AND NOT EXISTS(SELECT FROM lajur.request_aset_kandidat r WHERE(r.perusahaan_id,r.permintaan_id)=(t,p_key))THEN
  first_day:=lajur.tanggal_susut63((p_data->>'mulai')::date,1);
  IF first_day<(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aktivasi mencakup tanggal20 sebelum hari aktivasi. Periode lampau ditahan; kebijakan pembukuan susulan belum ditetapkan';END IF;
 END IF;
 answer:=lajur.simpan_rencana_susut_kandidat(p_asset,p_event,p_key,p_action,p_data);
 IF p_action='mulai'AND NOT EXISTS(SELECT FROM lajur.jadwal_susut63 j WHERE(j.perusahaan_id,j.aset_id)=(t,p_asset))THEN
  first_day:=lajur.tanggal_susut63((p_data->>'mulai')::date,1);
  snap:=lajur.snapshot_review_susut_kandidat(p_asset);
  PERFORM lajur.review_susut_fixture(p_asset,review_event,review_key,jsonb_build_object(
   'alasan',p_data->>'alasan','referensi','Aktivasi penyusutan oleh pengguna',
   'fingerprint',snap->>'fingerprint','revisi',snap->>'revisi',
   'kebijakan','garis_lurus_bulan_penuh','konfirmasi_tanggal','ditinjau','konfirmasi_aktivasi','ditinjau'));
  INSERT INTO lajur.jadwal_susut63(perusahaan_id,aset_id,id,versi,rencana_id,review_id,diaktifkan_oleh,aturan,hari,pertama,jumlah_bulan)
  VALUES(t,p_asset,job,1,p_event,review_event,a,'tanggal20_bulan_berjalan_v1',20,first_day,(p_data->>'umur_bulan')::integer);
 END IF;
 RETURN answer;
END $$;

-- Human UI can view status/forecast and make audited corrections, but cannot
-- perform the normal monthly writer or create a separate approval chain.
REVOKE ALL ON FUNCTION lajur.review_susut62(uuid,uuid,uuid,jsonb),lajur.posting_susut62(uuid,date,uuid,uuid,text)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._hasil_susut63(t uuid,p_event uuid)RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('jenis',CASE WHEN e.jenis='ulang'THEN'sudah'ELSE e.jenis END,'id',e.id,'jurnal',e.jurnal_id,
  'ordinal',e.ordinal,'tanggal',e.tanggal,'alasan',e.alasan,'jumlah',e.jumlah)
 FROM lajur.pelaksanaan_susut63 e WHERE(e.perusahaan_id,e.id)=(t,p_event)
$$;
REVOKE ALL ON FUNCTION lajur._hasil_susut63(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.jalankan_susut_aset62(p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;j lajur.jadwal_susut63%ROWTYPE;p lajur.rencana_susut_aset_kandidat%ROWTYPE;
 e lajur.pelaksanaan_susut63%ROWTYPE;posted lajur.entry_susut_kandidat%ROWTYPE;
 attempt uuid:=gen_random_uuid();event_id uuid;post_key uuid;period_day date;bookday date;cutoff date;n integer;
 payload jsonb;snap jsonb;binding jsonb;fp text;state text:='berhasil';reason text:='';amount bigint:=0;
 journal uuid;depreciable numeric;prior_amount bigint;activation lajur.review_susut_posting_kandidat%ROWTYPE;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 PERFORM lajur._kontrak_aset62();
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_susut63('sistem')k;
 IF p_akar IS NULL OR p_key IS NULL OR p_versi IS DISTINCT FROM 1 OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 1200 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas pelaksanaan penyusutan tidak sah';END IF;
 SELECT * INTO j FROM lajur.jadwal_susut63 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar);
 IF j.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Jadwal penyusutan perusahaan tidak tersedia';END IF;
 SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar);
 bookday:=lajur.tanggal_susut63(p.tanggal_mulai,p_ordinal);period_day:=date_trunc('month',bookday)::date;
 event_id:=lajur._identitas_susut63(t,p_akar,period_day,'jurnal');post_key:=lajur._identitas_susut63(t,p_akar,period_day,'posting');
 IF p_key IN(event_id,post_key,p_akar,j.id)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci percobaan harus terpisah dari kejadian buku';END IF;
 PERFORM lajur._kunci_request_aset62(t,ARRAY[p_key,post_key]);
 SELECT * INTO e FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.permintaan_id)=(t,p_key);
 IF e.id IS NOT NULL THEN
  IF(e.aset_id,e.versi,e.ordinal,e.pengguna_id,e.prinsipal,e.prinsipal_oid)IS DISTINCT FROM(p_akar,p_versi,p_ordinal,a,session_user::name,role_id)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci pelaksanaan sudah digunakan dengan data berbeda';END IF;
  RETURN lajur._hasil_susut63(t,e.id);
 END IF;
 -- Attempts occupy the existing global namespace as nonfinancial schedule
 -- receipts. Only the later canonical posting receipt requires journal evidence.
 PERFORM lajur.kunci_request_biaya(t,ARRAY[p_key]);PERFORM lajur.cek_request_baru_biaya(t,p_key);
 PERFORM pg_advisory_xact_lock_shared(7146097,hashtext(t::text));
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p.perolehan_id::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.id)=(t,p.perolehan_id)FOR UPDATE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 SELECT * INTO e FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id,x.ordinal)=(t,p_akar,p_ordinal)AND x.jenis IN('berhasil','nol');
 IF e.id IS NOT NULL THEN
  state:='ulang';journal:=e.jurnal_id;amount:=e.jumlah;
 ELSE
  SELECT coalesce(max(x.ordinal),0)+1 INTO n FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar)AND x.jenis IN('berhasil','nol');
  IF(j.versi,n)IS DISTINCT FROM(p_versi,p_ordinal)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Urutan penyusutan berubah; pilih ulang tanpa melewati periode';END IF;
  IF p_ordinal>j.jumlah_bulan THEN RETURN jsonb_build_object('jenis','selesai','jurnal',NULL);END IF;
  IF bookday>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN RETURN jsonb_build_object('jenis','belum_jatuh_tempo','jurnal',NULL,'tanggal',bookday);END IF;
  SELECT(x.payload->'data'->>'efektif')::date INTO cutoff FROM lajur.audit_rencana_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id,x.aksi)=(t,p_akar,'hentikan');
  IF cutoff IS NOT NULL AND bookday>=cutoff THEN RETURN jsonb_build_object('jenis','dihentikan','jurnal',NULL,'tanggal',bookday);END IF;
  IF EXISTS(SELECT FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id,x.ordinal,x.jenis)=(t,p_akar,p_ordinal,'gagal')AND x.waktu>clock_timestamp()-interval'5 minutes')THEN
  RETURN jsonb_build_object('jenis','menunggu_ulang','jurnal',NULL,'tanggal',bookday);END IF;
  BEGIN
   IF EXISTS(SELECT FROM lajur.koreksi_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar))THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada pembalik penyusutan; otomatisasi tertahan untuk koreksi rencana';END IF;
   -- Lock shared account/period configuration before final validation and posting.
   PERFORM 1 FROM lajur.aset_register x WHERE(x.perusahaan_id,x.id)=(t,p_akar)FOR SHARE;
   PERFORM 1 FROM lajur.rekening x WHERE x.perusahaan_id=t ORDER BY x.kode FOR SHARE;
   PERFORM 1 FROM lajur.periode x WHERE x.perusahaan_id=t ORDER BY x.id FOR SHARE;
   binding:=lajur.binding_susut_posting_kandidat(p_akar);
   SELECT * INTO STRICT activation FROM lajur.review_susut_posting_kandidat x WHERE(x.perusahaan_id,x.aset_id,x.id)=(t,p_akar,j.review_id);
   IF activation.binding IS DISTINCT FROM binding OR(j.rencana_id,j.pertama,j.jumlah_bulan)IS DISTINCT FROM(p.id,lajur.tanggal_susut63(p.tanggal_mulai,1),(p.konfigurasi->>'umur_bulan')::integer)THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aktivasi atau sumber berubah; otomatisasi tertahan';END IF;
   IF(SELECT count(*)=1 AND bool_and(x.terbuka)FROM lajur.periode x WHERE x.perusahaan_id=t AND x.awal<=bookday AND x.akhir>=bookday)IS NOT TRUE THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode tanggal20 tertutup atau tidak tersedia; urutan tetap, tanggal tidak digeser';END IF;
   depreciable:=p.basis-(p.konfigurasi->>'residu')::bigint;
   prior_amount:=round(depreciable*(p_ordinal-1)/j.jumlah_bulan)::bigint;
   amount:=round(depreciable*p_ordinal/j.jumlah_bulan)::bigint-prior_amount;
   IF(SELECT coalesce(sum(x.jumlah),0)FROM lajur.entry_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_akar))IS DISTINCT FROM prior_amount THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akumulasi penyusutan dan urutan tidak cocok';END IF;
   IF amount=0 THEN
    state:='nol';
   ELSE
    snap:=lajur.snapshot_susut_posting_kandidat(p_akar,period_day);
    fp:=encode(sha256(convert_to(snap::text,'UTF8')),'hex');
    journal:=lajur.posting_susut_fixture(p_akar,period_day,event_id,post_key,fp);
    IF journal IS DISTINCT FROM event_id THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas jurnal otomatis berbeda';END IF;
   END IF;
  EXCEPTION WHEN SQLSTATE'P0003'THEN
   GET STACKED DIAGNOSTICS reason=MESSAGE_TEXT;state:='gagal';reason:=left(reason,240);journal:=NULL;amount:=0;snap:=NULL;
  END;
 END IF;
 payload:=jsonb_build_object('aset',p_akar,'jadwal',j.id,'versi',p_versi,'ordinal',p_ordinal,'asal','sistem','aturan',j.aturan,'tanggal',bookday);
 INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id)VALUES(t,p_key,a,'penyusutan',payload,attempt);
 INSERT INTO lajur.pelaksanaan_susut63(perusahaan_id,id,aset_id,jadwal_id,versi,ordinal,tanggal,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,jenis,alasan,jurnal_id,jumlah,snapshot)
 VALUES(t,attempt,p_akar,j.id,p_versi,p_ordinal,bookday,p_key,a,session_user,role_id,state,reason,journal,amount,
  payload||jsonb_build_object('pelaksana','Sistem perusahaan','prinsipal',session_user,'prinsipal_oid',role_id,'aktivasi',to_jsonb(j),'perhitungan',snap));
 RETURN lajur._hasil_susut63(t,attempt);
END $$;

CREATE FUNCTION lajur.aset_susut_jatuh_tempo62(p_batas integer,p_kecuali uuid[])RETURNS SETOF jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;BEGIN
 PERFORM lajur._kontrak_aset62();SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('sistem')k;
 IF p_batas IS NULL OR p_batas NOT BETWEEN 1 AND 10 OR p_kecuali IS NULL OR cardinality(p_kecuali)>100 OR array_position(p_kecuali,NULL)IS NOT NULL THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Batas antrean penyusutan tidak sah';END IF;
 RETURN QUERY WITH pending AS(
  SELECT j.*,(SELECT coalesce(max(e.ordinal),0)+1 FROM lajur.pelaksanaan_susut63 e
   WHERE(e.perusahaan_id,e.aset_id)=(t,j.aset_id)AND e.jenis IN('berhasil','nol'))ke,
   (SELECT max(e.waktu)FROM lajur.pelaksanaan_susut63 e WHERE(e.perusahaan_id,e.aset_id)=(t,j.aset_id))last_attempt,
   (SELECT(a.payload->'data'->>'efektif')::date FROM lajur.audit_rencana_susut_kandidat a WHERE(a.perusahaan_id,a.aset_id,a.aksi)=(t,j.aset_id,'hentikan'))cutoff
  FROM lajur.jadwal_susut63 j WHERE j.perusahaan_id=t AND NOT(j.aset_id=ANY(p_kecuali))
   AND NOT EXISTS(SELECT FROM lajur.koreksi_susut_kandidat c WHERE(c.perusahaan_id,c.aset_id)=(t,j.aset_id))
 ),due AS(SELECT j.*,(j.pertama+make_interval(months=>j.ke-1))::date due_day FROM pending j)
 SELECT jsonb_build_object('akar',j.aset_id,'versi',j.versi,'ordinal',j.ke,'tanggal',j.due_day)
 FROM due j WHERE j.ke<=j.jumlah_bulan AND j.due_day<=(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date
 AND(j.cutoff IS NULL OR j.due_day<j.cutoff)
 AND NOT EXISTS(SELECT FROM lajur.pelaksanaan_susut63 e WHERE(e.perusahaan_id,e.aset_id,e.ordinal,e.jenis)=(t,j.aset_id,j.ke,'gagal')AND e.waktu>clock_timestamp()-interval'5 minutes')
 ORDER BY j.last_attempt ASC NULLS FIRST,j.due_day,j.aset_id LIMIT p_batas;
END $$;

CREATE FUNCTION lajur.status_susut_aset63(p_asset uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;j lajur.jadwal_susut63%ROWTYPE;ke integer;hari date;cutoff date;last_attempt jsonb;state text;BEGIN
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 IF NOT EXISTS(SELECT FROM lajur.aset_register x WHERE(x.perusahaan_id,x.id)=(t,p_asset))THEN RAISE NO_DATA_FOUND;END IF;
 SELECT * INTO j FROM lajur.jadwal_susut63 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset);
 IF j.id IS NULL THEN RETURN jsonb_build_object('status','belum_aktif','pelaksana','Sistem perusahaan','hari',20,'aturan','tanggal20_bulan_berjalan_v1');END IF;
 SELECT coalesce(max(x.ordinal),0)+1 INTO ke FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset)AND x.jenis IN('berhasil','nol');
 hari:=(j.pertama+make_interval(months=>ke-1))::date;
 SELECT(x.payload->'data'->>'efektif')::date INTO cutoff FROM lajur.audit_rencana_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id,x.aksi)=(t,p_asset,'hentikan');
 SELECT to_jsonb(x)INTO last_attempt FROM lajur.pelaksanaan_susut63 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset)ORDER BY x.waktu DESC,x.id DESC LIMIT 1;
 state:=CASE WHEN EXISTS(SELECT FROM lajur.koreksi_susut_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset))THEN'perlu_koreksi'
 WHEN ke>j.jumlah_bulan THEN'selesai'WHEN cutoff IS NOT NULL AND hari>=cutoff THEN'dihentikan'
 WHEN last_attempt->>'jenis'='gagal'AND(last_attempt->>'ordinal')::integer=ke THEN'tertahan'ELSE'aktif'END;
 RETURN jsonb_build_object('status',state,'jadwal',to_jsonb(j),'ordinal_berikutnya',ke,'tanggal_berikutnya',CASE WHEN state IN('selesai','dihentikan')THEN NULL ELSE hari END,
  'pelaksanaan_terakhir',last_attempt,'penghentian',cutoff,'pelaksana','Sistem perusahaan',
  'worker',(SELECT to_jsonb(x)FROM lajur.kesehatan_aset63 x WHERE x.perusahaan_id=t));
END $$;

CREATE FUNCTION lajur.catat_kesehatan_aset62(p_perusahaan uuid,p_mesin text,p_status text,p_alasan text)RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 IF session_user<>'lajur_pilot_identity'OR p_mesin IS DISTINCT FROM'aset62'OR p_perusahaan IS NULL
 OR p_status IS NULL OR p_status NOT IN('siap','gangguan')OR p_alasan IS NULL OR p_alasan NOT IN('','transport','konfigurasi','metadata')
 OR(p_status='siap')IS DISTINCT FROM(p_alasan='')OR NOT EXISTS(SELECT FROM lajur.eksekutor_perusahaan41 x WHERE x.perusahaan_id=p_perusahaan)THEN
 RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Status worker aset tidak sah';END IF;
 INSERT INTO lajur.kesehatan_aset63(perusahaan_id,status,alasan,diperiksa_pada)VALUES(p_perusahaan,p_status,p_alasan,clock_timestamp())
 ON CONFLICT(perusahaan_id)DO UPDATE SET status=excluded.status,alasan=excluded.alasan,diperiksa_pada=excluded.diperiksa_pada;
END $$;
REVOKE ALL ON FUNCTION lajur.jalankan_susut_aset62(uuid,integer,integer,uuid),lajur.aset_susut_jatuh_tempo62(integer,uuid[]),lajur.status_susut_aset63(uuid),lajur.catat_kesehatan_aset62(uuid,text,text,text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.jalankan_susut_aset62(uuid,integer,integer,uuid),lajur.aset_susut_jatuh_tempo62(integer,uuid[])TO lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.status_susut_aset63(uuid)TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.catat_kesehatan_aset62(uuid,text,text,text)TO lajur_pilot_identity;
