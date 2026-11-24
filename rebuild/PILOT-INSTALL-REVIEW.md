# Kandidat Lajur Beta — belum diaktifkan

Kandidat database: `rebuild/Dockerfile.pg-runtime` dan start command
`/usr/local/bin/lajur-pg-start`. Kandidat web: `rebuild/Dockerfile`.
Kode belum boleh dipasang sampai build QA dan review operasional lulus.
Satu volume berarti penggantian deployment database menyebabkan jeda.

Sebelum staging, verifikasi readback Railway: project
`5518c07b-e1c9-4876-ae5c-89ac304ca476`, environment
`d88245f4-e0cc-4040-83ea-4ea6406ff50b`, service database
`83038144-9a2f-47f7-9644-7346cea62ea6`, volume
`47a0f73c-dd74-48fa-ad5c-c04c4a37b5a3`, mount `/var/lib/postgresql`,
satu replica, tidak ada domain atau TCP proxy. UUID volume tidak disediakan
sebagai variabel runtime sehingga harus diperiksa terpisah lewat Railway.

DB: `LAJUR_PG_MODE=private-tls`, `LAJUR_PILOT_ACTION=install-synthetic`
untuk pemasangan pertama, serta `LAJUR_PG_CA_PEM`, `LAJUR_PG_CERT_PEM`,
`LAJUR_PG_KEY_PEM`, `LAJUR_PILOT_IDENTITY_PASSWORD`,
`LAJUR_PILOT_A_ROLE_PASSWORD`, `LAJUR_PILOT_B_ROLE_PASSWORD`,
`LAJUR_PILOT_A_LOGIN_PASSWORD`, `LAJUR_PILOT_B_LOGIN_PASSWORD`. Sertifikat
server harus memiliki SAN yang sama persis dengan `RAILWAY_PRIVATE_DOMAIN`.
Sediakan rahasia hanya pada service DB melalui Railway. Launcher memeriksa
CA/SAN/key, lalu melakukan pemasangan socket-only pada cluster existing dan
beralih ke TLS; ia tidak menginisialisasi atau mereset volume.

Setelah pemasangan dipastikan berhasil, kosongkan `LAJUR_PILOT_ACTION` pada
konfigurasi deployment berikutnya. Bila proses berhenti setelah commit tetapi
sebelum menyalakan TLS, jangan ulangi instalasi: verifikasi katalog/role dan
kemudian hapus aksi tersebut. Bila gagal sebelum commit, database kosong yang
mungkin terbuat dibiarkan; jangan hapus otomatis. Perubahan variabel dan
redeploy dengan volume tunggal menimbulkan jeda.

Web membutuhkan `PORT`, `LAJUR_PUBLIC_HOST`, `LAJUR_CSRF_SECRET`,
`LAJUR_DB_HOST`, `LAJUR_DB_NAME`, `LAJUR_DB_USER`, `LAJUR_DB_PASSWORD`,
`LAJUR_DB_CA_PEM` dan `LAJUR_ROLE_PASSWORDS_JSON`. CA publik ditulis ke
filesystem sementara dengan izin privat. DB host menggunakan domain privat
service database. Kredensial web hanya identity dan role per perusahaan;
tidak ada kredensial superuser/migrator di web, SQLite, atau route posting.

Setelah uji dan pemasangan database, ubah source service web Beta existing
`f5691230-a590-4b31-aa3a-374a4d10633c`, pertahankan domain, uji `/health`
dan login/draf dua tenant melalui HTTPS. Jangan mengklaim siap dari build saja.
Rollback web ke deployment read-only terakhir yang diverifikasi; rollback DB
ke image stock PostgreSQL 18.7 dan start command socket-only sebelumnya.
Keduanya mempertahankan volume dan data; tidak melakukan reset atau DROP.

Build QA dirancang menjalankan launcher asli pada PostgreSQL sementara di
direktori build yang disposable, termasuk bootstrap socket-only, TLS, dan penolakan
koneksi. Pemeriksaan mount diinjeksi khusus fixture dan tidak membuktikan volume.
Hasil harus dibaca dari build yang sama. Ini tidak membuktikan
ingress Railway atau kesiapan produksi.
Posting, jurnal kanonis, laporan staf dan kesetaraan UI 0.27 belum terbukti.
