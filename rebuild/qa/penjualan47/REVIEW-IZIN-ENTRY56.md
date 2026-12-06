# Review statis izin entry point56 — 6 Desember 2026

Status: desain izin minimum diterima secara statis; penerapan tetap HOLD. Reviewer PostgreSQL independen tidak mengedit atau menjalankan database. Pemilik integrasi memverifikasi diff secara lokal tanpa koneksi database.

## Hasil dan rujukan

- Dua scope EXECUTE tepat: permintaan_penjualan56(text,jsonb) untuk A/B; kontrak_penjualan56() untuk identity+A/B. Tidak ada GRANT OPTION, DML, role membership, internal-function EXECUTE, PUBLIC atau automation.
- Sesuai pemisahan pola entry bisnis vs registry pada migrasi43–46: konteks43/44 memeriksa manusia/admin aktif dari session_user, entry bisnis A/B, registry tanpa data keuangan identity+A/B. Pola lama bukan pengesahan otomatis atas akses baru.
- SQL56 dan API tidak berubah; SHA256 SQL 2c9fcf03e6772fd5eacbc789a7a12889af7931f3e245d84ad0b3435f10edc179; API 78993fa4a9eb35497a0639c1289aa72287dbe6c94643c43c147357bd623a3881.
- Metadata zeroarg hanya map10hash; identity tidak dapat memakai business dispatcher. API menolak tenant/actor/role/SQL pada outerpayload. Ini tidak menggantikan pengujian hak di runtime setelah akses uji disahkan.
- Sepuluh source pin migrasi cocok; EXPECTED/SYSTEM_AFTER/PRIOR_AFTER tetap0 sehingga readiness tertutup. Pin final harus dibuktikan dengan ACL final sesudah izin resmi, mencakup owner, SECDEF, search_path, badan fungsi dan RLS.

## Temuan dokumen yang ditutup

Prasyarat lama dapat terbaca melingkar: positive QA memerlukan akses fixture, tetapi diletakkan sebagai prasyarat semua izin. Komentar diff diperjelas menjadi pengesahan fixture terpisah → QA positif → pin dan pemulihan final → otorisasi/penerapan Beta terpisah. Baris dua GRANT yang dirancang tidak berubah.

Rollback pencabutan dua izin benar untuk kembali privat, tetapi startup/pembaca binary ini membutuhkan keduanya. Komentar kini tegas: pin berubah, readiness/health dapat gagal, sehingga ini fail-closed/maintenance. Reader yang tersedia memerlukan binary+ACL+pin rollback terpisah yang diuji. Jurnal valid tidak dihapus dan writer lama tidak dinyalakan.

Facade tetap memberi akses bisnis tidak langsung BARU. REVOKE pada API internal bukan alasan menilai perubahan ini bebas dampak atau cara melewati penolakan.

## Batas dan tindak lanjut

Tidak ada kartu persetujuan baru, perubahan izin, fixture baru, query DB, push, deploy, CI penuh, atau perubahan Beta pada review ini. Pemeriksaan UI/reader yang independen menggunakan transport/render sintetis, bukan bukti positive entry56, browser autentikasi atau saldo database.

Ringkasan yang bisa dibaca di ponsel: RINGKASAN-IZIN-ENTRY56.md. Rancangan belum diterapkan: ENTRY56-PERMISSIONS-UNAPPLIED.diff.

## QA pembaca/form independen yang dapat dipisahkan

QA menjalankan6 tes baru pada builder/form asli dengan DTO Pengiriman sintetis dan transport mock; PASS. Berkas: test_shipments_form56_qa.py, SHA256 036294580f78aba87fee2341f72d23229569fdbe42a9579a236e9c6de2e4ede8.

Cakupan: ID versi Pengiriman exact; sisa jumlah enam desimal; master/satuan beku; versi pajak dari penyerahan actual menggantikan estimasi pesanan; tanpa snapshot pajak tidak mewarisi estimasi; identitas form/item/nonce baru, tanpa pembayaran/nomor/fingerprint lama; sumber tidak dimutasi; jatuh tempo kedaluwarsa dikosongkan dan tanggal penyerahan tidak dimundurkan; duplikat UUID ditolak sebelum transport.

Tes detail/historis/kredit/Batal yang sudah ada dirujuk, tidak diulang untuk menambah angka. Ini bukan click-through browser autentikasi atau bukti query/kuota/VAT/saldo native. Positive app56 dan restore final tetap memerlukan akses uji yang sah.

Source aplikasi dan migrasi diverifikasi identik dengan manifest probe16. Tidak ada source bisnis yang diubah dalam fase review ini. Dua scope izin tidak berubah; komentar fase dan rollback saja diperjelas. Diff review terakhir SHA256 ee79381767056b49499f50a0279afa59c88e20d5d4574697c6d332aff3f21a69.
