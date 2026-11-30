# Audit performa per modul — Lajur

Checkpoint 30 November 2026 WIB. Dokumen ini mengukur implementasi yang tersedia; peta fitur Kledo tetap memakai [REGISTRI-FITUR.md](REGISTRI-FITUR.md).

Baseline aktif: rilis #37, SHA runtime `b191de5b436834ac927c5704a94a7f04a39f6001`, PostgreSQL 18.7, schema 0031. Seluruh 99 berkas aplikasi identik dengan kandidat yang disetujui, `b91370d`. Selisih pin konfigurasi dan SHA runtime dicatat pada [bukti rilis](bukti-simulasi-keuntungan.json); penyebabnya belum diketahui. Branch sumber aplikasi dibekukan dan dokumentasi dipisah. Audit ini belum memasang indeks, pool, cache atau read model pada Beta.

## Matriks cakupan

Gunakan status **tayang**, **tidak perlu perubahan pada lingkup yang dibuktikan**, **kandidat/lab**, **belum diukur**, atau **tertahan/belum tersedia**. Modul yang belum diukur tidak dianggap cepat atau lulus. Kesimpulan pada satu alur tidak menutup audit seluruh modul.

| Modul atau alur | Entry dan perilaku yang ditemukan | Status bukti aktual | Langkah berikutnya |
|---|---|---|---|
| Buku Besar |`GET /buku-besar`, `web.py:505–517`; agregasi seluruh baris jurnal yang terlihat oleh RLS perusahaan. | Baseline native 100 ribu dan 1 juta baris tambahan selesai: SQL dan browser HP/desktop, oracle per akun cocok. Belum ada optimasi tayang atau bukti beberapa juta/Railway. | Perbandingan indeks dengan statistik identik, biaya tulis/lock/autovacuum dan rollback; pisahkan koneksi dari agregasi. |
| Saldo akun |Ringkasan Buku Besar dan `/kas-bank`; `/akun` menampilkan katalog akun. | Belum diukur per entry. Katalog akun, saldo kas dan saldo GL mempunyai arti berbeda. | Gunakan hasil audit query GL yang relevan; ukur koneksi dan cocokkan saldo. |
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
| Simpan, COMMIT, lock dan nomor |Mesin posting bersama dan modul transaksi. | Skala writer belum diukur; QA integritas sebelumnya tidak menjadi benchmark latensi. | Pisahkan COMMIT/deferred checks, durasi menahan/menunggu lock, kontensi nomor per tahun, dan histori sumber SKU. |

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

Hipotesis indeks: `(perusahaan_id, akun) INCLUDE (debit, kredit)`. Indeks belum dipasang atau dimasukkan ke migrasi. Ukur role/RLS exact, tenant besar/kecil, visibility map, data baru ditulis, autovacuum, rencana SQL, buffer, latensi, ruang dan biaya tulis. Petunjuk lama 600 ribu baris/20 tenant dengan RLS sederhana tidak menjadi bukti aplikasi ini.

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
