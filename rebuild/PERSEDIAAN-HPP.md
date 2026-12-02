# Fondasi persediaan per gudang dan HPP

## Irisan G — Master Manufaktur Standar (PR32/schema0028)

**Aktif dan terverifikasi:** aplikasi `df8a68aba5eff07cd0fd40355000042fbf1fb761`, Railway `226ac8eb-4dd3-4159-987b-6eddce7851b1` SUCCESS,84berkas aplikasi/hash `098b693b0d075014b39bcf806ef1f7f1b245aedbf33990faa3534e48931797c5`, flag Manufaktur1 dan19flag lama tetap1. Schema0028/25modul/73tabel/3sequence. Ini master standar yang berdiri sendiri; belum menjalankan Konversi Produk, konsumsi stok, output produksi, HPP aktual atau integrasi PadiFlow.

Urutan yang dikoreksi mengikuti permintaan pengguna: **Produk Manufaktur/formula → Konversi Produk STANDARD beserta prasyarat biaya → pengeluaran/HPP/penjualan barang**. Parser penjualan lokal `fffde83` dan prototipe biaya/batch `5b40e8f` tetap disimpan, bukan fitur live. SQL0028 prototipe tersebut tidak boleh diterapkan: nomor0028 sudah dipakai master manufaktur ini. PadiFlow tidak boleh menahan alur manufaktur standar.

### Kontrak master yang sudah tersedia

- Satu katalog Produk/Satuan, bukan SKU duplikat. Tambah produk manufaktur menyimpan SKU dan formula dalam satu transaksi serta satu Simpan; tanpa draf atau tinjau wajib. Produk biasa yang sudah ada belum diadopsi menjadi manufaktur, sesuai batas yang disebut dokumentasi Kledo; uji tulis Kledo tidak dilakukan.
- Jenis tetap Barang, termasuk setelah arsip. Produk internal boleh tidak dijual maupun dibeli. Master tidak memerlukan saldo, gudang, periode, jurnal atau profil persediaan agar dapat disimpan; profil serta akun persediaan baru wajib ketika konversi aktual dibuka.
- Acuan hasil utama harus positif. Tiap bahan dan hasil mempunyai SKU/satuan sendiri; maksimal20baris per bagian, kuantitas tepat enam desimal. Bahan0 sah. Hasil samping kosong berarti belum ditetapkan, berbeda dari0 eksplisit. Produk, merek, bahan, kemasan dan hasil samping semuanya data pengguna; tidak ada tahap gabah/PK/beras yang ditanam dalam kode.
- Formula berjenjang, self-SKU dan circular sah. Snapshot hanya satu tingkat dan menautkan versi formula komponen saat disimpan; tidak mengekspansi atau memproduksi anak otomatis. Gabah→PK→Premium→kemasan hanyalah contoh pengguna. Historis membaca snapshot immutable, bukan katalog terbaru.
- Akun dan nilai biaya produksi adalah **rencana untuk acuan formula**, terpisah dari harga acuan jual/beli. Belum menghitung biaya bahan atau HPP; tidak membuat kas, utang atau jurnal. Akun biaya tetap harus beban/debit/leaf yang sah, termasuk saat master diarsipkan.
- Ubah menghasilkan revisi Produk dan versi Formula baru; Arsip/aktifkan melalui status dan satu Simpan. Audit lama tetap. Batal/GET tidak menyimpan. Request mengikat aktor, perusahaan, revisi dan seluruh payload; known replay mengembalikan bukti tanpa menulis ulang.
- Kerangka form/daftar langsung tampil sebelum lookup. Lookup barang/satuan diambil batch, respons perusahaan diperiksa ulang dan respons usang diabaikan. Hasil belum pasti mengunci payload serta menampilkan Nama/SKU/acuan/counts; retry tetap request yang sama. Saat flag0, bukti receipt tetap tersedia tetapi halaman/tautan versi normal masih digate.

Reuse: validator katalog, satuan/rasio, editor produk, CSRF/authority, stream shell, konteks respons dan public writer Produk dipakai kembali. Modul manufaktur menambah formula/version/proof. Tidak memanggil inti posting karena master bukan peristiwa pembukuan. Dua tabel baru FORCE RLS, audit immutable, DML langsung dicabut. Policy SELECT audit Produk lama hanya bagi owner nonlogin dalam aktor/perusahaan `konteks()`; tenant dan identity tetap tidak diberi SELECT.

### Matriks penerimaan dan batas bukti

| Alur | Fixture independen | Beta online resmi |
|---|---|---|
| Tambah SKU+formula satu Simpan |PASS atomik, late rollback, internal,self,nested,circular,kemasan/hasil samping/biaya|PASS satu master QA baru, internal dan self0,25kg untuk hasil1kg|
| Ubah/Arsip/aktifkan/versi |PASS snapshot,stale,archive/reactivate,child-version tetap|PASS notev2 dan Arsipv3 pada master QA sendiri; tidak mengklaim aktifkan ulang hosted|
| Batal dan pemulihan |PASS invalidinput tetap,readonly503,uncertain/status/retry,klik ganda satu versi|PASS Batal note390, tidak mengubah notev2; error/retry hosted belum diuji|
| Isolasi/hak/replay/konkurensi |PASS128cekPG termasuk8overlap nyata dan58edge/proof;40kelompokbrowser terlingkup|Admin ContohA/Data contoh saja; tenantB/peran lain hosted belum diuji|
| Nol stok/jurnal |PASS hash tabel finansial/stok/periode/counter; hanya master/audit yang berubah|Tidak diukur melalui DB/jaringan hosted setelah entry; jangan samakan bukti fixture dengan Beta|
| Desktop/ponsel |Chromium1366/390; UI/UX melihat gambar sendiri|PASS desktop dan viewport390, menu/Escape/fokus/navclose/bodywidth; bukan HP fisik/Safari|
| Pemulihan/migrasi |Fresh/repeat/ghost/tamper dan restore73tabel/3sequence PASS|Backup27/restoreinternal71tabel/3sequence PASS;0028 sekali; kontrol71data lama/ACL/3sequence/GL/AP/AR/stok9cutoff tetap|

89unit/14berkas dari log [targeted exact46290429839](https://github.com/hadimulyautama/lajur/actions/runs/46290429839) SUCCESS. CI penuh **NOT RUN**. Browser40 adalah kelompok kasus terlingkup, bukan40suite; raw harness gagal dan tujuh kasus recovery yang direkonstruksi dari exit0/receipt dijelaskan dalam bukti. BFCache berupa simulasi komponen; packetloss nyata, literal noscript pada preferensi browser penuh, HP fisik/Safari/seluruh peran belum diverifikasi.

QA hosted resmi11kasus: SKU `QA-MFG32-HOSTED`, ID `8add4f05-76e8-4723-ab32-bdabfc2fe547`, createv1→ubah notev2→Arsipv3, tiga hasil UI diketahui tanpa Save retry. Master akhir Diarsipkan; tab QA ditutup dan viewport dikembalikan. Tidak menyentuh master/dokumen lain, Kledo atau Flow. Tidak mengklaim jumlah POST/status303 atau saldoGL dari CUA.

### Penugasan aktual

| Peran | Identitas dan bukti |
|---|---|
| UI visual |ui_purchase_payment27 — gambar normal1366/390 serta recovery1366final; ACCEPTterlingkup|
| UX alur |ux_purchase_payment27 — case/DOM/gambar dan closure recovery; FINAL ACCEPTterlingkup|
| Frontend developer |frontend_manufaktur28 — proposal privat yang diintegrasikan root, review basis/satuan; bukan QA|
| Backend developer |backend_sales28 — SOURCE ACCEPT dan delta final df8; bukan pelaksana browser|
| Akuntansi |accounting_sales28 — SOURCE ACCEPT master0posting, rencana bukanHPP|
| PostgreSQL reviewer |postgres_purchase_payment27 — SQL/policy owner dan manifest; SOURCE ACCEPT|
| QA PostgreSQL/restore |qa_pg_purchase27 —128pemeriksaan; tidak deploy|
| QA browser/hosted |qa_hosted_pr30_resume —40kelompokfixture+11kasusUIBeta; tidak deploy|
| AppSec |appsec_manufaktur28 — SOURCE ACCEPT97; delta respons df8 dibaca backend/root tanpa mengubah kontrak keamanan|
| SRE |sre_purchase_payment27 — draftoperator/review/closure; allowlist constrainttrigger dikoreksi setelah diagnosis, operasi tetap root|
| Finance/HPP dan arsitektur |finance_hpp_sales28/architecture_cost_basis28 — kontrak dan review irisan Konversi berikut; tidak memilih kebijakan tenant|
| Koordinasi dan implementasi/rilis |root — satu integrator/penulis/pelaksana deploy|
| Technology stack/pajak |Tidak ditugaskan ulang pada irisan master; stack dan perhitungan pajak tidak berubah|

### Rilis dan pemulihan

Reader28/flag0 `ac7e6494-8ccc-4ad2-97a5-be4dbb97c158` dipasang melalui patch resmi; reader27 berhenti. Backup27 internal1543047byte SHA`bc0d5e4d7b8381be94a19e964cfcf81c0f0ca0029604f90ebcf33cb79dcd8ab2` dan restore terisolasi lulus.0028 committed sekali. Pemeriksa metadata awal berhenti karena tidak memasukkan entri `pg_constraint` bertipe `t` milik constraint trigger Produk; database segera unfrozen, fitur tetap0. Diagnosis Beta dan fixture membuktikan CHECK+constrainttrigger memang tepat; digest27/28 cocok. Pemeriksa dikoreksi secara terbatas dan direview SRE, lalu seluruh cek dijalankan di bawah freeze baru milik operasi tanpa mengulang migrasi. Persiapan direktori verifikasi sempat gagal sebelum koneksi DB; readback membuktikan override[]/receipt tidak ada sebelum direktori0700 disiapkan. Seluruh percobaan lama dipertahankan. Recheck seluruh data/ACL/peran/sequence/laporan lulus dan owned-unfreeze selesai.

Aktivasi resmi flag1 menghasilkan deployment final226ac8eb SUCCESS, runtime84hash/20flag/health200 dan52GETHTTPS tanpa cookie PASS; tidak ada patch tertunda. Backup/dump tetap internal, restore dikarantina. Recovery minimum reader28/Manufaktur0 atau fix-forward; jangan memulihkan backup27 di atas aktivitas baru. Flag0 menutup halaman manufaktur, bukan hanya tombol tulis. P3 nonblocking: form panjang/anchor, fokus angka yang salah, tautan versi dari receipt saat flag0.

### Konversi STANDARD berikutnya — belum diimplementasikan

Kerjakan sebagai satu irisan operasional bersama prasyarat biayanya, bukan rilis pengaturan saja lagi. Pilihan FIFO/Average dan cakupan valuasi berasal dari Pengaturan pengguna, berversi dan terikat pada preview/posting; tidak menjadikan current-pool transfer25 sebagai default HPP. FIFO memerlukan layer/basis awal biaya yang direkonsiliasi. Jangan mengarang lot lama dari Q/V atau transfer gabungan; satu sumber per gudang belum berarti satu sumber per perusahaan. Partial allocation juga memerlukan aturan sen/residu yang eksplisit.

Input/output wajib profil serta akun persediaan sah. Snapshot formula menjadi isian awal; kuantitas dan biaya aktual dikonfirmasi operator. Baca kebutuhan bruto dari stok sebelum membuat output; self/circular tidak boleh memakai hasil operasi itu sendiri untuk menutup kekurangan input. Nilai hasil utama/samping dialokasikan eksplisit; kosong bukan0. Konservasi nilai universal, neraca massa tidak universal: meter kayu+liter cat→unit meja sah. Bahan pelanggan jasa giling tetap bukan aset perusahaan.

Baseline resmi Kledo mencatat kredit biaya produksi saat konversi lalu realisasi melalui Menu Biaya pada akun yang sama; tidak membuat kas/utang atau Biaya otomatis. Nilai rencana master tidak diasumsikan aktual. Reuse inti posting/pembalik dan ordinal fisik/audit; pembelian/transfer/koreksinya harus menjaga kesesuaian sumber biaya. [Alur konversi](https://kledo.com/detail-faq/bagaimana-cara-melakukan-konversi-produk/) dan [realisasi biaya produksi](https://kledo.com/detail-faq/mengapa-harus-merealisasikan-biaya-produksi-secara-manual-padahal-sudah-terinput-saat-konversi-produk/).

### Referensi PadiFlow — terpisah dari rilis standar

Pemeriksaan baca-saja sumber rilis29Nov: repo penggilingan-beras, deployment859d5ec8-7813-487e-b402-37ee27b3961b, SHA`7a9c935a4a2357d1cce3af764fd807bfeb9bd4e2`. Checkout produksinya tidak diubah. Pada SHA itu mesin harga/HPP aktif sudah dihapus; catatan costing1Sept bersifat historis. Komposisi FIFO silo adalah jejak operasional, bukan bukti FIFO finansial. Hasil berupa entri individual yang dijumlahkan. Premium lama boleh masuk proses baru; hasil dari proses sama yang masih berjalan tidak boleh kembali menjadi input. Owner pabrik/pelanggan dipisah; neraca memakai seluruh aktual bahan+hasil termasuk hasil samping, bukan menutup susut negatif menjadi0. ProsesTerpadu adalah proyeksi mutable, bukan kejadian jurnal immutable.

Varian PadiFlow kelak memakai identitas kejadian+versi/fingerprint, masukan/tambahan/sisa, hasil aktual, kepemilikan dan sumber biaya finansial Lajur; jangan posting baru setiap proyeksi berubah. Tidak ada integrasi yang diaktifkan. [transfer](https://github.com/hadimulyautama/penggilingan-beras/blob/7a9c935a4a2357d1cce3af764fd807bfeb9bd4e2/app/services/transfer.py), [hasilSUM](https://github.com/hadimulyautama/penggilingan-beras/blob/7a9c935a4a2357d1cce3af764fd807bfeb9bd4e2/app/services/stok.py), [penyosohan](https://github.com/hadimulyautama/penggilingan-beras/blob/7a9c935a4a2357d1cce3af764fd807bfeb9bd4e2/app/penggilingan/gudang2/polishing.py), [jasa](https://github.com/hadimulyautama/penggilingan-beras/blob/7a9c935a4a2357d1cce3af764fd807bfeb9bd4e2/app/services/jasa.py), [proyeksi](https://github.com/hadimulyautama/penggilingan-beras/blob/7a9c935a4a2357d1cce3af764fd807bfeb9bd4e2/app/services/proses_bersama.py).

## Irisan F — Pembayaran Tagihan Pembelian (rilis PR31/schema0027)

Terverifikasi tayang29Nov2026WIB: aplikasi14fb6c6, Railwaye82815c0 SUCCESS, schema0027/24modul/71tabel/3sequence. Baseline source e65e58b/schema0026. Root tetap satu penulis/pelaksana rilis. Satu pembayaran parsial/lunas terikat pada versi tagihan aktif, akun utang snapshot, satu rekening kas/bank aktif eksplisit dan tanggal pembayaran DD-MM-YYYY; Dr utang/Cr kas-bank melalui `posting_draf`. Nominal positif maksimal sisa SELURUH pembayaran tercatat. Periode pembayaran terbuka; periode invoice boleh tertutup. Tidak mensyaratkan stok latest atau master barang/gudang/pemasok masih aktif, tidak mengubah stok, nilai, HPP atau ordinal fisik.

Hapus pembayaran adalah pembetulan salah catat, bukan uang kembali pada tanggal baru: mirror melalui `balik_jurnal_berjejak` pada tanggal receipt asal/periode asal terbuka; sumber dan waktu audit tetap. Boleh Hapus A meski B lebih baru; B tidak dialihkan. Ubah receipt belum dibuka. Untuk batas27, Ubah/Hapus tagihan ditahan setelah mempunyai RIWAYAT pembayaran, termasuk yang sudah dibalik; ini batas implementasi awal, bukan hukum akuntansi universal. Alasan tampil dekat aksi, tidak reanchor otomatis.

Reuse request/fresh-RC dan DOC7146072 bersama invoice menjamin serialisasi dengan koreksi/Hapus tagihan; tiap request bayar/Hapus langsung menjadi request jurnal agar nonce global existing tetap melihatnya. FORCE RLS/FK tenant/immutable/deferred proof memeriksa aktor/payload/snapshot/tanggal/rekening/nilai dan jurnal eksak. Snapshot menyimpan count+digest histori; tampilan50 receipt beserta seluruh pembalik terkait, saldo agregat tetap seluruh histori.

Oracle independen: tagihan65rb → bayarA20rb/sisa45rb → B15rb/sisa30rb → HapusA/sisa50rb dan BankA pulih → bayarC50rb/Lunas → HapusB/sisa15rb. Stok/nilai65rb tetap. Seluruh GL AP dibandingkan buku pembantu per cutoff sebelum paging; label status aktual di daftar/detail, riwayat receipt terpisah dari koreksi tagihan. Pause menahan penulisan tetapi pembacaan dan known-receipt lookup tetap benar.

Kode aff96e6:116unit lokal/12berkas,77catatan PG/7overlap/6fault/restore71tabel3sequence/12laporan5replay,42catatan browser1366/800/390/noJS dan UI/UX independen lulus terlingkup. Semua source-review ACCEPT; push/PR31/targetedexact46278636133 SUCCESS, backup/restoreinternal/migrasi27/rekonsiliasi/UNFROZEN/aktivasi/46HTTPS/runtime80hash19flags lulus. Rincian di CI-TERTUNDA.md/bukti-pembayaran27.json. CI penuh tidak dijalankan. QA hosted Chrome resmi pada Perusahaan Contoh A/Data contoh PASS14kasus terlingkup: invoice baruPB-2026-2 Rp65.000 → pratinjau bayar20rb/Batal tanpa tulis → Simpan20rb/sisa45rb → Hapus hanya pembayaran itu/sisa65rb; jurnal Drutang/Crkas dan pembalik tepat20rb, saldo net kas kembali baseline. AP/GL/buku pembantu65rb selisih0; stok2kg/nilai65rb/GL tetap selisih0. Desktop dan390×844 detail/riwayat/pratinjau1rupiah/Batal terbaca. Invoice QA65rb sengaja tetap aktif karena guard histori; pembayaran Dihapus dan kedua jurnal tertaut, bukan pembersihan stok/AP menjadi nol. Tidak mengubah dokumen lain/QA30. Tab sementara ditutup/viewport dikembalikan. Bukti hasil berasal dari UI+jurnal, bukan hitungan POST/rowDB; bukan HP fisik/Safari/seluruh peran.


## Irisan E — Pembelian Barang diterima dan ditagih bersama (implementasi0026)

Checkpoint 29 November 2026 WIB: **PR30 tayang dan terverifikasi**, aplikasi `fb4335b3b205af0ae435c7fb956e4160fe890e5f`, Railway `64e08132-19cb-4db6-8bb4-97d77263b37f` SUCCESS, schema0026/23modul/70tabel/3sequence. Kode identik c5bc721; hash76berkas49f9f753, SQL9514af35/catalog7777354c. 145unit lokal dan targeted exact46256805142 SUCCESS; PostgreSQL/migrasi/konkurensi/restore/24probe negatif dan browser/UI/UX independen lulus dengan batas di CI-TERTUNDA.md dan bukti-pembelian26.json. Backup/pemulihan internal, migrasi, kontrol lama, unfreeze, aktivasi dan 42GET HTTPS lulus. CI penuh NOT RUN; tindak lanjut hosted Chrome desktop telah membuktikan siklus QA65rb→Ubah63rb→Duplikat/Batal→Hapus, saldo stok/GL/AP kembali nol dan audit tetap; hosted Chrome390×844 GET-only juga lulus; HP fisik/Safari/peran lain belum diuji. Root satu penulis/pelaksana rilis, QA terpisah.

**Gap dan urutan:** akar saldo awal hanya sekali per perusahaan–barang–gudang, sehingga belum ada jalur pembelian/replenishment berikutnya. Dahulukan satu peristiwa pembelian yang barangnya sudah diterima dan utang tagihannya diakui bersamaan; baru sesudahnya pembayaran/penerimaan terpisah dan pengeluaran stok/HPP/penjualan barang. Metode HPP, perpindahan kendali/transit, GRNI dan pendapatan tidak ditetapkan lewat irisan ini.

**Cakupan yang diterima review:** satu perusahaan, pemasok dan gudang per dokumen, Barang Persediaan milik perusahaan. Semua Bayar Nanti; tidak ada rekening bayar atau toggle Bayar Sekarang palsu. Satuan input/rasio snapshot dan hasil dasar tepat maksimal6desimal. Nomor faktur pemasok raw dipertahankan termasuk spasi asal; canonicalkey terpisah. Nilai TOTAL neto baris tagihan setelah diskon dagang yang sudah diketahui menjadi input sumber; bukan harga master atau rata-rata unit yang dibulatkan. Tanggal pengakuan/penerimaan, tanggal faktur pemasok, nomor faktur pemasok dan jatuh tempo bermakna terpisah; nomor Lajur otomatis. Akun utang liabilitas/kredit/leaf aktif dipilih eksplisit, tanpa fallback diam-diam2100. Nilai positif/cap dokumen mengikuti inti jurnal; bonus/nilai nol pembelian belum dibuka.

**Tanpa PPN untuk irisan awal:** hanya tagihan tanpa pencatatan PPN; invoice ber-PPN tidak boleh disamarkan sebagai tanpa pajak/bruto stok. Review pajak menemukan resolver existing hanya umum/terutang|nol, sedangkan nilai_lain tidak otomatis didukung. Metode/tarif/hak kredit tidak diputuskan diam-diam atau diganti tarif efektif11% umum. PPN pembelian menjadi irisan berikut dengan review tersendiri. Diskon header/ongkir/asuransi/bea yang membutuhkan alokasi, FX/pembiayaan/rebate kemudian, selisih kuantitas, retur dan penerimaan/tagihan berbeda tahap tetap di luar cakupan. UI harus menjelaskan batas ini tanpa checkbox atau halaman tinjau wajib.

**Pencatatan:** Dr aset persediaan snapshot per akun / Cr utang pemasok melalui inti posting existing. Header/item/peristiwa stok/jurnal/utang/request/nomor/audit satu transaksi atomik; identitas objek peristiwa stok (modul/dokumen/item/jenis) dan jurnal terpisah tetapi tertaut; UUID header pembelian sama dengan jurnalnya sesuai mesin existing. Tidak ada ekuitas pembukaan, kas, HPP penjualan atau pendapatan. Penerimaan31Des/tagihan2Jan bukan kasus gabungan ini dan tidak boleh ditanggal-Januarikan. Usulan koreksi/Hapus hanya latest seluruh pasangan, periode asal terbuka dan tanpa pembayaran/downstream; inverse dan pengganti menjaga sumber/audit. Duplikat hanya form baru, tanpa nomor Lajur/faktur vendor/jurnal/pembayaran atau write sebelum Simpan. Kontrak aksi: Ubah boleh menambah/menghapus/mengganti SKU dengan unionlock pasangan lama/baru, inverse seluruh sumber exact+pengganti atomik; seluruh pasangan lama latest dan pasangan baru tidak mempunyai aktivitas sesudah tanggal asal. Supplier/gudang/tanggal pengakuan/tanggal faktur/jatuh tempo/akun utang/nomor faktur sumber tetap v1 dan dijelaskan pada form Ubah. Jatuh tempo boleh sebelum pengakuan tetapi tidak sebelum tanggal invoice; kosong berarti belum ditetapkan, bukan tanggal yang diasumsikan. Nomor faktur raw dipertahankan; key lower(trim) per perusahaan/pemasok hanya unik pada logicalroot aktif, sehingga Hapus lalu catat ulang tidak buntu. Nomor faktur bukan request/external migrationID.

**Dua dependensi wajib:** (1) urutan fisik bersama Transfer25+pembelian: satu ordinal per header, counter perusahaan yang sama; view dokumen_fisik_stok dan helper proof lintas modul tanpa DISTINCT yang menutupi collision; pembelian berikut menahan Ubah/Hapus transfer lama dan sebaliknya. Opening/mapping freeze harus menghormati histori receipt pertama tanpa opening. Kartu Stok memakai discriminator/tautan baru dan proof receipt↔GL, bukan union longgar. (2) buku pembantu utang per pemasok/dokumen/cutoff dan rekonsiliasi seluruh sumber dikenal (Biaya lama, Biaya multibaris, Pembelian) terhadap SEMUA GL akun kontrol; jangan menamai selisih jurnal manual sebagai stok/AP otomatis. Parser/periode/otoritas/freshRC/request namespace/capture-retry/nomor transaksional tetap.

**UX/UI:** Pembelian → Tagihan Pembelian → Tambah, satu form header→kartu item→dampak→Simpan Pembelian/Batal. Persediaan hanya shortcut ke form yang sama. Ringkasan memperlihatkan stok sebelum→sesudah per produk, nilai stok/utang bertambah, kas tetap; tidak menjumlah kuantitas lintas SKU. Detail menempatkan status/sisa/aksi sah dekat judul. Pembayaran belum tersedia dijelaskan, tanpa tombol palsu. Tanggal DD-MM-YYYY; scaffold sebelum data, rawinput/error/stale/uncertainSave tetap mengikuti shell/engine yang ada.

**Review aktual26 selesai:** accounting_transfer25 (oracle/jurnal/AP), finance_hpp_transfer24 (nilai total/presisi, tanpa memilih HPP baru), pajak_pembelian26 (batas tanpa PPN), architecture_stock23 (batas modul/dependensi), backend_transfer24 (parser/protokol), frontend_pembelian26 (render/state/aksesibilitas sumber), appsec_transfer24 (HTTP/SQL/gate dan delta), postgres_transfer24 (SQL/migrasi/core/race/canonical), qa_pg_transfer25 (restore/negativeproof), qa_browser_stock23 (browser biasa sintetis), ui_visual_transfer25 (gambar1366/800/390), ux_transfer25 (alur/copy/receipt), sre_transfer25 (operator dan triase). Root mengoordinasikan/Scrum serta satu pemilik implementasi dan deploy; QA tidak deploy. Stack tidak berubah sehingga spesialis stack tidak ditugaskan ulang. Review sumber, runtime dan batas pengujian tidak disamakan.

**Reuse dan rilis:** parser/header-item, batas qty/nilai, picker/item cards, capture/retry/freshrequest dan mesin posting/pembalik existing digunakan bersama; aturan supplier/dates/AP/noPPN/purchase proof tetap khusus modul. Sembilan bridge mematok MD5 sumber25 sebelum memperluas ordinal fisik/DOC/globalnonce/history freeze; rumus valuasi transfer tidak diganti. Reader26 menerima manifest25/26 eksak. Rilis wajib reader26/Pembelian0, drain reader25, cadangan25+pemulihan terisolasi, migrasi26, verifikasi buku/kontrol/ACL, baru aktivasi. Setelah schema26, rollback minimum reader26/flag0 atau fix-forward, tidak reader25/restore25 di atas aktivitas baru. Gerbang tersebut lulus pada PR30; tidak ada posting bisnis hosted atau integrasi.

Oracle independen tanpa PPN: opening10kg/Rp100.000 + pembelian2karung×25kg/Rp600.000 totalbaris →60kg/Rp700.000 dan utangRp600.000. Transfer15kg berikutnya membawaRp175.000, sisa45kg/Rp525.000, AP tetap, GL transfer0. Oracle biaya50,125kg/Rp501.250,01 mempertahankan satu sen yang hilang bila biaya perunit dibulatkan lebih dulu. Fixture wajib public writers sah; dua perusahaan, cutoff, orphan rollback, replay/namespace, master/periode/purchase–transfer races dan restorePG18.7. Tidak ada CI penuh, data nyata/Kledo/Flow atau Simpan Beta yang pernah ditolak.


## Irisan D — Transfer Sebagian dan Koreksi Atomik0025 (live PR29)

Rilis29 November2026 WIB: aplikasi `4ad66aaf62c0c2ab08ebbfa5d04d8eed809fb301`, PR29, deployment `90825f6a-75bc-479d-b228-21491b1b9e58` SUCCESS, schema0025/22modul. Root satu penulis/pelaksana rilis pada worktree/cabang terpisah `lajur-transfer-sebagian-nov29`/`fitur/transfer-sebagian-nov29`, baseline2bc5876/21889f0/schema24; worktree pengguna/lama tidak ditimpa. Kontrak awal accounting_inventory/finance_hpp_transfer24/postgres_transfer24/UI/UX lama dipakai ulang. Review25 aktual: accounting_transfer25 (sumber+oracle), postgres_transfer24 (SQL/installer dan penutupanP1), appsec_transfer24 (HTTP/domain), frontend_transfer24_cancel (sumber), qa_pg_transfer25 (11kelompok/7migrasi/restore), qa_browser_stock23 (80baris browser/engine), ui_visual_transfer25 dan ux_transfer25 (artefak390/1366), sre_transfer25 (operator dan bukti fase migrasi). QA tidak deploy; root juga mengoordinasikan rilis. Technology stack/pajak tidak ditugaskan ulang karena tidak berubah; bukan klaim instance lama pindah. Seluruh gate relevan lulus, push dan deploy25 selesai; CI penuh NOT RUN. Hosted setelah login belum diuji: CUA Transport closed. Peta Kledo REGISTRI-FITUR.md tetap kanonis; ini bukan klaim metode internal Kledo.

- Satu barang/satuan dasar, satu perusahaan. Default Seluruh saldo tetap; Sebagian menerima0<q≤Q tepatmaksimal6desimal. Nilai hanya dihitung server dari saldo terkunci. Tidak ada input harga atau nilai, multiSKU, HPP penjualan maupun integrasi.
- Kebijakan alokasi transfer adalah proporsi **pool sumber saat ini**, HALF_UP ke sen: gunakan divmod(V×q_mikro,Q_mikro), tambah1bila2×remainder≥Q_mikro; q=Q membawa seluruh V terakhir. Bukan alokasi kumulatif terhadap opening dan bukan keputusan formula HPP penjualan/FIFO. Urutan transfer dapat membagi sisa sen secara berbeda.
- Q≥0,V≥0 dan Q=0⇒V=0; Q>0/V0 dan perpindahan0sen sah. Opening23 tetap membutuhkan nilai positif. Transfer berikut dari pool0nilai serta inverse0nilai harus tetap operabel. Contoh3unit/1sen→q1+1+1 bernilai0,1,0;10unit/10001sen→q3+3+4 bernilai3000,3000,4001.50,125kg/50125001sen→7kg bernilai7000000sen, sisa43,125kg/43125001sen. Total perusahaan/akun/GL tetap.
- Inverse selalu memakai q/m ASLI, bukan rata-rata pool tujuan. Transfer fisik balik dari pool bercampur dapat bernilai berbeda dari pembatalan. Guard latest kedua pasangan tetap; pembatalan downstream tidak membuka cascadingundo.
- Koreksi satu Simpan: pulihkan leaf secara virtual, hitung pengganti dari pool pulih, lalu inverse+pengganti+audit commit atomik. Gudang/produk/akun/tanggal asal tetap; mode/jumlah/ref boleh berubah hanya leaf/latest dan periode asal terbuka. Dua edit dan Hapus harus membalik leaf, bukan root lagi; versi lama tidak diaktifkan kembali.
- Satu tabel audit immutable menghubungkan sumber→inverse→pengganti, mainrequest/aktor/proposal. Public Koreksi terpisah dari asal/Hapus24. Private core/lock digunakan bersama; jangan memanggil dua publicwriter yang melanggar freshguard. Untuk proof25, saldo memakai prefix opening+physicalordinal sebelum header, sehingga inverse/pengganti dalam satu transaksi tidak saling melihat masa depan. Counter terakhir; seluruh nonce parent/anak dicadangkan sebelum DOC.
- Histori24/migration24 tidak diubah. Payload/snapshot tanpa marker tetap shape24; early/second replay sebelum pool/periode terkini. Reader25 menerima manifest24/25 eksak; deployTransfer0/drainreader24→backup/restore24→migration25→verifikasi→aktivasi. Floor sesudah25 reader25/flag0 atau fix-forward.
- UI satu halaman: saldo asal, mode/jumlah dasar, nilai berpindah, sisa dan tujuan sebelum–sesudah, total perusahaan sebelum satu Simpan. Rp0 tampil netral. Invalid/stale mempertahankan input, mengosongkanFP dan menonaktifkan Save; noJS/uncertain/retry/BFCache reusecontroller21889. ModeSeluruh dengan jumlahterisi ditolak, bukan diabaikan; q=Q dari Sebagian diterima dan dijelaskan sebagai seluruhsaldo.



## Irisan C — Transfer Seluruh Saldo (implementasi0024)

Rilis PR28,27 November2026: aplikasi `21889f0fa96af088632b3266cae8e6527891ec79`, deployment `762e7841-f259-47b8-8416-a31cc3b17de1` SUCCESS, schema0024/21modul. Transfer seluruh saldo satu barang, detail/Hapus salah catat dan Kartu Stok aktif; sidebar PR27 tetap.71unit/[targeted45897735681](https://github.com/hadimulyautama/lajur/actions/runs/45897735681), QA independen62baris perSHA/PGcore+8grup/restore, cadangan/migrasi/runtime/31HTTPS lulus. Hosted setelah login/tulis belum diuji: browser resmi meminta login kembali. CI penuh NOT RUN. Rincian versi, bukti dan batas ada di CI-TERTUNDA.md; ini bukan peta Kledo kedua.

| Peran terpisah | Penugasan dan hasil nyata |
|---|---|
| UI visual |ui_transfer24_runtime — selesai review gambar desktopeb22/HP218, ACCEPT terlingkup; bukan runner |
| UX alur |ux_transfer24_runtime — selesai alur/artefak, menemukan P2 Batal pending dan menerima closure native218 |
| Frontend |frontend_transfer24_cancel — SOURCE ACCEPT delta218; frontend_sidebar27 sebelumnya mereview shared controller eb22 |
| Backend |backend_transfer24 — SOURCE ACCEPT eb22; domain/SQL/gate tidak berubah pada218 |
| Architecture |architecture_transfer24 — SOURCE ACCEPT batas modul/reuse/dualreader eb22 |
| Technology stack |technology_stack_transfer24 — SOURCE ACCEPT FastAPI/Uvicorn/psycopg existing, tanpa ganti stack; kapasitas besar belum diukur |
| Akuntansi |accounting_stock_opening23 — selesai oracle/reviewQA; SQLROlabroot dibedakan dari receiptQA |
| Finance/HPP |finance_hpp_transfer24 — selesai kontrak full-carry/agregat; tidak memilih metode biaya parsial |
| PostgreSQL/migrasi |postgres_transfer24 — review SQL/gate/lock; runtime/fresh/restore oleh QA terpisah |
| Pajak |tidak ditugaskan ulang; irisan ini tidak menghitung PPN atau membuat jurnal |
| AppSec |appsec_transfer24 — SOURCE ACCEPT eb22; batas izin/escaping/transport dipertahankan pada deltaUI |
| QA independen |qa_browser_stock23 — matriks/browser/final acceptance; qa_pg_transfer24 — PG8grup/race/restore; bukan pengembang/deployer |
| SRE |sre_transfer24_resume — draf/runbook dan pin, tidak mengoperasikan deployment |
| Scrum/koordinasi |root — koordinasi; tidak mengklaim subagen Scrum tersendiri |
| Pemilik implementasi/rilis |root — satu writer/integrator/operator; tidak memindahkan instance atau panel lama |

### Cakupan dan angka

- Satu dokumen memindahkan **seluruh kuantitas dasar dan seluruh nilai tercatat satu produk** dari gudang asal ke gudang tujuan berbeda dalam satu perusahaan. Tujuan boleh kosong, tanpa openingroot, atau sudah bersaldo. Barang pelanggan jasa giling dan perpindahan antar badan hukum tidak masuk.
- Server memperoleh Q/V dari ledger yang dikunci, bukan nilai kiriman formulir. Tidak menghitung V/Q, mengambil harga master, mengalokasikan biaya parsial atau memilih FIFO/rata-rata. Q/V sumber menjadi tepat0/0; tujuan bertambah Q/V. Total kuantitas per produk/satuan dasar dan nilai perusahaan per akun aset tetap.
- Akun aset mengikuti profil perusahaan–produk yang sama, sehingga tidak ada jurnal GL nol/palsu, pendapatan, HPP atau kas. Perbedaan akun, ongkos angkut, susut, kerusakan dan pengakuan lain berada di luar irisan ini.
- Q memakai numeric tanpa typmod, finite, positif dan skala≤6; V numeric finite positif dengan skala0 dalam sen. Batas input opening1e9/1e14sen tidak menjadi batas saldo agregat transfer. Snapshot/transport memakai string desimal, bukan JS Number; formatting existing dapat dipakai ulang. Sumber kosong, negatif atau Q=0/V≠0 ditolak tanpa perbaikan otomatis.
- Label Transit hanya gudang milik perusahaan biasa. Asal→Transit lalu Transit→tujuan adalah dua transfer eksplisit. Jika Transit menggabungkan kiriman produk sama, irisan ini memindahkan seluruh agregat; belum ada pengiriman/penerimaan terpisah atau alokasi satu kiriman.

### Cutoff, histori dan koreksi

- Tanggal berada dalam tepat satu periode terbuka; tidak mendahului event terakhir **kedua pasangan** produk–gudang. Pada tanggal sama, gunakan urutan fisik deterministik. Jangan memakai saldo hari ini untuk menyisipkan transfer sebelum histori berikutnya.
- Pratinjau menampilkan Q/V dan saldo kedua gudang sebelum/sesudah. Perubahan saldo, histori, master, periode atau akun sejak pratinjau menolak Save sebagai usang; jangan diam-diam memindahkan saldo yang berbeda.
- Setelah ada physical history pada pasangan, initial opening maupun koreksi opening yang mengenainya ditahan, termasuk tujuan tanpa root dan setelah neto menjadi nol. Jangan menganggap versi opening sebagai ordinal global, membuat opening fiktif, atau membuka ulang dependensi karena gerakan berikut sudah dibalik.
- Pembatalan salah catat, bila dibuka: inverse eksak kedua kaki, tertaut sumber, tanggal efektif asal tetap dan periode asal terbuka; waktu audit aktual. Harus menjadi event terakhir pada seluruh pasangan dan belum dibatalkan/downstream. Data sumber tetap. Ini berbeda dari pemindahan fisik kembali pada tanggal baru; UI dan uji harus membedakannya. Jangan tampilkan aksi sebelum implementasi dan uji siap.
- Teks lokasi/nama gudang boleh dikoreksi tanpa mengubah ID, stok atau jurnal. Snapshot transfer menjelaskan teks saat pencatatan, bukan bukti posisi fisik as-of tanggal backdate.

### Model, reuse dan gerbang teknis

- Rancangan minimal: header transfer immutable satu produk; dua kaki −Q/−V dan +Q/+V diturunkan dari header yang sama melalui view sehingga tidak bisa tersimpan separuh. Simpan identitas, aktor, request/payload, fingerprint, snapshot gudang/produk/akun dan ordinal fisik.
- Tambah urutan kelas opening/physical dan ordinal fisik numerik per perusahaan, dialokasikan **sesudah seluruh pair lock**. Pertahankan kolom view lama saat menambah kolom baru. Saldo berjalan dan daftar kartu memakai urutan yang konsisten; opening berada sebelum physical pada tanggal sama hanya karena barrier histori di atas dipaksakan pula saat race.
- Urutan lock mengikuti authority shared → REQUEST terurut → DOC sendiri → advisory master aktual terurut/row master → pair aktual terurut → validasi saldo/fingerprint → counter/header. Jangan mengambil ROOT opening setelah pair lock. Fresh READ COMMITTED/larangan preheld lock mengikuti writer23. Replay membaca receipt sebelum validasi master/periode terbaru tetapi tetap memeriksa aktor/payload/izin; checker namespace transfer masuk guard lintas modul dua arah.
- FORCE RLS, FK komposit perusahaan, owner tanpa login/BYPASSRLS, DML langsung dicabut, definer search_path=pg_catalog, bukti immutable/deferred dan snapshot mengikuti inti existing. Tidak menyalin aturan domain Biaya/Faktur. Untuk peristiwa yang benar-benar mengubah GL kelak, gunakan inti posting/pembalik; transfer akun sama ini tidak membuat jurnal sebagai formalitas.
- Kontrol opening↔jurnal tetap ketat. Hanya jenis transfer tervalidasi berpasangan boleh tanpa journal_id; buktikan pasangan neto0 per dokumen–produk–akun. Seluruh stok↔seluruh GL/cutoff tetap menghitung selisih manual, bukan menghilangkannya. View/control23 yang hanya mengenal opening tidak cukup hanya ditambah UNION atau filter semua NULL.
- **Reader24 wajib sebelum migrasi24.** Gate23 mematok view/fungsi/metadata sehingga reader6603 akan gagal sesudah perubahan meskipun flag transfer mati. Reader baru harus menerima dua manifest **eksak**23/24; deploy flag0, drain reader23, backup/restore terverifikasi, migrasi24, baru aktivasi. Sesudah24, rollback memakai reader24/flag0 atau fix-forward, bukan6603/restore lama di atas aktivitas baru. Jangan mengendurkan hash menjadi cek keberadaan objek.

### Oracle kontrak dan cakupan penerimaan0024

| Kasus sintetis | Hasil yang harus dibuktikan |
|---|---|
| Asal50,125kg/Rp501.250,01; tujuan9,875kg/Rp118.499,99 |Sesudah transfer: asal0/0, tujuan60kg/Rp619.750; total/GL tetap dan jurnal baru0. Cutoff26Nov sebelum transfer27Nov tetap keadaan lama. |
| Asal3pcs/Rp0,01; tujuan kosong |Nilai Rp0,01 ikut seluruhnya; jangan membulatkan biaya/unit menjadi nol. |
| A dan B masing-masing1e9unit/1e14sen |A→B menghasilkan2e9unit/2e14sen di B; seluruh B→C tetap bisa dipindahkan dan B tepat0/0. |
| Selisih GL−stok manual +Rp5.000 |Tetap +Rp5.000 sesudah transfer; tidak dibagi ke gudang/dihapus. |
| Perusahaan B berlabel lokasi/kode akun sama:7,000001kg/Rp84.000,03 |Tetap identik, tanpa mutasi lintas perusahaan. |
| Salah catat dibatalkan pada periode asal terbuka tanpa downstream |Inverse mengembalikan asal/tujuan eksak pada cutoff asal; jurnal0, sumber/audit tetap; bukan transfer fisik balik. |

QA independen harus mencakup dua transfer berebut sumber, A↔B bersamaan, opening/koreksi/master vs transfer, same-day A→B→C, backdate/stale, retry/altered-payload/collision manual–Biaya–Faktur–opening, rollback fase akhir, tamper/RLS/role/tenant, Batal/tidak ada implicit Save, HP/desktop dan pembaca flag0. Fresh23→24, checksum/manifest, penolakan reader23, restore data/ACL/RLS/constraint/sekuens/laporan kedua perusahaan harus dibuktikan. Tidak ada CI penuh tanpa perintah khusus; tidak ada transaksi Beta nyata atau pengulangan hosted Save/Hapus yang ditolak.

Riwayat PR26 sebelum rilis C: **irisan A (PR25) dan B (PR26) sudah tayang**. Aplikasi `f0e8b46603b79b838a77022d5aca41baaead625d`, deployment `112fd9e3-dc5d-49b6-9196-659c2ab9a61d` SUCCESS, schema 0023 / 20 modul, flag Saldo Awal 1.59 unit / targeted45849644422,48 kasus QA PostgreSQL / restore, browser sintetis390/1366 dan reviewUI/UX lulus; backup22 internal/migrasi23/runtime/26 pemeriksaan HTTPS terverifikasi. Hosted setelah login / Simpan23 belumdiuji (browserresmi Transportclosed); CI penuh NOT RUN. Bukti dan batas lengkap di CI-TERTUNDA.md. Root satu penulis/deployer; tidak mengubah worktree lama.

Dokumen kanonis berasal dari `3beece24e4bfc869821d79aca181bb20627d47ee`; rekonsiliasi awal terhadap schema0021 dan rilis master0022 adalah histori, bukan peta baru. Master sendiri tetapnol jurnal; saldoawal padaB adalah peristiwa akuntansi terpisah. Blueprint pengiriman/HPP di bawah tetap rancangan; transfer seluruh saldo0024 ada pada irisan C dan transfer sebagian/current-pool0025 pada irisan D.

## Irisan B — Saldo Awal dan Kartu Stok (implementasi0023)

Baseline kode/dokumentasi `69b8bafbb6e5914679cb43d08f66ffb8ac1b6033`, aplikasi baseline6dcc/schema 0022. Kandidat terpisah `fitur/saldo-awal-kartu-stok-nov26`, worktree `lajur-saldo-awal-kartu-stok`. Checkpoint final: B tersedia melalui PR26/appf0e8b466/schema0023. Bukti rilis25 tidak dihitung sebagai kelulusan23; QA dan migrasi23 mempunyai receipt tersendiri.

Kontrak yang diterima domain/arsitektur/DBA:

- Satu form dan satu Simpan, tanpa draf wajib: gudang, tanggal DD-MM-YYYY, referensi, akun ekuitas pembukaan, maksimal20produk berbeda berprofil. Kuantitas input dan dasar positif, maksimal1e9/enamdesimal; uang adalah nilai TOTAL baris, positif/maksimaldua desimal, total dokumen maksimal1e14sen. Tidak mengambil harga master atau memilih formula biaya.
- Satu akar permanen per perusahaan–UUIDproduk–UUIDgudang. Tolak produk duplikat dalam dokumen. DR per akun aset snapshot, dikelompokkan, dan satu CR ekuitas melalui posting_draf; saldo/peristiwa/snapshot/audit/jurnal/reservasi dalam satu transaksi. Tidak ada kas/utang/piutang/PPN/HPP.
- Koreksi terbatas dari detail: jumlah/nilai, referensi dan akun ekuitas boleh berubah. Gudang/tanggal/daftarproduk/satuaninput tetap. Konversi memakai rasio snapshot asal. Sumber wajib leaf terakhir pada seluruh pasangan dan tanggal asal tepat dalam satu periode terbuka; akun jurnal asal harus tetap aktif/leaf. Pembalik lewat balik_jurnal_berjejak dan pengganti atomik; sumber tetap. Tidak tambah/hapus produk atau pindah gudang lewat koreksi, tidak Hapus/void. Barang terlupa yang belum mempunyai akar dapat dokumen baru pada pasangan berbeda.
- Request pembukaan sekaligus key jurnal; koreksi mempunyai keyinduk/balik/ganti yang dikunci terurut sebelum ROOT/DOC. Reservasi dicatat setelah nestedposting selesai. Receipt actor+payload diperiksa sebelum guard baru dan sesudah menunggu; replay sukses lama tetap receipt asal walau periode/master telah berubah. Perubahan payload dengan keylama ditolak.
- Snapshot berisi identitas/revisi/SKU/nama/satuan/rasio/akun dan gudang/kode/nama/lokasi. Label **Lokasi pada catatan saldo awal** menyatakan teks saat pencatatan, bukan bukti posisi fisik as-of tanggal backdate. Koreksi ejaan master tetap UUID yang sama dan hanya menambah audit master; tidak membuat transfer atau mengubah saldo/jurnal/snapshot. Dua perusahaan boleh berlabel lokasi sama dengan buku terpisah.
- Mapping aset/HPP membeku sesudah ada histori, termasuk arsip atau pembalikan. Tidak menyalin writer22; guard baru memakai advisoryproduk yang sama. Arsip master tidak menghilangkan saldo/kartu/rekonsiliasi.
- Pembaca satu snapshot READ ONLY REPEATABLE READ. Kartu per gudang/produk/cutoff menyimpan urutan efektif deterministik. Kuantitas tidak ditotal lintas barang/satuan. Nilai seluruh gudang per akun snapshot dibanding SEMUA GL akun sampai cutoff (termasuk manual). GL belum berdimensi gudang: jangan bandingkan subset gudang dengan GL perusahaan, jangan alokasikan manual otomatis. Rekon mencakup akun profil aktif/arsip dan snapshot, termasuk akun belum punya kejadian stok.
- Nilai awal menambah GL baru, bukan mengambil alih saldo manual/import. Dampak inline menjelaskan ini dan menampilkan kontrol existing; selisih tetap nyata. Konversi eksak via numeric/integer berskala, bukan float/pembulatan.3pak=1kg menerima3pak atau0,000003pak, menolak1/2pak yang tak eksak enamdesimal.
- Reader23 wajib di-deploy/drain reader22 sebelum DDL. Marker proconfig private jaga_jenis_persediaan diperiksa lewat katalog, bukan GUC klien; body/ACL tetap. Bridge hanya menerima strict22 atau strict23 lengkap. Flag penulisan dijeda tetap membolehkan pembacaan histori; rollbackfloor23 sesudah0023, tidak kembalireader22 atau memulihkan backup menimpa aktivitas baru.

Oracle akuntansi: A/W1 pada26Nov10kg/Rp111.000+3pcs/Rp12.000,75 =Rp123.000,75; A/W2 pada27Nov2,125kg/Rp25.500,25 → totalA Rp148.501. Akun1300 Rp136.500,25/akun1310 Rp12.000,75. B dengan lokasi sama7,25kg/Rp87.000,40 terpisah. ManualDr1300 Rp5.000 pada28Nov membuat GL−stok +Rp5.000, tanpa stok tambahan. Koreksi10kg/Rp111.000→12kg/Rp132.000 menyimpan sumber/pembalik/pengganti, neto132rb. Ini oracle desain. Runtime independen23 memakai fixture lain: opening200rb→221rb→232rb dan kontrolakun A−5000/B+5000; rincian angka dan perubahan fixture berikutnya tercatat di CI-TERTUNDA.md.

Penugasan kontrak: akuntansi `accounting_stock_opening23`, finance `finance_opening23`, arsitektur `architecture_stock23`, DBA `database_inventory_next`, UI `ui_inventory_foundation`, UX `ux_inventory_foundation` selesai review lingkup/desain/oracle. Root satu writer dan koordinator. Penugasan implementasi yang benar-benar selesai: frontend `frontend_stock23`, backend `backend_opening23` (reviewsourceawal); AppSec `appsec_inventory22` (source+delta), QA `qa_browser_stock23` (native+deltaf0), PostgreSQL `database_inventory_next` (48kasus/restore), akuntansi `accounting_stock_opening23` (queryreadonly sendiri), UI/UX (screenshot/runtimef0), SRE `sre_stock23` (operator/closure). Finance dan arsitektur selesai kontrak/oracle. Scrum closure `scrum_stock23_closure` selesai dan menerima review dokumen rilis. Technology-stack dan pajak belum ditugaskan; root koordinasi. Semua hasil dilabeli sesuai jenis bukti, bukan klaim seluruh peran menjalankan browser/DB. Tidak memindahkan instance lama. CI penuh tetap NOT RUN; tidak ada Simpan/Hapus hosted atau perubahan transaksi Beta existing.

Transfer, penerimaan/pengeluaran, pengiriman/HPP lintas cutoff, metode/pool biaya, impor histori dan integrasi berada di tahap berikutnya. Rancangan historis di bawah dipertahankan untuk dependensi, bukan klaim fitur di luar irisanB sudah rilis.

## Irisan A yang sudah tersedia

Hanya master **Gudang** dan **profil Barang Persediaan milik perusahaan** dengan revisi/audit dan isolasi. Migrasi baru0022, bukan0020 yang sudah dipakai Faktur Jasa. Tidak membuat saldo awal, kuantitas, nilai, peristiwa stok, transfer, valuasi atau jurnal. Simpan master belum menambah stok; Pada rilisA UI belum mengaktifkan stok; sesudah rilisB, navigasi mengarah ke SaldoAwal/KartuStok, sementara Simpan master tetap tidak memposting. Profil tidak dibuat otomatis dari katalog atau `akun_beli`.

Pemilik barang adalah perusahaan berwenang dari sesi. Lokasi fisik berupa nama pabrik/alamat yang terpisah, tidak mengubah pemilik dan tidak menggabungkan perusahaan di lokasi sama. Profil tetap membatasi Barang→Jasa walaupun diarsipkan. Metode biaya/pool dan pengakuan belum diputuskan; oracle sintetis di bawah adalah rancangan tahap berikut, bukan penetapan kebijakan.

### Review nyata irisan A

| Peran | Identitas | Hasil/status |
|---|---|---|
| UI visual | ui_inventory_foundation | rancangan dan review screenshotfinal390/1366 selesai |
| UX alur | ux_inventory_foundation | rancangan dan review screenshotfinal390/1366 selesai |
| Architecture engineer | architecture_shared_reversal | kontrak master-only diterima |
| Akuntansi | accounting_correction20_resume | kontrak diterima, oracle pengakuan independen |
| Finance/HPP | finance_hpp_inventory_next | kontrak diterima, formula biaya belum ditetapkan |
| PostgreSQL | database_inventory_next | kontrak dan QA PostgreSQL/restore/15tamper5race selesai; bukti reuse6dcc disegel |
| Frontend developer | frontend_inventory22 | review/mock selesai; UUID, input koneksi gagal dan audit diperbaiki; QA final terpisah |
| Backend developer | backend_inventory22 | source diterima; QA final terpisah lulus |
| AppSec defensif | appsec_inventory22 | source/tes murni diterima; QA final terpisah lulus |
| QA browser | qa_browser_inventory22 | uji native Chrome390/1366/fault/guard selesai; penutupanUI6dcc baca-saja |
| SRE/keandalan rilis | sre_inventory22 | source/operator/rollback direview; rilis aktual dilakukan root setelah gerbang lulus |
| Technology stack/pajak | belum ditugaskan irisan A | tidak ada perubahan stack/perhitungan PPN |
| Koordinasi/implementasi/rilis | root | aktif; tidak ada penulis aplikasi paralel |

Identitas lama di bagian historis bawah bukan instance yang dipindahkan atau klaim aktif.

### Matriks dependensi berikutnya (belum diimplementasikan)

| Kasus | Kontrol yang harus dibuktikan sebelum dibuka |
|---|---|
| Gudang A1→A2 dalam perusahaan A | pemilik sama; total kuantitas/nilai tetap; tidak membuat pendapatan/HPP; reklasifikasi aset hanya jika mapping berbeda |
| Kirim Desember, terima Januari antar gudang | barang dalam perjalanan tetap milik A; tidak hilang atau dihitung ganda |
| A dan B memakai lokasi fisik sama | gudang/profil/buku terpisah; tidak ada akses atau saldo bersama |
| Penitipan/barang pelanggan jasa giling | lokasi tidak membuktikan kepemilikan; tidak otomatis stok perusahaan |
| Penjualan antar perusahaan A→B | dokumen dan buku sah masing-masing; tidak satu jurnal lintas perusahaan; harga jual bukan otomatis HPP penjual |
| Kirim Desember, faktur Januari; kendali berpindah Desember | stok/HPP dan pendapatan periode Desember tepat sekali; penagihan Januari tidak mengulang pengakuan |
| Kendali baru berpindah Januari | Desember tetap persediaan/dalam perjalanan; Januari pengakuan sekali |
| Penyerahan sebagian lintas tahun | hanya bagian yang kendalinya berpindah diakui; sisanya dan tagihan tidak menggandakan HPP |

Tanggal faktur atau pengiriman saja tidak menetapkan perpindahan kendali. Hak tagih, akun belum ditagih/aset kontrak, dan bukti kendali perlu kontrak domain berikutnya. Rata-rata bergerak per gudang di dokumen historis merupakan usulan, bukan keputusan final. Barang sejenis/penggunaan sama memerlukan formula konsisten; lokasi berbeda saja bukan alasan formula berbeda. Sumber review: [IAS2 resmi](https://www.ifrs.org/issued-standards/list-of-standards/ias-2-inventories/), [IAS2 paragraf25–27](https://standards.xrb.govt.nz/standards-navigator/nz-ias-2/), [IFRS15 resmi](https://www.ifrs.org/issued-standards/list-of-standards/ifrs-15-revenue-from-contracts-with-customers/), [IFRS15 paragraf38 dan105–108](https://standards.xrb.govt.nz/standards-navigator/nz-ifrs-15/).

Sumber kanonis tetap `REGISTRI-FITUR.md` dan referensinya. Rancangan awal di worktree lama `lajur-stok-hpp-nov25/rebuild/PERSEDIAAN-HPP.md` dibaca dan tidak diubah; baseline0013 serta klausul CI lamanya tidak berlaku untuk kandidat ini. Tidak membuat peta Kledo kedua. Registri hanya membuktikan menu gudang/inventori dan bagian yang tercatat, bukan verifikasi seluruh field atau metode biaya backend Kledo.

## Rancangan tahap berikutnya (historis; di luar irisan A)

Catatan historis: rujukan saldo awal/koreksi/kartu serta nomor0020 atau status QA lama di bagian ini merekam rancangan sebelum irisanB. Implementasi dan bukti terkini untuk bagian yang sudah dibuka adalah **irisanB/schema0023 di atas**; metode biaya, transfer dan outflow tetap belum tersedia.

Gudang → profil persediaan barang milik perusahaan → saldo awal kuantitas/nilai → koreksi aman → kartu stok dan rekonsiliasi buku besar. Satu pemilik implementasi/rilis: root. Ahli UI/UX memimpin rancangan antarmuka; frontend/backend dan QA mendapat tugas terpisah ketika kontrak/source tersedia.

Pengeluaran, retur, transfer, pembelian dan penjualan barang menjadi dependensi berikutnya. Jangan menampilkan aksinya sebagai tersedia sebelum diimplementasikan dan diuji. Fondasi ini belum disebut HPP penjualan operasional. Barang pelanggan untuk jasa giling tetap di sistem produksi dan bukan persediaan perusahaan, sekalipun menempati gudang fisik sama.

## Keputusan domain yang dikunci

- Tambah profil persediaan terpisah untuk `akun_persediaan` dan `akun_hpp`. `produk.akun_beli` saat ini memang dibatasi kategori beban; jangan mengubah maknanya menjadi aset. Aset persediaan bersaldo debit, HPP kategori beban/debit; akun aktif, leaf, milik perusahaan dan dipilih eksplisit.
- Aktivasi profil stok adalah klasifikasi barang milik perusahaan; tidak otomatis mengikutsertakan seluruh katalog Barang. Jasa tidak dapat diaktifkan sebagai persediaan. Tidak perlu checkbox kepemilikan setiap transaksi.
- Produk berprofil/bersejarah stok tidak boleh berubah Barang→Jasa. Satuan dasar yang sudah tetap dipertahankan. SKU/nama/rasio master dapat berubah untuk transaksi baru, tetapi histori memakai snapshot asli.
- Satu akar pembukaan per perusahaan–produk–gudang. Request berbeda tidak boleh menambahkan pembukaan kedua. Penambahan barang sesudahnya memerlukan jenis penerimaan tersendiri.
- V1 menerima kuantitas dan nilai positif. Nilai stok nol memerlukan jalur kuantitas tanpa jurnal; sampai ada jalur itu, tampilkan belum didukung dan tolak sebelum posting. Kosong berbeda dari nol.
- Nilai awal adalah **nilai persediaan total**, bukan harga beli master dan bukan harga per unit yang dibulatkan. Posting Dr aset persediaan/Cr akun ekuitas pembukaan yang dipilih, sekali dan atomik bersama stok/audit. Tidak mencatat kas, utang, piutang, PPN atau HPP.
- Saldo awal menambah GL baru. Bila GL sudah memuat saldo pembukaan manual, pembukaan stok tidak otomatis menautkan atau menggantikannya. Rekonsiliasi harus memperlihatkan selisih; fixture memakai akun kontrol tanpa saldo manual kecuali kasus selisih yang disengaja. Impor/penautan saldo existing belum termasuk.
- Pemetaan aset/HPP dikunci setelah ada histori, termasuk setelah pembatalan, sampai reklasifikasi eksplisit tersedia. Histori tidak dipindahkan saat mapping berubah.
- Koreksi typo v1 hanya selama sumber masih kejadian terakhir pada seluruh pasangan yang terpengaruh, termasuk urutan pada tanggal sama. **Tanggal asal terkunci**, wajib satu periode asal terbuka: ini keputusan akuntansi v1, bukan alternatif tanggal koreksi baru dari draft DBA. Pembalik penuh dan pengganti tertaut commit atomik; jurnal/peristiwa asal tetap utuh.
- Batal berarti meninggalkan form tanpa write. Pembatalan saldo awal posted adalah kontrak lain; jangan menampilkan Hapus/void sebelum jalur tersebut matang. Pembatalan tidak boleh menjadi pintu pembukaan akar kedua. Pemulihan akar yang sudah dibatalkan harus dirancang eksplisit bila aksi itu kelak dibuka.
- Replay request sukses memeriksa aktor/payload dan mengembalikan receipt lama, termasuk setelah koreksi berikutnya atau periode ditutup. Hak perusahaan/peran tetap diperiksa; request baru pada periode tutup ditolak.

## Kuantitas dan kontrak biaya

Kuantitas dasar presisi enam desimal. Pakai numeric tanpa typmod dengan validasi skala/batas sebelum penyimpanan; numeric(p,6) sendiri dapat membulatkan sebelum CHECK. Simpan jumlah input, satuan input, kedua angka rasio asal dan kuantitas dasar eksak. Buktikan konversi lewat perkalian/integer berskala; jangan mengandalkan hasil pembagian yang dibulatkan.

Dua karung25kg ditambah0,125kg adalah50,125kg. Rasio3kemasan=1kg menerima3kemasan tetapi menolak1atau2kemasan bila dasar kg enam desimal tidak dapat mewakili hasil tepat. Jangan menyimpan0,333333 sebagai1/3. Produk berdasar kemasan merupakan alternatif representasi yang harus dipilih secara eksplisit.

Arah kontrak HPP berikutnya: rata-rata bergerak per produk–gudang, menggunakan total nilai×kuantitas keluar/kuantitas saldo tanpa membulatkan rata-rata per unit terlebih dahulu. Pengeluaran terakhir mengambil seluruh sisa nilai. Retur memakai biaya sumber dan alokasi kumulatif; bukan harga master/rata-rata terkini. Ini rancangan sintetis, belum keputusan kebijakan data nyata atau klaim kesetaraan metode Kledo.

Oracle independen finance/HPP:

| Kejadian | Hasil |
|---|---|
| A awal50,125kg/Rp501.250 + masuk9,875kg/Rp118.500 |60kg/Rp619.750 |
| A keluar7kg, pembulatan HALF_UP ke sen |HPP Rp72.304,17; sisa53kg/Rp547.445,83 |
| A keluar seluruh sisa53kg |HPP Rp547.445,83; kuantitas dan nilai nol |
| B SKU sama10kg/Rp120.000 |Tetap terpisah dan tidak berubah |
| Gabungan A+B sebelum/sesudah keluar7kg |Rp739.750 / Rp667.445,83 |
| Retur sumber3unit/Rp1, masing-masing1unit |Rp0,33; Rp0,34; Rp0,33 |
| Retur sumber3unit/Rp0,01 |Rp0; Rp0,01; Rp0; tidak memaksakan jurnal nol |

Oracle akuntansi pembukaan:10kg/Rp111.000 → koreksi12kg/Rp132.000. Neto aset Dr132rb dan ekuitas Cr132rb, dengan sumber111rb, pembalik111rb, pengganti132rb tersimpan. Cutoff sebelum tanggal asal tetap nol; cutoff tanggal asal setelah koreksi132rb. Waktu audit menunjukkan waktu koreksi sebenarnya. Semua ini **angka pembanding, belum hasil runtime0020**.

## Batas implementasi dan pengendalian

Modul kecil `persediaan_web.py` untuk form/rute/otorisasi, `persediaan.py` untuk parsing/pratinjau/pembaca, `persediaan_gate.py` untuk kapabilitas/ACL/RLS, SQL baru untuk otoritas posting. Jangan mengimpor mesin SQLite legacy `lajur/inventory.py` yang memakai presisi tiga desimal; hanya pakai kontraknya sebagai referensi.

DDL minimum yang masih perlu dibuat: gudang dengan revisi/audit; profil stok; header dan item/peristiwa pembukaan immutable; lineage koreksi; reservasi request. FK komposit perusahaan dan FORCE RLS. Identitas produk UUID, bukan SKU. Snapshot actor, produk/revisi, gudang, SKU/nama/jenis/satuan/rasio/akun/nilai/urutan efektif/jurnal/sumber. Cache bila dipakai bukan sumber sejarah.

Urutan lock: shared authority → semua REQUEST terurut → DOC terurut → advisory produk yang sama dengan writer0005 → mapping/row produk → pasangan stok terurut → GL. Jangan membuat siklus master/profil/stock. Semua childkey posting harus diketahui dan dikunci sebelum DOC. Reservasi stok memperluas guard global19 tanpa melemahkan reservasi16/18/19. Writer memerlukan READ COMMITTED baru; replay lengkap diperiksa sebelum guard reservasi serta setelah menunggu.

Kartu stok memakai peristiwa bertanggal dan urutan efektif deterministik. Tolak backdate sebelum peristiwa berikutnya dan koreksi yang mengubah valuasi kejadian bergantung sampai mesin valuasi ulang tersedia. Kuantitas/nilai tidak diambil dari master atau saldo current untuk laporan cutoff.

Ada dua kontrol yang berbeda: peristiwa stok↔jurnal miliknya, lalu seluruh nilai stok per akun snapshot↔**semua** GL akun persediaan sampai cutoff. Jurnal umum/manual juga dihitung pada kontrol kedua; misalnya tambahan Dr Persediaan Rp5.000 harus terlihat sebagai selisih Rp5.000, bukan otomatis menambah stok. Buku Besar existing tanpa filter tanggal tidak menggantikan pembaca cutoff ini.

## UX dan gerbang QA

Satu halaman saldo awal, satu Simpan, dampak inline sebelum klik. Header gudang/tanggal DD-MM-YYYY/referensi/akun lawan pembukaan; baris barang/jumlah/satuan/nilai total. Tampilkan setara kuantitas dasar dan kode+nama akun debit/kredit. Rata-rata per unit hanya informasi. Input awal kosong, jangan mengambil harga beli master diam-diam. Tanggal UI tidak ambigu, nilai tanggal mesin ISO.

Kerangka/tab/filter/header tabel/form/kontrol sesuai izin muncul sebelum query berat. Respons usang perusahaan/filter diabaikan; Batal/pindah tidak menyimpan. Bedakan kosong, tak cocok filter, belum termuat dan gagal. Error mempertahankan input; retry tidak meminta transaksi baru ketika hasil pertama belum pasti. HP390/desktop1366 dan keyboard harus dibuktikan melalui login/menu/form biasa.

QA independen belum mengeksekusi0020. Gerbang minimum: opening/koreksi dari UI dengan POST+receipt+angka stok/GL, rollback akhir, klik ganda/same-key dan same-pair concurrency, tenant/peran/cabuthak/tablama, periode/overlap/downstream, konversi tak representabel, master/mapping race, snapshot tetap, seluruh GL/cutoff/manualdifference, fresh19→20 dua kali/checksum salah/namespace, restore schema+data+ACL/RLS/sequence dan regresi reader19. Bukti harus membedakan exactSHA/lingkungan/viewport/hasil masing-masing; loader tersembunyi saja bukan bukti siap.

CI penuh hanya atas perintah eksplisit untuk run itu. Gunakan tes sintetis terarah dan targeted checks sesuai risiko; jangan memakai skipCI, bypass checks, atau meminjam kelulusan21 sebagai kelulusan stok. Rilis kelak hanya ke satu Beta accounting existing setelah QA/gerbang relevan/backup dan verifikasi, tanpa data nyata, Kledo, Postgres-NPz3 atau layanan lain.

## Penugasan historis fase rancangan3bee (bukan roster aktif)

| Peran | Identitas/status |
|---|---|
| Akuntansi |accounting_inventory — selesai source dan oracle, tanpa runtime |
| Finance/HPP |finance_hpp_inventory — selesai source dan hitung Fraction independen |
| PostgreSQL |database_inventory — selesai kontrak schema/lock/presisi/restore |
| Architecture engineer |architecture_inventory — selesai batas modul/integrasi/rekonsiliasi |
| UX alur |ux_inventory — selesai tugas operator/form/state/keyboard |
| UI visual |ui_inventory — task sudah ditugaskan tetapi pending_init saat Mac offline; belum berjalan/selesai, belum ada penilaian piksel/runtime |
| QA independen |qa_inventory_plan — selesai matriks P0/P1, seluruh runtime belum diuji |
| Frontend developer |belum ditugaskan; menunggu kontrak domain dan spec UI |
| Backend developer/reviewer |belum ditugaskan pada source0020 yang memang belum ada; root tetap pemilik implementasi |
| Technology stack |belum ditugaskan ulang; tidak ada perubahan stack/dependensi |
| Pajak |belum ditugaskan ulang; saldo awal v1 tidak menghitung PPN |
| AppSec defensif |belum ditugaskan; menunggu source untuk review izin dan input |
| SRE |belum ditugaskan pada stok; gerbang rilis0020 belum dijalankan |
| Scrum/koordinasi |belum ada subagenScrum terpisah; root menjalankan koordinasi |
| Pemilik implementasi/rilis |root — satu pemilik integrasi, tanpa writer yang saling menimpa |

Peran terpisah tersebut merupakan penugasan baru yang benar-benar berjalan; bukan perpindahan instance/panel lama. Berikutnya implementasi setelah Mac yang sama kembali dapat diakses, kemudian review source dan QA runtime independen. Tidak ada layanan/stockcode/migrasi0020 yang sudah diterapkan dari dokumen ini.

## H. Konversi STANDARD operasional — PR33 aktif, schema0029

Rilis30November2026 WIB: PR33 aplikasi `d8833a6ef427240b1c603ce4a4c8b4e690b2e6de`, Railway `76832271-963b-485f-aa4d-69302ff8c208` SUCCESS, schema0029/26modul/81tabel/3sequence. Baseline rilis32/schema0028 dari docs `76f5ed7` dipertahankan.164unit/17berkas, targeted46304133304, QA/backup/restore/verifier dua fase/aktivasi dan60GETHTTPS lulus terlingkup; CI penuhNOTRUN. Hosted setelahlogin/POST belum diuji karena sesi browser meminta masuk kembali. Bukti dan batas versi rinci di CI-TERTUNDA.md/bukti-konversi29.json. Peta kanonis tetap REGISTRI-FITUR.md; bukan pemetaan ulang Kledo. Konversi beberapa bahan aktual menjadi satu hasil utama, satu gudang/perusahaan, satu Simpan dan dampak inline; semua formula dengan daftar hasil samping tidak kosong ditolak pada preview dan posting. PadiFlow, alokasi hasil samping, HPP penjualan dan produksi otomatis berjenjang belum termasuk. SKU self/circular sah; input bruto wajib tersedia sebelum output dibuat.

Metode dipilih pengguna di Pengaturan, tanpa nilai awal: FIFO atau rata-rata bergerak, konsisten per perusahaan dengan pool per produk–gudang. Pool seluruh perusahaan dan perubahan metode setelah aktivasi belum tersedia. Aktivasi segera pada tanggal Jakarta hari ini, tidak sebelum aktivitas stok terakhir. Membekukan frontier ordinal fisik dan identitas opening serta seluruh saldo jumlah/nilai; tanpa jurnal/mutasi stok. Saldo existing menjadi sumber finansial berlabel **Saldo biaya peralihan**, bukan lot fisik/perolehan historis yang direka. Preview menunjukkan seluruh gudang dan kontrol GL per akun beserta selisih; selisih manual tidak disembunyikan. Dokumen sebelum frontier menjadi sumber downstream, sehingga koreksi/hapus langsung ditolak dan konsekuensi ini dijelaskan sebelum Simpan. Replay sukses dan pembayaran tagihan tidak berubah.

Kontrak alokasi `remaining-halfup-lastcarry-v1`: kuantitas dasar mikro enam desimal; nilai minor integer; HALF_UP atas nilai/jumlah tersisa dan pengosongan terakhir membawa sisa. FIFO memakai urutan asal finansial (tanggal, cost ordinal, UUID asal), fragmen transfer mempertahankan umur asal dengan ID sumber tujuan baru. Rata-rata menggabungkan pool ke sumber finansial baru dengan lineage tetap. Nilai nol sah bila terbukti dari ledger, bukan pengganti nilai unknown. Seluruh writer saldo awal/pembelian/transfer/koreksi/hapus setelah aktivasi harus mengikuti mesin biaya, sekalipun fitur konversi dijeda.

Cost ordinal terpisah dari ordinal fisik, dikunci terlambat setelah pair/jurnal/ordinal fisik. Bukti deferred tiap costDoc direkonstruksi ASOF costOrdinal−1; rekonsiliasi global setelah seluruh leg lengkap. Opening correction mempunyai leg negatif dan positif terpisah; koreksi berikut hanya membalik leg positif sebelumnya. Transfer apply segera agar pengganti melihat pemulihan inverse; opening/purchase setelah seluruh item lengkap. Authority→policy→request→doc/master/pair→journal/physicalcounter→costcounter. Aktivasi policy exclusive; writer policy shared sebelum request. Inverse menggunakan alokasi asli, tidak harga saat pembalikan. Sumber yang memiliki downstream belum aman tidak dapat dibalik.

Bahan berulang dikelompokkan per gudang–SKU **sebelum** alokasi; rincian nilai baru dibagikan setelah biaya agregat tetap. Biaya aktual produksi dikonfirmasi eksplisit, rencana hanya saran; kredit akun biaya produksi/debit nilai hasil mengikuti referensi resmi Kledo pada bagianG, realisasi kemudian melalui Biaya, tanpa utang/kas otomatis. Formula tidak di-expand rekursif. Total nilai output = bahan terpakai + biaya aktual; satu hasil menerima seluruh nilai. Jika net akun seluruhnya nol, tidak membuat jurnal nol buatan. Tidak mensyaratkan jumlah fisik lintas satuan berbeda seimbang.

Riwayat penugasan awal sebelum QA (status final pada penutupan di bawah): root pemilik implementasi; architecture_cost_basis28 review model prefix/locks; finance_hpp_sales28 oracle independen; frontend_konversi29 proposal frontend privat (root integrasi); ui_purchase_payment27 visual; ux_konversi29 interaksi; qa_pg_purchase27 matriks/fixture PostgreSQL. QA browser independen dan AppSec/SRE akan ditugaskan saat kandidat siap, belum disebut aktif. Review kontrak/desain bukan PASS source/runtime.


Optimasi proof kandidat: full canonical/header/ASOF/SELURUH child-set/counter/global control tetap wajib di event header. Event child memeriksa parent perusahaan/dokumen, tepat satu baris rencana immutable dan seluruh kolom (8sumber/3alokasi), lalu selesai. PK immediate+immutability menutup penambahan setelah header pernah PASS; keamanan tidak mengasumsikan titik firing SPI. Tidak memakai GUC cache, seal mutable atau mematikan trigger. Architecture design/source menerima delta7c6315; QA adversarial constraint timing/oldheader/emptyplan/negative Average dan pengukuran32fragment kemudian lulus sebagai gerbang rilis. Benchmark sebelum optimasi11,176s padaDockerx86_64, bukan latensi produksi.


### Penutupan implementasi dan rilis H

Root tetap satu pemilik implementasi/rilis. Penugasan bertahap yang benar-benar selesai: finance_hpp_sales28 (oracle biaya), architecture_cost_basis28/architecture_konversi29 (model/locks/proof), backend_konversi29 dan appsec_konversi29 (source sesuai tahap), frontend_konversi29 (proposal privat, integrasi root), qa_pg_purchase27 (runtime/konkurensi/installer/restore independen), qa_browser_konversi29 (browser sintetis), ui_purchase_payment27 (visual) dan ux_konversi29 (alur/closure final), sre_purchase_payment27 (operator/verifier dan closure rilis). Review sumber awal, perubahan proof7c, delta UI finald883, runtime lama dan smoke final dibedakan; bukan klaim semua reviewer mengulang seluruh versi. QA tidak deploy. Tidak mengklaim instance chat lama berpindah; spesialis stack/pajak tidak ditugaskan ulang karena tidak ada perubahan cakupannya. Root menjalankan koordinasi/Scrum.

Final proof child17adversarial serta dokumen fisik baru32fragment lulus; pengukuran lokal11,176→1,083detik tidak menjadi SLA produksi. Fullinstaller7c dua pass dan official populated restore final81/3 lulus; RAWrestore379 tidak disamakan registry resmi. Verifier produksi penuh085cb1df yang sama telah diuji fixture sebelum/sesudah dengan8probe negatif, kemudian lulus hosted sebelum/sesudah migrasi. Delta8fungsi+2view/metadataACL persis golden48817ec,73data lama dan3sequence tetap; semua8tabel baru kosong selama migrasi, GL/AR/AP/stok9cutoff cocok. Backup internal/restore terkarantina dan unfreeze lulus. Setelah schema29 rollback minimum reader29/Konversi0 atau fix-forward; tidak reader28 atau restore lama di atas aktivitas baru. Aktivasi flag tidak memilih atau mengganti kebijakan biaya perusahaan.

Checklist penjualan/HPP merupakan tahap berikut yang bergantung mesin29; writer faktur barang belum ada. Catatan pendamping di luar cabang33 memuat seed dua konversi, oracle per gudang/FIFO/rata-rata, replay/race/fault dan guard; seluruh13kasus tetap BELUMDIUJI. Tidak memulai implementasi penjualan pada rilis ini.


## I. Konversi dengan hasil samping fleksibel — aktif PR34/schema0030

Prioritas langsung pengguna30November2026 menggantikan pekerjaan faktur barang untuk saat ini: hasil samping seperti bekatul tetap data SKU/formula, tidak ditanam dalam kode. Baseline aktif PR33/d8833a6/schema0029; cabang terisolasi fitur/konversi-hasil-samping-nov30 dari b045a56. Tidak mengulang migrasi/deploy29 atau mengubah histori. Root satu pemilik implementasi/rilis.

**Biaya bahan aktual menentukan total:** T adalah sumber bahan yang benar-benar dikonsumsi menurut FIFO/AVERAGE perusahaan ditambah biaya produksi aktual eksplisit. Harga master/harga jual, rencana dan massa tidak otomatis menentukan alokasi. Mekanisme irisan ini: tiap hasil samping mempunyai nilai biaya TOTAL eksplisit termasuk0, sedangkan hasil utama menerima T dikurangi semua nilai samping. Dasar pembagian sesuai kebijakan perusahaan wajib dicatat bila formula atau aktual punya hasil samping; UI memperlihatkan seluruh nilai sebelum satuSimpan. Mekanisme manual bukan penetapan kebijakan ekonomis tenant atau default nilai nol bagi bekatul. Nilai negatif, pecahan sen, sumside>T, qty0/nilai>0 dan blank ditolak; residualutama0 boleh secara matematis dan ditampilkan jelas.

**Semantik hasil:** semua SKU hasil samping formula wajib diputuskan tepat sekali pada aktual, termasuk deklarasi0qty/0biaya bila tidak dihasilkan. Null rencana tetap kosong/unknown, bukan0; baris tidak boleh hilang diam-diam. SKU aktual tambahan diperbolehkan, output unik termasuk terhadap SKU utama; bahan yang sama dengan hasil tetap sah. Barisformula SKU sama digabung pada isian aktual dalam satuan dasar dan rincian formula asli disimpan; unknown tetapunknown. Gross bahan tersedia sebelum sumber hasil baru tercipta; tidak ada produksi anak otomatis atau neraca massa universal.0/0 tetap tersimpan pada snapshot/payload tetapi tidak membuat peristiwa stok.

**Reuse dan kompatibilitas:** satu `_basis_konversi30` menampung logika pengelompokan bahan/biaya sumber dari29. `_snapshot_konversi29` tetap signature/OID/ACL/STABLE/definer/bahasa, wrapperlegacy=true memberi JSON29 persis dan guard lama. Quote30 memakai basis yang sama dan kindbiaya/posting_readyfalse tanpafingerprint; full preview saja dapat menghasilkan fingerprint. Store30/proof30 memvalidasi semua hasil; dua CHECK item diperluas sampai41, jenis tetap hasil sehingga `_generasi_biaya29` dan mesin jurnal dipakai tanpa duplikasi. Dispatcher trigger mempertahankan tailproof29, menerima marker30 yang dikenal dan menolak marker lain. Tabel tetap81/sekuens3; target registry27modul. Readerfloor30/flag0 setelah schema30; tidak rollbackreader29 atau restore29 di atas aktivitas baru.

**UX:** bahan/gudang lengkap menghasilkan subtotalT sebelum nilai samping lengkap, pada satu formulir yang sama. Alokasi belumlengkap tidak memberi fingerprint atau Simpan aktif. Kartu hasil utama/samping mempunyai satuan dan jumlah aktual; aksi Nyatakan tidak dihasilkan eksplisit mengisi0/0. Extras dapat ditambah/dihapus. Seluruh input dan basis dipertahankan pada gagal/stale; unknownSave memakai panel atas dan retry dengansuccessfulcontrols identik. Form lama tanpa marker tetap lewat API29, tidak otomatis dinaikkan. Tidak menambah draf/wizard atau aksi koreksi/Hapus yang belum tersedia.

**Penugasan awal (histori sebelum QA final):** accounting_inventory dan finance_hpp_sales28 selesai review/oracle terpisah; architecture_konversi29 menutup gapcoverage dan modeNULL source; backend_konversi29 menerima review awalSQL. ui_purchase_payment27 dan ux_konversi29 selesai rancangan visual/alur terpisah. qa_pg_purchase27 menjalankan fixturePG baru15484, bukan labwarisan15479. frontend_konversi29 dan appsec_konversi29 sedang reviewsource; QA browser/SRE akan mendapat kandidat commit setelah siap, belum disebutaktif. Rancangan/source tidak disamakan dengan PASSruntime. Tidak memindahkan instance chat lama.

**Bukti awal (belum gerbang final):** rawSQLdraftdd4034 dan coveragefinald4af212b compile/rollback/legacyJSONfpidentik lulus, registryfixture tetap29 dan tidak diadopsi menjadi30. Katalog30 independen identity/A/B sama783232d37f8c621d1bc3c3c3ce71ce0bd1c40ecda76723fa6ab99b73cdb24c2a. Dua publicSave30 awal: FIFO55rb+expense5rb→main45rb+side15rb; Average65rb+5rb→main55rb+side15rb; stokakhir135rb danutang130rb keduanya, satuheader/costDoc/3items.17unitbaru+20regresi29 danJSsyntax awalPASS. Belum installer resmi30/finalrestore/browser/runtime/konkurensi/gerbangrilis; belumpush/deploy. CI penuhNOTRUN.

**Standar performa lanjutan:** catat SHA/rute/role/tenant/ukuran-distribusi fixture, query/request+SQLplan dan p50/p95/p99/CPU/RAM/I/O/koneksi/lock serta klik→kerangka→data sesuai cakupan. Sasaran p95 baca sederhana<200ms representatif bila memungkinkan, bukan alasan mengurangi integritas. EXPLAINANALYZE/load test hanya fixtureterisolasi. Ukuran100rb/1juta/beberapajuta hanya bila relevan; metrik yang belum diukur ditandai. Bukti indeks BukuBesar600rb baris/20tenant terpisah masih hipotesis untuk role/RLSexact dan distribusi miring; bukan izin memasang indeks atau mengubah writer costing dalam irisan ini. Penjualan/HPP dan auditreport berada sesudah prioritas hasil samping pengguna.


### Penutupan I — aplikasi dan bukti rilis34

Rilis30November2026WIB exact `cd67f90714e3de797133b02a9f4f3126bf7441c2`, Railway `e1cd0a9f-f210-4b68-853d-3bd5152606f6` SUCCESS, schema0030/27modul/81tabel/3sequence.164unit/15berkas dantargeted46343273154SUCCESS; CI penuhNOTRUN, utangCIlama dipertahankan. Nativebrowser6ff dipertahankan; cd67 hanya memperbaiki label Kartu Stok menjadi Konversi · hasil, dibuktikan readonly1366/390 tanpaulangposting.

Peran yang benar-benar selesai pada tahap ini: accounting_inventory/finance_hpp_sales28 kontrak danoracle; accounting_konversi30_final menghitung receipt aktual independen; architecture_konversi29 reviewcoverage/modeNULL; backend_konversi29 sourceawal; frontend_konversi29/AppSec source6ff menutup pemulihan danreadiness; qa_pg_purchase27 fixture/installer/restore; qa_browser_konversi29 runtime42groups; ui_konversi30 visual danux_konversi30 alur/recovery terpisah; sre_konversi30 operator/fixtureprovenance danclosureactualhasil root-run. Root satu writer/operator/koordinator. UI/UX lama hanya desain; bukan klaim instance berpindah atau semua reviewer mengulang runtime. Peran pajak/stack tidak ditugaskan ulang karena cakupan/dependensi tidak berubah.

PG83cek RAW/10overlap nyata, officialinstaller7grup, populatedofficial30restore8grup (6dokumen/81tabel/3seq/data/metadata/ACL/RLS/6cutoff) PASS; RAWregistry29 dan officialregistry30 dipisah. Browser42assertiongroups;21scopePASS/2PARTIAL/4BELUM/1UNSUPPORTED tetap dicatat, bukan paritypenuh. Strict same-session503→status→retry303tanpaseconddoc, NoJS, realreadonly503/staleformula409, loader/staleresponse dan0/0/zero-valuedpositiveoutput/grossself lulus. Gagalharness yang disimpan tidak diubah menjadi bugproduk atau Save sukses diulang.

Operator penuhfdd3419f yang sama diuji before/after+8negative di fixture lalu dipakai hosted. Backup schema29 internal1.832.849B/SHA d0e375ff…f7e549+restorequarantinePASS; data81/sequence3/oldACLtetap; metadata2oldfn+2CHECK+7newfn/13ACL persisgolden, GL/AR/AP/stok9cutoffcocok. Migrasi0030sekaliCOMMITTED, UNFROZEN/override[]. Reader30flag0e1e27 danold33d883 telahREMOVED; aktif22flags1/92hash4c604/health200,60HTTPS/stagedpendingkosong. Minrollbackreader30/flagbaru0 atau fix-forward.

HostedCUA authenticatedread di DataContohA memverifikasi daftarKonversi danPengaturan: scaffold dulu, kontrol siap, metode belumdipilih. Metode dibiarkan dan tidak ada policyactivation/POST; tab TambahManufaktur pengguna dipertahankan. Posting hasil samping hosted BELUMDIUJI. Fixture adalah bukti tulis; Batal/retry tidak menciptakan transaksi tambahan.

Performa12sampelwarmroleB/AVERAGEfixturekecilemulasi: responsep50/p95/p99 1972,9/2179,2/2308,7ms, DOM2012,8/2216,3/2348,9ms; kerangkaGET312/326ms danform1729/1785ms di1366/390. UX menerima nonblocking/stale-safe namun latensi~2detik menjadi debt prioritasterukur selanjutnya. Tidak mengklaimRailway/SLO200ms atau skalabesar; CPU/I/O/SQLatribusi/distribusi100rb–jutaan belumdiukur. Indeks BukuBesar600rb dari uji terpisah tetap hipotesis sampai role/RLSexact dan baseline dibuktikan; tidak dipasang pada rilis ini.3P3 tersisa: wrappingRp/detailHP, panelhijaupartial, copyjeda menyebutformula berubah.

Penjualan/HPP, PadiFlow, WIP, eksekusi berjenjang otomatis, koreksi/Hapus konversi dan alokasi ekonomis otomatis belum termasuk. Peta kanonis REGISTRI-FITUR dipelihara, tidak dipetakan ulang. Bukti sanitasi/checksum/lingkup di bukti-konversi30.json dan CI-TERTUNDA.md.


## J. Faktur Penjualan Barang kredit + HPP — rilis PR35/schema0031

**Histori kontrak desain, sebelum implementasi:** mandat lanjutan setelah#34 memakai kandidat existing `fitur/penjualan-barang-nov29`, worktree penjualan29. Parserprototipefffde83 bersih dipertahankan; baseline#34docs250bcf3/appcd67 digabung pada2027d012 tanpa konflik. Tidak ada kandidat kedua, perubahan/userdata ditimpa, posting atau rilis31. Peta kanonis REGISTRI-FITUR dan checklist13kasus Penjualan/HPP yang telahdireview tetap dipakai; tidak memetakan ulang Kledo. Nomor0031 baru rencana sampai SQL/installerfinal ada; schemaaktif tetap0030.

**Kontrak yang dikunci:** tepat satuSKU stok milik perusahaan, satu gudang per faktur, BayarNanti/tanpaPPN, tanpa diskon/ongkir/termin/pembayaran/retur/PadiFlow. Barang telah diserahkan,kendali berpindah dan hak tagih tanpa syarat timbul pada tanggalfaktur yangsama—tanggal sendiri tidak membuktikan pengakuan. Jatuh tempo eksplisit wajib>=D agar tidak hilang dari aging; tidak defaultD diamdiam. Genericparser20baris tetapunwired; adapterposted/rute/writer menegakkan1SKU. Formulir satuSimpan, kerangka dulu, dampakinline, Batal/navigasi tidak membuatdraf.

**Akuntansi/biaya:** satu jurnalcanonical gabungan DrAR/CrPendapatan danDrHPP/CrPersediaan,4barisnormal/2bilaHPP0terbukti. Batasgabungandebit AR+HPP<=100000000000000sen, bukan hanya masing-masingkomponen. HPP0 atau harga jualdibawahHPP sah; janganmembuatbarisHPP0 atau mensyaratkanmarginpositif. Harga jual per satuaninput, HPP dari jumlahdasar dan sumber gudang memakai `_pakai_biaya29`/`_rencana_biaya29` aksi pakai; tidak menghitungulangformula/biayasamping atau menilaiulangG2. AR memakaihelper klasifikasipiutangexisting dan tidakmerangkapinventorycontrol per profil/historistok. Inventory/HPP dari profilaktif, revenueaktif/leaf/kredit; akuncontoh bukanhardcodebarumodul.

**Oracle desain (hasil eksekusi aktual pada penutupan di bawah):** hasildua konversiberurutan G1 4kg40rb lalu6kg90rb; G2 2kg80rb. JualG1 5kg100rb: FIFO HPP55rb/sisa75rb atauAVERAGE65rb/sisa65rb;G2tetap80rb; totalinventori155rb/145rb,AR+Revenue100rb,AP130rb/kastetap,margin45rb/35rb,D=K155rb/165rb. Race6kg satu pemenangHPP70rb/78rb,sisaG1 60rb/52rb. Mikro1source3mikro/1sen→3sales1mikroHPP0/1/0. Tidak ada PASSruntime31 dari oracletertulis.

**Batas modul/DB:** dokumenbarang postedimmutable terpisah dariFakturJasa, direncanakan3tabel nomor/header/item (84totalbilafinal), auditaktor/request/payload/snapshot/waktu diheader+jurnalcanonical. Branchpenjualan eksplisit pada generator/proofbiaya29 danCHECKmodul, appendviewsstokqty−q/nilai−HPP, identitas/globalnonce bersama. Writerjasa tidak menerima dokumenbarang. Readprojectionpenjualan/piutang haruspunyajenis+URLbenar dan aginggabungan; rekonsiliasi seluruhGLakunAR menampilkanbaseline/manualdifference, bukanhanyaeventmatch. KartuStok label/link/controlHPP ditambah. Reader31 sebagai successorgate30 walauflagbaru0, nofallbackbila31rusak; rollbackfloormin31/flag0setelahDDL.

**Kunci/proof:** freshREADCOMMITTED/RW,noXID/exclusivelocksebelumnya; authority→policyshared→request/replay/globalnonce→doc→advisorymasterterurut→warehouse/product/profilerow→customerrow→pair→journal→physical/number→header/item→costcounter. Snapshot/proofASOFphysicalordinal dancostordinal, saldo ledgerpersis sumberbiaya, periode/stock/date/company/role sah, fingerprintdihitungulang server. Semua mutasi atomik; receipt identik tetapdapatdibaca menurut hakaktual tanpa postinglagi.

**Histori penugasan tahapdesain (bukan status akhir):** accounting_konversi30_final akuntansi danfinance_hpp_penjualan31 hitungFraction/oracleterpisah; postgres_penjualan31 DB/migrasi/pemulihandesain; architecture_penjualan31 batasmodul/reuse/readprojection; ui_konversi30 visualspec danux_konversi30 alur/state terpisah. Enamreview tersebut selesai/diterima sebagai kontrakdesain,bukanruntime. Root satuwriter/operator/koordinator. Backend/frontend/AppSecsource,QA browser/PG danSRE31 belum ditugaskan pada sourcefinal yangbelumada; tidakmengklaimaktif atau instancepanellamapindah. TidakadaCIpenuh/push/deploy31.

Dasarpengakuanreview: IFRS15.31–38/105–108 (kendali/piutang) danIAS2 biaya stokterjual saat pendapatanterkait; rujukan primer https://standards.xrb.govt.nz/standards-navigator/nz-ifrs-15/ dan https://www.ifrs.org/issued-standards/list-of-standards/ias-2-inventories/ dibaca reviewer. Kontrak ini membatasi irisansintetis, bukanmenetapkan kebijakantransaksinyatasecaradiamdiam. Profilingpreview34p95fixture2,179detik disimpan sebagaiirisankemudian; tidakmengubahallocator/konversi dipekerjaan31.

### Penutupan J — hasil aktual PR35

Aplikasi `26a928e77d75d9d864b0613dfe9eed293e7e33e3` telah dipush dan aktif pada Railway `afc42f11-3a81-4be2-a152-9db292578e48`, schema0031/84tabel/28modul/3sequence. Kontrak di atas diimplementasikan melalui mesinbiaya29 dan canonicalposting existing, tanpa allocator baru. Rute barang terpisah dari Jasa; piutang gabungan punya URLjenis, seluruhGL akun kontrol historis tetap direkonsiliasi.

Oracle aktual: jual5kg100rb dariG1 menghasilkanFIFO55rb/sisa75rb atauAVERAGE65rb/sisa65rb;G2tetap80rb,AP130rb/kas tetap. NativebrowserA juga1kemasan5→5kg, harga100rb perkemasan, bukan perkg. PGmenguji race6kg satu pemenang70rb/78rb, mikroHPP0/1/0sen, rollback, replay,periode/otoritas dan isolasi. Bukti finance tidak dianggap merata untuk semua rasio/nonbaseAverage.

235tes terarah/24berkas dan remote46356065025 exact26 SUCCESS; **CI penuh NOT RUN**. PG119checks,installer9,restore/followupAR dan finalbrowserrestore8 diterima. Browser:21kelompokbisnis f4 dengan SQL/routesidentik26;3delta26 menutup RadioNodeList pada actual503;11readonly fullworker26. FAILf4 dipertahankan, bukan ditulis ulang PASS dan bukan penjualan finansial diulang26.

Penugasan aktual selesai: root pemilik implementasi/operator/Scrum; accounting_inventory akuntansi; finance_hpp_penjualan31 finance; postgres_penjualan31 DB; backend_penjualan31 backend; frontend_penjualan31 frontend; architecture_penjualan31 arsitektur; appsec_penjualan31 AppSec; ui_konversi30 UI dan ux_konversi30 UX terpisah; qa_pg_purchase27 dan qa_browser_konversi29 QAindependen; sre_konversi30 keandalan/rollback. Pajak/technology-stack tidak ditugaskan ulang karena tanpa perubahanPPN/dependensi.

Backup schema30 internal99c870…/restorequarantinePASS; migrasi31sekaliCOMMITTED;81data lama/3seq/ACL/goldenmetadata dan9cutoffs tetap. UNFROZEN, final98sourcehash/23flag/health200/65HTTPS sesuai,oldreaderREMOVED/pendingstagedkosong. Rollback minimum reader31 dengan flagpenjualan0 atau fix-forward. Labmiliktugas diarsipkan dan dihentikan; labwarisan15479 tidak disentuh.

Hosted authenticated list/form/scaffold PASS, **posting hosted belum diuji** karena metodeContohA belumdipilih dan barangeligible kosong; tidak menyetel kebijakan atau memakai data nyata. Fitur pembayaran/Koreksi/Hapus/Duplikat/retur fakturbarang dan tanggal kirim/faktur terpisah belum didukung. HPfisik/Safari/VoiceOver/skala besar belum diuji; P3unitratio/copy/recoveryformat dicatat. Matriks13kasus beserta batas tiapkasus: [bukti-penjualan31.json](bukti-penjualan31.json).

Profiling berikutnya tetap terpisah: Konversi34 pin cd67/schema30 pada PGnative; pisahkan historiSKU lain/terlibat,FIFO/AVERAGE,partial/full, antre koneksi/otorisasi/nestedSQL/render. Ukuran lama emulasi bukan bukti penyebab atau hasil Railway. Tidak ada indeks/perubahanwriter dalam rilis ini.

## K. Batch/lot, usul produksi PadiFlow dan simulasi — kontrak berikutnya

30 November 2026. **Kebutuhan pengguna dan hasil review baca-saja; belum diimplementasikan atau diuji sebagai integrasi.** Manufaktur standar Lajur tetap mandiri. Irisan aplikasi yang sedang ditangani adalah performa pratinjau Konversi; bagian ini tidak mengaktifkan integrasi atau mengubah metode biaya.

### Permintaan pengguna dan batas yang telah dijelaskan

- Formula fleksibel berjenjang dan circular, termasuk produk jadi yang dipakai kembali sebagai bahan. Tidak ada batas jenjang tetap dalam struktur formula; setiap Konversi sekarang tetap satu tahap, tidak memproduksi seluruh komponen secara rekursif. Bahan bruto harus sudah tersedia sebelum hasil tahap itu dibuat.
- Bahan Konversi kelak dipilih dari satu atau beberapa batch/lot, dengan asal pembelian atau produksi, jumlah tersedia, kuantitas yang dipakai dan dasar biayanya. **Pilihan lot fisik manual belum tersedia**; Lajur sekarang memakai alokasi sumber finansial FIFO/AVERAGE menurut kebijakan perusahaan.
- Setelah produksi PadiFlow selesai dan jumlah terkonfirmasi, bahan dan seluruh hasil otomatis masuk ke verifikasi Lajur tanpa pengetikan ulang. Harga berasal dari Lajur; dasar nilai hasil samping ditetapkan saat verifikasi untuk menghitung nilai hasil utama/HPP.
- Tambahkan simulasi keuntungan pada verifikasi tersebut. Mesin simulasi dapat dipakai ulang pada pratinjau Konversi standar tanpa menunggu PadiFlow. Simulasi tidak mengubah stok/jurnal dan bukan persetujuan pembukuan.

### Sumber PadiFlow yang benar-benar dipelajari

Repo `hadimulyautama/penggilingan-beras`, source live `027a027f07a601c01ab7731d31bbbda00412c373`, deployment `c596c9a4-ea63-4cdc-9d62-a6b09b289e6e` SUCCESS diperiksa melalui metadata Railway baca-saja. Kode ditinjau dari Git object commit itu. Checkout produksi mempunyai banyak pekerjaan pengguna yang belum tersimpan dalam commit; tidak diubah dan tidak dianggap sebagai versi live. Manifest website 13 November juga tidak dipakai sebagai status aplikasi sekarang.

Pengguna mengizinkan membaca riwayat proses. Pemeriksaan browser resmi mencakup pengeringan, penggilingan dan penyosohan, tab bahan/hasil, pemilik, tambahan/sisa silo serta catatan asal pengemasan otomatis. Hanya tab kajian sendiri yang dibuat dan ditutup; tidak ada Simpan, konfirmasi, koreksi, Hapus, cetak atau ekspor. Nama, identitas transaksi, bobot dan data operasional nyata tidak disalin ke dokumen ini. Harga item yang belum dikonfirmasi tetap **unknown**, tidak dianggap nol.

Review arsitektur independen `architecture_padiflow_contract` dan finance/HPP `finance_hpp_penjualan31` selesai; hasil ini bukan QA integrasi. Temuan spesifik source live:

| Area | Batas kontrak sekarang dan kebutuhan berikutnya |
|---|---|
| Selesai pengeringan | Penutupan/pendinginan tidak menetapkan bobot kering aktual. `drying.py:1060–1143` dan `bobot_pengeringan.py:29–98` memisahkan penyelesaian dari timbang aktual terkonfirmasi. Estimasi tidak boleh dibukukan sebagai kuantitas final. |
| Konsumsi penggilingan | Gunakan `MillingProcessSource.berat_terpakai_kg`, dengan sisa/tambahan dan sumber yang sah. Jumlah awal silo bukan otomatis seluruh bahan yang terpakai. Satu lot dapat mencampur beberapa batch pembelian; pembagian konsumsi antar batch tidak ditebak. |
| Hasil final | `finish_milling` terpisah dari verifikasi output dan finalisasi bobot; hasil selesai masih dapat dikoreksi. Penyosohan mempunyai konfirmasi akhir sesudah sisa diketahui dan hasil tercatat. Snapshot/revisi final harus eksplisit. |
| Kepemilikan | `jasa.pemilik_hasil` mempertahankan bekatul proses jasa sebagai milik pelanggan sampai perpindahan eksplisit. Pemilik proses saja tidak cukup untuk semua output; jangan mengkapitalisasi barang pelanggan. |
| API bersama | `GET /internal/produksi/proses` adalah proyeksi mutable, bukan outbox kejadian berversi. Penutupan mengganti hasil tetapi dapat mempertahankan bahan awal; verifikasi output dapat memperbarui canonical tanpa memperbarui proyeksi. Ada batas100/urutan waktu mulai, tanpa cursor perubahan, dan kuantitas float. API saat ini belum cukup sebagai pemicu posting finansial. |
| Harga/HPP | Source menghapus penetapan harga samping dan HPP/simulasi dari Produksi sejak28September. Model/kolom harga legacy untuk histori tidak menjadi harga terkini yang dipelihara. Lajur mengelola verifikasi biaya yang baru. |
| Beberapa hasil/pengemasan | Output meliputi beberapa grade beras serta hasil samping/rework/susut. Catatan pengemasan turunan harus ditautkan agar hasil proses dan barang yang dikemas tidak menambah stok dua kali. |

### Kontrak integrasi minimum, belum aktif

`PadiFlow final terkonfirmasi → kejadian immutable berversi → inbox Lajur menunggu penilaian → verifikasi biaya/nilai → posting atomik dan receipt`.

Kejadian perlu identitas produsen/perusahaan/proses/revisi, waktu efektif, konsumsi aktual per sumber/lot dan satuan, kepastian ukur, semua output dan pemiliknya, lokasi, referensi asal serta tautan koreksi. Pengaitan produsen ke perusahaan harus sah; company_id payload tidak menjadi otoritas. Kuantitas dikirim sebagai desimal eksak, bukan float untuk dasar biaya. Evaluasi reuse mesin peristiwa existing; jangan menyebut sudah ada outbox produksi final.

Kiriman ulang memakai kunci tetap dan fingerprint payload, mengembalikan receipt yang sama tanpa stok/jurnal ganda. Revisi asal membatalkan persetujuan yang masih menunggu; transaksi yang sudah posted memakai koreksi berjejak dengan penjaga periode/hilir, tidak overwrite atau membatalkan transaksi hilir otomatis. Tidak ada panggilan API internal menggunakan rahasia atau akses baru dalam studi ini.

Saat harga belum lengkap, rancangan memerlukan kuantitas operasional berstatus **menunggu penilaian** dan reservasi bahan agar tidak dikonsumsi dua kali. Mesin buku existing masih mengikat kuantitas/nilai/jurnal secara atomik. Jangan membuat posting biaya0 untuk harga unknown. Bila kuantitas buku harus langsung bergerak sebelum penilaian, kontrak persediaan belum bernilai/WIP dan penyelesaiannya perlu diputuskan tersendiri.

Lot fisik, biaya batch teridentifikasi dan nilai buku persediaan adalah tiga konsep terpisah. Pemilihan lot tidak diam-diam mengganti kebijakan FIFO/AVERAGE yang telah aktif. Biaya spesifik batch untuk nilai buku memerlukan kontrak kebijakan dan dasar identifikasi yang sah; tidak dipilih per transaksi melalui override. Stok peralihan tidak diberi riwayat lot/pembelian rekaan. Transfer menjaga identitas lot dan jejak nilainya; rework mengonsumsi lot lama sebelum menghasilkan lot baru.

### Oracle simulasi independen, seluruh angka fiktif

Pisahkan **V**, nilai yang dialokasikan ke persediaan hasil samping, dari **harga jual estimasi**. Total biaya T adalah biaya bahan terpakai dan biaya produksi aktual yang diterima. Nilai persediaan utama = T−V; nilai persediaan samping = V. Perkiraan laba kotor seluruh proses = seluruh perkiraan pendapatan−T.

| Komponen contoh | Nilai |
|---|---:|
| T | Rp1.000.000 |
| Beras100kg × Rp12.000/kg | Rp1.200.000 |
| Hasil samping20kg × Rp5.000/kg | Rp100.000 |
| Perkiraan pendapatan seluruh hasil | Rp1.300.000 |
| Perkiraan laba kotor proses | Rp300.000; margin23,0769% |
| Biaya jual opsional | Rp40.000 |
| Kontribusi setelah biaya jual yang dipilih | Rp260.000; bukan laba bersih |

Dengan V80rb, biaya persediaan utama920rb atau9.200/kg. Margin utama280rb dan samping20rb tetap menghasilkan total300rb. Mengubah V menjadi100rb mengubah pembagian biaya/margin per hasil, tetapi tidak mengubah total300rb. Jangan menjumlahkan margin utama dengan pendapatan samping tanpa mengurangi biaya V.

Harga impas beras seluruh proses = `(T + biaya jual terpilih − perkiraan pendapatan samping) / jumlah beras`: contoh9.000/kg sebelum biaya jual atau9.400/kg sesudah40rb. Harga impas ini berbeda makna dari biaya persediaan utama perkg.

Harga unknown pada hasil berkuantitas positif membuat total laba/margin belum siap; tampilkan subtotal yang diketahui. Nol eksplisit sah dan dibedakan dari unknown. T unknown menahan perhitungan; kerugian tetap ditampilkan. Jumlah beras0 tidak dibagi; V<0 atauV>T menahan kesiapan alokasi/posting. Gunakan kuantitas enam desimal/rasio eksak, uang minor dan pembulatan sekali per nilai keluaran, bukan membulatkan biaya perkg lebih dahulu. Beberapa grade beras dapat menghasilkan simulasi laba total, tetapi biaya/margin pergrade menunggu dasar pembagian residual utama yang direview; grade lain tidak otomatis dilabel hasil samping. Perubahan snapshot/revisi produksi membatalkan kutipan lama.

### Backlog performa Faktur Barang — sumbu terpisah

Catat biaya COMMIT (termasuk pemeriksaan deferred), durasi menahan transaksi/lock, waktu menunggu lock dengan overlap nyata, serta skala/kontensi nomor faktur per perusahaan/tahun. Uji bersama dimensi histori SKU, tetapi jangan menyamakan penghematan query pratinjau dengan waktu Simpan atau skalabilitas penomoran. Tidak ada pengukuran writer atau perubahan lock/nomor pada irisan pratinjau ini.
## L. Rilis36 — satu evaluasi pratinjau Konversi

Aktif `f01e9ff`/Railway `42705fd1-7767-473e-b274-26867defe65a`, schema0031 tetap. Query pratinjau lengkap memakai MATERIALIZED agar snapshot dan fingerprint berbagi satu evaluasi baca-saja. Writer tetap mengambil snapshot baru di bawah lock; kutipan pratinjau tidak menjadi otoritas posting. Partial, valuasi, periode, hak dan isolasi tidak berubah.

Targeted149 dan QA independen lulus terlingkup. Baseline native schema31 memisahkan histori tidak terkait/terlibat, SQL, koneksi, HTTP, DOM serta debounce. Eksperimen SQL39–43% tidak diubah menjadi klaim HTTP dua kali; matched HTTP n7/path menunjukkan penghematan median berpasangan sekitar14ms FIFO/9ms rata-rata. Lihat bukti-performa-konversi31.json untuk versi, sertifikat, hasil tulis sintetis, resource cleanup dan batas yang belum diukur. Tidak ada transaksi Beta nyata atau migrasi pada irisan ini. CI penuh tidak dijalankan.

Berikutnya: simulator opsional pada Konversi standar, mengikuti oracle bagianK; setelah itu fondasi lot/inbox PadiFlow menurut dependensi. Kontrol simulasi harus terpisah dari form/transport keuangan: mengetik/Enter/reset simulasi tidak mengirim posting, menghapus fingerprint atau menonaktifkan Simpan Konversi yang sah. Snapshot keuangan berubah membatalkan simulasi lama; harga terikat SKU+satuan, bukan nomor baris. Harga jual estimasi berbeda dari alokasi biaya samping. T biaya buku terverifikasi berbeda dari skenario harga belum dikonfirmasi; skenario tidak mengaktifkan Simpan keuangan.

## M. Rilis37 — Simulasi keuntungan Konversi aktif

Runtime aktual `b191de5`, deployment `652d5200-6a6e-42a9-8f63-a442e99ad610`, SUCCESS. Kode approved b913 dan actual b191 identik pada 99 berkas/hash95155; hanya empat dokumen yang berbeda. Pin konfigurasi b913 berbeda dari SHA runtime, dengan penyebab belum diketahui. Assertion exact b913 gagal dan dipertahankan. SRE menerima isi aplikasi/runtime secara terlingkup. Dokumentasi sesudah deploy berada di branch terpisah dan branch aplikasi dibekukan.

Schema0031, writer, SQL dan 23 flag tetap. Health200, 65 HTTPS dan hash kode runtime lulus. Rollback deployment42705/appf01 tersedia, tidak dieksekusi. Bukti dan batas lengkap ada di `bukti-simulasi-keuntungan.json`.

Panel opsional menggunakan biaya T dari pratinjau lengkap yang valid, jumlah/harga per satuan dasar, serta pendapatan seluruh hasil dikurangi T. Alokasi V terpisah dari harga jual. Biaya jual pilihan menghasilkan kontribusi, bukan laba bersih. Harga impas adalah perkiraan yang dibulatkan; nilai negatif diberi penjelasan. Harga kosong, nol, rugi dan pratinjau usang dibedakan.

FormData, transport dan fingerprint keuangan tetap terisolasi. Skenario hanya hidup dalam halaman dan tidak menambah langkah wajib. Satu Konversi sintetis dengan harga simulasi belum diisi berhasil disimpan303 dan direkonsiliasi; business POST hosted tidak dijalankan.

Cara mencoba: segarkan Beta → Manufaktur → Konversi Produk → Tambah/pilih formula → isi jumlah aktual/gudang dan Hitung dampak → buka **Simulasi keuntungan (opsional)**. Masukkan perkiraan harga jual per satuan dasar tiap hasil. Biaya proses dibaca dari pratinjau. Panel tidak mengganti alokasi biaya samping dan tidak membuat jurnal pendapatan.

Contoh fiktif, bukan tarif atau kebijakan perusahaan: hasil utama 600 kg × Rp15.000/kg, biaya proses penuh Rp8.600.000, tanpa biaya jual tambahan/pajak. Pendapatan samping dihitung dari jumlah aktual × harga jual skenario, terpisah dari V.

| Pendapatan samping skenario | Laba kotor proses | Margin | Perkiraan impas utama per kg |
|---|---:|---:|---:|
| Rp250.000 | Rp650.000 | 7,03% | Rp13.916,67 |
| Rp0 eksplisit | Rp400.000 | 4,44% | Rp14.333,33 |
| Harga kosong pada hasil berjumlah positif | Belum diketahui | Belum diketahui | Belum diketahui |

Batas pertama: biaya diketahui tetapi alokasi belum sah belum menyediakan DTO hasil lengkap untuk simulator; panel menunggu full quote. Skenario belum disimpan, pemilihan lot fisik/manual belum tersedia, dan PadiFlow belum diintegrasikan. Riwayat PadiFlow yang diizinkan telah dipelajari baca-saja pada bagianK; harga belum dikonfirmasi tidak dijadikan biaya nol. BFCache asli/Safari/HP fisik/hosted POST belum diuji; recovery COMPONENT berlabel sintetis. P3 nonblocking: caption pendapatan per hasil dan pemisah ribuan pada margin ekstrem.

## Penelusuran Biaya Bahan — rilis42, 2 Desember 2026

Irisan baca-saja sebelum pemilihan lot fisik: detail Konversi membuka sumber finansial dari snapshot yang benar-benar diposting. Jumlah dasar dan nilai alokasi tersimpan menjadi acuan; biaya per satuan memakai rasional eksak, HALF_UP enam desimal dan tanda ≈ bila dibulatkan. Angka per satuan tidak digunakan kembali untuk menghitung total buku. FIFO menunjuk sumber finansial, AVERAGE menunjuk pool; dokumen terakhir pool bukan seluruh provenance pembelian. Umur biaya transfer bukan tanggal dokumen transfer. Saldo peralihan tidak diberi asal pembelian rekaan.

Tidak ada perubahan metode, stok, jurnal, snapshot/fingerprint, writer, skema atau integrasi PadiFlow. Lot fisik manual, specific identification dan penelusuran rekursif transfer/pool tetap backlog terpisah. Rilis42 exact4791eca sudah tayang dan terverifikasi Railway/runtime/HTTPS. Targeted238/21 dan QA terlingkup lulus; browser DB/RLS ac729 dibedakan dari finalCSS4791. Full CI dan hosted setelah login belum diuji. Bukti/batas di bukti-telusur-biaya-bahan.json dan CI-TERTUNDA.md.


## O. Kandidat Ubah/Hapus Konversi — 2 Desember 2026

Baseline Beta42 aplikasi4791eca/schema0032. Kontrak/implementasi e3c4e1b, guard fail-closed40e52, perbaikan form88cb, delta presentasi893c2d0. Belum deploy pada checkpoint ini. Tabel operasi immutable menyimpan inverse dan tautan pengganti; reuse balik_jurnal_berjejak, _rencana_balik_biaya29 dan tail writer30 sesudah union locks. Tidak ada allocator/valuasi baru. Ubah aktual dan Hapus memakai satu transaksi; jurnal sumber tidak ditimpa. Dokumen lama29 dan30 terbukti dapat dikoreksi/dihapus pada fixture installer setelah migrasi.

Oracle independen: bahan4kg/Rp400+6kg/Rp900; V1 pakai5kg/proses100/samping50 → utama600FIFO/700AVG. Ubah6kg/proses120/samping80 → utama740/820; ubah alokasi samping100 → utama720/800. Hapus leaf mengembalikan bahan10kg/Rp1.300, hasil dan biaya proses neto0. HPP penjualan/integrasi PadiFlow/lot fisik tidak termasuk.

QA browser normal A1366/B390 menguji Batal, dua Ubah, Hapus (6POST303), status/history/trace/kartu; delta893 hanya GET/preview/Batal0store,57tabel bisnis per tenant identik. QA PG independen membuktikan overlap nyata edit–edit/edit–Hapus, replay/nonce, kegagalan akhir dan counter rollback, RLS/periode/peran, self dengan jurnalNULL, dan sumber qtypositif/nilai0 yang sudah dipakai. UI dan UX menerima delta setelah rincian saldo pemulihan dilipat/berkonteks, parent di header dan Hapus merah. Bukti mentah gagal instrumen tetap dipertahankan; Card global hash yang berubah direkonsiliasi dengan writer QA lain pada namespace terpisah.

Batas: seluruh aktivitas lanjutan pada pasangan masih menahan koreksi; versi formula berbeda belum didukung; header tanggal/gudang/main tetap. Reader42 tidak kompatibel sesudah33, sehingga rollback rutin reader33/flag0 atau fix-forward. Pemulihan fixture bukan ukuran kapasitas/durasi Beta. Tidak ada full CI, transaksi Beta nyata atau klaim hosted setelah login baru.
