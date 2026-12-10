-- Candidate71 guards: payment history includes immutable bulk allocations.
-- Run after0071_supplier_money.sql. No posting, reader balance, public grant,
-- marker or role change is introduced here. Every original function retains
-- its OID, signature, attributes and ACL; unknown predecessor source fails.
SET LOCAL ROLE lajur_pilot_owner;

DO $guards71$DECLARE sig text;before_hash text;after_hash text;anchor text;replacement text;
 src text;definition text;attrs jsonb;observed text;after_attrs jsonb;
BEGIN
 FOR sig,before_hash,after_hash,anchor,replacement IN VALUES
('lajur._snapshot_uang_barang70(uuid,uuid,text,jsonb,uuid)','f253ef73c50fc3e33cf2cfbbcda209b7f9fd9bc89e47d2ea0d5063e9bdf60ab5','407b32aa82a0a09bdc7bf12f704548845091ce2dd91b091c6225743b173f1399',$a$   IF pool.terpakai<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP masih terpakai; hapus atau koreksi alokasi dahulu';END IF;$a$,$r$   IF EXISTS(SELECT FROM lajur._refund_dp71(t,'goods_order',p_root,src.id)WHERE jumlah>0)THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP mempunyai refund aktif; koreksi atau hapus refund terlebih dahulu';END IF;
   IF pool.terpakai<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP masih terpakai; hapus atau koreksi alokasi dahulu';END IF;$r$)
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
