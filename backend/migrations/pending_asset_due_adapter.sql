-- PRIVATE integrator selector adapter. It does not post or activate schedules.
-- Existing aset62 remains the sole public queue/dispatcher. Native integration,
-- failed-attempt cooldown and the combined adoption seal are still mandatory.
CREATE FUNCTION lajur._aset_susut_penyesuaian_jatuh_tempo(t uuid,p_limit integer,p_except uuid[])
RETURNS SETOF jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE today_value date:=(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date;
 first_day date;parent uuid;BEGIN
 PERFORM lajur._konteks_hook_penyesuaian(t,'sistem');
 IF p_limit IS NULL OR p_limit NOT BETWEEN 1 AND 10 OR p_except IS NULL
 OR cardinality(p_except)>100 OR array_position(p_except,NULL)IS NOT NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Batas antrean komponen tidak sah';END IF;
 -- Validate takeover plans even when a legacy root is filtered from its queue.
 FOR parent IN SELECT DISTINCT s.parent_id FROM lajur.jadwal_komponen_penyesuaian_aset s
 WHERE s.perusahaan_id=t AND s.mulai<=today_value LOOP
  PERFORM lajur._aset_susut_lama_berlaku(t,parent,today_value);
 END LOOP;
 SELECT min(s.mulai)INTO first_day FROM lajur.jadwal_komponen_penyesuaian_aset s
 WHERE s.perusahaan_id=t AND s.mulai<=today_value AND NOT(s.document_id=ANY(p_except));
 IF first_day IS NULL THEN RETURN;END IF;
 -- Read exactly the same authoritative occurrence/evidence projection as close
 -- readiness. An invalid/reversed completed event blocks this plan: it is never
 -- silently skipped or treated as permission to repost the same occurrence.
 RETURN QUERY WITH obligations AS MATERIALIZED(
  SELECT x.* FROM lajur._kewajiban_susut_penyesuaian(t,first_day,today_value,today_value)x
  WHERE NOT(x.document_id=ANY(p_except))
 ), plan_head AS(
  SELECT DISTINCT ON(x.version_id)x.* FROM obligations x
  WHERE NOT x.journal_valid ORDER BY x.version_id,x.ordinal
 ), root_head AS(
  SELECT DISTINCT ON(x.document_id)x.* FROM plan_head x
  ORDER BY x.document_id,x.book_date,x.version,x.ordinal
 )SELECT jsonb_build_object('company_id',t,'akar',x.document_id,'versi',x.version,
   'ordinal',x.ordinal,'tanggal',x.book_date,'last_attempt',x.attempted_at)
 FROM root_head x WHERE x.last_kind IS NULL
 ORDER BY x.attempted_at ASC NULLS FIRST,x.book_date,x.document_id LIMIT p_limit;
END $$;
REVOKE ALL ON FUNCTION lajur._aset_susut_penyesuaian_jatuh_tempo(uuid,integer,uuid[])
FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
