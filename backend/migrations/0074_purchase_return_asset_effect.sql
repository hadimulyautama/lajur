-- Private effect hooks for the canonical settlement69 writer; no second writer.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._aset_diretur74(t uuid,acquisition uuid)RETURNS boolean
LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $disposed74$
 SELECT EXISTS(SELECT FROM lajur.item_retur_aset74 i
 JOIN lajur.identitas_unit_pembelian65 unit_identity
 ON(unit_identity.perusahaan_id,unit_identity.dokumen_id,unit_identity.unit_id)=(i.perusahaan_id,i.tagihan_id,i.unit_id)
 JOIN lajur.dokumen_penyelesaian69 h ON(h.perusahaan_id,h.id,h.sumber_tagihan65)=(i.perusahaan_id,i.dokumen_id,i.tagihan_id)
 JOIN LATERAL(SELECT *FROM lajur.versi_penyelesaian69 leaf WHERE(leaf.perusahaan_id,leaf.dokumen_id)=(h.perusahaan_id,h.id)ORDER BY leaf.revisi DESC LIMIT 1)leaf
 ON leaf.status='aktif'AND leaf.revisi=i.revisi
 WHERE i.perusahaan_id=t AND unit_identity.perolehan_id=acquisition AND h.jenis='return'
  AND leaf.payload->'source'->>'kind'='asset_invoice')
$disposed74$;
REVOKE ALL ON FUNCTION lajur._aset_diretur74(uuid,uuid)FROM PUBLIC;

CREATE FUNCTION lajur._request_retur_aset74(t uuid,p jsonb)RETURNS uuid[]
LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $requests74$
DECLARE src jsonb;keys uuid[];
BEGIN
 IF p->>'kind'<>'return'OR p->'source'->>'kind'<>'asset_invoice'THEN RETURN ARRAY[]::uuid[];END IF;
 src:=lajur._sumber_penyelesaian69(t,p);
 -- Reserve all current source units and stored old units, even when a plan is
 -- not yet visible. After waiting, no late child request lock may be added.
 SELECT array_agg(DISTINCT lajur._kunci_anak_pembelian65((p->>'request_id')::uuid,unit,'stop_return74'))INTO keys FROM(
  SELECT(x->>'asset_unit_id')::uuid unit FROM jsonb_array_elements(src->'items')x
  UNION SELECT i.unit_id FROM lajur.item_retur_aset74 i
   WHERE(i.perusahaan_id,i.dokumen_id)=(t,(p->>'document_id')::uuid))units;
 RETURN coalesce(keys,ARRAY[]::uuid[]);
END $requests74$;
REVOKE ALL ON FUNCTION lajur._request_retur_aset74(uuid,jsonb)FROM PUBLIC;

CREATE FUNCTION lajur._stop_retur_aset74(t uuid,p jsonb,s jsonb)RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $stop74$
DECLARE item jsonb;book jsonb;event uuid;key uuid;stop_data jsonb;
BEGIN
 IF p->>'kind'IS DISTINCT FROM'return'OR s->'source'->>'effect_kind'IS DISTINCT FROM'asset'THEN RETURN;END IF;
 IF p->>'action'<>'create'THEN
  IF EXISTS(SELECT FROM jsonb_array_elements(s->'items')x WHERE x->'book_value'->>'plan_id'IS NOT NULL)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemulihan retur dengan penyusutan belum didukung; histori tetap utuh';END IF;
  RETURN;
 END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(s->'items')ORDER BY value->>'acquisition_id'LOOP
  book:=item->'book_value';
  IF(book->>'stop_required')::boolean IS TRUE THEN
   event:=lajur._kunci_anak_pembelian65((p->>'event_id')::uuid,(item->>'asset_unit_id')::uuid,'stop_return74');
   key:=lajur._kunci_anak_pembelian65((p->>'request_id')::uuid,(item->>'asset_unit_id')::uuid,'stop_return74');
   stop_data:=jsonb_build_object('efektif',s->>'date','kejadian','penghentian_permanen',
    'referensi','Retur Pembelian '||(p->>'document_id'),'alasan',left('Unit dikembalikan kepada pemasok; bukti '||(s->'input'->>'reference'),240),'prorata','batas_jadwal');
   -- The exact request key was taken before source/acquisition locks. The
 -- canonical63 stop rechecks authority, acquisition, cutoff and period.
   PERFORM lajur.simpan_rencana_susut62((item->>'asset_id')::uuid,event,key,'hentikan',stop_data);
  END IF;
 END LOOP;
END $stop74$;
REVOKE ALL ON FUNCTION lajur._stop_retur_aset74(uuid,jsonb,jsonb)FROM PUBLIC;

CREATE FUNCTION lajur._bukti_retur_aset74(t uuid,doc uuid,revision integer)RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $proof_asset74$
DECLARE h lajur.dokumen_penyelesaian69%ROWTYPE;v lajur.versi_penyelesaian69%ROWTYPE;
 src jsonb;items jsonb;item jsonb;book jsonb;planned jsonb;value jsonb;stop lajur.audit_rencana_susut_kandidat%ROWTYPE;
 event uuid;key uuid;stop_data jsonb;source_line jsonb;
BEGIN
 SELECT *INTO STRICT h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,doc);
 SELECT *INTO STRICT v FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id,revisi)=(t,doc,revision);
 IF h.jenis<>'return'OR v.payload->'source'->>'kind'IS DISTINCT FROM'asset_invoice'
  OR h.sumber_tagihan65 IS DISTINCT FROM h.sumber_id THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Ikatan registry retur aset tidak sesuai';END IF;
 src:=lajur._sumber_retur_aset74(t,v.payload->'source');
 SELECT coalesce(jsonb_agg(i.snapshot ORDER BY i.urutan),'[]')INTO items FROM lajur.item_retur_aset74 i
  WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,doc,revision);
 IF src IS DISTINCT FROM v.snapshot->'source'OR items IS DISTINCT FROM v.snapshot->'items'
 OR jsonb_array_length(items)NOT BETWEEN 1 AND 40
 OR EXISTS(SELECT FROM lajur.item_penyelesaian69 WHERE(perusahaan_id,dokumen_id,revisi)=(t,doc,revision))
 OR EXISTS(SELECT FROM lajur.asal_baris_retur74 WHERE(perusahaan_id,dokumen_id,revisi)=(t,doc,revision))
 OR EXISTS(SELECT FROM lajur.item_retur_aset74 i WHERE(i.perusahaan_id,i.dokumen_id,i.revisi)=(t,doc,revision)
  AND(i.unit_id,i.tagihan_id,i.versi_dokumen,i.revisi_dokumen,i.pengakuan_id)
   IS DISTINCT FROM((i.snapshot->>'asset_unit_id')::uuid,h.sumber_tagihan65,h.sumber_versi,h.sumber_revisi,(src->>'recognition_event_id')::uuid))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas atau rincian unit retur aset tidak utuh';END IF;
 FOR item IN SELECT x.value FROM jsonb_array_elements(items)x LOOP
  SELECT x INTO source_line FROM jsonb_array_elements(src->'items')x WHERE x->>'asset_unit_id'=item->>'asset_unit_id';
  IF source_line IS NULL OR NOT(item@>source_line)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Komponen unit retur bukan snapshot sumber';END IF;
  book:=lajur._nilai_buku_retur_aset74(t,item,v.tanggal);planned:=item->'book_value';
  IF(book-ARRAY['existing_stop_id','existing_stop_on','stop_required'])IS DISTINCT FROM(planned-ARRAY['existing_stop_id','existing_stop_on','stop_required'])
   OR jsonb_typeof(planned->'stop_required')IS DISTINCT FROM'boolean' THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nilai buku atau histori penyusutan berubah dari rencana retur';END IF;
  IF(planned->>'stop_required')::boolean THEN
   event:=lajur._kunci_anak_pembelian65((v.payload->>'event_id')::uuid,(item->>'asset_unit_id')::uuid,'stop_return74');
   key:=lajur._kunci_anak_pembelian65((v.payload->>'request_id')::uuid,(item->>'asset_unit_id')::uuid,'stop_return74');
   SELECT *INTO STRICT stop FROM lajur.audit_rencana_susut_kandidat WHERE(perusahaan_id,aset_id,id,permintaan_id,aksi)=(t,(item->>'asset_id')::uuid,event,key,'hentikan');
   stop_data:=jsonb_build_object('efektif',v.tanggal::text,'kejadian','penghentian_permanen',
    'referensi','Retur Pembelian '||doc::text,'alasan',left('Unit dikembalikan kepada pemasok; bukti '||(v.snapshot->'input'->>'reference'),240),'prorata','batas_jadwal');
   IF v.aksi<>'create'OR stop.pengguna_id<>v.pengguna_id OR stop.payload->'data'IS DISTINCT FROM stop_data
    OR(book->>'existing_stop_id')::uuid IS DISTINCT FROM event OR(book->>'existing_stop_on')::date IS DISTINCT FROM v.tanggal THEN
    RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Penghentian penyusutan tidak terikat atomik ke retur';END IF;
  ELSIF(book->>'existing_stop_id')IS DISTINCT FROM(planned->>'existing_stop_id')
   OR(book->>'existing_stop_on')IS DISTINCT FROM(planned->>'existing_stop_on')THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Penghentian penyusutan sumber berubah';END IF;
  IF(SELECT count(*)FROM lajur.item_retur_aset74 i JOIN lajur.dokumen_penyelesaian69 related
    ON(related.perusahaan_id,related.id,related.sumber_tagihan65)=(i.perusahaan_id,i.dokumen_id,i.tagihan_id)
    JOIN LATERAL(SELECT *FROM lajur.versi_penyelesaian69 leaf WHERE(leaf.perusahaan_id,leaf.dokumen_id)=(related.perusahaan_id,related.id)ORDER BY leaf.revisi DESC LIMIT 1)leaf
     ON leaf.status='aktif'AND leaf.revisi=i.revisi
    WHERE(i.perusahaan_id,i.tagihan_id,i.unit_id)=(t,h.sumber_tagihan65,(item->>'asset_unit_id')::uuid))>1 THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Unit aset dipakai pada lebih dari satu retur aktif';END IF;
 END LOOP;
 value:=lajur._valuasi_retur_aset74(t,v.tanggal,items,v.akun,v.snapshot->'input'->>'gain_account','create');
 IF v.total_minor IS DISTINCT FROM(value->>'total_minor')::bigint
 OR v.snapshot->'journal_new'IS DISTINCT FROM value->'journal'
 OR v.snapshot->'valuation'IS DISTINCT FROM value-'items'THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal, pajak atau nilai buku retur aset tidak sesuai komponen sumber';END IF;
END $proof_asset74$;
REVOKE ALL ON FUNCTION lajur._bukti_retur_aset74(uuid,uuid,integer)FROM PUBLIC;
