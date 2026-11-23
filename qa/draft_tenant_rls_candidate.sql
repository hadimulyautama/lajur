-- REVIEW CANDIDATE ONLY: no runtime grant or activation is included.
-- Requires an independently verified, non-bypass principal registry and
-- tenant-bound session_user connections. The shared Django identity login is
-- deliberately not a usable principal for draft data.
DO $guard$
BEGIN
  IF pg_catalog.to_regclass('lajur_identity.django_runtime_manualjournaldraft') IS NULL
     OR pg_catalog.to_regprocedure('lajur_private.current_company()') IS NULL
     OR pg_catalog.to_regprocedure('lajur_private.current_actor()') IS NULL
     OR EXISTS (
       SELECT 1 FROM pg_catalog.pg_policy p
       WHERE p.polrelid = 'lajur_identity.django_runtime_manualjournaldraft'::pg_catalog.regclass
     ) THEN
    RAISE EXCEPTION 'draft isolation prerequisites unavailable' USING ERRCODE = '42501';
  END IF;
END
$guard$;

ALTER TABLE lajur_identity.django_runtime_manualjournaldraft ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur_identity.django_runtime_manualjournaldraft FORCE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE lajur_identity.django_runtime_manualjournaldraft FROM PUBLIC;

CREATE POLICY draft_select ON lajur_identity.django_runtime_manualjournaldraft
  FOR SELECT USING (company_id = lajur_private.current_company());
CREATE POLICY draft_insert ON lajur_identity.django_runtime_manualjournaldraft
  FOR INSERT WITH CHECK (company_id = lajur_private.current_company()
                         AND created_by_id = lajur_private.current_actor());
CREATE POLICY draft_update ON lajur_identity.django_runtime_manualjournaldraft
  FOR UPDATE USING (company_id = lajur_private.current_company())
  WITH CHECK (company_id = lajur_private.current_company());
CREATE POLICY draft_delete ON lajur_identity.django_runtime_manualjournaldraft
  FOR DELETE USING (company_id = lajur_private.current_company());
