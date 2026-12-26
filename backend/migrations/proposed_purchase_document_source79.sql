-- Purchase document list with the document each return or refund came from.
-- Additive read only: the sealed reader and its registry stay as they are.
-- The caller supplies the transaction.
DO $pre79$BEGIN
 IF current_setting('server_version_num')<>'180007' THEN RAISE EXCEPTION 'PostgreSQL 18.7 required';END IF;
 IF to_regprocedure('lajur.baca_penyelesaian_pembelian69(text,jsonb)')IS NULL OR to_regclass('lajur.retur_aset_efektif74')IS NULL
 THEN RAISE EXCEPTION 'Purchase return reader required';END IF;
 IF to_regprocedure('lajur.baca_dokumen_pembelian79(jsonb)')IS NOT NULL THEN RAISE EXCEPTION 'Already installed';END IF;
END $pre79$;
SET LOCAL ROLE lajur_pilot_owner;
-- The existing reader checks the caller, company, filter and page first; this
-- only names the source of the rows it already returned, within that company.
CREATE FUNCTION lajur.baca_dokumen_pembelian79(p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path TO 'pg_catalog' AS $$
DECLARE t uuid;page jsonb;
BEGIN
 page:=lajur.baca_penyelesaian_pembelian69('documents',p);
 IF p->>'document_kind'='invoice'THEN RETURN page;END IF;
 SELECT k.perusahaan_id INTO STRICT t FROM lajur.konteks()k;
 RETURN page||jsonb_build_object('items',(SELECT coalesce(jsonb_agg(item.value||jsonb_build_object('source',CASE WHEN h.id IS NOT NULL THEN
   jsonb_build_object('kind',leaf.payload->'source'->>'kind','document_id',h.sumber_id)END)ORDER BY item.ordinality),'[]')
  FROM jsonb_array_elements(page->'items')WITH ORDINALITY item
  LEFT JOIN lajur.dokumen_penyelesaian69 h ON(h.perusahaan_id,h.id)=(t,(item.value->>'document_id')::uuid)AND h.jenis IN('return','refund')
  LEFT JOIN LATERAL(SELECT v.payload FROM lajur.versi_penyelesaian69 v WHERE(v.perusahaan_id,v.dokumen_id)=(h.perusahaan_id,h.id)
   ORDER BY v.revisi LIMIT 1)leaf ON true));
END $$;
REVOKE ALL ON FUNCTION lajur.baca_dokumen_pembelian79(jsonb)FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.baca_dokumen_pembelian79(jsonb)TO lajur_pilot_a,lajur_pilot_b;
RESET ROLE;
