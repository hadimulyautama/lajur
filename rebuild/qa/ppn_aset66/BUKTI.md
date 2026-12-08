# PPN per item Pembelian Aset — kandidat 8 Desember 2026

Baseline Beta #77 `b05b90a30a7a4609cf6ac5d532de1fbaef7c87af`, schema0065. Kandidat terisolasi `fitur/ppn-pembelian-aset-des8`; belum dipromosikan pada checkpoint ini. SQL0066 `80a64a5e09d6597234c2088cc6670d51caf06e67cb75cdfe37f4d4aeef36ebba`. Exact aplikasi/PR, targeted remote dan deployment dicatat pada receipt promosi sesudah kandidat dibekukan; CI penuh **tidak dijalankan**.

## Kontrak dan penggunaan ulang

- Form Catat Tagihan pada workspace Pembelian Aset: pilihan PPN per barang, harga termasuk/belum termasuk, Masukan atau menambah nilai aset, konfirmasi pajak belum dicatat termasuk DP/termin. Satu Simpan, dampak inline, Batal tanpa tulis.
- Kalkulator pajak netral dipakai Pembelian Barang60 dan Aset66. Katalog perusahaan/arah beli serta versi tanggal faktur; bukan tarif hardcode. Hanya umum terutang/nol; metode lain ditolak tanpa fallback.
- Bruto parent untuk utang/DP/pembayaran; cost anak untuk register dan penyusutan. Jurnal kanonis anak 2/3 baris, parent tidak menambah jurnal. Settlement27 dan DP65 tetap satu mesin. Context pajak privat terikat tenant/backend/transaksi/dokumen/unit dan dibersihkan sebelum commit.
- Profil akun dan seluruh pengakuan aset mengambil mutex transaksi per perusahaan sebelum request/dokumen/unit/akun. Mapper anak reentrant; tidak mengambil SHARE table lock lalu upgrade INSERT. Membatasi balapan pemetaan saat commit, bukan larangan pemetaan sesudah commit.
- Pembalik mempertahankan jurnal asal. Riwayat pembayaran/alokasi atau rencana penyusutan tetap menahan pembalik pengakuan. Tidak ada refund/koreksi settlement baru.

## Bukti sintetis yang tersedia

Semua nominal berikut fixture, bukan data usaha atau penetapan tarif pajak HMU. PostgreSQL18.7 native, role aplikasi/Sistem asli dan TLS verify-full. Receipt privat lokal tersimpan pada runtime integrator `ppn66`; tidak berisi dump/kredensial di repo.

1. Main finance: neto100jt + PPN12jt = utang112jt; dua unit cost50jt + VAT6jt masing-masing. DP20→92jt, bayar30→62jt, pembalik bayar→92jt. Retry tidak menggandakan. Dua register terverifikasi dan AP=GL.
2. 22 pemeriksaan kasus: harga inklusif, kapitalisasi, campuran4unit, VAT2sen/4unit=[1,0,1,0], tarifnol, noVAT65, tanggal/konfirmasi, context/helper privat, collision unit kedua menggagalkan seluruh transaksi, retry bersamaan satu event, perubahan/arsip katalog, tenant/akun asing. Bukti terdahulu dipertahankan; resume hanya setelah receipt jelas.
3. Delta final mutex: latest unsupported dengan older supported ditolak, dua nonce satu dokumen satu pemenang, noVAT+replay, periode ditutup pada setup fixture→preview/writer ditolak→periode dipulihkan, guard histori pembayaran, dua urutan race mapper/pengakuan. Timeout mapper/ack rollback; setelah mapper commit, pengakuan memeriksa ulang dan ditolak tanpa jurnal. TenantB mencapai validasi akunnya sendiri, tidak terblokir mutex A; fixtureB tidak mempunyai chart aset lengkap, bukan bukti posting sukses pada B.
4. Exact snapshot/fingerprint Pembelian Barang65 vs66 identik untuk noVAT, inklusif/eksklusif dan Masukan/kapitalisasi. Satu master pajak sintetis identik ditambahkan hanya ke clone pembanding65 dan target66; tidak ada posting stok/keuangan pada uji baca ini.
5. Browser Chromium1366 terang/390 gelap melalui login/CSRF/pilih perusahaan dan app.main asli: buat Pembelian langsung dua unit→Penerimaan→PPN→Batal, dua input salah422 tetap terisi, satu Simpan303→dua register/two balanced three-leg journals, detail nilai buku50jt; tenantB404/409 dan snapshot tidak berubah. Empat fase lulus pada pin sebelum mutex; business UI tidak berubah, final read-only reconciliation dipisahkan.
6. Unit terarah294 lulus (238 bukti modul tidak terdampak+56 delta fake footprint66); policy21 lulus. Delta SQL/pin final9 envelope/gate/source dan18 operator lulus. Ini bukan CI penuh atau seluruh pengujian integrasi.
7. Worker66 aktual dengan dua antrean Sistem kosong: selected/committed/errors0, health2perusahaan siap, fakta finansial tetap, koneksi ditutup. Tidak membuat rencana atau dispatch penyusutan baru.
8. Operator final op `a38910a67ae64948933f1780d9f51ba5` dijalankan sekali di fixture cold. Source185/target186 tabel, registry62→63,4sequence dan seluruh fakta lama selain marker tetap, metadata/ACL dan System bindings tepat, context0. Cadangan dan restore source185 dan target186 lulus, kedua restore dikarantina. COMPLETED/UNFROZEN, tanpa lease/proses tertinggal. Ini same-cluster restore, bukan PITR atau lost-volume recovery.

Dua cacat kandidat ditutup sebelum promosi: alias record pada guard pembalik rencana, dan race pemetaan akun. Kegagalan harness (field details tertutup, versi pajak mundur ditolak, observer SELECT periode privat ditolak, chartB belum ada) dicatat sebagai demikian dan tidak diberi GRANT/bypass atau dinyatakan cacat Beta.

## Batas dan rollout

PPN awal mensyaratkan tanggal faktur=pengakuan; penerimaan/penguasaan boleh lebih awal. Tanggal tidak digeser. NoVAT mempertahankan kontrak tanggal/fingerprint65. PPN DP/Faktur Pajak, nilai_lain/fasilitas/khusus, penerimaan parsial dan refund di luar cakupan. Hosted POST, Safari/WebKit/HP fisik dan load representatif belum diuji pada fase ini.

Promosi resmi: reader66 flag/worker0 pada schema65→readerDB66 dengan volume PostgreSQL existing→drain pembaca lama→backup/restore dan migrasi0066 atomik→readback60checks/queue→aktivasi flag bila antrean aman→SHA/health/HTTPS/heartbeat. Tidak mengaktifkan backlog lama yang belum disetujui. Setelah0066, rollback minimum reader66 dengan flag0; tidak kembali ke reader65 atau menghapus fakta/schema. Tidak ada full CI, transaksi Beta nyata, Kledo atau integrasi Flow.
