-- Company-owned prepaid execution; historical human facts are unchanged.
-- The installation authority provisions the fixed NOLOGIN group before this DDL.
DO $$ BEGIN
 IF NOT EXISTS(SELECT FROM pg_roles WHERE rolname='lajur_automation_executor' AND NOT rolcanlogin AND NOT rolsuper AND NOT rolcreatedb AND NOT rolcreaterole AND NOT rolbypassrls AND NOT rolreplication) THEN
  RAISE EXCEPTION 'Grup eksekutor perusahaan tidak sah'; END IF;
 IF EXISTS(SELECT FROM pg_auth_members WHERE member=(SELECT oid FROM pg_roles WHERE rolname='lajur_automation_executor')) THEN
  RAISE EXCEPTION 'Grup eksekutor tidak boleh mewarisi role lain'; END IF;
END $$;
ALTER TABLE lajur.pengguna ADD COLUMN jenis_subjek text NOT NULL DEFAULT 'manusia' CHECK(jenis_subjek IN('manusia','sistem'));
ALTER TABLE lajur.pengguna ADD CONSTRAINT pengguna_jenis_unik41 UNIQUE(id,jenis_subjek);
CREATE TABLE lajur.eksekutor_perusahaan41(
 perusahaan_id uuid PRIMARY KEY REFERENCES lajur.perusahaan(id),
 pengguna_id uuid NOT NULL UNIQUE,jenis_subjek text NOT NULL DEFAULT 'sistem' CHECK(jenis_subjek='sistem'),
 role_name name NOT NULL UNIQUE,role_oid oid NOT NULL UNIQUE,aktif boolean NOT NULL DEFAULT false,
 FOREIGN KEY(pengguna_id,jenis_subjek) REFERENCES lajur.pengguna(id,jenis_subjek)
);
REVOKE ALL ON lajur.eksekutor_perusahaan41 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
GRANT SELECT ON lajur.eksekutor_perusahaan41 TO lajur_pilot_identity;
CREATE TABLE lajur.audit_eksekutor41(
 id uuid PRIMARY KEY DEFAULT gen_random_uuid(),perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),
 tindakan text NOT NULL,prinsipal name NOT NULL,lama jsonb,baru jsonb,waktu timestamptz NOT NULL DEFAULT clock_timestamp()
);
REVOKE ALL ON lajur.audit_eksekutor41 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE TRIGGER audit_eksekutor_tetap41 BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.audit_eksekutor41 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE FUNCTION lajur.jaga_eksekutor41() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM pg_advisory_xact_lock(714602983771::bigint);
 IF TG_OP<>'DELETE' THEN
  IF NOT EXISTS(SELECT FROM pg_roles r WHERE(r.rolname,r.oid)=(NEW.role_name,NEW.role_oid)
   AND(r.rolcanlogin OR NOT NEW.aktif) AND r.rolinherit AND NOT r.rolsuper AND NOT r.rolcreatedb AND NOT r.rolcreaterole AND NOT r.rolbypassrls AND NOT r.rolreplication
   AND EXISTS(SELECT FROM pg_auth_members m JOIN pg_roles g ON g.oid=m.roleid WHERE m.member=r.oid AND g.rolname='lajur_automation_executor' AND m.inherit_option AND NOT m.admin_option AND NOT m.set_option)
   AND NOT EXISTS(SELECT FROM pg_auth_members m JOIN pg_roles g ON g.oid=m.roleid WHERE m.member=r.oid AND g.rolname<>'lajur_automation_executor')) THEN
   RAISE EXCEPTION 'Binding eksekutor perusahaan tidak sah';END IF;
  IF EXISTS(SELECT FROM lajur.keanggotaan WHERE pengguna_id=NEW.pengguna_id) OR EXISTS(SELECT FROM lajur.prinsipal WHERE role_name=NEW.role_name OR role_oid=NEW.role_oid) THEN
   RAISE EXCEPTION 'Eksekutor Sistem tidak boleh memakai keanggotaan manusia';END IF;
 END IF;
 INSERT INTO lajur.audit_eksekutor41(perusahaan_id,tindakan,prinsipal,lama,baru)
 VALUES(CASE WHEN TG_OP='DELETE' THEN OLD.perusahaan_id ELSE NEW.perusahaan_id END,TG_OP,session_user,CASE WHEN TG_OP='INSERT' THEN NULL ELSE to_jsonb(OLD) END,CASE WHEN TG_OP='DELETE' THEN NULL ELSE to_jsonb(NEW) END);
 RETURN NULL;
END $$;
CREATE TRIGGER jaga_eksekutor41 AFTER INSERT OR UPDATE OR DELETE ON lajur.eksekutor_perusahaan41 FOR EACH ROW EXECUTE FUNCTION lajur.jaga_eksekutor41();
CREATE FUNCTION lajur.jaga_jenis_subjek41() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
 PERFORM pg_advisory_xact_lock(714602983771::bigint);
 IF TG_TABLE_NAME='pengguna' THEN
  IF TG_OP='UPDATE' AND NEW.jenis_subjek IS DISTINCT FROM OLD.jenis_subjek THEN RAISE EXCEPTION 'Jenis subjek audit tidak dapat diubah';END IF;
  IF NEW.jenis_subjek='sistem' AND NEW.aktif THEN RAISE EXCEPTION 'Subjek Sistem bukan akun login manusia';END IF;
 ELSE
  IF EXISTS(SELECT FROM lajur.pengguna WHERE id=NEW.pengguna_id AND jenis_subjek='sistem') THEN RAISE EXCEPTION 'Sistem bukan anggota staf';END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER jaga_jenis_subjek41 BEFORE INSERT OR UPDATE ON lajur.pengguna FOR EACH ROW EXECUTE FUNCTION lajur.jaga_jenis_subjek41();
CREATE TRIGGER jaga_anggota_subjek41 BEFORE INSERT OR UPDATE ON lajur.keanggotaan FOR EACH ROW EXECUTE FUNCTION lajur.jaga_jenis_subjek41();
CREATE TRIGGER kunci_otoritas41 BEFORE INSERT OR UPDATE OR DELETE OR TRUNCATE ON lajur.eksekutor_perusahaan41 FOR EACH STATEMENT EXECUTE FUNCTION lajur.kunci_perubahan_otoritas();
CREATE FUNCTION lajur.sistem_perusahaan41(p_perusahaan uuid) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT FROM lajur.eksekutor_perusahaan41 p JOIN pg_roles r ON(r.rolname,r.oid)=(p.role_name,p.role_oid)
 JOIN lajur.pengguna u ON(u.id,u.jenis_subjek)=(p.pengguna_id,'sistem') JOIN lajur.perusahaan c ON c.id=p.perusahaan_id
 WHERE p.perusahaan_id=p_perusahaan AND p.aktif AND c.aktif AND NOT u.aktif
 AND r.rolcanlogin AND r.rolinherit AND NOT r.rolsuper AND NOT r.rolbypassrls AND NOT r.rolreplication AND NOT r.rolcreatedb AND NOT r.rolcreaterole
 AND EXISTS(SELECT FROM pg_auth_members m JOIN pg_roles g ON g.oid=m.roleid WHERE m.member=r.oid AND g.rolname='lajur_automation_executor' AND m.inherit_option AND NOT m.admin_option AND NOT m.set_option)
 AND NOT EXISTS(SELECT FROM pg_auth_members m JOIN pg_roles g ON g.oid=m.roleid WHERE m.member=r.oid AND g.rolname<>'lajur_automation_executor')
 AND has_database_privilege(r.oid,current_database(),'CONNECT') AND has_schema_privilege(r.oid,'lajur','USAGE'))
$$;
-- Rebuildable operational status, never a financial receipt or proof of posting.
CREATE TABLE lajur.kesehatan_otomasi41(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),mesin text NOT NULL CHECK(mesin IN('prepaid41','recurring41')),
 status text NOT NULL CHECK(status IN('siap','gangguan')),alasan text NOT NULL CHECK(alasan IN('','transport','konfigurasi','metadata')),
 diperiksa_pada timestamptz NOT NULL,PRIMARY KEY(perusahaan_id,mesin),
 CHECK((status='siap')=(alasan=''))
);
REVOKE ALL ON lajur.kesehatan_otomasi41 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE FUNCTION lajur.catat_kesehatan_otomasi41(p_perusahaan uuid,p_mesin text,p_status text,p_alasan text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$ BEGIN
 IF session_user<>'lajur_pilot_identity' OR p_mesin NOT IN('prepaid41','recurring41') OR p_mesin IS NULL
 OR p_status NOT IN('siap','gangguan') OR p_status IS NULL OR p_alasan NOT IN('','transport','konfigurasi','metadata') OR p_alasan IS NULL
 OR(p_status='siap')IS DISTINCT FROM(p_alasan='') OR NOT EXISTS(SELECT FROM lajur.eksekutor_perusahaan41 WHERE perusahaan_id=p_perusahaan) THEN
 RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Status operasional tidak sah';END IF;
 INSERT INTO lajur.kesehatan_otomasi41(perusahaan_id,mesin,status,alasan,diperiksa_pada)VALUES(p_perusahaan,p_mesin,p_status,p_alasan,clock_timestamp())
 ON CONFLICT(perusahaan_id,mesin)DO UPDATE SET status=excluded.status,alasan=excluded.alasan,diperiksa_pada=excluded.diperiksa_pada;
END $$;
CREATE OR REPLACE FUNCTION lajur.konteks() RETURNS TABLE(pengguna_id uuid,perusahaan_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT p.pengguna_id,p.perusahaan_id FROM lajur.prinsipal p JOIN pg_roles r ON(r.rolname,r.oid)=(p.role_name,p.role_oid)
 JOIN lajur.keanggotaan m ON(m.pengguna_id,m.perusahaan_id)=(p.pengguna_id,p.perusahaan_id)
 JOIN lajur.pengguna u ON u.id=p.pengguna_id JOIN lajur.perusahaan c ON c.id=p.perusahaan_id
 WHERE p.role_name=session_user AND m.aktif AND u.aktif AND u.jenis_subjek='manusia' AND c.aktif AND m.peran='admin'
 UNION ALL
 SELECT p.pengguna_id,p.perusahaan_id FROM lajur.eksekutor_perusahaan41 p
 WHERE p.role_name=session_user AND lajur.sistem_perusahaan41(p.perusahaan_id)
$$;
CREATE FUNCTION lajur.oid_aktor41() RETURNS oid LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT p.role_oid FROM lajur.prinsipal p WHERE p.role_name=session_user
 UNION ALL SELECT p.role_oid FROM lajur.eksekutor_perusahaan41 p WHERE p.role_name=session_user
$$;
CREATE FUNCTION lajur.asal_aktor41() RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT u.jenis_subjek FROM lajur.konteks() k JOIN lajur.pengguna u ON u.id=k.pengguna_id
$$;
