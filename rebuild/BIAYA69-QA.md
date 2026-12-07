# Biaya dan jadwal perusahaan — bukti kandidat

Status: **QA terarah dan review independen untuk cakupan ini PASS; gerbang GitHub exact dan promosi Beta masih menunggu**. Beta tetap aplikasi c7a2e97/schema0056. Tidak ada push, deployment atau transaksi Beta pada checkpoint ini.

## Perilaku yang berubah

Satu daftar Biaya memuat transaksi sekali dan hasil jadwal, diberi penanda dari relasi asal serta filter jenis di server. Tab Biaya Berulang mengelola jadwal dan riwayat pelaksanaannya. Simpan Biaya tetap sekali, dengan Bayar Nanti serta penerima, rekening, tag dan pajak per item. Detail mengelompokkan aksi dan memperlihatkan total/dibayar/sisa; koreksi serta pembatalan menjaga jurnal asal dan alokasi pembayaran.

Jadwal baru mendukung interval1–120bulan, tanggal akhir atau tanpa akhir, beberapa item **Bayar Nanti tanpa PPN**. Sistem perusahaan membentuk satu Biaya per kejadian melalui mesin Biaya dan jurnal yang ada. Penonaktifan pembuat tidak menghentikannya. Jeda menahan urutan; Hapus jadwal menghentikan kejadian berikut, tanpa menghapus hasil. Sesudah kejadian pertama berhasil, kalender mulai/interval tetap. Nama master pada template adalah nama saat ini, bukan bukti snapshot historis.

## Versi sumber dan batas

Manifest E `0675134657f164b299c45c0833b2d8c9fff8d4a0577b5668ac9ff75cea82262e` menutup P1 key HTTP lintas Biaya/jadwal. Token Save/Post lama tetap; semua retry melalui writer kanonis. Tidak membaca audit privat, menambah izin, atau menganggap receipt reader sebagai sukses posting. Aksi status memakai payload revisi dasar yang immutable. Helper menegakkan transaksi baru READ COMMITTED, dapat menulis, belum memiliki XID atau lock dokumen; mengunci parent/Save/Post secara terurut dengan konteks perusahaan asli.

Manifest F `073819ff2fa66560a92eac7442ec8ef20b53c1dc385f96f446e7243f4f635a00` hanya mengubah dua argumen scaffold listing/detail pada satu berkas. Semua fungsi keuangan, otorisasi, RPC dan SQL identik dengan E; frontend independen menerima delta dan dua pemeriksaan lokal tanpa DB lulus. Bukti finansial E dipertahankan berdasarkan kesetaraan itu.

## Bukti aktual sintetis

| Cakupan | Hasil dan bukti |
|---|---|
| Biaya dua item terutang, lunas, koreksi | PASS:111.000+111.000 dibayar dari dua bank, reclass akun dan A→121.000 menyisakan10.000 hanya padaA. Anchor/pembayaran/jurnal lama utuh. `resume-create-r2-a1366-65dcfba8a992` |
| Jadwal dan Sistem | PASS: create/edit/Jeda/Lanjut, tick232.000 tepat sekali, replay no-write, Hapus jadwal menjaga hasil dan ordinal. `schedule58c-a1366-62e1c2361154`, `ui-finish58c-a1366-b231097c241f` |
| CRUD hasil jadwal | PASS: Ubah mempertahankan asal, Duplikat tersimpan sebagai Sekali tanpa pembayaran/asal, Hapus hasil tidak menjalankan ulang kejadian. `result-crud-finish58c-a390-537e58f26c0d` beserta parent receipts |
| Pembuat nonaktif dan dua tick | PASS: akunB dinonaktifkan dengan kontrol fixture terbatas; satu dari dua tick Sistem berhasil, satu konflik; satu jurnal10,01. Akun dipulihkan persis. `inactive-creator58c-b390-30ee4806a875` |
| Periode tertutup dan backoff | PASS: kegagalan tidak membentuk Biaya/jurnal; exact failed-key replay dan fresh-key sebelum300detik tidak menulis; setelah300detik versi1/ordinal1 berhasil tanpa edit manusia. `backoff-hold58c-a390-38e8fbb480de`, `automatic-recovery58c-13c2a60b06b2` |
| Key lintas keluarga | PASS: dua arah409 tanpa perubahan; Simpan baru303, replay303 no-write, tamper409. Retry dokumen lama yang telah dikoreksi303 no-write dan tamper409. `nonce-http58e-a390-e29dd81f5c3a`, `legacy-http58e-a390-b7045092ef7d` |
| Dua HTTP bersamaan | PASS independenPG: dua TestClient/proxy/login asli, panggilan overlap320ms; ordinary303/jadwal409. Tepat satu jurnal106sen, tidak ada draf yatim/B berubah. `family-race58e-f7aa24866ea6`. Ini bukan pengukuran SQL lock-wait/load test. |
| Retry status setelah edit berikutnya | PASS independenPG: Jeda basis1/key lama tetap303 saat templatev3 bernominal1,08; ganti jenis aksi atau basis mendapat409. Tiga pasangan snapshot142tabel/4sequence/GL/jurnal identik. `status-basis58e-a390-2dc49da69e71` |
| Campuran tunai/utang/PPN | PASS dengan review domain independen: net100.000+PPN11.000 dibayar bank1131; item penerima lain50.000 terutang. Total161.000/dibayar111.000/sisa50.000. Bayar20.000 bank1132 lalu pembalikan; Hapus transaksi uji mengembalikan seluruhGL, jurnal asal tetap utuh. `mixed161-69-a390-56b8958a4751` |
| Tampilan dan interaksi | PASS390terang/gelap dan1366gelap, keyboard/fokus, checkbox20/label44, tidak ada overflow halaman; reviewer visualD menerima nomor/tanggal/nominal/status. `readonly-mobile-theme-636005d0109f`, `presentation58d-d46daea1857d` |
| Paging nyata/G final | PASS27pemeriksaan, `paging-final58g-c48896881d80`: SQL aktual10→LIMIT11/fetch11 dan offset10/fetch1;20→LIMIT21/fetch11,50→51,100→101. Desktop10+1; ponsel append10+1, urutan sama/tanpa duplikat. Filter5danRLSB terpisah; scaffold dan Back/breadcrumb1366/390 benar. Penutupan preview readonly `readonly-preview-closure58g-797124e4202a`30/30HTTP, preview200/422,180koneksi tutup; snapshot142tabel/4sequence/GL/jurnal identik. |

Semua receipt berada pada runtime privat `lajur-biaya69-runtime/qa69/`; nama di atas adalah bukti fixture, bukan transaksi Beta. Tidak mengulang POST yang hasilnya belum jelas. Kegagalan awal karena locator scaffold/proyeksi preview dan korelasi tipe harness tetap disimpan, tidak disebut lulus secara retroaktif.

PPN11% hanya fixture aritmetika, dengan akun1250 Aset/Debit/aktif/tanpa induk yang sebelumnya tidak ada, kontak pemasok baru dan versi pembelian bersumber master fixture. Label/pasal menyatakan bukan tarif/dasar hukum produksi; URL JDIH nyata hanya referensi dokumentasi. Akuntansi independen menerima mapping dan tidak adanya dampakGL selama setup. Master ini tidak dipromosikan ke Beta.

Sequence audit PostgreSQL dapat berlubang setelah abort karena nextval tidak transaksional; tidak pernah di-reset. Ini terpisah dari syarat saldo, jurnal, draf, receipt dan nomor dokumen yang atomik.

## Migrasi, rilis dan rollback

SQL0057 `99262d201def69e4ea532a8e239f344685720f5736520cc9ebe8b5dd31856916`; SQL0058 `f278695defeda4bc1709715d104321b901d3baad37381e7090dd340f0ca927fc`. Native compile/rollback/commit serta katalog58 dan Sistem diterima independen. Operator sintetis backup empat sequence, restore karantina, migrasi137→142tabel/53→55marker dan unfreeze lulus pada clone network-none tersendiri; data lama/empat sequence sama, tabel baru kosong. Golden metadata56 `33e9d853cbe3f388a7245cd3f5d9b9b9f214900e4847fbdc34b0ccb428b5f19b`; golden57 tetap kosong dan jalur tersebut ditahan.

Masih harus dilakukan di Beta: reader58 dengan semua runner0, drain pembaca lama, sourceDB runtime yang benar, cadangan/pemulihan dan migrasi bersegel pada deployment exact, lalu aktivasi flags baru dan pemulihan flags worker lama sesuai before. Rollback setelah0058 minimal reader58 dengan flags0; kembali ke reader56 tanpa pemulihan DB tidak sah. Jangan menyalakan antrean lama yang belum diverifikasi.

Full CI **NOT RUN**, hanya atas perintah eksplisit per-run. Seleksi terarah56berkas unit,47syntax; delta7berkas unit88tes lulus, cakupan lama yang tidak terdampak digunakan kembali. GitHub exact/check wajib serta hasil rollout belum dicatat. Tidak bypass required checks.

Belum dibuktikan: Safari/perangkat fisik, performa skala besar, worker sepanjang waktu, browser hosted setelah login atau posting hosted. Tidak ada refund bank nyata, PPN/bayar langsung pada jadwal, integrasi Flow atau migrasi histori. Referensi Kledo memakai peta kanonis dan dokumentasi resmi; debugger akun tidak tersedia pada percobaan, jadi bukan klaim inspeksi visual akun.

Manifest finalG `c667495d3827b873704a68b4fe768b811e95ee610ce080a50d80d8e3ec287a8d`. Delta dari F hanya cabang navigasi yang dibatasi `/biaya/berulang`; rootgroup tetap Biaya, daftar/detail/form/aksi berlabel tepat dan Kembali menuju daftar/detail yang benar.15tes header PASS; kode di luar cabang baru identik dengan baseline AST. Seluruh mesin keuangan/otorisasi/RPC/SQL tetap sama dengan E. Empat pratinjau yang semula diblokir guard QA disimpan sebagai batas harness; delta terakhir hanya mengizinkan endpoint pratinjau baca-saja, tetap memblokir Save dan tidak mengulang27kasus hijau atau transaksi finansial.
