# Lajur — pembangunan ulang

Ini kandidat fondasi awal, belum aplikasi staf siap rilis. Login, pilihan
perusahaan, dan draf nonposting sedang diuji bersama PostgreSQL sintetis;
posting dan laporan belum tersedia. Jangan deploy sebagai pengganti Beta.
`/health` hanya memeriksa koneksi PostgreSQL privat dengan `verify-full`, bukan
bukti bahwa aplikasi atau jurnal siap digunakan.

`Dockerfile.qa` menjalankan uji kode dan PostgreSQL sementara pada image Linux
di Railway, lalu berakhir dengan `/bin/true`. Ia tidak terhubung ke database
atau data pengguna. Pengujian HTTP memakai klien in-process dengan skema HTTPS;
ini bukan pemeriksaan ingress atau browser Railway. Migrasi draf masih kandidat: runner belum memverifikasi
target Railway dan tidak boleh dipakai untuk pemasangan pada database nyata.
`Dockerfile` adalah kandidat proses web yang belum siap rilis. Kode dan
tampilan Lajur sebelumnya tetap tersedia dalam repositori sebagai acuan.
