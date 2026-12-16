# Audit performa seluruh jalur halaman Lajur — PR119
Status implementasi: RELEASED. Audit sumber lintas modul selesai; verifikasi runtime berlapis, bukan klaim seluruh layar/status telah diuji browser.

## Identitas dan batas
PR https://github.com/hadimulyautama/lajur/pull/119
Baseline118: 1be3841dfd593ca3749d64b344afa81ea44a1a2e.
Head yang diuji: 8dcbc143d3c0daefd97c64a62e272de29e1ffc99.
Merge/runtime: 4da76f26f287cc11c334dceb1fb74ee809a25a78.
Tree produk keduanya: 403dae13e0ae4103b951b199a2899be9cb9c20cb.
Railway web: 55065a97-f042-42ee-8300-41cd5f0d601a, SUCCESS 2026-12-16T10:10:50.840Z, satu replica Online, nol pending work.
Patch2cd8f5c8-137b-4022-b42e-fc2903a3d106 hanya mengubah source SHA web. Tidak ada DDL, view, indeks, flag, kredensial, volume atau migrasi. Skema tetap0076.
DB deployment298feac5-9b95-44aa-b6f1-5d906c089365 dan volume47a0f73c-dd74-48fa-ad5c-c04c4a37b5a3 tidak berubah.
Rollback aplikasi118 tetap kompatibel; tidak mengembalikan database atau menimpa transaksi.

## Cakupan
Sensus sumber: 329modul Python,2962fungsi,1088situs SQL statis,111sumber frontend dan99Rust. Ada501registrasi,283jalur GET non-API termasuk alias/selector/status; ini bukan283layar unik. Penelusuran dependensi mencakup daftar, tambah, detail, edit, duplikat, koreksi, pembayaran, retur, laporan, administrasi dan nested routes; kedalaman jalur UI6/API7. File source-census.json, source-modules.json, frontend-source-review.json memuat rincian.
Native census kandidat pada fixture:216observasi route/mode,201diukur,15memerlukan input/fixture sah,0runtime failure;149varian belum dieksekusi dalam census itu. Bukti tersebut mencakup varian metadata yang kemudian ditolak, sehingga dipakai untuk cakupan/fungsi identik, bukan latency versi final. Tidak menganggap source audit sebagai browser QA.
57file frontend non-test ditinjau terarah; tidak menemukan setInterval/refetchInterval. Debounce/AbortController dipertahankan. Refetch fokus operasional yang memang dirancang tidak dihapus tanpa bukti.
Rust DAO sudah memiliki semaphore2 dan deadline acquisition/connect/statement/idle/whole-call/close; tidak ditambah pool tanpa batas.
Tidak ada benchmark100ribu/1juta/10juta atau100pengguna. Tidak ada pengukuran rendering browser final maupun smoke setelah login hosted karena browser resmi tidak tersedia.

## Temuan dan tindakan
|ID|Modul/prioritas|Akar/file/fungsi|Solusi dan bukti|Status|
|---|---|---|---|---|
|P119-01|Pengiriman/P1|rebuild/app/penjualan47_preview.py:_Preview, probe metadata identik berulang dalam satu preview|Cache whitelist query metadata dalam preview milik request; read tak dikenal membersihkan cache, perintah/escape menonaktifkan; preview selalu rollback dan koneksi tutup; Save tetap transaksi baru. Final ABBA10:273–274→66–67SQL; p955895.850→2098.725ms, turun64.4%.|RELEASED|
|P119-02|Aset/P1|aset_susut_posting.py:journal_proofs dan aset_susut_koreksi.py, bukti header/nomor/kaki jurnal per item|Batch UUID unik, header/nomor+legs2query, kosong0; original cardinality dan source/date/actor/number/leg validation utuh. Native120journalproof240→2query, hash header/legs identik, tenantB0baris.|RELEASED|
|P119-03|Pembelian Aset/P1|pembelian_aset65_web.py, doc/detail/tax/options di snapshot terpisah|Satu snapshot RR/RO untuk context yang terkait, tetap pemeriksaan identitas baru sebelum respons. Edit/duplikat/finance GET tidak mengubah POST/writer/error flow.|RELEASED|
|P119-04|Bank/P1|rekonsiliasi_bank_api.py, preview sampai50pasangan membaca bukti/kapasitas per pasangan|Batch5read setelah context; kumulasi kapasitas, predicate active/reversal, tenant dan urutan error tetap. Reuse native parity; inner review185→14SQL dalam kasus50pasangan; bukan finalHTTPp95.|RELEASED|
|P119-05|Bank/P1+P0guard|rekonsiliasi_bank_web.py:response_context, guard baru RW membuat hash metadata berulang|Guard tetap BARU dan pemeriksaan sesi setelahnya; snapshot baru RR/RO memungkinkan batch metadata existing, tanpa reuse keputusan akses lama. Native finalA108→46SQL/2.710→1.428detik; B109→46SQL/2.703→1.476detik. Dua observasi/tenant/varian, jangan disebutp95. JSONhash sama; A20baris,B0.|RELEASED|
|P119-06|Prepaid/P1|biaya_dimuka_web.py:hold, validasi periode satu query per tanggal|UNNEST batch tanggal pengakuan+pembayaran; tanggal dedup, urutan error asli dipertahankan; writer recheck tak berubah.121tanggal→1query; parity dua principal dan detail/edit/delete200/1query,3tes delta first-error/dedup.|RELEASED|
|P119-07|Aset frontend/P1|frontend_assets.py, LRU8 untuk9entry+default menyebabkan eviction bolak-balik|LRU16 hanya metadata/file hasil build immutable, bukan data tenant, akun, saldo atau otorisasi. Konten,URL,header tetap. Tidak ada klaim percepatan rendering browser.|RELEASED|
|P119-08|Katalog/P1|catalogue_reads118.QUERY biaya hash/sort; hipotesis groupedquery|DITOLAK. EXPLAIN timing1687→506ms menyesatkan untuk latency biasa. Normalmedian482→491ms, TIMINGOFF495→494–501ms, tempread17728/tempwrite1983blok vs0. Kode kembali byte-identik118. Earlyprime juga ditolak: bank109→110query tanpa manfaat.|VERIFIED_REJECTED|

## Hasil final yang sah
Fixture milik run, PostgreSQL18.7,.5CPU/500MB, satu pengguna sequential, ABBA10/20observasi pervarian, dataset/config sama. Jalur ASGIHTTP dengan socket principal seam untuk benchmark final; bukan latency internet/TLS/Rust/browser.
|Ubah Pengiriman|Baseline|Final|
|---|---:|---:|
|p50ms|5830.432|2077.531|
|p95ms|5895.850|2098.725|
|p99/maxms|5896.391|2100.621|
|SQL/request|273–274|66–67|
|medianCPUcontainer/requestms|2924.825|1031.103|
|medianCPU Python/requestms|167.153|151.929|
|physicalconnections|3–4|3–4|
|medianRAMcontainer sesudahbyte|340451328|341155840|

CPUcontainer turun64.7% pada workload itu. RAM hampir sama, sedikit lebih tinggi; tidak mengklaim hematRAM. Angka container mencakup beban fixture, bukan atribusi CPUPostgreSQL hosted terpisah. Kontrol Biaya37SQL,Produk15,Kontak15 tidak berubah; variasi waktu kecil bukan perbaikan universal.
Target250ms belum tercapai untuk semua operasi. Query metadata katalog yang tersisa dan beberapa jalur agregasi/list memerlukan profil volume representatif; tidak ditutup dengan cache saldo kedaluwarsa atau indeks spekulatif.

## View dan indeks
Tidak ada view/index baru dalam119 karena belum ada bukti plan representatif yang mendukung tambahan tersebut. Indeks bank company/evidence dan company/journal/ordinal sudah ada. Probe indeks temp200riburow bukan bukti untuk tabel kanonis/RLS. Review selanjutnya: sort/offset ledger besar, agregasiLATERAL daftaraset sebelumLIMIT, skala klasifikasi laporan dan query metadata katalog. Jangan menganggap ini regresi terkonfirmasi tanpa workload setara. View biasa tidak mengurangi banyaknya perjalanan database dengan sendirinya.
Jurnal tetap sumber kanonis; tidak ada materialisasi saldo/readmodel/cache data lintas request yang perlu invalidasi baru.

## Integritas, QA dan binding
- Final native49769941665/job153325894437/source7779a9e3d8f04e3bfa1c315cc8b02c1f17c66414:canonical facts unchanged, fresh guard3cases,2tenant JSONparity,41delta focused total yang dipakai ulang sesuai scope.
- Native TLS/Rust18control49759532055:verifiedTLS1.3 login,Rust report/assets canonical,forged/scope denial,tenantBsentinel,close/reopen withoutfinancialjournal,wrongCA/SAN503,recovery,connectionsreleased. Reuse implementasi transport tak berubah; jangan memakai latency varian grouped yang dibuang sebagai final.
- Journalproof49746697050 dan prepaid49760890684 dipakai ulang hanya scope identik.
- Blobmap687file produk nativefinal vs head8dcbc:0perbedaan. Merge tree sama.
- Mandatory targeted954tests/84groups lulus pada8dcbc,run49770186658/job153326674465. Readpathunit49770166189 lulus termasuk frozen baseline/QUERYhash dan freshguard. sales-uijobSUCCESS tetapi langkahbrowserSKIPPED unchanged; shared-native SKIPPED unchanged. Tidak fullCI.
- Semua fixture selesai dibersihkan; receipt memastikan container,volume,credential sementara dan imageowned hilang. Tidak ada transaksi Beta untuk QA.

## Pascarilis
Railway runtime exact4da76f26, deployment55065a97SUCCESS/Online, satu replica, nolpending.
Log healthGET200 pada10:10:48.244UTC. Empat runner recurring41,prepaid41,biaya58,aset62 selesai, eligible2/scanned2,healthupdates2,error0,timed_outfalse,selected0/committed0 masing-masing. Ini bukti scan, bukan bukti seluruh jatuh tempo terposting.
Public webreader tidak dapat mengakseshealth/login; tidak dicoba lewat jalur pengganti. Belum ada bukti assetGET atau alur setelah login pada deployment ini. Bundle asset unchanged+build/gatepassed, jangan diklaim browserhosted telah diuji.
HTTP proxylogs masih kosong pada jendela awal; tidak ada p95hosted bermakna. Ukur trafik sah dengan rasio>1detik perendpoint+totalrequest setelah sampel cukup; jangan membuat beban produksi hanya untuk angka.
