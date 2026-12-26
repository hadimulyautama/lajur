-- Integrator-owned PRIVATE source37 adapter, after exact Tim Dua10_journal_events.
-- Not a registered migration. No grant, journal write, renumbering or new engine.
CREATE FUNCTION lajur._sumber_jurnal_penyesuaian(t uuid,p_journal uuid)
RETURNS TABLE(mesin text,peristiwa_id uuid,kaki text,asal_jurnal uuid)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE e jsonb;event_key uuid;BEGIN
 e:=lajur._peristiwa_jurnal_penyesuaian(t,p_journal);
 IF e IS NULL THEN RETURN;END IF;
 IF jsonb_typeof(e)IS DISTINCT FROM'object'
 OR(e->>'contract',e->>'module',e->>'company',e->>'journal_id')
 IS DISTINCT FROM('asset-adjustment-event/v1-private','aset_penyesuaian',t::text,p_journal::text)
 OR(e->>'kind'IN('renovasi','ganti_komponen','penyusutan'))IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Peristiwa penyesuaian tidak cocok sumber jurnal';END IF;
 event_key:=lajur._uuid_penyesuaian_aset(e->>'event_id');
 IF event_key IS NULL OR event_key IS DISTINCT FROM p_journal THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas peristiwa penyesuaian tidak cocok jurnal';END IF;
 -- The source-owned reader checks the exact allocation/formula and rejects
 -- duplicate event claims. The outer canonical resolver requires old=LAMA.
 -- New adjustments use existing accounting engines/sequence namespaces.
 -- No reversal is inferred from a memo or sign. A future reversal needs an
 -- explicit source-owned linked event and a reviewed adapter revision.
 RETURN QUERY SELECT CASE WHEN e->>'kind'='penyusutan'THEN'SUSUT'ELSE'AT'END,event_key,'catat'::text,NULL::uuid;
END $$;
REVOKE ALL ON FUNCTION lajur._sumber_jurnal_penyesuaian(uuid,uuid)
FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
