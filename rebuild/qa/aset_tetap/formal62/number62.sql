CREATE TABLE lajur.urut_aset62(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),
 terakhir bigint NOT NULL CHECK(terakhir BETWEEN 1 AND 999999999999),PRIMARY KEY(perusahaan_id,tahun)
);
ALTER TABLE lajur.urut_aset62 ENABLE ROW LEVEL SECURITY;ALTER TABLE lajur.urut_aset62 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.urut_aset62 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
REVOKE ALL ON lajur.urut_aset62 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;
CREATE FUNCTION lajur._nomor_aset62(p_t uuid)RETURNS text LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE n bigint;yr integer:=extract(year FROM current_timestamp AT TIME ZONE'Asia/Jakarta')::integer;
BEGIN
 INSERT INTO lajur.urut_aset62 AS c VALUES(p_t,yr,1)ON CONFLICT(perusahaan_id,tahun)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO n;
 RETURN 'AST-'||yr::text||'-'||lpad(n::text,greatest(6,length(n::text)),'0');
END $$;
REVOKE ALL ON FUNCTION lajur._nomor_aset62(uuid)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
