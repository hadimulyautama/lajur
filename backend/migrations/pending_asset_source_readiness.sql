-- PRIVATE single source-status projection. Lifetime budget stays in _fakta;
-- historical closing uses actual revision effective dates/readiness at cutoff.
CREATE FUNCTION lajur._status_sumber_perbaikan108(t uuid,p_asset uuid,p_cutoff date)RETURNS SETOF jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM lajur._konteks_hook_penyesuaian(t,NULL);
 IF p_cutoff IS NULL OR NOT isfinite(p_cutoff)OR p_cutoff>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Cutoff sumber perbaikan tidak sah';END IF;
 RETURN QUERY WITH facts AS MATERIALIZED(
  SELECT x FROM lajur._fakta_perbaikan_pembelian(t,p_asset,NULL,NULL)x WHERE(x->>'date')::date<=p_cutoff
 ), historical AS MATERIALIZED(
  SELECT c.aset_id,c.jurnal_sumber,c.baris_sumber,c.bukti->'source_identity'->>'allocation_id'allocation,sum(c.jumlah)used
  FROM lajur.klaim_sumber_penyesuaian_aset_kandidat c JOIN lajur.revisi_penyesuaian_aset_kandidat r ON(r.perusahaan_id,r.id,r.aset_id)=(c.perusahaan_id,c.revisi_id,c.aset_id)
  JOIN facts f ON(c.aset_id,c.jurnal_sumber,c.baris_sumber)=(
   (f.x->'source_identity'->>'parent_id')::uuid,(f.x->>'journal')::uuid,(f.x->>'line')::integer)
   AND c.bukti->'source_identity'->>'allocation_id'=f.x->'source_identity'->>'allocation_id'
  WHERE c.perusahaan_id=t AND r.efektif<=p_cutoff AND p_cutoff<(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date
  GROUP BY c.aset_id,c.jurnal_sumber,c.baris_sumber,c.bukti->'source_identity'->>'allocation_id'
 ), effective AS(
  SELECT f.x,CASE WHEN p_cutoff=(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN(f.x->>'used_minor')::numeric ELSE coalesce(h.used,0)END used,
   coalesce(f.x->'readiness_id'<>'null'::jsonb AND(f.x->>'ready')::date<=p_cutoff,false)ready
  FROM facts f LEFT JOIN historical h ON(h.aset_id,h.jurnal_sumber,h.baris_sumber,h.allocation)=(
   (f.x->'source_identity'->>'parent_id')::uuid,(f.x->>'journal')::uuid,(f.x->>'line')::integer,f.x->'source_identity'->>'allocation_id')
 )SELECT x||jsonb_build_object('used_at_cutoff_minor',used::text,'ready_at_cutoff',ready,
  'pending_minor',greatest((x->>'ceiling_minor')::numeric-used,0)::text,
  'requires_review',(x->>'used_minor')::numeric>(x->>'ceiling_minor')::numeric OR x->'financial_valid'IS DISTINCT FROM'true'::jsonb
   OR(x->'active'='false'::jsonb AND used>0)
   OR(x->'active'='true'::jsonb AND(x->>'ceiling_minor')::numeric>used AND(x->>'kind'='kapitalisasi_sumber'OR ready)))
 FROM effective WHERE x->'active'='true'::jsonb OR used>0;
END $$;
REVOKE ALL ON FUNCTION lajur._status_sumber_perbaikan108(uuid,uuid,date)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE OR REPLACE FUNCTION lajur._kewajiban_sumber_perbaikan(t uuid,p_start date,p_end date,p_today date)RETURNS SETOF jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$BEGIN
 IF p_start IS NULL OR p_end IS NULL OR p_today IS NULL OR NOT isfinite(p_start)OR NOT isfinite(p_end)OR NOT isfinite(p_today)
 OR p_start>p_end OR p_today>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Cutoff sumber Pembelian tidak sah';END IF;
 RETURN QUERY SELECT x FROM lajur._status_sumber_perbaikan108(t,NULL,least(p_end,p_today))x;
END $$;

CREATE FUNCTION lajur._baca_status_sumber_perbaikan108(t uuid,p_asset uuid,p_filter jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE cutoff date;page integer;size integer;result jsonb;BEGIN
 PERFORM lajur._konteks_hook_penyesuaian(t,'manusia');
 IF p_asset IS NULL OR jsonb_typeof(p_filter)IS DISTINCT FROM'object'OR p_filter-ARRAY['cutoff','page','per_page']::text[]<>'{}'::jsonb
 OR coalesce(p_filter->>'page','1')!~'^[1-9][0-9]{0,5}$'OR coalesce(p_filter->>'per_page','20')NOT IN('10','20','50','100')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter sumber tidak sah';END IF;
 cutoff:=CASE WHEN p_filter?'cutoff'THEN lajur._tanggal_penyesuaian_aset(p_filter->>'cutoff')ELSE(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date END;
 page:=coalesce(p_filter->>'page','1')::integer;size:=coalesce(p_filter->>'per_page','20')::integer;
 WITH facts AS MATERIALIZED(SELECT x FROM lajur._status_sumber_perbaikan108(t,p_asset,cutoff)x
  WHERE x->'requires_review'='true'::jsonb OR(x->>'pending_minor')::numeric>0),
 rows AS(SELECT x FROM facts ORDER BY(x->>'date')::date,x->'source_identity'->>'allocation_id'LIMIT size OFFSET(page-1)::bigint*size)
 SELECT jsonb_build_object('asset',p_asset,'cutoff',cutoff,'page',page,'per_page',size,'total',(SELECT count(*)FROM facts),
 'sources',coalesce((SELECT jsonb_agg(x ORDER BY(x->>'date')::date,x->'source_identity'->>'allocation_id')FROM rows),'[]'::jsonb))INTO result;
 RETURN result;
END $$;
REVOKE ALL ON FUNCTION lajur._baca_status_sumber_perbaikan108(uuid,uuid,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
