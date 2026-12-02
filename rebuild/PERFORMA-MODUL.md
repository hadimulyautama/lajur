# Audit performa per modul — Lajur

Checkpoint 2 Desember 2026 WIB. Peta fitur Kledo tetap memakai [REGISTRI-FITUR.md](REGISTRI-FITUR.md).

Baseline aktif **rilis #42**, exact `4791eca65f1982c119dd9084499aeb260ab9f437`, Railway `a926b7be-b9e0-46fe-869e-35d70ac7d3b9` SUCCESS, PostgreSQL 18.7/schema 0032/101 berkas. Indeks Buku Besar #39 dan query Kas & Bank #41 tetap aktif. Source live dibekukan; belum ada pool, cache atau read model baru. Bagian lama di bawah adalah checkpoint pada sumber yang disebut.

## Audit koneksi baca — kandidat lokal, belum push/deploy

Kandidat `d6883ab` hanya mengubah dua rute baca. Koneksi identitas dipakai ulang dalam satu tahap request, tidak dibagi lintas request. Tiga pemeriksaan sesi, dua lookup principal dan dua konteks tenant tetap dijalankan. Identitas ditutup sebelum query berat; tenant ditutup sebelum render; seluruh koneksi tertutup sebelum data privat dikirim. Default writer dan query bisnis tetap.

Baseline 52 GET dan pilot kandidat 52 GET ditutup terpisah. DETAILED membuktikan **8 → 5 koneksi baru**: identitas 6 → 3, tenant tetap 2. Raw autocommit identitas terverifikasi. **Peak established lease yang diamati per request naik 1 → 2** saat identitas dan tenant bertumpang tindih; ini bukan klaim kapasitas meningkat. Waktu gabungan TCP/TLS/auth/driver dipisah dari SQL/fetch/tx-exit/handler, dan tidak disebut waktu TLS murni. AUX 30 PythonSSL dengan CA/hostname valid, TLS 1.3, tanpa Startup/auth/query, merupakan eksperimen terpisah; bukan pecahan actual psycopg connect.

Matched 240 GET memakai urutan BASE/CAND/CAND/BASE, N=30 per arm/sel, layar 1366 px. PostgreSQL native dibatasi 0,5 CPU/500 MB; web/browser di host tidak dibatasi. RLS melihat 1.909.412 baris pada A dan 212.216 baris pada B, distribusi sekitar 90/10. Semua 240 hasil DOM dan oracle jurnal identik. Cache warm dicatat, tanpa eviction, ANALYZE atau warmup tersembunyi.

| Role/modul | HTTP p50 BASE → CAND (ms) | HTTP p95 BASE → CAND (ms) |
|---|---:|---:|
| A Kas & Bank |1873,5 → 1774,9|2221,8 → 2056,5|
| A Buku Besar |762,2 → 667,6|1082,5 → 890,1|
| B Kas & Bank |435,4 → 339,0|464,8 → 377,0|
| B Buku Besar |301,4 → 199,5|327,2 → 225,6|

Scaffold p95 membaik 18–27 ms. Dengan N=30, p99 sama dengan maksimum; JSON melaporkan keduanya dan tidak mengklaim estimasi ekor yang kokoh. Target p95 <200 ms belum tercapai, dan hasil ini bukan SLO/Railway. RAM endpoint sekitar 482 MB bukan peak. Delta OOM/swap nol. CPU workflow mencakup bootstrap, proof, login dan background; bukan CPU per request.

**Gerbang tertunda:** 61 unit/7 berkas lokal exact d688 PASS. Remote belum dijalankan karena kode belum dipush; full CI **NOT RUN**. Reliability baca-saja ditutup terlingkup: 10 kasus awal mencapai asersi, kasus pembatalan awal diterima SRE hanya melalui supplemental eventual cleanup, dan dua GET yang belum diluncurkan lulus pada resume terpisah. Original CLI/asersi/premature closure tetap FAILED, bukan kelulusan seluruh 13 kasus. Total 13 GET unik, tanpa replay; error query nyata/recovery, injected refusal/recovery, invalid cookie 401/0 koneksi dan empat request A/B bersamaan mempunyai bukti. Peak established app lease pada batch empat adalah 6, bukan peak PostgreSQL global; saturasi dan general lock waits tidak diukur. Koneksi/proses selesai dan financial readproof tetap. Native positive company switch, downgrade/revoke dan expiry membutuhkan fixture auth yang sah. Automatic approval review menolak setup clone, penyalinan hash dan pengaitan principal karena persetujuan audit umum dinilai belum mencakup perubahan tersebut. Proses setup tidak dimulai; clone, principal atau hash baru tidak dibuat. Tindakan yang ditolak tidak diulang, dan kandidat belum deploy. Rancangan clone hanya memakai data contoh lokal, mempertahankan source/global roles, serta cleanup berdasarkan nama/OID/token; menunggu izin spesifik. [Bukti dan batas](bukti-koneksi-baca.json).

## Matriks cakupan

Gunakan status **tayang**, **tidak perlu perubahan pada lingkup yang dibuktikan**, **kandidat/lab**, **belum diukur**, atau **tertahan/belum tersedia**. Modul yang belum diukur tidak dianggap cepat atau lulus. Kesimpulan pada satu alur tidak menutup audit seluruh modul.

| Modul atau alur | Entry dan perilaku yang ditemukan | Status bukti aktual | Langkah berikutnya |
|---|---|---|---|
| Buku Besar |`GET /buku-besar`, `web.py:505–517`; agregasi seluruh baris jurnal yang terlihat oleh RLS perusahaan. | **Indeks32 tayang #39**. QA native1m, backup/restore aktual Beta, migrasi dan postproof/HTTPS lulus; data/ACL/sequence tetap. Benchmark bukan SLO Railway; UI staf hosted belum diuji. | Delapan koneksi TLS/10SQL per GET, tail HTTP/UI, biaya tulis pada anggaran baru dan laporan formal tetap terbuka. Kas & Bank menjadi alur saldo berikut, memakai rencana existing. |
| Saldo akun / Kas & Bank | `GET /kas-bank`; saldo kanonis dan 100 baris mutasi. | **Tayang PR #41/exact107**. Corpus 100 ribu/1 juta baris kas, SQL berpasangan dan 272 GET desktop/390 px cocok oracle. p95 HTTP A1366 3034→2245 ms/A390 3355→2542; B1366 1331→544/B390 1255→585. Beta diverifikasi 2 Desember. | CI 15 unit + sintaks PASS; runtime 99 berkas/23 flag dan 7 GET HTTPS PASS. Audit saldo histori dan 8 TLS masih terbuka; target 200 ms tenant A belum tercapai. [Bukti](bukti-performa-kas-bank.json). |
| Neraca saldo |Rute laporan formal tidak ditemukan dalam 99 berkas aplikasi yang ditinjau. | Tertahan karena belum ada entry laporan formal untuk diukur; bukan kegagalan latensi. | Cocokkan cakupan registri; ringkasan debit/kredit Buku Besar tidak disebut laporan neraca saldo formal. |
| Neraca |Rute laporan formal tidak ditemukan pada sumber yang ditinjau. | Belum tersedia/terverifikasi; belum ada kelulusan performa. | Tetapkan kontrak melalui peta existing dan jurnal kanonis ketika implementasi tersedia. |
| Laba rugi |Rute laporan formal tidak ditemukan; simulator keuntungan adalah perkiraan proses. | Tertahan pada entry laporan formal. | Rekonsiliasi jurnal ke kategori akun dan periode; perkiraan penjualan tidak menjadi pendapatan posted. |
| Jurnal umum |`/jurnal/{id}` untuk detail posted dan `/draf`; laporan periode formal belum ditemukan. | Belum diukur. Detail dokumen dan laporan formal dipisah. | Query per dokumen, paging, cutoff, pembalikan dan akses perusahaan. |
| Piutang dan umur |`/penjualan/piutang`, `faktur_jasa_web.py`, `penjualan_barang_read.py`. | Belum diukur pada skala besar. | Cutoff, penerimaan parsial, koreksi dan pembalik; ukur SQL/API/UI serta seluruh jenis dokumen. |
| Utang dan umur |`/pembelian/utang`, `utang_pemasok.py`; laporan Biaya per item dan format lama. | Belum diukur. Dugaan biaya empat CTE belum menjadi masalah yang terbukti. | Rekonsiliasi AP/GL per periode dan jenis dokumen; bandingkan pada kondisi yang sama. |
| Aset dan penyusutan |Entry aktif tidak ditemukan dalam sumber aplikasi baru; registri mencatat fitur/kode lama. | Tertahan pada ketersediaan modul. | Verifikasi saat entry aktif tersedia; jangan membuat angka benchmark untuk halaman yang belum ada. |
| Persediaan |`/persediaan/kartu-stok`; saldo awal, transfer, pembelian, konversi dan penjualan. | Integritas/cutoff mempunyai bukti rilis masing-masing; performa skala besar belum diukur. | Pisahkan histori SKU, gudang dan sumber biaya; jumlah, nilai dan GL harus tetap cocok. |
| Dashboard dan lintas periode |Root `/` mengarah ke login; dashboard keuangan formal belum ditemukan. | Tertahan pada entry dashboard. Lintas periode tetap menjadi kasus semua laporan. | Bedakan navigasi dari agregasi; petakan query saat entry tersedia. |
| Pratinjau Konversi lengkap |`konversi_samping.preview`, satu evaluasi snapshot MATERIALIZED. | **Tayang #36**. Bukti native sampai N32 dan HTTP berpasangan kecil; bukan ukuran Railway atau skala 100 ribu/1 juta. | Pertumbuhan histori SKU terlibat/tidak terkait, koneksi dan otorisasi dipisah; lihat `bukti-performa-konversi31.json`. |
| Input simulator keuntungan |Panel client Konversi #37. | **Tidak perlu optimasi DB untuk perubahan skenario yang dibuktikan:** nol request tambahan dan 84 tabel/3 sequence tetap. Enam sampel DOM lokal: 0,10–0,90 ms, median 0,25 ms. | Ini tidak menutup audit seluruh Konversi. Caption pendapatan per hasil dan format margin ekstrem adalah P3 terpisah. |
| Simpan, COMMIT, lock dan nomor |Mesin posting bersama dan modul transaksi. | Writer GL20 pasangan×50 baris telah diukur pada lab awal; writer modul lain/throughput dan kontensi nomor belum diukur. | Pisahkan COMMIT/deferred checks, durasi menahan/menunggu lock, kontensi nomor per tahun, dan histori sumber SKU. |

## Baseline sumber Buku Besar

Query existing:

```sql
SELECT akun, sum(debit), sum(kredit)
FROM lajur.baris_jurnal
GROUP BY akun
ORDER BY akun;
```

UI saat ini menampilkan debit/kredit bruto sepanjang histori dalam sen. Halaman belum menyediakan filter tanggal atau laporan Buku Besar formal. Pengukuran tidak boleh mengubah arti hasil tersebut.

`_principal` memakai login role yang dipilih server, pemeriksaan `konteks()` dan RLS. Benchmark harus memakai role aplikasi tersebut, bukan owner dengan BYPASSRLS atau RLS yang disederhanakan.

Call tree `_session → _stream_page → session recheck → loader/_principal → principal recheck → session recheck` memberi **delapan koneksi TLS baru dan sepuluh SQL aplikasi** untuk satu GET penuh, dikonfirmasi pada profiling terpisah micro, 100 ribu dan 1 juta. Enam koneksi untuk identitas dan dua untuk role tenant; hitungan SQL tidak memasukkan perintah protokol BEGIN/COMMIT implisit. Hipotesis awal 7/8 dikoreksi setelah `_page()` ditemukan membuka satu koneksi identitas dan dua SQL sebelum kerangka. `db.py` belum memakai pool; middleware Host/env pada path ini tidak menambah SQL. Kerangka ditulis sebelum loader, sehingga klik → kerangka dan klik → data lengkap perlu diukur terpisah. Pengecekan otoritas dan perusahaan pada akhir request tetap dipertahankan.

Hipotesis awal indeks: `(perusahaan_id, akun) INCLUDE (debit, kredit)`. Pada awal audit belum ada migrasi; hasil kandidat32 dan gerbang aktual dicatat pada penutupan di bawah. Saat baseline indeks belum dipasang; rilis #39 di bagian penutupan mencatat pemasangan aktual. Ukur role/RLS exact, tenant besar/kecil, visibility map, data baru ditulis, autovacuum, rencana SQL, buffer, latensi, ruang dan biaya tulis. Petunjuk lama 600 ribu baris/20 tenant dengan RLS sederhana tidak menjadi bukti aplikasi ini.

Cache, view, materialized view, summary, pool dan worker belum dipilih. Pilihan harus mengikuti biaya terukur dan dapat direkonsiliasi/dibangun ulang. Pertahankan satu PostgreSQL existing dan operasi langsung yang atomik/konsisten.

## Gerbang pengukuran dan integritas

- Pin commit, route, role, tenant, schema, hardware dan pengaturan. Fixture dimulai dari 100 ribu dan 1 juta baris seimbang; beberapa juta hanya jika relevan dan kapasitas memadai. Catat jumlah baris/jurnal dan distribusi sebenarnya.
- Ukur SQL, jumlah kueri/koneksi, rencana EXPLAIN ANALYZE, rows/buffers, I/O timing, WAL, ukuran indeks, p50/p95/p99, jumlah sampel, serta kondisi cold/warm. CPU, RAM, I/O dan lock dicatat atau diberi status **belum diukur**. Sampel kecil tidak menjadi SLO populasi.
- Waktu SQL, API/HTTP dan UI dipisah. Kontrol LIGHT dan profiling detail tidak dicampur. TTFB, kerangka, data lengkap dan overhead observasi diberi definisi. Sasaran p95 baca operasional sederhana di bawah 200 ms dipakai jika realistis; hasil fixture tidak dijanjikan sebagai kinerja Railway.
- Oracle berasal dari jurnal kanonis per akun/perusahaan. Total debit = kredit dan hasil sebelum/sesudah harus sama. Uji backdate, koreksi/pembalik/pembatalan, periode terkunci, tenant/RBAC, perpindahan perusahaan, respons usang, rebuild, rollback dan konkurensi sesuai entry yang tersedia. Gap cutoff atau fitur dicatat tersendiri.
- Factory sintetis memakai `posting_draf` yang sah. Ukur batch kecil, biaya seed dan disk sebelum data besar; tidak COPY ledger, menonaktifkan constraint atau melonggarkan RLS demi angka. EXPLAIN ANALYZE/load test hanya pada fixture terisolasi.
- Root menjadi satu pemilik aplikasi/migrasi/deploy. Peninjau PostgreSQL dan browser berbagi satu lab owned. Jangan restart tmpfs 15492 yang telah kehilangan data atau mengubah container lain. CI penuh hanya atas perintah eksplisit; tiap irisan memakai tes terarah, QA, rollback dan persetujuan resmi.

## Checkpoint awal, sebelum pengukuran skala

Root dan peninjau browser sudah memverifikasi sumber query dan call tree. Rencana PG tersimpan pada `LEDGER-AUDIT-PLAN.json`, SHA `823de781…fc3`; rencana browser SHA `28881f95…6381d`. Keduanya masih rencana, bukan hasil benchmark.

Kapasitas awal Docker: 41 container lama, agregat RAM sekitar 5,982 GB dari 8,233 GB, headroom sekitar 2,250 GB dan CPU 15,4–23,47% pada dua sampel. Ini working-set proxy, bukan pengukuran penuh tekanan VM. Container lain tidak diubah. Satu fixture lokal native PostgreSQL 18.7 dibatasi 2 CPU/1 GiB, memakai volume disk owned dan soft guard 8 GiB. Prototype maksimal 1.000 baris memakai posting sah diukur lebih dulu; baru dilanjutkan ke 100 ribu/1 juta jika biaya dan integritas memadai. Belum ada keputusan indeks atau kandidat perubahan kode.

## Bukti kecil sebelum pertumbuhan data

Fixture native berhasil direstore dengan 84 tabel/3 sequence/28 modul, metadata/ACL/RLS sama dengan source archive sintetis dan tanpa normalisasi OID tambahan. Role dihubungkan ke perusahaan target melalui prinsipal aplikasi yang sah. Baseline mempunyai 1.847 baris jurnal, 843 jurnal, dan 9 tenant dengan baris historis. Target A memiliki 70 baris; target B 68. Distribusi 90/10 yang direncanakan berlaku pada pertumbuhan A/B, bukan klaim hanya dua tenant dalam seluruh database.

Query exact pada role aplikasi, koneksi persisten untuk eksperimen SQL, prepare threshold None, 10 warmup dan 100 sampel per role:

| Role target | p50 SQL (ms) | p95 SQL (ms) | p99 SQL (ms) |
|---|---:|---:|---:|
| A |0,731|1,116|2,009|
| B |0,702|1,019|1,213|

Snapshot seluruh 84 tabel/3 sequence tidak berubah sesudah pembacaan. Ini baseline kecil, **belum** hasil 100 ribu/1 juta atau latensi HTTP/Railway. Rencana SQL direkam di luar interval. Ledger mempunyai satu indeks primary key; ukuran awal heap172 KB, indeks98 KB dan database21,85 MB. Upaya ancillary membaca periode lewat role tenant ditolak dengan ACL yang benar; metadata ancillary kemudian dibaca oleh owner fixture, tanpa mengubah izin atau query yang diukur. Kegagalan harness tersebut disimpan.

Prototype writer sah: 20 dokumen ×50 baris =1.000 baris baru, 900 untukA dan100 untukB. Waktu aktual280,724 ms; WAL421.192 byte termasuk setup akun, pertumbuhan database344.064 byte. Oracle Python seluruh akun, keseimbangan setiap jurnal, FK/CHECK/audit/RLS serta gate tiga role lulus. Perkiraan linear1juta sekitar281 detik bukan pengukuran skala. Sesudah prototype:2.847 baris/863 jurnal/9 tenant, targetA970/B168.

Pada checkpoint awal browser baru mulai micro GET pada1366/390; hasil final fase berikut dicatat di bawah. Sesi login disiapkan di luar interval. Perpindahan perusahaan sah lintas target belum bisa diuji dengan fixture principal satu perusahaan per target; izin tidak diperluas agar tes tampak lulus. Isolasi setiap role dan oracle hasil tetap diuji. Pertumbuhan100ribu menunggu worker browser micro ditutup.


## Baseline terukur: 100 ribu dan 1 juta baris

Keduanya selesai dan worker browser ditutup sebelum fase berikutnya. Factory memposting dokumen seimbang berisi50 baris melalui API database publik yang sah; bukan COPY ledger atau penonaktifan constraint. Angka100 ribu/1 juta berarti **baris jurnal tambahan**, bukan jumlah transaksi atau pengguna. Seluruh database tetap mempunyai9 tenant historis; pertumbuhan targetA/B90/10,100 akun panas/dingin dan3 tanggal dalam2026. Distribusi tersebut belum mewakili semua pola histori staf.

| Fase | Baris fisik / jurnal | Baris tenant A / B | p50/p95/p99 SQL A (ms) | p50/p95/p99 SQL B (ms) |
|---|---|---|---|---|
|100 ribu tambahan|101.847 /2.843|90.070 /10.068|13,605 /31,234 /58,437|6,085 /7,422 /9,899|
|1 juta tambahan|1.001.847 /20.843|900.070 /100.068|126,504 /139,189 /142,358|48,776 /51,518 /56,504|

SQL memakai query existing, LOGIN role aplikasi dan RLS exact,100 sampel/role sesudah10 warmup, koneksi persisten, READ COMMITTED, prepare threshold None. Waktu mencakup execute dan fetchall pada driver; bukan EXPLAIN time atau HTTP. Kondisi hangat, tidak ada pembersihan cache global. Oracle Python seluruh akun dan keseimbangan setiap jurnal lulus; snapshot streaming84 tabel/3 sequence serta metadata/ACL tetap setelah pembacaan. Ledger masih hanya memiliki primary-key index pada baseline ini.

Pada100 ribu, kedua role memilih sequential scan seluruh101.847 baris; estimasi RLS sama pada tenant besar/kecil walaupun distribusi berbeda. InitPlan konteks sekali, tanpa Gather/temp;1.164 buffer hit pada EXPLAIN terpisah. Ini alasan menguji indeks dan estimasi, bukan izin mengubah RLS atau memaksa planner.

Factory99 ribu tambahan sesudah prototype memerlukan24,000 detik. Pertumbuhan900 ribu berikutnya204,007 detik. Database pada1 juta194,09 MB, heap ledger93,28 MB dan primary-key54,31 MB; WAL fase900 ribu271,49 MB. Statistik autovacuum/analyze teramati masing-masing5, bukan klaim biaya produksi. Error serialisasi JSON receipt100k terjadi sesudah commit; keadaan dibuktikan baca-saja dan transaksi tidak diulang.

### Klik sampai data, melalui sidebar aplikasi

LIGHT menggunakan30 sampel untuk masing-masing role/lebar, ditambah2 warmup; Chromium1366 dan390 pada fixture lokal yang sama. P99 dengan30 sampel adalah maksimum teramati, bukan estimasi ekor populasi atau SLO Railway.

| Fase | Role/lebar | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---|---:|---:|---:|
|100 ribu|A /1366|273|339|342|
|100 ribu|A /390|269|451|563|
|100 ribu|B /1366|231|287|293|
|100 ribu|B /390|235|337|416|
|1 juta|A /1366|433|523|634|
|1 juta|A /390|425|482|530|
|1 juta|B /1366|297|364|367|
|1 juta|B /390|315|411|468|

Pada1 juta, median klik→kerangka92/96 ms untukA dan81/101 ms untukB, desktop/HP. Kerangka teramati sebelum data pada semua sampel; seluruh akun/debit/kredit cocok, tidak ada JS error atau overflow body pada dua lebar. Ini bukti render progresif yang tersedia, bukan klaim aksesibilitas lengkap, perangkat fisik atau seluruh browser.

DETAILED adalah run observasi terpisah,3 GET/role, dan tidak dicampur ke LIGHT. Pada1 juta, median total waktu pembukaan koneksi147/140 ms dan execute agregasi161/91 ms untukA/B. Pembukaan koneksi mencakup TCP/TLS, autentikasi PostgreSQL dan driver; belum dipisah handshake. Span otorisasi bersifat inklusif sehingga tidak boleh dijumlah ulang dengan child SQL/koneksi. Envelope shell/loader di luar child DB di bawah1 ms; bukan waktu paint browser. Delapan koneksi/sepuluh SQL terkonfirmasi pada setiap GET detail. Sasaran p95 operasional200 ms **belum tercapai pada klik→data baseline**, dan hasil ini belum mengukur Railway.

### Review dan keputusan yang belum ditetapkan

Ahli akuntansi memeriksa oracle independen: route menampilkan debit/kredit bruto sepanjang histori dalam sen. Judul “Saldo per akun” berpotensi menyesatkan; neto, normal balance dan laporan cutoff adalah kontrak berbeda. Net0 dengan aktivitas, akun nonaktif yang punya histori, kode sama di tenant berbeda serta jurnal asal/pembalik tetap harus muncul sesuai query existing. Akun tanpa jurnal saat ini tidak muncul. Koreksi atau pembatalan boleh mengubah laporan tanggal efektif jika pembalik bertanggal sumber dan periode masih terbuka; jangan menjanjikan cutoff historis selalu tetap. Replay transaksi sukses tetap mengembalikan identitas lama meski periode kemudian dikunci.

Ahli arsitektur dan stack menemukan FastAPI/Starlette/Uvicorn langsung dengan psycopg3.3.6, bukan Django/Gunicorn. Belum ada pool atau worker baru yang dipilih. Principal terikat LOGIN session_user dan role OID; SET ROLE atau GUC bukan pengganti ekuivalen. Bila kelak menguji reuse/pool, setiap recheck harus memakai transaksi baca baru agar masa berlaku sesi tidak tertahan oleh now() pada transaksi lama. Logout, izin, perpindahan perusahaan, error, cancel dan koneksi rusak harus tetap aman. Parameter connect_timeout bukan timeout SQL/request. Versi transitive image, jumlah worker runtime dan GUC produksi belum diukur.

Perbandingan indeks pertama melakukan ANALYZE hanya pada clone kandidat sehingga statistik sampelnya berbeda. Paritas data/gate tetap valid, tetapi manfaat waktunya **belum boleh disebut akibat indeks saja**. Receipt awal dipertahankan. Fase pengganti menyalin baseline dengan statistik identik tanpa ANALYZE tambahan sebelum satu indeks; perubahan tetap hanya di lab. Belum ada kandidat aplikasi/migrasi, indeks Beta, pool, cache, summary atau worker. HTTP matched, biaya writer/WAL/visibility map/autovacuum, lock, rollback/rebuild dan konkurensi tetap gerbang sebelum memilih perubahan.

Transfer perusahaan melalui satu principal, failure/empty-state, respons perusahaan usang, cold-cache, throughput konkuren dan beberapa juta baris belum dibuktikan pada fase performa ini. Hak tidak diperluas demi pengujian. Posting/koreksi/rebuild terarah berikut memakai fixture tersendiri; uji sebelumnya bukan pengganti benchmark.

Receipt privat sintetis dipertahankan, tanpa kredensial dalam dokumen repo:

- SQL100k `740ac532ec67231a319d9a3decf3e4d447cdb7e4f85ddde1745a9f9ca05661a2`; SQL1m `c3e9d1d1fb857f473edbe1e7a68d3d9112d84d665f3d3c5fc4f0fbe564f99175`.
- Browser100k CLOSED `1669a073d812ba3994ce29ff48838abe845c9e2a4985f68bc75ced8ec39e8a54`; Browser1m CLOSED `582e57550ddcdc4476fc20f2ea1aedf2ef661c50d7febb037b1d057dc6b71be1`.
- Pertumbuhan1m `4960022111eea4cc5ea852a9773bd689d260e82a4837a2e228934444f2f47f59`; seluruh fase hanya data contoh lokal dan tanpa POST bisnis browser.


## Eksperimen indeks terkontrol — masih lab

Perbandingan pengganti berhasil memakai clone data, ACL/RLS dan seluruh statistik pg_stats yang sama, tanpa ANALYZE tambahan. Baseline dan indeks memakai query existing serta LOGIN role exact;100 pasangan urutan acak,10 warmup tiap arm dan prepare threshold None. Kondisi/cache eksperimen ini berbeda dari baseline tunggal sebelumnya, sehingga kolom sebelum/sesudah di bawah hanya dibandingkan dengan pasangannya sendiri.

| Tenant | p50 sebelum→indeks (ms) | p95 sebelum→indeks (ms) | p99 sebelum→indeks (ms) |
|---|---|---|---|
|A besar|131,289→91,206|148,607→114,289|171,899→131,589|
|B kecil|47,613→10,935|57,415→13,138|64,345→19,781|

Pembuatan indeks1,395 detik, ukuran67.887.104 byte dan WAL61.587.968 byte. Snapshot84 tabel/3 sequence identik; metadata hanya tambahan indeks dan atribut katalog indeks, tanpa kolom baru pada tabel bisnis. Gate31 `cc0` tetap ready untuk tiga role pada dua database. Memory cgroup sesudah build sekitar844 MB dari batas1 GiB, tidak ada OOM; bukan pengukuran peak kontinu. Receipt `21bef0d59d749bb02ec014794226f439b0276eb670a6285c5b9570f0767a8017`.

Varian terpisah menambah WHERE perusahaan_id parameter UUID dari principal server yang sah. Review arsitektur menyatakan penyempitan tersebut dapat setara dengan RLS apabila semua recheck tetap. Namun eksperimen empat perlakuan justru membuat median tenantA berindeks104,94→150,52 ms, sekitar43,4% lebih lambat; planner memilih sequential scan ketika mengetahui tenant memegang90% data. UUID asing tetap tidak membuka tenant lain. **Varian ditolak untuk irisan ini**; jangan mengubah source SQL, RLS atau pemeriksaan identitas berdasarkan estimasi saja.

QA browser menyiapkan baseline vs indeks dengan aplikasi frozen identik dan statistik/data tetap. Dua worker HTTP dengan database tetap dan satu Chrome memakai konteks/login terpisah; urutanABBA/BAAB,30 request/arm/role/lebar, satu request berjalan. Profiling dan biaya writer/lock/rollback masih terpisah. Hasil belum dicatat sebagai kelulusan HTTP atau kandidat rilis sampai receipt penutupan tersedia.

## Saldo akun dan Kas & Bank: kontrak modul berikut

Review akuntansi independen hanya membaca source; belum melakukan benchmark atau QA runtime Kas & Bank. `/akun` adalah katalog maksimal500 akun tanpa paging, bukan saldo. Ini batas cakupan/navigasi yang perlu diuji, bukan bukti rumus GL salah.

`kas_bank.SALDO` adalah neto lifetime debit−kredit per rekening sendiri dalam pohon akun aset berakar1100. Nama “Bank” atau prefix kode saja tidak cukup. Induk bukan subtotal anak. Histori rekening nonaktif tetap masuk; leaf aktif tanpa histori tampil0, leaf nonaktif kosong tidak tampil. Penentuan grup mengikuti hierarki master saat ini dan tidak menulis jurnal. Tanda saldo tetapDr−Cr, termasuk saldo kredit negatif; normal balance tidak membalik tanda.

`MUTASI` mengambil maksimal100 **baris jurnal** seluruh grup, urut tanggal efektif menurun, waktu posting menurun, ID dan urutan. Ini bukan100 dokumen/per rekening atau laporan cutoff lengkap. Source membaca saldo dan mutasi pada satu repeatable-read/read-only snapshot. Saat reader Hapus Biaya tersedia, daftar mutasi menyembunyikan rantai Biaya yang dihapus sesuai view existing, sedangkan saldo tetap seluruh jurnal canonical dan pembaliknya. Karena batas/filter, mutasi terlihat bukan pembanding langsung saldo lifetime. Jangan mematikan reader hanya karena flag tulis Hapus mati.

Oracle fixture berikutnya dalam rupiah:1110 Dr1.000/Cr275→725;1120 Dr250→250;1130 nonaktif Dr500/Cr100→400;1140 leaf aktif kosong→0;1151 anak1150→Dr75. Total kas1.450.1100/1150 tanpa histori sendiri,1190 nonaktif kosong dan1300 bernama “Bank” di luar grup tidak tampil. Transfer1110→1120 Rp250 membuat dua baris mutasi dan nol perubahan total kas. TenantB berkode sama tidak boleh mengubahA.

Tahap berikut menguji akun/grup tersebut,±1 sen, lebih dari100 baris, tanggal sama/backdate, snapshot ketika posting bersamaan, perubahan master tanpa jurnal, Batal/replay, filter riwayat Biaya dan katalog>500. Besaran100 ribu/1 juta pada GL yang bukan rekening kas tidak otomatis mewakili histori kas atau dokumen AP/AR; distribusi fixture tiap modul harus dinyatakan sendiri. Canonical Kledo tetap REGISTRI-FITUR, tanpa peta kedua.


## Penutupan benchmark indeks dan kandidat migrasi

Matched browser selesai240 request terukur+16 warmup. Median perubahan DOM berpasangan: tenantA desktop−12 ms/−2,67%, HP−19,9 ms/−4,94%; tenantB desktop−69,1 ms/−21,69%, HP−76,3 ms/−21,27%. Gain tenant besar kecil dan bervariasi. Tail yang memburuk tetap dicatat: paired p95 tenantA/HP +146,5 ms; p95 DOM tenantB/desktop indeks473 ms versus459 ms kontrol. Ini bukan klaim semua tail membaik atau SLO200 ms tercapai. CPU/RAM hanya sampel batas blok; penjumlahan RSS menghitung ulang shared pages, bukan RAM unik.

Semua nilai akun cocok, kerangka DOM teramati sebelum data, foreground terverifikasi, tanpa business POST. Urutan DOM tidak disimpan oleh harness; jangan menyamakan map akun dengan uji urutan. Urutan tuple SQL dibuktikan terpisah oleh PG. Penutupan memverifikasi proses worker/server/Chrome berakhir; log ASGI280 request memuat256 ledgerGET dan24 authHTTP.272 callback fence tidak memuat8 redirectGET; selisih cakupan dijelaskan, counter nol awal tidak digunakan sebagai bukti.

Writer20 pasangan, masing-masing50 baris: median commit11,142→11,868 ms (+6,5%); p9527,234→25,476 ms. WAL1.322.128→1.532.136 byte (+15,9%). Semua sampel termasuk pasangan pertama dipertahankan; n20 p99 adalah maksimum kasar, bukan jaminan writer. Kasus tambahan membuktikan overlap dua writer operasi sama dengan blocker nyata, tepat satu jurnal/audit, reader tidak melihat setengah jurnal, rollback penuh, net0 berhistori/nonaktif, akun kosong, periode ditutup/replay lama versus posting baru, serta isolasi perusahaan.

Sesudah23 dokumen terarah per database, aktual1.002.901 baris/20.866 jurnal (+1.054/+23), seluruh tuple akun terurut sama pada baseline/indeks. Data lama dibuktikan melalui streaming dengan pengecualian ID fixture baru yang dikenal. Perubahan hanya7 tabel bisnis yang direncanakan dan sesi auth; bukan klaim seluruh84 tabel tidak berubah setelah penulisan. Sequence audit_draf +25 untuk23 audit dan2 rollback gap; audit_rekening +6; sequence pajak tetap. Definisi/ACL seluruh84 tabel sama dengan sebelum tulis, periode dipulihkan dan gate31 tiga role tetap lulus.

Heap fetch index sesudah data baru: A107.400→108.352 danB12.071→12.173. Tidak memaksa VACUUM; tidak ada autovacuum baru teramati. Counter clone yang baru direset bukan populasi tabel. Biaya autovacuum produksi masih belum diukur. Seluruh bukti terstruktur ada pada [bukti-performa-buku-besar.json](bukti-performa-buku-besar.json).

Root menyiapkan kandidat lokal6630e61: satu indeks nonunique melalui migrasi0032 dan installer checksum atomik, tanpa perubahan99 berkas aplikasi, SQL pembacaan, RLS, jurnal atau mesin biaya. Pin dasar31 diukur independen; lima tes guard offline lulus. QA installer resmi, collision, timeout/late-failure, fresh/repeat, restore dan kompensasi append-only masih berjalan secara terpisah. Kandidat belum dipush atau dideploy. Tidak ada file0033 kompensasi yang belum dipakai pada folder migrasi.

Audit Buku Besar tetap terbuka pada biaya delapan koneksi/otorisasi, skala/pola yang belum diukur dan gap laporan formal. Indeks tidak dianggap menutup audit modul, terlebih seluruh proyek. Langkah berikut memakai hasil gate migrasi dan tradeoff di atas untuk keputusan rilis, kemudian menilai biaya koneksi pada jalur baca sebelum melanjutkan pengukuran modul lain.


## Gerbang installer selesai; rilis dan representativitas masih terbuka

Kandidat kode6630e61 lulus QA installer resmi32 terlingkup:14 kasus, termasuk guard, collision, checksum, kegagalan sesudah CREATE, timeout ShareLock55P03 aktual5,197 detik, fresh commit dan repeat exact. Semua83 tabel lain/3 sequence dan histori28 marker tetap; hanya indeks+atribut katalog dan marker32 ditambahkan. Dump sintetis14.968.381 byte benar-benar direstore ke database kosong;84 tabel/3 sequence/29 marker, indeks, definisi/ACL/RLS dan angka cocok. Ini bukti fixture, bukan cadangan Beta.

Smoke aplikasi exact6630/app99identik lulus4 GET terautentikasi pada1366/390. Urutan dan nilai DOM kini benar-benar disimpan/dibandingkan; NETZERO nonaktif berhistori terlihat dan EMPTY tidak muncul. Health200, keyboardMenu/linkEnter/fokus tabel, kerangka sebelum data dan bodyfit lulus. LogASGI17 request menunjukkan0 POST bisnis. Log fence browser tidak disimpan, sehingga jumlah request yang ditolak tidak diklaim.

Kompensasi33 hanya diuji privat pada lab: kegagalan sesudah DROP membatalkan DROP dan marker; commit berikut membuang indeks dengan defaultRESTRICT/tanpaCASCADE dan menambah markerQA33 tanpa mengubah29 marker lama. Reader31 dan angka tetap cocok, installer32 menolak schema yang lebih baru. Salinan restore32 dipertahankan. Tidak ada file0033 yang belum digunakan di repo dan tidak ada DROP/index baru di Beta. Sertifikat independen836ac5ed mencatat cakupan tersebut; tidak menjadi persetujuan deploy.

Pembacaan platform sesudahnya mengonfirmasi Beta#37 tetap652d5200 SUCCESS, DB9562ed18 tetap aktif, tanpa patch tertunda/masalah. Metadata baca-saja menunjukkan schema31/84 tabel/3 sequence/28 modul; hash dasar jurnal0fe37d6d cocok dengan fixture dan reader31cc0 ready pada operator. Database sekitar15,18MB, heap ledger8KiB. reltuples−1 berarti statistik belum diketahui, bukan0 baris. Kapasitas filesystem sekitar4,52GB bebas; direktori/operatorrestore baru belum ada. Tidak membaca baris bisnis atau melakukan DDL pada observasi ini.

**Batas representativitas baru:** metric provider melaporkan CPU_LIMIT0,5 dan MEMORY_LIMIT_GB0,49999872 untuk web serta DB, sedangkan lab awal2CPU/1GiB/aarch64 dan BetaDB x86_64. Angka latensi tidak boleh diskalakan linear atau disebut janji Railway.61 sampel sumber daya satu jam bersifat observasional, bukan peak saat beban. FilterGET `/buku-besar` status200 satu jam mengembalikan0 bucket; belum ada latensi hosted yang dapat dinilai. Fase fixture dengan anggaran resource selaras direncanakan terpisah; tidak mengubah resource cloud.

Backup API provider belum aktif pada akun. Tidak mengaktifkan fitur, billing, PITR atau akses baru. Jalur internal pg_dump/restore yang pernah dipakai rilis35 sedang dipersiapkan ulang dengan source31/84/3, label baru, fingerprint streaming yang terbatas, freeze/drain yang dimiliki operasi, karantina restore dan cleanupfinally. Utility18.7/Python3.11.17/psycopg3.3.6 serta kapasitas telah dibaca melaluiSSH resmi, tetapi **backup Beta belum dibuat** dan operator baru belum lulus uji. Pemasangan indeks/rollout tetap tertahan pada gerbang operator, review dan tes terarah exact; belum ada push kandidat atau deploy optimasi. CI penuh tetapNOTRUN.


## Prosedur internal dan penggiliran fixture

Fixture lama dihentikan bersih setelah dump sintetis dan pemeriksaan data/metadata, tanpa menghapus volume atau database. Fixture operator baru terpisah memakai source31 sintetis,84 tabel/3 sequence/28 marker. Dua roleOID principal dinormalisasi secara eksplisit pada bootstrap fixture baru; hak, actor dan perusahaan tidak berubah. Pemeriksaan aktual Unix serta TLS pada tiga role lulus. Tidak ada migrasi32 atau operator yang dijalankan dalam persiapan tersebut.

Batas fixture operator0,5CPU dan499.998.720 byte, tanpa swap/network/port, hanya untuk pengujian fungsional. Imageamd64 diemulasikan pada MacARM dan Python3.11.2 berbeda patch dari Beta3.11.17; hasilnya tidak akan dipakai sebagai ukuran performa Railway. Sertifikat persiapanbc61cfad mencatat seluruh identitas. Hanya satu PostgreSQL milik audit yang aktif pada fase ini; fixture native lama mempertahankan anggaran awal dan belum dihidupkan ulang.

Bundle operator baru disegel untuk review sebelum dijalankan: lease khusus774 yang tidak bertabrakan dengan login773 atau installer771/772; klaim ownership tahan putus koneksi; batas waktu SQL/koneksi; dump dengan snapshot; restore baru awalnya tidak menerima koneksi; cleanup memakai koneksi baru saat perlu. Guard principal menggunakanLEFTJOIN agar role yang hilang tidak terlewat. Kode khusus32 memeriksa checksum/metadata31 sebelum freeze dan sesudah postingDDL; semua83 tabel bisnis lain,3 sequence, ACL dan locale harus tetap. Ini masih kandidat prosedur, bukan klaim cadangan Beta sudah tersedia atau pemulihan seluruh volume/PITR.

Klarifikasi oracle Kas & Bank: LIMIT100 membatasi **baris mutasi**, sehingga dapat memotong satu jurnal. Detail `/jurnal/{id}` adalah alur terpisah untuk jurnal lengkap. Tidak ada janji bahwa daftar mutasi memuat100 dokumen atau selalu satu jurnal utuh.


## Kas & Bank: rencana pengukuran siap, belum hasil runtime

Review arsitektur mengonfirmasi entry `kas_bank_web.py:49–64`, kelompok rekening rekursif `kas_bank.py:10–16`, SALDO18–25 dan MUTASI27–32. Jalur normal diperkirakan statis8 koneksi baru,13SELECT aplikasi+1SET TRANSACTION; hitungan aktual harus diukur. Readiness18 memeriksa katalog/ACL/trigger pada setiapGET; belum terbukti bottleneck dan tidak akan dihapus atau dicache tanpa bukti serta kontrak invalidasi.

Indeks32 mungkin membantu SUM dan pemeriksaan histori saldo, tetapi tidak mencakup journal_id/urutan/tanggal, pohon akun atau readiness. Ukur distribusi kas/nonkas secara terpisah, spans koneksi/otorisasi/saldo/installed/ready/mutasi dan render, serta p50/p95/p99 SQL/HTTP/DOM. Histori1juta GL yang bukan kas tidak otomatis menjadi benchmark modul kas. Oracle berikut juga memeriksa saldo kredit negatif, induk berhistori sendiri, ±1sen dan batas100 yang memotong jurnal; saldo+mutasi tetap satu snapshot saat posting sintetis bersamaan. Perubahan master, error, recheck sesi dan data usang bukan alasan melonggarkan izin.


Review SRE bundle serta transport tersegel lulus **sumber terlingkup**, belum kelulusan runtime. LabelDRAFT pada manifest bukan penghalang teknis eksekusi; pemanggil tetap harus memenuhi gerbang resmi. Bila SSH terputus, baca receipt dan keadaan registry/index sebelum mengambil tindakan; jangan mengulang bootstrap eksklusif atau mengasumsikan migrasi dibatalkan. Cleanup kooperatif dan ownership mencegah rescue lama melepas freeze operasi lain. Pemulihan hardOS/powerloss tidak diklaim: beberapa parentdirectory belum di-fsync, sehingga kehilangan receipt dapat membuat rescue menolak secara aman dan memerlukan rekonsiliasi manual. Jangan menyebut prosedur ini PITR atau pemulihan volume.


## Operator V2: QA fungsional selesai, belum digunakan pada Beta

Guard awalV1 membandingkan tujuh field locale source/template secara mentah. Pada fixture dan metadata Beta yang dibaca resmi, en_US.utf8/libc/UTF8 sama, tetapi template0 menyimpan versi kolasiNULL sementara source2.36. Guard terlalu ketat menghentikan F05 **sebelum** injeksi dump; F03 lama juga terkualifikasi karena baseline tersebut. Hasil gagal lama tetap disimpan, bukan diubah menjadiPASS.

V2 hanya mengubah guard: enam properti locale harus sama, versi source harus sama dengan versi provider aktual, dan versi template bolehNULL atau versi aktual. CREATE DATABASE memakai versi default provider tanpa men-stamp versi atau mengubah locale source/template; perbandingan tujuh field hasil restore tetap wajib. [CREATE DATABASE PostgreSQL18](https://www.postgresql.org/docs/18/sql-createdatabase.html) dan [fungsi versi kolasi](https://www.postgresql.org/docs/18/functions-admin.html#FUNCTIONS-COLLATION-MANAGEMENT) menjadi rujukan.

QA independenV2 menyelesaikan tiga penolakan locale/versi sebelum dump, kegagalan dump dan restore, CREATE yang berhasil tetapi balasannya hilang, kegagalan callback, dan sequence yang diubah hanya pada salinan restore. Mode baca-saja source dilepas setelah tiap kasus; sumber31 tetap cocok. Cabang versiNone/None diuji melalui seam eksplisit, **bukan restore localeC aktual**. Lima kelompok runtimeV1 pada fungsi yang tidak berubah tetap ditandaiV1; tidak disebut seluruhnya dijalankan ulang padaV2.

MainV2 tersegel lulus **sekali** melalui Python-I-B/env-i dengan tujuh nilai target simulasi: backup/restore → schema32 → cleanupUNFROZEN. Pemeriksaan independen sesudahnya mempertahankan83 tabel lain,3 sequence,28 marker lama, ACL dan locale; hanya marker32 dan lima metadata indeks bertambah. Rescue standalone mengembalikanOWN_FREEZE_ALREADY_RELEASED_NO_MUTATION, tanpa perubahan data. Dump sintetis2.463.616 byte benar-benar direstore dan kelima database restore tetap tidak menerima koneksi. Sertifikat `db7f52a997cfbcf0c2aeb57af5a98685c6be7a47238ea78d612f279a26ffa7a4` memisahkan seluruh cakupan tersebut.

Waktu host main90,002 detik termasuk startup/cleanup pada amd64 emulasi; bukan klaim batas hardwall90detik atau performa Beta. Anggaran kooperatif/timeout tetap asli. Ini bukti fungsional pada0,5CPU/500MB, bukan benchmark native atau pembuktian identitas Railway karena ENV target disimulasikan di lab tanpa network.

Sumber core58fd4010 dan mainc7ab24b8 disimpan byte-identical pada `tools/maintenance/`; konfigurasi operasi, nonce, dump dan sandi tidak disimpan di repo. Helper pemeliharaan terpisah dari wrapper khusus32 agar bagian lease/snapshot/cadangan/cleanup tidak disalin per modul. Footprint84/3 serta kontrak versi tetap harus direview sebelum reuse pada schema lain.

Operator baru **belum dijalankan pada Beta**, belum ada indeks32/backup baru/rollout. Tahap berikut mengarsipkan dan menghentikan fixture operator secara bersih, lalu membandingkan indeks pada fixture native dengan anggaran DB yang selaras; source aplikasi99 berkas tetap sama. Biaya delapan koneksi, tailHTTP dan modul lain tetap terbuka. Rilis kandidat menunggu bukti manfaat/resource serta tes terarah exact; CI penuhNOTRUN.

## Kontrak piutang/utang untuk fase berikut

Review akuntansi source mengonfirmasi `/penjualan/piutang?sampai=…` sudah mempunyai cutoff dan bucket umur, gabungan Jasa/Barang, paging100 dengan ringkasan seluruh hasil. Ini **bukan entry yang absen**. Barang masih mempunyai piutang penuh karena penerimaannya belum didukung. Kontrol AR memakai akun yang pernah dipakai faktur, termasuk historis versi dan jurnal manual pada akun tersebut; bukan semua akun kategoriAR.

`/pembelian/utang?tanggal=…` menggabungkan Pembelian, Biaya multibaris dan legacy dengan paging50/cutoff/overdue; bucket umur lengkap belum ada pada entry gabungan. Laporan legacy tersendiri mempunyai enam kategori umur dan paging40, sedangkan laporan multibaris100item dapat memuat item lunas serta memakai kontrol jurnal modul. Lingkup tersebut tidak boleh disamakan saat optimasi. Semua entry memakai snapshot repeatable-read/read-only.

Oracle berikut, rupiah: Jasa1.000.000−400.000−100.000=500.000; koreksi rekening receipt pertama tetap500.000, koreksi nominalnya300.000 memberi600.000, ditambah Barang100.000 memberi AR700.000. AP Pembelian45.000+legacy80.000+itemA81.000+itemB111.000=317.000; koreksiA ke50.000 menyisakan20.000 padaA dan total256.000. A ke20.000 harus ditolak sebab pembayaranA30.000 tidak boleh ditutupiB. Jurnal manualAR+2.500/AP−5.000 harus muncul sebagai selisih kontrol, bukan dinolkan otomatis. Cutoff dan batas umur memerlukan fixture dokumen/pembayaran asli secara sintetis;1jutaGL draf bukan benchmarkAP/AR. Query berulang/CTE tetap hipotesis sampai diukur.

## Anggaran DB selaras: SQL dan browser selesai, belum rilis

Checkpoint lanjutan setelah kode `b83d9f3`. Anggaran efektif fixture native ARM PostgreSQL18.7 adalah CPU0,5, RAM499.998.720 byte dan swap0. Web/Chrome di Mac tidak dibatasi; ini **bukan lingkungan Railway atau keselarasan seluruh stack**. Dataset pascauji writer berisi1.002.901 baris/20.866 jurnal, tenantA901.022 danB100.170 baris; tidak digabung dengan angka lab awal2CPU/1GiB.

Preflight menemukan statistik relasi pada pembanding lama tidak sama. Run tersebut berhenti sebelum sampel. Satu salinan terkendali dibuat dari source sintetis yang sama lalu diberi indeks eksperimen; seluruh84 tabel/3sequence sama antarpembanding, statistik kolom dan planner cocok. RiwayatQA33 dipertahankan pada kedua salinan, sehingga indeks eksperimen ini **bukan adopsi migrasi resmi32**. Tidak menjalankan ANALYZE atau mengedit katalog untuk menyamakan hasil. Kegagalan instrumentasi sebelum sampel tetap tersimpan.

SQL existing, actualLOGIN/RLS, n100 per arm/peran dan10warmup, koneksi persisten, semua sampel dipertahankan:

| Peran | Tanpa indeks p50/p95/p99 ms | Dengan indeks p50/p95/p99 ms |
|---|---:|---:|
| Tenant besarA |460,96 /2.071,72 /4.320,60 |211,94 /1.260,02 /2.064,92 |
| Tenant lebih kecilB |128,12 /214,51 /400,28 |14,60 /65,42 /75,63 |

Sertifikat PG `5d1a3fdc3047e6b7ec4115ebdd4d186d28155edb66ffc75be4ef7f4eeedd9cda`; hasil SQL `f29429a964336d9029be8112aae83bf903d8be76f983859e36c66a5a86ce9b4e`. CPU throttling teramati; tidak ditetapkan sebagai penyebab tiap tail. Tidak ada cold-cache, forcedVACUUM atau pengukuran biaya tulis/autovacuum baru pada anggaran ini. Biaya tulis/WAL yang dicatat sebelumnya tetap berasal dari lab awal.

Browser memakai alur sidebar/Menu, kandidatb83/app99digest95155aba, n30 per arm/peran/layar ditambah4warmup per arm. Urutan berimbang ABBA/BAAB, satu request aktif. Angka berikut **klik sampai DOM data**, bukan SQL atau bukti pixelpaint:

| Tenant/layar | Tanpa indeks p50/p95/p99 ms | Dengan indeks p50/p95/p99 ms |
|---|---:|---:|
| A1366 |852,6 /1.934,9 /2.748,8 |725,6 /1.080,3 /1.121,3 |
| A390 |721,3 /1.239,0 /2.033,0 |621,6 /973,3 /1.158,0 |
| B1366 |553,7 /827,9 /1.386,8 |348,8 /449,9 /468,1 |
| B390 |538,7 /915,3 /1.175,5 |354,5 /455,3 /1.721,6 |

Median selisih pasangan indeks−kontrol masing-masing−185,90/−122,50/−223,30/−197,60ms. Median persentase pasangan−20,98/−17,24/−37,27/−37,64%; ini berbeda dari rasio median tiap arm dan tidak dipertukarkan. Semua outlier dipertahankan: p99B390 memburuk dan pasangan terburuk+1.131,5ms; pairedp95A1366+342ms/A390+215,3ms. n30p99 adalah maksimum sampel, bukan SLO populasi. Target200ms belum tercapai.

Sebanyak272 hasil DOM berurutan tepat terhadap oracle. TraceASGI lengkap296request =272ledger+24auth, termasuk8loginPOST; **nol POST bisnis**, unknownforward0. Fence browser tidak meliputi semua redirect, sehingga batas ASGI dan trace pasif dicatat terpisah. Tidak mengklaim uji serangan karena tidak ada request terlarang yang dicoba. Seluruh worker/Chrome tertutup. Ringkasan `aee8b5c050351be75ab2f94ed71064ebb4f1de2e6b777e99e38ea25407d88190`, penutupan `ddf0a4633d7e4aaac6d821d111c325b4ac4560d8f638a83aa37e9415585e3e72`.

Pemeriksaan independen pascauji `a78da631f660cc0a647468a16afa9200f991670b57e39e1b02dcc2f82922021c` membuktikan82 tabel bisnis, metadata/ACL/3sequence/role serta hasil ledger aktual sama sebelum/sesudah pada kedua arm. Seluruh328 sesi lama per arm tetap; masing-masing4sesi baru cocok dengan empatlogin303, aktor/perusahaan dan expiry8jam. `percobaan_login` tetap0. Detail sesi privat tidak dipublikasikan. Statistik global/planner tetap sama. Sampel resource hanya observasi, bukan truepeak; RSS proses dapat menghitung sharedpages berulang.

### Operator V3: QA selesai, eksekusi Beta belum dilakukan

Read-only filesystem Beta menemukan mount volume uid0/mode0755; postgres999 tidak dapat membuat direktori langsung di parent. OperatorV2 yang lulus lab tidak dapat dipakai apa adanya. Bundle produksinya tetap diblokir dan tidak dijalankan. V3 hanya membuat direktori privat baru melalui preparer root, lalu drop ke postgres; izin parent/PGDATA dan namespace asing/parsial tidak diubah.

Sesudah kelima database lab native diarsipkan, native dan operatorV2 dihentikan bersih; volume/TLS/bukti dipertahankan. Arsip baru belum direstore ulang. Sertifikat arsip/penghentian `a77a26516f4ae2f25c6a72bc7896daf03d134cb35d165b5e04624c1c13b8bf52` membedakan karantina logis pada salinan native (ALLOW_CONNECTIONS memangtrue sejak awal) dari lima salinan operatorV2 yang tetapfalse dan tidak dibuka.

Satu fixture baru memakai image cached PG18.7 amd64 pada ARM, Python3.11.2, CPU0,5/RAM499.998.720byte/swap0, tanpa network/port. Guard sebelum initdb mengukur MemAvailableVM1,221→1,202GB, swapin/out dan OOMdelta0 selama5detik, disk27,645GB bebas. SwapVM hampir penuh tetap dicatat; anggaran ini merupakan kondisi tes fungsional, bukan kesetaraan arsitektur/Python/swap atau SLO Beta. Canonical sumber31 dipulihkan sekali; dua roleOID principal disesuaikan secara eksplisit hanya pada bootstrap sintetis.

Core75d8a4bc/preparer1851e5e4/mainc7ab dan transport tersegel yang tidak diubah lulus:

| Lingkup | Hasil nyata |
|---|---|
| Sembilan kasus filesystem | Direktori feature yang sudah ada, symlink, owner/scope asing, persiapan parsial, marker aktif/legacy dan marker hardlink ditolak sebelum penulisan. Objek sintetis diketahui disimpan melalui rename; tidak menghapus atau mengadopsi objek asing. |
| Bootstrap root→gosu→main | **Sekali**, sumber31→32; backup dan restore aktual, marker32/indexready, cleanupUNFROZEN. Semua83 tabel lain,3sequence,28marker lama,ACL dan locale tujuh field tetap; hanya marker32 dan lima metadata indeks bertambah. |
| Backup | Dump2.463.616byte, SHA `e24f32e4f607d7f077188c686ff1b6f855c0a8205ec0ebeaf195128a73d999b4`; restore dalam cluster yang sama benar-benar diperiksa dan akhirnya ALLOW_CONNECTIONS=false. Bukan PITR atau pemulihan volume hilang. |
| Rescue dan lease | Rescue asli sesudah sukses tidak menulis. Setelah lease baru dibuat dan keeper ditutup, rescue lama menolak owner asing tanpa melepas freeze; owner yang benar berhasil cleanup. Source32/84tabel/3sequence/metadataACL tetap. |
| Pemeriksaan akhir | Tiga actualLOGIN TLS/gate31 siap; clients0/prepared0, defaultread-onlyoff, GLOBALowner tidak ada, OOM milik fixture0. Rootvolume0:0:755 danPGDATA999:0:700 tetap;18dir0:0:755 diperiksa sebelum/sesudah fase, bukan setelah setiap kasus negatif. |

Sertifikat independen `2c01b94fb409acc25ecd28def2ae227e1160c367c41790efeb488873a8e2cfef` memuat seluruh segel dan receipt. Kegagalan instrumen dipertahankan: asumsi gid999 pada harness berhenti sebelum kasus; extension hanya memakai tuple aktual tanpa chownPGDATA. Sesudah main keluar0, label hasil backup pada host tidak cocok dengan kontrakPASS_INTERNAL_BACKUP_RESTORE; status direkonsiliasi lewat readback `730e5b91`, **tanpa mengulang bootstrap, migrasi, dump atau restore**. Old fault suiteV2 tetap pada hash/cakupannya sendiri, bukan diklaim diulangV3; reuse SHARED valid kosong hanya direview sumber.

Sumber V3 yang diuji disimpan identik di `tools/maintenance/` dan SRE menerima gerbang fungsi secara terlingkup setelah memverifikasi seluruh receipt/segel. Ketiga container audit berhenti bersih; source32, backup, salinan restore, volume/TLS/kode dan bukti tetap disimpan. CleanupV3 `04ccbc211e5834e5c3db534026e600b709ec3a0bc89de246ebe849a68b876b9e`, ExitCode0/OOMfalse; tidak ada forcekill, prune atau reset.

Konfigurasi operasi lab tidak dipakai pada Beta. Tahap rilis wajib membekukan SHA final, tes terarah exact, memeriksa target/namespace aktual dan persetujuan platform, lalu memakai nonce/segel produksi baru untuk cadangan sumber31 aktual→restore→32→unfreeze→verifikasi. Error pascaCOMMIT atau SSH ambigu harus direadback, bukan diretry. Belum ada push kandidat, DDL atau backup baru di Beta. CI penuhNOTRUN. Delapan koneksi per GET dan tail tetap menjadi irisan audit selanjutnya; modul lain tetap pada status matriks di atas.


## Penutupan rilis #39 — 1 Desember 2026

Kandidat exact `99da2be492ce6346703b8073ba05810ce1e9bc04` dipush dan tetap dibekukan. CI terarah [46488742955](https://github.com/hadimulyautama/lajur/actions/runs/46488742955) SUCCESS attempt1 pada SHA tersebut, tidak diulang. Empat belas unit terpilih serta syntax lima berkas lulus; **CI penuh tidak dijalankan**, tidak dinyatakan lulus. Patch resmi86af0428 mengubah tepat dua field sumber web, diterapkan setelah kartu persetujuan resmi. Runtime aktual memenuhi exact SHA, fingerprint99berkas95155aba dan23flag; versi lama REMOVED. Deployment web0bf71c52 SUCCESS, DB9562ed18 tetap. Tidak ada patch/pending tersisa.

### Bukti kapasitas yang ditutup tanpa menghapus kegagalan

Fixture native tersimpan tidak dibuat ulang. Source31 berisi1.001.847 baris jurnal/20.843header; satu protokol V3 lengkap selesai74,478detik pada0,5CPU/500MB dalam budget kooperatif90. Actual dump/restore, perbandingan penuh, migrasi32, unfreeze dan tiga LOGIN reader31 sesudah32 lulus. Sertifikat `36b22cbbefbf1a6505357833864251fe84255d763e9af7992eee2ea31364d8e9`; graceful stop Exit0/OOMfalse dengan volume/bukti tetap, retensi `0136aef93bb21292337d4e3787a79c96bb586b03a2639c9e7f614d56c5a64496`. Memori sampel mendekati500MB; nativeARM/Python3.12 bukan kesetaraan x64/Python3.11 Beta, p95, atau jaminan kapasitas populasi.

Kasus amd64 emulasi1.001.847baris tetap **FAIL kapasitas**: budget90 habis pada snapshot pertama sebelum pg_dump, keluar1 dalam96,1105detik termasuk cleanup. Tidak ada dump/restore-create/migration-intent; sumber31/84tabel/3sequence/ACL tetap dan UNFROZEN, sertifikat `bd9b8386e70bc7aa94ee4397ecd23123f2e614a42ca78ad5fbe2e40c89a2faab`. Tidak diulang, tidak menaikkan budget, dan tidak menyimpulkan sebab dari perbedaan emulasi saja.

Raw mobile390 dipulihkan offline:272 orderedDOM direhash dan cocok oracle. TenantB n30/arm **p95 915,3→455,3ms**, sedangkan maksimum1175,5→1721,6ms; p99 pada n30 sama dengan maksimum. Outlier indexed1721,6 berpasangan dengan control590,1ms; maksimumcontrol1175,5 berasal dari pasangan berbeda. Sertifikat04eb0b17 dan detail921c64f0 tetap menyimpan regresi. Penyebab belum terbukti karena LIGHT tidak mencatat nestedSQL/lock/pool/Server-Timing. Tidak ada rerun browser atau pencampuran p95 dengan maksimum.

### Penerapan Beta aktual

Preflight baca-saja memastikan target/schema31/checksum28/core/BASE,84tabel/3sequence, dua prinsipal sah, namespace baru, locale cocok dan tidak ada override/client/prepared. DB15.177.407B, ruang bebas4.517.150.720B. Observasi provider61sampel satu jam: limit0,5CPU/499.998.720B, memori maksimum197.505.024B; bukan true peak selama migrasi.

Satu bootstrap produksi selesai rc0 dalam **7,793detik termasuk transport**: pembekuan/dump internal/restore aktual ke salinan terisolasi/fullcompare/migrasi32/unfreeze. Arsip1.978.103B SHA `71012de9a6bd57e267afa544b3f0655e1c55127eb1f3408af4eb552ca5f41dd3` tetap di volume DB. Restore cocok sebelum migrasi, kemudian ALLOW_CONNECTIONS=false dan ketiga role aplikasi tidak memiliki CONNECT. Ini same-cluster restore, bukan PITR atau perlindungan kehilangan volume.

Postproof membaca snapshot penuh internal dan membuktikan83tabel selain registry,3sequence,ACL/locale sama;28marker lama tetap dan marker32 ditambah, tepat5metadata indeks bertambah, tidak ada metadata hilang. Indeks siap, reader31 siap secara metadata sebagai operator, freeze dilepas/mutex0/prepared0. Indeks Beta16.384B pada dataset kecil saat rilis; bukan estimasi ukuran pada1juta. Tidak ada POST bisnis atau perubahan baris bisnis oleh operator; cadangan/data tidak diekspor.

SRE independen memberi ACCEPT_SCOPED_RELEASE39_CLOSURE setelah memeriksa sumber verifier, segel dan receipt. Tujuh GET HTTPS cookie-free lulus: health/login200, Buku Besar/Akun/KasBank/Draf/detailJurnal signed-out401/no-store. Kesalahan instrumen awal mengharapkan401 pada GET/jurnal dipertahankan; source hanya menyediakan/jurnal/{id}, sehingga404 tersebut bukan regresi. **UI staf setelah login belum diuji pada hosted**, dan GET ini bukan benchmark Railway.

Rollback aplikasi reader31 kompatibel dengan32 (app subtree sama); indeks hanya dihapus melalui kompensasi bernomor sah berikutnya, tidak menulis ulang marker32. Uji kompensasi privat sebelumnya mempertahankan histori dan rollback atomic; tidak ada0033 produksi yang diterbitkan. Jangan restore backup menimpa penulisan bisnis baru. Koneksi/tail Buku Besar, saldo Kas & Bank dan modul lain pada matriks tetap pekerjaan audit; rilis indeks ini tidak menutup semuanya.


## Baseline awal Kas & Bank — exact99/schema32, 1 Desember

Rencana Kas & Bank yang sudah direview tetap menjadi acuan. Audit ini berada di worktree terpisah dari sumber rilis #39 yang dibekukan. Belum ada perubahan aplikasi, kandidat yang didorong ke GitHub, atau deployment baru. CI penuh tidak dijalankan. [Bukti terstruktur](bukti-performa-kas-bank.json) memisahkan lingkungan, tahap, hasil dan lokasi artefak.

Fixture memakai PostgreSQL 18.7 ARM native, dibatasi 0,5 CPU dan 500.000.000 byte RAM (efektif 499.998.720 byte), tanpa swap. Arsip schema32 dipulihkan satu kali, tanpa mengulang migrasi. Perbandingan 84 tabel, tiga sequence, ACL dan definisi lulus. Perbedaan label algoritme fingerprint diselesaikan lewat pemeriksaan sumber dan whitelist dua label; kegagalan awal dipertahankan. Probe kesiapan awal hanya melalui UNIX socket. Kesiapan TCP/TLS dan PID stabil dibuktikan kemudian, bukan diklaim sebagai guard sebelum restore.

Distribusi awal mencakup 1.002.901 baris jurnal global: 901.022 pada A dan 100.170 pada B, dengan **nol baris kas pada kedua role target**. Ini bukan bukti skala satu juta transaksi kas. Writer asli dengan LOGIN yang sah menambahkan sembilan jurnal/18 baris untuk oracle: saldo A Rp1.450 dengan tujuh baris kas, B Rp9.000 dengan satu baris kas. Akun aktif kosong, akun nonaktif berhistori, grup bertingkat, transfer, dan akun bernama Bank di luar kelompok1100 diperiksa. Kode/nama akun yang sama pada kedua perusahaan menghasilkan saldo yang berbeda sesuai oracle.

Pemeriksaan periode awal ditolak sebelum ada penulisan. Versi berikut memeriksa metadata periode lewat QA admin, dengan perusahaan dan tanggal yang tepat; tidak ada grant atau perubahan pada guard periode writer. Seluruh data lama tetap. Satu ANALYZE atas rekening/jurnal/baris_jurnal dijalankan setelah penambahan semantic dan di luar interval ukur, tanpa VACUUM atau reset statistik. Baseline saat ini berisi 1.002.919 baris dan 20.875 header. Statistiknya berbeda dari kontrol kas kosong. Pemindaian fingerprint di luar interval dapat menghangatkan cache; tidak ada cache eviction.

### Waktu yang diukur

Kontrol kas kosong memakai 30 sampel per role dan tiga warmup. P50 nearest-rank A/B, dalam ms: koneksi TCP/TLS/auth/driver 16,851/18,470; SALDO 5,659/5,097; MUTASI_HAPUS 687,425/171,453. Total mikro p50 787,241/208,379 dan p95 899,567/289,567. Mikro ini memakai satu koneksi, bukan seluruh route yang memakai delapan koneksi.

Satu EXPLAIN per role menunjukkan pemindaian 901.022 baris/18.055 header A dan 100.170/2.037 B sebelum filter kas menghasilkan nol baris. ExecutionTime 770,563/159,373 ms bukan p95. Sumber launcher inline dipulihkan dari catatan tool setelah proses selesai; segel sumber sebelum eksekusi dan fingerprint query runtime belum ada pada artefak lama tersebut. Keterbatasan dipertahankan, tanpa mengulang run.

LIGHT melalui login asli → sidebar (Menu pada390px) → Kas & Bank menghasilkan 48 GET: 40 sampel terukur dan delapan warmup, empat login, serta 60 request ASGI keseluruhan. Tidak ada POST bisnis atau request tidak dikenal. Semua urutan dan nilai pada dua tabel DOM cocok dengan oracle; kerangka DOM terlihat sebelum data, tanpa body overflow atau galat JavaScript.

| Role / lebar | HTTP p50 / p95 (ms) | Klik → data p95 (ms) |
|---|---:|---:|
| A /1366 |914,2 /960,6|967,2|
| A /390 |878,2 /922,9|952,0|
| B /1366 |633,0 /666,8|696,8|
| B /390 |572,0 /798,3|824,6|

Klik → kerangka p95 berada pada kisaran98–133ms. Dengan n10 per sel, p95/p99 sama dengan maksimum observasi; ini bukan SLO Railway atau ukuran physical paint.

Profil DETAILED terpisah memakai lima sampel per role pada1366px. Setiap GET benar-benar memakai delapan koneksi TLS baru (enam identity dan dua tenant), 13 kueri baca (10SELECT dan tiga WITH), serta satu SET RR. BEGIN/COMMIT implisit tidak masuk hitungan SQL aplikasi. Rata-rata komponen yang tidak bertumpuk:

| Mean ms/request | A | B |
|---|---:|---:|
| ASGI total |922,548|578,325|
| Koneksi TCP/TLS/auth/driver |184,210|179,396|
| Execute + fetch |715,097|376,782|
| Commit/close baca |7,469|7,519|
| Fungsi HTML `_ringkasan` |0,093|0,071|
| Residual belum terurai |15,678|14,557|

Di dalam SQL, MUTASI_HAPUS memakai 606,930/289,929ms dan SALDO14,108/5,516ms. Envelope bertumpuk tidak dijumlahkan. `_ringkasan` hanya fungsi tabel, bukan seluruh HTML atau render browser. Waktu driver bukan PostgreSQL-only execution; residual bukan jaringan murni. Dua belas GET profil dan dua login tepat, tanpa POST bisnis. Sebanyak22 eksekusi tidak terklasifikasi hanya berasal dari login/draf di luar target dan tetap disimpan. Hasil profil tidak digabungkan dengan LIGHT.

Resource aktual dicatat per tahap dalam JSON. Counter CPU, throttle dan I/O mikro mencakup seluruh66 koneksi termasuk warmup; RAM hanya dua endpoint, bukan puncak. LIGHT/DETAILED memiliki counter CPU seluruh run dan sampel jumlah RSS proses turunan yang dapat menghitung halaman bersama lebih dari sekali. Harness browser tidak mengumpulkan memory.current/events atau io.stat. Peak kontinu, atribusi CPU/I/O per request, lock wait/hold dan resource Railway belum diukur. Throttle belum dibuktikan sebagai penyebab latensi.

### Integritas, akses dan batas cakupan

Sesudah LIGHT, 83 tabel selain sesi (termasuk percobaan_login), tiga sequence, ACL, definisi, locale, atribut role dan membership tetap; 324 sesi lama cocok, dengan empat login baru A2/B2. Sesudah DETAILED, 328 sesi lama cocok, dengan dua login baru A1/B1. ID/hash/token/cookie baru hanya dipakai di memori untuk pemilahan. Saldo dan urutan kas tetap. Controller, worker, server thread dan PID turunan yang diketahui sudah berhenti, dengan pending=null. SRE independen menghitung ulang raw dan menerima dekomposisi sesuai cakupannya.

Auto-review menolak salinan kredensial sintetis tambahan karena persistensi rahasia; operasi itu tidak dieksekusi. Alternatif yang direview memakai anonymous PIPE untuk identity+A+B saja, lalu environment lokal worker bagi konfigurasi aplikasi asli. Tidak ada nilai/path admin pada worker, salinan kredensial baru, atau pewarisan ke browser/subprocess.

Factory actor bersama dengan role tambahan ditahan sebelum grant, karena beberapa validator ACL hanya mengizinkan pilot A/B. Review AppSec awal dicabut setelah batas ini ditemukan. Tidak ada perubahan hak, validator atau binding untuk memaksakan tes. **Ganti perusahaan dengan satu actor (K08) belum diuji**; dua login terpisah hanya membuktikan isolasi hasil baca fixture ini. Rute belum memiliki filter tanggal/cutoff atau rekening koran; fitur tersebut tidak diklaim tersedia.

Masih terbuka: kas aktual100ribu/1juta, batas100baris dan detail ID perusahaan lain, reader Hapus saat runtime, snapshot bersamaan dengan writer, expiry/error/stale state, physical phone/Safari/BFCache dan seluruh alur keyboard. Web/browser Mac tidak dibatasi seperti Beta; Python3.11.5 berbeda dari Beta3.11.17. Ini bukan pengukuran hosted atau penutupan audit seluruh modul.

Berikutnya: pertahankan saldo/urutan kas sambil menambah histori nonkas, lalu ukur cohort kas100k/1m sebelum memilih perubahan query.

### Checkpoint pertumbuhan nonkas — tertahan pada300 dokumen

Satu eksekusi controller manifest3c741 berhenti karena guard VM bersama mencatat kenaikan pswpout enam halaman. Ketiga log PENDING/COMMIT-PENDING/COMMIT-KNOWN cocok untuk300 dokumen A berurutan0–299; pending=null. Itu setara15.000 baris fisik menurut payload, belum merupakan postproof retensi. Tidak ada OOM pada fixture; asal kenaikan swap VM belum diketahui. Guard dan anggaran tidak diubah, controller lama tidak diulang, dan sisa1.700 dokumen belum diposting. Rekonsiliasi prefix secara baca-saja disiapkan sebelum mempertimbangkan kelanjutan. Tidak ada ANALYZE atau benchmark pertumbuhan; baseline di atas tetap merujuk dataset sebelum pertumbuhan.

Pemeriksaan metadata setelah penghentian guard menemukan41 container aktif: satu fixture audit saat ini dan40 lab Lajur lama pada tmpfs. Tidak ada exec, stop atau penghapusan terhadap40 lab tersebut; metadata tidak dianggap bukti bahwa lab tidak digunakan atau penyebab latensi/swap. VM belum merupakan lingkungan yang terisolasi dari seluruh lab lama. Perbandingan mendatang harus mencatat konteks ini dan tidak mencampur baseline lintas perubahan resource/cache.

Pembaruan: satu rekonsiliasi baca-saja prefix lulus dalam35,847detik. Seluruh data lama pada84tabel tetap;300 header/payload dan15.000 baris baru tepat, tiga sequence berubah hanya sesuai audit_draf+300, sesi tetap330 dan1.700 ID sisa belum ada. Kas A145.000minor/B900.000minor serta urutan mutasi tidak berubah. Snapshot saat ini1.017.919baris/21.175header. Guard5detik dan interval proof tidak mencatat kenaikan swap-out/OOM, tanpa mengubah anggaran atau menghentikan lab lain. Kesamaan hash password rolePG terhadap proses gagal sebelumnya tidak diukur ulang; atribut/membership, tabel pengguna, dan LOGIN lama tiga reader dibuktikan terpisah. Adapter lanjutan hanya untuk1.700 dokumen yang belum ada masih dipersiapkan; controller awal dan300dokumen tidak diulang.

Review SRE independen menerima rekonsiliasi prefix sesuai cakupan. Waktu35,847detik adalah controller keseluruhan; jendela counter kapasitas adalah5,017detik awal dan29,764detik sesudahnya. Delta swap-in/out dan OOM nol, tetapi memory.maxevents bertambah3.875 serta majorfault673 selama pemeriksaan berat. Endpoint RAM bukan puncak; kelulusan baca-saja ini bukan bukti kapasitas writer berikutnya. Writer lanjutan tetap harus melewati guard baru yang sama.

### Pertumbuhan nonkas lengkap —2.000 dokumen

Kelanjutan satu kali memposting1.700 dokumen tanpa mengulang300 dokumen awal. Cohort total2.000 dokumen/100.000 baris nonkas lulus dua rekonsiliasi retensi: seluruh84tabel baseline awal dan seluruh snapshot prefix tetap setelah mengecualikan ID baru yang tepat. Sesi330, definisi, ACL dan locale tetap; audit_draf bertambah2.000 keseluruhan. Saldo A145.000minor/7baris kas dan B900.000minor/1baris beserta urutan mutasi tidak berubah. SRE menerima bukti sesuai cakupan; ini bukan cohort100ribu kas. Snapshot saat ini1.102.919baris/22.875header.

Run suffix93,086detik memiliki17checkpoint per100commit; delta swap-in/out/OOM VM serta OOM fixture nol. Sampel memori tertinggi499.957.760byte mendekati batas499.998.720; maxevents+7.719, CPU43,322detik dan throttle41,429detik adalah counter seluruh run, bukan puncak kontinu atau sebab latensi.

Satu ANALYZE tambahan tiga tabel setelah cohort dijalankan di luar pengukuran:1.215,765ms, manualanalyze_count1→2 dan autoanalyze_count tetap1. Fingerprint pg_stats cec916→8a57. Tidak ada VACUUM/reset atau perubahan jurnal. Setelah Mac tersambung kembali, pemeriksaan memastikan tidak ada config/auth/runs SQLcompare yang sempat tersimpan; seed dan ANALYZE tidak diulang. Eksperimen query baru tetap belum dijalankan sampai preflight baca-saja dan aktivasi exact selesai.

### Kandidat kueri mutasi — eksperimen berpasangan selesai

Satu varian mengganti JOIN daftar akun kas dengan membership pada baris jurnal, memakai indeks perusahaan/akun yang sudah ada. CTE aset1100, RLS, filter Hapus, setiap baris kas, enam kolom, urutan dan batas100 tetap. Akuntansi serta AppSec menerima semantik/sumber sesuai cakupan. Aplikasi lokal sekarang menghasilkan SQL yang byte-identik dengan varian terukur; ini belum izin rilis.

Pada dataset nonkas1.102.919baris dengan kasA7/B1,15blok ABBA per role memberikan30sampel/arm+3warmup:132baca,60pasangan, empat EXPLAIN. P50/p95 A baseline501,800/691,269ms→6,720/54,626; B154,037/242,891→3,090/9,469. Semua132tuple terurut cocok oracle dan60/60pasangan lebih cepat. Identitas server aktual34koneksi, TLS, RR/read-only, RLS dan konteks tepat; sumber serta statement dipin. SRE menghitung ulang dan menerima bukti. P99 n30 adalah maksimum sampel, bukan SLO; waktu driver SQL bukan HTTP.

Plan tunggal menunjukkan kunjungan baris jurnal turun A991.036→7 dan B110.174→1, tetapi header jurnal masih19.862/2.239. Jangan mengklaim seluruh kebergantungan histori hilang. Resource seluruh interval: CPU13,807detik, throttle27,211detik; RAM endpoint425,419→432,329MB; cgroupread6.860.800byte/write0. Counter OOM tersedia nol, oom_group_kill tidak tersedia=null/warningtrue. Ini bukan peak, atribusi per-query, atau bukti penyebab.

Controller/worker dan koneksi tertutup. Pemeriksaan ps pertama ditolak sandbox default sebelum menulis closure; pemeriksaan host-only melalui eskalasi yang sesuai kemudian lulus, tanpa mengulang SQL. Fase aktivasi ditutup setelah proses selesai; snapshot RUN dipertahankan. Sertifikat asli memiliki footer template UNKNOWN yang stale: hasil SQL sekarang diketahui, sedangkan HTTP/produksi belum. Satu postproof baca-saja mempertahankan84tabel/sequence/ACL/definisi dan pg_stats exact; tidak ada seed atau ANALYZE ulang. Enam tes lokal presentasi/flag lulus. Kandidat belum dipush/deploy; pengujian kas aktual100k/1m, batas100baris, kasus Hapus, regresi dan HTTP masih wajib.

## Kandidat107 Kas & Bank — penutupan profil besar, belum rilis

Aplikasi dibekukan pada `107fad242cdde92d9c41ac57a70fd27368c09e0e`, digest99berkas `2c8688d5…`. Perubahan hanya membership akun pada MUTASI; SQL yang dipakai route dengan Hapus byte-identik varian2f3e yang diuji. Tidak ada writer, skema, grant, dependency, pooling atau UI yang diubah. Worktree dokumentasi ini terpisah dari kandidat dan sumber Beta39.

Cohort kas100k lalu total1m diposting melalui writer publik asli sekali per ID. Dua tahap mempertahankan semua data lama, sumber debit-kredit, batas potongan49baris kas dan partial chunk lama. Total akhir2.123.329baris fisik/43.285header; kas1.000.008baris termasuk8semantic, bukan1juta faktur. Ada20.410header cohort kas. Skala jumlah header dan distribusi lain tetap sumbu tersendiri. Satu ANALYZE tiga tabel setelah100k dilakukan di luar interval; setelah1m, freshness proof menemukan penulisan terakhir belum tercakup autoanalyze, sehingga satu ANALYZE hanya jurnal/baris dilakukan, bukan rekening atau VACUUM/reset. Tidak ada pengulangan seed/ANALYZE saat koneksi pulih.

Oracle independen akuntansi/SRE direkonstruksi dari payload, actualheader/postedAt dan8baris semantic; top100 tidak dihitung dari query kandidat. Cohort1m membuktikan100cashLINES =49+49+2 dari3jurnal per role, dengan nominal berulang yang tetap dipertahankan. Dua tahap masing-masing melewati10cutoff tanggal dan6foreign-table reads menggunakan LOGIN/TLS/RLS asli. UI tidak mempunyai filter cutoff; bukti tanggal SQL tidak disebut fitur UI atau sertifikasi neraca formal.

SQL1m132baca/60pasangan ABBA: A p50/p95 1600/1779→1186/1366ms, B491/593→109/166. Seluruh tuple terurut cocok dan60/60pasangan lebih cepat. Pada100k A p95 852→164 dan B276→50. Dengan1m, kandidat masih mengunjungi900.007/100.001baris kas serta38.230/4.281header. Target200ms untukA belum tercapai. Waktu execute+fetch driver dan EXPLAIN tunggal bukan p95 PostgreSQL murni atau HTTP.

LIGHT terpisah272GET=240terukur+32warmup,30sampel/arm/role/lebar1366/390. Seluruh DOM2tabel terurut, freshdocument, kerangka-sebelum-data, table-region dan bodyoverflow cocok;120/120pasangan HTTP/DOM/document lebih cepat. Delapan screenshot baseline/kandidat berpasangan byte-identik; ini bukan audit aksesibilitas penuh atau physicalpaint. P95HTTP A1366 3034,4→2245,0/A3903355,1→2541,6/B13661330,7→543,7/B3901255,2→585,3ms. P95DOM3066,4→2265,4/3397,4→2590,1/1353,9→569,0/1273,7→657,5. P99n30 adalah maksimum sampel, bukan SLO.

DETAILED terpisah24GET,20terukur+4warmup, n5/arm/role1366, pasangan mulai3/2 dan2/3 secara global5/5. Setiap request benar-benar memakai8TLS (6identity+2tenant),13read+1SET; primitive union=sum/overlap0. Rata-rata ASGI A2413,808→1963,928ms, B865,715→447,517. KandidatA: connect178,781ms; MUTASI1294,318; SALDO400,252; helperHTML0,720; commit/close7,554 dan residual17,454. Envelope tidak dijumlahkan. Target unclassified0;44eksekusi login/draf di luar target tetap disimpan, termasuk DML autentikasi. Ini bukan jaringan murni, seluruh render, atau penyebab CPU/lock yang sudah didiagnosis.

Resource seluruh interval memakai PG nativeARM18.7/.5CPU/499.998.720byte/noSwap, web/browser Mac tidak dibatasi, VM masih bersama40labtmpfs lama yang tidak diubah. RAM sampel mendekati kuota; counter CPU/throttle/I/O mencakup seluruh run. VMswap/OOM yang tersedia tidak bertambah, oom_group_kill tidak tersedia=null. Tidak ada klaim peak, headroom, per-request CPU/I/O, lockwait/hold atau kinerja Railway. Python3.11.5 berbeda dari Beta3.11.17.

SetelahLIGHT:83tabel nonsesi/3sequence/ACL/definisi/locale tetap,330sesi lama utuh+8loginbaru. SetelahDETAILED:338sesi lama utuh+4loginbaru, total342. Matching sesi hanya di memori berdasarkan request epoch→redirect dan kontrak8jam; tidak menyimpan ID/hash/cookie/token. Saldo, top100 dan pg_stats435e tetap, actual3TLS/RR/read-only/RLS dan cleanup process/thread lulus. SRE independen menghitung ulang sumber/raw/kuantil/retensi. Equality nilai hash passwordPG tidak diukur ulang.

Satu verifier baru sempat berhenti sebelum DB/probe karena manifest memakai digest kontrakcc0e sebagai SHA berkas reader. Provenance Git99/arsip lama/kedua arm menunjukkan byte9539/hashfile2f5b yang identik. Hanya satu pin manifest dibetulkan, oldfailure dan manifest diarsipkan, reader/EXPECTED/ready tidak diubah. Tidak mengulang browser/seed/ANALYZE; proof retensi baru kemudian lulus.

Gerbang tersisa: satu Biaya QA baru Rp100→Ubah/Batal→UbahRp150→Hapus, positiveHapus sebelumLIMIT100 dan snapshot satu readerRR yang overlap publicCREATE. Kontak/akun/periode sudah diverifikasi baca-saja. Simpan Rp100 sudah terkonfirmasi sekali melalui browser; observer RR lama tetap dan snapshot baru melihat satu jurnal seimbang. Native AFTER_CREATE mempertahankan seluruh jurnal lama setelah mengecualikan J0 baru yang tepat, dengan sesi343→344. Batal/Ubah/Hapus belum dijalankan. Dua belas Hapus global tidak dijadikan bukti positif karena belum ada deletedcashlineA. Ganti perusahaan dengan satu actor, seluruh keyboard/Safari/error/expiry/BFCache dan hostedstaff tetap belum diuji. CI penuh NOTRUN; CI terarah exact/push/deploy belum dilakukan. Rollback aplikasi ke99 kompatibel schema32; jangan restore data menimpa transaksi baru.

### Checkpoint QA fungsional — Simpan terbukti, lanjutan belum selesai

Kasus `QA-K40-RR-B7D3EFF1EB15` hanya pada fixture sintetis milik audit: satu POST303 menyimpan BiayaRp100, DrQA40-EX10000/CrQA40-A10000minor. Reader RR yang sudah terbuka tetap membaca baseline; transaksi baca baru melihat saldo turun10000 dan mutasi baru+99baris lama tepat. Native AFTER_CREATE `7a77d03c…` membuktikan tambahan tepat1header/2baris serta semua GL lama, perusahaanB dan akun lain tetap. Bukti ini bukan uji dua penulis.

Pengendali browser berhenti pada batas tunggu gerbang AFTER_CREATE sebelum Root melepasnya. Native proof sudah lulus; ini kegagalan koordinasi instrumen, bukan bukti kegagalan posting aplikasi. Semua proses yang diketahui tertutup; tidak ada EDIT atau DELETE. CREATE berstatus diketahui dan tidak diulang. Aktivasi lama ditutup permanen; lanjutan yang sedang ditinjau hanya pada dokumen yang sama, tanpa kemampuan CREATE, dengan baseline sesi baru sebelum Batal. Kasus V4 sebelumnya berhenti pada pratinjau422 karena instrumen memakai koma, tanpa POST bisnis; keuangan lama dipertahankan dan sesi342→343 direkonsiliasi. Tidak ada transaksi hosted, push, CI atau deploy pada tahap ini.

### Lanjutan QA — Batal dan koreksi terbukti, Hapus belum

Login baru mempertahankan344sesi lama menjadi345 dan seluruh83tabel nonsesi tetap, proof5b54fac7. Setelah pratinjauRp125 lalu Batal, snapshot84tabel/3sequence/ACL/definisi/locale byte-identik0cc6, proofd7d478b7; SRE menerima. Satu EDIT303 mengubah dokumen QA menjadiRp150 pada versi terbaru`da7ac4d0…`; native002d60db dan reviewer akuntansi/SRE menerima J0utuh/R0pembalikRp100/J1penggantiRp150, saldoA134.680.000minor/hot107.337.500 danBtetap. Seluruh baris canonicalA lama dan seluruh canonicalB dipertahankan sesuai ruang lingkup proof; bukan klaim seluruh84tabel sama lintas koreksi.

Instrumen kemudian timeout baca-saja: ia mencari label nomor asli exact, sedangkan daftar memang menambahkan` · versi 2`. Tidak ada DELETE atau percobaan ulang EDIT. Worker/thread/PIDyang diketahui tertutup, closure60778514; aktivasi ditutup permanen. Lanjutan yang ditinjau dibatasi Hapus versi aktif yang sama dengan budgetsCREATE0/EDIT0/DELETE1, login baru dan baseline native baru; navigasi tetap sidebar→cari→tautan versi aktif. Ini perbaikan instrumen, tanpa perubahan aplikasi. ReceiptKNOWN-EDIT membawa preview_textRp100 warisan CREATE; matching requestRp150/JSONvalid dan postingRp150 terbukti, tetapi teks DOMpratinjauRp150sebelumEDIT tidak tersimpan dan tidak diklaim. Tidak mengulang EDIT demi bukti visual.

### Penutupan fungsi Hapus — bukti lulus, cacat kode keluar instrumen dicatat

TautanRiwayat yang dipilih aktual berlabel`QA-K40-RR-B7D3EFF1EB15 · versi 2` dan href tepat versi`da7ac4d0…` (d6d24485). Halaman konfirmasi3398ab9d menampilkanTotalRp150,00/tanggal30-11-2026/kas+Rp150/beban−Rp150. Setelah konfirmasi Root, tepat satu DELETE3030760d5fd mencatat event5024af82; CREATE danEDIT tidak diulang. NativeFINAL30be570a/SRE/akuntansi menerima mirrorR1d764 yang hanya membalikJ1aktif, keutuhanJ0/R0/J1, netkas/beban0 dan kasA134.695.000minor/hot107.352.500/B35.850.000. Empat baris kas audit tetap tersimpan; tampilan100baris pulih keC2.

DOMakhir390dan1366 identikC2, termasuk saldo/urutan/tautan; akses jurnalBmelaluiA404 dan signed-out401 lulus. Worker/thread/PIDyang diketahui tertutup dengan psberhasil. Namun CLIasli keluar1: predicate akhir masih membandingkan nama sukses mode lama, sementara statehasil/closure sudahPASS_SCOPED_HAPUS_ONLY_CLOSED(e8a265f3). CLIasli tetap**tidak hijau**, sumber/receipt tidak diubah. SRE menerima bukti fungsi/closure secara terpisah dan meminta validatoroffline+regresi predicate tambahan, tanpa login/DB/browser/POSTulang. Sampai sertifikat tambahan danCIexact selesai, belum ada push/deploy. Bukti pratinjauDOMEDITRp150 tetapNOT_RECORDED.

### PR41 dipush/CI terarah lulus — deploy belum diterapkan

[PR41](https://github.com/hadimulyautama/lajur/pull/41) head107/base99 dipush tanpa mengubah kandidat. [CI46738055869](https://github.com/hadimulyautama/lajur/actions/runs/46738055869) SUCCESS attempt1/pull_request/head107;9selector+6KasBankunit dan syntax1file PASS, fullNOTRUN. Reviewintegrasi terpisah telah ditutup: SRE menerima sertifikat offlineecaaf32c/assessment3f7dd555/regresi7case4bdfb2c3 untuk bukti fungsi, dengan CLIasli tetaprc1 dan batas visualEDIT150/Safari/hosted/replay/twowriter tetap.

Railway stagedpatch34e6f967-256a-4e55-9033-b865acee22cc hanya2field sourcewebaccounting: branchdancommit99→107; SRE resmi menerima cakupan/rollback/schema32 tanpa migrasi. Panggilan accept-deploy terbatalkan oleh pengguna setelah623detik tanpa hasil sukses. Readback sesudahnya tetapSTAGED/2field/non-destructive; deployment0bf71c52/SUCCESS/exact99 masih aktif dan belum ada deployment107. Status kartu asli belum dapat dipastikan dari toolaborted; tidak mengulang accept atau membuat kartu baru. Rilis41 **belum tayang** dan tidak ada migrasi/POSThosted.

## Rilis 41 — mutasi Kas & Bank tayang; audit modul berlanjut

[PR #41](https://github.com/hadimulyautama/lajur/pull/41), exact `107fad242cdde92d9c41ac57a70fd27368c09e0e`, tayang pada 2 Desember 2026 pukul 08:57 WIB. Setelah pengguna menyetujui patch, Railway mengonfirmasi `committed=true`; deployment `86fccbc3-2732-498c-9579-329da562ff6c` SUCCESS dan tidak ada patch tersisa. Verifikasi runtime baca-saja mencocokkan project, environment accounting, service web, deployment, SHA, 99 berkas aplikasi (digest `2c8688…`), 23 flag, Python 3.11.17 dan health 200. Tidak ada migrasi, perubahan variabel/resource atau POST bisnis hosted. Rollback aplikasi ke 99 tetap kompatibel dengan schema 32; restore tidak dijalankan.

Smoke HTTPS akhir menggunakan tujuh GET tanpa cookie/kredensial: health 200, login 200, root 303 menuju login, serta Kas & Bank/Biaya/Buku Besar/Akun 401. Request browser memakai Accept HTML; halaman pemulihan memiliki tautan Masuk kembali dan no-store. Dua instrumen awal gagal karena syarat cache yang keliru pada redirect root dan ekspektasi HTML tanpa Accept browser. Sumber `main.index` dan `pemulihan_web.wants_html` memastikan kontraknya. Sumber/failure lama dipertahankan; hanya instrumen diperbaiki, dengan assertion no-store login/401 dan pemulihan tetap. Ini bukan benchmark Railway atau uji staf setelah login.

Closure privat `/private/tmp/lajur-release41-zevvjqi3/CLOSURE41.json` berisi hash runtime, HTTPS, CI dan failure. CI 46738055869 SUCCESS pada exact107/attempt1: 15 unit dan sintaks; **full CI NOT RUN**. Bukti fixture Simpan/Batal/Ubah/Hapus dan sertifikat tambahan diterima sesuai cakupan. CLI fixture asli tetap rc1/tidak hijau; pratinjau visual EDIT Rp150 tetap NOT_RECORDED.

Berikutnya: agregasi saldo yang membaca histori dan delapan koneksi TLS, lalu modul lain menurut matriks. Sasaran 200 ms untuk tenant A pada corpus besar belum tercapai. Tidak mengklaim audit seluruh modul sudah selesai.
