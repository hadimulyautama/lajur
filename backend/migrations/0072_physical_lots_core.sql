-- Candidate physical lot subledger. No second stock/journal writer.
-- Private/inactive until every canonical source adapter, proof and gate is ready.
-- FIFO/AVERAGE book policy is untouched. Origin cost is not remaining book cost.
SET LOCAL ROLE lajur_pilot_owner;
CREATE TABLE lajur.kebijakan_lot72(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,
 versi integer NOT NULL CHECK(versi>0),tanggal date NOT NULL CHECK(isfinite(tanggal)AND tanggal BETWEEN '0001-01-01'::date AND '9999-12-31'::date),frontier bigint NOT NULL CHECK(frontier>=0),
 dibuat_oleh uuid NOT NULL REFERENCES lajur.pengguna(id),waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 alasan text NOT NULL CHECK(alasan=btrim(alasan)AND length(alasan)BETWEEN 1 AND 500 AND alasan!~'[[:cntrl:]]'),
 manifest jsonb NOT NULL CHECK(jsonb_typeof(manifest)='object'),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,versi)
);
CREATE TABLE lajur.peristiwa_lot72(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,
 kebijakan_id uuid NOT NULL,permintaan_id uuid NOT NULL,dokumen_id uuid,
 modul_kanonis text NOT NULL CHECK(modul_kanonis IN('activation','opening','purchase','receiving','transfer','conversion','sale','shipment','sales_return','purchase_return')),
 event_kanonis uuid NOT NULL,jenis_kaki text NOT NULL CHECK(jenis_kaki=btrim(jenis_kaki)AND length(jenis_kaki)BETWEEN 1 AND 80 AND jenis_kaki!~'[[:cntrl:]]'),
 ordinal_stok bigint NOT NULL CHECK(ordinal_stok>=0),
 jenis text NOT NULL CHECK(jenis IN('activation','incoming','conversion','transfer','outgoing','inverse','historical_inverse')),
 tanggal date NOT NULL CHECK(isfinite(tanggal)AND tanggal BETWEEN '0001-01-01'::date AND '9999-12-31'::date),asal_id uuid,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 fingerprint text NOT NULL CHECK(fingerprint~'^[0-9a-f]{64}$'),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),
 sumber jsonb NOT NULL CHECK(jsonb_typeof(sumber)='array'AND jsonb_array_length(sumber)BETWEEN 0 AND 100),
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,asal_id),
 UNIQUE(perusahaan_id,modul_kanonis,event_kanonis,jenis_kaki),
 FOREIGN KEY(perusahaan_id,kebijakan_id)REFERENCES lajur.kebijakan_lot72(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.peristiwa_lot72(perusahaan_id,id),
 CHECK((jenis='activation')=(dokumen_id IS NULL)),CHECK((jenis='activation')=(modul_kanonis='activation')),
 CHECK(jenis='activation'OR modul_kanonis='opening'OR ordinal_stok>0),CHECK((jenis='inverse')=(asal_id IS NOT NULL)),
 CHECK(id<>permintaan_id AND id IS DISTINCT FROM asal_id),CHECK(jenis='activation'OR jsonb_array_length(sumber)>0)
);
CREATE TABLE lajur.lot_fisik72(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,produk_id uuid NOT NULL,sumber_event uuid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('incoming','conversion','unidentified')),
 label text NOT NULL CHECK(label=btrim(label)AND length(label)BETWEEN 1 AND 160 AND label!~'[[:cntrl:]]'),
 batch_pemasok text CHECK(batch_pemasok IS NULL OR(batch_pemasok=btrim(batch_pemasok)AND length(batch_pemasok)BETWEEN 1 AND 160 AND batch_pemasok!~'[[:cntrl:]]')),
 jumlah_asal numeric NOT NULL CHECK(jumlah_asal>0 AND jumlah_asal<=1000000000 AND scale(jumlah_asal)<=6),
 nilai_buku_asal bigint CHECK(nilai_buku_asal BETWEEN 0 AND 100000000000000),
 biaya_batch_asal bigint CHECK(biaya_batch_asal BETWEEN 0 AND 100000000000000),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,id,produk_id),
 FOREIGN KEY(perusahaan_id,produk_id)REFERENCES lajur.produk(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,sumber_event)REFERENCES lajur.peristiwa_lot72(perusahaan_id,id),
 CHECK((jenis='unidentified')=(nilai_buku_asal IS NULL)),
 CHECK(jenis<>'unidentified'OR(batch_pemasok IS NULL AND biaya_batch_asal IS NULL)),
 -- An actual return can have a known canonical carrying value while its
 -- physical-origin batch cost is unknown. Purchase/opening adapters require
 -- their actual known incoming cost; no caller may invent a missing price.
 CHECK(jenis<>'incoming'OR biaya_batch_asal IS NULL OR biaya_batch_asal=nilai_buku_asal)
);
CREATE TABLE lajur.baris_lot72(
 perusahaan_id uuid NOT NULL,event_id uuid NOT NULL,ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 1000),
 lot_id uuid NOT NULL,produk_id uuid NOT NULL,gudang_id uuid NOT NULL,sumber_ordinal integer NOT NULL,
 perubahan_jumlah numeric NOT NULL CHECK(perubahan_jumlah<>0 AND abs(perubahan_jumlah)<=1000000000 AND scale(perubahan_jumlah)<=6),
 -- Optional operational attribution only. Never a replacement for canonical book value.
 perubahan_biaya_batch bigint CHECK(abs(perubahan_biaya_batch::numeric)<=100000000000000),
 PRIMARY KEY(perusahaan_id,event_id,ordinal),
 FOREIGN KEY(perusahaan_id,event_id)REFERENCES lajur.peristiwa_lot72(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,lot_id,produk_id)REFERENCES lajur.lot_fisik72(perusahaan_id,id,produk_id),
 FOREIGN KEY(perusahaan_id,gudang_id)REFERENCES lajur.gudang(perusahaan_id,id),
 CHECK(sumber_ordinal BETWEEN 1 AND 100),
 CHECK(perubahan_biaya_batch IS NULL OR perubahan_biaya_batch=0 OR(perubahan_biaya_batch>0)=(perubahan_jumlah>0))
);
CREATE INDEX saldo_lot72 ON lajur.baris_lot72(perusahaan_id,gudang_id,produk_id,lot_id,event_id);
CREATE INDEX asal_lot72 ON lajur.lot_fisik72(perusahaan_id,sumber_event,produk_id,id);
CREATE INDEX tanggal_lot72 ON lajur.peristiwa_lot72(perusahaan_id,tanggal,id);
DO $private_lot72$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['kebijakan_lot72','peristiwa_lot72','lot_fisik72','baris_lot72']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY perusahaan ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('CREATE TRIGGER tetap_immutable BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
 END LOOP;
END $private_lot72$;

CREATE FUNCTION lajur._saldo_lot_fisik72(t uuid,g uuid,p uuid,cutoff date,before_ordinal bigint DEFAULT NULL,excluded uuid[] DEFAULT ARRAY[]::uuid[])
RETURNS TABLE(lot_id uuid,jumlah numeric,biaya_batch bigint,biaya_diketahui boolean)
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT l.id,sum(b.perubahan_jumlah),
 CASE WHEN bool_and(b.perubahan_biaya_batch IS NOT NULL)THEN sum(b.perubahan_biaya_batch::numeric)::bigint ELSE NULL END,
 bool_and(b.perubahan_biaya_batch IS NOT NULL)
 FROM lajur.baris_lot72 b JOIN lajur.peristiwa_lot72 e ON(e.perusahaan_id,e.id)=(b.perusahaan_id,b.event_id)
 JOIN lajur.lot_fisik72 l ON(l.perusahaan_id,l.id)=(b.perusahaan_id,b.lot_id)
 WHERE(b.perusahaan_id,b.gudang_id,b.produk_id)=(t,g,p)AND e.tanggal<=cutoff
 AND(before_ordinal IS NULL OR e.ordinal_stok<before_ordinal)AND NOT(e.id=ANY(coalesce(excluded,ARRAY[]::uuid[])))
 GROUP BY l.id HAVING sum(b.perubahan_jumlah)<>0 OR coalesce(sum(b.perubahan_biaya_batch::numeric),0)<>0
$$;
REVOKE ALL ON FUNCTION lajur._saldo_lot_fisik72(uuid,uuid,uuid,date,bigint,uuid[])FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
-- Still no public façade, marker, activation, source backfill, stock event or posting.

-- Exact residual allocation for operational lot cost only. Unknown stays NULL;
-- a real zero stays0, and the final consumption takes the entire residual.
CREATE FUNCTION lajur._biaya_bagian_lot72(q numeric,v bigint,take numeric)
RETURNS bigint LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$BEGIN
 IF q IS NULL OR take IS NULL OR q<=0 OR q>1000000000 OR take<=0 OR take>q
 OR scale(q)>6 OR scale(take)>6 OR(v IS NOT NULL AND(v<0 OR v>100000000000000))THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah atau biaya lot tidak sah';END IF;
 IF v IS NULL THEN RETURN NULL;END IF;
 IF take=q THEN RETURN v;END IF;
 RETURN round(v::numeric*take/q,0)::bigint;
END $$;
REVOKE ALL ON FUNCTION lajur._biaya_bagian_lot72(numeric,bigint,numeric)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Structural proof only; the source adapter must additionally prove these
-- references against typed canonical source tables before activation is legal.
CREATE FUNCTION lajur._bukti_baris_lot72()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_lot72%ROWTYPE;r record;l record;q numeric;actual numeric;source_count integer;
BEGIN
 IF TG_TABLE_NAME='peristiwa_lot72'THEN e:=NEW;
 ELSIF TG_TABLE_NAME='lot_fisik72'THEN SELECT *INTO STRICT e FROM lajur.peristiwa_lot72 WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.sumber_event);
 ELSIF TG_TABLE_NAME='baris_lot72'THEN SELECT *INTO STRICT e FROM lajur.peristiwa_lot72 WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.event_id);
 ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jenis bukti lot tidak sesuai';END IF;
 source_count:=jsonb_array_length(e.sumber);
 IF source_count<>(SELECT count(DISTINCT x->>'source_item_key')FROM jsonb_array_elements(e.sumber)x)
 OR EXISTS(SELECT FROM lajur.baris_lot72 b WHERE(b.perusahaan_id,b.event_id)=(e.perusahaan_id,e.id)AND b.sumber_ordinal>source_count)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Referensi baris lot berulang atau di luar sumber';END IF;
 FOR r IN SELECT value,ordinality::integer n FROM jsonb_array_elements(e.sumber)WITH ORDINALITY LOOP
  IF jsonb_typeof(r.value)IS DISTINCT FROM'object'OR NOT(r.value?&ARRAY['source_item_key','product_id','warehouse_id','direction','quantity_base'])
  OR jsonb_typeof(r.value->'source_item_key')IS DISTINCT FROM'string'OR length(r.value->>'source_item_key')NOT BETWEEN 1 AND 160
  OR(r.value->>'source_item_key')<>btrim(r.value->>'source_item_key')OR(r.value->>'source_item_key')~'[[:cntrl:]]'
  OR jsonb_typeof(r.value->'direction')IS DISTINCT FROM'string'OR r.value->>'direction'NOT IN('in','out')OR jsonb_typeof(r.value->'quantity_base')IS DISTINCT FROM'string'THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bentuk referensi sumber lot tidak sesuai';END IF;
  PERFORM lajur._id_penerimaan68(r.value->>'product_id');PERFORM lajur._id_penerimaan68(r.value->>'warehouse_id');
  q:=lajur._jumlah_penerimaan68(r.value->>'quantity_base',false);
  SELECT sum(b.perubahan_jumlah)INTO actual FROM lajur.baris_lot72 b WHERE(b.perusahaan_id,b.event_id,b.sumber_ordinal)=(e.perusahaan_id,e.id,r.n);
  IF actual IS DISTINCT FROM(CASE r.value->>'direction'WHEN'in'THEN q ELSE-q END)
  OR EXISTS(SELECT FROM lajur.baris_lot72 b WHERE(b.perusahaan_id,b.event_id,b.sumber_ordinal)=(e.perusahaan_id,e.id,r.n)
   AND((b.produk_id::text,b.gudang_id::text)IS DISTINCT FROM(r.value->>'product_id',r.value->>'warehouse_id')
   OR(b.perubahan_jumlah>0)IS DISTINCT FROM(r.value->>'direction'='in')))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah, produk, gudang atau arah lot tidak cocok dengan baris sumber';END IF;
 END LOOP;
 IF EXISTS(SELECT FROM lajur.baris_lot72 b JOIN lajur.lot_fisik72 x ON(x.perusahaan_id,x.id)=(b.perusahaan_id,b.lot_id)
  WHERE(b.perusahaan_id,b.event_id)=(e.perusahaan_id,e.id)AND b.perubahan_jumlah<0 AND x.sumber_event=e.id)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hasil transaksi yang sama tidak boleh menjadi bahan sendiri';END IF;
 FOR l IN SELECT *FROM lajur.lot_fisik72 x WHERE(x.perusahaan_id,x.sumber_event)=(e.perusahaan_id,e.id)LOOP
  IF EXISTS(SELECT FROM lajur.baris_lot72 b WHERE(b.perusahaan_id,b.event_id,b.lot_id)=(e.perusahaan_id,e.id,l.id)AND b.perubahan_jumlah<0)
  OR l.jumlah_asal IS DISTINCT FROM(SELECT sum(b.perubahan_jumlah)FROM lajur.baris_lot72 b WHERE(b.perusahaan_id,b.event_id,b.lot_id)=(e.perusahaan_id,e.id,l.id))
  OR(l.biaya_batch_asal IS NULL)IS DISTINCT FROM(SELECT bool_and(b.perubahan_biaya_batch IS NULL)FROM lajur.baris_lot72 b WHERE(b.perusahaan_id,b.event_id,b.lot_id)=(e.perusahaan_id,e.id,l.id))
  OR(l.biaya_batch_asal IS NOT NULL AND(EXISTS(SELECT FROM lajur.baris_lot72 b WHERE(b.perusahaan_id,b.event_id,b.lot_id)=(e.perusahaan_id,e.id,l.id)AND b.perubahan_biaya_batch IS NULL)OR l.biaya_batch_asal IS DISTINCT FROM(SELECT sum(b.perubahan_biaya_batch::numeric)FROM lajur.baris_lot72 b WHERE(b.perusahaan_id,b.event_id,b.lot_id)=(e.perusahaan_id,e.id,l.id))))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah atau biaya operasional lot asal tidak cocok';END IF;
 END LOOP;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur._bukti_baris_lot72()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER bukti_baris_lot72 AFTER INSERT ON lajur.peristiwa_lot72 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._bukti_baris_lot72();
CREATE CONSTRAINT TRIGGER bukti_baris_lot72 AFTER INSERT ON lajur.lot_fisik72 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._bukti_baris_lot72();
CREATE CONSTRAINT TRIGGER bukti_baris_lot72 AFTER INSERT ON lajur.baris_lot72 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._bukti_baris_lot72();
