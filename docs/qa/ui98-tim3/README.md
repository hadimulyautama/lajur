# UI98 Tim Tiga — checkpoint integrasi, bukan acceptance seluruh UI

Basis kandidat `7f4e75239d14161f34670e819d56ca878eb80178`, yang sudah memuat kandidat Pembelian `a5b1c63` melalui commit integrasi `ed26efd`. Readback live pada awal audit masih #97 `4544362`. Semua perubahan berikut berada pada branch/worktree privat Tim Tiga; tidak mengubah checkout integrasi, Beta atau data bisnis.

## Delta terverifikasi

1. Navigasi empat tahap detail Pembelian Aset sebelumnya dibuat di loader agregasi. Kini satu nav dirender pada fixed shell setelah pemeriksaan tenant/dokumen existing. Hasil loader tidak menggandakannya. Kegagalan loader mempertahankan nav; redirect Penawaran→Pemesanan dan validasi tetap berlaku.
2. Header jurnal Pembelian Aset lama kini mempunyai parent dokumen tepat pada route UUID yang sah; path tidak sah tidak diberi parent rekaan.
3. Form Hapus Pembayaran mengeluarkan `data-navigation-parent` dari resolver invoice existing yang juga dipakai Batal. Header bersama memperbarui fallback setelah data tiba, tanpa read tambahan. Hint hanya diterima pada route Hapus Pembayaran dan tiga keluarga URL invoice bertipe yang sah.
4. Link eksplisit mempertahankan query yang dimintanya. Return/cancel ke parent kanonis tidak lagi menyimpan reverse origin menuju formulir baru, dan menghapus hanya siklus balik tepat yang ditemukan. Header Back/breadcrumb tetap dapat memulihkan konteks yang masih sah.
5. Konteks Kartu Stok `barang/qg/qb`, sumber pembalik Aset `asal`, serta `nol` pada Neraca Saldo existing dipertahankan dengan kontrak route/nilai terbatas. Origin/company, secret-field filtering dan uncertain-save guard dipertahankan. Tidak membuka allowlist query bebas.
6. Review menemukan masa berlaku konteks berbeda antara applyBack dan klik/restore. Kini satu validasi TTL digunakan pada load/save/Back/click/arrival/restore, termasuk halaman yang terbuka melewati30menit. Tidak menghidupkan kembali filter atau sumber pembalik yang kedaluwarsa.

Tidak ada perubahan API, SQL, schema, perhitungan, pencatatan jurnal, hak akses, akun atau transaksi. Tidak ada fitur Tutup Buku/Neraca/Arus Kas baru. Style/tab yang mempunyai fungsi tahap berbeda tidak didesain ulang.

## Bukti dan batas

- 24 kasus DOM menjalankan SCRIPT header asli pada jsdom sintetis: cancel-cycle, explicit-link/query, sumber pembalik, hint invoice, tenant/origin, pending guard dan empat kasus expiry.
- 12 kasus Python delta: parent jurnal, metadata invoice dan scaffold, empat tahap nav, redirect, dokumen tidak ditemukan, kegagalan loader. Dua kasus mengonsumsi chunk `_stream_page` asli untuk membuktikan nav sudah dikirim sebelum agregasi.
- 25 regresi header/context/Aset existing lulus. Bukti dipakai ulang hanya untuk kontrak yang tetap sama; tidak CI penuh. TypeScript frontend utuh lulus; production frontend tidak berubah sehingga build identik tidak diulang.
- Review independen source menutup temuan expiry dan tidak menemukan blocker tambahan untuk handoff. Reviewer tidak menjalankan browser atau tes ulang.

Audit live baca-saja baru pada lebar1363 memeriksa Kas & Bank→rekonsiliasi (Bukti bank/Mutasi buku/refresh), Biaya→form kosong→Batal, Biaya Berulang→form kosong, serta tiga tahap daftar Pembelian Aset. Navigasi sampel ini tetap konsisten. Aset/Pembelian Aset tidak menyediakan tautan detail yang bisa dipakai pada sesi tersebut; detail tidak diklaim lulus browser. Role label tidak terlihat. Tidak ada Simpan/Koreksi/Hapus/cocok/batal-cocok atau ekspor data nyata.

Browser kandidat setelah delta, HP nyata, detail/action states, keyboard/scroll lengkap, dan p50/p95/p99/maksimum belum diterima Tim Tiga. Cua tidak menjangkau loopback, tetapi **bukan berarti seluruh lingkungan terblokir**: Tim Satu sudah membuktikan runner WebKit26.5/SDK1.62.0 lokal pada1366/390 dan PG18.7 sintetis. Receipt Tim Satu sebelum delta shared dicantumkan terpisah; integrator perlu menjalankan delta ini pada kandidat gabungan melalui harness resminya. Tidak memakai/mengubah sesi browser atau fixture aktif tim lain.

## Satu matriks layar

`SCREEN-COVERAGE.csv` berisi249 **templat route layar/varian tab**, bukan249 layar browser teruji:188 page template,27 HTML recovery,25 leaf SPA,1 cetak,8 varian tab. Owner awal: Tim Dua93, Tim Satu34, Tim Tiga122. Data, alias, host SPA, file ekspor dan service/API dipisahkan dalam appendix; tidak dihitung sebagai layar. Route decorator katalog97 diverifikasi tetap sama pada basis98. Parameter/action/role/dialog yang belum dicoba tetap ditandai, bukan dianggap seluruh kombinasi sah.

Matriks memuat judul source, parent, guard parameter, konteks query, pemilik, bukti live lama/baru, serta ID/receipt matriks integrator. Receipt desktop/HP integrator adalah sebelum final shared integration, bukan acceptance pasca-patch. Source-only dan runtime dibedakan. Generator dan katalog sumber disertakan dalam arsip handoff agar dapat direkonsiliasi tanpa path Mac.

## Koordinasi, gerbang dan rollback

Tim Tiga pemilik header/tab/Back bersama; Tim Dua isi Penjualan/Persediaan/Produk/Konversi/Kontak; Tim Satu integrator dan sisa modul. Kanal notify_parent gagal404 sebelum invocation; tidak mengklaim pesan tersampaikan. Dokumen `output/lajur-release98/COORDINATION-UI98.md` kemudian mengonfirmasi Tim Satu tidak mengubah header/web._page. Kontrak Tim Tiga disimpan pada arsip handoff; jangan membuat patch helper saingan.

Gap default list50 versus arah default20 dicatat untuk keputusan/integrasi shared dengan Tim Satu; tidak ditutupi override per halaman dan belum diubah dalam patch ini. Dataclass Buku Besar merupakan bagian modul Tim Satu.

Integrator perlu menggabungkan delta source ini dengan perubahan UI Tim Satu/Dua, menuntaskan matriks browser/action states dan review shared, kemudian satu go/no-go. Belum push/deploy. Rollback cukup revert commit UI ini melalui integrator; tidak ada rollback data/schema.

Fixture DOM/storage dibersihkan afterEach; adapter Python tidak membuat DB/record/worker/server. Tab audit milik Tim Tiga ditutup. Source fixture dan bukti tetap disimpan untuk integrasi. Pengujian berikut cukup delta dan gerbang yang masih terbuka.
