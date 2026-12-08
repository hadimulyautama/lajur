-- Pure arithmetic shared by commercial estimates and the unchanged invoice validator.
CREATE FUNCTION lajur._ppn_angka67(p_nilai bigint,p_tarif numeric,p_mode text)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE net numeric:=p_nilai;vat numeric;gross numeric;
BEGIN
 IF p_nilai IS NULL OR p_nilai<0 OR p_nilai>100000000000000 OR p_tarif IS NULL OR p_tarif<0 OR p_tarif>100
 OR p_mode IS NULL OR p_mode NOT IN('termasuk','belum_termasuk')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai, tarif atau mode estimasi PPN tidak sah';END IF;
 IF p_mode='termasuk'THEN vat:=round(p_nilai::numeric*p_tarif/(100+p_tarif));net:=p_nilai-vat;
 ELSE vat:=round(p_nilai::numeric*p_tarif/100);END IF;
 gross:=net+vat;
 IF net<0 OR vat<0 OR gross>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Estimasi PPN melebihi batas dokumen';END IF;
 RETURN jsonb_build_object('neto',net::bigint,'ppn',vat::bigint,'bruto',gross::bigint);
END $$;
REVOKE ALL ON FUNCTION lajur._ppn_angka67(bigint,numeric,text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
