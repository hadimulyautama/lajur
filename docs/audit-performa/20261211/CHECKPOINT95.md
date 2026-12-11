# Optimasi metadata #95 — revisi snapshot

## Status

Kandidat batch awal 6e94fcc ditarik setelah smoke hosted gagal dan OOM PostgreSQL. Beta sudah dipulihkan ke #94 3aacba5, deployment 76d6c7f8-a498-4595-af12-bc6863fd4cd1; health, empat worker dan integritas agregat terverifikasi. Lihat phase95/INCIDENT95-SUMMARY.md. Revisi ini belum diklaim tayang sebelum exact runtime diverifikasi.

## PERF95-02 — P1 — validasi metadata berulang dalam satu snapshot

Readiness dan pembaca aset berulang kali menanyakan metadata yang sama dalam transaksi baca RR yang sama. Solusi final memakai `read_snapshot95.ReadSnapshot`, turunan mesin `HealthCatalogue` yang sudah ada. Hanya hasil query metadata yang persis ada pada manifest boleh dipakai ulang, pada satu koneksi tenant milik satu scope. Query data biasa tetap dijalankan dan tidak di-cache. Semua SQL dan hash/ACL/RLS/predicate finansial asli dipertahankan, termasuk async; tidak ada query batch. Penulisan dan preview tulis tidak dibungkus. Exit, commit, rollback, cursor/transaction escape, kontrol sesi/transaksi atau error membuang/menonaktifkan cache. Tidak ada TTL atau cache hasil lintas request/tenant.

## Bukti dan batas

- 40 tes unit delta lulus (13 snapshot/lifecycle/wiring, 27 UI Aset); kontrak finansial dan health kembali byte-identik #94 sehingga bukti lama digunakan kembali. Exact targeted CI tetap gerbang berikutnya. CI penuh tidak dijalankan.
- Native PG18.7, dua tenant, TLS verify-full, 0,5 CPU/500 MB, ABBA 20 sampel/varian. Untuk DUA validasi berurutan dalam satu snapshot: query 144 → 71; p50 3.503,324 → 1.887,494 ms; p95 3.627,704 → 1.994,110 ms; p99/maksimum 3.680,758 → 2.011,524 ms. Ini komponen berpasangan, bukan satu panggilan readiness, HTTP, atau skala besar. Perubahan terakhir hanya penanganan query data di luar whitelist; jalur whitelist yang diukur tetap sama.
- Lima pembaca bersamaan, tanpa error atau OOM. Pembanding awal identik: CPU container 23,44 → 12,62 detik dan puncak memori tersampel 409,8 → 362,9 MB. Klien uji berada dalam container PG yang sama. Setelah runtime HTTP/dependensi dihangatkan, uji final lima pembaca tetap tanpa OOM/error, peak 417,8 MB dari batas 500 MB; angka ini bukan pembanding resource setara dengan baseline awal.
- ASGI app asli pada kode final, login/pilih perusahaan normal. Aset Tetap 200 dengan 223 hit metadata dari 367 pemanggilan (query data tetap ke server); Pembelian Aset 200, Pembelian 200, Jurnal Umum 200 dan health 200. Respons lengkap satu sampel masing-masing sekitar 4,00 / 2,01 / 2,10 / 2,11 / 4,57 detik. Bukan p95 hosted/browser. Masih di atas sasaran, diterima sebagai tahap awal sesuai ralat Pak Wahid, dengan audit lanjutan tetap terbuka.
- Native sync/async dua tenant lulus; foreign journal count nol. 213 tabel bisnis identik sebelum/sesudah, nol jurnal tidak seimbang atau baris lintas tenant. POST hanya autentikasi/pilih perusahaan pada fixture. Tidak ada uji tulis Beta.
- Fixture selesai dibersihkan sesudah proof disimpan; sumber dan bukti tidak dihapus. Tidak ada migrasi, writer, perubahan jurnal/stok/utang/DP/PPN, RBAC, flag atau sumber database.

## Promosi dan rollback

Push revisi ke PR #95 yang sama, base #94. Tunggu targeted checks exact dan review scope resmi Railway. Hanya pin sumber web dipindahkan ke revisi exact, mengganti pin batch yang ditolak. Database tetap 40907c8/skema 0074. Rollback kode memakai build #94, tidak menimpa database. Verifikasi runtime, HTTPS, empat heartbeat, smoke baca-saja dan tidak ada kenaikan OOM/recovery setelah aktivasi sebelum menyatakan RELEASED.

Audit keseluruhan belum selesai: skala 100 ribu/1 juta/10 juta dan 1–100 pengguna, seluruh modul, p95 HTTP, SQL/pool/lock/I/O serta UI harus dituntaskan bertahap. Sasaran 250 ms dan p95 daftar 200 ms tetap sasaran optimasi, bukan syarat mutlak rilis awal; integritas dan hak tetap wajib.
