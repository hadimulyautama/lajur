-- Recorded adjustments of one asset, newest first, with the purchase each one used.
-- Additive read only: existing readers, writers, registries and table grants stay as they are.
-- The caller supplies the transaction.
DO $pre80$BEGIN
 IF current_setting('server_version_num')<>'180007' THEN RAISE EXCEPTION 'PostgreSQL 18.7 required';END IF;
 IF to_regprocedure('lajur.snapshot_penyesuaian_aset(uuid)')IS NULL OR to_regclass('lajur.revisi_penyesuaian_aset_kandidat')IS NULL
 THEN RAISE EXCEPTION 'Asset adjustment reader required';END IF;
 IF to_regprocedure('lajur.baca_riwayat_penyesuaian80(uuid,jsonb)')IS NOT NULL THEN RAISE EXCEPTION 'Already installed';END IF;
END $pre80$;
SET LOCAL ROLE lajur_pilot_owner;
-- $1 is the acquisition, as on every other adjustment read. The same contract,
-- read-only snapshot and human principal checks apply before any row is read.
CREATE FUNCTION lajur.baca_riwayat_penyesuaian80(p_acquisition uuid,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path TO 'pg_catalog' AS $$
DECLARE t uuid;a uuid;page integer;size integer;n bigint;rows jsonb;
BEGIN
 PERFORM lajur._kontrak_aset62();
 PERFORM lajur._batas_baca_penyesuaian_aset();
 SELECT k.perusahaan_id INTO STRICT t FROM lajur._konteks_susut63('manusia')k;
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR p-ARRAY['page','per_page']::text[]<>'{}'::jsonb
 OR coalesce(p->>'page','')!~'^[1-9][0-9]{0,2}$'OR coalesce(p->>'per_page','')NOT IN('10','20','50','100')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter riwayat penyesuaian tidak sah';END IF;
 page:=(p->>'page')::integer;size:=(p->>'per_page')::integer;
 SELECT h.aset_id INTO STRICT a FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.id)=(t,p_acquisition);
 SELECT count(*)INTO n FROM lajur.revisi_penyesuaian_aset_kandidat r WHERE(r.perusahaan_id,r.aset_id)=(t,a);
 SELECT coalesce(jsonb_agg(x.item ORDER BY x.versi DESC),'[]')INTO rows FROM(
  SELECT r.versi,jsonb_build_object('revision',r.versi,'kind',r.jenis,'effective',r.efektif,'recorded_at',r.waktu,
   'reason',r.payload->>'alasan','reference',r.payload->>'referensi','start',nullif(r.payload->>'mulai',''),
   'component',(SELECT c->>'name'FROM jsonb_array_elements(r.sebelum->'components')c WHERE c->>'id'=r.payload->>'komponen'),
   'created',(SELECT coalesce(jsonb_agg(jsonb_build_object('name',c->>'name','cost',(c->>'cost')::bigint)ORDER BY c->>'name'),'[]')
    FROM jsonb_array_elements(r.sesudah->'components')c
    WHERE r.jenis IN('pisah_komponen','ganti_komponen')AND NOT EXISTS(SELECT FROM jsonb_array_elements(r.sebelum->'components')o WHERE o->>'id'=c->>'id')),
   'used',k.jumlah,'source',CASE WHEN d.id IS NOT NULL THEN jsonb_build_object('document_id',d.id,'number',d.nomor)END,
   'journal',j.nomor,
   'cost_before',(r.sebelum->>'cost')::bigint,'accumulated_before',(r.sebelum->>'accumulated')::bigint,
   'cost_after',(r.sesudah->>'cost')::bigint,'accumulated_after',(r.sesudah->>'accumulated')::bigint)item
  FROM lajur.revisi_penyesuaian_aset_kandidat r
  LEFT JOIN lajur.klaim_sumber_penyesuaian_aset_kandidat k ON(k.perusahaan_id,k.aset_id,k.revisi_id)=(r.perusahaan_id,r.aset_id,r.id)
  LEFT JOIN lajur.alokasi_perbaikan_pembelian s ON(s.perusahaan_id,s.jurnal_id,s.baris_jurnal)=(k.perusahaan_id,k.jurnal_sumber,k.baris_sumber)
  LEFT JOIN lajur.dokumen_pembelian65 d ON(d.perusahaan_id,d.id)=(s.perusahaan_id,s.dokumen_id)
  LEFT JOIN lajur.nomor_jurnal37 j ON(j.perusahaan_id,j.jurnal_id)=(r.perusahaan_id,r.jurnal_id)
  WHERE(r.perusahaan_id,r.aset_id)=(t,a)ORDER BY r.versi DESC LIMIT size OFFSET(page-1)::bigint*size)x;
 RETURN jsonb_build_object('company',t,'asset',a,'total',n,'items',rows);
END $$;
REVOKE ALL ON FUNCTION lajur.baca_riwayat_penyesuaian80(uuid,jsonb)FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.baca_riwayat_penyesuaian80(uuid,jsonb)TO lajur_pilot_a,lajur_pilot_b;
RESET ROLE;
