-- DRAFT ONLY: additive PPN pair metadata. No migration number/registry allocation.
-- Install inside one transaction as lajur_pilot_owner on an isolated schema74 fixture.
-- Existing tax writers, account validators, rounding and posting functions stay unchanged.
CREATE TABLE lajur.pajak_pasangan (
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,
 beli_id uuid NOT NULL,jual_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 waktu timestamptz NOT NULL DEFAULT transaction_timestamp(),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id),UNIQUE(perusahaan_id,id,beli_id,jual_id),
 CHECK(id<>beli_id AND id<>jual_id AND beli_id<>jual_id),
 FOREIGN KEY(perusahaan_id,beli_id) REFERENCES lajur.pajak(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,jual_id) REFERENCES lajur.pajak(perusahaan_id,id)
);
CREATE TABLE lajur.versi_pajak_pasangan (
 perusahaan_id uuid NOT NULL,pasangan_id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi>0),
 permintaan_id uuid NOT NULL,beli_id uuid NOT NULL,jual_id uuid NOT NULL,
 beli_versi_id uuid NOT NULL,jual_versi_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 payload jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT transaction_timestamp(),
 PRIMARY KEY(perusahaan_id,pasangan_id,revisi),UNIQUE(perusahaan_id,permintaan_id),
 UNIQUE(perusahaan_id,beli_versi_id),UNIQUE(perusahaan_id,jual_versi_id),
 CHECK(beli_versi_id<>jual_versi_id),
 FOREIGN KEY(perusahaan_id,pasangan_id,beli_id,jual_id) REFERENCES lajur.pajak_pasangan(perusahaan_id,id,beli_id,jual_id),
 FOREIGN KEY(perusahaan_id,beli_id,beli_versi_id) REFERENCES lajur.versi_pajak(perusahaan_id,pajak_id,id),
 FOREIGN KEY(perusahaan_id,jual_id,jual_versi_id) REFERENCES lajur.versi_pajak(perusahaan_id,pajak_id,id)
);
ALTER TABLE lajur.pajak_pasangan ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.pajak_pasangan FORCE ROW LEVEL SECURITY;
CREATE POLICY batas_perusahaan ON lajur.pajak_pasangan USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
ALTER TABLE lajur.versi_pajak_pasangan ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.versi_pajak_pasangan FORCE ROW LEVEL SECURITY;
CREATE POLICY batas_perusahaan ON lajur.versi_pajak_pasangan USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER pajak_pasangan_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.pajak_pasangan FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE TRIGGER versi_pajak_pasangan_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.versi_pajak_pasangan FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.pajak_pasangan,lajur.versi_pajak_pasangan FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;
GRANT SELECT ON lajur.pajak_pasangan,lajur.versi_pajak_pasangan TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.simpan_pajak_pasangan(p_id uuid,p_beli uuid,p_jual uuid,p_key uuid,p_vb uuid,p_vj uuid,p_rev integer,
 p_kode text,p_nama text,p_mulai date,p_sampai date,p_tarif numeric,p_masukan text,p_keluaran text,p_ref text,p_pasal text,p_ganti boolean)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;r lajur.pajak_pasangan%ROWTYPE;known lajur.versi_pajak_pasangan%ROWTYPE;cmd jsonb;current_rev integer;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT pengguna_id,perusahaan_id INTO STRICT a,t FROM lajur.konteks();
 IF p_id IS NULL OR p_beli IS NULL OR p_jual IS NULL OR p_key IS NULL OR p_vb IS NULL OR p_vj IS NULL
 OR p_id=p_beli OR p_id=p_jual OR p_beli=p_jual OR p_vb=p_vj OR p_rev IS NULL OR p_rev<0 OR p_rev>=1000000 OR p_ganti IS NULL
 OR p_tarif IS NULL OR p_tarif<=0 OR p_tarif>100 OR p_mulai IS NULL OR p_masukan IS NULL OR p_keluaran IS NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Lengkapi identitas pasangan, profil DPP umum dan kedua akun';END IF;
 cmd:=jsonb_build_object('id',p_id,'beli',p_beli,'jual',p_jual,'key',p_key,'vb',p_vb,'vj',p_vj,'rev',p_rev,'kode',p_kode,'nama',p_nama,
  'mulai',p_mulai,'sampai',p_sampai,'tarif',p_tarif,'masukan',p_masukan,'keluaran',p_keluaran,'ref',p_ref,'pasal',p_pasal,'ganti',p_ganti);
 -- One standard family per company; a key never chooses a family by name or rate.
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur.ppn-pasangan:'||t::text,0));
 SELECT * INTO known FROM lajur.versi_pajak_pasangan WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF known.payload IS DISTINCT FROM cmd OR known.pengguna_id<>a THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas permintaan pajak sudah dipakai untuk isian berbeda';END IF;
  RETURN jsonb_build_object('pasangan_id',known.pasangan_id,'revisi',known.revisi,'permintaan_id',p_key,'beli_id',known.beli_id,'jual_id',known.jual_id,'beli_versi_id',known.beli_versi_id,'jual_versi_id',known.jual_versi_id,'replayed',true);
 END IF;
 SELECT * INTO r FROM lajur.pajak_pasangan WHERE perusahaan_id=t FOR UPDATE;
 IF FOUND THEN
  IF(r.id,r.beli_id,r.jual_id)IS DISTINCT FROM(p_id,p_beli,p_jual)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perusahaan sudah mempunyai pasangan PPN standar; buka pengaturan tersimpan';END IF;
  IF p_rev=0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pasangan sudah tersimpan; periksa revisi terbaru';END IF;
  SELECT b.revisi INTO current_rev FROM lajur.pajak b JOIN lajur.pajak j ON(j.perusahaan_id,j.id)=(t,p_jual)
   WHERE(b.perusahaan_id,b.id)=(t,p_beli)AND b.arah='beli'AND j.arah='jual'AND b.revisi=j.revisi AND b.aktif AND j.aktif;
  IF current_rev IS DISTINCT FROM p_rev THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Revisi atau status kedua arah berubah; tinjau pengaturan';END IF;
 ELSE
  IF p_rev<>0 OR EXISTS(SELECT FROM lajur.pajak WHERE perusahaan_id=t AND id IN(p_beli,p_jual))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas aturan baru tidak tersedia';END IF;
 END IF;
 -- Reuse the exact eligibility functions of the two canonical consumers.
 IF NOT lajur._akun_masukan_pembelian60(t,p_masukan) OR NOT lajur.akun_pajak_sesuai(t,'jual',p_keluaran) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun PPN Masukan dan PPN Keluaran aktif perusahaan ini yang sesuai';END IF;
 PERFORM lajur.tambah_versi_pajak(p_beli,p_rev,p_kode,p_nama,'beli',p_vb,p_mulai,p_sampai,'terutang',p_tarif,'umum',1,1,p_masukan,p_ref,p_pasal,p_ganti);
 PERFORM lajur.tambah_versi_pajak(p_jual,p_rev,p_kode,p_nama,'jual',p_vj,p_mulai,p_sampai,'terutang',p_tarif,'umum',1,1,p_keluaran,p_ref,p_pasal,p_ganti);
 IF r.id IS NULL THEN INSERT INTO lajur.pajak_pasangan(perusahaan_id,id,beli_id,jual_id,pengguna_id)VALUES(t,p_id,p_beli,p_jual,a);END IF;
 INSERT INTO lajur.versi_pajak_pasangan(perusahaan_id,pasangan_id,revisi,permintaan_id,beli_id,jual_id,beli_versi_id,jual_versi_id,pengguna_id,payload)
 VALUES(t,p_id,p_rev+1,p_key,p_beli,p_jual,p_vb,p_vj,a,cmd);
 RETURN jsonb_build_object('pasangan_id',p_id,'revisi',p_rev+1,'permintaan_id',p_key,'beli_id',p_beli,'jual_id',p_jual,'beli_versi_id',p_vb,'jual_versi_id',p_vj,'replayed',false);
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_pajak_pasangan(uuid,uuid,uuid,uuid,uuid,uuid,integer,text,text,date,date,numeric,text,text,text,text,boolean) FROM PUBLIC,lajur_pilot_identity;
GRANT EXECUTE ON FUNCTION lajur.simpan_pajak_pasangan(uuid,uuid,uuid,uuid,uuid,uuid,integer,text,text,date,date,numeric,text,text,text,text,boolean) TO lajur_pilot_a,lajur_pilot_b;
