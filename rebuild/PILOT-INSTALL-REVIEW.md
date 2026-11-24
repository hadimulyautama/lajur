# Pilot Lajur: instalasi masih ditahan

Kandidat proses web adalah `rebuild/Dockerfile`; `rebuild/Dockerfile.installer`
adalah proses administratif terpisah. Jangan jalankan installer: entrypoint
memeriksa identitas layanan, mount dan koneksi socket secara fail-closed.
UUID volume perlu dibaca terpisah melalui Railway sebelum eksekusi. TLS PostgreSQL privat
belum disiapkan pada service Beta yang saat ini socket-only. Jangan mengganti
service Beta atau menganggap tes fixture sebagai bukti pemasangan nyata.

Proses web memerlukan `PORT`, `LAJUR_PUBLIC_HOST`, `LAJUR_CSRF_SECRET`,
`LAJUR_DB_HOST`, `LAJUR_DB_NAME`, `LAJUR_DB_USER`, `LAJUR_DB_PASSWORD`,
`LAJUR_DB_CA` dan `LAJUR_ROLE_PASSWORDS_JSON`. CA publik harus tersedia di
path absolut yang dapat dibaca proses nonroot dan cocok dengan SAN host;
credential runtime hanya untuk identity dan role per perusahaan. Tidak ada
fallback SQLite dan tidak ada route posting.

Proses installer terpisah memerlukan konfigurasi koneksi yang sama untuk akun
administratif sementara, dan masing-masing `LAJUR_PILOT_IDENTITY_PASSWORD`,
`LAJUR_PILOT_A_ROLE_PASSWORD`, `LAJUR_PILOT_B_ROLE_PASSWORD`,
`LAJUR_PILOT_A_LOGIN_PASSWORD`, `LAJUR_PILOT_B_LOGIN_PASSWORD`. Nilai harus
berbeda dan diberikan melalui penyimpanan rahasia operator; jangan commit.
Kandidat operasi hanya menerima database baru `lajur_beta_pilot` yang kosong,
dan menolak role atau objek yang sudah ada. Semua perubahan skema, role dan
seed berada dalam satu transaksi. Target database dan akun admin belum dibuat;
perlu bukti operasi role/password tidak bocor ke log, dan tes PostgreSQL nyata
untuk kode installer ini sebelum pemasangan. Jangan perlakukan validasi statis
sebagai hasil uji tersebut.

Cutover kelak dilakukan di service Beta existing dengan health check yang
membuktikan skema dan otoritas, setelah verifikasi koneksi privat dan smoke
login/draf pada data sintetis; URL tetap. Rollback aplikasi mengembalikan source
Beta read-only terakhir yang diverifikasi. Tidak ada penghapusan atau reset
volume dalam rollback ini. Jurnal kanonis, posting, laporan staf dan kesetaraan
seluruh UI lama belum dibuktikan pada kandidat ini.
