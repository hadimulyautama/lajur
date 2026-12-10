-- Extend the one canonical journal-number resolver. Never renumber history.
SET LOCAL ROLE lajur_pilot_owner;
ALTER FUNCTION lajur._sumber_nomor_jurnal37(uuid,uuid)RENAME TO _sumber_nomor_jurnal_inti70_71;
REVOKE ALL ON FUNCTION lajur._sumber_nomor_jurnal_inti70_71(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur._sumber_nomor_jurnal37(p_perusahaan uuid,p_jurnal uuid)
RETURNS TABLE(mesin text,peristiwa_id uuid,kaki text,asal_jurnal uuid)
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE old_source record;current_leg lajur.leg_uang_pemasok71%ROWTYPE;origin_journal uuid;
BEGIN
 SELECT *INTO STRICT old_source FROM lajur._sumber_nomor_jurnal_inti70_71(p_perusahaan,p_jurnal);
 SELECT e.*INTO current_leg FROM lajur.leg_uang_pemasok71 e WHERE(e.perusahaan_id,e.jurnal_id)=(p_perusahaan,p_jurnal);
 IF NOT FOUND THEN RETURN QUERY SELECT old_source.mesin,old_source.peristiwa_id,old_source.kaki,old_source.asal_jurnal;RETURN;END IF;
 IF old_source.mesin<>'LAMA'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal mempunyai lebih dari satu sumber bisnis';END IF;
 IF current_leg.asal_id IS NOT NULL THEN
  SELECT e.jurnal_id INTO STRICT origin_journal FROM lajur.leg_uang_pemasok71 e WHERE(e.perusahaan_id,e.id)=(p_perusahaan,current_leg.asal_id);
 END IF;
 RETURN QUERY SELECT CASE current_leg.jenis WHEN'advance_refund'THEN'RDP'ELSE'BPB'END,current_leg.versi_id,
  CASE WHEN current_leg.asal_id IS NULL THEN'catat'ELSE'balik'END,origin_journal;
END $$;
REVOKE ALL ON FUNCTION lajur._sumber_nomor_jurnal37(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
