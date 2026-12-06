# Paket Penjualan utuh — pekerjaan aktif, belum tayang

## Arahan pengguna 6 Desember 2026

Agenda Penjualan disatukan menjadi satu pekerjaan besar dan baru dideploy setelah seluruh alur yang disepakati selesai dan lulus pemeriksaan. Integrasi PadiFlow ditunda. Perbaikan posisi tombol Kembali pada desktop (`472c148`) ikut kandidat; ini hanya satu aturan CSS dan tidak memerlukan rangkaian uji luas tersendiri. Tidak ada rilis komponen setengah jadi ke Beta.

Satu pemilik implementasi/integrasi/rilis: root. Reviewer akuntansi, PostgreSQL, arsitektur, pajak, UX dan QA terpisah; implementasi tetap pada satu kandidat terisolasi. UI visual, frontend/backend dan finance/HPP dilibatkan sesuai bagian, bergiliran sesuai kapasitas. QA bukan pelaksana deploy.

## Baseline nyata

Beta #67 aktif: aplikasi `7bc960dfa7dbf0edd84ca0bf9269e020cd381daf`, skema0046, web `aae727e1-91f6-451e-bdab-1787bd364c6b`, DB bridge `673ddf7eae0b5573a58114a26ee5aea23a1a2415`/`d16c1149-eca9-414f-8532-3865573329cd`. Bukti privat: `../lajur-pengiriman67-runtime/promotion67/RELEASE67-RESULT.json`. Pengiriman67 selesai dengan46checkpointPG,56browser, backup/restore Beta110tabel→migrasi114tabel, strictobserver dan4heartbeat Sistem; hosted navigasi/form/Batal baca-saja lulus. Hosted entry/Ubah/Hapus tidak dilakukan.

Peta kanonis tetap [REGISTRI-FITUR.md](REGISTRI-FITUR.md) dan [PERSEDIAAN-HPP.md](PERSEDIAAN-HPP.md), bukan pemetaan Kledo kedua. Catatan awal PENGIRIMAN46-QA masih memuat histori kandidat; status tayang ditentukan receipt rilis dan pembaruan penutupan.

## Cakupan satu paket

- Tagihan Barang mandiri serta tagihan dari versi/item Pengiriman yang tepat; penagihan parsial dan kuota sumber, tanpa stok/HPP/pendapatan kedua pada jalur bersumber.
- Perhitungan DP ke tagihan, penerimaan sebagian/lunas dan riwayat terpisah; tanpa kas masuk kedua saat alokasi.
- Ubah/Hapus berjejak sesuai dependensi/periode, Duplikat tanpa identitas/pembayaran/jurnal lama, retur nyata serta penyelesaian kredit/refund yang sah.
- PPN barang menurut versi katalog dan kejadian DP/penyerahan/tagihan/retur; bukan penerbitan e-Faktur atau integrasi Coretax. Tarif/klasifikasi perusahaan tidak ditetapkan dari nama barang.
- Reader laporan/cutoff dan rekonsiliasi seluruh akun historis ke jurnal kanonis; UI daftar/detail/form/aksi konsisten dan satu Simpan.

## Batas teknis yang terkonfirmasi

Writer Faktur Barang31 sudah memposting stok/HPP/pendapatan, sehingga tidak dipanggil untuk menagih Pengiriman46. Tagihan bersumber memakai reklasifikasi AR; bila akun sama, jangan membuat jurnal nol. DP45 belum memiliki ledger alokasi/refund dan masih menolak pajak; guard dua arah dan peristiwa pajak diperlukan. Pengiriman46 juga perlu guard downstream tagihan/retur serta dukungan pajak yang lengkap. Penerimaan Jasa terikat FK Jasa dan tidak dipakai dengan identitas Barang.

Inti posting/reversal/nomor37 dan cost29 dipakai ulang. Pembalik salah catat mempertahankan aturan tanggal asal; retur nyata bukan kelonggaran helper lama. Lock bersama: maintenance/context → barrier pesanan44 bila ada → nonce terurut → akar/dokumen/master/stok. Cap sumber, DP, pelunasan, retur dan refund dihitung ulang di bawah lock; source versi/item ber-FK tenant, bukan UUID bebas.

## Urutan internal, bukan rilis terpisah

1. Kunci kontrak akuntansi/pajak dan oracle lifecycle.
2. Model versioned tagihan dan source allocation serta guard legacy.
3. Settlement/DP/refund dan koreksi/Hapus; retur asli dengan biaya asal.
4. PPN per kejadian, reader as-of dan UI utuh.
5. QA sintetis end-to-end, migrasi/restore/rollback kompatibel, lalu satu promosi Beta resmi dan verifikasi exact.

PPN DP/clearing dan atribusi per item sedang ditutup oleh spesialis. Usulan alokasi yang terlihat di pratinjau harus dapat ditinjau operator; jangan menjadikan asumsi fixture sebagai kebijakan perusahaan. Biaya retur parsial memakai sumber HPP terposting dengan presisi/carry yang direview finance/HPP, bukan harga beli terbaru.

CI penuh tetap BELUM DIJALANKAN dan hanya atas perintah eksplisit per-run. Tidak mengubah workflow proyek lain, akses, data nyata, Postgres-NPz3 atau integrasi Flow.
