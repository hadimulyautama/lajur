-- PRIVATE pending77 seams. Apply transactionally only after verified exact76+G1+policy241.
SET LOCAL ROLE lajur_pilot_owner;
-- Clone exact pre-delta implementations, retaining original callable OIDs/ACL.
-- Native factory must verify complete76 readiness before this unregistered delta.
DO $clone$DECLARE sig text;old_name text;new_name text;definition text;BEGIN
 FOR sig,old_name,new_name IN VALUES
 ('lajur._selesai_request_keuangan_aset62(uuid,text,jsonb,uuid)','_selesai_request_keuangan_aset62','_selesai_request_keuangan_inti76_dp77'),
 ('lajur._sumber_nomor_jurnal37(uuid,uuid)','_sumber_nomor_jurnal37','_sumber_jurnal_inti76_dp77'),
 ('lajur._sumber_tagihan_pembelian65(uuid,uuid)','_sumber_tagihan_pembelian65','_sumber_tagihan_inti76_dp77'),
 ('lajur.cek_kunci_transfer(uuid,uuid[])','cek_kunci_transfer','_cek_kunci_transfer_inti76_dp77')
 LOOP
  IF EXISTS(SELECT FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname=new_name)THEN RAISE EXCEPTION 'Successor seam already exists: %',new_name;END IF;
  SELECT pg_get_functiondef(oid)INTO STRICT definition FROM pg_proc WHERE oid=to_regprocedure(sig)
  AND proowner='lajur_pilot_owner'::regrole AND proconfig=ARRAY['search_path=pg_catalog'];
  IF strpos(definition,'CREATE OR REPLACE FUNCTION lajur.'||old_name||'(')<>1 THEN RAISE EXCEPTION 'Unexpected source signature';END IF;
  EXECUTE replace(definition,'CREATE OR REPLACE FUNCTION lajur.'||old_name||'(','CREATE FUNCTION lajur.'||new_name||'(');
 END LOOP;
END $clone$;
REVOKE ALL ON FUNCTION lajur._selesai_request_keuangan_inti76_dp77(uuid,text,jsonb,uuid),
 lajur._sumber_jurnal_inti76_dp77(uuid,uuid),lajur._sumber_tagihan_inti76_dp77(uuid,uuid),lajur._cek_kunci_transfer_inti76_dp77(uuid,uuid[])
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE OR REPLACE FUNCTION lajur._selesai_request_keuangan_aset62(p_key uuid,p_jalur text,p_payload jsonb,p_hasil uuid)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h integer;r lajur.transaksi_dp_pemasok77%ROWTYPE;BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 SELECT *INTO r FROM lajur.transaksi_dp_pemasok77 WHERE(perusahaan_id,id)=(t,p_hasil);
 IF r.id IS NULL THEN
  PERFORM lajur._selesai_request_keuangan_inti76_dp77(p_key,p_jalur,p_payload,p_hasil);RETURN;
 END IF;
 h:=hashtext(t::text||'/'||p_key::text);
 IF p_jalur IS DISTINCT FROM'nonstok'OR(r.permintaan_id,r.pengguna_id,r.payload)IS DISTINCT FROM(p_key,a,p_payload)
 OR NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND objsubid=2 AND classid=7146071
 AND objid=((h::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')
 OR NOT EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.audit_posting ap ON(ap.perusahaan_id,ap.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE(j.perusahaan_id,j.id,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf,ap.pengguna_id)=(t,p_hasil,p_key,a,p_hasil,1,a))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Receipt DP pemasok tidak sesuai kunci, pelaku atau jurnal kanonis';END IF;
 INSERT INTO lajur.request_aset_kandidat(perusahaan_id,permintaan_id,pengguna_id,jalur,payload,hasil_id)
 VALUES(t,p_key,a,p_jalur,p_payload,p_hasil);
END $$;
-- Original ACL remains private.

CREATE OR REPLACE FUNCTION lajur._sumber_nomor_jurnal37(p_perusahaan uuid,p_jurnal uuid)
RETURNS TABLE(mesin text,peristiwa_id uuid,kaki text,asal_jurnal uuid)
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE old_source record;e lajur.transaksi_dp_pemasok77%ROWTYPE;original lajur.transaksi_dp_pemasok77%ROWTYPE;
BEGIN
 SELECT *INTO STRICT old_source FROM lajur._sumber_jurnal_inti76_dp77(p_perusahaan,p_jurnal);
 SELECT *INTO e FROM lajur.transaksi_dp_pemasok77 WHERE(perusahaan_id,jurnal_id)=(p_perusahaan,p_jurnal);
 IF e.id IS NULL THEN RETURN QUERY SELECT old_source.mesin,old_source.peristiwa_id,old_source.kaki,old_source.asal_jurnal;RETURN;END IF;
 IF old_source.mesin<>'LAMA'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal DP pemasok memiliki sumber kanonis ganda';END IF;
 IF e.jenis='balik'THEN SELECT *INTO STRICT original FROM lajur.transaksi_dp_pemasok77 WHERE(perusahaan_id,id)=(p_perusahaan,e.asal_id);END IF;
 RETURN QUERY SELECT CASE coalesce(original.jenis,e.jenis)WHEN'dp'THEN'UDP'ELSE'ADP'END,
 e.id,CASE WHEN e.jenis='balik'THEN'balik'ELSE'catat'END,original.jurnal_id;
END $$;

CREATE OR REPLACE FUNCTION lajur._sumber_tagihan_pembelian65(p_t uuid,p_tagihan uuid)
RETURNS TABLE(id uuid,akar_id uuid,nomor text,total bigint,tanggal date,akun_utang text,snapshot jsonb,alokasi_dp bigint)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE h record;extra record;BEGIN
 SELECT *INTO STRICT h FROM lajur._sumber_tagihan_inti76_dp77(p_t,p_tagihan);
 SELECT *INTO STRICT extra FROM lajur._alokasi_dp_pemasok77(p_t,p_tagihan);
 IF extra.jumlah_histori=0 THEN RETURN QUERY SELECT h.id,h.akar_id,h.nomor,h.total,h.tanggal,h.akun_utang,h.snapshot,h.alokasi_dp;RETURN;END IF;
 IF NOT EXISTS(SELECT FROM lajur.tagihan_pembelian65 d65 WHERE(d65.perusahaan_id,d65.id,d65.jenis)=(p_t,p_tagihan,'stok'))
 OR h.alokasi_dp+extra.jumlah>h.total THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Target atau jumlah alokasi DP pemasok tidak sesuai tagihan26';END IF;
 RETURN QUERY SELECT h.id,h.akar_id,h.nomor,h.total,h.tanggal,h.akun_utang,
 h.snapshot||jsonb_build_object('alokasi_dp_pemasok77',jsonb_build_object('amount_minor',extra.jumlah,'history',extra.histori,'source_kind','invoice_stock26')),
 h.alokasi_dp+extra.jumlah;
END $$;

-- Extend only existing identity/nonce catalogues. Preserve all attributes and
-- exact unique anchors; do not replace the previous algorithms/guards.
DO $fences$DECLARE sig text;anchor text;replacement text;src text;definition text;attrs jsonb;after_attrs jsonb;BEGIN
 FOR sig,anchor,replacement IN VALUES
 ('lajur.cek_identitas_stok26(uuid,uuid[],boolean)',
 $a$   UNION ALL SELECT id FROM lajur.versi_uang_muka70 WHERE perusahaan_id=p_t$a$,
 $a$   UNION ALL SELECT id FROM lajur.versi_uang_muka70 WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.transaksi_dp_pemasok77 WHERE perusahaan_id=p_t$a$)
 LOOP
  SELECT prosrc,pg_get_functiondef(oid),to_jsonb(pg_proc)-'prosrc'INTO STRICT src,definition,attrs
  FROM pg_proc WHERE oid=to_regprocedure(sig)AND proowner='lajur_pilot_owner'::regrole AND proconfig=ARRAY['search_path=pg_catalog'];
  IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 OR(length(definition)-length(replace(definition,src,'')))/length(src)<>1 THEN
   RAISE EXCEPTION 'Exact pre-delta fence anchor absent: %',sig;END IF;
  EXECUTE replace(definition,src,replace(src,anchor,replacement));
  SELECT to_jsonb(pg_proc)-'prosrc'INTO STRICT after_attrs FROM pg_proc WHERE oid=to_regprocedure(sig);
  IF attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Fence attributes changed: %',sig;END IF;
 END LOOP;
END $fences$;

-- Additive composition for the ACTUAL76 guard. No old source branch is removed.
-- Positional arguments preserve its exact original names/attributes/ACL/OID.
DO $nonce_guard$DECLARE src text;definition text;attrs jsonb;after_attrs jsonb;body text:=$body$
BEGIN
 IF EXISTS(SELECT FROM lajur.transaksi_dp_pemasok77 WHERE perusahaan_id=$1 AND permintaan_id=ANY($2))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai sumber DP pemasok';END IF;
 PERFORM lajur._cek_kunci_transfer_inti76_dp77($1,$2);
END
$body$;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(pg_proc)-'prosrc'INTO STRICT src,definition,attrs FROM pg_proc
 WHERE oid=to_regprocedure('lajur.cek_kunci_transfer(uuid,uuid[])')AND proowner='lajur_pilot_owner'::regrole
 AND proconfig=ARRAY['search_path=pg_catalog'];
 IF(length(definition)-length(replace(definition,src,'')))/length(src)<>1 THEN RAISE EXCEPTION 'Cannot compose actual nonce guard';END IF;
 EXECUTE replace(definition,src,body);
 SELECT to_jsonb(pg_proc)-'prosrc'INTO STRICT after_attrs FROM pg_proc WHERE oid=to_regprocedure('lajur.cek_kunci_transfer(uuid,uuid[])');
 IF attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Nonce guard attributes changed';END IF;
END $nonce_guard$;

CREATE FUNCTION lajur._jaga_receipt_dp_pemasok77()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE root lajur.transaksi_dp_pemasok77%ROWTYPE;origin lajur.transaksi_dp_pemasok77%ROWTYPE;balance jsonb;
 invoice record;paid record;old_source record;n integer;dr numeric;cr numeric;
BEGIN
 SELECT *INTO STRICT old_source FROM lajur._sumber_jurnal_inti76_dp77(NEW.perusahaan_id,NEW.id);
 IF old_source.mesin<>'LAMA'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Receipt DP pemasok menduplikasi sumber jurnal lama';END IF;
 SELECT *INTO STRICT root FROM lajur.transaksi_dp_pemasok77 WHERE(perusahaan_id,id,jenis)=(NEW.perusahaan_id,NEW.dp_id,'dp');
 IF(root.pemasok_id,root.akun_dp)IS DISTINCT FROM(NEW.pemasok_id,NEW.akun_dp)
 OR NEW.id<>NEW.jurnal_id OR NOT EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.request_aset_kandidat r
 ON(r.perusahaan_id,r.hasil_id,r.permintaan_id)=(j.perusahaan_id,j.id,j.permintaan_id)
 WHERE(j.perusahaan_id,j.id,j.permintaan_id,j.diposting_oleh,r.pengguna_id,r.jalur,r.payload)=(NEW.perusahaan_id,NEW.id,NEW.permintaan_id,NEW.pengguna_id,NEW.pengguna_id,'nonstok',NEW.payload))THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber DP pemasok tidak memiliki jurnal/request kanonis tunggal';END IF;
 SELECT count(*),coalesce(sum(debit),0),coalesce(sum(kredit),0)INTO n,dr,cr FROM lajur.baris_jurnal
 WHERE(perusahaan_id,jurnal_id)=(NEW.perusahaan_id,NEW.id);
 IF n<>2 OR dr<>NEW.jumlah OR cr<>NEW.jumlah OR EXISTS(SELECT FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(NEW.perusahaan_id,NEW.id)
 AND NOT((akun=NEW.snapshot->>'debit'AND debit=NEW.jumlah AND kredit=0)OR(akun=NEW.snapshot->>'kredit'AND debit=0 AND kredit=NEW.jumlah)))THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal DP pemasok tidak cocok dengan receipt sumber';END IF;
 balance:=lajur._saldo_dp_pemasok77(NEW.perusahaan_id,NEW.dp_id);
 IF NEW.jenis='balik'THEN
  SELECT *INTO STRICT origin FROM lajur.transaksi_dp_pemasok77 WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.asal_id);
  IF origin.jenis='balik'OR(origin.dp_id,origin.pemasok_id,origin.jumlah,origin.tanggal,origin.tagihan26_id,origin.tagihan26_versi)
  IS DISTINCT FROM(NEW.dp_id,NEW.pemasok_id,NEW.jumlah,NEW.tanggal,NEW.tagihan26_id,NEW.tagihan26_versi)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik DP pemasok tidak sesuai sumber';END IF;
 END IF;
 IF NEW.tagihan26_id IS NOT NULL THEN
  SELECT *INTO STRICT invoice FROM lajur._sumber_tagihan_pembelian65(NEW.perusahaan_id,NEW.tagihan26_id);
  SELECT *INTO STRICT paid FROM lajur._saldo_pembayaran_pembelian65(NEW.perusahaan_id,NEW.tagihan26_id);
  IF invoice.total-invoice.alokasi_dp-paid.dibayar<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembayaran/alokasi melampaui tagihan26';END IF;
 END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_receipt_dp_pemasok77()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER receipt_sah77 AFTER INSERT ON lajur.transaksi_dp_pemasok77
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_receipt_dp_pemasok77();

CREATE FUNCTION lajur._jaga_koreksi_tagihan_dp_pemasok77()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 IF NEW.asal_id IS NOT NULL AND EXISTS(SELECT FROM lajur.transaksi_dp_pemasok77 e
 WHERE e.perusahaan_id=NEW.perusahaan_id AND e.tagihan26_id IN(NEW.asal_id,NEW.akar_id)AND e.jenis='alokasi'
 AND NOT EXISTS(SELECT FROM lajur.transaksi_dp_pemasok77 b WHERE(b.perusahaan_id,b.asal_id)=(e.perusahaan_id,e.id)))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan masih memakai DP pemasok; balikkan alokasi dahulu';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_koreksi_tagihan_dp_pemasok77()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER dependensi_dp_pemasok77 AFTER INSERT ON lajur.pembelian_barang_stok
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_koreksi_tagihan_dp_pemasok77();
