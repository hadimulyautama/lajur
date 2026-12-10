-- Inactive candidate fragment. Do not assemble/install until the common
-- return47 orchestration, deferred proof, invoice capacity and UI are integrated.
-- No independent journal, stock, payment or customer-credit writer is added.
SET LOCAL ROLE lajur_pilot_owner;
DO $before_unbilled74$DECLARE n text;table_name text;BEGIN
 IF EXISTS(SELECT FROM pg_attribute WHERE attrelid='lajur.retur_penjualan47'::regclass AND attname='pengiriman46_versi_id'AND NOT attisdropped)THEN
  RAISE EXCEPTION 'Unbilled-return74 already has a footprint; reconcile before retry';END IF;
 FOR table_name,n IN VALUES('lajur.retur_penjualan47','retur_penjualan47_check'),('lajur.item_retur_penjualan47','item_retur_penjualan47_check4')LOOP
  IF(SELECT pg_get_constraintdef(oid)FROM pg_constraint WHERE conrelid=table_name::regclass AND conname=n)
    IS DISTINCT FROM'CHECK (((total_minor = (neto_minor + ppn_minor)) AND (total_minor = (kurang_piutang_minor + kredit_pelanggan_minor))))'THEN
   RAISE EXCEPTION 'Exact native return total predecessor required: %',table_name;END IF;
 END LOOP;
END $before_unbilled74$;

ALTER TABLE lajur.retur_penjualan47
 ADD COLUMN pengiriman46_versi_id uuid,
 ADD COLUMN akun_belum_tagih text,
 ADD COLUMN kurang_belum_tagih_minor bigint NOT NULL DEFAULT 0 CHECK(kurang_belum_tagih_minor BETWEEN 0 AND 100000000000000),
 ADD CONSTRAINT retur_pengiriman_versi74 FOREIGN KEY(perusahaan_id,pengiriman46_versi_id)REFERENCES lajur.versi_pengiriman46(perusahaan_id,id),
 ADD CONSTRAINT retur_belum_tagih_akun74 FOREIGN KEY(perusahaan_id,akun_belum_tagih)REFERENCES lajur.rekening(perusahaan_id,kode),
 ADD CONSTRAINT retur_sumber_pengiriman74 UNIQUE(perusahaan_id,peristiwa_id,pengiriman46_versi_id),
 DROP CONSTRAINT retur_penjualan47_check,
 ADD CONSTRAINT retur_penjualan47_total74 CHECK(total_minor=neto_minor+ppn_minor AND total_minor=kurang_piutang_minor+kredit_pelanggan_minor+kurang_belum_tagih_minor),
 ADD CONSTRAINT retur_penjualan47_sumber74 CHECK(
  (pengiriman46_versi_id IS NULL AND akun_belum_tagih IS NULL AND kurang_belum_tagih_minor=0)
  OR(pengiriman46_versi_id IS NOT NULL AND akun_belum_tagih IS NOT NULL AND sasaran_piutang_id IS NULL
    AND akun_piutang IS NULL AND akun_kredit_pelanggan IS NULL AND kurang_piutang_minor=0 AND kredit_pelanggan_minor=0
    AND kurang_belum_tagih_minor=total_minor));
ALTER TABLE lajur.item_retur_penjualan47
 ADD COLUMN pengiriman46_versi_id uuid,
 ADD COLUMN kurang_belum_tagih_minor bigint NOT NULL DEFAULT 0 CHECK(kurang_belum_tagih_minor BETWEEN 0 AND 100000000000000),
 ADD CONSTRAINT item_retur_pengiriman74 FOREIGN KEY(perusahaan_id,peristiwa_id,pengiriman46_versi_id)
  REFERENCES lajur.retur_penjualan47(perusahaan_id,peristiwa_id,pengiriman46_versi_id),
 DROP CONSTRAINT item_retur_penjualan47_check4,
 ADD CONSTRAINT item_retur_penjualan47_total74 CHECK(total_minor=neto_minor+ppn_minor AND total_minor=kurang_piutang_minor+kredit_pelanggan_minor+kurang_belum_tagih_minor),
 ADD CONSTRAINT item_retur_penjualan47_sumber74 CHECK(
  (pengiriman46_versi_id IS NULL AND kurang_belum_tagih_minor=0)
  OR(pengiriman46_versi_id IS NOT NULL AND kurang_belum_tagih_minor=total_minor
   AND kurang_piutang_minor=0 AND kredit_pelanggan_minor=0
   AND tagihan_peristiwa_id IS NULL AND tagihan_item_id IS NULL AND legacy_faktur31_id IS NULL AND legacy_item31_urutan IS NULL));
-- A real registry source and the header's real version must be the SAME
-- shipment, not merely two independently valid foreign keys.
ALTER TABLE lajur.sumber_penyerahan47 ADD CONSTRAINT sumber_pengiriman_tuple74
 UNIQUE(perusahaan_id,id,legacy_pengiriman46_id);
ALTER TABLE lajur.item_retur_penjualan47 ADD CONSTRAINT item_retur_sumber_pengiriman74
 FOREIGN KEY(perusahaan_id,sumber_penyerahan_id,pengiriman46_versi_id)
 REFERENCES lajur.sumber_penyerahan47(perusahaan_id,id,legacy_pengiriman46_id);

-- MATCH SIMPLE alone allows a NULL child version. The proof closes that hole
-- and reconciles the native header/items, without changing any old source or
-- writing money. The canonical posting proof must additionally bind the
-- source/customer/accounts, snapshot, journal, stock and locked capacity.
CREATE FUNCTION lajur.jaga_sumber_retur_pengiriman74()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $sourceproof74$
DECLARE h lajur.retur_penjualan47%ROWTYPE;n bigint;matched boolean;event_action text;
 net numeric;vat numeric;total numeric;cost numeric;unbilled numeric;ar numeric;credit numeric;
BEGIN
 SELECT * INTO STRICT h FROM lajur.retur_penjualan47
  WHERE(perusahaan_id,peristiwa_id)=(NEW.perusahaan_id,NEW.peristiwa_id);
 IF h.pengiriman46_versi_id IS NULL THEN RETURN NULL;END IF;
 IF h.perusahaan_id IS DISTINCT FROM(SELECT perusahaan_id FROM lajur.konteks())THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan bukti retur pengiriman tidak sesuai';END IF;
 SELECT count(*),bool_and(i.pengiriman46_versi_id IS NOT DISTINCT FROM h.pengiriman46_versi_id),
  sum(i.neto_minor::numeric),sum(i.ppn_minor::numeric),sum(i.total_minor::numeric),sum(i.hpp_minor::numeric),
  sum(i.kurang_belum_tagih_minor::numeric),sum(i.kurang_piutang_minor::numeric),sum(i.kredit_pelanggan_minor::numeric)
 INTO n,matched,net,vat,total,cost,unbilled,ar,credit FROM lajur.item_retur_penjualan47 i
 WHERE(i.perusahaan_id,i.peristiwa_id)=(h.perusahaan_id,h.peristiwa_id);
 SELECT aksi INTO STRICT event_action FROM lajur.peristiwa_penjualan47
  WHERE(perusahaan_id,id,jenis)=(h.perusahaan_id,h.peristiwa_id,'retur');
 IF event_action='hapus'THEN
  IF n<>0 OR(h.neto_minor,h.ppn_minor,h.total_minor,h.hpp_minor,h.kurang_belum_tagih_minor,h.kurang_piutang_minor,h.kredit_pelanggan_minor)
   IS DISTINCT FROM(0::bigint,0::bigint,0::bigint,0::bigint,0::bigint,0::bigint,0::bigint)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Hapus retur pengiriman hanya menyimpan tombstone kosong; jurnal asal dibalik berjejak';END IF;
  RETURN NULL;
 END IF;
 IF n NOT BETWEEN 1 AND 40 OR matched IS DISTINCT FROM true
 OR(net,vat,total,cost,unbilled,ar,credit)IS DISTINCT FROM
  (h.neto_minor::numeric,h.ppn_minor::numeric,h.total_minor::numeric,h.hpp_minor::numeric,
   h.kurang_belum_tagih_minor::numeric,h.kurang_piutang_minor::numeric,h.kredit_pelanggan_minor::numeric)THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber atau komponen item retur pengiriman tidak cocok dengan header';END IF;
 RETURN NULL;
END $sourceproof74$;
REVOKE ALL ON FUNCTION lajur.jaga_sumber_retur_pengiriman74()FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
CREATE CONSTRAINT TRIGGER sumber_retur_pengiriman74 AFTER INSERT ON lajur.retur_penjualan47
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_sumber_retur_pengiriman74();
CREATE CONSTRAINT TRIGGER sumber_retur_pengiriman74 AFTER INSERT ON lajur.item_retur_penjualan47
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_sumber_retur_pengiriman74();

CREATE INDEX retur_pengiriman74 ON lajur.retur_penjualan47(perusahaan_id,pengiriman46_versi_id,peristiwa_id)WHERE pengiriman46_versi_id IS NOT NULL;

-- Typed effective consumption, distinct from invoicing. The financial cutoff
-- is optional and separate from the ordinal boundary used to replay a proof.
-- Never add these amounts into _tertagih_sumber48 or reopen order fulfilment.
CREATE FUNCTION lajur._retur_pengiriman_belum_tagih74(t uuid,p_versi uuid,p_hari date DEFAULT NULL,
 p_event_before bigint DEFAULT NULL,p_kecuali uuid DEFAULT NULL,p_abaikan_akar uuid DEFAULT NULL)
RETURNS jsonb LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $unbilled74$
 WITH actual AS(
  SELECT e.id,e.akar_id,e.revisi,e.tanggal,e.ordinal,i.jumlah,i.jumlah_dasar,i.neto_minor,i.ppn_minor,i.hpp_minor
  FROM lajur.retur_penjualan47 h JOIN lajur.peristiwa_penjualan47 e
   ON(e.perusahaan_id,e.id,e.jenis)=(h.perusahaan_id,h.peristiwa_id,'retur')
  JOIN lajur.item_retur_penjualan47 i ON(i.perusahaan_id,i.peristiwa_id,i.pengiriman46_versi_id)
   =(h.perusahaan_id,h.peristiwa_id,h.pengiriman46_versi_id)
  WHERE(h.perusahaan_id,h.pengiriman46_versi_id)=(t,p_versi)AND e.aksi NOT IN('hapus','balik')
   AND e.id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR e.ordinal<p_event_before)
   AND(p_abaikan_akar IS NULL OR e.akar_id<>p_abaikan_akar)
   AND NOT EXISTS(SELECT FROM lajur.peristiwa_penjualan47 n
    WHERE(n.perusahaan_id,n.akar_id)=(t,e.akar_id)AND n.revisi>e.revisi
     AND n.id IS DISTINCT FROM p_kecuali AND(p_event_before IS NULL OR n.ordinal<p_event_before)
     AND(p_hari IS NULL OR n.tanggal<=p_hari))
   AND(p_hari IS NULL OR e.tanggal<=p_hari))
 SELECT jsonb_build_object('jumlah',coalesce(sum(jumlah),0)::text,'jumlah_dasar',coalesce(sum(jumlah_dasar),0)::text,
  'neto_minor',coalesce(sum(neto_minor::numeric),0),'ppn_minor',coalesce(sum(ppn_minor::numeric),0),
  'hpp_minor',coalesce(sum(hpp_minor::numeric),0),
  'histori',encode(sha256(convert_to(coalesce(jsonb_agg(to_jsonb(actual)ORDER BY ordinal,id),'[]')::text,'UTF8')),'hex'))FROM actual
$unbilled74$;
REVOKE ALL ON FUNCTION lajur._retur_pengiriman_belum_tagih74(uuid,uuid,date,bigint,uuid,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Current-source capacity only: the ordinal limits consumption, not source
-- version resolution. Historical proofs must use their frozen source identity.
-- All effective invoices and unbilled returns are
-- considered, including later dates. Historical reporting uses a separate
-- date cutoff above, never a backdated capacity shortcut.
CREATE FUNCTION lajur._kuota_pengiriman_belum_tagih74(t uuid,p_versi uuid,p_event_before bigint DEFAULT NULL,
 p_kecuali uuid DEFAULT NULL,p_abaikan_akar uuid DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY INVOKER SET search_path=pg_catalog AS $capacity74$
DECLARE sj lajur.versi_pengiriman46%ROWTYPE;src uuid;billed jsonb;returned jsonb;
 q numeric;n numeric;v numeric;BEGIN
 SELECT * INTO sj FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(t,p_versi);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0002',MESSAGE='Pengiriman tidak tersedia pada perusahaan ini';END IF;
 IF sj.aksi='hapus'OR EXISTS(SELECT FROM lajur.versi_pengiriman46 newer
  WHERE(newer.perusahaan_id,newer.akar_id)=(t,sj.akar_id)AND newer.revisi>sj.revisi)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi Pengiriman sudah dibalik atau diganti';END IF;
 src:=md5('lajur/penyerahan47/'||t::text||'/'||sj.id::text)::uuid;
 billed:=lajur._tertagih_sumber48(t,src,p_kecuali,p_event_before,p_abaikan_akar);
 returned:=lajur._retur_pengiriman_belum_tagih74(t,sj.id,NULL,p_event_before,p_kecuali,p_abaikan_akar);
 q:=sj.jumlah-(billed->>'jumlah')::numeric-(returned->>'jumlah')::numeric;
 n:=coalesce((sj.snapshot->'pajak47'->>'neto_minor')::numeric,sj.nilai::numeric)
  -(billed->>'neto_minor')::numeric-(returned->>'neto_minor')::numeric;
 v:=coalesce((sj.snapshot->'pajak47'->>'ppn_minor')::numeric,0)
  -(billed->>'ppn_minor')::numeric-(returned->>'ppn_minor')::numeric;
 IF q<0 OR n<0 OR v<0 OR(q=0 AND(n<>0 OR v<>0))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kuota Pengiriman, tagihan dan retur belum ditagih tidak cocok';END IF;
 RETURN jsonb_build_object('pengiriman46_versi_id',sj.id,'sumber_penyerahan_id',src,
  'pesanan_id',sj.pesanan_id,'tanggal',sj.tanggal,'jumlah',q::text,'neto_minor',n,'ppn_minor',v,
  'tertagih',billed,'retur_belum_tagih',returned,'identitas_sumber',lajur._identitas_pengiriman48(t,sj.id));
END $capacity74$;
REVOKE ALL ON FUNCTION lajur._kuota_pengiriman_belum_tagih74(uuid,uuid,bigint,uuid,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
