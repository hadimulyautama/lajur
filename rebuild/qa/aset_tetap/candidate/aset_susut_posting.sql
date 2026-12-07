-- ISOLATED DISPOSABLE FIXTURE ONLY. Reuses existing canonical posting_draf;
-- no changes to shared ledger, numbering, operator, registry or hosted grants.
CREATE TABLE lajur.profil_susut_posting_kandidat(
 perusahaan_id uuid PRIMARY KEY REFERENCES lajur.perusahaan(id),akun_beban text NOT NULL,akun_akumulasi text NOT NULL,
 scope text NOT NULL,referensi text NOT NULL CHECK(length(referensi)>0),CHECK(akun_beban<>akun_akumulasi),
 FOREIGN KEY(perusahaan_id,akun_beban)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_akumulasi)REFERENCES lajur.rekening(perusahaan_id,kode)
);
CREATE TABLE lajur.review_susut_posting_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi>0),
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),payload jsonb NOT NULL,binding jsonb NOT NULL,
 waktu timestamptz NOT NULL DEFAULT current_timestamp,PRIMARY KEY(perusahaan_id,id),
 UNIQUE(perusahaan_id,aset_id,revisi),UNIQUE(perusahaan_id,aset_id,id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.rencana_susut_aset_kandidat(perusahaan_id,aset_id)
);
CREATE TABLE lajur.entry_susut_kandidat(
 perusahaan_id uuid NOT NULL,aset_id uuid NOT NULL,periode date NOT NULL,id uuid NOT NULL,permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),review_id uuid NOT NULL,jurnal_id uuid NOT NULL,
 tanggal date NOT NULL,jumlah bigint NOT NULL CHECK(jumlah>0),payload jsonb NOT NULL,snapshot jsonb NOT NULL,
 waktu timestamptz NOT NULL DEFAULT current_timestamp,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,aset_id,periode),UNIQUE(perusahaan_id,permintaan_id),
 CHECK(jurnal_id=id AND id<>permintaan_id),CHECK(isfinite(periode)AND extract(day FROM periode)=1),CHECK(tanggal=(periode+interval'1 month'-interval'1 day')::date),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.rencana_susut_aset_kandidat(perusahaan_id,aset_id),
 FOREIGN KEY(perusahaan_id,aset_id,review_id)REFERENCES lajur.review_susut_posting_kandidat(perusahaan_id,aset_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id)
);
DO $$DECLARE n text;BEGIN FOREACH n IN ARRAY ARRAY['profil_susut_posting_kandidat','review_susut_posting_kandidat','entry_susut_kandidat']LOOP
 EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
 EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
 EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
 EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC',n);
END LOOP;END $$;

CREATE FUNCTION lajur.binding_susut_posting_kandidat(p_asset uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;p lajur.rencana_susut_aset_kandidat%ROWTYPE;s lajur.event_nonstok_kandidat%ROWTYPE;
 asset lajur.aset_register%ROWTYPE;profile lajur.profil_susut_posting_kandidat%ROWTYPE;activation jsonb;proof jsonb;source_gl jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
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
 SELECT * INTO profile FROM lajur.profil_susut_posting_kandidat WHERE perusahaan_id=t;
 IF profile.perusahaan_id IS NULL OR profile.scope<>'fixture_garis_lurus_bulan_penuh'THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kebijakan/akun belum ditetapkan; bukan default HMU';END IF;
 IF NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode,r.kategori,r.saldo_normal)=(t,profile.akun_beban,'beban','debit')AND r.aktif
 AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(t,r.kode)AND z.aktif))OR NOT EXISTS(
 SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode,r.kategori,r.saldo_normal)=(t,profile.akun_akumulasi,'aset','kredit')AND r.aktif
 AND NOT EXISTS(SELECT FROM lajur.rekening z WHERE(z.perusahaan_id,z.induk_kode)=(t,r.kode)AND z.aktif))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan beban/akumulasi aktif dan leaf diperlukan';END IF;
 SELECT to_jsonb(x)INTO STRICT activation FROM lajur.audit_rencana_susut_kandidat x WHERE(perusahaan_id,aset_id,aksi)=(t,p_asset,'mulai');
 SELECT jsonb_build_object('header',to_jsonb(j),'baris',(SELECT jsonb_agg(to_jsonb(b)ORDER BY urutan)FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,j.id)))INTO STRICT source_gl FROM lajur.jurnal j WHERE(j.perusahaan_id,j.id)=(t,s.jurnal_id);
 RETURN jsonb_build_object('plan',to_jsonb(p),'aset',jsonb_build_object('mode',asset.mode,'tanggal_tiba',asset.tanggal_tiba,'tanggal_siap',asset.tanggal_siap),'sumber',to_jsonb(s),'bukti',proof,'profil',to_jsonb(profile),'aktivasi_manual',activation,'jurnal_pengakuan',source_gl);
END $$;

CREATE FUNCTION lajur.snapshot_review_susut_kandidat(p_asset uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;b jsonb;rev int;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_nonstok_kandidat();
 b:=lajur.binding_susut_posting_kandidat(p_asset);
 SELECT coalesce(max(revisi),0)INTO rev FROM lajur.review_susut_posting_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 RETURN jsonb_build_object('binding',b,'fingerprint',encode(sha256(convert_to(b::text,'UTF8')),'hex'),'revisi',rev);
END $$;
REVOKE ALL ON FUNCTION lajur.snapshot_review_susut_kandidat(uuid)FROM PUBLIC;

CREATE FUNCTION lajur.review_susut_fixture(p_asset uuid,p_event uuid,p_key uuid,p_data jsonb)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;r lajur.review_susut_posting_kandidat%ROWTYPE;p lajur.rencana_susut_aset_kandidat%ROWTYPE;b jsonb;rev integer;k text;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_data IS NULL OR jsonb_typeof(p_data)<>'object'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Request review tidak sah';END IF;
 payload:=jsonb_build_object('aset',p_asset,'aksi','review_susut','data',p_data);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'posting_susut',payload,p_event);
 SELECT * INTO r FROM lajur.review_susut_posting_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(r.id,r.pengguna_id,r.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request review berbeda';END IF;RETURN r.id;
 END IF;
 IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM ARRAY['alasan','fingerprint','kebijakan','konfirmasi_aktivasi','konfirmasi_tanggal','referensi','revisi']THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Field review tidak sesuai';END IF;
 FOREACH k IN ARRAY ARRAY['alasan','fingerprint','kebijakan','konfirmasi_aktivasi','konfirmasi_tanggal','referensi','revisi']LOOP
 IF jsonb_typeof(p_data->k)<>'string'OR length(p_data->>k)NOT BETWEEN 1 AND 240 OR(p_data->>k)~'[[:cntrl:]]'OR(p_data->>k)~U&'[\007F-\009F]'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Review wajib eksplisit';END IF;END LOOP;
 IF p_data->>'kebijakan'<>'fixture_garis_lurus_bulan_penuh'OR p_data->>'konfirmasi_tanggal'<>'ditinjau_fixture'OR p_data->>'konfirmasi_aktivasi'<>'ditinjau_fixture'OR p_data->>'revisi'!~'^[0-9]{1,6}$'OR btrim(p_data->>'alasan')=''OR btrim(p_data->>'referensi')=''THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Butuh review tanggal efektif dan aktivasi, serta kebijakan fixture eksplisit';END IF;
 SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p.perolehan_id::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p.perolehan_id)FOR UPDATE;
 PERFORM 1 FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;
 IF EXISTS(SELECT FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Review setelah posting memerlukan koreksi berotorisasi';END IF;
 SELECT coalesce(max(revisi),0)INTO rev FROM lajur.review_susut_posting_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 IF rev<>(p_data->>'revisi')::integer THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi review berubah';END IF;
 b:=lajur.binding_susut_posting_kandidat(p_asset);
 IF p_data->>'fingerprint'!~'^[0-9a-f]{64}$'OR encode(sha256(convert_to(b::text,'UTF8')),'hex')<>p_data->>'fingerprint'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Objek review berubah; tinjau ulang tanggal/kebijakan';END IF;
 INSERT INTO lajur.review_susut_posting_kandidat VALUES(t,p_asset,p_event,rev+1,p_key,a,payload,b,current_timestamp);
 RETURN p_event;
END $$;

CREATE FUNCTION lajur.snapshot_susut_posting_kandidat(p_asset uuid,p_period date)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;b jsonb;p lajur.rencana_susut_aset_kandidat%ROWTYPE;r lajur.review_susut_posting_kandidat%ROWTYPE;
 n int;life int;depreciable numeric;prev bigint;nominal bigint;bookday date;cutoff date;history jsonb;periods jsonb;expected_count int;actual_sum numeric;actual_count int;blocked boolean;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF to_regclass('lajur.koreksi_susut_kandidat')IS NOT NULL THEN
  EXECUTE 'SELECT EXISTS(SELECT FROM lajur.koreksi_susut_kandidat WHERE perusahaan_id=$1 AND aset_id=$2)'INTO blocked USING t,p_asset;
  IF blocked THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada koreksi penyusutan; perlu rencana pengganti berotorisasi, tanpa lanjut otomatis';END IF;
 END IF;
 b:=lajur.binding_susut_posting_kandidat(p_asset);
 SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 SELECT * INTO r FROM lajur.review_susut_posting_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset)ORDER BY revisi DESC LIMIT 1;
 IF r.id IS NULL OR r.binding IS DISTINCT FROM b THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Review Finance simulasi belum lengkap atau sumber berubah; jangan posting/geser tanggal';END IF;
 IF p_period IS NULL OR NOT isfinite(p_period)OR extract(day FROM p_period)<>1 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periode bulan eksplisit wajib';END IF;
 n:=(extract(year FROM p_period)::int-extract(year FROM p.tanggal_mulai)::int)*12+extract(month FROM p_period)::int-extract(month FROM p.tanggal_mulai)::int;
 life:=(p.konfigurasi->>'umur_bulan')::int;depreciable:=p.basis-(p.konfigurasi->>'residu')::bigint;bookday:=(p_period+interval'1 month'-interval'1 day')::date;
 IF n<0 OR n>=life OR p.tanggal_mulai>current_date OR bookday>current_date THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Belum jatuh tempo atau di luar jadwal buku; tanpa entry';END IF;
 SELECT(payload->'data'->>'efektif')::date INTO cutoff FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,aset_id,aksi)=(t,p_asset,'hentikan');
 IF cutoff IS NOT NULL AND p_period>=cutoff THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode setelah penghentian permanen; tanpa entry';END IF;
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
 SELECT coalesce(jsonb_agg(to_jsonb(x)ORDER BY id),'[]')INTO periods FROM lajur.periode x WHERE perusahaan_id=t AND akhir>=p_period AND awal<=bookday;
 IF jsonb_array_length(periods)<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true OR(periods->0->>'awal')::date>p_period OR(periods->0->>'akhir')::date<bookday THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bulan harus dalam tepat satu periode terbuka; tidak backdate/geser';END IF;
 RETURN jsonb_build_object('aktor',a,'binding',b,'review',to_jsonb(r),'periode',p_period,'tanggal_buku',bookday,'jumlah',nominal,'akumulasi_sebelum',prev,'nilai_buku_setelah',p.basis-prev-nominal,'periode_buku',periods,'penghentian',cutoff,'history',history);
END $$;

CREATE FUNCTION lajur.posting_susut_fixture(p_asset uuid,p_period date,p_event uuid,p_key uuid,p_fp text)RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;p lajur.rencana_susut_aset_kandidat%ROWTYPE;e lajur.entry_susut_kandidat%ROWTYPE;payload jsonb;snap jsonb;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas/fingerprint posting tidak sah';END IF;
 payload:=jsonb_build_object('aset',p_asset,'aksi','posting_susut','periode',p_period,'event',p_event,'fingerprint',p_fp);
 PERFORM lajur.klaim_request_aset_kandidat(p_key,'posting_susut',payload,p_event);
 SELECT * INTO e FROM lajur.entry_susut_kandidat WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(e.id,e.pengguna_id,e.payload)IS DISTINCT FROM(p_event,a,payload)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request posting berbeda';END IF;RETURN e.id;
 END IF;
 IF current_setting('transaction_isolation')<>'read committed'OR to_regclass('lajur.antrean_nomor_jurnal37')IS NOT NULL THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Adapter sumber/penomoran ledger lengkap belum disahkan; posting ditahan';END IF;
 SELECT * INTO STRICT p FROM lajur.rencana_susut_aset_kandidat WHERE(perusahaan_id,aset_id)=(t,p_asset);
 PERFORM pg_advisory_xact_lock(hashtextextended('nonstok/acquisition/'||t::text||'/'||p.perolehan_id::text,0));
 PERFORM 1 FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,id)=(t,p.perolehan_id)FOR UPDATE;
 PERFORM 1 FROM lajur.aset_register WHERE(perusahaan_id,id)=(t,p_asset)FOR SHARE;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 snap:=lajur.snapshot_susut_posting_kandidat(p_asset,p_period);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber/review/jadwal/jurnal berubah; tinjau ulang';END IF;
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(p_event,t,a,'Penyusutan buku fixture · '||p_asset::text||' · '||p_period::text,
 jsonb_build_array(jsonb_build_object('akun',snap->'binding'->'profil'->>'akun_beban','debit',(snap->>'jumlah')::bigint,'kredit',0),jsonb_build_object('akun',snap->'binding'->'profil'->>'akun_akumulasi','debit',0,'kredit',(snap->>'jumlah')::bigint)));
 PERFORM lajur.posting_draf(p_event,1,(snap->>'tanggal_buku')::date,p_key);
 INSERT INTO lajur.entry_susut_kandidat VALUES(t,p_asset,p_period,p_event,p_key,a,(snap->'review'->>'id')::uuid,p_event,(snap->>'tanggal_buku')::date,(snap->>'jumlah')::bigint,payload,snap,current_timestamp);
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur.binding_susut_posting_kandidat(uuid),lajur.review_susut_fixture(uuid,uuid,uuid,jsonb),lajur.snapshot_susut_posting_kandidat(uuid,date),lajur.posting_susut_fixture(uuid,date,uuid,uuid,text)FROM PUBLIC;
