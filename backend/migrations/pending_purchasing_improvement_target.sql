-- PRIVATE extension of the SAME versioned Purchasing document. Nonposting.
-- No new register, invoice, role or public entry point is introduced.
CREATE FUNCTION lajur._simpan_tujuan_perbaikan65(p_doc uuid,p_version uuid,p_revision integer,p_key uuid,p_actor uuid,p_action text,p_raw jsonb,p_previous uuid,p_source uuid)RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;mapping jsonb;inherited jsonb;entry jsonb;parent uuid;item uuid;ready date;book jsonb;kind text;ref text;
BEGIN
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 IF a IS DISTINCT FROM p_actor OR NOT EXISTS(SELECT FROM lajur.versi_dokumen_pembelian65 v
 WHERE(v.perusahaan_id,v.dokumen_id,v.id,v.revisi,v.permintaan_id,v.pengguna_id)=(t,p_doc,p_version,p_revision,p_key,a))THEN
 RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Versi dokumen tujuan perbaikan tidak sesuai pelaku/perusahaan';END IF;
 SELECT coalesce(jsonb_agg(jsonb_build_object('item_id',x.item_id,'asset_id',x.aset_id,'kind',x.jenis_sumber,
 'policy_reference',x.referensi_kebijakan,'ready_on',x.siap_pada)ORDER BY x.item_id),'[]'::jsonb)INTO inherited
 FROM lajur.tujuan_perbaikan_pembelian x WHERE x.perusahaan_id=t AND x.versi_dokumen=coalesce(p_source,p_previous);
 mapping:=CASE WHEN p_raw?'tujuan_perbaikan'THEN p_raw->'tujuan_perbaikan'ELSE inherited END;
 IF jsonb_typeof(mapping)IS DISTINCT FROM'array'OR jsonb_array_length(mapping)>40 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tujuan perbaikan paling banyak 40 baris';END IF;
 IF EXISTS(SELECT FROM jsonb_array_elements(mapping)x GROUP BY x->>'item_id'HAVING count(*)>1)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Baris tujuan perbaikan berulang';END IF;
 -- Source conversion and status-only actions cannot silently retarget a unit.
 IF(p_source IS NOT NULL OR p_action IN('setujui','tolak','batal','hapus'))AND
 (SELECT coalesce(jsonb_agg(x ORDER BY x->>'item_id'),'[]')FROM jsonb_array_elements(mapping)x)
 IS DISTINCT FROM(SELECT coalesce(jsonb_agg(x ORDER BY x->>'item_id'),'[]')FROM jsonb_array_elements(inherited)x)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tujuan perbaikan harus mengikuti versi sumber; ubah pada dokumen yang diizinkan';END IF;
 FOR entry IN SELECT x FROM jsonb_array_elements(mapping)x ORDER BY x->>'item_id'LOOP
  IF jsonb_typeof(entry)IS DISTINCT FROM'object'OR NOT(entry?&ARRAY['item_id','asset_id','kind','policy_reference'])
  OR entry-ARRAY['item_id','asset_id','kind','policy_reference','ready_on']::text[]<>'{}'::jsonb
  OR EXISTS(SELECT FROM jsonb_each(entry)x WHERE x.key<>'ready_on'AND jsonb_typeof(x.value)<>'string')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas tujuan perbaikan tidak lengkap';END IF;
  item:=lajur._uuid_penyesuaian_aset(entry->>'item_id');parent:=lajur._uuid_penyesuaian_aset(entry->>'asset_id');kind:=entry->>'kind';ref:=btrim(entry->>'policy_reference');
  IF item IS NULL OR parent IS NULL OR kind IS NULL OR kind NOT IN('kapitalisasi_sumber','reklas_dari_pengerjaan')
  OR length(ref)NOT BETWEEN 1 AND 240 OR ref~'[[:cntrl:]]'
  OR NOT EXISTS(SELECT FROM lajur.item_dokumen_pembelian65 x WHERE(x.perusahaan_id,x.dokumen_id,x.revisi,x.id)=(t,p_doc,p_revision,item))
  OR lajur._tujuan_dokumen_pengadaan67(t,p_doc)IS DISTINCT FROM'aset'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih baris Pembelian dan induk perbaikan milik perusahaan yang sama';END IF;
  IF coalesce(jsonb_typeof(entry->'ready_on'),'null')NOT IN('null','string')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal siap pakai tidak sah';END IF;
  ready:=NULL;
  IF nullif(entry->>'ready_on','')IS NOT NULL THEN
   IF entry->>'ready_on'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal siap pakai tidak sah';END IF;
   ready:=(entry->>'ready_on')::date;
   IF NOT isfinite(ready)OR ready>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal siap pakai belum terjadi';END IF;
  END IF;
  -- Validate identity only; no capital/GL/period change at quote/order stage.
  book:=lajur._asal_buku_penyesuaian_aset(parent);
  IF(book->>'company',book->>'asset')IS DISTINCT FROM(t::text,parent::text)OR book->'verified'IS DISTINCT FROM'true'::jsonb
  OR book->'disposed'IS DISTINCT FROM'false'::jsonb THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Induk perbaikan belum memiliki pengakuan aset kanonis yang sah';END IF;
  INSERT INTO lajur.tujuan_perbaikan_pembelian(perusahaan_id,dokumen_id,revisi_dokumen,versi_dokumen,item_id,aset_id,jenis_sumber,referensi_kebijakan,siap_pada,permintaan_id,pengguna_id)
  VALUES(t,p_doc,p_revision,p_version,item,parent,kind,ref,ready,p_key,a);
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur._simpan_tujuan_perbaikan65(uuid,uuid,integer,uuid,uuid,text,jsonb,uuid,uuid)
FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
