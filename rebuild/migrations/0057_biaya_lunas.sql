-- Add only the capability to correct an originally deferred expense after settlement.
-- Applied0016/0017 remain immutable. No rows, ledger, anchors, periods or ACLs of
-- the financial writer are rewritten. The official installer records marker57
-- in this same transaction, after this source has been applied.
DO $expense_settled57$
DECLARE src text;definition text;before_attrs jsonb;after_attrs jsonb;after_src text;
 anchor text:=$guard57$    IF NOT EXISTS(SELECT FROM lajur.item_dokumen_biaya i JOIN lajur.jangkar_item_biaya m
      ON (m.perusahaan_id,m.dokumen_id,m.urutan)=(i.perusahaan_id,i.dokumen_id,i.urutan)
      WHERE (i.perusahaan_id,i.dokumen_id)=(tenant,p_asal) AND i.mode_bayar='terutang'
      AND i.jumlah>coalesce((SELECT sum(x.jumlah) FILTER(WHERE k.pembayaran_id IS NULL) FROM lajur.pembayaran_item_biaya x
        LEFT JOIN lajur.koreksi_pembayaran_item k ON (k.perusahaan_id,k.pembayaran_id)=(x.perusahaan_id,x.jurnal_id)
        WHERE (x.perusahaan_id,x.dokumen_id,x.urutan)=(tenant,m.jangkar_dokumen_id,m.jangkar_urutan)),0))
    THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ubah dokumen yang seluruh utangnya lunas belum didukung; koreksi pembayaran melalui versi terbaru'; END IF;
$guard57$;
BEGIN
 SELECT p.prosrc,pg_get_functiondef(p.oid),to_jsonb(p)-'prosrc'
 INTO STRICT src,definition,before_attrs
 FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.ubah_dokumen_biaya(uuid,integer,uuid,text,jsonb,text)')
 AND p.proowner='lajur_pilot_owner'::regrole AND p.prosecdef
 AND p.proconfig=ARRAY['search_path=pg_catalog']
 AND p.prolang=(SELECT oid FROM pg_language WHERE lanname='plpgsql')
 AND p.prorettype='jsonb'::regtype;
 IF encode(sha256(convert_to(src,'UTF8')),'hex')<>'ab70d1841c026c6cdaf2d79ff4a75a902ba860b0042211eea167c73928a4461b'
 OR(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN
  RAISE EXCEPTION 'Biaya57 writer baseline or the single settled-debt guard differs';
 END IF;
 EXECUTE replace(definition,anchor,'');
 SELECT p.prosrc,to_jsonb(p)-'prosrc' INTO STRICT after_src,after_attrs
 FROM pg_proc p WHERE p.oid=to_regprocedure('lajur.ubah_dokumen_biaya(uuid,integer,uuid,text,jsonb,text)');
 IF after_src IS DISTINCT FROM replace(src,anchor,'')
 OR encode(sha256(convert_to(after_src,'UTF8')),'hex')<>'28afbcac5978b7cf3e9282d722a92114e6b9d46f7490cf86f4bcea2638346300'
 OR after_attrs IS DISTINCT FROM before_attrs THEN
  RAISE EXCEPTION 'Biaya57 changed more than the approved writer guard';
 END IF;
END $expense_settled57$;

-- Hash-only metadata: no arguments, tenant selector, dispatch or financial data.
CREATE FUNCTION lajur.registri_biaya_lunas57()RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0057_biaya_lunas';
$$;
REVOKE ALL ON FUNCTION lajur.registri_biaya_lunas57()FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.registri_biaya_lunas57()TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
