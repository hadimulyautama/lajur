-- Read-path index only. Canonical journal, RLS, roles and posting stay unchanged.
CREATE INDEX baris_jurnal_perusahaan_akun_nilai_idx
ON lajur.baris_jurnal USING btree (perusahaan_id, akun) INCLUDE (debit, kredit);
