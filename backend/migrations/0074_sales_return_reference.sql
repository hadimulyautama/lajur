-- One display projection for header/proof. The complete multiline reason stays
-- unchanged in the canonical payload/snapshot/audit; amounts never use this text.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._referensi_retur74(p_reason text)RETURNS text
LANGUAGE sql IMMUTABLE STRICT SECURITY INVOKER SET search_path=pg_catalog AS $returnref74$
 SELECT btrim(left(btrim(regexp_replace(p_reason,E'[\n\r\t]+',' ','g')),240))
$returnref74$;
REVOKE ALL ON FUNCTION lajur._referensi_retur74(text)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
