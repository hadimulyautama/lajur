-- Pinned exact72 input; preserve function OIDs, ACLs and all non-body attributes.
SET LOCAL ROLE lajur_pilot_owner;
DO $bridge73$DECLARE sig text;sha text;anchor text;replacement text;src text;definition text;attrs jsonb;after_attrs jsonb;BEGIN
 FOR sig,sha,anchor,replacement IN VALUES
 ('lajur._simpan_pembayaran27(uuid,uuid,uuid,text,date,text,bigint,text,uuid)','1d2ad371557385a337269ea989677ae1e2e9bec8d4133e87b328399ff567f0a0',
 E' SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();\n',
 E' SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();\n PERFORM lajur._validasi_kaki_koreksi73(t,p_id,p_tagihan,p_key,p_hari,p_kas,p_jumlah,p_ref,p_asal);\n'),
 ('lajur._snapshot_pembayaran27(uuid,uuid,date,text,bigint,text,uuid)','49180b682f985bf0d9c66c5da906d5d50f11883498fab7a4b2adf61487901973',
 'FROM lajur._saldo_pembayaran_pembelian65(t,h.id,p_id);','FROM lajur._saldo_bukti_koreksi73(t,h.id,p_id);'),
 ('lajur.kunci_request_stok26(uuid,uuid[])','29acb703f4150e361bc743cc8bec1d56526b7b3d2f246c8f764127ec277f7cfe',
 E'BEGIN\n',E'BEGIN\n IF lajur._prelocked_koreksi73(p_t,p_keys)THEN RETURN;END IF;\n'),
 ('lajur.kas_bank_cocok7(uuid,integer,jsonb)','39bd811987e17427214159460b49955dac4a36bde4317b5e0761c3248d0836ad',
 '  IF sign(s.jumlah_minor)<>sign(j.jumlah)THEN',
 E'  IF EXISTS(SELECT FROM lajur.koreksi_pembayaran73 c JOIN lajur.pembayaran_pembelian old ON(old.perusahaan_id,old.id)=(c.perusahaan_id,c.asal_id)WHERE(c.perusahaan_id,old.jurnal_id)=(t,journal))THEN\n   RAISE EXCEPTION USING ERRCODE=\'P0003\',MESSAGE=\'Pembayaran sumber sudah dikoreksi; pilih jurnal pembayaran aktif\';END IF;\n  IF sign(s.jumlah_minor)<>sign(j.jumlah)THEN')
 LOOP
  SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs FROM pg_proc p WHERE p.oid=to_regprocedure(sig);
  IF encode(sha256(convert_to(src,'UTF8')),'hex')IS DISTINCT FROM sha OR(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN
   RAISE EXCEPTION 'Exact72 correction bridge input differs: %',sig;END IF;
  EXECUTE replace(definition,src,replace(src,anchor,replacement));
  SELECT to_jsonb(p)-'prosrc'INTO STRICT after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure(sig);
  IF attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Correction73 attributes changed: %',sig;END IF;
 END LOOP;
END $bridge73$;

-- Add typed action/lineage facts to the already-bounded payment JSON rows.
DO $history73$DECLARE src text;definition text;attrs jsonb;after_attrs jsonb;first_anchor text;last_anchor text;BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs FROM pg_proc p
 WHERE p.oid='lajur.baca_penyelesaian_pembelian69(text,jsonb)'::regprocedure;
 first_anchor:=$a$jsonb_agg(jsonb_build_object('id',pmt.id,$a$;
 last_anchor:=$a$'Periode pembayaran asal tertutup.'END)
   ORDER BY pmt.tanggal DESC$a$;
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'b388ed23c64487eddf696ac110cae1d622482745b37bf41633d5f9f8107b1362'
 OR(length(src)-length(replace(src,first_anchor,'')))/length(first_anchor)<>1
 OR(length(src)-length(replace(src,last_anchor,'')))/length(last_anchor)<>1 THEN RAISE EXCEPTION 'Exact72 payment history reader required';END IF;
 EXECUTE replace(definition,src,replace(replace(src,first_anchor,$r$jsonb_agg(lajur._riwayat_koreksi73(t,pmt.id,jsonb_build_object('id',pmt.id,$r$),last_anchor,$r$'Periode pembayaran asal tertutup.'END))
   ORDER BY pmt.tanggal DESC$r$));
 SELECT to_jsonb(p)-'prosrc'INTO STRICT after_attrs FROM pg_proc p WHERE p.oid='lajur.baca_penyelesaian_pembelian69(text,jsonb)'::regprocedure;
 IF attrs IS DISTINCT FROM after_attrs THEN RAISE EXCEPTION 'Payment history73 attributes changed';END IF;
END $history73$;
