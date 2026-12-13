-- PRIVATE audit of failed component attempts only. Completion remains the
-- source-owned execution/journal (or legitimate zero), never this cooldown.
CREATE TABLE lajur.percobaan_komponen_penyesuaian108(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,aset_id uuid NOT NULL,komponen_id uuid NOT NULL,rencana_id uuid NOT NULL,
 ordinal integer NOT NULL CHECK(ordinal BETWEEN 1 AND 1200),tanggal date NOT NULL CHECK(isfinite(tanggal)),
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 alasan text NOT NULL CHECK(length(alasan)BETWEEN 1 AND 240),payload jsonb NOT NULL,
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,aset_id,komponen_id,rencana_id)REFERENCES lajur.rencana_komponen_aset_kandidat(perusahaan_id,aset_id,komponen_id,id)
);
-- New audit store's bounded next-attempt lookup; no existing history/index is altered.
CREATE INDEX percobaan_komponen_retry108 ON lajur.percobaan_komponen_penyesuaian108(perusahaan_id,rencana_id,ordinal,waktu DESC);
ALTER TABLE lajur.percobaan_komponen_penyesuaian108 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.percobaan_komponen_penyesuaian108 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.percobaan_komponen_penyesuaian108 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.percobaan_komponen_penyesuaian108 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.percobaan_komponen_penyesuaian108 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
