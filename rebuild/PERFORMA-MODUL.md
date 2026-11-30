# Audit performa per modul — Lajur

Checkpoint 30 November 2026 WIB. Dokumen ini mengukur implementasi yang tersedia; peta fitur Kledo tetap memakai [REGISTRI-FITUR.md](REGISTRI-FITUR.md).

Baseline aktif: rilis #37, SHA runtime `b191de5b436834ac927c5704a94a7f04a39f6001`, PostgreSQL 18.7, schema 0031. Seluruh 99 berkas aplikasi identik dengan kandidat yang disetujui, `b91370d`. Selisih pin konfigurasi dan SHA runtime dicatat pada [bukti rilis](bukti-simulasi-keuntungan.json); penyebabnya belum diketahui. Branch sumber aplikasi dibekukan dan dokumentasi dipisah. Audit ini belum memasang indeks, pool, cache atau read model pada Beta.

## Matriks cakupan

Gunakan status **tayang**, **tidak perlu perubahan pada lingkup yang dibuktikan**, **kandidat/lab**, **belum diukur**, atau **tertahan/belum tersedia**. Modul yang belum diukur tidak dianggap cepat atau lulus. Kesimpulan pada satu alur tidak menutup audit seluruh modul.

| Modul atau alur | Entry dan perilaku yang ditemukan | Status bukti aktual | Langkah berikutnya |
|---|---|---|---|
| Buku Besar |`GET /buku-besar`, `web.py:505–517`; agregasi seluruh baris jurnal yang terlihat oleh RLS perusahaan. | Prioritas pertama. Sumber sudah diverifikasi; belum ada hasil 100 ribu, 1 juta, beberapa juta baris atau persentil API. Eksperimen lama dengan RLS sederhana hanya petunjuk. | Fixture native dengan role/RLS aplikasi; 100 ribu → 1 juta, tenant besar/kecil; uji indeks hanya di lab sesudah baseline. |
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

Call tree `_session → _stream_page → session recheck → loader/_principal → principal recheck → session recheck` memberi **perkiraan statis delapan koneksi TLS baru dan sepuluh SQL** untuk satu GET penuh. Ini belum hitungan runtime. Hipotesis awal 7/8 dikoreksi setelah `_page()` ditemukan membuka satu koneksi identitas dan dua SQL sebelum kerangka. `db.py` belum memakai pool; middleware Host/env pada path ini tidak menambah SQL. Kerangka ditulis sebelum loader, sehingga klik → kerangka dan klik → data lengkap perlu diukur terpisah. Pengecekan otoritas dan perusahaan pada akhir request tetap dipertahankan.

Hipotesis indeks: `(perusahaan_id, akun) INCLUDE (debit, kredit)`. Indeks belum dipasang atau dimasukkan ke migrasi. Ukur role/RLS exact, tenant besar/kecil, visibility map, data baru ditulis, autovacuum, rencana SQL, buffer, latensi, ruang dan biaya tulis. Petunjuk lama 600 ribu baris/20 tenant dengan RLS sederhana tidak menjadi bukti aplikasi ini.

Cache, view, materialized view, summary, pool dan worker belum dipilih. Pilihan harus mengikuti biaya terukur dan dapat direkonsiliasi/dibangun ulang. Pertahankan satu PostgreSQL existing dan operasi langsung yang atomik/konsisten.

## Gerbang pengukuran dan integritas

- Pin commit, route, role, tenant, schema, hardware dan pengaturan. Fixture dimulai dari 100 ribu dan 1 juta baris seimbang; beberapa juta hanya jika relevan dan kapasitas memadai. Catat jumlah baris/jurnal dan distribusi sebenarnya.
- Ukur SQL, jumlah kueri/koneksi, rencana EXPLAIN ANALYZE, rows/buffers, I/O timing, WAL, ukuran indeks, p50/p95/p99, jumlah sampel, serta kondisi cold/warm. CPU, RAM, I/O dan lock dicatat atau diberi status **belum diukur**. Sampel kecil tidak menjadi SLO populasi.
- Waktu SQL, API/HTTP dan UI dipisah. Kontrol LIGHT dan profiling detail tidak dicampur. TTFB, kerangka, data lengkap dan overhead observasi diberi definisi. Sasaran p95 baca operasional sederhana di bawah 200 ms dipakai jika realistis; hasil fixture tidak dijanjikan sebagai kinerja Railway.
- Oracle berasal dari jurnal kanonis per akun/perusahaan. Total debit = kredit dan hasil sebelum/sesudah harus sama. Uji backdate, koreksi/pembalik/pembatalan, periode terkunci, tenant/RBAC, perpindahan perusahaan, respons usang, rebuild, rollback dan konkurensi sesuai entry yang tersedia. Gap cutoff atau fitur dicatat tersendiri.
- Factory sintetis memakai `posting_draf` yang sah. Ukur batch kecil, biaya seed dan disk sebelum data besar; tidak COPY ledger, menonaktifkan constraint atau melonggarkan RLS demi angka. EXPLAIN ANALYZE/load test hanya pada fixture terisolasi.
- Root menjadi satu pemilik aplikasi/migrasi/deploy. Peninjau PostgreSQL dan browser berbagi satu lab owned. Jangan restart tmpfs 15492 yang telah kehilangan data atau mengubah container lain. CI penuh hanya atas perintah eksplisit; tiap irisan memakai tes terarah, QA, rollback dan persetujuan resmi.

## Checkpoint pertama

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

Browser mulai micro GET baca-saja pada1366/390 dengan sampel kecil; hitungan8/10 dan waktu kerangka/data belum diukur pada checkpoint ini. Sesi login disiapkan di luar interval. Perpindahan perusahaan sah lintas target belum bisa diuji dengan fixture principal satu perusahaan per target; izin tidak diperluas agar tes tampak lulus. Isolasi setiap role dan oracle hasil tetap diuji. Pertumbuhan100ribu menunggu worker browser micro ditutup.
