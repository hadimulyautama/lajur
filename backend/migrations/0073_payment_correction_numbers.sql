-- One existing number engine; both new legs share a correction event identity.
SET LOCAL ROLE lajur_pilot_owner;
ALTER FUNCTION lajur._sumber_nomor_jurnal37(uuid,uuid)RENAME TO _sumber_nomor_jurnal_inti72_73;
REVOKE ALL ON FUNCTION lajur._sumber_nomor_jurnal_inti72_73(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur._sumber_nomor_jurnal37(p_perusahaan uuid,p_jurnal uuid)
RETURNS TABLE(mesin text,peristiwa_id uuid,kaki text,asal_jurnal uuid)
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE old record;c lajur.koreksi_pembayaran73%ROWTYPE;BEGIN
 SELECT *INTO STRICT old FROM lajur._sumber_nomor_jurnal_inti72_73(p_perusahaan,p_jurnal);
 SELECT *INTO c FROM lajur.koreksi_pembayaran73 x WHERE x.perusahaan_id=p_perusahaan AND p_jurnal IN(x.pembalik_id,x.pengganti_id);
 IF NOT FOUND THEN RETURN QUERY SELECT old.mesin,old.peristiwa_id,old.kaki,old.asal_jurnal;RETURN;END IF;
 IF old.mesin IS DISTINCT FROM'BPB'OR old.peristiwa_id IS DISTINCT FROM p_jurnal THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal koreksi mempunyai sumber bisnis lain';END IF;
 RETURN QUERY SELECT 'BPB'::text,c.id,CASE WHEN p_jurnal=c.pembalik_id THEN'balik'ELSE'catat'END,
  CASE WHEN p_jurnal=c.pembalik_id THEN c.asal_id END;
END $$;
REVOKE ALL ON FUNCTION lajur._sumber_nomor_jurnal37(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
