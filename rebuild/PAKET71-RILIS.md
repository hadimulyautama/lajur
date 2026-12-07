# Paket71 — aktif di Beta

7 Desember 2026. Satu paket Neraca Saldo, Cetak Biaya dan PPN per item Tagihan Pembelian. [PR71](https://github.com/hadimulyautama/lajur/pull/71), aplikasi `eeb26afecb29498e1ed0118948e0d288a8a1d7ec`, web `6d2cf847-b0aa-4271-8e83-cadf2def242c` SUCCESS, schema0060. Pembaca DB `d24c861284251e620f6a9b1a4af3e810c833efc4`, deployment `6e7d5ba0-25ec-4835-82b7-17ff4127207b` SUCCESS. [Receipt](bukti-paket71-rilis.json), [QA sebelum rilis](qa/paket71/QA-GABUNGAN.md).

## Yang dapat dicoba

- **Neraca Saldo:** sidebar → Neraca Saldo. Pilih tanggal, akun nol bila diperlukan dan jumlah per halaman; saldo awal, mutasi dan saldo akhir mengikuti jurnal terposting termasuk pembalik. Enam total mencakup seluruh hasil filter. Unduh CSV mengambil seluruh akun pada filter, bukan hanya halaman yang tampil. Laporan baca-saja; koreksi melalui transaksi sumber.
- **Cetak Biaya:** Biaya → buka dokumen → Cetak → Cetak / Simpan PDF. Semua item dan pembayaran terpisah beserta pembalik dimuat, termasuk lebih dari satu halaman daftar. Versi historis dan Hapus diberi konteks yang sesuai; draf belum dapat dicetak. Tidak ada cetak otomatis sebelum dokumen siap.
- **PPN Tagihan Pembelian:** Pembelian → Tambah Pembelian. Setiap barang memilih tanpa PPN, nilai termasuk/belum termasuk PPN, kemudian pencatatan Masukan atau menambah nilai persediaan. Referensi/bukti PPN wajib ketika memakai PPN. Pratinjau dan Ubah menunjukkan dampak persediaan, PPN Masukan dan utang; total utang saja tidak menyembunyikan perubahan komposisi. Simpan/Ubah/Hapus memakai inti jurnal dan pembalik existing, snapshot versi pajak serta aturan pembayaran lama.

## Batas tanggal yang jujur

Jika barang datang Senin dan tagihan pemasok bertanggal Selasa, keduanya tetap dicatat sebagai tanggal sebenarnya. Irisan PPN ini belum mendukung penerimaan dan penagihan berbeda tanggal: transaksi ber-PPN ditolak sebelum write, input tetap, dan tanggal tidak disamakan otomatis. Ini batas kemampuan aplikasi sementara, bukan aturan pajak atau persetujuan pengguna untuk menggeser tanggal. Pembelian legacy tanpa PPN mempertahankan kontraknya. Penerimaan/tagihan terpisah, PO, retur, ongkir, diskon header dan valuta asing tidak ikut paket ini.

## Bukti dan hasil

Empat job pada tiga workflow terarah exact SUCCESS: [unit/presentasi](https://github.com/hadimulyautama/lajur/actions/runs/47772645819), [Penawaran PostgreSQL](https://github.com/hadimulyautama/lajur/actions/runs/47772645814), [Pemesanan PostgreSQL](https://github.com/hadimulyautama/lajur/actions/runs/47772646121).62file unit lokal terpilih, bukti PostgreSQL/browser/akuntansi/pajak dan operator independen terpisah; tidak dijumlahkan sebagai satu fullsuite. CI penuh tidak dijalankan dan tetap menunggu perintah khusus per-run.

Pembaca60/flag0 lulus pada schema59; pembaca lama dihapus dan sesi lama0. Cadangan baru4.523.390byte diverifikasi SHA `f4d3855404fa47d3393d2aca6344c5331a880bf64430bb0fa50359e2ecdab291`, dipulihkan terkarantina di layanan DB yang sama. Operator `dff6c7d8d30b4234906d4bad6a6f9acc` COMPLETED/UNFROZEN:142tabel,4sequence, seluruh fakta lama dan binding Sistem tetap; registry56→57. Dump tidak diunduh. Volume/PG18.7/konfigurasi tetap. Sebelum pemulihan worker, dua Sistem perusahaan tidak memiliki antrean jatuh tempo. Setelah aktif, tiga mesin memiliki heartbeat baru siap pada kedua perusahaan.

Runtime219file web/279fileDB, source dan flag terverifikasi; HTTPS health/login200 dan rute terlindungi401. Chrome sesi sah Perusahaan Contoh A: Neraca Saldo dimuat dengan total seimbang; form Pembelian siap dan pilihan PPN aktif; daftar Biaya → detail → Cetak menampilkan bukti lengkap dan nomor jurnal. Tab QA ditutup. Tidak ada input finansial, Simpan, Ubah, Hapus atau printer yang dijalankan online saat smoke.

Satu URL smoke awal salah (`/pembelian/baru`) mendapat404; bukan bug rute aplikasi. Lima cek valid dipertahankan, lalu satu cek URL dari UI (`/pembelian/tagihan/baru`) mendapat401. Receipt gagal awal disimpan dan ditutup secara additive, bukan dihapus.

## Rollback dan keterbatasan

Sesudah0060, rollback kode minimum reader0060 dengan PPN baru0. Jangan kembali ke reader0059, membuang histori atau memulihkan dump lama di atas transaksi baru. Cadangan/pemulihan dibuktikan dalam cluster yang sama, bukan PITR/kehilangan volume. Hosted tulis, HP hosted, Safari/WebKit, printer fisik, skala besar dan seluruh kemungkinan balapan tidak dianggap teruji. QA finansial lengkap yang diklaim berada pada fixture sintetis terisolasi. Kas & Bank, Aset Tetap dan kandidat tim lain tidak ikut paket.
