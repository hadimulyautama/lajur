# Checkpoint optimasi katalog 95

Baseline Beta: #94, 3aacba514d5daec688f157c925e06a3ee86ba300, skema 0074. Kandidat lokal perf/katalog-sql-des11, belum dirilis saat checkpoint disusun. Satu pemilik implementasi/rilis.

## PERF95-01 — P1 — pembentukan katalog berulang

`financial_startup74.ready/async_ready` menjalankan 69 predicate, termasuk 31 katalog dengan format identik dan lingkup berbeda. Tiap katalog membangun ulang metadata JSON, ACL, RLS, constraint, trigger, indeks dan badan fungsi. Metadata lingkup terbaru menghasilkan JSON teks 1.390.689 byte pada fixture ini. Pembentukan JSON p50 200,027 ms dan JSON + hash p50 204,307 ms (8 sampel per varian); sampel kecil/berisik tidak membuktikan biaya hashing dominan. Tidak ada perubahan JIT global.

Solusi: `rebuild/app/catalogue_batch95.py` membentuk atom metadata sekali dalam satu pernyataan SQL, lalu tetap menghitung dan mencocokkan SELURUH 31 hash asal secara terpisah. 38 predicate lain tetap diperiksa dalam urutan dan tipe yang sama. Tidak memakai hash gabungan sebagai pengganti kontrak. Tidak ada cache hasil lintas request/koneksi; cache proses hanya menyimpan SQL yang dikompilasi dari konstanta kode. Template yang tidak dikenal memakai validasi lama.

`HealthCatalogue.read_catalogues` mempertahankan reuse hanya pada satu instance request dan snapshot RR/read-only yang sudah ada. Query disusun internal dari predicate asli; pemanggil tidak bisa memasangkan SQL sembarang dengan key cache. Jalur worker async memakai pemeriksaan yang sama.

## Bukti

- 94 unit terarah lulus, termasuk oracle negatif tiap 69 predicate, tipe, error, short-circuit, kontrak lama, async dan cache health. Lihat phase95/FINAL-TEST-SUMMARY.json. Ini bukan CI penuh.
- Native PostgreSQL 18.7, dua tenant, TLS verify-full, 0,5 CPU / 500 MB, satu ABBA, 20 sampel per varian, fresh TLS tiap sampel. Query komponen 72 → 42. Readiness p50 1.802,834 → 1.102,530 ms; p95 1.899,637 → 1.282,111 ms (32,5% lebih rendah); p99/maksimum 1.922,717 → 1.299,109 ms. P99 sama maksimum pada n=20. Ini komponen, bukan latency HTTP/Railway atau skala 100 ribu–10 juta.
- Tambahan setelah ABBA hanya cabang HealthCatalogue; AST jalur Trace tak berubah dibuktikan dalam ABBA-DELTA-APPLICABILITY.json. Jalur health baru diuji terpisah pada exact kode final.
- ASGI app asli, login/pilih perusahaan normal, GET Aset Tetap, Pembelian Aset, Pembelian, Jurnal Umum dan health semuanya 200 tanpa kegagalan loader. Respons lengkap satu sampel 1,41–5,78 detik; health 3,03 detik. Bukan angka p95 atau browser/render. Aset Tetap masih menjadi kandidat profiling berikutnya.
- Native sync dan async dua tenant lulus; foreign journal count nol. 213 tabel bisnis identik sebelum/sesudah, nol jurnal tidak seimbang dan nol baris jurnal lintas tenant. Auth POST hanya login/pilih perusahaan pada fixture. Tidak ada POST bisnis.
- Percobaan lookup fungsi trigger tidak menunjukkan manfaat yang jelas dan tidak diterapkan. Prototipe hash gabungan tidak dipakai. Kegagalan HTTP awal berasal dari assertion QA yang menghitung alert navigasi tersembunyi; oracle diperbaiki dan QA final lulus, bukan perubahan UI.
- FastAPI 0.115.6, psycopg 3.3.6, httpx 0.28.1. Resource CPU/RAM PostgreSQL dan I/O end-to-end belum diukur sebagai before/after; jangan mengklaim penurunan resource dari penurunan query saja.

## Status dan promosi

Sasaran 250 ms interaktif / p95 200 ms daftar belum tercapai. Sesuai ralat Pak Wahid, ini sasaran engineering, bukan penghalang mutlak rilis awal setelah optimasi wajar serta gerbang fungsi/integritas aman.

Kandidat hanya kode pembaca/validasi dan tes; tidak ada migrasi, writer, jurnal, stok, utang, DP, PPN, RBAC atau flag yang diubah. Rollback kode ke exact #94 3aacba5 pada skema 0074; tidak restore database. Push cabang privat, PR berbasis #94, tunggu checks terarah exact, review patch Railway hanya dua field sumber web, deploy resmi, lalu verifikasi runtime/HTTPS/health dan smoke baca-saja bila sesi tersedia. Tidak mengubah sumber DB 40907c8 atau mengulang migrasi.

Audit P0/P1 keseluruhan masih terbuka: skala 100 ribu/1 juta/10 juta, konkurensi 1–100, profil cold/warm, CPU/RAM/I/O/pool/lock, seluruh modul serta latency klik-ke-data belum dituntaskan. P0 bukti di atas tidak disamakan dengan audit seluruh alur bisnis.
