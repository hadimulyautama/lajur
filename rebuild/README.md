# Lajur — pembangunan ulang

Ini fondasi awal, belum aplikasi staf. Rute login, tenant, draf, posting, dan
laporan belum terhubung; jangan deploy sebagai pengganti Beta yang ada.
`/health` hanya memeriksa koneksi PostgreSQL privat dengan `verify-full`, bukan
bukti bahwa aplikasi atau jurnal siap digunakan.

`Dockerfile.qa` menjalankan uji kode dan PostgreSQL sementara pada image Linux
di Railway, lalu berakhir dengan `/bin/true`. Ia tidak terhubung ke database
atau data pengguna. Migrasi draf masih kandidat: runner belum memverifikasi
target Railway dan tidak boleh dipakai untuk pemasangan pada database nyata.
`Dockerfile` adalah kandidat proses web yang belum siap rilis. Kode dan
tampilan Lajur sebelumnya tetap tersedia dalam repositori sebagai acuan.
