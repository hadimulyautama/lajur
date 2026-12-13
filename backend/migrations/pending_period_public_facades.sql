-- PRIVATE candidate install: same reviewed public component facades as native17.
-- No private helper, DML, new role, raw reader or worker permission is granted.
GRANT EXECUTE ON FUNCTION lajur.baca_kontrol_periode_buku(text,jsonb),lajur.simpan_kontrol_periode_buku(jsonb)TO lajur_pilot_a,lajur_pilot_b;
