# Lajur — kandidat jurnal untuk ditinjau

Satu aplikasi memakai sesi pengguna, pemilihan perusahaan, draf dan jurnal.
Posting, rincian jurnal dan buku besar dinonaktifkan secara default;
`LAJUR_POSTING_ENABLED=1` hanya boleh diberikan setelah migrasi, role dan
readiness diperiksa. Role web tidak mendapat DML langsung pada buku/audit.

Migrasi `0003_jurnal.sql` memeriksa perusahaan, akun aktif, periode,
keseimbangan dan idempotensi dalam satu transaksi. `terapkan_jurnal`
memverifikasi checksum migrasi sebelumnya. GitHub Actions menguji PostgreSQL
18.7 dan HTTP secara sintetis; fixture database sekali pakai tidak menyentuh
Railway, data perusahaan, atau Kledo.

Belum ada migrasi histori Kledo atau bukti cutover. CI bukan pemeriksaan
browser atau ingress Railway. Jangan memasang sebelum review, provisioning
role terbatas, konfigurasi TLS dan tes pada service accounting tersedia.

Untuk database bawaan pada service Lajur existing, nama `postgres` hanya
akan diterima bila project, environment dan `LAJUR_DB_SERVICE_ID` cocok;
akun web tetap non-superuser dan TLS `verify-full` tetap wajib. Kecocokan
metadata dan koneksi privat harus diperiksa sebelum cutover.
