# Handoff Kas & Bank — pencocokan manual

Buka `preview-manual-bank.html` pada browser untuk contoh sintetis mandiri. Tidak perlu server atau akses Mac untuk melihat preview, patch dan laporan JSON.

Paketpatch ditujukan ke repository `hadimulyautama/lajur`, base exact `7635d1d2f5673ec767269c6361afdff87936382d` (#70). Gunakan checkout/worktree review terpisah. Jangan apply ke checkout tim aktif, push, deploy atau mengambil nomor migrasi bersama.

```sh
git worktree add -b review/kas-bank-manual ../lajur-kas-bank-review 7635d1d2f5673ec767269c6361afdff87936382d
cd ../lajur-kas-bank-review
git am /path/to/extracted-handoff/patches/*.patch
```

Ganti path paket sesuai lokasi ekstraksi. Formatpatch memakai pathrepositoryrelatif. Manifest paket memuat SHApatch, base/head dan bukti replay ke temporaryindex yang tree-nya sama dengan kandidat.

## Bukti utama

- `CHECKPOINT-INTEGRATION-RECOVERY.md` dan `candidate-validation.json`: hasil dan batas aktual.
- `readiness-delta-result.json`, `candidate-contract.json`: exactdelta dan kontrak lokal.
- `restore-result.json`: physicalusable; logicaldata sama tetapi satuOIDmismatch/failclosed. Rawdump/coldarchive/auth **tidak disertakan**.
- `candidate-integration-result.json`, `identity-gate-result.json`, `candidate-delta-result.json`:45pemeriksaan terarah6+35+4; unit41 terpisah. BukanfullCI.
- `candidate-browser-result.json`: existing1journal→2bank, fee tetapunmatched/0autopost,142table4sequnchanged.
- `portable-reproduction-result.json`: source-only47baseline dan kontrak kandidat identik.

## Runtime ulang pada fixture terisolasi

Runtime membutuhkan **PG18.7 Debian18.7-1.pgdg13+5**, locale `en_US.utf8`, Python3.12 dan psycopg3.3.6, serta dependencyFastAPI/Uvicorn/multipart sesuai `rebuild/requirements.txt` dan httpx0.28.1 untukQA. Image lokal yang dipakai tidak mempunyai registrydigest publik; image/backup privat tidak dibundel. Operator menyiapkan image QA yang diotorisasi dan memverifikasi versinya, tanpa memakai dataBeta. Artefak tetap dapat direview tanpa image tersebut.

Jalankan sebagai root hanya di container sendiri, networknone/tanpaport, resourcebounded, repositorydipasang **read-only di `/candidate`**. Gunakan container/direktori baru; harness menolak target yang sudah ada. Jangan reset lab untuk mengulang operasi takpasti. Script menolak environmentRAILWAY. Transport database adalah socket lokal; mount `/candidate` merupakan kontrak reproducible, bukan path Mac.

```sh
/usr/local/bin/python -B /candidate/rebuild/qa/kas-bank-des7/portable_reproduction.py
/usr/local/bin/python -B /candidate/rebuild/qa/kas-bank-des7/portable_demo_seed.py
/usr/local/bin/python -B /candidate/rebuild/qa/kas-bank-des7/prepare_candidate_case.py
```

Langkah1 membuat klasterbaru port5434,bootstrap59,rename databasefixture,delta dan kontrakexact; langkah2 seedGLsintetis kanonis secara eksplisit pada ledgerkosong; langkah3 memakai jurnal tersebut yang sudah ada lalu hanya membuat statementevidence. Konfirmasi matching dilakukan manual pada UI. Reproduksi port5435 di bukti adalah transportoverrideQA untuk menjaga lab sebelumnya.

`candidate_app.factory(writes=False)` adalah rollbackreaderdefault. `writes=True` hanya membuka4routepencocokan dalam prosesfixturetersendiri; semua businessPOSTlain tertutup. `candidate_browser_rpc.py`/proxy merupakan adapter QA, perlu koneksi kecontainerfixture dan sesi sintetis `init`. Jangan expose proxy selain loopback. Penyiapan wheelQA dapat dilakukan operator dari registry tepercaya di luar container networknone. Jangan menyambungkan BankFeed atau impor rekening koran.

## Belum diotorisasi / belum selesai

Belum ada mainregistration, nomor migrasi/sharedregistry, produksi successorhealth, atau deployment. Baselinebaru setelah paketgabunganaktif harusdirekonsiliasi bersama Jimmy. Fullreadercompatibility modul lain belumterbukti; `/jurnal/{id}`kanonis teruji, sumberdomain tertentu masihfrozengated. Impor, kasfisik danBankFeed bukan scope paketini. Source-correction policy dan Kledosettings/partial/cancel yangbelumterlihat tetaptercatat.
