# Registri alur akuntansi Lajur

Status terbaru25November: Beta accounting sudah live aplikasi81d9637/deploymentc63d6e34, migrasi0016, Ubah aktif. Simpan Biaya langsung, Bayar Nanti per item, Duplikat dan koreksi unpaid/campuran/parsial tersedia pada kandidat yang dirilis; bukti tulis menggunakan fixture sintetis, bukan klaim transaksi hosted setelah login. QA independen dan targeted lulus; CI penuh tidak dijalankan atas pengecualian khusus rilis ini. Edit sumber seluruhnya lunas dan Print tetap gap. Peta Kledo kanonis di bawah tetap dipakai.

Audit antarmuka Kledo 24 November 2026, terhadap menu sesi yang telah masuk. Pembanding audit awal Beta 25 November 2026 adalah `b1205769202f4e2da935e35d8b6e53717704cb82`, deployment `f25be95f-0fcf-46ed-ab90-fb2db980f13d` (PR #14, migrasi 0013). Acuan program lama adalah `51357a35`. Registri ini berisi nama fitur, rute generik dan perilaku yang perlu dibuktikan dengan data contoh. Tidak ada isi transaksi atau identitas kontak. Diperbarui pada baris yang sama ketika bukti bertambah.

**Cara membaca.** “Daftar” atau “form” berarti layar terlihat. “Menu” berarti baru terlihat tautannya. Visibilitas dalam satu sesi tidak menetapkan paket, hak pengguna lain, atau efek Simpan. “Kebutuhan” berasal dari arahan pengguna. “Lama” berarti ada implementasi terkait dalam source lama; cakupan dan perilakunya harus diverifikasi sebelum dipakai ulang. “Celah” berarti belum ada bukti rute aktif pada runtime Beta. Semua alur tulis di Beta saat ini dibatasi pada Admin yang berwenang untuk perusahaan aktif. Peran Accountant lintas perusahaan menjadi kebutuhan tersendiri; Viewer tidak memperoleh akses baru.

| Urutan | Kemampuan dan dependensi | Yang teramati pada Kledo atau batas pemeriksaan | Lajur dan tes penerimaan berikut |
|---|---|---|---|
| 0 | Perusahaan, pengguna, peran, periode | Pengaturan `#/settings` memperlihatkan Perusahaan dan Billing. Matriks peran dan izin paket belum diperiksa. | Live: login, perusahaan aktif, pemilih, Admin. Uji satu identitas dua perusahaan, cabut keanggotaan, form tab lama, periode terbuka/tertutup. Accountant lintas perusahaan belum aktif. |
| 0 | Akun dan jurnal → buku besar | Daftar `#/accounts`: Kode, Nama, Kategori, Saldo; Tambah Akun, Jurnal Umum, Import, Print, Filter. Laporan Jurnal, Buku Besar, Pembantu, Trial Balance terlihat. | Live: akun/subakun, Kas/Kas Kecil/Bank, draf, posting, buku besar. Uji aturan akun yang pernah dipakai, debit=kredit, replay, periode, isolasi. Pembalikan bertaut dan laporan formal masih perlu bukti. |
| 1 | Kas & Bank → rekening buku, mutasi, dokumen | `#/banks`: Tambah Kas & Bank, Atur Akun, Print, Laporan dan Bank Connect terlihat. Penambahan tidak diselesaikan; detail rekonsiliasi belum diverifikasi. | Lama: bank_cash, banking, reconciliation_selection. Live: saldo buku per rekening kelompok standar 1100, 100 mutasi terakhir dengan tautan jurnal; termasuk saldo historis akun nonaktif. Uji transfer antarrekening, penamaan subakun, debit-kredit, draf tidak masuk saldo. Pemetaan bagan khusus, rekening koran dan rekonsiliasi menyusul. |
| 1 | Biaya dibayar langsung → kas/bank, beban, draf → jurnal | Daftar `#/expenses`: Semua, Belum Dibayar, Dibayar Sebagian, Lunas, Lainnya. Form `#/expenses/add`: Dibayar Dari, Penerima, Tgl. Transaksi, Nomor, Referensi, Tag, Tambah baris. | Live PR #11–12: satu dokumen multibaris, nomor/tanggal/referensi, penerima/akun/rekening/tag/PPN per item; langsung atau terutang, pembayaran parsial dan pembalik pembayaran bertaut. Audit fixture exact b120576 membuktikan alur browser 390/1366, jurnal dan cutoff. Temuan: ringkasan sebelum posting belum terhubung, detail tidak lengkap, pilihan akun nonaktif hilang saat draf dibuka/simpan ulang. PR #15 `aa5811c7` telah memperbaiki ketiganya dan tayang pada deployment `c747701f`; QA independen dan CI exact lulus. Batas bukti hosted setelah login tetap dijelaskan di bagian rilis. Pembatalan pengakuan sumber, PPh dan lampiran belum tersedia. |
| 2 | Kontak per perusahaan → biaya, penjualan, pembelian | Form kosong memperlihatkan empat tipe yang dapat dirangkap, profil, grup, alamat, pajak/legalitas, jam operasional, rekening, pemetaan akun dan informasi tambahan. | Beta `84a82e8d`. Daftar, form, simpan dan buka ulang terverifikasi di Perusahaan Contoh A. Rilis juga memuat cari/filter, sunting, arsip/aktifkan, grup, foto miniatur, CSV dengan pratinjau dan perubahan massal. Pembayaran, histori dan penegakan limit menunggu dokumen sumber. Sebelum data nyata, batasi body komit impor sebelum parser FastAPI membaca form dan jelaskan konflik revisi tiap item pada perubahan massal. |
| 2 | Produk dan Satuan per perusahaan → baris penjualan dan pembelian | Daftar `#/products` memperlihatkan SKU, kategori, satuan, harga, Qty, HPP dan Aturan Harga. Form kosong memperlihatkan SKU, kategori, satuan serta pengaturan jual dan beli. Perilaku saat menyimpan, cara menghitung HPP dan hak paket tidak diuji di Kledo. | Beta `189d1830`, migrasi 0005 terpasang. Health dan permintaan login di `/produk` terverifikasi. Admin mengelola Barang/Jasa, SKU unik dalam perusahaan, kategori, harga default jual/beli, satuan dasar dan rasio alternatif per SKU, akun opsional serta arsip/aktifkan dengan audit. Uji SKU sama di A/B, form dari tab lama, penyuntingan serentak, riwayat audit dan nol jurnal. |
| 2 | Pajak → dokumen penjualan/pembelian | Tautan laporan pajak terlihat. Tarif, akun dan cara pembulatan belum diperiksa pada transaksi. | Katalog PPN 0006 sudah live pada Beta. Health dan perlindungan rute terverifikasi. Admin menentukan arah, perlakuan, versi tanggal, akun dan rujukan resmi per perusahaan. Penghitungan dokumen, pelaporan pajak dan posting menunggu tahap transaksi. |
| 2 | Biaya terutang → utang, pembayaran sebagian/penuh, penggantian biaya | Status biaya dan laporan biaya per kontak/klaim terlihat; rincian pembayaran serta klaim belum ditelusuri. | Live 0007 dan multibaris 0008–0011 mempunyai sumber/laporan terpisah. Utang, pembayaran sebagian, pembalik dan laporan per tanggal telah diuji sintetis. Penggantian biaya pegawai dan laporan kontrol gabungan seluruh GL belum tersedia. |
| 3 | Penjualan → piutang dan penerimaan | Menu `#/sales/overview`, `quotes`, `orders`, `deliveries`, `invoices` (empat yang terakhir di bawah `#/sales/`). Daftar Tagihan: pelanggan, jatuh tempo, sisa, dibayar sebagian, lunas, tak tertagih / sebagian. | Live PR #13–14: Faktur Jasa nonstok, piutang, penerimaan parsial, PPN Jual bertanggal dan snapshot per item. Fixture exact b120576 membuktikan browser posting/penerimaan, oracle Rp1 juta−Rp400 ribu=Rp600 ribu dan bruto Rp1,11 juta−Rp400 ribu=Rp710 ribu. Penjualan barang, pengiriman, koreksi faktur/penerimaan, retur dan penghapusan belum tersedia. |
| 3 | Pembelian → utang dan pembayaran | Menu `#/purchases/overview`, `quotes`, `purchaseorders`, `deliveries`, `purchaseinvoices`. Daftar Tagihan Pembelian: vendor, PO, gudang, termin, pembayaran kas/bank, sisa tagihan. | Lama: trade, purchase_price_defaults, goods_contracts. Uji PO/penerimaan parsial/tagihan, pajak, pelunasan parsial/penuh, retur/debit memo. Cocokkan utang vendor, persediaan dan buku besar tanpa menggandakan penerimaan. |
| 3 | Proforma → dokumen komersial, DP → uang muka, termin → alokasi bertahap, gabung invoice → keterlacakan beberapa dokumen | Kebutuhan Lajur; laporan saldo termin piutang/utang terlihat. Detail form dan arti “gabung” bagi tiap jenis dokumen belum terverifikasi. | Lama: combined_billing, progress_billing, progress_lines, contract_amendments. Uji terpisah: proforma tidak memposting; DP diterima/dibayar ke akun uang muka, hanya sekali dialokasikan; termin membatasi total tagihan; penggabungan mempertahankan sumber dan mencegah pendapatan/utang kedua. |
| 4 | Inventori → penerimaan/pengiriman barang → HPP | `#/warehouses` memperlihatkan Tambah Gudang dan filter. Tautan laporan stok, pergerakan, transfer, produksi, lot/seri, kuota dan kedaluwarsa terlihat. Form detail, hak modul dan barcode belum dipastikan. | Lama: inventory, stocktakes, inventory_corrections, material_workflow, goods_lifecycle. Uji saldo awal kuantitas/nilai, kartu stok, transfer antargudang, stok opname, metode biaya, HPP, koreksi per tanggal dan total akun persediaan. |
| 5 | Aset tetap → daftar aset, penyusutan, pelepasan | `#/fixed-assets`: Draft, Terdaftar, Terjual/Dilepaskan, Penyusutan, Harga Beli, Nilai Buku. | Lama: fixed_assets, asset_scheduler, asset_corrections. Uji register aset, harga perolehan, jadwal, akumulasi dan pelepasan; pengulangan periode tidak membuat jurnal kedua. |
| 5 | Pengendalian → persetujuan, anggaran, kunci periode, jejak audit | Laporan Manajemen Anggaran dan Anggaran Laba Rugi terlihat. Approval dan budgeting permintaan eksplisit; peran/fitur persetujuan pada akun belum dikonfirmasi. | Lama: approvals, budgets, budget_history, periods. Uji otorisasi pembuat/pemeriksa, komitmen PO terpisah dari biaya aktual, batas periode dan pembalikan dengan jejak sumber. |
| 6 | Laporan formal, bantuan operasional, integrasi | `#/reports` memperlihatkan tautan pada daftar di bawah. Menu Distribusi, Membership, Marketplace; tautan keluar Payroll dan CRM; FAQ. POS di luar paket yang diminta. | Akun/jurnal/draf/buku besar live. Rekonsiliasi neraca saldo → neraca, L/R, arus kas, perubahan modal; uji tanggal, pajak, drill-down, cetak dan cakupan peran. Inventaris integrasi sebagai keputusan cakupan, bukan izin mengaktifkan pihak ketiga. |
| 7 | Migrasi pembukaan dan histori Kledo → data yang telah direkonsiliasi | Kebutuhan migrasi. Tidak membuka isi data, mengekspor, atau menguji impor pada akun. | Prototipe lokal pembaca referensi; lama: history, synthetic_opening_overlap. Gunakan contoh: COA → kontak/produk → saldo awal → piutang/utang per dokumen, pelunasan dan umur → stok per gudang, qty dan biaya → aset per unit, perolehan serta akumulasi. Cocokkan ke saldo kontrol, bedakan histori vs saldo pembukaan, ulang batch bebas duplikasi. |

### Kontrak rilis Produk dan Satuan

- Satuan dasar dan identitas produk memberi acuan tetap bagi dokumen berikutnya. Konversi harus dalam dimensi yang sama. Contoh sintetis untuk satu SKU beras dengan dasar kg dan satu karung berisi 25 kg: dua karung ditambah 0,125 kg menghasilkan 50,125 kg. SKU kedua dapat memakai ukuran karung berbeda. Konversi kg ke liter harus ditolak.
- **Uji transaksi dan retur saat persediaan tersedia.** Jika 3 kemasan = 1 kg, simpan kedua angka rasio, jumlah kemasan, satuan dasar dan biaya asal pada baris dokumen. Tiga retur masing-masing 1 kemasan harus bersama-sama membalik tepat 1 kg dan seluruh HPP asal. Jika kuantitas parsial tidak dapat direpresentasikan pada presisi yang didukung, tolak sebelum posting dan jelaskan alasannya. Hitung kuantitas dengan rasio asal, gunakan aturan pembulatan uang secara terpisah untuk distribusi biaya, dan uji agar saldo stok serta buku besar kembali tepat.
- Harga master adalah nilai awal untuk form dokumen kelak. Harga kosong berarti belum ditetapkan, sedangkan nilai nol adalah harga eksplisit. Akun jual harus berupa pendapatan dan akun beli berupa beban untuk irisan ini. Pemetaan harus merujuk akun dalam perusahaan aktif yang dapat diposting. Uji biaya persediaan, HPP dan akun aset persediaan bersama alur persediaan.
- Master hanya memperbarui katalog dan audit. Sebelum rilis dokumen transaksi, simpan SKU/nama, satuan, rasio, harga, pajak dan akun yang digunakan pada baris dokumen. Uji bahwa penyesuaian master berikutnya menjaga nilai transaksi dan jurnal historis. Uji ini masuk tahap implementasi dokumen.

### Katalog PPN dan batas tahap transaksi

| Unsur | Kontrak penerimaan |
|---|---|
| Perlakuan | Enam pilihan tersendiri: terutang, tarif nol, dibebaskan, tidak dipungut, bukan objek, dan belum ditetapkan. Nilai yang belum diketahui tetap kosong. Penggunaan aturan yang belum ditetapkan untuk menghitung transaksi tetap tertutup. |
| Versi | Satu kode dan arah dalam perusahaan memiliki paling banyak satu versi pada suatu tanggal. Dua pengajuan beririsan secara serentak paling banyak menghasilkan satu versi beserta auditnya. Versi efektif atau sudah dipakai harus dapat dibaca apa adanya sesudah pembuatan penerus atau pengarsipan. |
| Tarif dan dasar pengenaan pajak (DPP) | Catat tarif nominal terpisah dari metode DPP, pembilang dan penyebut faktor eksak serta dasar hukum. Metode khusus perlu kajian tersendiri sebelum mesin hitung dapat menggunakannya. |
| Arah dan akun | Pemetaan jual menggunakan akun keluaran berjenis liabilitas dan pemetaan beli menggunakan akun masukan berjenis aset. Periksa perusahaan pemilik, status aktif serta izin posting akun. Pemilihan akun masukan tidak menetapkan hak pengkreditan. |
| Dampak saat ini | Hanya katalog dan audit milik perusahaan aktif yang berubah. Gunakan data sintetis. Status PKP perusahaan, tarif yang berlaku untuk HMU dan hak kredit PPN Masukan tetap tidak disimpulkan dari pendaftaran master. |
| Syarat sebelum invoice | Pada tanggal kejadian pajak, simpan di baris dokumen identitas versi, perlakuan, arah, tarif, metode/faktor, rujukan, akun, DPP, jumlah pajak dan aturan pembulatan yang dipakai. Uji perubahan master dan retur terhadap nilai dokumen asal, lalu cocokkan ulang jurnal serta laporan. |

Pada tahap katalog, tarif nominal hanya diisi untuk **terutang** dan **tarif nol**. Fasilitas **dibebaskan** dan **tidak dipungut** menyimpan dasar hukum masing-masing. Untuk kedua fasilitas, **bukan objek**, dan **belum ditetapkan**, kolom tarif berisi `NULL`. Angka nol hanya muncul jika operator memang memilih perlakuan tarif nol. `NULL` pada fasilitas menandai bahwa katalog belum menyediakan angka untuk penghitungan. Sebelum membuka faktur fasilitas, tentukan persyaratan dokumen menurut jenis fasilitas dan tanggal kejadian. Bila diwajibkan, rekam DPP, tarif yang melandasi fasilitas, jumlah PPN yang mendapat fasilitas, jumlah aktual dipungut, dasar hukum dan bukti fasilitas secara terpisah pada faktur. Tahan pembuatan faktur bila data wajibnya belum tersedia. [PP 49/2022](https://jdih.kemenkeu.go.id/dok/pp-49-tahun-2022/overview) · [PER-11/PJ/2025](https://jdih.kemenkeu.go.id/dok/per-11pj2025) · [Perubahan PER-12/PJ/2026](https://jdih.kemenkeu.go.id/dok/per-12pj2026)

Rujukan untuk memeriksa klasifikasi dan dasar hukum setiap versi. UU HPP memuat perubahan ketentuan perpajakan. PP 49 mengatur fasilitas pembebasan dan tidak dipungut, sedangkan PMK 131 membahas perlakuan PPN atas impor, penyerahan dan pemanfaatan tertentu. [UU 7/2021](https://jdih.kemenkeu.go.id/dok/uu-7-tahun-2021) · [PP 49/2022](https://jdih.kemenkeu.go.id/dok/pp-49-tahun-2022/overview) · [PMK 131/2024](https://jdih.kemenkeu.go.id/dok/pmk-131-tahun-2024/summary)

Untuk metode DPP nilai lain dan besaran tertentu, periksa naskah PMK 11/2025 beserta perubahannya. JDIH mencatat PMK 53/2025 mengubah PMK 11/2025 dan kemudian diubah oleh PMK 1/2026 pada 22 Januari 2026. Pemeriksa perlu mencocokkan pasal dan tanggal kejadian sebelum memakai rujukan pada suatu transaksi. [PMK 11/2025](https://jdih.kemenkeu.go.id/dok/pmk-11-tahun-2025) · [Naskah PMK 53/2025](https://jdih.kemenkeu.go.id/dok/pmk-53-tahun-2025/files) · [Riwayat PMK 1/2026](https://jdih.kemenkeu.go.id/dok/pmk-1-tahun-2026)

### Menu Biaya dan Kas & Bank

Alur yang diamati di akun Kledo dan dikonfirmasi panduan resmi: satu menu Biaya membuka pencatatan pembayaran langsung maupun bayar nanti. Daftar Kledo punya status pembayaran; rekening di Kas & Bank menampilkan saldo dan mutasi dari transaksi yang sudah dicatat. [Pencatatan biaya](https://kledo.com/cara-posting-biaya-expense/) · [Transaksi rekening](https://kledo.com/cara-melihat-transaksi-akun-kas-bank/).

Alur live PR #10–12: menu Biaya → Tambah biaya membuka dokumen multibaris (`/biaya/dokumen`), dengan pembayaran langsung atau terutang per item. Daftar `/biaya` memuat dokumen multibaris baru, termasuk draf dan dokumen terposting, dengan pencarian nomor/referensi serta tautan Saldo utang per item. Tautan Biaya terutang lama membuka `/biaya-terutang`; dokumen lama tidak dipindahkan atau dikenali dari awalan keterangan jurnal. Rute Bayar sekarang/Bayar nanti lama tetap tersedia untuk kompatibilitas. Kas & Bank menunjukkan saldo buku dan mutasi dengan tautan jurnal. Rekonsiliasi bank belum termasuk.

### Biaya Terutang lama dan laporan pemasok

Bagian ini menjelaskan alur `/biaya-terutang` yang masih tersedia, terpisah dari dokumen Biaya multibaris dan laporan per item di atas.

Admin menyimpan satu biaya pemasok dengan tanggal transaksi, jatuh tempo, keterangan, akun beban dan jumlah rupiah. Draf dapat dibuka kembali dan disunting. Memposting draf mengakui beban dan utang. Setiap pembayaran terpisah mendebit akun utang dokumen asal dan mengkredit rekening Kas, Kas Kecil, atau Bank yang dipilih. Detail memperlihatkan sisa dan tautan jurnal untuk setiap peristiwa. Pembayaran pertama mengunci pilihan koreksi penuh pada rilis ini.

| Peristiwa contoh | Beban | Utang usaha | Kas/bank | Sisa tagihan |
|---|---:|---:|---:|---:|
| Simpan draf Rp1.250.000 | — | — | — | Belum diakui |
| Posting 10 Januari, jatuh tempo 31 Januari | D 1.250.000 | K 1.250.000 | — | 1.250.000 |
| Bayar 20 Januari | — | D 450.000 | K 450.000 | 800.000 |
| Bayar 5 Februari | — | D 800.000 | K 800.000 | 0 |

Laporan per 19 Januari memperlihatkan Rp1.250.000. Pada 31 Januari sisanya Rp800.000 dan jatuh tempo hari itu. Pada 1 Februari sisa tersebut terlambat satu hari. Pada 5 Februari sisa menjadi nol. Jurnal umum yang memakai akun kontrol tampil dalam selisih buku besar dikurangi rincian pemasok. Perubahan nama atau pengarsipan pemasok tidak menulis ulang histori. Nilai uang memakai sen rupiah seperti jurnal kanonis.

Pada dokumen lain yang sudah diposting dan belum mempunyai pembayaran, koreksi penuh mencatat debit utang dan kredit beban dengan alasan dan tautan ke jurnal asal. Tanggal koreksi harus berada dalam periode terbuka. Laporan untuk tanggal yang lebih awal tetap menunjukkan nilai asal. Pembayaran bank, PPN transaksi, perubahan stok, dan persetujuan operasional dari sistem eksternal tidak dilakukan oleh fitur ini.

Untuk integrasi pajak mendatang, validasi versi efektif pada tanggal kejadian, bukti dasar hukum dan akun perpajakan khusus sebelum menghitung. Simpan versi, rujukan, dasar, akun dan hasil pada dokumen asal agar perubahan katalog tidak mengubah histori.

### Indeks laporan yang terlihat

Semua slug di bawah mengikuti `#/reports/<slug>`. Bukti adalah tautan di katalog laporan, bukan eksekusi, akses data, atau hasil hitung. Ketergantungan dan tes mengikuti keluarga alur di atas. Laporan POS tercatat untuk menjelaskan batas produk.

| Keluarga | Slug yang terlihat |
|---|---|
| Keuangan & buku | balance-sheet, cash-flow, cash-flow-projection, profit-loss, equity-movement, executive-summary, receivable-payable-per-contact, bank-summary, general-ledger, subsidiary-ledger, journal, trial-balance |
| Penjualan & piutang | sales-detail, aged-receivable, customer-receivable-snapshot, balance-receivable-termin, credit-memo, customer-invoice, product-profitability, profitability-per-invoice, income-per-customer, sales-per-product, order-per-product, sales-per-sales-person, sales-delivery, shipping-cost-per-expedition, invoice-payment, customer-payment-recap, sales-per-product-category, product-sales-per-customer, sales-per-period, sales-per-region, sell-price-history, disbursment-payment-connect-kledo, transaction-payment-connect-kledo, return-per-product |
| Pembelian & utang | purchase-detail, aged-payable, customer-debt-snapshot, balance-payable-termin, debit-memo, supplier-invoice, purchases-per-product, purchase-return-per-product, purchases-per-vendor, purchase-delivery, purchase-invoice-payment, product-purchases-per-vendor, purchases-per-period, purchases-per-region |
| Biaya & pajak | expense-per-contact, expense-claim, sales-tax, witholding-tax |
| Persediaan, gudang & produksi | inventory-summary, inventory-stock-movement, product-stock-movement, warehouse-stock-summary, warehouse-stock-movement, production, production-audit, inventory-stock-adjustment, low-stock, warehouse-product-quota, warehouse-transfer, warehouse-transfer-recap, inventory-turnover, product-serial-stock-movement, inventory-product-serial-stock, inventory-product-serial-expires-soon, inventory-product-serial-expiry-age, inventory-production-serial-number-history, material-request-fulfillment, material-usage-history, material-usage-per-project |
| Aset & anggaran | fixed-asset-summary, fixed-asset-detail, fixed-asset-disposal, fixed-asset-end-of-life, budget-management, budget-profit-loss |
| POS (di luar cakupan) | pos-shift, pos-payment-type, pos-order-type, pos-sales-detail, pos-sales-price-rule |
| Operasional | attachment, export, import, duty-stamp, team-activities, pricelist-unit-conversion |

### Gerbang penerimaan per alur

Dokumen sumber dan identitas perusahaan → tindakan yang berwenang → satu jurnal berimbang → mutasi pada buku besar dan laporan sesuai. Ulangi permintaan yang sama, kirim isi berbeda dengan kunci sama, uji periode tertutup, perusahaan lain dan peran tanpa akses. Uji koreksi/pembatalan tanpa mengubah jurnal asli dan cocokkan kembali laporan. Untuk kegiatan nonposting, buktikan nol perubahan jurnal. Jalankan semua uji transaksi hanya dengan data sintetis. Fungsi tulis yang belum punya bukti ini tetap berstatus kandidat.

Pemeriksaan baca-saja berikut pada Kledo memprioritaskan dokumen pembayaran sebagian, uang muka dan retur; bedakan kebijakan pembalikan dari tombol yang bisa langsung menulis. Izin per peran, menu yang hanya berupa promosi, dan isi tab sekunder harus dibuktikan sendiri sebelum dianggap setara.

### Audit independen 25 November 2026

Source exact Beta diverifikasi terhadap 362 blob. QA browser sintetis 390/1366 membuktikan login, ganti perusahaan, penolakan form lama, transaksi Biaya/pembalik, Faktur Jasa/PPN/penerimaan parsial dan Batal tanpa posting. Pemulihan tambahan mencocokkan 42 tabel, audit, pencacah dan sequence; laporan, replay serta isolasi diuji pada hasil restore. Ini bukan transaksi hosted staf. Login publik dan proteksi rute hosted telah diperiksa; alur hosted sesudah login belum diuji. Unit lokal 78/79 lulus; satu tes memakai LibreSSL Mac yang tidak mendukung `-checkhost`, sementara sertifikat yang sama cocok pada OpenSSL 3.

Ahli UI/UX membuktikan konfirmasi Biaya terlalu padat, ringkasan dampak hilang, detail sumber tidak lengkap dan navigasi belum menandai menu aktif. QA membuktikan akun nonaktif dapat hilang dari draf lalu tersimpan kosong. Perbaikan peninjauan Biaya merupakan irisan pertama, tanpa migrasi atau perubahan writer. Fitur baru persediaan/HPP ditunda sampai temuan prioritas ditangani.

### Rilis peninjauan Biaya dan pemulihan sesi

PR #15 `aa5811c7` telah tayang pada deployment `c747701f` setelah QA independen lima kelompok kasus di 390/1366 dan CI exact `45537545632` lulus. Perbaikan mencakup retensi pilihan master draf, ringkasan dampak dan rencana jurnal sebelum posting, konfirmasi berkerangka, serta detail snapshot. HTTPS health/login dan proteksi rute terverifikasi; posting hosted setelah login belum diuji. Tidak ada migrasi atau perubahan writer.

Irisan berikutnya adalah pemulihan login/sesi dan navigasi, diuji terpisah: halaman browser tetap mempertahankan status penolakan, API tetap JSON menurut Accept, login diparse sesudah batas actual16KiB, percobaan yang sudah dibatasi tidak mengulang PBKDF, menu aktif dan petunjuk gulir, serta konfirmasi Keluar nonmutating sebelum POST ber-CSRF. Lihat PEMULIHAN-SESI.md untuk kontrak. PR #16 `76c9963d` telah tayang pada deployment `7abd59c0` dengan CI exact `45542274909` SUCCESS. QA 14/14 dan UX mandiri pada aplikasi identik `622e3a10`; follow-up exact membuktikan hanya tes berubah dan dua parser-case lulus. HTTPS publik HTML/JSON serta kesehatan kedua layanan lulus; hosted setelah login belum diuji.


### Keterbacaan tabel utang HP

Audit UX menemukan kolom Dokumen/Pemasok/Tanggal pada daftar Biaya terutang lama hampir satu huruf per baris di 390px. Kandidat berikut memakai varian tabel lokal untuk daftar dan saldo per dokumen: minimum lebar kolom, tanggal/nominal/status atau kategori utuh, serta pembungkusan nama panjang di dalam sel. Gulir tetap di pembungkus yang dapat difokuskan; laporan dua kolom tidak dipaksa selebar tabel rincian dan tetap dapat bergulir lokal pada nominal ekstrem. Kartu total laporan ditumpuk di HP agar nominal tidak pecah di tengah digit. Tidak mengubah data, query, filter, writer atau helper tabel modul lain. QA dan CI exact tetap wajib sebelum rilis.


Rilis tabel HP: PR #17 `e2c476f4`, CI exact `45545745258` SUCCESS, deployment `4e09f6a6` SUCCESS. QA delapan alur baca dan empat pemeriksaan overview; UX mandiri 390/1366 mencapai kolom kanan lalu membuka dokumen sama. Seluruh fase baca mempertahankan hash bisnis. HTTPS publik dan kedua layanan sehat; setelah login hosted belum diuji.

### Validasi pratinjau Faktur Jasa per item

Irisan berikut menutup gap angka pada konfirmasi posting: tiap item harus menghasilkan minimal satu sen setelah pembulatan, termasuk neto setelah PPN, tanpa hanya mengandalkan total faktur. Setengah sen dibulatkan menjadi satu sen per item; dua item setengah sen menghasilkan dua sen. Draf belum lengkap tetap boleh disimpan. Faktur tanpa pajak tetap dihitung ketika PPN dijeda; faktur berpajak tetap ditahan, bukan diubah menjadi tanpa PPN. Resolver katalog tanggal dan perhitungan dipisah dari renderer; writer, schema dan snapshot tidak diubah. QA browser dan CI exact tetap menjadi gerbang rilis.

### Gap alur Biaya yang diprioritaskan

Peta Kledo yang sudah ada tetap acuan kanonis, bukan diganti peta kedua. Verifikasi resmi yang spesifik mengonfirmasi [Tambah Biaya → isi → Simpan](https://kledo.com/detail-faq/cara-menginput-biaya-operasional/) dan [daftar → detail → Ubah → Simpan](https://kledo.com/cara-mengubah-biaya-expense/). Lajur masih mewajibkan simpan draf → periksa → posting; ini gap alur, bukan pengecualian yang diminta. Prioritas sesudah kandidat faktur aktif adalah Simpan Biaya langsung atomik dengan ringkasan inline; Simpan draf hanya pilihan sekunder. Edit/koreksi posted merupakan irisan berikutnya dan belum tersedia. Tambahan yang diminta tetap penerima, rekening pembayaran, tag dan pajak per item. Kasus belum dibayar/sebagian/lunas harus diuji terpisah, dan yang belum aman didukung harus disebut eksplisit; jurnal asal serta pembayaran lama tidak ditimpa.


### Tindak lanjut gap Simpan Biaya — kandidat lokal, belum tayang

Baseline peta dan baris Biaya di atas tetap kanonis. Cabang lokal `fitur/simpan-biaya-langsung-nov25`, aplikasi `19d4e9c2c1be1c2f9f4ec91cc6e7ae60c6b93cbc`, menutup alur wajib draf pada form baru: ringkasan otomatis baca-saja → **Simpan Biaya** atomik. Simpan draf menjadi pilihan sekunder dan arti aksi lama tidak berubah. Bayar Nanti menjadi default dokumen dengan pengecualian per item; rekening untuk item terutang dikosongkan dan dipilih saat pembayaran. Tautan kompatibilitas disebut **Biaya format sebelumnya**, bukan umur utang. Beta tetap `e2c476f`; jangan menyebut kandidat ini tersedia di Beta.

Bukti pemilik: 20 unit Biaya terarah, PostgreSQL sintetis dengan oracle bruto Rp422.000/kas Rp222.000/utang Rp200.000, GL eksak, replay dan rollback draf/nomor/audit. Review backend, frontend, arsitektur dan akuntansi sesuai dalam lingkup source. Temuan AppSec JSON bertingkat ditutup pada `1c4a7bc`. QA independen menyelesaikan matriks 390/1366: writer campuran/cutoff/replay pada `855b7b0`, penutupan bug klik pertama dan transport/rollback pada `a7ddd7c`, lalu preview/layout baca-saja final `19d4e9c`. Setiap arsip diverifikasi 381 blob. UI visual dan UX meninjau sendiri screenshot serta bukti QA dan menyatakan PASS terlingkup. Bug blur tanpa perubahan yang menelan klik pertama sudah diperbaiki; koreksi tag fixture berlebih dan locator dipisahkan dari bug aplikasi. Uji tambahan pemilik menutup periode terkunci/master berubah setelah preview dan replay setelah arsip; lihat catatan CI terarah untuk batas buktinya. CI penuh, deploy dan transaksi hosted kandidat belum dilakukan. Ubah/Koreksi posted, Duplikat dan Print tetap gap terpisah; belum diklaim tersedia.

Pemetaan data berikut memperjelas komponen pada baris Biaya yang sama, bukan rancangan impor atau tiruan tabel internal Kledo:

| Komponen sumber yang sudah terlihat | Padanan Lajur | Status pemetaan dan batas bukti |
|---|---|---|
| Nomor, tanggal, referensi dokumen | `draf_dokumen_biaya`: UUID per perusahaan, nomor teks maksimum 64, tanggal transaksi, referensi maksimum 160 | Makna header dapat dipadankan. ID sumber dan tipe/presisi API/ekspor Kledo belum diverifikasi; nomor bukan kunci deduplikasi impor. |
| Penerima dan Dibayar Dari pada dokumen | Penerima dan rekening pembayaran per `item_dokumen_biaya`, dengan snapshot nama dan akun | Transformasi header→item adalah tambahan yang diminta, bukan kehilangan relasi. ID master eksternal belum dipetakan; nama tampilan tidak boleh dipakai sebagai identitas. |
| Baris akun biaya, deskripsi, pajak dan total | Header 1–40 item, akun beban, uraian maksimum 420, jumlah `bigint` sen, tag maksimum 8×40 dan snapshot versi PPN | Padanan semantik; presisi/satuan sumber resmi dan aturan pembulatannya belum terverifikasi dari field UI saja. Nilai sumber wajib dipertahankan saat pemetaan migrasi disiapkan. |
| Bayar Nanti, jatuh tempo dan status pembayaran | Mode per item; tanggal pengakuan pada jurnal, jatuh tempo terpisah; pembayaran dan pembalik bertaut item asal | Campuran item merupakan pengecualian yang diminta. Termin Kledo belum mempunyai katalog padanan; status sumber perlu dibuktikan lewat sumber resmi yang sah. |
| Riwayat transaksi/pembayaran dan jurnal | UUID dokumen→item→pembayaran/jurnal, jejak audit append-only | Relasi target tersedia; ID/relasi sumber belum dianggap tersedia hanya karena tombolnya terlihat. Edit posted memerlukan pembalik/pengganti, bukan overwrite. |

Skema rebuild belum menyimpan provenance `(perusahaan, sumber, perusahaan_sumber, jenis_entitas, id_eksternal)` untuk impor. Kunci request runtime dan nomor dokumen bukan penggantinya. Pemetaan eksternal, versi sumber, hash/batch serta rekonsiliasi cutoff tetap gerbang sebelum migrasi histori; belum ada impor, ekspor massal, atau cutover.


### Detail → Duplikat — kandidat lokal terpisah

Baseline beku Simpan Biaya `f1a9d1d655c46b85c84c872b6dbfd98bf24e9dfa`; cabang berikutnya `fitur/duplikat-biaya-nov25`. Detail posted memuat aksi **Duplikat biaya**, sedangkan draf memuat **Duplikat versi tersimpan** di luar formulir. Aksi GET membuka input baru dengan UUID/kunci baru, revisi nol dan nomor kosong. Nilai item berasal dari JSON input asli, bukan bruto hasil PPN atau sisa pembayaran. Mode bayar dan pilihan PPN hanya usulan yang divalidasi ulang; tanggal awal hari ini WIB, referensi bukti/rekening/jatuh tempo kosong. Membuka, mengatur isian, pratinjau, Batal dan kembali tidak menulis data bisnis.

Banner memperlihatkan rujukan sumber saat ini serta status belum disimpan. Perubahan pada sumber tidak menyinkronkan isian salinan. Rujukan ini hanya konteks UI selama formulir; tidak ada klaim lineage permanen setelah simpan. Nomor, jurnal, pembayaran dan status sumber tidak ikut. Simpan eksplisit menggunakan writer baru yang sama seperti kandidat Simpan Biaya, bukan mengubah sumber.

Preflight pemilik: 6 unit Duplikat,13 domain/form dan5 direct-state PASS; PostgreSQL sintetis memverifikasi detail→Duplikat, identitas baru, nominal mentah, reset field, pratinjau Rp422.000 dan Tambah tanpa mengubah sembilan hash tabel bisnis. Bukti `evidence/duplicate-targeted-pg.log`. Review backend dan frontend source sesuai setelah guard principal/sesi saat render dan label revisi sumber diperjelas. QA independen menyelesaikan posted/draf/parsial/lunas pada 390/1366, source dan pembayaran lama tetap; satu clone disimpan eksplisit lalu dilunasi untuk setup kasus lunas. Perbaikan navigasi baca-saja ada pada `e4627a6`, dengan 10 kelompok terarah lulus dan penggunaan ulang bukti source diperiksa. Belum tersedia di Beta, belum push/deploy/full CI.

**Ubah posted masih desain, bukan fitur tersedia.** Keputusan akuntansi tahap awal: hanya seluruh item terutang, tanpa riwayat alokasi pembayaran termasuk pembayaran yang telah dibalik. Tunai/campuran/sebagian/lunas diblok. Perubahan harus memakai pembalik GL asli dan pengganti atomik, alasan, lineage, periode sah dan laporan cutoff. Oracle A111k/B111k dengan bayar30k padaA lalu usulan A20k/B111k wajib ditolak per item; jumlah gabungan tidak dapat menutupi kurang bayarA. Detail teknis nomor/tanggal dan migrasi belum diimplementasikan.


### Penutupan terlingkup Duplikat

Aplikasi Duplikat final `e4627a6763e1dbd45f941c63d36ebafea33f0d1e`; checkpoint desain `0efe16f` tidak mengubah aplikasinya. GET, susunan item, pencarian dan preview tidak menulis bisnis. AJAX hanya untuk aksi baca-saja form salinan; Simpan Biaya/Draf tetap POST native eksplisit. Full FormData dijaga, response yang usang/berubah/asing ditolak; skrip respons tidak dijalankan ulang. Batal → Back pada JavaScript normal lulus 390/1366 tanpa ERR_CACHE_MISS. Back dapat memuat ulang salinan awal, bukan menjamin seluruh edit yang dibatalkan dipulihkan.

Batas terbuka: tanpa JavaScript, Back setelah POST tetap dapat memunculkan konfirmasi resubmit/ERR_CACHE_MISS. Form biasa di luar salinan masih mempertahankan perilaku native sebelumnya. BFCache asli tidak teramati; cabang pemulihannya diuji melalui simulasi. Banner HP panjang dan label UUID pada pilihan pajak legacy merupakan polesan lanjutan, bukan klaim sudah setara seluruh field Kledo.

Bukti QA kanonis: `evidence/duplicate-qa/independent-duplicate-final-report.md` dan `.json` pada `/private/tmp/lajur-audit-b120576-uyzgdcto`. Bukti ledger clone berasal dari `ff62ea5`; bukti respons/Back/native-submit yang ditahan di browser berasal dari `e4627a6`, dengan kesetaraan writer/parser/JSON diverifikasi. Bukan bukti transaksi hosted. Detail desain Ubah tersedia terpisah di `KOREKSI-BIAYA-DESAIN.md`; kode Ubah posted belum tersedia pada kandidat Duplikat ini.


### Prototipe Ubah pada cabang terpisah — belum Beta

Peta kanonis di dokumen ini tetap dipakai; tidak ada peta Kledo kedua. Implementasi lokal0014 menutup sebagian gap Ubah dari riwayat: detail→Ubah→Simpan perubahan sekali, alasan, nomor logis/versi, tanggal asal tetap, before/after nominal+akun+utangpenerima, original GL immutable/reversal/replacement atomik. Hanya seluruh item terutang tanpa riwayat pembayaran; cash/mixed/sebagian/lunas/pernahdibalik belum didukung dan diblok eksplisit. Tanggal asal harus masih dalam periode terbuka; cutoff sejak tanggal tersebut berubah mengikuti koreksi. Detail lama tetap terbaca, pembayaran melalui versi terbaru, reader mengenali lineage meski flag tulis mati.

Status **prototipe lokal, belum tersedia di Beta**. SQL/API/reader/PPN/race/restore telah lulus tes pemilik terarah; review source independen BE/DB/FE/UX/AppSec menutup temuan masing-masing. Browser QA independen aktif pada arsip3d47;4 kelompok baca390/1366 sudah PASS, Simpan native/final masih berlangsung dan belum dianggap lulus keseluruhan. `CI-TERTUNDA.md` memisahkan bukti prototipe yang source-nya identik dari final, dan seluruh gerbang yang masih tertahan. Tidak ada migrasi histori, Kledo write, push atau deploy. Print dan dukungan Ubah dokumen berbayar tetap gap terpisah.


CheckpointUbah3d47: QA mandiri menuntaskan4 kelompok baca+8extension dan dua Simpan native390/1366 (131k→132k), replay/konflik/tablama/immutableGL+payment/lineage/rekonsiliasi PASS terlingkupfixture. P2hierarki tombol dan P3formatwaktu audit ditutup melalui patch presentasi saja; finalpemeriksaanread-only masih ditunggu. Cakupan hosted/fullCI tetap belum; Ubah cash/mixed/partial/lunas tetap tidak didukung. Detail bukti dan batas fixture reversed ada diCI-TERTUNDA.md.


Penutupan lokal Ubah: aplikasi4df3165,18 kelompok QA terarah PASS dengan dua koreksi native390/1366, dan penutupan UI visual P2/P3 selesai. Alur teruji: Biaya → detail biaya seluruhnya terutang tanpa riwayat pembayaran → Ubah → isi alasan/perbaiki item → Simpan perubahan; kembali ke nomor logis yang sama dengan versi berikutnya. Print serta Ubah dokumen tunai/campuran/berbayar tetap gap terpisah. Belum tersedia di Beta; CI penuh, wiring0014 portable dan gerbang rilis masih tertunda. Sumber peta kanonis tidak berubah dan tidak ada pemetaan ulang Kledo.


### Sambungan riwayat dan prototipe campuran0015

Sambungan Duplikat c36019f ditutup pada fixture:10 kelompok QA390/1366 dan own-pixel UI PASS. Posted memakai nomor akar/versi dokumen; draf memakai revisi tersimpan; pilihan versi historis tidak dialihkan ke leaf. Tidak ada write sebelum Simpan. Sourceupdate bersamaan/hosted tetap belum diuji pada fase ini.

Prototipe0015 berikut hanya memperluas Ubah campuran yang belum pernah memiliki pembayaran AP: penerima/rekening/bruto kas asal tetap, item asal dipertahankan, AP baru dapat ditambah. Biaya, utang dan Dibayar langsung(bruto) dibedakan; label server benar sebelum JS. Tes pemilik SQL/HTTP/regresi/restore lulus terarah; QA exact da4 menutup10 kelompok390/1366 dan UIvisual9 screenshot PASS terlingkup. Dua Simpan native menghasilkan biaya141k/AP30k lalu142k/AP31k dengan kas tetap111k, sumber/pembayaran lama tetap, GLcontrol0. Partial/lunas/pernah dibalik tetap tidak ditawarkan Ubah; Duplikat tetap transaksi baru, bukan pemindahan pembayaran. Belum tersedia di Beta; tidak ada CI penuh/push/deploy.


Penutupan 0015 exact `da4efac0ae74edb4710787992cbf5419558e8dae`: matriks dan bukti normal entry terdapat di CI-TERTUNDA.md. Uji mencoba Biaya → detail campuran tanpa riwayat pembayaran AP → Ubah → sesuaikan AP/tambah item AP/alasan → Simpan perubahan sekali. Item kas asal dipertahankan; upaya menurunkan bruto kas ke110k dari111k diblok sebelum simpan. Jurnal asal tetap, versi baru dan pembalik berjejak, repeat/retry tidak menambah posting. Ini hanya fixture, belum cara mencoba di Beta. Gap Print dan Ubah pembayaran sebagian/lunas tetap terbuka; source desain 0016 tidak dianggap fitur tersedia. Tidak ada pemetaan Kledo kedua, write Kledo, migrasi data nyata atau cutover.


### Kandidat parsial0016 — QA belum selesai

Baseline peta Kledo tetap kanonis. Gap spesifik Riwayat→Ubah kini dilanjutkan pada cf2c373 untuk dokumen sebagian dibayar, termasuk campuran: satuSave, pembayaran pada item asal, bruto/floor/pembayaran/sisa terbaca sebelum simpan dan auditversi terhubung. A20<paid30 ditolak tanpa mengubah B; A50/B111 menyisakan131. Preflight pemilik mencakup PPN, tanggal, rollback, replay, isolasi, kas campuran, caller dan restore. Hasil per alur/SHA/lingkungan ada di CI-TERTUNDA.md; QA390/1366 sedang menguji source exact, bukan diklaim lulus dari log pemilik. Sumber yang sudah seluruhnya lunas tetap tidak ditawarkan Ubah; koreksi sah dari parsial hingga Lunas serta pembalik yang membuka kembali telah diuji lokal. Tidak ada data Kledo atau cutover.


### Penutupan koreksi parsial — fungsi lokal lulus, rilis tertahan

Aplikasi4ee3862510d99b57270be7f4540279ab86ccb3c0: Riwayat→detail→Ubah menerima sumber sebagian dibayar, satuSave; A20<paid30 ditolak tanpa mengubahB, A50/B111 menyisakan131. Dua versi koreksi asli, pembayaran10 dan pembalik original30 diuji melalui browser; sisa131→121→151 dan kontrol0, pembayaran/jurnal asal tetap. Duplikat tidak mewarisi nomor/pembayaran/jurnal. P2 konteks form bayar/pembalik ditutup: nomor logis, versi dan item terbaca di390/1366. Batal/isi tanpaSubmit tidak menulis. Laporan17kelompokCF2 dan addendum5baca-saja4ee terpisah, dengan reuse source yang diverifikasi; lihat matriks CI-TERTUNDA.md. Ini menutup gap lokal, bukan klaim tersedia diBeta atau seluruhparity Kledo.

Edit dokumen yang sudah seluruhnya lunas dan Print belum tersedia; parsial yang sah dapat mencapai Lunas, pembalik dapat membukanya kembali. Peta kanonis tidak digandakan dan fieldmigrasi/provenance yang belum terverifikasi tetap seperti batas sebelumnya. Tidak ada Kledo write, migrasi histori nyata atau cutover. Arahan push/deploy terbaru mengikuti gerbangCI yang tetap berlaku; statusremote dirujuk ke checkpoint, bukan dianggap sukses otomatis.


### Rilis nyata81d9637

Beta accounting kini menjalankan source yang sama dengan QA penutupan: Tambah Biaya→Simpan Biaya sekali, opsi Bayar Nanti dan fleksibilitas item; daftar/detail→Duplikat tanpa simpan otomatis; detail→Ubah untuk cakupan unpaid/campuran/parsial yang didukung. Pembayaran tetap pada item sumber, jurnal lama utuh, nomor logis/versi dan konteks bayar terlihat. Dokumen sumber seluruhnya lunas tetap diblok eksplisit; partial yang sah dapat mencapai Lunas. Tidak menambah langkah wajib atau membuat peta Kledo baru.

Deployment c63d6e34 SUCCESS/SHA81, migrasi0016 dan flag Ubah1 diverifikasi. Backup dan pemulihan internal schema13, hash sumber, jurnal, AP dan isolasi lulus sebelum dibuka kembali. Hosted publik/login/proteksi signed-out diperiksa; transaksi hosted setelah login BELUM DIUJI. User memberi pengecualian CI penuh untuk rilis ini saja. Rincian bukti dan utang pengujian ada di CI-TERTUNDA.md; hasil fixture tidak diganti label menjadi hosted/full CI.


### Gap aktif sesudah rilis81

Ubah seluruh-item Bayar Langsung sedang ditutup pada kandidat lokal0017, dengan rekening/nominal/penerima/beban/pajak editable dan dampak bank D−K; unit/SQL/HTTP terarah lulus, QA browser menunggu. Beta81 belum berubah. Ubah utang yang kemudian lunas tetap batas berbeda. User meminta format tanggal tampil25-11-2026 dan Hapus sepertiKledo: satu konfirmasi, hilang dari daftar/pencarian aktif serta perhitungan laporan, tanpa jurnal manual. [Panduan resmi Hapus Biaya](https://kledo.com/cara-menghapus-biaya-expense/) mencakup Unpaid/Partial/Paid dan catatan Kas & Bank terkait; [Audit Kledo](https://kledo.com/audit-log/) mengonfirmasi aktivitas penghapusan dicatat. Tidak membuat peta kedua atau mengakses/tulis data Kledo. Tanggal/Hapus masih aktif, belum fitur yang tayang.
