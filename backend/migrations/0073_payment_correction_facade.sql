-- Preserve the public four-operation contract and existing ACL scope.
-- Existing71 documents remain with their original engine and identities.
SET LOCAL ROLE lajur_pilot_owner;
ALTER FUNCTION lajur.pratinjau_uang_pemasok71(jsonb)RENAME TO _pratinjau_uang_inti72_73;
ALTER FUNCTION lajur.simpan_uang_pemasok71(jsonb)RENAME TO _simpan_uang_inti72_73;
ALTER FUNCTION lajur.batalkan_permintaan_uang_pemasok71(jsonb)RENAME TO _batalkan_uang_inti72_73;
ALTER FUNCTION lajur.baca_uang_pemasok71(text,jsonb)RENAME TO _baca_uang_inti72_73;
REVOKE ALL ON FUNCTION lajur._pratinjau_uang_inti72_73(jsonb),lajur._simpan_uang_inti72_73(jsonb),lajur._batalkan_uang_inti72_73(jsonb),lajur._baca_uang_inti72_73(text,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur.pratinjau_uang_pemasok71(p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 IF p->>'kind'='single_payment'THEN RETURN lajur.pratinjau_koreksi_pembayaran73(p);END IF;
 RETURN lajur._pratinjau_uang_inti72_73(p);
END $$;
CREATE FUNCTION lajur.simpan_uang_pemasok71(p jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 IF p->>'kind'='single_payment'THEN RETURN lajur._simpan_koreksi73(p);END IF;
 RETURN lajur._simpan_uang_inti72_73(p);
END $$;
CREATE FUNCTION lajur.batalkan_permintaan_uang_pemasok71(p jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 IF p->>'kind'='single_payment'THEN RETURN lajur._batalkan_koreksi73(p);END IF;
 RETURN lajur._batalkan_uang_inti72_73(p);
END $$;
CREATE FUNCTION lajur.baca_uang_pemasok71(p_kind text,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;doc uuid;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();
 IF p_kind IN('detail','history','request')AND jsonb_typeof(p->'id')='string'THEN
  doc:=lajur._id_penerimaan68(p->>'id');
  IF(p_kind IN('detail','history')AND EXISTS(SELECT FROM lajur.pembayaran_pembelian x WHERE(x.perusahaan_id,x.id,x.jenis)=(t,doc,'bayar')))
  OR(p_kind='request'AND(EXISTS(SELECT FROM lajur.koreksi_pembayaran73 x WHERE(x.perusahaan_id,x.permintaan_id)=(t,doc))
   OR EXISTS(SELECT FROM lajur.request_aset_kandidat x WHERE(x.perusahaan_id,x.permintaan_id,x.jalur)=(t,doc,'supplier_money71_cancel')AND x.payload->>'purpose'='cancel_unconfirmed_single_payment73')))THEN
   RETURN lajur._baca_koreksi73(p_kind,p);
  END IF;
 END IF;
 RETURN lajur._baca_uang_inti72_73(p_kind,p);
END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_uang_pemasok71(jsonb),lajur.simpan_uang_pemasok71(jsonb),lajur.batalkan_permintaan_uang_pemasok71(jsonb),lajur.baca_uang_pemasok71(text,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.pratinjau_uang_pemasok71(jsonb),lajur.simpan_uang_pemasok71(jsonb),lajur.batalkan_permintaan_uang_pemasok71(jsonb),lajur.baca_uang_pemasok71(text,jsonb)TO lajur_pilot_a,lajur_pilot_b;
