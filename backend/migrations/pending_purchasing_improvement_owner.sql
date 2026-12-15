-- PRIVATE type adapter, called only from the EXISTING Purchasing65 writer.
-- Not an independently exposed invoice/payment engine. Full successor adoption
-- remains mandatory; no GRANT, marker, new register or stock mutation here.
CREATE FUNCTION lajur._akui_perbaikan_pembelian65(p_doc uuid,p_owner_event uuid,p_child_event uuid,p_key uuid,p_receipt_row uuid,p_basis jsonb,p_snapshot jsonb)RETURNS bigint
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;target lajur.tujuan_perbaikan_pembelian%ROWTYPE;u lajur.unit_penerimaan_pembelian65%ROWTYPE;
 profile lajur.profil_akun_aset62%ROWTYPE;known lajur.alokasi_perbaikan_pembelian%ROWTYPE;
 payload jsonb;book jsonb;lines jsonb;fresh boolean;capital bigint;gross bigint;input_vat bigint;tax_account text;book_day date;journal uuid;
BEGIN
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 IF p_doc IS NULL OR p_owner_event IS NULL OR p_child_event IS NULL OR p_key IS NULL OR p_receipt_row IS NULL
 OR p_key IN(p_child_event,p_doc,p_owner_event)OR jsonb_typeof(p_basis)IS DISTINCT FROM'object'OR jsonb_typeof(p_snapshot)IS DISTINCT FROM'object'
 OR(p_snapshot->>'perusahaan',p_snapshot->>'aktor',p_snapshot->>'dokumen',p_snapshot->>'event',p_snapshot->>'aksi')
 IS DISTINCT FROM(t::text,a::text,p_doc::text,p_owner_event::text,'akui')
 OR NOT EXISTS(SELECT FROM jsonb_array_elements(p_snapshot->'basis_unit')x WHERE x=p_basis)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bukti server pengakuan perbaikan tidak sesuai';END IF;
 SELECT *INTO STRICT u FROM lajur.unit_penerimaan_pembelian65 x WHERE(x.perusahaan_id,x.dokumen_id,x.id)=(t,p_doc,p_receipt_row)
 AND x.revisi=(p_basis->>'revisi_penerimaan')::integer;
 SELECT *INTO STRICT target FROM lajur.tujuan_perbaikan_pembelian x
 WHERE(x.perusahaan_id,x.dokumen_id,x.revisi_dokumen,x.item_id)=(t,p_doc,u.revisi_dokumen,u.item_id);
 IF(target.versi_dokumen,p_basis->>'unit',p_basis->>'item')IS DISTINCT FROM(u.versi_dokumen,u.id::text,u.item_id::text)
 OR p_snapshot->>'versi_dokumen'IS DISTINCT FROM u.versi_dokumen::text THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi/baris penerimaan bukan sumber perbaikan';END IF;
 payload:=jsonb_build_object('module','purchasing65/improvement','document',p_doc,'owner_event',p_owner_event,'event',p_child_event,
 'receipt_row',p_receipt_row,'target',jsonb_build_object('asset',target.aset_id,'kind',target.jenis_sumber,'policy_reference',target.referensi_kebijakan,'ready',target.siap_pada),
 'basis',p_basis,'server_snapshot_sha256',encode(sha256(convert_to(p_snapshot::text,'UTF8')),'hex'));
 fresh:=lajur._mulai_request_keuangan_aset62(p_key,'nonstok',payload,p_child_event);
 SELECT *INTO known FROM lajur.alokasi_perbaikan_pembelian x WHERE(x.perusahaan_id,x.permintaan_id)=(t,p_key);
 IF NOT fresh THEN
  IF known.id IS NULL OR(known.id,known.dokumen_id,known.peristiwa_id,known.baris_penerimaan,known.pengguna_id,known.basis_produsen)
  IS DISTINCT FROM(p_child_event,p_doc,p_owner_event,p_receipt_row,a,p_basis)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request perbaikan sudah dipakai sumber berbeda';END IF;
  RETURN known.bruto;
 END IF;
 -- Caller prelocks ALL derived keys before document/configuration locks.
 -- Shared port then serializes the SAME acquisition/parent/source graph.
 PERFORM lajur._kunci_shared_penyesuaian_aset(target.aset_id,p_key,
 jsonb_build_object('aksi','source_recognition','aset',target.aset_id,'data',payload),'manusia');
 book:=lajur._asal_buku_penyesuaian_aset(target.aset_id);
 IF(book->>'company',book->>'asset')IS DISTINCT FROM(t::text,target.aset_id::text)
 OR book->'verified'IS DISTINCT FROM'true'::jsonb OR book->'disposed'IS DISTINCT FROM'false'::jsonb THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Induk perbaikan belum punya pengakuan kanonis yang sah';END IF;
 SELECT *INTO STRICT profile FROM lajur.profil_akun_aset62 x WHERE(x.perusahaan_id,x.aset_id)=(t,target.aset_id)ORDER BY x.revisi DESC LIMIT 1;
 capital:=(p_basis->>'basis')::bigint;gross:=coalesce(p_basis->>'bruto',p_basis->>'basis')::bigint;
 IF p_snapshot->>'kontrak_ppn'='66'THEN
  IF NOT(p_basis?&ARRAY['bruto','ppn_masukan','neto','ppn','data_pajak','mode_pajak','kredit_ppn'])THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti produsen PPN perbaikan tidak lengkap';END IF;
  input_vat:=(p_basis->>'ppn_masukan')::bigint;
 ELSE
  IF p_snapshot->'data'->>'scope_pajak'IS DISTINCT FROM'tanpa_ppn_biaya_bunga'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perlakuan pajak sumber tidak dikenal; bukan PPN nol';END IF;
  input_vat:=0;
 END IF;
 tax_account:=CASE WHEN input_vat>0 THEN p_basis->>'akun_pajak'END;
 book_day:=(p_snapshot->>'tanggal')::date;
 IF capital NOT BETWEEN 1 AND 100000000000000 OR gross<>capital+input_vat OR input_vat<0 OR NOT isfinite(book_day)
 OR book_day>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date OR p_basis->>'akun_utang'IS DISTINCT FROM profile.akun_utang THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Basis modal, PPN atau utang sumber tidak cocok';END IF;
 IF target.jenis_sumber='kapitalisasi_sumber'THEN
  IF p_basis->>'akun_aset'IS DISTINCT FROM profile.akun_aset OR target.siap_pada IS NULL OR target.siap_pada>book_day THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kapitalisasi langsung memerlukan induk dan kesiapan eksplisit; gunakan pengerjaan untuk biaya belum siap';END IF;
 ELSE
  IF NOT lajur._akun_aset_nonkas62(t,p_basis->>'akun_aset')OR(p_basis->>'akun_aset')=ANY(ARRAY[profile.akun_aset,profile.akun_dp,profile.akun_utang,profile.akun_beban,profile.akun_akumulasi])THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Rekening pengerjaan bukan rekening modal yang sah';END IF;
 END IF;
 IF target.siap_pada IS NOT NULL AND target.siap_pada>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kesiapan belum terjadi';END IF;
 lines:=jsonb_build_array(jsonb_build_object('akun',p_basis->>'akun_aset','debit',capital,'kredit',0));
 IF input_vat>0 THEN lines:=lines||jsonb_build_array(jsonb_build_object('akun',tax_account,'debit',input_vat,'kredit',0));END IF;
 lines:=lines||jsonb_build_array(jsonb_build_object('akun',p_basis->>'akun_utang','debit',0,'kredit',gross));
 SET CONSTRAINTS lajur.perbaikan_pembelian_sumber_selesai DEFERRED;
 INSERT INTO lajur.alokasi_perbaikan_pembelian(perusahaan_id,id,dokumen_id,revisi_dokumen,versi_dokumen,peristiwa_id,item_id,revisi_penerimaan,baris_penerimaan,
 aset_id,jenis_sumber,tanggal,jurnal_id,baris_jurnal,jumlah_modal,bruto,ppn_masukan,akun_modal,akun_utang,akun_pajak,basis_produsen,referensi_kebijakan,permintaan_id,pengguna_id)
 VALUES(t,p_child_event,p_doc,u.revisi_dokumen,u.versi_dokumen,p_owner_event,u.item_id,u.revisi,u.id,
 target.aset_id,target.jenis_sumber,book_day,p_child_event,1,capital,gross,input_vat,p_basis->>'akun_aset',p_basis->>'akun_utang',tax_account,p_basis,target.referensi_kebijakan,p_key,a);
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
 VALUES(p_child_event,t,a,'Perbaikan aset dari Pembelian '||p_doc::text,lines);
 journal:=lajur.posting_draf(p_child_event,1,book_day,p_key);
 IF journal IS DISTINCT FROM p_child_event THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Poster kanonis menghasilkan identitas sumber berbeda';END IF;
 IF target.siap_pada IS NOT NULL THEN
  INSERT INTO lajur.kesiapan_perbaikan_pembelian(perusahaan_id,alokasi_id,id,siap_pada,permintaan_id,pengguna_id,referensi)
  VALUES(t,p_child_event,md5('purchasing65/improvement-ready/'||t::text||'/'||p_child_event::text)::uuid,target.siap_pada,p_key,a,target.referensi_kebijakan);
 END IF;
 -- Canonical finalizer is extended by the same source bridge for this typed
 -- Purchasing source. It validates the real allocation/header/GL; not a second
 -- nonce store, fake event_nonstok or monthly-approval receipt.
 PERFORM lajur._selesai_request_keuangan_aset62(p_key,'nonstok',payload,p_child_event);
 RETURN gross;
END $$;
REVOKE ALL ON FUNCTION lajur._akui_perbaikan_pembelian65(uuid,uuid,uuid,uuid,uuid,jsonb,jsonb)
FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

DO $finalizer_base$BEGIN
 IF current_user<>'lajur_pilot_owner'OR encode(sha256(convert_to(pg_get_functiondef('lajur._selesai_request_keuangan_aset62(uuid,text,jsonb,uuid)'::regprocedure),'UTF8')),'hex')<>'a99880fd3aaefb3b05b089cccb87e750d2272b3300bd0f0f6c30cc14a69b2cc2'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Finalizer Pembelian berbeda dari sumber schema75 yang direview';END IF;
END $finalizer_base$;
CREATE FUNCTION lajur._selesai_request_aset_sebelum_perbaikan65(p_key uuid, p_jalur text, p_payload jsonb, p_hasil uuid)
 RETURNS void
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'pg_catalog'
AS $function$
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
END $function$;
REVOKE ALL ON FUNCTION lajur._selesai_request_aset_sebelum_perbaikan65(uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE OR REPLACE FUNCTION lajur._selesai_request_keuangan_aset62(p_key uuid,p_jalur text,p_payload jsonb,p_hasil uuid)RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h integer;source lajur.alokasi_perbaikan_pembelian%ROWTYPE;reversed record;valid boolean;BEGIN
 IF p_jalur IS DISTINCT FROM'nonstok'OR coalesce(p_payload->>'module','')NOT IN('purchasing65/improvement','purchasing65/improvement-reversal')THEN
  PERFORM lajur._selesai_request_aset_sebelum_perbaikan65(p_key,p_jalur,p_payload,p_hasil);RETURN;
 END IF;
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 h:=hashtext(t::text||'/'||p_key::text);
 IF NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND objsubid=2
 AND classid=7146071 AND objid=((h::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci request sumber perbaikan tidak dimiliki';END IF;
 IF p_payload->>'module'='purchasing65/improvement-reversal'THEN
  SELECT r.*,src.jumlah_modal,src.bruto,src.ppn_masukan,src.akun_modal,src.akun_utang,src.akun_pajak,src.dokumen_id INTO STRICT reversed
  FROM lajur.pembalik_perbaikan_pembelian r JOIN lajur.alokasi_perbaikan_pembelian src ON(src.perusahaan_id,src.id)=(r.perusahaan_id,r.alokasi_id)
  WHERE(r.perusahaan_id,r.id,r.permintaan_id,r.pengguna_id,r.payload)=(t,p_hasil,p_key,a,p_payload);
  IF(reversed.dokumen_id::text,reversed.alokasi_id::text,reversed.peristiwa_id::text)IS DISTINCT FROM(p_payload->>'document',p_payload->>'source',p_payload->>'owner_event')THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Receipt pembalik bukan sumber Pembelian yang sama';END IF;
  SELECT EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.audit_posting ap ON(ap.perusahaan_id,ap.jurnal_id)=(j.perusahaan_id,j.id)
   WHERE(j.perusahaan_id,j.id,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf,j.tanggal,ap.pengguna_id)=(t,p_hasil,p_key,a,p_hasil,1,reversed.tanggal,a)
   AND(SELECT count(*)=CASE WHEN reversed.ppn_masukan=0 THEN 2 ELSE 3 END AND sum(b.debit)=reversed.bruto AND sum(b.kredit)=reversed.bruto
    AND count(*)FILTER(WHERE(b.akun,b.debit,b.kredit)=(reversed.akun_modal,0,reversed.jumlah_modal))=1
    AND count(*)FILTER(WHERE(b.akun,b.debit,b.kredit)=(reversed.akun_utang,reversed.bruto,0))=1
    AND(reversed.ppn_masukan=0 OR count(*)FILTER(WHERE(b.akun,b.debit,b.kredit)=(reversed.akun_pajak,0,reversed.ppn_masukan))=1)
    FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,p_hasil)))INTO valid;
  IF valid IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembalik tanpa jurnal dan audit kanonis sah';END IF;
  INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id)VALUES(t,p_key,a,p_jalur,p_payload,p_hasil);
  RETURN;
 END IF;
 SELECT *INTO STRICT source FROM lajur.alokasi_perbaikan_pembelian x WHERE(x.perusahaan_id,x.id,x.permintaan_id,x.pengguna_id)=(t,p_hasil,p_key,a);
 IF(source.dokumen_id::text,source.peristiwa_id::text,source.baris_penerimaan::text,source.basis_produsen)
 IS DISTINCT FROM(p_payload->>'document',p_payload->>'owner_event',p_payload->>'receipt_row',p_payload->'basis')THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Receipt sumber berbeda dari alokasi Pembelian';END IF;
 SELECT EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.audit_posting ap ON(ap.perusahaan_id,ap.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE(j.perusahaan_id,j.id,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf,j.tanggal,ap.pengguna_id)=(t,p_hasil,p_key,a,p_hasil,1,source.tanggal,a)
 AND(SELECT count(*)=CASE WHEN source.ppn_masukan=0 THEN 2 ELSE 3 END
   AND sum(b.debit)=source.bruto AND sum(b.kredit)=source.bruto
   AND count(*)FILTER(WHERE(b.akun,b.debit,b.kredit)=(source.akun_modal,source.jumlah_modal,0))=1
   AND count(*)FILTER(WHERE(b.akun,b.debit,b.kredit)=(source.akun_utang,0,source.bruto))=1
   AND(source.ppn_masukan=0 OR count(*)FILTER(WHERE(b.akun,b.debit,b.kredit)=(source.akun_pajak,source.ppn_masukan,0))=1)
   FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,p_hasil)))INTO valid;
 IF valid IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Finalisasi sumber tanpa jurnal dan audit kanonis sah';END IF;
 INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id)
 VALUES(t,p_key,a,p_jalur,p_payload,p_hasil);
END $$;
-- Existing finalizer OID and ACL survive CREATE OR REPLACE. No additional grant.

-- One deferred invoice proof, not one repeated group scan per receipt row.
CREATE TABLE lajur.antrean_bukti_perbaikan65(
 perusahaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,transaksi xid8 NOT NULL DEFAULT pg_current_xact_id(),
 PRIMARY KEY(perusahaan_id,peristiwa_id,transaksi),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.peristiwa_pembelian_aset65(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED
);
ALTER TABLE lajur.antrean_bukti_perbaikan65 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.antrean_bukti_perbaikan65 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.antrean_bukti_perbaikan65 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
REVOKE ALL ON lajur.antrean_bukti_perbaikan65 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._selesai_sumber_perbaikan65()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE n integer;valid boolean;e lajur.peristiwa_pembelian_aset65%ROWTYPE;actual_ids uuid[];expected_ids uuid[];ap_total numeric;BEGIN
 IF NEW.transaksi IS DISTINCT FROM pg_current_xact_id()THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Antrean bukti berasal dari transaksi berbeda';END IF;
 SELECT count(*),bool_and(x->'source_valid'IS NOT DISTINCT FROM'true'::jsonb)INTO n,valid
 FROM lajur._fakta_perbaikan_pembelian(NEW.perusahaan_id,NULL,NULL,NULL,NEW.peristiwa_id)x;
 IF n<1 OR valid IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi perbaikan belum cocok dengan dokumen/versi/event/baris/produsen dan GL sumber';END IF;
 SELECT *INTO STRICT e FROM lajur.peristiwa_pembelian_aset65 z WHERE(z.perusahaan_id,z.id)=(NEW.perusahaan_id,NEW.peristiwa_id);
 SELECT array_agg(z.id ORDER BY z.id)INTO actual_ids FROM(
  SELECT p.unit_id id FROM lajur.pengakuan_unit_pembelian65 p WHERE(p.perusahaan_id,p.peristiwa_id)=(NEW.perusahaan_id,NEW.peristiwa_id)
  UNION ALL SELECT a.baris_penerimaan FROM lajur.alokasi_perbaikan_pembelian a WHERE(a.perusahaan_id,a.peristiwa_id)=(NEW.perusahaan_id,NEW.peristiwa_id))z;
 SELECT array_agg((b->>'unit')::uuid ORDER BY(b->>'unit')::uuid)INTO expected_ids FROM jsonb_array_elements(e.snapshot->'basis_unit')b;
 IF actual_ids IS DISTINCT FROM expected_ids OR cardinality(actual_ids)IS DISTINCT FROM jsonb_array_length(e.snapshot->'basis_unit')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Setiap baris harga sumber harus diakui tepat satu kali';END IF;
 SELECT coalesce(sum(b.kredit::numeric-b.debit::numeric),0)INTO ap_total FROM lajur.baris_jurnal b
 WHERE b.perusahaan_id=NEW.perusahaan_id AND b.akun=e.snapshot->>'kredit'AND b.jurnal_id IN(
  SELECT c.jurnal_id FROM lajur.pengakuan_unit_pembelian65 p JOIN lajur.event_nonstok_kandidat c ON(c.perusahaan_id,c.id,c.jenis)=(p.perusahaan_id,p.pengakuan_anak,'akui')
   WHERE(p.perusahaan_id,p.peristiwa_id)=(NEW.perusahaan_id,NEW.peristiwa_id)
  UNION ALL SELECT a.jurnal_id FROM lajur.alokasi_perbaikan_pembelian a WHERE(a.perusahaan_id,a.peristiwa_id)=(NEW.perusahaan_id,NEW.peristiwa_id));
 IF ap_total IS DISTINCT FROM e.jumlah::numeric OR e.jumlah IS DISTINCT FROM(SELECT sum(coalesce(b->>'bruto',b->>'basis')::numeric)::bigint FROM jsonb_array_elements(e.snapshot->'basis_unit')b)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Utang GL dan total satu tagihan sumber tidak dapat direkonsiliasi';END IF;
 DELETE FROM lajur.antrean_bukti_perbaikan65 WHERE(perusahaan_id,peristiwa_id,transaksi)=(NEW.perusahaan_id,NEW.peristiwa_id,NEW.transaksi);
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur._selesai_sumber_perbaikan65()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER perbaikan_pembelian_sumber_selesai AFTER INSERT ON lajur.antrean_bukti_perbaikan65
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._selesai_sumber_perbaikan65();
CREATE FUNCTION lajur._antre_bukti_perbaikan65()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 SET CONSTRAINTS lajur.perbaikan_pembelian_sumber_selesai DEFERRED;
 INSERT INTO lajur.antrean_bukti_perbaikan65(perusahaan_id,peristiwa_id)VALUES(NEW.perusahaan_id,NEW.peristiwa_id)ON CONFLICT DO NOTHING;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur._antre_bukti_perbaikan65()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE TRIGGER antre_bukti_perbaikan65 AFTER INSERT ON lajur.alokasi_perbaikan_pembelian FOR EACH ROW EXECUTE FUNCTION lajur._antre_bukti_perbaikan65();

CREATE FUNCTION lajur._sumber_jurnal_perbaikan_pembelian(t uuid,p_journal uuid)
RETURNS TABLE(mesin text,peristiwa_id uuid,kaki text,asal_jurnal uuid)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE x jsonb;BEGIN
 -- Number-independent source witness avoids a circular numbering proof. It
 -- still requires real Purchasing group/version/line, canonical GL+audit and
 -- request receipt. It never claims a generic Manual Journal by memo/account.
 FOR x IN SELECT value FROM lajur._fakta_perbaikan_pembelian(t,NULL,p_journal,NULL)value LOOP
  IF x->'source_valid'IS DISTINCT FROM'true'::jsonb THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal sumber perbaikan belum punya provenance kanonis';END IF;
  RETURN QUERY SELECT'AT'::text,(x->'source_identity'->>'allocation_id')::uuid,'catat'::text,NULL::uuid;
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur._sumber_jurnal_perbaikan_pembelian(uuid,uuid)
FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
