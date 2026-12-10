-- Atomic adapter only: the existing core27 writes both payment/journal legs.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._status_koreksi73(t uuid,a uuid,role_id oid,key uuid,expected jsonb DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE c lajur.koreksi_pembayaran73%ROWTYPE;r lajur.request_aset_kandidat%ROWTYPE;BEGIN
 SELECT *INTO c FROM lajur.koreksi_pembayaran73 x WHERE(x.perusahaan_id,x.permintaan_id)=(t,key);
 IF FOUND THEN
  IF(c.pengguna_id,c.prinsipal,c.prinsipal_oid)IS DISTINCT FROM(a,session_user::name,role_id)THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Permintaan milik pengguna lain';END IF;
  IF expected IS NOT NULL AND expected IS DISTINCT FROM c.payload THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan memakai isian berbeda';END IF;
  RETURN jsonb_build_object('document_id',c.akar_id,'event_id',c.id,'revision',c.revisi,'number',c.snapshot->>'number','replayed',true);
 END IF;
 SELECT *INTO r FROM lajur.request_aset_kandidat x WHERE(x.perusahaan_id,x.permintaan_id,x.jalur)=(t,key,'supplier_money71_cancel');
 IF FOUND AND r.payload->>'purpose'='cancel_unconfirmed_single_payment73'THEN
  IF(r.pengguna_id,r.payload->>'principal',(r.payload->>'principal_oid')::oid)IS DISTINCT FROM(a,session_user::text,role_id)THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Permintaan milik pengguna lain';END IF;
  IF expected IS NOT NULL AND expected IS DISTINCT FROM r.payload->'original_command'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan memakai isian berbeda';END IF;
  RETURN jsonb_build_object('state','cancelled','request_id',key);
 END IF;
 RETURN NULL;
END $$;

CREATE FUNCTION lajur._simpan_koreksi73(p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE p jsonb:=lajur._perintah_koreksi73(p_raw);t uuid;a uuid;role_id oid;root uuid:=(p->>'document_id')::uuid;event uuid:=(p->>'event_id')::uuid;
 key uuid:=(p->>'request_id')::uuid;inverse_key uuid;post_key uuid;inverse_id uuid;post_id uuid;keys uuid[];ids uuid[];
 known jsonb;state jsonb;leaf lajur.pembayaran_pembelian%ROWTYPE;plan jsonb;input jsonb;account text;snap jsonb;result uuid;BEGIN
 IF current_setting('transaction_isolation')<>'read committed'OR current_setting('transaction_read_only')<>'off'THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Koreksi memerlukan satu transaksi READ COMMITTED baru';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF p->>'company_id'IS DISTINCT FROM t::text THEN RAISE NO_DATA_FOUND;END IF;
 IF jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR p->>'fingerprint'!~'^[0-9a-f]{64}$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa dampak sebelum Simpan';END IF;
 inverse_id:=lajur._kunci_anak_pembelian65(event,root,'inverse73');post_id:=lajur._kunci_anak_pembelian65(event,root,'posting73');
 inverse_key:=lajur._kunci_anak_pembelian65(key,event,'inverse73');post_key:=lajur._kunci_anak_pembelian65(key,event,'posting73');
 keys:=ARRAY[key,inverse_key,post_key];ids:=ARRAY[event,inverse_id,post_id];
 IF(SELECT count(DISTINCT x)FROM unnest(keys||ids||ARRAY[root])x)<>7 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas koreksi bertabrakan';END IF;
 PERFORM lajur._kunci_request_aset62(t,keys);PERFORM lajur.kunci_request_stok26(t,keys);
 known:=lajur._status_koreksi73(t,a,role_id,key,p);
 IF known IS NOT NULL THEN
  IF known->>'state'='cancelled'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah ditutup tanpa posting';END IF;RETURN known;
 END IF;
 PERFORM lajur.validasi_request_stok26(t,keys);
 IF EXISTS(SELECT FROM lajur.koreksi_pembayaran73 c WHERE c.perusahaan_id=t AND c.xmin::text::numeric=mod(pg_current_xact_id_if_assigned()::text::numeric,4294967296))THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Satu transaksi hanya boleh memuat satu koreksi pembayaran';END IF;
 IF NOT lajur.klaim_request_aset_kandidat(key,'supplier_money71',p,event)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan dipakai jalur lain';END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/koreksi-pembayaran73/'||t::text||'/'||root::text,0));
 state:=lajur._akar_pembayaran73(t,root);
 SELECT *INTO STRICT leaf FROM lajur.pembayaran_pembelian x WHERE(x.perusahaan_id,x.id)=(t,(state->'leaf'->>'id')::uuid);
 input:=CASE WHEN p->>'action'='delete'THEN lajur._input_pembayaran73(t,leaf.id)ELSE p->'input'END;
 -- Match and correction share these exact account mutexes; acquire sorted.
 FOR account IN SELECT DISTINCT v FROM unnest(ARRAY[leaf.akun_kas,input->>'cash_account'])v ORDER BY v LOOP
  PERFORM pg_advisory_xact_lock(hashtextextended('kasbank7/account/'||t::text||'/'||account,0));
  PERFORM 1 FROM lajur.kas_bank_revisi r WHERE(r.perusahaan_id,r.akun)=(t,account)FOR UPDATE;
 END LOOP;
 PERFORM lajur._kunci_sumber_tagihan_pembelian65(t,leaf.tagihan_id);
 PERFORM lajur.kunci_dokumen_stok26(t,ids,ARRAY[root,leaf.id,leaf.tagihan_id]);
 PERFORM 1 FROM lajur.rekening r WHERE r.perusahaan_id=t AND r.kode IN(leaf.akun_kas,input->>'cash_account',leaf.akun_utang)ORDER BY r.kode FOR SHARE;
 PERFORM 1 FROM lajur.periode r WHERE r.perusahaan_id=t ORDER BY r.id FOR SHARE;
 plan:=lajur._rencana_koreksi73(t,a,p);
 IF encode(sha256(convert_to(plan::text,'UTF8')),'hex')IS DISTINCT FROM p->>'fingerprint'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran, sisa, rekening atau periode berubah. Periksa dampak terbaru; isian tetap';END IF;
 INSERT INTO lajur.koreksi_pembayaran73(perusahaan_id,akar_id,revisi,id,asal_id,pembalik_id,pengganti_id,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,aksi,payload,snapshot)
 VALUES(t,root,(p->>'revision')::integer+1,event,leaf.id,inverse_id,CASE WHEN p->>'action'<>'delete'THEN post_id END,key,a,session_user::name,role_id,p->>'action',p,plan);
 snap:=lajur.snapshot_hapus_pembayaran_pembelian(inverse_id,leaf.tagihan_id,leaf.id,p->>'reason');
 result:=lajur._simpan_pembayaran27(inverse_id,leaf.tagihan_id,inverse_key,encode(sha256(convert_to(snap::text,'UTF8')),'hex'),NULL,NULL,NULL,p->>'reason',leaf.id);
 IF result IS DISTINCT FROM inverse_id THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti pembalik tidak sesuai';END IF;
 IF p->>'action'<>'delete'THEN
  snap:=lajur.snapshot_pembayaran_pembelian(post_id,leaf.tagihan_id,leaf.tanggal,input->>'cash_account',(input->>'amount_minor')::bigint,input->>'reference');
  result:=lajur._simpan_pembayaran27(post_id,leaf.tagihan_id,post_key,encode(sha256(convert_to(snap::text,'UTF8')),'hex'),leaf.tanggal,input->>'cash_account',(input->>'amount_minor')::bigint,input->>'reference',NULL);
  IF result IS DISTINCT FROM post_id THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti pengganti tidak sesuai';END IF;
 END IF;
 RETURN jsonb_build_object('document_id',root,'event_id',event,'revision',(p->>'revision')::integer+1,'number',plan->>'number','replayed',false);
END $$;

CREATE FUNCTION lajur._jaga_koreksi73()RETURNS trigger
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE c lajur.koreksi_pembayaran73%ROWTYPE;s lajur.pembayaran_pembelian%ROWTYPE;b lajur.pembayaran_pembelian%ROWTYPE;n lajur.pembayaran_pembelian%ROWTYPE;
 plan jsonb;claim lajur.request_aset_kandidat%ROWTYPE;ctx record;BEGIN
 SELECT *INTO STRICT c FROM lajur.koreksi_pembayaran73 x WHERE(x.perusahaan_id,x.id)=(NEW.perusahaan_id,NEW.id);
 SELECT *INTO STRICT ctx FROM lajur._konteks_pemesanan44();
 IF(c.perusahaan_id,c.pengguna_id,c.prinsipal,c.prinsipal_oid,c.waktu)IS DISTINCT FROM(ctx.perusahaan_id,ctx.pengguna_id,session_user::name,ctx.prinsipal_oid,CURRENT_TIMESTAMP)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Aktor audit koreksi tidak sesuai';END IF;
 SELECT *INTO STRICT s FROM lajur.pembayaran_pembelian x WHERE(x.perusahaan_id,x.id)=(c.perusahaan_id,c.asal_id);
 SELECT *INTO STRICT b FROM lajur.pembayaran_pembelian x WHERE(x.perusahaan_id,x.id)=(c.perusahaan_id,c.pembalik_id);
 SELECT *INTO claim FROM lajur.request_aset_kandidat x WHERE(x.perusahaan_id,x.permintaan_id)=(c.perusahaan_id,c.permintaan_id);
 IF(c.akar_id,c.id,c.revisi,c.aksi,c.permintaan_id)IS DISTINCT FROM((c.payload->>'document_id')::uuid,(c.payload->>'event_id')::uuid,(c.payload->>'revision')::integer+1,c.payload->>'action',(c.payload->>'request_id')::uuid)
 OR(claim.jalur,claim.pengguna_id,claim.hasil_id,claim.payload)IS DISTINCT FROM('supplier_money71',c.pengguna_id,c.id,c.payload)
 OR c.pembalik_id IS DISTINCT FROM lajur._kunci_anak_pembelian65(c.id,c.akar_id,'inverse73')
 OR(b.jenis,b.asal_id,b.tagihan_id,b.tanggal,b.akun_kas,b.akun_utang,b.jumlah,b.pengguna_id,b.waktu,b.permintaan_id,b.referensi)
 IS DISTINCT FROM('balik',s.id,s.tagihan_id,s.tanggal,s.akun_kas,s.akun_utang,s.jumlah,c.pengguna_id,CURRENT_TIMESTAMP,lajur._kunci_anak_pembelian65(c.permintaan_id,c.id,'inverse73'),c.payload->>'reason')THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pasangan pembalik atau klaim koreksi tidak sesuai';END IF;
 IF c.aksi='update'THEN
  SELECT *INTO STRICT n FROM lajur.pembayaran_pembelian x WHERE(x.perusahaan_id,x.id)=(c.perusahaan_id,c.pengganti_id);
  IF c.pengganti_id IS DISTINCT FROM lajur._kunci_anak_pembelian65(c.id,c.akar_id,'posting73')
  OR(n.jenis,n.asal_id,n.tagihan_id,n.tanggal,n.akun_utang,n.jumlah,n.akun_kas,n.referensi,n.pengguna_id,n.waktu,n.permintaan_id)
  IS DISTINCT FROM('bayar',NULL::uuid,s.tagihan_id,s.tanggal,s.akun_utang,(c.payload->'input'->>'amount_minor')::bigint,c.payload->'input'->>'cash_account',c.payload->'input'->>'reference',c.pengguna_id,CURRENT_TIMESTAMP,lajur._kunci_anak_pembelian65(c.permintaan_id,c.id,'posting73'))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembayaran pengganti tidak sesuai';END IF;
 ELSIF c.pengganti_id IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hapus tidak boleh mempunyai pembayaran pengganti';END IF;
 plan:=lajur._rencana_koreksi73(c.perusahaan_id,c.pengguna_id,c.payload,c.id);
 IF plan IS DISTINCT FROM c.snapshot OR encode(sha256(convert_to(plan::text,'UTF8')),'hex')IS DISTINCT FROM c.payload->>'fingerprint'
 OR c.asal_id IS DISTINCT FROM(plan->'state'->'leaf'->>'id')::uuid THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot final koreksi pembayaran tidak sesuai';END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER koreksi_lengkap73 AFTER INSERT ON lajur.koreksi_pembayaran73
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_koreksi73();

CREATE FUNCTION lajur.pratinjau_koreksi_pembayaran73(p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$DECLARE k record;plan jsonb;BEGIN
 SELECT *INTO STRICT k FROM lajur._konteks_pemesanan44();plan:=lajur._rencana_koreksi73(k.perusahaan_id,k.pengguna_id,p);
 RETURN plan->'preview'||jsonb_build_object('fingerprint',encode(sha256(convert_to(plan::text,'UTF8')),'hex'));
END $$;
CREATE FUNCTION lajur.simpan_koreksi_pembayaran73(p jsonb)RETURNS jsonb
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$SELECT lajur._simpan_koreksi73(p)$$;
REVOKE ALL ON FUNCTION lajur._status_koreksi73(uuid,uuid,oid,uuid,jsonb),lajur._simpan_koreksi73(jsonb),lajur._jaga_koreksi73(),
 lajur.pratinjau_koreksi_pembayaran73(jsonb),lajur.simpan_koreksi_pembayaran73(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
