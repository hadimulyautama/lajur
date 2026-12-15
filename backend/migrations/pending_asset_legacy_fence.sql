-- PRIVATE final storage fence for legacy routes, including direct/manual and
-- worker callers. Original writer remains the writer. Never acquire an
-- acquisition/configuration lock late in a trigger: require the lock already
-- held by its canonical owner, then inspect the freshly committed revision.
CREATE FUNCTION lajur._fence_aset_lama108(t uuid,p_asset uuid,p_action text,p_day date DEFAULT NULL)RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE acquisition uuid;h bigint;managed boolean;pending_source boolean;BEGIN
 PERFORM lajur._konteks_hook_penyesuaian(t,NULL);
 IF p_asset IS NULL OR p_action IS NULL OR p_action NOT IN('posting','plan','activation','correction','profile','recognition_reversal','return','mode')THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas fence aset lama tidak sah';END IF;
 SELECT a.id INTO acquisition FROM lajur.perolehan_nonstok_kandidat a WHERE(a.perusahaan_id,a.aset_id)=(t,p_asset);
 -- Initial register/profile before its first acquisition cannot have an adopted
 -- book. All later profile changes are serialized by the same config namespace.
 IF acquisition IS NULL THEN
  IF EXISTS(SELECT FROM lajur.revisi_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Induk penyesuaian kehilangan pengakuan asal';END IF;
  RETURN;
 END IF;
 IF p_action='mode'THEN
  -- Existing register writer holds this advisory lock and the asset row FOR
  -- UPDATE. New adoption already takes the same row FOR SHARE after acquisition.
  h:=hashtextextended('aset-register/asset/'||t::text||'/'||p_asset::text,0);
 ELSE
  -- Profile writer uses a per-asset config lock, not a company-exclusive lock;
  -- the existing acquisition lock is its common serialization with adoption.
  h:=hashtextextended('nonstok/acquisition/'||t::text||'/'||acquisition::text,0);
 END IF;
 IF NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND objsubid=1
  AND classid=((h>>32)&4294967295)::oid AND objid=(h&4294967295)::oid AND mode='ExclusiveLock')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penulisan aset memerlukan kunci sumber kanonis sebelum mutasi';END IF;
 SELECT EXISTS(SELECT FROM lajur.revisi_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset)),
 EXISTS(SELECT FROM lajur.alokasi_perbaikan_pembelian x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset)
   AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 inv WHERE(inv.perusahaan_id,inv.asal_id)=(t,x.peristiwa_id)))
 INTO managed,pending_source;
 IF p_action='posting'THEN
  IF p_day IS NULL OR NOT isfinite(p_day)OR lajur._aset_susut_lama_berlaku(t,p_asset,p_day)IS NOT TRUE THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal ini memakai rencana pengganti; penyusutan lama tidak boleh diposting';END IF;
 ELSIF managed OR(pending_source AND p_action IN('profile','recognition_reversal','return','mode'))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aset memiliki penyesuaian atau sumber perbaikan aktif; gunakan tindakan sumber terkait, histori lama tetap';
 END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._fence_aset_lama108(uuid,uuid,text,date)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._jaga_fakta_aset_lama108()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;parent uuid;action text;day date;v jsonb:=to_jsonb(NEW);kind text;BEGIN
 t:=(v->>'perusahaan_id')::uuid;
 IF TG_TABLE_NAME='event_nonstok_kandidat'THEN
  IF v->>'jenis'<>'balik'THEN RETURN NEW;END IF;
  SELECT x.jenis INTO STRICT kind FROM lajur.event_nonstok_kandidat x WHERE(x.perusahaan_id,x.id)=(t,(v->>'asal_id')::uuid);
  IF kind<>'akui'THEN RETURN NEW;END IF;
  SELECT h.aset_id INTO STRICT parent FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.id)=(t,(v->>'perolehan_id')::uuid);
  action:='recognition_reversal';
 ELSIF TG_TABLE_NAME='item_retur_aset74'THEN
  SELECT x.aset_id INTO STRICT parent FROM lajur.identitas_unit_pembelian65 x WHERE(x.perusahaan_id,x.dokumen_id,x.unit_id)=(t,(v->>'tagihan_id')::uuid,(v->>'unit_id')::uuid);
  action:='return';
 ELSIF TG_TABLE_NAME='aset_register'THEN
  IF NEW.mode IS NOT DISTINCT FROM OLD.mode THEN RETURN NEW;END IF;
  parent:=(v->>'id')::uuid;action:='mode';
 ELSE
  parent:=(v->>'aset_id')::uuid;
  action:=CASE TG_TABLE_NAME WHEN'entry_susut_kandidat'THEN'posting'WHEN'rencana_susut_aset_kandidat'THEN'plan'
   WHEN'audit_rencana_susut_kandidat'THEN'plan'WHEN'review_susut_posting_kandidat'THEN'activation'
   WHEN'koreksi_susut_kandidat'THEN'correction'WHEN'profil_akun_aset62'THEN'profile'END;
 END IF;
 IF TG_TABLE_NAME='entry_susut_kandidat'THEN day:=(v->>'tanggal')::date;END IF;
 PERFORM lajur._fence_aset_lama108(t,parent,action,day);
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION lajur._jaga_fakta_aset_lama108()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
DO $legacy_fences$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['entry_susut_kandidat','rencana_susut_aset_kandidat','audit_rencana_susut_kandidat','review_susut_posting_kandidat','koreksi_susut_kandidat','profil_akun_aset62','event_nonstok_kandidat','item_retur_aset74']LOOP
  EXECUTE format('CREATE TRIGGER jaga_fakta_aset_lama108 BEFORE INSERT ON lajur.%I FOR EACH ROW EXECUTE FUNCTION lajur._jaga_fakta_aset_lama108()',n);
 END LOOP;
END $legacy_fences$;
CREATE TRIGGER jaga_fakta_aset_lama108 BEFORE UPDATE OF mode ON lajur.aset_register
 FOR EACH ROW EXECUTE FUNCTION lajur._jaga_fakta_aset_lama108();
