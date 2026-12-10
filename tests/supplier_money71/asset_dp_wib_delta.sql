-- Candidate71 guards: payment history includes immutable bulk allocations.
-- Run after0071_supplier_money.sql. No posting, reader balance, public grant,
-- marker or role change is introduced here. Every original function retains
-- its OID, signature, attributes and ACL; unknown predecessor source fails.
SET LOCAL ROLE lajur_pilot_owner;

DO $guards71$DECLARE sig text;before_hash text;after_hash text;anchor text;replacement text;
 src text;definition text;attrs jsonb;observed text;after_attrs jsonb;
BEGIN
 FOR sig,before_hash,after_hash,anchor,replacement IN VALUES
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
