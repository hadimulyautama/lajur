# Cakupan daftar HP #70

Dokumen ini menjadi matriks cakupan sumber yang dapat dilengkapi per domain oleh pemilik rilis. Baseline asal adalah Beta #69 `bfffc6795ec765c08cb9ef2599b6673df7c5820a`. Entri di bawah mencatat kandidat sumber #70, **bukan pernyataan sudah tayang**.

<!-- BEGIN DOMAIN MASTER / frontend_daftar_master70 -->
## Domain master, jadwal dan audit

Pemilik implementasi/rilis: **root / Tim 1**. Pelaksana bagian ini: `frontend_daftar_master70`. Bagian lain—Biaya transaksi, Penjualan, Pembelian, Persediaan transaksi dan laporan—dilengkapi oleh root atau agen pemiliknya; tabel ini tidak mengklaim cakupan mereka.

Arti status:

- **IMPLEMENTASI SUMBER**: renderer telah memakai pola kartu HP atau hook daftar rekaman satu kolom. Perubahan ini belum menjadi bukti browser, PostgreSQL atau deployment.
- **BELUM DIUJI BROWSER/FIXTURE**: agen ini belum memeriksa halaman melalui aplikasi yang terhubung ke fixture PostgreSQL. Status ini **tidak berarti fixture kosong**. Jumlah data fixture aktual belum ditetapkan oleh bagian ini.
- **KOSONG UNIT LULUS**: renderer diuji dengan koleksi kosong secara sintetis di unit. Ini membuktikan pesan kosong/memuat renderer, bukan isi database atau hasil uji browser.

Untuk seluruh baris di bawah, bukti browser/fixture aktual oleh agen ini adalah **BELUM DIUJI BROWSER/FIXTURE**. Root harus menambahkan receipt browser/fixture exact atau tanda *kosong pada fixture aktual* setelah benar-benar membuka dan mengamati alurnya; jangan mengganti kedua keadaan itu satu sama lain.

### Bukti tes yang dipakai

| Kode | Bukti | Hasil dan batas |
|---|---|---|
| M-A | [test_master_cards70.py](../../tests/test_master_cards70.py) | **12 tes baru lulus**; putaran bersama regresi terkait **104 tes lulus**. Memeriksa renderer master/jadwal/jurnal, kontrol asli satu kali, tautan, identitas stabil, 10 kartu dari jendela 11 hasil dan pengecualian sentinel. Tidak ada DB/browser. |
| M-B | [test_grup_cards70_delta.py](../../tests/test_grup_cards70_delta.py) | **5 tes delta lulus**. Grup Kontak, form Ubah/Hapus asli, placeholder, jendela server dan kedekatan pager. Tidak ada DB/browser. |
| M-C | [test_master_audit70.py](../../tests/test_master_audit70.py) | **10 tes baru lulus**; putaran bersama regresi terkait **141 tes lulus**. Memeriksa seluruh field audit, tautan, kunci kejadian/versi, snapshot tidak dimutasi, dan DTO lama tanpa ID. Tidak ada DB/browser. |
| R | Regresi renderer terkait | `test_produk_stream`, `test_manufaktur_stream`, `test_pajak_stream`, `test_jurnal_umum`, `test_jurnal_berulang_forms`, `test_biaya_dimuka_forms`, `test_biaya_dimuka_koreksi`, `test_biaya_dimuka_penanggung`, `test_persediaan`, `test_biaya_berulang58_tampilan`, `test_list_paging` sesuai putaran M-A/M-C. Ini pemeriksaan terarah; **bukan CI penuh**. |

Jumlah putaran 104 dan 141 mengandung tes yang saling beririsan; **jangan dijumlahkan menjadi jumlah tes unik**.

### Daftar utama

| Rute / jenis daftar | Tingkat | Renderer | Status implementasi sumber | Makna kartu dan kontrol yang dipertahankan | Bukti unit / keadaan kosong |
|---|---|---|---|---|---|
| `/produk` — katalog produk | Utama | `produk_web.listing`, `master_table` | IMPLEMENTASI SUMBER | Nama, SKU, jenis, satuan, status dan harga jual/beli yang memang tersedia. Tautan detail asli. Tidak diberi tanggal transaksi atau total faktur palsu. | M-A produk; **KOSONG UNIT LULUS** dan placeholder memuat berbeda. |
| `/produk/satuan` — satuan | Utama | `produk_web.unit_page`, `master_table` | IMPLEMENTASI SUMBER | Nama/kode, kelompok dan Baku/Per produk. Kartu baca-saja dengan kunci satuan; tidak membuat halaman detail yang tidak ada. | M-A satuan; **KOSONG UNIT LULUS** dan placeholder berbeda. |
| `/akun` — akun dan subakun | Utama | `web.daftar_akun`, hanya HTML dalam `load` | IMPLEMENTASI SUMBER | Nama/kode, kategori, saldo normal, induk dan status. Aksi **Ubah/Buku Besar asli tetap satu**, di luar kartu; tidak menambahkan nilai saldo hasil tebakan. | M-A Akun melalui renderer aplikasi dengan koneksi tiruan; tidak ada query DB yang dijalankan. Keadaan kosong DB aktual belum diperiksa. |
| `/kontak` — kontak | Utama | `kontak_web.listing` | IMPLEMENTASI SUMBER | Nama, tipe, organisasi/grup/email/telepon dan status. Checkbox massal asli tetap satu, terikat pada form asli dan tidak berada dalam tautan kartu. Kontrol kolom desktop dipertahankan. | M-A Kontak dan kontrol unik. Keadaan kosong aktual belum diperiksa. |
| `/kontak/grup` — grup kontak | Utama | `kontak_web.daftar_grup`, hanya `layout` dan HTML hasil `load` | IMPLEMENTASI SUMBER, delta B | Nama dan jumlah kontak; kunci UUID grup. Form Ubah asli satu; grup kosong tetap mempunyai form Hapus asli satu. Tidak membuat tautan detail palsu. | M-B: 5 tes; **KOSONG UNIT LULUS**, memuat tanpa query, pager/jendela 10+1 lulus. |
| `/pajak` — katalog PPN | Utama | `pajak_web.listing` | IMPLEMENTASI SUMBER | Nama/kode, arah, status, perlakuan dan awal versi terbaru. Tidak mengarang tarif atau nominal transaksi. | M-A PPN, R stream; **KOSONG UNIT LULUS** dan placeholder berbeda. |
| `/persediaan/gudang` — gudang | Utama | `persediaan_web.listing`, cabang gudang | IMPLEMENTASI SUMBER | Nama/kode, lokasi fisik dan status. Tidak menyamakan label lokasi dengan mutasi stok. | M-A gudang; **KOSONG UNIT LULUS** dan placeholder berbeda. |
| `/persediaan/barang` — profil persediaan | Utama | `persediaan_web.listing`, cabang barang | IMPLEMENTASI SUMBER | Nama/SKU/satuan, akun aset/HPP, status serta peringatan pemetaan/produk diarsipkan. Bukan nilai stok atau HPP penjualan hasil hitung baru. | M-A profil dan peringatan; keadaan kosong DB aktual belum diperiksa. |
| `/manufaktur` — produk/formula manufaktur | Utama | `manufaktur_web.listing` | IMPLEMENTASI SUMBER | Nama/SKU, satuan hasil, versi formula dan status; tautan detail asli. Tidak mengubah formula atau menjalankan konversi. | M-A formula, R stream; **KOSONG UNIT LULUS** dan placeholder berbeda. |
| `/jurnal-manual` — jurnal manual/draf lama | Utama | `jurnal_umum_tampilan.listing(general=False)` | IMPLEMENTASI SUMBER | Nomor, referensi, tanggal dan status; nominal berlabel **Total debit jurnal**. Rute manual/draf lama asli. | M-A jurnal dan R jurnal; sentinel/paging melalui R. Tidak ada klaim bahwa draf sudah membukukan saldo. |
| `/jurnal-umum` — seluruh jurnal kanonik | Utama | `jurnal_umum_tampilan.listing(general=True)` | IMPLEMENTASI SUMBER | Nomor/referensi/tanggal/status serta total debit; tautan `/jurnal/{id}` asli. Tidak menambah aksi Ubah/Hapus pada daftar umum. Urutan posting server dipertahankan. | M-A dan R list paging membuktikan 20 identitas unik, sentinel tidak dirender dan kontrak LIMIT/OFFSET tetap. |
| `/biaya/berulang` — jadwal Biaya | Utama | `biaya_berulang58_tampilan._table`, `list_panel` | IMPLEMENTASI SUMBER | Nomor/keterangan, **nominal isian**, interval, pelaksanaan berikut/terakhir, status dan kesiapan pelaksana. Nominal isian tidak dipromosikan menjadi jaminan utang bruto. | M-A jadwal, R tampilan58; pesan kosong/memuat tetap berbeda, satu tabel/body dan pager terikat. |
| `/jurnal-umum/berulang` — jadwal jurnal | Utama | `jurnal_berulang_tampilan.listing` | IMPLEMENTASI SUMBER | Nomor/referensi, total debit per kejadian, interval, berikutnya/akhir dan status. Bukan transaksi sudah terjadi. | M-A jadwal jurnal, R forms. Tidak dikelompokkan sebagai bulan faktur. |
| `/biaya-dibayar-di-muka` — dokumen/jadwal prepayment | Utama | `biaya_dimuka_tampilan.listing` | IMPLEMENTASI SUMBER | Nomor/referensi, **sisa aset dokumen**, nilai neto, sudah diakui, berikutnya dan status. Nilai tetap bersumber dari state yang disediakan pembaca. | M-A prepayment, R forms. Keadaan kosong aktual belum diperiksa. |

Tidak ada pengelompokan bulan buatan pada master atau jadwal. Jurnal tetap mengikuti urutan server yang sudah ada; renderer tidak menyortir ulang tanggal transaksi agar terlihat berkelompok.

### Riwayat, rencana dan audit pada detail

`{id}` menyatakan identitas dokumen/master yang benar-benar ada pada route. Kunci rekaman di bawah disimpan sebagai atribut DOM, bukan tautan atau nomor dokumen baru yang ditampilkan kepada staf.

| Rute / jenis daftar | Tingkat | Renderer | Status implementasi sumber | Identitas / field yang dipertahankan | Bukti unit / batas |
|---|---|---|---|---|---|
| `/pajak/{id}` — versi PPN | Sekunder | `pajak_web.history` | IMPLEMENTASI SUMBER | Semua 5 kolom, masa berlaku, perlakuan, tarif, metode/faktor, akun dan rujukan asli. Kunci versi alami `(pajak_id, mulai)`; unik per perusahaan pada SQL0006. Tidak memakai posisi/href sebagai ID. | M-C versi berbeda tetap berbeda; sumber/pasal escaped; placeholder **memuat unit lulus**. |
| `/persediaan/gudang/{id}` — audit konfigurasi gudang | Sekunder | `persediaan_web.editor`, hanya `audit_html` | IMPLEMENTASI SUMBER | Revisi, waktu dan seluruh snapshot konfigurasi. Kunci gudang+revisi. Form editor dan query tidak diubah. | M-C snapshot lama/baru tetap ada; form asli satu. R persediaan. |
| `/persediaan/barang/{id}` — audit profil | Sekunder | `persediaan_web.editor`, hanya `audit_html` | IMPLEMENTASI SUMBER | Revisi/waktu, akun persediaan/HPP dan status tersimpan. Kunci produk+revisi. Tidak menghitung ulang histori stok. | M-C pola audit bersama dan R persediaan; cabang profil belum dibuktikan browser. |
| `/manufaktur/{id}` — versi formula | Sekunder | `manufaktur_web.history` | IMPLEMENTASI SUMBER, hook minimal UL | Tautan versi dan waktu asli; kunci produk+revisi. Satu daftar satu kolom, pager tetap. | M-C formula dan tautan; query/urutan tetap. |
| `/jurnal-manual/{id}` — riwayat versi jurnal | Sekunder | `jurnal_umum_tampilan.detail`, hanya OL riwayat | IMPLEMENTASI SUMBER, hook minimal OL | Versi, aksi, nomor, jurnal dan pembalik asli; kunci akar+versi. Dua versi yang menunjuk jurnal yang sama tidak digabung berdasarkan href. | M-C versi/tautan; R jurnal. Aksi bisnis detail tidak diubah. |
| `/jurnal-umum/berulang/{id}` — pelaksanaan | Sekunder | `jurnal_berulang_tampilan.detail`, OL pelaksanaan | IMPLEMENTASI SUMBER, hook minimal OL | Tanggal, ordinal, hasil/alasan, audit dan tautan jurnal. Kunci UUID kejadian asli, termasuk dua percobaan berbeda pada ordinal yang sama. | M-C percobaan/ID; R forms. Pager `page` tetap. |
| `/jurnal-umum/berulang/{id}` — perubahan jadwal | Sekunder | `jurnal_berulang_tampilan.detail`, OL perubahan | IMPLEMENTASI SUMBER, hook minimal OL | Versi, aksi, nilai per kejadian, aktor dan waktu asli. Kunci akar+versi. | M-C versi; R forms. Pager `versi_page` tetap. |
| `/biaya/berulang/{id}` — pelaksanaan | Sekunder | `biaya_berulang58_tampilan._events`, `detail_panel` | IMPLEMENTASI SUMBER, hook minimal OL | Kejadian/tanggal, hasil/alasan, waktu Sistem, Biaya hasil dan jurnal asli. Kunci UUID receipt asli; tidak berdasarkan tautan Biaya. | M-C dua receipt tidak bergabung; R tampilan58 termasuk escaping/tautan. Pager `page` tetap. |
| `/biaya/berulang/{id}` — perubahan jadwal | Sekunder | `biaya_berulang58_tampilan._versions`, `detail_panel` | IMPLEMENTASI SUMBER, hook minimal OL | Versi, aksi, referensi, waktu dan aktor. Kunci UUID versi jadwal asli. | M-C versi; R tampilan58. Pager `versi_page` tetap. |
| `/biaya-dibayar-di-muka/{id}` — rencana pengakuan berikut | Sekunder, rencana | `biaya_dimuka_tampilan.detail`, tabel rencana | IMPLEMENTASI SUMBER | Bulan, tanggal, rencana beban dan sisa rencana dari `plan.preview()` asli. Kunci versi dokumen+ordinal. Tetap berlabel **belum dibukukan**, bukan kejadian aktual. | M-C membuktikan panggilan plan sekali dan input tidak berubah. Rencana finite existing; bukan pengambilan seluruh histori DB. |
| `/biaya-dibayar-di-muka/{id}` — pengakuan aktual | Sekunder | `biaya_dimuka_tampilan.detail`, tabel pengakuan | IMPLEMENTASI SUMBER | Ordinal/tanggal, nilai, hasil, audit, jurnal asal/pengganti/pembalik. Kunci UUID kejadian asli. | M-C semua field/tautan dan kunci; R koreksi. Pager `pengakuan_page` tetap. |
| `/biaya-dibayar-di-muka/{id}` — versi dokumen | Sekunder | `biaya_dimuka_tampilan.detail`, tabel versi | IMPLEMENTASI SUMBER | Versi, aksi, pelaku/waktu, nilai serta jurnal pembayaran/pembalik asli. Kunci akar+versi. | M-C versi berbagi href tetap terpisah. Pager `versi_page` tetap. |
| `/biaya-dibayar-di-muka/{id}` — administrasi penanggung jawab terdahulu | Sekunder, audit legacy | `biaya_dimuka_penanggung_tampilan.history` | IMPLEMENTASI SUMBER, wrapper minimal article | Isi article asli sekali; siapa dari/ke, alasan, pengalih dan waktu tetap. Kunci UUID peristiwa asli. Tidak menghidupkan lagi ketergantungan pegawai pada otomasi. | M-C artikel/aktor/alasan/kontrol; wrapper terikat ke pager `penanggung_page`. |

DTO historis/tiruan yang tidak menyediakan ID kejadian **tetap ditampilkan tanpa kunci deduplikasi buatan** melalui `record_cells` atau LI/article tanpa `data-row-key`. Pembaca operasional yang diperiksa menyediakan UUID. Jangan menganggap DTO tanpa ID sudah memiliki bukti identitas browser; receipt native tetap harus memverifikasi atributnya. Tidak ada kunci berbasis nominal, posisi halaman, atau hanya href.

### Batas dan titik lanjut root

- **Belum ada browser/DB/deployment oleh agen bagian ini.** Unit dengan data kosong tidak membuktikan fixture aktual kosong. Kondisi error jaringan, append lintas halaman, Back/scroll/fokus, mode gelap dan 360/390/1366 px perlu dicocokkan ke receipt QA pemilik rilis.
- Desktop memakai kolom dan kontrol asli; kartu HP memakai komponen presentasi bersama. Unit membuktikan struktur/field/kontrol dan batas halaman; kesetaraan visual desktop belum diukur oleh agen ini.
- Form input, tabel item rincian/editor, laporan, sumber jurnal kanonik, perhitungan, hak/tenant, query, writer dan skema bukan perubahan bagian ini. Tabel lain pada detail harus dicatat oleh agen pemiliknya, bukan tersirat selesai dari matriks master.
- Source-B hanya `kontak_web.daftar_grup`; bukti batas perubahan ada pada runtime `GRUP70-SOURCE-DELTA.json`. Source-C delapan renderer audit dibatasi dan dicatat pada runtime `MASTER-AUDIT70-SOURCE-DELTA.json`; bukti AST di luar fungsi yang disetujui tetap sama. Runtime ini lokal, bukan bukti rilis hosted.
- Shared helper/pager dimiliki frontend utama. Pemilik rilis harus menutup tes exact paket gabungan dan mengisi status publikasi tersendiri; bagian ini tidak menyatakan #70 sudah aktif.

<!-- END DOMAIN MASTER / frontend_daftar_master70 -->

<!-- BEGIN ROOT TRANSAKSI DAN LAPORAN -->
## Transaksi dan laporan existing — integrasi root

Status seluruh entri masih **kandidat lokal**, bukan Beta #70. Daftar biasa memakai kartu satu kolom; item formulir, matriks rekonsiliasi dan total laporan tetap mempertahankan struktur dan maknanya. Komponen bersama tidak mengambil seluruh histori: jendela server, filter, urutan dan fallback GET tetap berlaku.

| Halaman / daftar | Implementasi sumber | Bukti aktual dan batas terakhir |
|---|---|---|
| Biaya `/biaya` | Kartu transaksi, tanda Sekali/Berulang, kelompok bulan, filter dan urut server | Chromium 360/390 terang–gelap dan 1366 terang–gelap; append 10→12 unik, 11 Desember+1 November, urutan nominal/nomor dan Back. Visual HP lulus; lebar kolom desktop sedang diperbaiki. |
| Biaya lama / terutang | Kartu dokumen dan rekaman utang per item, bukan dedup berdasarkan dokumen | Daftar lama serta laporan utang terbuka browser. Beberapa item satu dokumen tetap terpisah; seluruh nominal/aksi dipertahankan. |
| Detail Biaya | Pembayaran dan versi/audit satu kolom | Browser detail sintetis dan daftar rekaman; tidak mengulang pembayaran. Koreksi hasil PPN dibuktikan terpisah pada fixture native. |
| Penjualan: Tagihan, Penawaran, Pemesanan, Pengiriman | Komponen kartu bersama, field/status asli, detail dokumen | Matriks Chromium enam konteks; Tagihan/Pemesanan/Pengiriman berisi data. Penawaran dan Faktur Jasa kosong pada fixture daftar yang dipotret; renderer dengan data diuji unit. |
| Detail Penjualan | Versi, penerimaan/pelunasan, DP, jurnal dan audit memakai rekaman asli | Detail Tagihan/Pemesanan/Pengiriman aktual; semua kolom/aksi tetap. Ini QA baca, bukan pengulangan posting seluruh alur Penjualan. |
| Pembelian `/pembelian/tagihan` | Kartu tagihan dan riwayat pembayaran yang telah ada | Daftar/detail berisi data aktual fixture, HP dan desktop. Tidak mengubah writer pembelian. |
| Saldo Awal, Transfer, Konversi | Kartu sesuai makna jumlah/nilai/formula, jejak koreksi/sumber biaya | Saldo Awal berisi data dan detail; Transfer/Konversi kosong pada daftar fixture. Riwayat sumber biaya diuji renderer snapshot, bukan posting baru. |
| Kartu Stok | Saldo barang–gudang dan peristiwa sebagai rekaman dengan key provenance | Pembaca native: 18 peristiwa, 13 field, key unik dan selisih 0. Browser sebelumnya gagal pada snapshot retur; perbaikan renderer E dan append masih harus dibuktikan. Matriks GL−stok tidak diubah menjadi kartu faktur. |
| Kas & Bank | Rekaman semua kolom, key jurnal+ordinal | Browser 390 gelap: dua tabel/34 baris. Dua baris satu jurnal tidak digabung; saldo/urut sumber tetap. |
| Piutang dan Utang | Rekaman dokumen/item, nominal diterima/dibayar/sisa/umur tetap terpisah | Browser laporan dan histori terhapus lulus pada fixture. Tidak menyatukan pembayaran antaritem. |
| Buku Besar Compact/Expanded | Compact akun satu kolom; rincian delapan field, bounded server paging dan native fallback | Pembukaan AJAX, rincian 10 baris akun2100 dan Expanded lulus. Visual caption dan warna bantuan gelap sedang diperbaiki; belum visual GO. |
| Laba Rugi existing | Daftar akun satu kolom, TH semantik dan total/status penutup tetap | Browser 390 gelap lulus tiga pemeriksaan. Tidak mengubah query/perhitungan atau memasukkan kandidat Neraca Saldo. |

### Bukti browser lintas domain

- Primary C360 terang `20a973e606`; D360 gelap `0f61c5935e`; D390 terang `f5d74b9a23`; D390 gelap `aca5fedfad`; D1366 terang `b4dc44be9c`; D1366 gelap `a6cea779f0`: cakupan fungsional lulus, bukan otomatis kelulusan visual semua halaman.
- Riwayat/detail D390 gelap `2c3de9d3e0` dan D1366 terang `77703de201`: 26 pemeriksaan per konteks, 11 jenis detail dengan data, semua field/key asli; fingerprint142tabel/4sequence tetap.
- Gagal/ulang/stale GET `21b0738b0a`: enam pemeriksaan lulus. Halaman berikut gagal tidak menghapus 10 baris lama; ulang menghasilkan 12 unik; respons tertahan tidak menyusup setelah filter berubah.
- Tanpa JS D390 terang `1281ac7a80`: tiga pemeriksaan native Next melalui keyboard, halaman2 tepat dua baris, fingerprint tetap.
- WebKit `d02a55d003`: runtime browser segfault sebelum halaman/login, nol pemeriksaan aplikasi. **BELUM DIUJI**, bukan aplikasi FAIL atau Safari PASS.
- Laporan mentah yang berhenti karena cacat aplikasi, harness atau transport tidak ditimpa. Perbaikan/penerusan mempunyai receipt terpisah dan cakupan yang disebutkan.

Fallback lama `/draf` dan Buku Besar tanpa feature flag tidak menjadi UI Beta aktif; rute draf mengarah ke Jurnal Manual saat fitur aktif. Halaman baru yang belum tersedia tidak diciptakan oleh perubahan presentasi ini. Neraca Saldo Tim2 tetap di luar rilis.
<!-- END ROOT TRANSAKSI DAN LAPORAN -->


## Penutupan root — rilis70 aktif

SumberF dalam matriks ini telah dipush dan aktif di Beta pada7635d1d/schema0059. Status unit/fixture peragen di atas tetap menunjukkan batas buktinya; bukan klaim seluruh keadaan UI hosted sudah diuji. QA akhir24rute/6konteks Chromium, riwayat/report dan buktiF/kolomkanan tercatat; hostedCUA bind timeout/WebKit belumterverifikasi. [Rilis](../../BIAYA70-RILIS.md).
