# Pemisahan Jurnal Umum dan Jurnal Manual

Status: kandidat; belum tayang. Baseline aplikasi `35c6072f1e53e990c0d994f436be73dfefa516b6`, skema0036. Tidak ada migrasi atau perubahan mesin jurnal.

## Kontrak pengguna

- Jurnal Umum hanya daftar jurnal canonical seluruh modul, dengan empat kolom Nomor, Referensi, Tanggal, Jumlah. Tidak ada Tambah, Ubah, Hapus atau Posting di halaman tersebut.
- Satu baris per jurnal canonical. Jurnal asal, pengganti dan pembalik merupakan fakta yang berbeda. Jumlah adalah total debit jurnal, bukan nilai faktur atau saldo neto; diambil dari baris jurnal canonical setelah pembatasan halaman.
- Jurnal Manual mempunyai daftar dan halaman sendiri untuk Tambah/Ubah/Hapus. Satu versi terbaru per akar; versi lama dan pembalik tetap di riwayat.
- Draf lama yang belum diposting tampil di Jurnal Manual. Tidak ada nomor/tanggal historis rekaan atau posting saat GET. Posting eksplisit tetap menggunakan transaksi dan validasi SQL yang sama.
- Jurnal otomatis ditelusuri ke sumber melalui relasi tersimpan yang dapat dibaca oleh role sah. Tidak menambah hak baca tabel internal. Jika sumber tidak dapat dipetakan secara sah, jangan menawarkan Ubah/Hapus manual.
- Tautan dan formulir manual lama tetap kompatibel. Pending transport lama mempertahankan actor, perusahaan, akar dan key; tidak ada pengiriman ulang otomatis.

## Pengujian

92 tes unit terarah dalam sembilan berkas lulus. Oracle akuntansi independen merekonsiliasi 673 jurnal pada dua tenant: set ID, tanggal, baris, total debit/kredit dan saldo per akun cocok. QA browser independen13kasus lulus pada Chromium1366/390/390tanpaJavaScript: Simpan/Ubah/Hapus manual, Batal, empat fakta canonical dengan saldo akhir nol, tautan lama dan pending recovery GET, draf lama salah tanggal/perusahaan serta posting tepat sekali, dan isolasi tenant. Review UX sumber lulus. Bukan CI penuh atau uji tulis hosted.

## Batas

Ubah/Hapus draf lama yang belum memiliki adapter tetap belum tersedia; halaman menjelaskan batas ini. Struktur tabel internal Kledo tidak diketahui. Kesamaan empat kolom tidak berarti kita mengetahui atau meniru skema internal Kledo.

## Rollback

Rollback kode ke baseline #48 pada skema0036; tidak ada perubahan skema/writer atau perubahan transaksi hosted. URL lama tetap berfungsi sebelum maupun sesudah rilis. Uji hosted sesudah login bergantung pada sesi yang sah dan dibedakan dari fixture.
