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

## Kontrak hasil review yang ditetapkan untuk kandidat

- DP merupakan bruto uang diterima. Atribusi item pesanan ditampilkan sebagai usulan yang dapat diubah; persetujuan satu Simpan membekukannya. Aplikasi finansial DP ke item tagihan terpisah dari penerimaan uang dan coverage pajaknya. Pembayaran lama tidak dibagikan ulang saat tagihan diedit.
- Komponen neto DP dan carry PPN dapat memakai akun Uang Muka yang sama, dengan subledger terpisah: DP333 → Bank333/UM300/PPN33; penyerahan1110 → Unbilled1110/Revenue1000/PPN77/UM33; tagihan reklas1110; aplikasiDP333 → UM333/AR333. Piutang777, PPN110, UM0 (fixture angka pembanding, bukan tarif perusahaan).
- Harga tagihan dari Pengiriman dapat disesuaikan inline sebagai kejadian harga yang eksplisit. Harga/qty sumber tidak ditulis ulang. Salah catat periode asal berbeda dari kesepakatan harga baru.
- Retur layak jual masuk sebagai sumber biaya baru pada tanggal retur aktual. FIFO mendapat umur penerimaan baru, AVERAGE menggabungkan pool kini; HPP memakai bucket item pengeluaran asal yang dibagi dari sisa dengan carry terakhir. Bukan harga pembelian terbaru atau pemulihan ordinal FIFO lama. Barang rusak ditahan sampai model nilai pemulihan/karantina tersedia.
- Retur berpajak memerlukan referensi nota retur eksternal, tanggal sesuai pengembalian barang dan pernyataan operator mengenai kesahannya. Lajur tidak memvalidasi/menerbitkan Coretax. Tarif nol berbeda dari tanpa pajak; versi/fasilitas tidak didukung tidak dianggap nol.
- Koreksi/Hapus penerimaan tanpa downstream tersedia dalam kandidat. Jika sudah ada riwayat retur/kredit/refund, tahan dengan alasan: koreksi bertanggal lintas dependensi belum didukung. Jangan menyarankan menghapus fakta retur/refund yang benar untuk membuka kunci. Contoh Dec receipt600→300, Jan return500, Feb refund100 membutuhkan delta Jan dan Feb; satu jurnal neto merusak cutoff.
- Tax point sebelum kendali tanpa dasar hak bayar/aset yang sah ditahan; beda tanggal tagihan Januari tidak memindahkan pajak Desember. Transisi tarif/perlakuan lintas DP/penyerahan ditahan sampai oracle lengkap, bukan memakai tarif terbaru ke seluruh kontrak.
- FB31 diadopsi secara metadata lazy: ID dan nomor FB asal tetap, tanpa nomor TB tersembunyi, event adopsi palsu atau backfill keuangan. Koreksi pertama langsung merupakan Ubah/Hapus yang sebenarnya. Receipt/atribusi lama tetap merujuk item asal dengan identitas stabil.
- Nomor baru terpisah per jenis dokumen memakai helper yang sama: TB tagihan, TPB penerimaan tagihan, DPB uang muka baru, ADP aplikasiDP, RPB retur dan RFP refund. Nomor lama DPJ/FB tidak diganti.

## Bukti implementasi lokal sementara — bukan GO rilis

Kontrak input47, adapter formulir dan renderer/client tagihan sudah ditulis. Tes input23, adapter14, renderer10 dan oracle independen17 lulus pada delta masing-masing. Ini bukan bukti writer/browser lengkap. SQL47–49 telah lolos probe kompilasi/rollback PostgreSQL18.7 pada sumber yang direkam di `../lajur-penjualan-utuh-runtime/FOUNDATION47-49-COMPILE-REPORT2.json` (114→134 tabel, RLS/FORCE, DML ditolak, kedua tenant, no-zero-journal). Delta setelah probe, termasuk namespace uang muka, tetap memerlukan pemeriksaan relevan.

Writer48/create dan49/penerimaan masih privat. Adapter fisik, DP/refund, koreksi/retur50, proof51, router dan browser/restore/race paket belum selesai. Belum push/deploy, tidak ada patch Railway baru, Beta tetap67. Perbaikan race replay: ambil nonce, periksa ulang receipt setelah menunggu, baru validasi konflik; ordinal internal immutable mengatur proof sebelum/sesudah kejadian dalam satu transaksi.

CI penuh tetap BELUM DIJALANKAN dan hanya atas perintah eksplisit per-run. Tidak mengubah workflow proyek lain, akses, data nyata, Postgres-NPz3 atau integrasi Flow.
