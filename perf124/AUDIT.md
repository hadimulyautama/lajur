# Audit ulang performa dan kapasitas Lajur
Tanggal bukti:16Desember2026. Status VERIFIED untuk pengukuran berikut, bukan tanda lulus beban besar dan bukan rilis produk baru.
Runtime dasar #122 dbcda8ede36e9d6091329b7be7a7d79f0c96097d, skema0076.
Source diagnostik f9f39f4c21d3813df25c3f648a4539c681b021dc.
648blob aplikasi/Rust/React/kontrak/migrasi/requirements/image cocok dengan produk; perbedaannya hanya bahan diagnostik, bukan penulis finansial.
Run https://github.com/hadimulyautama/lajur/actions/runs/49800174220 (job153429965188) SUCCESS berarti pengumpulan bukti dan cleanup selesai. Ada1hasil halaman tertahan pada beban5; jangan menyebut beban aplikasi lulus hanya dari statusjob.
Nomor124 dalam nama folder hanyalah IDdiagnostik; tidak adaPR/rilis124 dari audit ini.

## Apa yang dilakukan
Dua tenant sintetis pada PostgreSQL18.7, jaringan none, tanpa port publik, tanpa data Beta. Dibentuk83.110jurnal TAMBAHAN beserta166.220kaki melalui lajur.posting_draf, bukan INSERTlangsung ke ledger atau menonaktifkan validasi. TenantA63.110,TenantB20.000, source/audit/nomor mengikuti writerexisting.
Target persiapan100.000 belum tercapai dalam anggaran475,23detik; jangan membulatkan83.110menjadi100ribu. CPU2hanya untuk persiapan. Sebelum mengukur HTTP/SQL, kontrolDocker mengonfirmasi CPU.5 danRAM500.000.000byte.
Jurnal tersebar pada bulan fixture yang sama; dataset besar berupa jurnal legacy. Produk, stok, utang, aset dan sumber komersial tetap fixture kecilexisting. Bukan100ribu transaksi campuran riil.
Rekonsiliasi jumlah dan debit/kredit seed serta penolakanRLS antarperusahaan lulus. Tidak ada penulisan ke Beta, perubahan skema/izin, ataupun fullCI. Suite bisnis yang kodenya tidak berubah dipakai ulang.
Container, volume, state sementara dan tagimage milik run telah dihapus.

## Pengukuran halaman
Tabel berikut adalah5pembacaan hangat perjenis, satu pemanggil. Median/maksimum lebih jujur daripada mengklaim p95presisi dari5contoh.
|Jalur|Medianms|Maksimumms|SQL/request|
|---|---:|---:|---:|
|Jurnal Manual|388,764|976,797|31–32|
|Jurnal Umum halamanawal|394,646|472,366|34|
|Jurnal Umum halamanjauh|414,501|469,151|34|
|Buku Besar Expanded akun1110|899,116|901,536|41|
Cold HTTP pertama JurnalManual1052,111ms; shell awal31,9ms. Ini memperlihatkan kerangka dapat muncul jauh sebelum data siap. Colddi sini berarti aksesHTTP pertama proses, bukan pengosongan pagecacheOS.
QueryDAO Neraca4102,986ms dan ArusKas3860,761ms. Angka ini SQLtenant yang sama dengan RustDAO, belum mencakup HTTP/Rust/proxy/browser. Keduanya mengembalikan hasil; pengukuran itu bukan pengulangan oracle lengkap laporan pada skala besar.

## Permintaan bersamaan
Campuran empat jalur di atas,20request/burst, tanpa thinktime, dua principal yang sudah ada:
|Serentak|p50ms|p95ms|p99/maksms|Throughputreq/s|Hasildata tertahan|
|---|---:|---:|---:|---:|---:|
|1|408,617|910,573|913,169|1,818|0/20|
|5|6406,749|9703,730|10795,696|0,816|1/20|
SemuaHTTP200; satu respons memuat pesan kegagalan data. Keberhasilan tidak dinilai hanya dariHTTP200. Penyebab exception internal satu respons ini belum terekam, sehingga tidak disebut pastiOOM atau timeoutSQL.
Uji dihentikan pada batas kesalahan ini;10/25/50/100serentak belum diuji untuk dataset besar. Fixture kecil3.111jurnal sebelumnya mencapai10serentak:p95=10609,802ms,0gagal; dihentikan pada batas10detik. Keduanya bukan angka kapasitas100pengguna produksi.
CPUaplikasi,PG dan client uji berbagi.5CPU, berbeda dari dua layanan Beta terpisah yang masing-masing.5CPU. Tidak mengekstrapolasi langsung ke kapasitas produksi. N20adalah observasi eksploratif, belum SLA stabil.

## Temuan dan prioritas
### P124-01 — P1: biaya pemeriksaan kesiapan masih dominan (VERIFIED)
File:rebuild/app/jurnal_umum_gate.py:ready; financial_startup74.py:ready; read_snapshot95.py:_checks; metadata_catalogue.py:checks; next110_startup.py:pinned/reference.
Profil loader pada dataset besar399ms;292ms di rantai ready (sekitar73%). Pada fixture kecil384dari432ms(sekitar89%). Nested cumulative calls bertumpang tindih; jangan dijumlahkan. Profilcallerasync hanya menampilkan menunggu eventloop dan bukan atribusiCPU worker.
Cache120mengurangi hashDBidentik tetapi bukan seluruh biaya kontrak/sumber/probe. Cache60detik dan stampWAL konservatif dapat memerlukan validasi penuh lagi setelah perubahan. Biaya ini tetap ada ketika query daftar transaksinya cepat.
Solusi yang disarankan:profil leaf tambahan, reuse kompilasi sumber immutable/hasilparse yang benar-benar sama, dan perbaikan invalidasi kontrak yang sah. Keputusan sesi/peran/tenant dan data akuntansi tidak dicache. Belum ada perubahan kode dari audit ini, belum ada metrikafter/perbaikan yang boleh diklaim.

### P124-02 — P1: sort dan OFFSET pada histori jurnal (VERIFIED)
File:rebuild/app/jurnal_umum.py:GENERAL_SQL.
PlanRLSyang sebenarnya memindai63.118jurnal tenant dan membuang20.002tenantlain.
Halamanawal20,749ms,topNheapsort30KB; halamanjauh82,577ms,externalmerge5072KB,tempread634/tempwrite636blok.
Solusi kandidat:uji compositeindex sesuai company,diposting_padaDESC,idDESC dan paginationberbasiskey bila sesuai navigasi. OFFSETtetap linear walau sort dihindari. Indeks belum ditambahkan; harus dibandingkan plan/waktu biasa, biaya tulis dan kompatibilitas seal. Indexbaru mengubah metadata yang dipin, sehingga bukan perintahDDLmanual keBeta.
View biasa tidak mematerialisasi hasilsort atau menghilangkanOFFSET.

### P124-03 — P1: daftar manual menyaring histori terposting berulang (VERIFIED)
File:rebuild/app/jurnal_umum.py:LIST_SQL.
Plan80,165ms memindai63.119draf dan63.118jurnal untuk menghasilkan legacydraft yang belum terposting; bagian jurnal_manual terbaru memakai indeks yang sudah ada.
Solusi kandidat:proyeksi unposted yang tetap mengikuti writer/sumber atau query terarah yang menghindari memindai seluruh histori, hanya setelah pembuktian. Tidak menyembunyikan draf atau mengubah jurnal. Tidak ada view/indexspekulatif yang dirilis.

### P124-04 — P1: perhitungan runningbalance seluruh histori akun (VERIFIED)
File:rebuild/app/buku_besar.py:SUMMARY_SQL,DETAIL_SQL,read,details.
DETAIL_SQL memakai row_number,sumrunning,countwindow atas seluruh aktivitas akun sebelum memilih halaman20baris. SatuSQL pada coldload475,284ms; halamanhangat median899,116ms.
Solusi kandidat:paginasi baris lebih dahulu dengan carry/saldo sebelumnya dan total yang direkonsiliasi dalam snapshot yang sama; indeks/summary bila planmendukung. Jangan mengganti runningbalance dengan saldo20baris atau menampilkan total parsial. Saldo kanonis tetap sumber kebenaran.

### P124-05 — P1: Neraca ikut membentuk klasifikasi ArusKas (VERIFIED sumber+timing, besarnya kontribusi spesifik belum dipisahkan)
File:backend/src/persistence/dao/canonical_reports.sql.
Querymembentuk balanceDANcash/provenance/batchprojection walaukindhanya memilih satu laporan; kinddipakai sebagai atributoutput. SQLdua mode≈3,86–4,10detik pada fixture ini.
Solusi kandidat:pisahkan pekerjaan khusus laporan yang diminta sambil mempertahankan kontrol jurnal/cutoff/fingerprint/DTOyang diwajibkan. Jangan mengisi field yang dilewati dengan nolpalsu, mengurangi validasi atau memaksaunmappedkeoperating. Pisah queryharus direview pada Rustservice dan kontraknya. Belum ada beforeafteroptimasi terverifikasi.

### P124-06 — P1: tekananCPU/memori dan disksementara pada burst (VERIFIED gejala; penyebab kegagalan halaman belum terbukti)
Pada5serentak,CPUcontainer12,243detik/24,495detik≈.5core(seluruhbudget); throttlingbertambah. PeakRAM499.998.720byte mendekati limit500MB; ini memorycgroup gabungan termasuk cache, bukanRSSaplikasi saja dan bukan buktiOOM.
Tempdisk bertambah270.777.079byte(≈258,23MiB),42file selama pembacaan/burst; tanpa deadlockatau lockwaitteramati. Capture ini mencakup semuaquery, bukan atribusi seluruhnya ke satuquery.
Solusi:kurangi pekerjaan/query/sort perrequest, lalu ukur antrean dan batas konkurensi yang wajar. Jangan menaikkan work_memglobal karena beban bersamaan menggandakan konsumsi memori.
Identifikasi exceptionhalaman tertahan melalui observability/harness berikutnya yang sah; statusHTTP200perlu dibedakan dari data lengkap.

### P124-07 — P1: perjalanan koneksi dan snapshot (VERIFIED hitungan, leak tidak terbukti)
File:rebuild/app/web.py:_page/_principal; identity_pool118.py:lease.
Mayoritas3koneksi fisik/request; burst5memiliki2–4tergantung hasil request. Peak8koneksi dan5snapshot idle-in-transaction selama burst. Ini bukan bukti kebocoran; snapshot bisa menunggu kerjaPython, dan semuanya berada dalam fixture yang dibersihkan.
Solusi kandidat:kurangi koneksi identitas/duplikasi konteks melalui lease baca yang dibatasi dan direset dengan benar; ukur acquisitionlatency dan enforcebound. Jangan cacheizinatau mencampur role/tenant demi poolhit.

## Monitoring aktual
runtime-http-summary.json memuat62GET200 yang sah pada11:40–12:40UTC, tidak dipotong pagination. Diantaranya JurnalManual6observasi/3>1detik, JurnalUmum6/2, PembelianAset3/1,Prepaid3/1.
Ukuran sampel dan jenisakses/deploymentberbeda; bukan baselineSLA atau bukti regresi menyeluruh. GET200tidak menjamin bodydata berhasil.
Dalam seri60detik periodeitu, maxwebCPU≈.128core/limit.5,RAM182.235.136byte;PG≈.0866core,RAM120.299.520byte. Tidak tampak saturasi menetap, tetapi spikelebihsingkat tidak dikesampingkan.
Audit sumber/rute luas119dipakai ulang untuk cakupan identik; ini tidak menyulap216observasi lama menjadi seluruhhalaman/status sudah diuji volume83ribu.

## Rencana perbaikan dan batas
Urutkan:P124-01/07untuk biaya rutin;P124-04/05untuk agregasi;P124-02/03untuk halaman/histori. Ukur delta yang berubah saja dan pertahankan bukti exact.
Seluruh perubahan ini masih NOTSTARTED dari audit124, bukan IMPLEMENTED/RELEASED. Target250ms tetap sasaran yang diupayakan, bukan alasan menghilangkan validasi/fitur.
Belum ada benchmark100ribu lengkap/1juta/10juta,100akun nyata, bebanSavebersamaan, renderingbrowser, atau skala besarmodul komersial/aset/stok. Gunakan setelah bottleneckpertama ditangani dan resourceprofileditetapkan, bukan klaim kapasitas yang belum dibuktikan.
Dua percobaan harness sebelumnya gagal padaimport/syntax sebelum bukti yang dimaksud; kesalahanQA diperbaiki, status gagal tetap dicatat. Suitebisnis yang lulus tidak diulang untuk memperbaiki harnessitu.
Produkterakhir tetap #122; audit ini tidak memerlukan deploykosong. Tidak ada rilis, PRproduk, konfigurasi atau dataBeta yang diubah oleh eksperimen ini.
