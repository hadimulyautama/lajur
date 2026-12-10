-- Candidate71 guards: payment history includes immutable bulk allocations.
-- Run after0071_supplier_money.sql. No posting, reader balance, public grant,
-- marker or role change is introduced here. Every original function retains
-- its OID, signature, attributes and ACL; unknown predecessor source fails.
SET LOCAL ROLE lajur_pilot_owner;

DO $guards71$DECLARE sig text;before_hash text;after_hash text;anchor text;replacement text;
 src text;definition text;attrs jsonb;observed text;after_attrs jsonb;
BEGIN
 FOR sig,before_hash,after_hash,anchor,replacement IN VALUES
('lajur._snapshot_balik_pembelian26(uuid,uuid,text,bigint)','755b98e7f16b803f2284c56071f64974aa3c4b612601b255911d0057958d46e9','be0021d013d5c21407b7d68653fd3cd1fd8c8601da0bcec615b4320d53fcaadc',$a$SELECT FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,tagihan_id)=(t,p_asal)$a$,$r$SELECT FROM lajur._pembayaran_pembelian71()WHERE(perusahaan_id,tagihan_id)=(t,p_asal)$r$),
('lajur._snapshot_penyelesaian_inti69_70(jsonb)','902e6ee5b71ccfb39f5962f0591ca2da4b7a4ea4d098186d5555f9e18d167a89','c845234cdf5388b236fb335df994d0fe0c9bbbc55b0e4e89b073d636effff820',$a$SELECT FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,tagihan_id)=(t,doc)$a$,$r$SELECT FROM lajur._pembayaran_pembelian71()WHERE(perusahaan_id,tagihan_id)=(t,doc)$r$),
('lajur._snapshot_keuangan_pembelian65(uuid,uuid,text,jsonb,uuid)','d0c86d339089370383d8dea188e4d7f07cf6e616373284bd523f867ef1ae529d','aa5bb2b6a038ef2dcb0c88035187ef306f4513e1c0d8b503ad46a55a49f13304',$a$  IF src.jenis='akui'THEN
$a$,$r$  IF src.jenis='akui'THEN
   IF EXISTS(SELECT FROM lajur.alokasi_bayar_pemasok71 x WHERE(x.perusahaan_id,x.tagihan_id)=(t,p_doc))THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan memiliki riwayat pembayaran gabungan; tangani pembayaran melalui dokumen asal';END IF;
$r$),
('lajur._snapshot_uang_barang70(uuid,uuid,text,jsonb,uuid)','f253ef73c50fc3e33cf2cfbbcda209b7f9fd9bc89e47d2ea0d5063e9bdf60ab5','407b32aa82a0a09bdc7bf12f704548845091ce2dd91b091c6225743b173f1399',$a$   IF pool.terpakai<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP masih terpakai; hapus atau koreksi alokasi dahulu';END IF;$a$,$r$   IF EXISTS(SELECT FROM lajur._refund_dp71(t,'goods_order',p_root,src.id)WHERE jumlah>0)THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP mempunyai refund aktif; koreksi atau hapus refund terlebih dahulu';END IF;
   IF pool.terpakai<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP masih terpakai; hapus atau koreksi alokasi dahulu';END IF;$r$),
('lajur._snapshot_uang_muka_inti69_70(text,uuid,uuid,text,jsonb,uuid)','088e5b1ed6121ad63ac092ff4b09c88a2319e7a1186aef2fb98f55d2b31393bb','86ba899da8df5e4bd27aa617ec73463c371e86b1f8cebd3729b79b3d3b7bdfbe',$a$day>CURRENT_DATE$a$,$r$day>(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date$r$)
 LOOP
  SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc'INTO STRICT src,definition,attrs
  FROM pg_proc p WHERE p.oid=to_regprocedure(sig)
   AND p.proowner='lajur_pilot_owner'::regrole AND p.proconfig=ARRAY['search_path=pg_catalog'];
  IF encode(sha256(convert_to(src,'UTF8')),'hex')<>before_hash
  OR(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1
  OR(length(definition)-length(replace(definition,src,'')))/length(src)<>1 THEN
   RAISE EXCEPTION 'Exact70 payment guard source differs: %',sig;END IF;
  EXECUTE replace(definition,src,replace(src,anchor,replacement));
  SELECT p.prosrc,to_jsonb(p)-'prosrc'INTO STRICT observed,after_attrs FROM pg_proc p WHERE p.oid=to_regprocedure(sig);
  IF encode(sha256(convert_to(observed,'UTF8')),'hex')<>after_hash OR after_attrs IS DISTINCT FROM attrs THEN
   RAISE EXCEPTION 'Payment guard71 changed unrelated source/attributes: %',sig;END IF;
 END LOOP;
END $guards71$;

-- A receipt invoice's original deferred proof checks its journals and source,
-- but does not rerun its snapshot planner. Check bulk history at that boundary
-- too. For direct goods, jaga_pembelian_barang26 already recomputes the patched
-- _snapshot_balik_pembelian26 at constraint time. Asset parent reversal receives
-- this check as well, independent of saldo_pengadaan65's history count.
-- History is intentionally ANY history, including a later inverse. A reversed
-- payment does not erase the dependency that the old APIs already preserve.
CREATE FUNCTION lajur._jaga_perubahan_tagihan_supplier71()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;doc uuid;kind text;original_kind text;
BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 IF NEW.perusahaan_id IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan perubahan tagihan tidak sesuai';END IF;
 IF TG_TABLE_NAME='versi_penyelesaian69'THEN
  IF NEW.revisi<=1 THEN RETURN NULL;END IF;
  SELECT jenis INTO STRICT kind FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,NEW.dokumen_id);
  IF kind<>'invoice'THEN RETURN NULL;END IF;
  doc:=NEW.dokumen_id;
 ELSIF TG_TABLE_NAME='peristiwa_pembelian_aset65'THEN
  IF NEW.jenis<>'balik'THEN RETURN NULL;END IF;
  SELECT jenis INTO STRICT original_kind FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,id)=(t,NEW.asal_id);
  IF original_kind<>'akui'THEN RETURN NULL;END IF;
  doc:=NEW.dokumen_id;
 ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jenis bukti perubahan tagihan tidak sesuai';
 END IF;
 IF EXISTS(SELECT FROM lajur.alokasi_bayar_pemasok71 x WHERE(x.perusahaan_id,x.tagihan_id)=(t,doc))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan memiliki riwayat pembayaran gabungan; pembayaran tidak dipindahkan atau dihapus otomatis';END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_perubahan_tagihan_supplier71()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER jaga_pembayaran_gabungan71 AFTER INSERT ON lajur.versi_penyelesaian69
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_perubahan_tagihan_supplier71();
CREATE CONSTRAINT TRIGGER jaga_pembayaran_gabungan71 AFTER INSERT ON lajur.peristiwa_pembelian_aset65
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._jaga_perubahan_tagihan_supplier71();
