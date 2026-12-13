-- One bounded public entry point for an already-selected register page.
-- No fallback to legacy balances if a revised asset fails verification.
-- Native p50/p95/query count for 20 revised assets remains a release gate.
CREATE FUNCTION lajur.nilai_buku_penyesuaian_aset(p_ids uuid[])RETURNS SETOF jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;id_value uuid;b jsonb;BEGIN
 PERFORM lajur._batas_baca_penyesuaian_aset();
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 IF p_ids IS NULL OR cardinality(p_ids)>100 OR array_position(p_ids,NULL)IS NOT NULL
 OR cardinality(p_ids)<>(SELECT count(DISTINCT x)FROM unnest(p_ids)x)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jendela register tidak sah';END IF;
 FOR id_value IN SELECT r.aset_id FROM lajur.revisi_penyesuaian_aset_kandidat r
 WHERE r.perusahaan_id=t AND r.aset_id=ANY(p_ids)GROUP BY r.aset_id ORDER BY r.aset_id LOOP
  b:=lajur._snapshot_penyesuaian_aset(id_value);
  RETURN NEXT jsonb_build_object('id',id_value,'version',b->'version','recognized_amount',b->'cost',
   'depreciated_amount',b->'accumulated','book_value',(b->>'cost')::bigint-(b->>'accumulated')::bigint,'book_verified',true);
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur.nilai_buku_penyesuaian_aset(uuid[])FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
