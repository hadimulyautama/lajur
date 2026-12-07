# Cetak Biaya — kandidat paket gabungan, belum tayang

Baseline aplikasi #70 `7635d1d2f5673ec767269c6361afdff87936382d`, schema0059; worktree berawal dari catatan rilis `eefa64d`. Root satu integrator dan pemilik deployment. Paket wajib bersama Neraca Saldo dan PPN Tagihan Pembelian; tidak ada rilis Cetak tersendiri.

GET detail → Cetak → pratinjau baca-saja → Cetak/Simpan PDF. Pembaca memakai transaksi authorized repeatable-read read-only existing, seluruh item serta riwayat pembayaran melalui anchor asli. Halaman riwayat biasa tetap memakai server pagination; cetak tidak memakai limit halaman atau tab tertutup. Tidak ada writer, perubahan skema, penomoran baru, pajak katalog mutakhir atau import reader SQLite.

Cetak memuat nomor/versi/tanggal/referensi, akun beban, penerima, rekening/utang, jatuh tempo, tag, akun PPN dan snapshot pajak, pembayaran/pembalik beserta nomor jurnal dan konteks versi. Nama perusahaan ditandai sebagai nama saat cetak karena header lama tidak menyimpan snapshot perusahaan. Versi diganti/dihapus diberi penanda historis, tanpa Dibayar/Sisa aktif yang menyesatkan. Asal otomatis memakai relasi jadwal Sistem/versi/ordinal, bukan tebakan dari nomor. Tidak mengarang NPWP/alamat/logo.

Bukti lokal awal: 6 tes pembaca,12 tes presenter,4 regresi presentasi Biaya dan15 riwayat HP PASS. Total37tes terarah; bukan fullCI atau QA aplikasi PostgreSQL. Batas: actual authenticated HTTP/PostgreSQL, visual Chromium/WebKit dan PDF multi-page serta fingerprint tanpa mutasi masih menunggu review independen. Tidak ada data hosted/Kledo dibaca atau ditulis; tidak push/deploy.

Rollback sebelum rilis: lepaskan dua modul Cetak, route GET/cetak dan ganti link kembali ke perilaku lama jika memang diputuskan; tidak mereset seluruh paket atau laporan/PPN. Setelah migrasi PPN0060, rollback kode harus mempertahankan reader0060; rollback Cetak sendiri tidak membutuhkan SQL.

Review visual independen menutup tigaP2 pada7b36482: lebar uraian, identitas item pada batas halaman dan header perusahaan panjang. Tambahan semantik cetak Hapus membedakan catatan pembayaran historis dan nomor jurnal penghapusan; bukan perubahan writer. Pengujian aplikasi/PG terpisah masih berjalan.
