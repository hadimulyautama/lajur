# Handoff Neraca Saldo untuk paket gabungan

Tanggal 7 Desember 2026, Asia/Jakarta. **Siap dipadukan; belum tayang.**

Arahan terbaru Pak Ahmad: Neraca Saldo, Cetak Biaya dan PPN Tagihan Pembelian menjadi satu paket. **Tim Transaksi satu-satunya pemilik rilis gabungan.** Tim Laporan tidak push/deploy, mengubah konfigurasi/database Beta atau membuat rilis Neraca Saldo mandiri. Watch telah diubah agar hanya mengoordinasikan smoke laporan setelah paket gabungan live.

## Basis dan delta

Basis persis #70 `7635d1d2f5673ec767269c6361afdff87936382d`. Readback sebelum implementasi: deployment web `fc602eb6-693b-442c-8432-1310d5c3aaa4` SUCCESS; DB `acb81a8f-f21f-4266-b352-c55c28e4a7a0` SUCCESS; staged null. Schema0059/worker aktif berasal dari konfirmasi pemilik, bukan pemeriksaan SQL hosted oleh Tim Laporan.

Checkout terisolasi: `/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-neraca-saldo71-des7`, branch lokal `fitur/neraca-saldo71-des7`. Angka71 pada folder/branch adalah penanda kandidat internal, bukan rilis mandiri. Commit/diff final serta manifest bukti disampaikan sebagai artefak pendamping agar tidak membuat commit dokumentasi kedua yang memuat SHA dirinya sendiri.

Runtime hanya lima file:

- Baru `rebuild/app/neraca_saldo.py`: baca jurnal kanonis, jumlah integer minor, saldo awal/mutasi/akhir; pembaca penuh dan pembaca halaman server dengan agregat seluruh filter, read-only snapshot, timeout transaksi lokal.
- Baru `rebuild/app/neraca_saldo_web.py`: HTML `/laporan/neraca-saldo`, CSV `/laporan/neraca-saldo.csv`; DMY inklusif, pilihan akun nol, 10/20/50/100 default20, total penuh, cookie ukuran scoped per pengguna/perusahaan/laporan, kartu HP, tema dan guard existing.
- `rebuild/app/main.py`: import/include router tepat sekali.
- `rebuild/app/web.py`: satu entri sidebar Laporan→Neraca Saldo di guard posting existing.
- `rebuild/app/list_paging.py`: dua path Neraca Saldo melewati validator/cookie global dan memakai validator serta preferensi scoped milik adapter. Rute lain tidak berubah.

Tambahan nonruntime: seleksi CI `rebuild/tools/ci_targeted.py`; ekspektasi menu baru `rebuild/tests/test_sidebar.py`; dua file unit Neraca Saldo; oracle QA, helper cluster/seed, tiga runner HTTP/browser/startup dan lima SQL fixture; dokumen ini dan catatan registri. Tidak ada dependensi runtime baru, migrasi, konfigurasi Railway, writer finansial, schema/role/grant existing atau perubahan Kledo. Seluruh kode PPN/komponen kartu #70 di luar tiga hunk wiring diperiksa byte-identik; manifest pendamping menyimpan daftar/hashnya.

## Bukti dan batas sumber

- 11 file unit terarah: **113 tes unik PASS**, mencakup22 tes laporan dan91 regresi terpilih (CI policy17, tanggal6, JurnalUmum26, KasBank6, listpaging8, pemulihan8, shell5, sidebar6, sumbernomor9). Dua file laporan dari uji yang sama dipakai ulang dalam manifest seleksi; tidak mengulang semua unit.
- Adapter18 diuji ulang setelah delta pemulihan jumlah total ketika viewport berubah; PASS. Empat tes inti tidak diulang karena inti tetap identik.
- 17 kelompok HTTP/PG/browser PASS pada aplikasi terintegrasi berbasis #70: 111 akun, semua ukuran dan batas halaman, total penuh, preference isolation, penolakan akses, CSV113 baris, readonly snapshot, retry, Back/Forward, mobile lazy loading dan no-JS, dark390/1440. Ini mencakup16 kelompok lama pada basis yang berubah dan satu kelompok tema.
- Delta JavaScript terakhir mengoordinasikan pemulihan label rentang/total dengan perubahan lebar layar. Hanya5 kelompok browser terdampak diulang; PASS, termasuk dark390/1440 dan pemeriksaan total111 pada footer. Tidak mengulang16 kelompok backend.
- Startup/shutdown aktual main.py 2 siklus PASS dengan tiga scheduler naturally disabled dan guard koneksi ke socket fixture tepat. Tidak mem-patch router, sidebar atau ListPreferences pada uji integrasi ini.
- PostgreSQL18.7 lokal baru, Unix socket privat, tidak ada TCP database; census tetap10 jurnal/22 baris/10audit. Semua data sintetis. Error startup percobaan pertama karena path socket macOS terlalu panjang; ditutup dengan direktori socket privat pendek. Log gagal tidak dibuang.
- Satu regresi sidebar awal gagal karena daftar menu belum mencakup fitur baru. Ekspektasi diperbarui, guard modul nonaktif tetap;6tes sidebar final PASS. Riwayat gagal dipertahankan.
- **CI penuh NOT RUN.** Tidak ada pemeriksaan GitHub exact, push, PR atau deployment dari task ini; pemilik paket gabungan menjalankan gerbang pada commit gabungan, bukan mengklaim bukti lokal sebagai CI gabungan.

Semua startup/PG di atas menggunakan subset schema kanonis minimum untuk rekening/jurnal/identity. Bukan bukti seluruh gate0059 atau worker aktif pada hosted. Tidak ada transaksi PPN59 yang dijalankan ulang oleh Tim Laporan. Safari/WebKit, seluruh kombinasi respons terlambat/perubahan data lintas halaman, dan latensi online belum diverifikasi. Tidak menjanjikan snapshot lintas permintaan halaman. Bahasa UI saat ini Indonesia mengikuti shell #70. CSV mencakup seluruh akun filter, bukan halaman aktif. Benchmark lama8,74→4,21ms hanyalah komputasi aplikasi tiruan dan tidak dipakai sebagai bukti latensi online.

## Menggabungkan tanpa menimpa Cetak/PPN

1. Tim Transaksi memastikan HEAD paket gabungan berbasis #70 atau penerus sah, lalu review perubahan bersama miliknya. Import commit lokal melalui fetch path/artefak patch; jangan cherry-pick kandidat lama `f984cfb3...`.
2. Pada konflik main.py/web.py/list_paging.py, rekonsiliasi hanya hunk Neraca Saldo di atas. Pertahankan seluruh route/print/PPN/header dan kartu mobile paket gabungan. Jangan mengganti file bersama memakai snapshot #69/#70 dari task ini.
3. Modul baru tidak membuat migrasi. Jika paket lain mengubah kontrak rekening/jurnal/identity, tinjau query dan guard sebelum menerima; jangan menambah grant sebagai jalan pintas.
4. Jalankan unit terarah yang dipilih untuk exact commit gabungan serta fixture integrasi yang terdampak. FullCI hanya atas instruksi eksplisit Ahmad. Unit lokal dapat direproduksi memakai Python3.11.5, requirements runtime existing, httpx0.28.1, PyYAML6.0.3; browser memakai Playwright1.65.3 dan Chromium yang cocok.
5. Pemilik gabungan menutup gate resmi, rollback dan deployment tunggal. Tim Laporan menunggu exactSHA/deployment SUCCESS sebelum smoke Beta baca-saja setelah login.

## Reproduksi lokal

Di checkout disposable dari commit handoff, buat venv baru dan folder evidence/ns71. Gunakan PostgreSQL18.7 pada `/Applications/Postgres.app/Contents/Versions/18/bin`; helper menciptakan cluster pada `/private/tmp/ns-pg-*` dengan izin privat dan listen_addresses kosong. Jangan mengganti target ke hosted.

```sh
uv venv --python python3 venv
uv pip install --python venv/bin/python -r rebuild/requirements.txt httpx==0.28.1 PyYAML==6.0.3 playwright==1.65.3
mkdir -p evidence/ns71
PYTHONPATH=rebuild:rebuild/tests venv/bin/python -B -m unittest discover -s rebuild/tests -p 'test_neraca_saldo*.py' -v
PYTHONPATH=rebuild:rebuild/tests venv/bin/python -B rebuild/tests/neraca_saldo_startup.py
PYTHONPATH=rebuild:rebuild/tests venv/bin/python -B rebuild/tests/neraca_saldo_pg_http.py --browser
```

`--browser-only` untuk delta UI tanpa16kelompok backend. Runner browser membuka loopback127.0.0.1:58769 dengan lifespan off; periksa port dulu, jangan hentikan proses lain. Runner startup tidak membuka port aplikasi dan menjalankan lifespan asli. Kedua runner memakai fixture baru, tidak memakai session/role produksi. `neraca_saldo_fixture.py` hanya helper, bukan entry point tes laporan.

## Rollback Neraca Saldo

Tidak ada rollback SQL karena task ini tidak mengubah schema/data/ACL. Sebelum deployment gabungan, rollback NS berarti keluarkan dua modul, dua baris pendaftaran router, satu entri sidebar dan pengecualian dua path listpreferences; sesuaikan selector/unit/menu/docs terkait. **Jangan reset seluruh paket ke #70**, karena Cetak Biaya dan PPN Tagihan Pembelian milik paket gabungan harus dipertahankan. Setelah live, keputusan rollback deployment milik Tim Transaksi mengikuti receipt paket gabungan. Jangan menjalankan revert/migrasi/config otomatis dari task laporan.

## Smoke setelah paket gabungan live

Koordinasikan satu sesi/penanggung jawab agar tidak bertabrakan dengan smoke Cetak/PPN. Baca-saja setelah login Beta: sidebar Laporan→Neraca Saldo; ubah periode/nol; pilih10/20/50/100 dan halaman berikut/Back/refresh; periksa total seluruh filter tetap dan CSV seluruh akun tidak terpotong; tampilan HP/desktop. Catat exactSHA, deploymentSUCCESS, role/perusahaan dan batas data yang benar-benar tersedia. Jangan membuat transaksi, seed, mengubah izin/master, atau memalsukan110akun bila Beta tidak memilikinya. Jika auth/data yang diperlukan tidak tersedia, laporkan keterbatasan; tidak mengklaim alur terverifikasi. Hentikan watch setelah smoke laporan paket gabungan terverifikasi.
