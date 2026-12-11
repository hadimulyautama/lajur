# Handoff Tim Dua — UI #98
Kandidat lokal **a62139faf591a3b6a93241258e1ba9b819739f21**, basis integrator **7f4e75239d14161f34670e819d56ca878eb80178**. Branch fitur/ui-timdua98-lengkap; worktree bersih. **Siap review kode; belum GO rilis atau bukti seluruh UI lulus.** Tidak push/deploy, tidak CI penuh.

## Perubahan yang direproduksi
| Temuan | Perilaku kandidat | Bukti |
|---|---|---|
| Harga Produk masih raw dan tidak dikelompokkan | Desktop dan kartu HP memakai Rp12.345,67; nol, belum diisi dan tidak digunakan tetap berbeda. Input formulir tidak berubah. Decimal tidak lewat float atau pembulatan konteks. | Beta baca-saja, perbandingan exact basis, renderer dan HTTP sintetis |
| Detail Produk manufaktur hanya memberi tautan generik | Nama, SKU dan satuan dasar tampil sebelum tautan ke master Manufaktur yang sama; HTML di-escape. | Beta baca-saja, HTTP sintetis |
| Hasil pencarian Manufaktur kosong mengarahkan pengguna membuat master baru | Bedakan pertama kali, filter tanpa hasil, dan halaman lanjutan tanpa baris; arahan sesuai keadaan. | Renderer basis vs kandidat |
| Navigasi tahap Penjualan bergantung pada flag Penawaran/Retur | Setiap tahap yang memang enabled tampil secara independen; tidak mengaktifkan modul/izin lain. | Kombinasi flag sintetis, perbandingan exact basis |
| Retur menempatkan navigasi sebelum H1 dan mengganti H1 saat bootstrap | H1 stabil di luar mount, sebelum nav, satu judul saat loading/sukses/error. Kompatibilitas shell lama tetap tersedia. | Beta baca-saja, 7 jalur shell GET sintetis dan 7 tes React/bootstrap |

Delapan file: lima file produk/presentasi dan tiga file tes. Tidak mengubah SQL, metode Average/FIFO, saldo, lot, jurnal, skema, role, atau perhitungan pajak. Seluruh ekspresi execute(...) pada empat file Python yang diubah identik dengan basis (bukti AST). Tidak ada perubahan berkas Pembelian/Biaya/Kas/Aset atau shell bersama.

Perbaikan Konversi terdahulu diwarisi dari basis integrator, termasuk penyempitan petunjuk pencarian menjadi **label**. Proposal pencarian nomor/asal yang belum mendapat gate reader tidak diterapkan kembali. Bukti 19 delta +55 regresi terkait serta gerbang native integrator tetap dirujuk sesuai cakupan yang identik; tidak dihitung sebagai tes baru irisan ini.

## Cakupan yang betul-betul diperiksa
Inventaris source milik Tim Dua memuat **119 deklarasi GET /108 pola path unik**, termasuk endpoint pilihan/status, alias, duplikasi legacy dan wildcard SPA; ini bukan jumlah layar yang selesai diuji. ROUTE-COVERAGE.csv memuat setiap deklarasi dan batas buktinya.

- Penjualan: menu utama, Penawaran, tambah/Batal, Pemesanan, Pengiriman dan Retur ditelusuri baca-saja di Beta. Fixture GET menguji tambah/detail/ubah/konfirmasi hapus Penawaran dan Pemesanan; tes terpilih mencakup tautan faktur, DP/penyelesaian, riwayat, rute yang benar, pemulihan formulir dan urutan route.
- Produk/Manufaktur: daftar, detail produk manufaktur dan tautan ke master diperiksa di Beta; fixture mencakup harga, identitas, empty/loading, field opsional vs nol, presisi dan stream.
- Persediaan: Gudang → Barang → Lihat Stok → Kartu Stok; Saldo Awal → Tambah → Batal diperiksa baca-saja. Pilihan produk terpelihara. Fixture mencakup kartu, arsip/audit, stream, kuantitas besar/enam desimal, transfer/koreksi dan pemulihan; belum setiap dokumen nyata/detail browser.
- Kontak: daftar → Tambah → Batal; filter pencarian sintetis tetap dipulihkan oleh JS. Ini PASS dan **tidak diubah**. Checkbox bulk/kartu dan loading diuji pada renderer sintetis. Detail/grup/impor/ekspor belum diklaim diuji di browser; ekspor data Beta tidak dijalankan.
- Retur: root dan enam jalur subhalaman diuji sebagai shell GET; pengujian ini tidak membuktikan seluruh transaksi/aksi Retur end-to-end.
- Konversi: memakai bukti kandidat yang telah diterima dan tetap identik. Tidak mengulangi kasus nol stok Beta yang Jimmy sudah buktikan.

Satu pemuatan Kartu Stok tertahan di scaffold; satu reload menghasilkan halaman lengkap. Dicatat, **akar penyebab belum diketahui**. Tidak ada error request yang teramati pada laporan capability. Tidak menambah retry otomatis atau mengubah query berdasarkan dugaan.

Tidak ada data/identitas/nominal perusahaan Beta yang disalin ke artefak. Tidak ada business POST di Beta. Beberapa tes konfirmasi memakai writer mock sintetis; tidak memakai database.

## Pengujian dan performa
- **21 tes Python unik** untuk delta dan web terkait lulus melalui rangkaian delta: hasil sukses yang tetap berlaku dipakai ulang; kasus fixture yang diperbaiki dan formatter final diuji ulang terpisah. Tidak diklaim sebagai satu run final 21.
- **53 tes Python terpilih tambahan lulus**, 0 gagal/error (OWNED-FLOW-TESTS.json).
- **7 tes React/bootstrap lulus**, 0 gagal (RETURN-HEADING-TESTS.json).
- TypeScript --noEmit dan build Vite lulus. Ada warning deprecation Sass Bootstrap yang sudah ada; bukan kegagalan build.
- Reproduksi basis/kandidat lulus; perubahan fungsi dibatasi ke presentasi dan ekspresi SQL tetap identik.
- Profil renderer100 produk, halaman100, data/konfigurasi/cache setara,50 pasangan pemanasan dan500 sampel bergantian:
| CPU render | p50 ms | p95 ms | p99 ms | maksimum ms |
|---|---:|---:|---:|---:|
| Basis |3,2446|7,6432|9,2127|20,6867|
| Kandidat |3,8080|8,2206|10,5387|34,0023|
Format baru menambah biaya render kecil. **Ini bukan latensi online/API maupun waktu klik→kerangka/data/Simpan. Target API p95≤200ms dan interaksi250ms belum dibuktikan pada profil terintegrasi.** Tidak ada perubahan query untuk mengejar angka.

DELTA-RESULT-LEDGER.json mencatat koreksi fixture sebelumnya secara terbuka. Tidak ada klaim gate finansial/native DB baru dari tes presentasi ini.

## Gate integrator / Tim Tiga
1. Tinjau/cherry-pick a62139f pada kandidat terbaru, cek konflik lokal dan commit aktif; jangan overwrite worktree integrator yang memiliki pekerjaan lain.
2. Shell breadcrumb/Kembali/native–React tetap milik Tim Tiga. Retur pada irisan ini hanya menstabilkan judul/urutan nav. Cocokkan agar tidak ada H1 ganda atau handler Back yang berbeda.
3. Server shell Retur dan bootstrap React harus digabung dan aset dibangun dalam satu kandidat. Jangan merilis hanya salah satunya.
4. Diperlukan **private preview kandidat yang dapat diakses CUA**, viewport nyata1366 dan390, keyboard/fokus, overflow, kartu, Back, filter/paginasi, serta jalur detail/riwayat yang belum dipastikan. Browser cloud tidak dapat mengakses server localhost terminal lintas tool; capability viewport/private forwarding tidak tersedia. Screenshot dipotong bukan pengujian HP dan tidak dipakai sebagai bukti.
5. Lanjutkan QA dengan fixture sintetis dan kontrak izin/tenant yang tersedia pada integrator. Tidak perlu CI penuh atau mengulang bukti identik. Rilis gabungan ditahan sampai gate lintas tim terpenuhi; smoke Beta sesudah rilis hanya melalui owner slot.

**Keterbatasan terpenting: seluruh matriks desktop/HP kandidat masih OPEN; source/renderer/mock HTTP tidak menggantikannya.** Beberapa jalur legacy/status/DP/impor/detail tercatat source/kontrak saja, bukan pernyataan seluruh layar berfungsi.

## Pengambilan dan rollback
Patch timdua-ui98.patch berasal dari git format-patch atas commit exact. Periksa SHA256SUMS sebelum diterapkan. Alternatif lokal: cherry-pick commit di worktree cloud yang sama. Tidak ada remote/push dibuat.

Rollback irisan: git revert a62139faf591a3b6a93241258e1ba9b819739f21 di kandidat yang memakai commit itu, atau revert SHA hasil cherry-pick, lalu build ulang aset. Jika bercampur perubahan owner pada shell, review hunk alih-alih menimpa file. Tidak memerlukan rollback data/migrasi.

## Kebersihan dan koordinasi
Tidak membuat database/tenant/lot/dokumen uji baru pada irisan ini. Fixture pengujian hanya objek in-memory dan telah berakhir. Tidak ada server/proses fixture tersisa. Symlink node_modules milik tugas dihapus setelah build; dependensi bersama tidak disentuh. Source tes dan hasil build/evidence sengaja dipertahankan sebagai artefak, bukan data transaksi sementara.

Kanal notify_parent tidak callable pada sesi ini (percobaan sebelumnya404); **jangan menganggap pesan terpisah sudah diterima Jimmy**. Handoff ini tersedia di output/lajur-ui-timdua98, patch lokal dan salinan laporan/paket tersimpan; ringkasan dikembalikan melalui chat delegasi.
