-- PRIVATE successor candidate. Requires reviewed77 registry/seal, not standalone.
-- Keep the existing reader and ALL its validation as the first operation.
ALTER FUNCTION lajur.baca_uang_muka_pembelian70(text,jsonb)RENAME TO _baca_uang_muka_inti76_77;
REVOKE ALL ON FUNCTION lajur._baca_uang_muka_inti76_77(text,jsonb)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur.baca_uang_muka_pembelian70(p_kind text,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE result jsonb;
BEGIN
 result:=lajur._baca_uang_muka_inti76_77(p_kind,p);
 IF p_kind='order'THEN result:=result||lajur.proyeksi_default_pembelian77();END IF;
 RETURN result;
END $$;
ALTER FUNCTION lajur.baca_uang_muka_pembelian70(text,jsonb)OWNER TO lajur_pilot_owner;
REVOKE ALL ON FUNCTION lajur.baca_uang_muka_pembelian70(text,jsonb)
 FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.baca_uang_muka_pembelian70(text,jsonb)TO lajur_pilot_a,lajur_pilot_b;
-- Real company-principal ACL, exact70/76 successor registry and native compatibility
-- must be validated together before activation. No deployment or public grant here.
