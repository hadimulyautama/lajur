# Jurnal Lajur — kandidat untuk CI

Migrasi `0003_jurnal.sql` menambah periode, jurnal, baris buku besar dan
audit. Posting menerima draf dan revisi, tanggal, serta kunci permintaan;
aktor dan perusahaan berasal dari principal PostgreSQL, bukan formulir.
Database memeriksa akun aktif, periode, keseimbangan dan idempotensi dalam
satu transaksi. Role web tidak diberi DML langsung atas buku atau audit.

`terapkan_jurnal` memeriksa checksum dua migrasi sebelumnya dan menjalankan
migrasi jurnal secara transaksional. Pengujian di GitHub Actions memakai
PostgreSQL sekali pakai dengan data sintetis; tidak menyentuh Railway atau
Kledo. CI mesti lulus sebelum menggabungkan perubahan.

Ini belum membuka endpoint posting, belum menghubungkan data Kledo, dan belum
membuktikan cutover atau migrasi historis. UI dan integrasi laporan menyusul
setelah otoritas penyimpanan dan hasil CI diperiksa.
