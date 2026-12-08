-- ISOLATED SYNTHETIC CANDIDATE ONLY; no production migration/role grants.
-- Settlement contract proposal for Purchasing owner; canonical ledger is reused.
CREATE TABLE lajur.profil_nonstok_kandidat(
 perusahaan_id uuid PRIMARY KEY REFERENCES lajur.perusahaan(id),
 akun_aset text NOT NULL,akun_dp text NOT NULL,akun_utang text NOT NULL,
 scope text NOT NULL CHECK(scope='fixture_pokok_terpisah'),referensi text NOT NULL CHECK(length(referensi)>0),
 FOREIGN KEY(perusahaan_id,akun_aset)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_dp)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_utang)REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(akun_aset<>akun_dp AND akun_aset<>akun_utang AND akun_dp<>akun_utang)
);
CREATE TABLE lajur.perolehan_nonstok_kandidat(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,aset_id uuid NOT NULL,pemasok_id uuid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('pesanan','langsung')),tanggal_pesanan date,referensi text NOT NULL,
 mata_uang text NOT NULL CHECK(mata_uang='IDR'),nomor_tagihan text,tanggal_tagihan date,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,aset_id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pemasok_id)REFERENCES lajur.kontak(perusahaan_id,id),
 CHECK((jenis='pesanan' AND tanggal_pesanan IS NOT NULL) OR(jenis='langsung' AND tanggal_pesanan IS NULL)),
 CHECK((nomor_tagihan IS NULL)=(tanggal_tagihan IS NULL)),
 CHECK(length(referensi) BETWEEN 1 AND 240)
);
CREATE UNIQUE INDEX nomor_invoice_nonstok_kandidat ON lajur.perolehan_nonstok_kandidat(perusahaan_id,pemasok_id,lower(nomor_tagihan))WHERE nomor_tagihan IS NOT NULL;
CREATE TABLE lajur.event_nonstok_kandidat(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,perolehan_id uuid NOT NULL,permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),jenis text NOT NULL CHECK(jenis IN('buat','dp','akui','alokasi','bayar','balik')),
 asal_id uuid,dp_id uuid,tanggal date,jumlah bigint NOT NULL CHECK(jumlah BETWEEN 0 AND 100000000000000),
 bisnis text NOT NULL CHECK(length(bisnis) BETWEEN 1 AND 240),jurnal_id uuid,payload jsonb NOT NULL,snapshot jsonb NOT NULL,
 waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,asal_id),UNIQUE(perusahaan_id,jenis,bisnis),
 FOREIGN KEY(perusahaan_id,perolehan_id)REFERENCES lajur.perolehan_nonstok_kandidat(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.event_nonstok_kandidat(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,dp_id)REFERENCES lajur.event_nonstok_kandidat(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK((jenis='buat' AND jurnal_id IS NULL AND jumlah=0 AND tanggal IS NULL) OR(jenis<>'buat' AND jurnal_id=id AND jumlah>0 AND tanggal IS NOT NULL)),
 CHECK((jenis='balik')=(asal_id IS NOT NULL)),CHECK((jenis='alokasi')=(dp_id IS NOT NULL)),CHECK(id<>permintaan_id)
);
DO $$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['profil_nonstok_kandidat','perolehan_nonstok_kandidat','event_nonstok_kandidat']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC',n);
 END LOOP;
 FOREACH n IN ARRAY ARRAY['profil_nonstok_kandidat','event_nonstok_kandidat']LOOP
  EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
 END LOOP;
END $$;

CREATE FUNCTION lajur._konteks_nonstok_kandidat()RETURNS TABLE(pengguna_id uuid,perusahaan_id uuid)
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT k.pengguna_id,k.perusahaan_id FROM lajur.konteks()k JOIN lajur.pengguna u ON u.id=k.pengguna_id
 WHERE coalesce(to_jsonb(u)->>'jenis_subjek','manusia')='manusia'
$$;
CREATE FUNCTION lajur.buat_perolehan_nonstok_kandidat(p_id uuid,p_key uuid,p_aset uuid,p_pemasok uuid,p_jenis text,p_hari date,p_ref text,p_currency text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;r lajur.event_nonstok_kandidat%ROWTYPE;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_id IS NULL OR p_key IS NULL OR p_id=p_key OR p_aset IS NULL OR p_pemasok IS NULL
 OR p_jenis IS NULL OR p_jenis NOT IN('pesanan','langsung') OR p_currency IS DISTINCT FROM 'IDR'
 OR p_ref IS NULL OR length(btrim(p_ref)) NOT BETWEEN 1 AND 240 OR p_ref~'[[:cntrl:]]'
 OR(p_jenis='pesanan' AND(p_hari IS NULL OR NOT isfinite(p_hari) OR p_hari>CURRENT_DATE))OR(p_jenis='langsung' AND p_hari IS NOT NULL)
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa lingkup satu aset satu pemasok IDR dan dokumen komersial';END IF;
 payload:=jsonb_build_object('perolehan',p_id,'aset',p_aset,'pemasok',p_pemasok,'jenis',p_jenis,'tanggal',p_hari,'referensi',p_ref,'mata_uang',p_currency);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'perolehan',payload,p_id);
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/request/'||t::text||'/'||p_key::text,0));
 SELECT * INTO r FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.pengguna_id,r.payload) IS DISTINCT FROM(a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request berbeda';END IF;RETURN r.perolehan_id;
 END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p_id::text,0));
 PERFORM 1 FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_aset)FOR SHARE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,p_pemasok)AND aktif AND 'pemasok'=ANY(tipe)FOR SHARE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 INSERT INTO lajur.perolehan_nonstok_kandidat VALUES(t,p_id,p_aset,p_pemasok,p_jenis,p_hari,p_ref,p_currency,NULL,NULL);
 INSERT INTO lajur.event_nonstok_kandidat(perusahaan_id,id,perolehan_id,permintaan_id,pengguna_id,jenis,jumlah,bisnis,payload,snapshot)
 VALUES(t,p_id,p_id,p_key,a,'buat',0,p_id::text,payload,payload);
 RETURN p_id;
END $$;

CREATE FUNCTION lajur.saldo_nonstok_kandidat(p_id uuid)RETURNS jsonb LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 WITH e AS(SELECT x.* FROM lajur.event_nonstok_kandidat x WHERE x.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND x.perolehan_id=p_id
 AND x.jenis NOT IN('buat','balik')AND NOT EXISTS(SELECT FROM lajur.event_nonstok_kandidat z WHERE(z.perusahaan_id,z.asal_id)=(x.perusahaan_id,x.id)))
 SELECT jsonb_build_object('dp',coalesce(sum(jumlah)FILTER(WHERE jenis='dp'),0)-coalesce(sum(jumlah)FILTER(WHERE jenis='alokasi'),0),
 'utang',coalesce(sum(jumlah)FILTER(WHERE jenis='akui'),0)-coalesce(sum(jumlah)FILTER(WHERE jenis IN('alokasi','bayar')),0),
 'aset',coalesce(sum(jumlah)FILTER(WHERE jenis='akui'),0),
 'kas_keluar',coalesce(sum(jumlah)FILTER(WHERE jenis IN('dp','bayar')),0),
 'akui_aktif',count(*)FILTER(WHERE jenis='akui'),'pemakaian_aktif',count(*)FILTER(WHERE jenis IN('alokasi','bayar')))FROM e
$$;

CREATE FUNCTION lajur.snapshot_nonstok_kandidat(p_id uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h lajur.perolehan_nonstok_kandidat%ROWTYPE;asset lajur.aset_register%ROWTYPE;
 profile lajur.profil_nonstok_kandidat%ROWTYPE;src lajur.event_nonstok_kandidat%ROWTYPE;dp_src lajur.event_nonstok_kandidat%ROWTYPE;used_dp numeric;
 balance jsonb;periods jsonb;history jsonb;hari date;nominal bigint;cash text;business text;debit text;credit text;allowed text[];k text;invoice_day date;proof jsonb;control_day date;blocked boolean;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 SELECT * INTO h FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id);
 IF h.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 SELECT * INTO STRICT asset FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,h.aset_id);
 SELECT * INTO profile FROM lajur.profil_nonstok_kandidat WHERE perusahaan_id=t;
 IF profile.perusahaan_id IS NULL OR profile.scope<>'fixture_pokok_terpisah' THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan dan lingkup pokok sintetis belum tersedia; bukan bebas PPN';END IF;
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
  IF src.jenis='akui'AND((balance->>'pemakaian_aktif')::int>0 OR asset.tanggal_mulai IS NOT NULL)THEN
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
  IF asset.tanggal_tiba IS NULL OR asset.tanggal_mulai IS NOT NULL OR(balance->>'akui_aktif')::int<>0 THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Butuh bukti aset diterima/dikuasai dan belum ada pengakuan aktif';END IF;
  proof:=lajur.bukti_aktif_aset_kandidat(p_id,(p_data->>'penerimaan_id')::uuid);
  IF proof IS NULL OR proof->'audit'->>'status'IS DISTINCT FROM 'diterima'
   OR proof->'audit'->'payload'->'data'->>'penguasaan'IS DISTINCT FROM 'terverifikasi_skenario'
   OR(proof->'bukti'->>'aset_id')::uuid IS DISTINCT FROM h.aset_id OR(proof->'bukti'->>'pemasok_id')::uuid IS DISTINCT FROM h.pemasok_id THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Butuh bukti serah terima diterima dan penguasaan terverifikasi; tanggal tiba saja tidak cukup';END IF;
  control_day:=(proof->'audit'->'payload'->'data'->>'tanggal_penguasaan')::date;
  IF control_day IS NULL OR hari<control_day THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal pengakuan harus eksplisit dan tidak mendahului penguasaan pada skenario';END IF;
  IF p_data->>'scope_pajak' IS DISTINCT FROM 'fixture_pokok_terpisah' OR p_data->>'bunga' IS DISTINCT FROM '0' OR p_data->>'biaya' IS DISTINCT FROM '0' THEN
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
  IF NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,k)AND r.aktif AND r.kategori='aset'AND r.saldo_normal='debit'
   AND NOT lajur.akun_biaya_terutang_sesuai(t,k,'kas')AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(t,k)AND z.aktif))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan aset/uang muka tidak sesuai';END IF;
 END LOOP;
 SELECT coalesce(jsonb_agg(jsonb_build_array(id,jenis,asal_id,jumlah,tanggal,payload,snapshot)ORDER BY waktu,id),'[]')INTO history
 FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,perolehan_id)=(t,p_id);
 RETURN jsonb_build_object('perusahaan',t,'aktor',a,'perolehan',to_jsonb(h),'aset',to_jsonb(asset),'profil',to_jsonb(profile),
 'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,'tanggal',hari,'jumlah',nominal,'bisnis',business,'debit',debit,'kredit',credit,
 'penerimaan',proof,'saldo',balance,'sumber_dp',to_jsonb(dp_src),'periode',periods,'histori',encode(sha256(convert_to(history::text,'UTF8')),'hex'));
END $$;

CREATE FUNCTION lajur.simpan_nonstok_kandidat(p_id uuid,p_event uuid,p_key uuid,p_aksi text,p_data jsonb,p_asal uuid,p_fp text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;snap jsonb;r lajur.event_nonstok_kandidat%ROWTYPE;src lajur.event_nonstok_kandidat%ROWTYPE;profile lajur.profil_nonstok_kandidat%ROWTYPE;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_key IS NULL OR p_event IS NULL OR p_event=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Request dan fingerprint wajib';END IF;
 payload:=jsonb_build_object('perolehan',p_id,'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,'fingerprint',p_fp);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'nonstok',payload,p_event);
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/request/'||t::text||'/'||p_key::text,0));
 SELECT * INTO r FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.pengguna_id,r.payload)IS DISTINCT FROM(a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai untuk isian lain';END IF;
  RETURN r.id;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed' THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Posting baru memerlukan READ COMMITTED; snapshot lama ditolak';
 END IF;
 IF to_regclass('lajur.antrean_nomor_jurnal37')IS NOT NULL THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Adapter sumber/penomoran aset ke ledger lengkap belum disahkan; posting ditahan';
 END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p_id::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p_id)FOR UPDATE;
 IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 -- Lock the same source/master/account/period objects used in snapshot and canonical posting.
 PERFORM 1 FROM lajur.aset_register a JOIN lajur.perolehan_nonstok_kandidat h ON(h.perusahaan_id,h.aset_id)=(a.perusahaan_id,a.id)
 WHERE(h.perusahaan_id,h.id)=(t,p_id)FOR SHARE OF a;
 PERFORM 1 FROM lajur.profil_nonstok_kandidat WHERE perusahaan_id=t FOR SHARE;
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
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur._konteks_nonstok_kandidat(),lajur.buat_perolehan_nonstok_kandidat(uuid,uuid,uuid,uuid,text,date,text,text),
 lajur.saldo_nonstok_kandidat(uuid),lajur.snapshot_nonstok_kandidat(uuid,uuid,text,jsonb,uuid),lajur.simpan_nonstok_kandidat(uuid,uuid,uuid,text,jsonb,uuid,text)FROM PUBLIC;
