-- Same-transaction source queue. Operational/transient, not a financial book.
-- No worker, history-wide polling, secondary stock writer or asynchronous commit.
SET LOCAL ROLE lajur_pilot_owner;
CREATE TABLE lajur.antrean_lot72(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),transaksi xid8 NOT NULL,
 modul text NOT NULL,event_id uuid NOT NULL,kaki text NOT NULL,ordinal_stok bigint NOT NULL CHECK(ordinal_stok>=0),
 urutan_awal integer NOT NULL DEFAULT 0,
 PRIMARY KEY(perusahaan_id,transaksi,modul,event_id,kaki),
 CHECK(modul IN('opening','purchase','receiving','transfer','conversion','sale','shipment','sales_return','purchase_return'))
);
ALTER TABLE lajur.antrean_lot72 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.antrean_lot72 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant ON lajur.antrean_lot72 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
REVOKE ALL ON lajur.antrean_lot72 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._kaki_sumber_lot72(tab text,r jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE answer jsonb:='[]';m text;e uuid;k text;n bigint;v integer;
BEGIN
 CASE tab
 WHEN'saldo_awal_stok'THEN
  v:=(r->>'versi')::integer;e:=(r->>'id')::uuid;
  IF r->>'asal_id'IS NOT NULL THEN answer:=answer||jsonb_build_array(jsonb_build_object('module','opening','event_id',e,'kind','balik','stock_ordinal',0,'opening_order',v*2-2));END IF;
  answer:=answer||jsonb_build_array(jsonb_build_object('module','opening','event_id',e,'kind','masuk','stock_ordinal',0,'opening_order',v*2-1));RETURN answer;
 WHEN'pembelian_barang_stok'THEN m:='purchase';e:=(r->>'id')::uuid;k:=r->>'jenis';n:=(r->>'ordinal')::bigint;
 WHEN'leg_penerimaan_barang68'THEN m:='receiving';e:=(r->>'id')::uuid;k:=r->>'jenis';n:=(r->>'ordinal')::bigint;
 WHEN'transfer_stok'THEN m:='transfer';e:=(r->>'id')::uuid;k:=r->>'jenis';n:=(r->>'ordinal')::bigint;
 WHEN'konversi_produk'THEN m:='conversion';e:=(r->>'id')::uuid;k:='masuk';n:=(r->>'ordinal')::bigint;
 WHEN'koreksi_konversi_produk'THEN m:='conversion';e:=(r->>'id')::uuid;k:='balik';n:=(r->>'ordinal')::bigint;
 WHEN'faktur_barang_stok'THEN m:='sale';e:=(r->>'id')::uuid;k:='keluar';n:=(r->>'ordinal')::bigint;
 WHEN'versi_pengiriman46' THEN
  e:=(r->>'id')::uuid;
  IF nullif(r->>'ordinal_balik','')::bigint>0 THEN answer:=answer||jsonb_build_array(jsonb_build_object('module','shipment','event_id',e,'kind','balik','stock_ordinal',(r->>'ordinal_balik')::bigint,'opening_order',0));END IF;
  IF nullif(r->>'ordinal_keluar','')::bigint>0 THEN answer:=answer||jsonb_build_array(jsonb_build_object('module','shipment','event_id',e,'kind','keluar','stock_ordinal',(r->>'ordinal_keluar')::bigint,'opening_order',0));END IF;RETURN answer;
 WHEN'gerakan_penjualan47'THEN
  k:=r->>'kaki';m:=CASE WHEN k IN('keluar','balik')THEN'sale'ELSE'sales_return'END;e:=(r->>'peristiwa_id')::uuid;n:=(r->>'ordinal')::bigint;
 WHEN'leg_penyelesaian69'THEN
  -- An invoice from a receipt has no physical ordinal and must not make a lot.
  n:=nullif(r->>'ordinal_stok','')::bigint;IF n IS NULL THEN RETURN answer;END IF;
  m:='purchase_return';e:=(r->>'id')::uuid;k:=r->>'jenis';
 ELSE RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Tabel sumber lot belum mempunyai adapter';END CASE;
 IF e IS NULL OR n IS NULL OR n<=0 OR k IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas kaki sumber lot tidak lengkap';END IF;
 RETURN jsonb_build_array(jsonb_build_object('module',m,'event_id',e,'kind',k,'stock_ordinal',n,'opening_order',0));
END $$;

CREATE FUNCTION lajur._sebelum_sumber_lot72()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;legs jsonb;
BEGIN
 t:=(to_jsonb(NEW)->>'perusahaan_id')::uuid;
 IF t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Sumber lot bukan perusahaan aktif';END IF;
 legs:=lajur._kaki_sumber_lot72(TG_TABLE_NAME,to_jsonb(NEW));
 IF jsonb_array_length(legs)>0 THEN
  PERFORM lajur._kontrak_lot72();
  -- Existing no-policy inventory behaviour is retained. Its later baseline is
  -- honestly unidentified; a purchase batch is never guessed retrospectively.
  PERFORM lajur._mulai_catatan_lot72(t);
 END IF;
 RETURN NEW;
END $$;

CREATE FUNCTION lajur._antre_sumber_lot72()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;x jsonb;legs jsonb;
BEGIN
 t:=(to_jsonb(NEW)->>'perusahaan_id')::uuid;
 IF t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Antrean lot bukan perusahaan aktif';END IF;
 IF NOT EXISTS(SELECT FROM lajur.kebijakan_lot72 WHERE perusahaan_id=t)THEN RETURN NULL;END IF;
 legs:=lajur._kaki_sumber_lot72(TG_TABLE_NAME,to_jsonb(NEW));
 FOR x IN SELECT value FROM jsonb_array_elements(legs)LOOP
  INSERT INTO lajur.antrean_lot72(perusahaan_id,transaksi,modul,event_id,kaki,ordinal_stok,urutan_awal)
  VALUES(t,pg_current_xact_id(),x->>'module',(x->>'event_id')::uuid,x->>'kind',(x->>'stock_ordinal')::bigint,(x->>'opening_order')::integer);
 END LOOP;
 RETURN NULL;
END $$;

CREATE FUNCTION lajur._selesaikan_antrean_lot72(t uuid)RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE r record;v lajur.versi_konversi_lot72%ROWTYPE;allocations jsonb;output_costs jsonb;aux_id uuid;source jsonb;pairs jsonb:='[]';pins jsonb;
BEGIN
 IF t IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Penyelesaian lot bukan perusahaan aktif';END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/lot72/company/'||t::text,72));
 IF NOT EXISTS(SELECT FROM lajur.antrean_lot72 WHERE perusahaan_id=t AND transaksi=pg_current_xact_id())THEN RETURN;END IF;
 PERFORM lajur._kontrak_lot72();pins:=lajur._pin_instalasi_lot72();
 -- Every row from THIS transaction is already known when the deferred callback
 -- runs. Inverse/replacement legs are drained in canonical physical order.
 FOR r IN SELECT *FROM lajur.antrean_lot72 WHERE perusahaan_id=t AND transaksi=pg_current_xact_id()
  ORDER BY ordinal_stok,urutan_awal,modul,event_id,kaki LOOP
  allocations:=NULL;output_costs:=NULL;
  IF r.modul='conversion'AND r.kaki='masuk'THEN
   SELECT *INTO v FROM lajur.versi_konversi_lot72 WHERE(perusahaan_id,canonical_id)=(t,r.event_id);
   IF FOUND THEN
    allocations:=v.snapshot->'effective_allocations';output_costs:=v.payload->'input'->'operational_allocation';
    IF jsonb_typeof(allocations)IS DISTINCT FROM'array'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi tersimpan pada dokumen konversi tidak lengkap';END IF;
    IF output_costs='null'::jsonb THEN output_costs:=NULL;END IF;
   END IF;
  END IF;
  aux_id:=lajur._cerminkan_lot72(t,r.modul,r.event_id,r.kaki,pins,allocations,output_costs);
  SELECT sumber INTO STRICT source FROM lajur.peristiwa_lot72 WHERE(perusahaan_id,peristiwa_lot72.id)=(t,aux_id);
  pairs:=pairs||(SELECT coalesce(jsonb_agg(jsonb_build_object('warehouse_id',x->>'warehouse_id','product_id',x->>'product_id')),'[]')FROM jsonb_array_elements(source)x);
 END LOOP;
 -- A full parity proof is mandatory after EVERY pending source was mirrored.
 -- No future pending leg is excluded, and queue deletion commits atomically
 -- with both immutable books. A failed proof rolls all source writes back.
 PERFORM lajur._bukti_saldo_cermin_lot72(t,pairs,NULL,NULL);
 DELETE FROM lajur.antrean_lot72 WHERE perusahaan_id=t AND transaksi=pg_current_xact_id();
END $$;
CREATE FUNCTION lajur._bukti_antrean_lot72()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 PERFORM lajur._selesaikan_antrean_lot72(NEW.perusahaan_id);RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER selesaikan_antrean_lot72 AFTER INSERT ON lajur.antrean_lot72 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur._bukti_antrean_lot72();

-- Acquire the auxiliary company lock BEFORE the canonical ordinal counter
-- takes its row lock. A header BEFORE-row hook alone is too late and can form
-- counter→aux versus adapter aux→counter deadlocks on disjoint products.
CREATE FUNCTION lajur._kunci_urutan_lot72()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();
 PERFORM lajur._kontrak_lot72();
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/lot72/company/'||t::text,72));
 RETURN NULL;
END $$;
CREATE TRIGGER a_kunci_urutan_lot72 BEFORE INSERT OR UPDATE ON lajur.nomor_transfer_stok FOR EACH STATEMENT EXECUTE FUNCTION lajur._kunci_urutan_lot72();
REVOKE ALL ON FUNCTION lajur._kunci_urutan_lot72()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

DO $source_hooks$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['saldo_awal_stok','pembelian_barang_stok','leg_penerimaan_barang68','transfer_stok','konversi_produk','koreksi_konversi_produk','faktur_barang_stok','versi_pengiriman46','gerakan_penjualan47','leg_penyelesaian69']LOOP
  EXECUTE format('CREATE TRIGGER a_mulai_lot72 BEFORE INSERT ON lajur.%I FOR EACH ROW EXECUTE FUNCTION lajur._sebelum_sumber_lot72()',n);
  EXECUTE format('CREATE TRIGGER z_antre_lot72 AFTER INSERT ON lajur.%I FOR EACH ROW EXECUTE FUNCTION lajur._antre_sumber_lot72()',n);
 END LOOP;
END $source_hooks$;
REVOKE ALL ON FUNCTION lajur._kaki_sumber_lot72(text,jsonb),lajur._sebelum_sumber_lot72(),lajur._antre_sumber_lot72(),lajur._selesaikan_antrean_lot72(uuid),lajur._bukti_antrean_lot72()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
