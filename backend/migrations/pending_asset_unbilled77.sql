-- PRIVATE / UNREGISTERED77 actual receipt-recognition candidate; never standalone.
-- Requires exact76, reviewed G1 defaults/guards, policy241 and basis244.
-- All accounting uses canonical62 acquisition/register +37 posting/reversal.
-- No invoice/PO placeholders; no automatic depreciation; no raw/System grants.
SET LOCAL ROLE lajur_pilot_owner;
CREATE TABLE lajur.pengakuan_serah_terima77(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,penerimaan_id uuid NOT NULL,
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL,versi_dokumen uuid NOT NULL,
 revisi_dokumen integer NOT NULL,revisi_penerimaan integer NOT NULL,tanggal date NOT NULL,
 jumlah bigint NOT NULL CHECK(jumlah BETWEEN 1 AND 100000000000000),
 payload jsonb NOT NULL,snapshot jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,dokumen_id),UNIQUE(perusahaan_id,penerimaan_id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,dokumen_id)REFERENCES lajur.dokumen_pembelian65(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,penerimaan_id)REFERENCES lajur.penerimaan_pembelian65(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi_dokumen,versi_dokumen)REFERENCES lajur.versi_dokumen_pembelian65(perusahaan_id,dokumen_id,revisi,id),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi_penerimaan,versi_dokumen,revisi_dokumen)REFERENCES lajur.penerimaan_pembelian65(perusahaan_id,dokumen_id,revisi,versi_dokumen,revisi_dokumen),
 FOREIGN KEY(pengguna_id,perusahaan_id)REFERENCES lajur.keanggotaan(pengguna_id,perusahaan_id),
 CHECK(jsonb_typeof(payload)='object'AND jsonb_typeof(snapshot)='object'));
CREATE TABLE lajur.unit_serah_terima77(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,unit_id uuid NOT NULL,aset_id uuid NOT NULL,
 perolehan_id uuid NOT NULL,pengakuan_id uuid NOT NULL,permintaan_id uuid NOT NULL,bukti_id uuid NOT NULL,
 jumlah bigint NOT NULL CHECK(jumlah BETWEEN 1 AND 100000000000000),
 akun_aset text NOT NULL,akun_dp text NOT NULL,akun_utang text NOT NULL,akun_akrual text NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,unit_id),UNIQUE(perusahaan_id,aset_id),UNIQUE(perusahaan_id,perolehan_id),
 UNIQUE(perusahaan_id,pengakuan_id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,dokumen_id)REFERENCES lajur.pengakuan_serah_terima77(perusahaan_id,dokumen_id),
 FOREIGN KEY(perusahaan_id,dokumen_id,unit_id)REFERENCES lajur.identitas_unit_pembelian65(perusahaan_id,dokumen_id,unit_id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,perolehan_id)REFERENCES lajur.perolehan_nonstok_kandidat(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,pengakuan_id)REFERENCES lajur.event_nonstok_kandidat(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,akun_aset)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_dp)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_utang)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_akrual)REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(akun_aset<>akun_dp AND akun_aset<>akun_utang AND akun_aset<>akun_akrual
 AND akun_dp<>akun_utang AND akun_dp<>akun_akrual AND akun_utang<>akun_akrual));
CREATE TABLE lajur.adopsi_serah_terima77(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,invoice_event uuid NOT NULL,
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL,tanggal date NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id),UNIQUE(perusahaan_id,invoice_event),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,dokumen_id)REFERENCES lajur.pengakuan_serah_terima77(perusahaan_id,dokumen_id),
 FOREIGN KEY(perusahaan_id,invoice_event)REFERENCES lajur.peristiwa_pembelian_aset65(perusahaan_id,id),
 FOREIGN KEY(pengguna_id,perusahaan_id)REFERENCES lajur.keanggotaan(pengguna_id,perusahaan_id));
CREATE TABLE lajur.konteks_adopsi_serah77(
 perusahaan_id uuid NOT NULL,backend integer NOT NULL,transaksi bigint NOT NULL,perolehan_id uuid NOT NULL,
 dokumen_id uuid NOT NULL,invoice_event uuid NOT NULL,event_balik uuid NOT NULL,tanggal date NOT NULL,bukti text NOT NULL,
 PRIMARY KEY(perusahaan_id,backend,transaksi,perolehan_id),
 FOREIGN KEY(perusahaan_id,dokumen_id)REFERENCES lajur.pengakuan_serah_terima77(perusahaan_id,dokumen_id));
DO $scope$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['pengakuan_serah_terima77','unit_serah_terima77','adopsi_serah_terima77','konteks_adopsi_serah77']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
  IF n<>'konteks_adopsi_serah77'THEN EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);END IF;
 END LOOP;
END $scope$;

CREATE FUNCTION lajur._hak_penilaian_serah77()RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE t uuid;a uuid;BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF NOT EXISTS(SELECT FROM lajur.keanggotaan m JOIN lajur.perusahaan c ON c.id=m.perusahaan_id JOIN lajur.pengguna u ON u.id=m.pengguna_id
 WHERE(m.pengguna_id,m.perusahaan_id)=(a,t)AND m.aktif AND c.aktif AND u.aktif AND m.peran='admin')THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Persetujuan basis/akun akrual memerlukan admin perusahaan';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._hak_penilaian_serah77()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_serah_terima_aset77(p_doc uuid,p_receipt uuid,p_doc_rev integer,p_receipt_rev integer,
 p_day date,p_scope text,p_grni text,p_accounts jsonb,p_defaults integer,p_reason text)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE s jsonb;BEGIN
 PERFORM lajur._hak_penilaian_serah77();
 IF p_reason IS NULL OR length(btrim(p_reason))NOT BETWEEN 1 AND 240 OR p_reason~'[[:cntrl:]]'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alasan persetujuan basis serah terima wajib';END IF;
 s:=lajur._basis_serah_terima_aset77(p_doc,p_receipt,p_doc_rev,p_receipt_rev,p_day,p_scope,p_grni,p_accounts,p_defaults);
 RETURN s||jsonb_build_object('binding_authorized_by',s->'actor_id','reference',btrim(p_reason),'contract','unbilled_receipt77');
END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_serah_terima_aset77(uuid,uuid,integer,integer,date,text,text,jsonb,integer,text)
 FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.pratinjau_serah_terima_aset77(uuid,uuid,integer,integer,date,text,text,jsonb,integer,text)TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.simpan_serah_terima_aset77(p_key uuid,p_doc uuid,p_receipt uuid,p_doc_rev integer,p_receipt_rev integer,
 p_day date,p_scope text,p_grni text,p_accounts jsonb,p_defaults integer,p_reason text,p_fp text)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;known lajur.pengakuan_serah_terima77%ROWTYPE;
 r lajur.penerimaan_pembelian65%ROWTYPE;v lajur.versi_dokumen_pembelian65%ROWTYPE;
 unitrow lajur.unit_penerimaan_pembelian65%ROWTYPE;b jsonb;s jsonb;profile jsonb;
 keys uuid[];slot text;asset uuid;acquisition uuid;proof_id uuid;event_id uuid;event_key uuid;
 child_data jsonb;child_fp text;fresh boolean;root_kind text;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 PERFORM lajur._hak_penilaian_serah77();
 IF p_key IS NULL OR p_key IN(p_doc,p_receipt)OR p_doc IS NULL OR p_receipt IS NULL
 OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Request dan pratinjau pengakuan wajib';END IF;
 payload:=jsonb_build_object('document',p_doc,'receipt',p_receipt,'document_revision',p_doc_rev,'receipt_revision',p_receipt_rev,
 'date',p_day,'scope',p_scope,'grni',p_grni,'accounts',p_accounts,'defaults',p_defaults,'reference',p_reason,'fingerprint',p_fp,'contract','unbilled_receipt77');
 keys:=ARRAY[p_key];
 SELECT *INTO STRICT r FROM lajur.penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,id)=(t,p_doc,p_receipt);
 FOR unitrow IN SELECT *FROM lajur.unit_penerimaan_pembelian65 z WHERE(z.perusahaan_id,z.dokumen_id,z.revisi)=(t,p_doc,r.revisi)ORDER BY z.urutan LOOP
  FOREACH slot IN ARRAY ARRAY['register','tiba','akun','perolehan','bukti','review','uang']LOOP keys:=array_append(keys,lajur._kunci_anak_pembelian65(p_key,unitrow.id,slot));END LOOP;
 END LOOP;
 IF cardinality(keys)<>(SELECT count(DISTINCT x)FROM unnest(keys)x)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas request anak berulang';END IF;
 PERFORM lajur._kunci_request_aset62(t,keys);
 fresh:=lajur.klaim_request_aset_kandidat(p_key,'perolehan',payload,p_receipt);
 SELECT *INTO known FROM lajur.pengakuan_serah_terima77 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF fresh OR(known.dokumen_id,known.penerimaan_id,known.pengguna_id,known.payload)IS DISTINCT FROM(p_doc,p_receipt,a,payload)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request pengakuan dipakai isian berbeda';END IF;
  RETURN p_receipt;
 END IF;
 IF NOT fresh THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request dipakai sumber kanonis lain';END IF;
 IF NOT lajur._sumber_memenuhi_pesanan77(t,p_doc,NULL)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Posting baru memerlukan Pemesanan asli yang disetujui';END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||p_doc::text,0));
 IF EXISTS(SELECT FROM lajur.pengakuan_serah_terima77 WHERE(perusahaan_id,dokumen_id)=(t,p_doc))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Serah terima sudah diakui; gunakan receipt/replay yang sama';END IF;
 profile:=lajur.kunci_akun_pembelian_default77(p_defaults);
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 s:=lajur.pratinjau_serah_terima_aset77(p_doc,p_receipt,p_doc_rev,p_receipt_rev,p_day,p_scope,p_grni,p_accounts,p_defaults,p_reason);
 IF encode(sha256(convert_to(s::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber/basis/akun/periode berubah; periksa ulang';END IF;
 SELECT *INTO STRICT v FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)ORDER BY revisi DESC LIMIT 1;
 SELECT jenis INTO STRICT root_kind FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_doc);
 INSERT INTO lajur.pengakuan_serah_terima77 VALUES(t,p_doc,r.id,p_key,a,v.id,v.revisi,r.revisi,p_day,(s->>'basis_minor')::bigint,payload,s,clock_timestamp());
 FOR b IN SELECT value FROM jsonb_array_elements(s->'units')LOOP
  SELECT *INTO STRICT unitrow FROM lajur.unit_penerimaan_pembelian65 z WHERE(z.perusahaan_id,z.dokumen_id,z.revisi,z.id)=(t,p_doc,r.revisi,(b->>'unit_id')::uuid);
  asset:=(b->>'asset_id')::uuid;acquisition:=md5('lajur/pembelian65/acquisition/'||asset::text)::uuid;
  proof_id:=md5('lajur/pembelian65/proof/'||asset::text||'/'||r.id::text)::uuid;
  event_id:=md5('lajur/unbilled77/recognition/'||t::text||'/'||r.id::text||'/'||unitrow.id::text)::uuid;
  event_key:=lajur._kunci_anak_pembelian65(p_key,unitrow.id,'uang');
  INSERT INTO lajur.unit_serah_terima77 VALUES(t,p_doc,unitrow.id,asset,acquisition,event_id,event_key,proof_id,
   (b->>'basis_minor')::bigint,b->>'asset_account',profile->>'advance_account',profile->>'payable_account',p_grni);
  PERFORM lajur.simpan_aset_register62(asset,0,lajur._kunci_anak_pembelian65(p_key,unitrow.id,'register'),'tambah',
   jsonb_build_object('nomor','','nama',unitrow.snapshot->'sumber'->>'nama','kategori',unitrow.snapshot->'sumber'->>'jenis',
   'catatan','Dari Pembelian '||p_doc::text,'mode','belum_ditentukan'));
  PERFORM lajur.simpan_aset_register62(asset,1,lajur._kunci_anak_pembelian65(p_key,unitrow.id,'tiba'),'catat_tiba',jsonb_build_object('tanggal',r.tanggal::text));
  PERFORM lajur.simpan_profil_akun_aset62(asset,lajur._kunci_anak_pembelian65(p_key,unitrow.id,'akun'),0,
   jsonb_build_object('akun_aset',b->>'asset_account','akun_dp',profile->>'advance_account','akun_utang',profile->>'payable_account',
   'akun_beban',NULL,'akun_akumulasi',NULL,'referensi','Pembelian '||p_doc::text));
  PERFORM lajur.buat_perolehan_aset62(acquisition,lajur._kunci_anak_pembelian65(p_key,unitrow.id,'perolehan'),asset,v.pemasok_id,
   CASE WHEN root_kind='pembelian'THEN'langsung'ELSE'pesanan'END,CASE WHEN root_kind='pembelian'THEN NULL ELSE v.tanggal END,'Pembelian '||p_doc::text,'IDR');
  INSERT INTO lajur.identitas_unit_pembelian65 VALUES(t,p_doc,unitrow.id,r.revisi,asset,acquisition);
  child_data:=jsonb_build_object('jenis','bast','nomor',r.nomor_bukti,'digest',encode(sha256(convert_to(jsonb_build_object('penerimaan',r.id,'snapshot',r.snapshot,'unit',unitrow.id)::text,'UTF8')),'hex'),
   'tanggal_serah_terima',r.tanggal::text,'tanggal_diterima',r.tanggal::text,'referensi','Turunan data penerimaan '||r.id::text,'mengganti','');
  PERFORM lajur.simpan_penerimaan_aset62(acquisition,proof_id,md5('lajur/pembelian65/proof-record/'||proof_id::text)::uuid,lajur._kunci_anak_pembelian65(p_key,unitrow.id,'bukti'),0,'catat',child_data);
  PERFORM lajur.simpan_penerimaan_aset62(acquisition,proof_id,md5('lajur/pembelian65/proof-review/'||proof_id::text)::uuid,lajur._kunci_anak_pembelian65(p_key,unitrow.id,'review'),1,'terima',
   jsonb_build_object('penguasaan','terverifikasi','tanggal_penguasaan',r.tanggal_penguasaan::text,'referensi_review','Pengakuan berdasar review penerimaan '||r.id::text));
  INSERT INTO lajur.konteks_pembelian_anak65 VALUES(t,pg_backend_pid(),txid_current(),p_doc,acquisition,'akui');
  child_data:=jsonb_build_object('tanggal',p_day::text,'jumlah',b->>'basis_minor','nomor_tagihan',NULL,'tanggal_tagihan',NULL,
   'bukti','Pengakuan serah terima '||r.id::text||'/'||unitrow.id::text,'scope_pajak',p_scope,'bunga','0','biaya','0','penerimaan_id',proof_id);
  child_fp:=encode(sha256(convert_to(lajur.snapshot_perolehan_aset62(acquisition,event_id,'akui',child_data,NULL)::text,'UTF8')),'hex');
  PERFORM lajur.simpan_perolehan_aset62(acquisition,event_id,event_key,'akui',child_data,NULL,child_fp);
  DELETE FROM lajur.konteks_pembelian_anak65 WHERE(perusahaan_id,backend,transaksi,perolehan_id)=(t,pg_backend_pid(),txid_current(),acquisition);
 END LOOP;
 RETURN r.id;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_serah_terima_aset77(uuid,uuid,uuid,integer,integer,date,text,text,jsonb,integer,text,text)
 FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.simpan_serah_terima_aset77(uuid,uuid,uuid,integer,integer,date,text,text,jsonb,integer,text,text)TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.baca_serah_terima_aset77(p_doc uuid,p_cutoff date)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;h lajur.pengakuan_serah_terima77%ROWTYPE;z lajur.adopsi_serah_terima77%ROWTYPE;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_nonstok_kandidat();
 IF p_cutoff IS NULL OR NOT isfinite(p_cutoff)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Cutoff wajib';END IF;
 SELECT *INTO STRICT h FROM lajur.pengakuan_serah_terima77 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)AND tanggal<=p_cutoff;
 SELECT *INTO z FROM lajur.adopsi_serah_terima77 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)AND tanggal<=p_cutoff;
 RETURN jsonb_build_object('company_id',t,'document_id',p_doc,'receipt_id',h.penerimaan_id,'date',h.tanggal,
  'recognized_minor',h.jumlah,'unbilled_minor',CASE WHEN z.invoice_event IS NULL THEN h.jumlah ELSE 0 END,
  'invoice_event',z.invoice_event,'adopted_at',z.tanggal,'units',h.snapshot->'units','activates_depreciation',false);
END $$;
REVOKE ALL ON FUNCTION lajur.baca_serah_terima_aset77(uuid,date)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.baca_serah_terima_aset77(uuid,date)TO lajur_pilot_a,lajur_pilot_b;
