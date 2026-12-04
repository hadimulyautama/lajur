# Jurnal Umum manual — kandidat skema0035

Status: implementasi lokal, **belum push/deploy**. Baseline Beta46 `716c178db4912950b449a2aaa7b40bd4b9fefdbe`, schema0034, deployment4067bb3b. Registry Kledo yang ada tetap kanonis; tidak dibuat peta kedua.

## Irisan yang diimplementasikan

- Menu Jurnal Umum tersendiri; Draf lama tetap bisa dibuka dari halaman daftar. Menu lain tidak ditata ulang.
- Tambah: Tanggal Transaksi (tanggal-bulan-tahun), Nomor (otomatis saat Simpan atau diisi sendiri), Referensi, 2–50baris Akun/Deskripsi/Debit/Kredit, tambah/hapus baris dan total/dampak inline. Satu Simpan, tanpa langkah draf wajib.
- Daftar Nomor/Referensi/Tanggal/Jumlah/Status membuka detail yang benar. Riwayat dihapus masih dapat dilihat berstatus Dihapus; belum ada filter/pencarian pada irisan ini.
- Ubah/hapus hanya untuk dokumen manual baru dari modul ini; jurnal otomatis Biaya/Penjualan/dokumen lain dan draf legacy tidak diadopsi berdasarkan narasi.
- Ubah membuat pembalik dan pengganti atomik; Hapus membalik efek saldo, mempertahankan transaksi awal serta metadata/audit semua versi. Jurnal dihapus tidak dapat diubah lagi.
- Kunci permintaan, revisi, nomor per perusahaan, otorisasi admin existing, periode sumber/pengganti dan isolasi tetap diperiksa di database. Replay yang sudah selesai tidak menulis ulang, termasuk setelah periode ditutup; pencabutan hak tetap menolak replay.

## Mesin bersama dan batas

Memakai `posting_draf`, `balik_jurnal_berjejak`, `konteks` dan jurnal/baris canonical yang ada. Tidak mengubah writer, kebijakan stok/HPP atau metadata jurnal penutup. Tabel append-only `jurnal_manual` menyimpan identitas versi/deskripsi per baris. Angka minor rupiah BIGINT, seimbang dan atomik; tidak ada saldo turunan baru.

Belum termasuk Tag/Tag Peritem, lampiran, impor, cetak, filter/pencarian, Transaksi Berulang, Biaya Dibayar di Muka atau adopsi jurnal lama. Belum dinyatakan setara penuh Kledo. Form akun memuat paling banyak2000 pilihan; lebih besar ditahan eksplisit. Riwayat detail memperlihatkan100 versi terbaru; seluruh versi tetap tersimpan.

## Bukti sintetis

Lokasi receipt lokal: `/private/tmp/lajur-jurnal-umum35-f8abc7ob`.

- DB-QA-RESULT:15kasus — entry3baris, replay, payload mismatch, koreksi/pembalik, stale revision, tenantB, invalid akun/nilai/tanggal, hapus dan efek saldo nol, konkurensi key, denyDML.
- DB-QA-EXTRA-RESULT:11kasus — periode, replay setelah tutup, koreksi tanggal tak lolos dari periode sumber terkunci, dua Ubah bersamaan satu pemenang, nomor ganda, denyidentity, nomor>6digit, pencabutan keanggotaan dan tenantB.
- BROWSER-QA-RESULT:16pemeriksaan Chromium1366/390 serta390NoJS, entry/Ubah/Hapus/Batal melalui login dan menu, rekonsiliasi jurnal/versi, dataBtetap. Manifest browser baseline `73686de1110978ceaf6d077c81ef18a6ea8125d623cddc0ef49b208fd1d23ac0`.
- BROWSER-FINAL-DELTA-RESULT:6pemeriksaan pada manifest final `d9ae89db2af9921b19c2c606e1b902b554d73a829f24dc943c835cfbb63c0692`: perbandingan akun/baris lama sebelum Ubah, invalidSimpan422 mempertahankan input, tidak ada write, desktop/HP/NoJS. Bukti baseline dan delta tidak disamakan dengan pengulangan seluruh alur pada manifest final.
- migration-rehearsal/FINAL-RESULT: installer exact `1c065b2da2bdc30a9c33af94ef0a996abbd999d5438b944ca0ac33904b617d15`; rollback85tabel/3sequence sama, install menjaga84tabel lama non-registry+3sequence, replayinstaller identik, entrysintetis sebelum backup dan restore86tabel/3sequence identik. Restore dikarantina; source tidak ditimpa.
- Migrasi35 SHA `710f251e1fccace5c86eb57ec94f16fb2d32ba7ec8f5b241e0a48daf668b386c`; katalog35 `37fc42a89fba613cb4bdc17642bbcebc623f4d1b7a3c82044e242306cfe8520f`; gate34 tetap cocok.
- 47tes terarah lokal pernah lulus; hasil exact setelah freeze dan CI terarah akan dicatat tersendiri. **CI penuh NOT RUN**.

Kegagalan awal tidak dihapus: privilege harness membaca periode; dua masalah variabel SQL sebelum posting; baseline harness menghitung seluruh perusahaan setelah Simpan pertama. Receipt dibaca dan posting yang sudah sukses tidak diulang. Selector browser pertama mengenai scaffold tersembunyi sebelum ada Simpan; diperbaiki ke formulir aktif.

## Gerbang rilis yang belum selesai

Review independen akuntansi accounting_manual35 dan QA qa_manual35 selesai PASS terlingkup (baca kode/receipt dan probe murni; bukan eksekusi browser/DB ulang). Operator backup/migrasi hosted35 dan gerbang rollout belum dijalankan. Belum ada mutasi, migrasi atau deploy Beta pada tugas ini. Target satu accounting Beta existing, tidak ada produksi atau integrasi Flow.

Reader35 disiapkan dengan `LAJUR_JURNAL_MANUAL_ENABLED=0`, verifikasi runtime dan drain reader lama; backup/restore internal yang baru lalu installer35, aktivasi flag1 dan smoke exact. Jangan gunakan nonce/namespace/operator34 milik rilis46. Perubahan metadata hanya tambahan; source canonical dan writer lama tetap byte-identik. Setelah posting manual35, jangan downgrade/menghapus skema35 atau audit. Rollback kode ke reader34 harus menonaktifkan antarmuka modul baru dan mempertahankan seluruh data; dukungan operasional dokumen manual baru kembali setelah reader35 dipulihkan.

Safari/WebKit, HP fisik dan mutasi hosted setelah login belum diuji. Restore lokal hanya satu cluster sintetis; bukan bukti backup hosted atau PITR.

## Delta review yang ditutup sebelum freeze

Reviewer QA menemukan render Hapus invalid, pemulihan hasil Simpan tak pasti, serta batas nominal penanda Seimbang. Ketiganya diperbaiki.15unit modul lulus; RECOVERY-BROWSER-RESULT membuktikan6cek desktop/HP pada manifest fc9b2e104546bdc8eb541b5c9cb713e1a7645d30b12c86721f9453c00833d7f0: kegagalan sebelum commit dipulihkan dengan key/payload sama dan Simpan eksplisit tepat sekali; respons hilang sesudah commit dibuka via receipt tanpa store lagi; invalidHapus422/tanpa write; nominal di atas batas tidak ditandai Seimbang. Fault injection hanya runner fixture, tidak masuk kode produk.

CROSS-MONTH-RESULT: Januari beban10000sen → Ubah tanggal/akun ke Februari15000sen → Januari neto kembali baseline dan Februari+15000 → Hapus mengembalikan neto kedua bulan. Menggunakan app.laba_rugi.read; verified_profit tetapNone, bukan klaim laba setelah tutup buku. Reviewer akuntansi menutup gap ini melalui pembacaan script dan receipt.

Review independen menutup temuan yang ada; WebKit, HP fisik, respons company-switch tertunda spesifik modul, serta mutasi hosted belum diuji. Tidak ada pengulangan posting yang hasilnya belum pasti. Manifest final dan SHA commit dibekukan dalam receipt release.
