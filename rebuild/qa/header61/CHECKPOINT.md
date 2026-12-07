# Keselarasan header bersama — kandidat

Baseline runtime Beta #71: eeb26afecb29498e1ed0118948e0d288a8a1d7ec. Perubahan hanya komponen header bersama, pemanggil web._page dan tesnya. Tombol Kembali berada satu baris dengan judul; breadcrumb tetap desktop saja. Tidak mengubah transaksi atau skema.

Bukti sebelum pada Beta baca-saja: halaman dengan Kembali lebih rendah 23,85 px desktop dan 44 px ponsel. QA renderer aktual sebelum/sesudah memakai data sintetis: 126 pengukuran, tiga modul (Kas & Bank, Biaya, Pembelian), 360/390/760/761/1366 px, terang/gelap; selisih judul dan awal konten menjadi 0 px. Tujuh konteks dan 15 alur navigasi diuji: keyboard/Enter, target 44 px, filter dan posisi scroll kembali, pending guard, konteks 422, tanpa JavaScript, serta CSS cetak. Reviewer UI visual independen memeriksa delapan tangkapan layar dan menyetujui delta shell tanpa temuan penghambat.

16 tes header/navigasi dan 34 regresi terarah konteks header, streaming shell, navigasi serta cetak Biaya lulus. Bukan CI penuh. QA memakai kode web._page aktual dengan lookup perusahaan sintetis; bukan bukti autentikasi, PostgreSQL atau form finansial. WebKit dan AFTER hosted belum diuji. Pemeriksaan hosted AFTER dilakukan setelah paket gabungan aktif.

Bukti lokal: lajur-header61-runtime/qa/FINAL-HEADER61-QA.{md,json}, paired-browser61/report.json dan tangkapan layar. Patch ini digabung ke rilis Kas & Bank; belum push/deploy terpisah. Rollback kode memakai pembaca skema yang sama, tanpa perubahan database.
