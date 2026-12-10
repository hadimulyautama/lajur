-- One canonical invoice source registry for inventory and fixed-asset adapters.
-- Existing receipt-invoice/return/refund facts remain on their original references.
SET LOCAL ROLE lajur_pilot_owner;
DO $source74$
DECLARE definition text;validated boolean;
BEGIN
 SELECT pg_get_constraintdef(oid),convalidated INTO STRICT definition,validated
 FROM pg_constraint WHERE conrelid='lajur.dokumen_penyelesaian69'::regclass AND conname='dokumen_penyelesaian69_check2';
 IF NOT validated OR definition IS DISTINCT FROM 'CHECK ((((jenis = ''invoice''::text) AND (num_nonnulls(sumber_internal_id, sumber_internal_versi, sumber_internal_revisi) = 0)) OR ((jenis <> ''invoice''::text) AND (num_nonnulls(sumber_internal_id, sumber_internal_versi, sumber_internal_revisi) = 3) AND ((sumber_id = sumber_internal_id) AND (sumber_versi = sumber_internal_versi) AND (sumber_revisi = sumber_internal_revisi)))))'THEN
  RAISE EXCEPTION 'Exact73 source-shape constraint required';END IF;
END $source74$;
ALTER TABLE lajur.dokumen_penyelesaian69 ADD COLUMN sumber_tagihan65 uuid;
ALTER TABLE lajur.dokumen_penyelesaian69 ADD CONSTRAINT sumber_tagihan74
 FOREIGN KEY(perusahaan_id,sumber_tagihan65)REFERENCES lajur.tagihan_pembelian65(perusahaan_id,id);
ALTER TABLE lajur.dokumen_penyelesaian69 DROP CONSTRAINT dokumen_penyelesaian69_check2;
ALTER TABLE lajur.dokumen_penyelesaian69 ADD CONSTRAINT sumber_tunggal74 CHECK(
 (jenis='invoice'AND sumber_tagihan65 IS NULL
  AND num_nonnulls(sumber_internal_id,sumber_internal_versi,sumber_internal_revisi)=0)
 OR(jenis IN('return','refund')AND sumber_tagihan65 IS NULL
  AND num_nonnulls(sumber_internal_id,sumber_internal_versi,sumber_internal_revisi)=3
  AND(sumber_id,sumber_versi,sumber_revisi)=(sumber_internal_id,sumber_internal_versi,sumber_internal_revisi))
 OR(jenis='return'AND sumber_tagihan65 IS NOT NULL
  AND num_nonnulls(sumber_internal_id,sumber_internal_versi,sumber_internal_revisi)=0));
ALTER TABLE lajur.dokumen_penyelesaian69 ADD CONSTRAINT sumber_baris74 UNIQUE(perusahaan_id,id,sumber_tagihan65);

-- Opaque API line key, never a fabricated purchase-order row.
CREATE FUNCTION lajur._id_baris_retur74(t uuid,physical_invoice uuid,line smallint)RETURNS uuid
 LANGUAGE sql IMMUTABLE STRICT SET search_path=pg_catalog AS $line74$
 SELECT md5('lajur-return-line74/'||t::text||'/'||physical_invoice::text||'/'||line::text)::uuid
$line74$;
REVOKE ALL ON FUNCTION lajur._id_baris_retur74(uuid,uuid,smallint)FROM PUBLIC;

-- Referential evidence only: no second quantity/value/journal/settlement ledger.
CREATE TABLE lajur.asal_baris_retur74(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,revisi integer NOT NULL,
 baris_sumber uuid NOT NULL,tagihan_id uuid NOT NULL,urutan_sumber smallint NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi,baris_sumber),
 UNIQUE(perusahaan_id,dokumen_id,revisi,tagihan_id,urutan_sumber),
 FOREIGN KEY(perusahaan_id,dokumen_id,tagihan_id)
  REFERENCES lajur.dokumen_penyelesaian69(perusahaan_id,id,sumber_tagihan65),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi,baris_sumber)
  REFERENCES lajur.item_penyelesaian69(perusahaan_id,dokumen_id,revisi,baris_pesanan),
 FOREIGN KEY(perusahaan_id,tagihan_id,urutan_sumber)
  REFERENCES lajur.item_pembelian_barang_stok(perusahaan_id,dokumen_id,urutan),
 CHECK(urutan_sumber BETWEEN 1 AND 20),
 CHECK(baris_sumber=lajur._id_baris_retur74(perusahaan_id,tagihan_id,urutan_sumber))
);
ALTER TABLE lajur.asal_baris_retur74 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.asal_baris_retur74 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.asal_baris_retur74
 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
REVOKE ALL ON lajur.asal_baris_retur74 FROM PUBLIC;
CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.asal_baris_retur74
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();

-- Extracted header/number reservation, called from the canonical writer in the
-- same place/transaction as before, after its source locks and snapshot check.
CREATE FUNCTION lajur._header_penyelesaian74(t uuid,doc uuid,p jsonb,src jsonb,day date)
RETURNS text LANGUAGE plpgsql VOLATILE SECURITY INVOKER SET search_path=pg_catalog AS $header74$
DECLARE h lajur.dokumen_penyelesaian69%ROWTYPE;kind text:=p->>'kind';source_kind text:=p->'source'->>'kind';
 root uuid:=(p->'source'->>'document_id')::uuid;version uuid:=(p->'source'->>'version_id')::uuid;
 revision integer:=(p->'source'->>'revision')::integer;supplier uuid:=(src->'supplier'->>'id')::uuid;
 registered uuid;source_type text;year integer;seq bigint;number text;ord bigint;
BEGIN
 IF t IS DISTINCT FROM(p->>'company_id')::uuid OR doc IS DISTINCT FROM(p->>'document_id')::uuid
 OR day IS NULL OR NOT isfinite(day)OR root IS NULL OR version IS NULL OR revision IS NULL OR revision NOT BETWEEN 1 AND 1000000
 OR supplier IS NULL OR kind IS NULL OR source_kind IS NULL OR NOT(
  (kind='invoice'AND source_kind='receipt')OR(kind='refund'AND source_kind='return')
  OR(kind='return'AND source_kind IN('invoice','direct_invoice','asset_invoice')))THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas header penyelesaian tidak sesuai';END IF;
 IF source_kind IN('direct_invoice','asset_invoice')THEN
  registered:=(src->>'invoice_registry_id')::uuid;
  SELECT jenis INTO source_type FROM lajur.tagihan_pembelian65 WHERE(perusahaan_id,id)=(t,registered);
  IF registered IS NULL OR source_type IS DISTINCT FROM(CASE source_kind WHEN'direct_invoice'THEN'stok'ELSE'aset'END)
  OR(source_kind='direct_invoice'AND registered<>version)
  OR(source_kind='asset_invoice'AND registered<>root)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Registry tagihan dan versi sumber retur tidak sesuai';END IF;
 END IF;
 SELECT * INTO h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id)=(t,doc);
 IF h.id IS NOT NULL THEN
  IF(h.jenis,h.pemasok_id,h.sumber_id,h.sumber_versi,h.sumber_revisi,h.sumber_tagihan65)
   IS DISTINCT FROM(kind,supplier,root,version,revision,registered)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Header sumber tidak boleh berpindah saat koreksi';END IF;
  RETURN h.nomor;
 END IF;
 year:=extract(year FROM day)::integer;
 INSERT INTO lajur.nomor_penyelesaian69 AS c VALUES(t,kind,year,1)
  ON CONFLICT(perusahaan_id,jenis,tahun)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO seq;
 number:=CASE kind WHEN'invoice'THEN'TP'WHEN'return'THEN'RP'ELSE'RFP'END||'-'||lpad(year::text,4,'0')||'-'||lpad(seq::text,greatest(6,length(seq::text)),'0');
 SELECT coalesce(max(urutan_sumber),0)+1 INTO ord FROM lajur.dokumen_penyelesaian69
  WHERE(perusahaan_id,sumber_id,sumber_versi)=(t,root,version);
 INSERT INTO lajur.dokumen_penyelesaian69(perusahaan_id,id,jenis,pemasok_id,sumber_id,sumber_versi,sumber_revisi,
  penerimaan_id,penerimaan_versi,penerimaan_revisi,sumber_internal_id,sumber_internal_versi,sumber_internal_revisi,
  tahun,urutan,nomor,urutan_sumber,sumber_tagihan65)
 VALUES(t,doc,kind,supplier,root,version,revision,
  CASE WHEN kind='invoice'THEN(src->>'receipt_id')::uuid END,
  CASE WHEN kind='invoice'THEN(src->>'receipt_version')::uuid END,
  CASE WHEN kind='invoice'THEN(src->>'receipt_revision')::integer END,
  CASE WHEN kind<>'invoice'AND registered IS NULL THEN root END,
  CASE WHEN kind<>'invoice'AND registered IS NULL THEN version END,
  CASE WHEN kind<>'invoice'AND registered IS NULL THEN revision END,year,seq,number,ord,registered);
 RETURN number;
END $header74$;
REVOKE ALL ON FUNCTION lajur._header_penyelesaian74(uuid,uuid,jsonb,jsonb,date)FROM PUBLIC;
