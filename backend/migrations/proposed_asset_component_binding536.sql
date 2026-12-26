-- Exact reviewed-writer compatibility536; every114 component object remains checked.
-- No unconditional token, disabled guard, business DML, grant, role or schema addition.
DO $binding536$DECLARE f oid:=to_regprocedure('lajur._kontrak_shared_penyesuaian_aset()');s text;d text;a jsonb;b jsonb;BEGIN
 SELECT prosrc,pg_get_functiondef(oid),to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT s,d,a FROM pg_proc p WHERE oid=f;
 IF encode(sha256(convert_to(s,'UTF8')),'hex')<>'399cbafb9b9797649907040d74ac69bbdac55eae5b6952fe50c3288aaaeeb8d2' OR pg_get_userbyid((a->>'proowner')::oid)<>'lajur_pilot_owner'
 OR(length(s)-length(replace(s,'fe05361aa0726385e1c6ab5b5236b30580c75adee88c6a07edf9f00ee3857751','')))/64<>1 THEN RAISE EXCEPTION 'Exact component contract predecessor required';END IF;
 -- Evidence534 proves reverting only the approved historical writer body in a
 -- read-only metadata expression reproduces the existing expected114 digest.
 EXECUTE replace(d,s,replace(s,'fe05361aa0726385e1c6ab5b5236b30580c75adee88c6a07edf9f00ee3857751','edb68102c4b955cc259ba71a0dd0d829c377bb7fa277b170c812d52dc7897338'));
 SELECT to_jsonb(p)-ARRAY['prosrc','probin']INTO STRICT b FROM pg_proc p WHERE oid=f;
 IF a IS DISTINCT FROM b OR(SELECT encode(sha256(convert_to(prosrc,'UTF8')),'hex')FROM pg_proc WHERE oid=f)<>'cfa8bd79631916d36b367b7062e141379e496444b91550652c89abde602b6241' THEN RAISE EXCEPTION 'Component contract OID/ACL/ABI or body changed';END IF;
 IF lajur.kontrak_penyesuaian_aset()IS DISTINCT FROM'asset-adjustment/prospective-components/v1' THEN RAISE EXCEPTION 'Complete114 owner contract remains unproven';END IF;
END $binding536$;
