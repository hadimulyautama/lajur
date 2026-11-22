-- Run by the function owner through the separately authorized migrator.
-- Do not drop audit records or leave an unaudited writable draft table.
CREATE OR REPLACE FUNCTION lajur_identity.audit_draft_change() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $function$
BEGIN
  RAISE EXCEPTION 'draft writes unavailable' USING ERRCODE='42501';
END
$function$;
