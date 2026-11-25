# CI penuh tertunda — Lajur

Kebijakan Pak Wahid, 25 November 2026: suite penuh hanya dijalankan atas perintah eksplisit untuk run tersebut. Tes terarah tetap boleh berjalan. Hasil tes terarah tidak boleh disebut sebagai kelulusan suite penuh. Jika bukti penuh menjadi gerbang rilis, rilis menunggu; implementasi lokal dapat diteruskan. Catatan ini hanya untuk repo `hadimulyautama/lajur`.

## Kandidat dan gerbang saat ini

| Hal | Status terverifikasi |
|---|---|
| Beta live | `e2c476f499faad14c9c1a9d052df324d869cd703`, PR #17, deployment `4e09f6a6-bec1-4b4d-b134-7d461f8c563b` SUCCESS |
| CI penuh terakhir yang lulus untuk Beta | [45545745258](https://github.com/hadimulyautama/lajur/actions/runs/45545745258), exact `e2c476f` |
| Kandidat rilis beku | [PR #18](https://github.com/hadimulyautama/lajur/pull/18), validasi nilai/neto tiap item Faktur Jasa |
| Head PR remote terakhir diperiksa | `048662ee7687a17962f2df8e27f0a01e0a92cf05` |
| Kandidat lokal setelah koreksi tes | `a808f902b0a0004d0924564d8b40cc97865af51a`; belum dipush saat kebijakan CI dihentikan |
| Aplikasi R4 yang diuji QA | `806354db1df930467dc81ae177fc595fe60f2642`; file aplikasi identik pada `048662e` dan `a808f90` |
| Status rilis R4 | **TAHAN**. Belum ada kelulusan CI penuh untuk kandidat final; belum dideploy |
| Pemicu lama | `Jurnal Lajur`, ID `428957709`, terverifikasi **disabled_manually** sesudah izin spesifik pengguna. Histori tidak dihapus; tidak ada run yang dibatalkan |
| Workflow baru | Source pemisahan sudah direview lokal; belum dipublikasikan. Jangan menganggap tersedia di GitHub sebelum readback default branch dan metadata |

## Run penuh yang belum lulus

| SHA dan run | Hasil/batas bukti | Tindak lanjut |
|---|---|---|
| `806354db`, [45549145323](https://github.com/hadimulyautama/lajur/actions/runs/45549145323) | FAIL pada tes navigasi Biaya `pemulihan_pg.py`; assertion penanda menu dilakukan tanpa barrier navigasi baru | Koreksi tes pada `048662e`: tunggu navigasi `load`, assertion tidak dilonggarkan. QA menguji 10 transisi dengan loader tertunda |
| `048662ee`, [45550165090](https://github.com/hadimulyautama/lajur/actions/runs/45550165090) | FAIL timeout menunggu POST fixture Biaya pada `biaya_review_pg.py`. Penyebab asli belum pasti tanpa trace saat kegagalan. Tes PG R4 baru belum tercapai | `a808f90` menunggu dokumen kedua dan tombol benar-benar siap, memeriksa action/URL, mencatat request/requestfailed/response, mempertahankan 303 dan menambah satu jurnal + baris GL eksak |
| `a808f90` dan head konfigurasi berikutnya | **CI penuh BELUM DIJALANKAN** | Menunggu perintah Pak Wahid untuk SHA final setelah pemicu manual siap. Jangan rerun otomatis, memakai skip CI, atau menyebut hasil terarah sebagai full PASS |

Cakupan yang belum terbukti sebagai satu rangkaian pada SHA final: migrasi dan katalog → transaksi/pembayaran/pembalik → Faktur/PPN → browser Biaya/pemulihan → regresi PG R4 → dump/restore → launcher PostgreSQL. Bukti standalone di bawah tidak menggantikan rangkaian tersebut.

## Tes terarah dan bukti

| Cakupan | Hasil dan SHA eksekusi |
|---|---|
| Unit angka/gate R4 | 11 PASS: item nol, rounded-to-zero, neto nol, half-cent, batas per item/total, PPN efektif dan jeda |
| Preflight PostgreSQL R4 | 5 kasus invalid + 6 oracle valid; preview sama dengan writer, jurnal seimbang, replay dan isolasi; hash seluruh tabel/sequence saat pembacaan tetap |
| QA browser independen | 5/5 kelompok pada `806354db`, 390/1366, 373 blob, 20 screenshot; empat faktur sintetis dibuat satu kali |
| Tindak lanjut navigasi | 10/10 transisi pada `048662e`, 390/1366, loader tertunda, satu menu aktif; hash tetap |
| Preflight Biaya dengan trace | Pada aplikasi identik `a808f90`: kedua ukuran menunjukkan actual form aktif bukan scaffold, POST mulai → 303 (661–672ms), delta satu jurnal dan empat baris GL eksak; Batal tidak menulis |
| Review independen final | QA memeriksa 373 blob, dua berkas tes berubah dari `806354db`; aplikasi, migrasi, dependensi dan Docker identik |
| Hosted | HTTPS publik/kesehatan Beta live lulus. Transaksi setelah login hosted belum diuji; bukti tulis di atas hanya fixture sintetis |

Root bukti lokal: `/private/tmp/lajur-audit-b120576-uyzgdcto/`.

- `evidence/invoice-preview-qa/806354db1df9-u1sjeuts/results.json`
- `evidence/invoice-preview-qa/nav-followup/048662ee7687-_07e9ia7/results.json`
- `evidence/invoice-preview-qa/a808f902b0a0-source-review/review.json`
- `evidence/r4-expense-review-sync-trace-pg.log`
- `evidence/faktur-preview-pg-2.log`

## Aturan pemicu dan pembaruan

Full manual berada di `lajur-full.yml`, dengan target SHA40 dan rujukan perintah pengguna. Pilih cabang aplikasi yang head-nya sama dengan SHA tersebut; guard menolak head yang berbeda. Checkout memakai SHA immutable dan diverifikasi lagi. Input rujukan bukan izin dengan sendirinya: agen tetap membutuhkan perintah pengguna aktual untuk setiap run.

`lajur-targeted.yml` hanya memilih unit dari path yang berubah, memakai check bernama berbeda. Tidak memulai PostgreSQL, Chromium, migrasi, restore atau suite penuh sebagai fallback. Perubahan SQL, startup, otorisasi atau writer tetap menambah kebutuhan bukti integrasi/rilis, bukan mendapatkan pengecualian diam-diam karena targeted hijau.

Sebelum memperbarui status: catat SHA remote/lokal, run ID, cakupan aktual, bukti dan kendala. Sesudah full yang diotorisasi selesai, tulis kesimpulan terminal beserta SHA yang benar-benar diuji. Tutup hanya utang pengujian yang dicakup run tersebut; simpan riwayat kegagalan dan batas hosted. Jangan mengubah required checks, repo lain atau layanan produksi dari pekerjaan ini.

## Checkpoint pemisahan pemicu

Review lokal selesai: 7 unit kebijakan dan 9 probe guard/agregat lulus; 15 langkah, urutan, service dan pin suite lama terpelihara. SRE/AppSec/QA menyetujui source terbaru setelah cakupan startup, Dockerfile, konfigurasi Railway, migrator, launcher dan restore diperbaiki. Python yang belum mempunyai kelompok unit hanya diperiksa sintaksnya, tanpa import/eksekusi, serta tetap ditandai memerlukan review integrasi.

Workflow lama telah nonaktif. Publikasi file manual ke `main` belum terlaksana pada checkpoint ini: auto-review meminta izin spesifik penulisan ke branch default. File tidak ditemukan di `main` pada readback sesudah penolakan. Tidak ada full run baru, push pemicu full, required-check change atau deploy yang dilakukan. Status remote/app dan riwayat merah di atas tidak berubah oleh kelulusan tes kebijakan ini.


## Kandidat terpisah Simpan Biaya langsung

Baseline lokal dibekukan pada `186460b6` (aplikasi R4 tetap identik `a808f90`, konfigurasi CI lokal saja). PR #18 remote tetap `048662ee`; tidak ada push, full CI atau deploy. Irisan berikutnya memakai cabang lokal `fitur/simpan-biaya-langsung-nov25`; tidak mengubah cabang kandidat R4.

Preflight pemilik sebelum commit fitur: 19 unit Biaya terarah PASS (13 domain/form, 2 review stream, 4 state/otorisasi baru). PostgreSQL 18.7 sintetis PASS: campuran bruto Rp422.000 = kas Rp222.000 + utang Rp200.000; debit beban Rp411.000 + PPN Masukan Rp11.000; empat baris GL eksak, replay satu jurnal, payload/key conflict dan tenant B; pratinjau/tambah tidak menulis. Posting gagal setelah save membatalkan draf baru, nomor, audit dan perubahan revisi draf existing. `aksi=simpan` lama tetap draf saja; forged company/CSRF tidak menulis. Bukti `evidence/direct-save-targeted-pg.log` di root fixture lokal.

Review backend dan frontend independen menyatakan blocker source tertutup; QA browser independen masih menunggu SHA kandidat. Full CI dan hosted setelah login **BELUM DIUJI** pada irisan ini. Workflow manual lokal hanya ditambah entry tes fitur; tidak dipublikasikan/dispatch. Tidak ada perubahan skema atau data hosted. Rilis masih **TAHAN**.


### Pembekuan dan review kandidat Biaya

Kandidat browser: `855b7b0d1354d5d2977d61ae551e3f0ff1ca27b5`, arsip QA 381 blob. Patch source `1c4a7bc42b1fb745893db51415c274e710479d5d` hanya menangani `RecursionError` metadata UI, satu probe murni dan docstring; JS/HTML/writer tidak berubah. Lima unit baru lulus; total unit Biaya terarah20, ditambah7 unit kebijakan CI yang lulus. Ini bukan CI penuh.

Readback GitHub pada checkpoint ini: PR #18 tetap draft, head `048662ee7687a17962f2df8e27f0a01e0a92cf05`; workflow428957709 tetap `disabled_manually`. Tidak ada push atau dispatch dari pekerjaan ini. Pada tahap awal contoh tag melebihi 40 karakter; HTTP422 membuktikan penyebab input fixture, lalu fixture diperbaiki tanpa melemahkan validator. Ini checkpoint historis; hasil terminal tercatat di bawah. Jangan mengubah status rilis dari TAHAN.


## Checkpoint terminal Simpan Biaya — lokal, belum rilis

Aplikasi final: `19d4e9c2c1be1c2f9f4ec91cc6e7ae60c6b93cbc` pada cabang `fitur/simpan-biaya-langsung-nov25`. Commit berikutnya hanya menambahkan tes penolakan dan dokumentasi; identitas aplikasi tetap SHA tersebut. Tidak ada migrasi atau perubahan writer PostgreSQL. R4 tetap dibekukan pada cabang sebelumnya dan PR #18 belum dipush ulang.

| Pemeriksaan terarah | Hasil / versi / batas |
|---|---|
| Unit Biaya | 20 PASS terarah: domain/form 13, review-stream 2, direct-state/otorisasi 5. Terpisah dari 7 unit kebijakan CI. |
| Komposisi atomik pemilik | PASS: bruto Rp422.000, kas Rp222.000, utang Rp200.000; GL eksak, pratinjau/tambah tanpa tulis, replay, konflik payload/dokumen, isolasi, rollback draf/nomor/audit/revisi. `evidence/direct-save-targeted-pg.log`. |
| QA campuran via Biaya→Tambah→Simpan | PASS pada 390 `855b7b0`: satu native303, tiga item/dua rekening, lima baris GL eksak; replay/perubahan payload dan concurrent retry; AP nol sebelum 12 Juli lalu Rp200.000 sejak pengakuan, bukan sejak jatuh tempo. |
| Bug klik pertama | Reproduksi nyata 855 pada 390/1366: blur menghitung ulang isian identik dan menelan klik pertama tanpa menulis. Diperbaiki `a7ddd7c`: snapshot kanonis mengabaikan hint UI/pencarian dan tidak invalidasi ulang saat blur. |
| QA penutupan bug + draf existing | PASS `a7ddd7c`, empat kelompok 390/1366: klik koordinat pertama HP dan Enter desktop menghasilkan satu POST303, UUID tetap, revisi 1→2 dan satu GL; replay/rollback, legacy draf tanpa GL, nested JSON 2.401 karakter tidak 500, CSRF/company/signed-out/tenant, respons usang, network/non-JSON retry dan Batal/riwayat tanpa tulis. |
| QA final tampilan/preview | PASS dua kelompok `19d4e9c`, 390/1366: total422k, urutan Simpan/Draf/Batal sebelum rincian, blur/pencarian tidak hitung ulang, tanpa overflow; 40 tabel bisnis non-auth dan sequence tetap selama pemeriksaan baca-saja. 381 blob tiap arsip dan executable writer antarversi diverifikasi. |
| Klik ganda | Kandidat final: dua klik fisik→satu request tertahan di browser, nol mencapai server. Server concurrent retry terpisah pada 855 menjaga hash/jurnal. Ini tidak diklaim sebagai double-click finansial hosted. |
| Periode/master berubah — tambahan pemilik | PASS aplikasi19: preview valid→periode tertutup 409, akun kas diarsip 422, master pajak diarsip 422. Sembilan hash tabel draf/nomor/audit/jurnal tetap, kunci dan revisi formulir asal tetap; retensi semua field pada ketiga penolakan ini tidak diassert ulang satu per satu. Setelah satu posting berhasil, arsip akun+pajak lalu replay 303 tidak menambah jurnal. Status fixture dikembalikan dalam finally. `evidence/direct-save-rejection-pg.log`; QA tidak mengeksekusi tambahan ini sendiri. |
| Review independen | Backend, frontend, architecture, akuntansi, AppSec, UI visual dan UX PASS dalam lingkup source/bukti masing-masing. UI/UX memakai screenshot QA; tidak diklaim mengoperasikan browser fitur ini sendiri. Rincian opsional masih panjang, polesan nonblock berikutnya. |
| Belum diverifikasi | CI penuh final, GitHub targeted untuk kandidat yang belum dipush, transaksi hosted setelah login, posting/double-click hosted. Tidak ada deploy. |

Bukti QA kanonis: `evidence/direct-save-qa/independent-direct-save-final-report.md` dan `.json` pada root fixture lokal. Matriks ini memakai ulang bukti tepat sesuai perubahan source; bukan menyebut seluruh kasus dijalankan ulang pada SHA terakhir.

Status rilis: **TAHAN**. Full suite tidak dipicu tanpa perintah run yang eksplisit; penulisan workflow manual ke `main` masih menunggu izin spesifik pada pertanyaan yang sudah diajukan. Auto-review sebelumnya menolak penulisan default branch karena izin saat itu hanya mencakup penonaktifan workflow lama; tidak ada penulisan ulang ke target tersebut. Gerbang R4/konfigurasi belum diselesaikan dan tidak dilewati. Beta tetap `e2c476f`.


Penutupan reviewer: QA membaca source+log penolakan pemilik dan mengonfirmasi status/digest/finally, tanpa mengklaim menjalankannya sendiri. Reviewer akuntansi menutup gap draf lama, cutoff AP, periode/master berubah serta replay; tidak ada blocker akuntansi tersisa pada irisan ini. Putusan tersebut tidak mencakup koreksi dokumen posted, full CI atau hosted.


## Antrean lokal Detail → Duplikat

Cabang `fitur/duplikat-biaya-nov25` dibuat dari `f1a9d1d`, tanpa mengubah pointer kandidat Simpan Biaya. Tidak ada push, full CI, akses tulis main atau deploy. Uji pemilik terarah:6 unit baru+13 domain/form+5 direct-state PASS dan preflight PostgreSQL GET/pratinjau/Tambah tanpa tulis bisnis (`evidence/duplicate-targeted-pg.log`). QA browser untuk Duplikat masih menunggu commit kandidat. Definisi workflow manual lokal hanya ditambah tes baru; tidak dijalankan. Gerbang dan status rilis tetap TAHAN.


## Checkpoint terminal Detail → Duplikat

Aplikasi `e4627a6763e1dbd45f941c63d36ebafea33f0d1e`, baseline Simpan Biaya `f1a9d1d` tetap beku. `0efe16f` hanya menambah desain Ubah, tanpa mengubah aplikasi/migrasi. Worktree Ubah terpisah `/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-koreksi-biaya` dibuat dari checkpoint itu; bukan perubahan pada kandidat Simpan/Duplikat.

| Bukti | Status dan batas |
|---|---|
| Unit/pemilik | 6 Duplikat +13 domain/form +5 direct-state PASS; 7 unit kebijakan CI PASS terpisah. Preflight PostgreSQL GET/preview/Tambah tanpa menulis sembilan tabel bisnis PASS (`evidence/duplicate-targeted-pg.log`). |
| Core Duplikat ff62 | QA posted/draf/parsial/lunas 390/1366 PASS; nominal penuh, identitas/request/revisi baru, reset instruksi dan no-payment-carry;40 tabel bisnis dan semua sequence tetap pada fase baca.385 blob source diverifikasi. |
| Save clone dan setup lunas | Satu clone baru `8223cd21-00e1-46e8-9bef-3f537988f598`, satu native303, GL422k eksak empat baris; source dan pembayaran lama tetap. Assertion awal harness lupa mengizinkan audit_draf/sequence+1 canonical; hasil direkonsiliasi baca-saja, tanpa repost. Satu pembayaran AP200k pada clone itu saja menjadi setup sumber lunas; bukan efek membuka Duplikat. |
| Bug navigasi baseline dan ff62 | Chrome nyata CariPOST→BatalGET→Back memunculkan ERR_CACHE_MISS. Data tetap, tetapi pemulihan tampilan gagal. GETBack PASS tidak dianggap menutup bug ini. |
| Closure e462 |10 kelompok QA terarah390/1366 PASS: allowlist AJAX tanpa navigasi, target/key/source/revisi stabil, fokus, fullFormData stale guard, auth/HTML/network recovery, pending Back status/tombol pulih, Batal→Back tanpa error. Native Save/Draft tetap documentPOST dengan submitter/context benar; request ditahan di browser, server0, tidak ada transaksi tambahan. |
| Batas Back | Tanpa JS masih error nativePOST; ordinarynoncopy native tidak diubah. BackGET dapat reset isian awal. BFCache actualfalse, persistedbranch simulasi PASS; jangan menyebutnya bukti BFCache asli. |
| Review independen | Backend, frontend, AppSec dan pajak source PASS; UI visual serta UX memeriksa sendiri source/screenshot/bukti QA sesuai lingkupnya. Scrum memeriksa status/claims. Semua bukan pengujian hosted. |
| Rilis | TAHAN. Tidak push/deploy/full CI. GitHub readback: PR18 draft head048662ee; hanya workflow428957709 terdaftar, disabled_manually; run terakhir45550165090 tetap failure, tidak ada run baru. Tidak ada write ulang main atau pertanyaan izin ulang. |

Bukti akhir: `/private/tmp/lajur-audit-b120576-uyzgdcto/evidence/duplicate-qa/independent-duplicate-final-report.md` dan `.json`. Full CI, posting hosted setelah login dan gerbang rilis tetap tertunda. Seluruh data tulis fase ini hanya sintetis dan jelas dipisahkan dari fase baca. Ubah partial/lunas tidak dinyatakan aman atau tersedia.


## Ubah biaya — prototipe lokal, gerbang rilis tetap TAHAN

Worktree `lajur-koreksi-biaya`, cabang `fitur/koreksi-biaya-belum-dibayar-nov25`, baseline `1d4181fd` (aplikasi Duplikat e462). Kandidat Simpan Biaya `f1a9d1d` dan Duplikat tetap dibekukan pada worktree/cabang masing-masing. Tidak ada push, full CI, perubahan ulang workflow main atau deploy.

Implementasi0014: hanya seluruh item terutang tanpa **riwayat pembayaran apa pun**, termasuk yang dibalik. Nomor logis tetap, pengganti fisik bernomor baru, sumber immutable, pembalik baris GL asli persis dan pengganti atomik, alasan serta lineage/reservasi empat kunci. Tanggal tetap tanggal asal dalam periode terbuka; laporan sejak tanggal asal memakai nilai terkoreksi, sedangkan waktu audit tetap terpisah. Cash/mixed/partial/lunas/ever-reversed ditahan eksplisit. Flag tulis mati tetap membaca lineage dan laporan terkoreksi. Setelah event pertama, rollback ke web lama yang tidak mengenal lineage tidak aman: hentikan tulis dengan reader yang memahami lineage atau fix forward. Tidak menghapus schema/histori.

### Bukti terarah pemilik — bukan CI penuh atau hosted

Lab PG18.7 tmpfs terpisah localhost15438, container648efbb…, hasil backup/restore dari fixture sintetis15437. Sumber15437 tidak dimigrasikan atau diubah. Role OID hanya diikat ulang di lab. SQL final14626396… diterapkan dua kali idempotent melalui socket container, bukan Railway/`--apply`. Helper periode scoped own-company mengembalikan boolean/NULL; staff tetap tidak dapat SELECT periode umum.

| Cakupan | Hasil aktual |
|---|---|
| Inti SQL prototipe | 7 kelompok PASS: exact reversal, original immutable, replay, reservasi4kunci, konflik reciprocal, second edit, A111k/B111k paid30kA→A20k ditolak, reversed/cash ditolak, rollback setelah reverse/lineage, RC/RR dan concurrent edit. Tiga body writer diverifikasi byte-identical antara prototipe e79 dan final146; bukti dipakai ulang, tidak diklaim dijalankan ulang pada UI final. |
| HTTP aplikasi | PASS daftar→detail→Ubah, preview read-only, reason/lockeddate/CSRF/company, satuSave303+replay, nomor logis/versi/history, stale source payment blocked, flagofflist/health. Belum browser independen pada checkpoint ini. |
| Reader | PASS chain222k→131k→132k: sebelum tanggal asal0, sejak tanggal asal132k; sumber superseded tidak dihitung dua kali, GL kontrolselisih0, flagoff sama, tenantB terisolasi, helper own/foreign/missing dan privilegeperiode. |
| PPN dan rincian | PASS oracle reviewer: Dexpense211k+Dinput11k/KAP222k →141k/2.2k/143.2k (termasuk itemtambahan) →143.2k/0/143.2k. Snapshot lama dibalik persis; pajak diarsip menggagalkan koreksi baru atomik, completedreplay tetap sama. Pergantian penerima, beban5698 danAP2198 dengan total50k cocok subledger+GL. |
| Kondisi berubah/race | PASS periode/akun asal ditutup sesudah view tanpa business mutation; nilai fixture dipulihkan. Samekeyconcurrent satu hasil, parentkey vs canonicalposting satu pemenang tanpa deadlock, koreksi vs pembayaran satu pemenang tanpa pemindahan pembayaran. |
| Caller posting kanonis | PASS jurnalumum/replay/tenant, FakturJasaPPN1110k=neto1000k+PPN110k, penerimaan400k/replay, AR710k dan kontrol0. Regresi terarah, bukan seluruh Faktur. |
| Pemulihan | PASS dump sesudah0014 ke DB kosong `koreksi_restore_check` di container lab yang sama: seluruh tabel/sequences/rolebindings/grants/lineage/reservasi, report, replay, oldsource paymentdeny dantenant identik; sumberlab tidak berubah. Restore lintas cluster sebelum0014 juga telah dibuktikan dengan OIDrebind lab saja. |
| Unit komponen | 26 PASS terarah (Duplikat/domain/form/direct/reviewstream); tidak menggantikan integrasi0014. |
| Belum diuji | Browser QA independen final390/1366, CI penuh final, GitHub targeted kandidat belum dipush, hosted setelahlogin/posting, backup/deploy/rollback hosted. Rilis tetap TAHAN. |

Bukti lokal private: path base pada `/private/tmp/lajur-koreksi-0014-current.json`; log `core-targeted-pg.log` (prototipe), `prototype-core-body-reuse.json`, `koreksi_entry_pg-targeted.log`, `koreksi_readers_pg-targeted.log`, `koreksi_edges_pg-targeted.log`, `koreksi_posting_regression_pg-targeted.log`, `koreksi_restore_pg-targeted.log`, `restore-summary.json` dan manifest. Backup sintetis mode600. Tidak mempublikasikan kredensial.

Full suite tetap hanya atas perintah pengguna untuk run tersebut. Workflow manual ke main belum ditulis karena auto-review sebelumnya menolak cakupan izin default-branch; pertanyaan izin yang sudah ada tidak diulang. Tidak ada usaha mengakali proteksi, required checks atau kegagalan lama45550165090. Beta terakhir terverifikasi tetap e2c476f.


### Pembekuan Ubah dan penajaman batas bukti

Kandidat aplikasi/tes lokal `3d47d06406bf8336f84d7ad38ba8a07b4c553f26`, worktree bersih pada handoff QA. QA `audit_qa_ui` mendapat giliran eksklusif lab15438; root berhenti memakai PG. Satu sumber baru allAP222k disiapkan untuk paling banyak dua koreksi UI eksplisit pada sumber lalu leaf, terpisah dari seluruh kasus baca. Fixture lunas dibuat dan dibayar hanya pada dokumen sintetis baru milik setup QA; tidak mengubah pembayaran dokumen lama. Kesalahan launcher penambahan fixture (PYTHONPATH duplikat) berhenti sebelum akses PG, kemudian diperbaiki dan sukses; bukan kegagalan aplikasi.

SRE memeriksa sendiri hash dump354.233byte (sebelum0014) dan395.629byte (sesudah), hashSQL14626396…, serta kedua marker apply. Batas restore diperjelas:44tabel+binding role dibandingkan via data hash; sequence yang dibandingkan hanya **nama/last_value**, belum `is_called`; gate memverifikasi grant0014, bukan seluruh ACL klaster. Restore sesudah event terbukti ke DB kosong dalam klaster15438 yang sama; belum lintas klaster sesudah0014/hosted. `source unchanged` pada tes restore merujuk ke postgres lab15438; fixture15437 tidak diubah berdasarkan setup/manifest terpisah.

Arsitektur, pajak dan SRE menyelesaikan review mandiri source/bukti3d47 dalam cakupan masing-masing. Pajak tidak menjalankan tes sendiri; perubahan referensi/batas tanggal efektif/setengah sen khususUbah belum diassert terarah. UIvisual menunggu screenshot aktual, bukan sourcePASS visual. QA browser belum dinyatakan lulus. Offline JavaScript syntax PASS pada source3d47; 26 unit komponen PASS sebelum freeze. Tidak ada tambahan CI penuh/push/deploy.


Kendala integrasi CI0014 yang belum diselesaikan: workflow manual lokal masih berakhir pada tes modul sebelum0014; belum mempunyai langkah apply/test0014 dan restore portable untuk migrasi ini. Harness restore prototipe sengaja dibatasi pada ID container lab, bukan untuk dipanggil di runner umum. Jadi full manual yang lama, walaupun kelak hijau, tidak dengan sendirinya mencakup Ubah0014. Wiring dan review fixture portable0014 harus disiapkan sebelum suatu run full diminta untuk gerbang Ubah; tidak ada run yang dipicu dari checkpoint ini. Ini terpisah dari izin penulisan workflow manual ke main yang masih pending.


### Hasil mandiri QA aplikasi3d47 dan penutupan visual

QA independen menyelesaikan4kelompok baca normal390/1366 dan8kelompok extension (shell/ID, blockedGET, nativeerrors, CSRF/access/tenant/recovery) tanpa perubahan bisnis; fixture berlabel ever-reversed saat itu ternyata mixed dengan pembayaran dibalik. Bukti tersebut menguji alasan mixed, bukan khusus seluruhnyaAP-reversed; kesalahan klasifikasi setup pemilik dipisahkan dari bug aplikasi.

Tepat dua koreksi native melalui UI pada sumber contoh baru:390→versi2 `d5c3f1ad-405b-4bf0-be4f-591eca051814`131k,1366→versi3 `2c43b023-b9b7-4adb-843b-bb0db8e4ac10`132k. Per event:2GL pembalik/pengganti,1physicaldoc,1lineage+4 reservasi,auditsequence+2. Sumber asli dan tabel pembayaran tetap. Replay303/conflict409 tidak menulis; tab lama actualpreview409+latestlink dan AJAX409preserved/disabled/notinitialized PASS. Nomor logis/currentleaf/history dan cutoffAP132k/GLkontrol0 PASS. Artefak financial-results.json di `/private/tmp/lajur-koreksi-independent-qa-xbsvgc0e/3d47d06406bf-lhak_r3x`; kelompok baca dc5iejky danrel3l6z7 pada root yang sama. QA menulis laporan terminalnya sendiri.

UIvisual memeriksa sendiri pixel normal/same-total/blocked/error/konflik/detail390/1366; tidak menjalankan browser/PG. P2terkonfirmasi: Salin/Hapus memakai warna utama. P3: auditwaktuISO bermikrodetik sulit dibaca. Penutupan berikut hanya CSSsekunder pada `_ui` dan format `<time>`WIB pada `_version_markup`, mempertahankan timestamp asli dalam datetimeatribut. AST membuktikan hanya dua fungsi presentasi berubah; financialwriter/schema/JS/form/route/reader identik3d47. Tidak perlu mengulang posting untuk penutupan visual ini; finalread-onlyQA/pixel masih ditunggu.

Setelah giliran financialQA selesai/PGFREE, pemilik memperbaiki klasifikasi fixture dan menyiapkan1dokumenAPbaru dengan pembayaran3k yang dibalik, seluruhnya sintetis, untuk menutup celah screenshot ever-reversedALLAP. Setup ini fase terpisah sesudah dua koreksiUI, bukan efek preview. Tidak mengubah pembayaran dokumen lama. FinalQA hanya membaca source baru itu; tidak ada nativeSave tambahan yang diizinkan untuk penutupan visual.


## Terminal kandidat Ubah — aplikasi4df3165, belum rilis

Kandidat aplikasi adalah `4df3165e318dfbb80286ccb1ca4d173426fd2a74`, cabang `fitur/koreksi-biaya-belum-dibayar-nov25`. Commit setelahnya hanya boleh memperbarui catatan checkpoint ini. Simpan Biaya `f1a9d1d` dan Duplikat pada checkpoint `1d4181f` tetap tersimpan terpisah; tidak ada push, deploy, full CI, atau percobaan ulang penulisan workflow ke main.

**Verdict pemilik setelah laporan mandiri:** implementasi lokal lulus tes terarah dalam irisan seluruh item terutang tanpa riwayat pembayaran. Ini belum merupakan rilis Beta atau kesetaraan seluruh kasus Ubah Kledo.

| Alur / halaman | Dibanding rencana irisan | Hasil dan lingkungan | Bukti utama |
|---|---|---|---|
| Daftar → detail → Ubah | Sesuai; nomor logis tetap, versi fisik tercatat | PASS fixture,390/1366,3d47 | QA normal entry dan dua koreksi native |
| Satu Simpan perubahan | Sesuai; tanpa draf/halaman tinjau wajib | PASS;222k→131k→132k, dua GL per koreksi dan empat reservasi | QA financial receipts; source dan pembayaran asli tetap |
| Perbandingan sebelum simpan | Sesuai; nominal, akun dan penerima, termasuk total yang sama | PASS baca-saja,390/1366 | QA normal/same-total dan pemeriksaan piksel ahli UI |
| Batal, Add/Search/Back, konflik versi | Sesuai; tidak ada simpan implisit, input tetap saat konflik | PASS; actual preview409 dan AJAX409 pada tab lama | QA snapshot bisnis, kontrol nonaktif, tautan versi terbaru |
| Nomor/tanggal, alasan dan hak | Sesuai; tanggal asal terkunci, alasan wajib, CSRF/tenant | PASS fixture; error spesifik dan input dipertahankan | QA extension dan tes HTTP pemilik |
| Riwayat dan waktu audit | Sesuai; lineage/jurnal dapat dibuka, timestamp asli dipertahankan | PASS4df; waktu WIB terbaca pada HP/desktop | QA atribut time dan piksel ahli UI |
| Pembayaran pernah dibalik, seluruhnya terutang | Sengaja ditolak pada irisan ini | PASS penolakan khusus pada fixture ALL-AP baru,390 | QA final; dibedakan dari label mixed yang ambigu pada fase awal |
| Tunai/campuran/sebagian/lunas | Belum didukung untuk Ubah; ditahan dengan alasan | PASS penolakan dalam fixture; bukan klaim edit status tersebut tersedia | QA blocked GET, SQL guard dan oracle akuntansi |
| PPN, perubahan akun/penerima, tambah item | Sesuai kontrak pengganti; GL asal dibalik persis | PASS tes pemilik; oracle independen akuntansi/pajak | Log edges; bukan eksekusi PPN ulang oleh QA |
| Laporan dan pemulihan | Sesuai batas tes yang dicatat | PASS fixture; kontrol AP/GL0, restore sesudah event masih satu klaster | QA reader; log restore pemilik dan review SRE dengan batas sequence/ACL |
| Beta setelah login, full CI dan rilis | Belum diperiksa/dilaksanakan | BELUM DIUJI / TAHAN | Tidak disamakan dengan fixture lokal |

QA independen melaporkan **18 kelompok PASS**:15 pada3d47 dan3 penutupan baca-saja4df. Setiap ekspor exact commit diverifikasi398blob. Sumber keuangan, skema, parser/form, JavaScript, route utama, domain dan reader sama; dua fungsi presentasi yang berubah diperiksa ulang. Ahli UI visual membuka lima screenshot final sendiri dan menutup P2 warna tombol serta P3 keterbacaan waktu audit. Tidak ada blocker tersisa dari cakupan temuan visual/QA tersebut.

Laporan kanonis milik QA: `/private/tmp/lajur-koreksi-independent-qa-xbsvgc0e/independent-koreksi-final-report.md` dan `.json`. Metadata alias root/leaf, receipt, sumber ekspor, hasil dan path screenshot ada di manifest tersebut. Reviewer UI tidak diklaim menguji ledger; QA tidak diklaim menjalankan ulang oracle PPN/race/restore milik pemilik.

Sesudah QA mengembalikan giliran PGFREE, pemilik menjalankan satu regresi caller tambahan pada aplikasi4df/SQL0014: `biaya_langsung_pg.py`, **3 kelompok PASS**. Simpan campuran bruto422k/kas222k/AP200k, GL eksak, preview read-only, replay/conflict/tenant, rollback posting serta legacy Simpan draf dan CSRF/company lulus. Seluruh dokumen yang ditulis adalah fixture baru. Bukti `biaya_langsung_pg-targeted.log` pada lab15438; ini terpisah dari18 kelompok QA dan bukan koreksi Ubah atau hosted.

**Gerbang yang masih terbuka:** urutan rilis kandidat sebelumnya; izin spesifik pemasangan workflow manual ke main yang sudah ditanyakan; wiring fixture/apply/test/restore0014 yang portable ke workflow manual; CI penuh exact bila diperintahkan pengguna dan diwajibkan gerbang; backup/restore hosted serta verifikasi SHA/deployment/HTTPS/alur contoh setelah rilis resmi. Tidak ada gerbang yang dilewati. Workflow lama yang tidak memasang0014 tidak dapat dijadikan bukti full coverage Ubah.

Batas penting tetap berlaku: sequence dibandingkan nama/last_value, bukan is_called; grant restore yang diuji adalah scope0014, bukan seluruh ACL klaster; restore sesudah0014 baru satu klaster lab, belum lintas klaster/hosted. Setelah event pertama, rollback aplikasi lama yang tidak mengenali lineage tidak aman. Gunakan penghentian tulis dengan reader sadar-lineage atau perbaikan maju.


## Kandidat lanjutan riwayat — baseline4df, lokal saja

Worktree `/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-riwayat-biaya`, cabang `fitur/riwayat-biaya-lanjutan-nov25`, dibuat dari `feeff265` (aplikasi4df identik). Kandidat sebelumnya tidak ditimpa. Target dan status hanya diperiksa lokal; tidak ada full CI, push, deploy, permintaan izin baru, atau percobaan ulang write main.

Celah terkonfirmasi: banner Duplikat dari versi terkoreksi menyebut nomor fisik sebagai nomor utama dan revisi draf sebagai versi dokumen. Patch memakai metadata sumber tepercaya di kedua jalur GET/render ulang. Posted memakai nomor akar + versi dokumen; draf memakai revisi tersimpan. Versi historis beraksi Duplikat versi ini, menjelaskan sumber sudah diganti serta memberi tautan terbaru, tanpa mengalihkan isian diam-diam. Duplikat disebut transaksi baru, bukan cara mengoreksi dokumen berbayar yang belum didukung.

Preflight pemilik:28 unit komponen PASS; `riwayat_duplikat_pg.py` dua kelompok HTTP/PG baca-saja PASS pada lab18.7/15438/SQL0014. Sumber historisv2/currentv3/draf, identitas baru, nomor/referensi kosong, nominal raw penuh, metadata tetap setelah Cari/Tambah/Periksa/422 dan Batal diperiksa. Hash semua tabel bisnis dan sequence last_value tetap. Fixture berpajak awal mendapat422 dengan pesan wajib referensi bukti; input uji diberi referensi baru setelah assert form awal kosong, tanpa mengubah validator. Bukti private `riwayat_duplikat_pg-targeted.log` pada lab yang ditunjuk `/private/tmp/lajur-koreksi-0014-current.json`. UX membaca patch dan menutup acceptance source; QA browser exact masih menunggu SHA.

Urutan aman berikut disepakati review akuntansi, arsitektur dan DBA: mixed tanpa riwayat pembayaran AP terlebih dahulu, dengan penerima/mode/rekening dan bruto posted tiap item kas tetap. Pengurangan A111k dengan pembayaran30k menjadi20k tetap ditolak. Partial memerlukan anchor eksplisit lintas versi, receipt/replay kompatibel, seluruh jalur bayar/pembalik/detail/laporan, floor maksimum pembayaran historis per item dan serialisasi root. Tidak dianggap tersedia hanya karena desainnya dicatat.


### Terminal sambungan Duplikat c36019f — lokal, belum rilis

QA independen melaporkan10 kelompok baca-saja PASS pada390/1366, exact `c36019f205e8297309fccf455ffab4350a81a89c`,399 blob. Riwayatv2 tetap sumber yang disalin, currentv3 dan revisi draf dibedakan, identitas/raw amount/reset baru tetap, Cari/Tambah/Salin/Hapus/Periksa/422 dan Batal/Back mempertahankan konteks serta isian. Hash42tabel bisnis dan sequence last_value tetap; tidak ada Simpan/posting/pembayaran/setup oleh QA. Laporan kanonis `/private/tmp/lajur-riwayat-independent-qa-0bva5wt1/independent-riwayat-duplikat-final-report.md` dan `.json`. Bukti18 kelompok4df direferensikan terpisah, tidak dihitung sebagai run baru.

Ahli UI visual membuka9 screenshot sendiri dan menyatakan PASS terlingkup, tanpa overlap/angka terpotong pada kasus yang dilihat. Isi disclosure identitas fisik tertutup bukan bukti piksel; integritas ID mengikuti QA/source. Revisi sumber bersamaan, probe Save tertahan yang opsional, CI penuh dan hosted tetap di luar fase ini. Tidak ada push/deploy atau pengulangan izin workflow.

## Prototipe0015 campuran tanpa pembayaran AP — preflight pemilik

Migrasi baru0015 memperluas sumber campuran tanpa mengubah checksum0014 (`14626396…`). SQL0015 `83e39e9c…` diterapkan dua kali idempotent pada container lab648efbb…/PG18.7/loopback15438 sesudah backup; tidak ada operasi15437/hosted. Pointer lab sekarang jujur menyebut `0015-installed-lab-only`; runner lama yang khusus0014 sengaja tidak dipakai untuk klaim schema14 baru.

Source/target wajib mempunyai item AP; seluruh riwayat pembayaran AP tetap menolak Ubah, termasuk yang dibalik. Item kas lama mempertahankan posisi, penerima, rekening dan bruto posted, serta debit DAN kredit setiap akun kas/bank. Item asal pada form campuran tidak dihapus/disalin; item AP baru ditambah di akhir. Guard authoritative sesudah posting target tetapi sebelum lineage/reservasi membatalkan seluruh rangkaian bila melanggar. Tidak ada anchor, backfill pembayaran, atau perubahan writer bayar/pembalik pada0015.

| Pemeriksaan pemilik | Bukti / hasil |
|---|---|
| Unit komponen |32 PASS terarah; default Simpan/Duplikat tetap dan4 batas cash-form baru diperiksa. |
| SQL0015 |7 kelompok PASS: cash111/AP111→cash111/AP20+10; exact reversal, source immutable, replay/tenant/control; perubahan seluruh dimensi cash/posisi/tambahcash/AP→cash/hapusasal/noAP ditolak atomik; gabungan dua rekening sama tidak menutupi perubahan per item; PPN Masukan→beban tetapgross111/AP50; debit/kredit akun bank sama diagregasi tepat; allAP-bankPPN preview selarasSQL; A111/B111 paid30A→A20 tetap ditolak juga setelah pembalik; koreksi kedua dan race bayar–edit satu pemenang. `campuran_koreksi_pg-targeted.log`. |
| HTTP normal |3 kelompok PASS: Simpan langsung→daftar/detail→Ubah campuran, kontrol kas terkunci/perbandingan biaya–AP–pembayaran bruto, error dan retensi, Tambah AP tidak mengubah mode kas; satuSave303/replay/detail/root/flagoff; helper hilang terdeteksi health503 lalu dipulihkan health200, bisnis tetap. `campuran_entry_pg-targeted.log`. |
| Regresi irisan lama | AllAP Ubah3 kelompok, Duplikat HTTP2 kelompok, Simpan langsung3 kelompok PASS pada0015. Masing-masing log `koreksi_entry_pg-targeted.log`, `riwayat_duplikat_pg-targeted.log`, `biaya_langsung_pg-targeted.log`. Test Duplikat mengisi rekening baru sesuai mode setelah reset, tidak menganggap seluruh sumber AP. |
| Restore |PASS ke DB kosong `campuran_restore_check` dalam klaster yang sama:44tabel, role binding, sequence nama/last_value, gate grant14/15, replay14+mixed15, old-source payment denial, isolasi/APcontrol dan sumber lab15438 tetap. `campuran_restore_pg-targeted.log`, `0015-restore-summary.json`. Percobaan pertama berhenti di CREATE DB lama karena literal nama test salah, tanpa membuat DB/data; log awal dipertahankan dan target diperbaiki. |
| Rollback reader | Source aplikasi4df asli dijalankan terhadap schema15 dengan flag Ubah mati: health200, detail campuran/lineage dan AP/GLcontrol0, Ubah404, data bisnis tetap. `campuran-old4df-reader-targeted.log`. Ini bukan bukti reader sebelum0014 aman dan tidak berlaku otomatis bagi anchor0016. |
| Review mandiri |BE/DB/akuntansi/AppSec source tidak menemukan blocker tersisa; UX/FE menemukan label sebelumJS, petunjuk terlambat dan wrapping lalu menutup perbaikan pada source. SRE memverifikasi hash backup/SQL/log dengan batas di bawah; mereka tidak diklaim mengeksekusi tes pemilik. |
| Belum diuji |CI penuh, fixture portable14/15 di workflow, hosted setelah login, backup/restore/deploy hosted. QA browser exact da4 sudah selesai pada penutupan di bawah. Rilis TAHAN. |

Bukti private berada pada base yang ditunjuk `/private/tmp/lajur-koreksi-0014-current.json`. Backup sebelum15 hash `d6c1212c…`403.276byte; sesudah15 `7745afee…`419.990byte. SRE memeriksa kecocokan. Batas tetap: sequence `is_called` dan seluruh ACL klaster belum dibandingkan; restore setelah15 belum lintas klaster/hosted. App4df adalah minimum pembaca lineage yang diuji dengan Ubah dimatikan; reader pre0014 tetap tidak aman.

QA campuran disiapkan dengan sumber biasa yang belum dikoreksi dan satu sumber tambahan bernama160/kode rekening40 karakter; hanya sumber biasa boleh menerima dua koreksi UI eksplisit. Setup ini terpisah dari fase baca. Kas tetap111k, AP rencana30k lalu31k; nama/kode panjang hanya baca. Tidak mengubah pembayaran lama. Partial0016 masih desain: pemetaan anchor, ctx/replay, wrapper ordinary posting, permission/view fail-closed untuk pembaca lama, dan seluruh jalur bayar/pembalik/laporan harus selesai sebelum kemampuan partial disebut tersedia. Contoh A20<paid30 tetap ditolak sekarang.


## Terminal 0015 — aplikasi da4efac, lokal dan belum rilis

**Exact aplikasi/SQL yang diuji:** `da4efac0ae74edb4710787992cbf5419558e8dae`, branch `fitur/riwayat-biaya-lanjutan-nov25`, worktree `lajur-riwayat-biaya`,407 blob ekspor diverifikasi QA. Commit catatan sesudah SHA ini tidak mengubah aplikasi/SQL. Kandidat Simpan Biaya f1a9d1d, Duplikat1d4181f dan Ubah4df/feeff tetap dipertahankan pada cabangnya. Status lokal dua worktree lama: Ubah bersih; worktree awal hanya mempunyai untracked `rebuild/PERSEDIAAN-HPP.md` milik pekerjaan sebelumnya, tidak disentuh.

**Verdict pemilik:** Simpan langsung → riwayat/detail → Duplikat dan Ubah unpaid/mixed lokal sudah terhubung serta lulus tes terarah dalam batas yang tertulis. Ubah pembayaran sebagian/lunas/pernah dibalik belum tersedia. Ini bukan rilis Beta dan bukan kelulusan CI penuh.

| Alur/halaman | Sesuai rencana irisan? | Hasil exact/lingkungan | Bukti dan reproduksi aman |
|---|---|---|---|
| Biaya → detail campuran → Ubah | Ya, tanpa langkah draf wajib | PASS QA da4,390/1366,PG18.7 sintetis15438 | Buka sumber baru campuran kas111k/AP111k; kas penerima/rekening/mode tetap; AP bisa diubah dan ditambah. |
| Ringkasan sebelum Simpan | Ya; biaya, utang dan kas dibedakan | PASS7 kelompok baca QA +pixelUI | Kas111k, AP30k, biaya141k; label benar tanpaJS, fieldfixed dan rincian opsional terbaca. |
| Simpan HP390 | Ya, satu nativePOST303 | PASS QA ke versi2: biaya141k/AP30k/kas111k | Pembalik source GL eksak, target baru dan4 reservasi; sumber/pembayaran lama immutable. |
| Edit berikutnya desktop1366 | Ya, dari leaf baru | PASS QA native303 ke versi3: biaya142k/AP31k/kas111k | Kas/GL kas sama; nomor akar dan histori versi terhubung. |
| Retry, tab lama, Batal dan state usang | Ya dalam kasus yang dieksekusi | PASS QA | Replay303 tanpa jurnal baru, payloadbeda409, tablama preview/AJAX409 mempertahankan isian dan menonaktifkanSave; baca/Batal tidak menulis. |
| Pembaca, cutoff dan flag Ubah mati | Ya, committed history tetap terbaca | PASS QA kelompokke3 finansial/pembaca | Sejak tanggal asal AP31k, GLcontrol0, netkas111k; leaf/current/history benar ketika penulisan mati. |
| Nilai kas berbeda/teks panjang | Ya; penolakan jelas dan layar utuh | PASS QA +9 screenshot UI | Bruto110k ditolak sebelumSave; penerima160/kodebank40 wrap390/1366, noJS/JS serta rincian terbuka. |
| Dokumen partial/paid/reversed | Belum didukung, ditahan eksplisit | PASS penolakan QA/SQL pemilik; bukan PASS edit | A111k/B111k, paid30kA→A20k tetap ditolak, juga setelah pembayaran dibalik. Tidak memindahkan pembayaran. |
| Hosted dan pipeline rilis | Belum dieksekusi | BELUM DIUJI / TAHAN | Beta terakhir diverifikasi e2c476f; tidak push/deploy/fullCI atau retrywrite main. |

QA mandiri `audit_qa_ui` melaporkan **10 kelompokPASS**:7 baca-saja dan3finansial/readers. Tepat dua koreksi native dilakukan pada sumber sintetis yang telah ditentukan; tidak reseed/post ulang, mengubah pembayaran/masters lama atau menyentuh15437/hosted. PG15438 dikembalikan PGFREE. Bukti fase baca dan finansial masing-masing `/private/tmp/lajur-mixed0015-independent-qa-ng7rupb8/runtime-8n0xfuoh` dan `runtime-7652lqfg`; hasil finansial `financial-results.json`. Laporan kanonis QA: `/private/tmp/lajur-mixed0015-independent-qa-ng7rupb8/independent-campuran-final-report.md` dan `.json`; batas penggunaan ulang source ada pada `source-reuse-verification.json`. Seluruh 42 tabel bisnis dan sequence last_value tetap pada fase baca, dengan tabel auth dikecualikan karena login. Angka32 unit/7 SQL/3 HTTP/restore di bagian preflight adalah tes pemilik, tidak dihitung sebagai eksekusi QA baru. Bukti18 kelompok4df dan10 kelompokc360 tetap terpisah.

Ahli UI `audit_visual_ux` membuka sendiri9 PNG (normal141k dua ukuran; longnoJS/JS empat; rincian terbuka dua; invalid110kHP satu), PASS visual terlingkup. Rincian opsional masih panjang; pemeriksaan screenshot bukan uji ledger. UX/FE/BE/akuntansi/DB/AppSec source selesai dengan cakupan masing-masing. Stack/HPP/pajak tidak ditugaskan ulang pada delta0015; review lama tidak diberi label sebagai run baru.

**CI tertunda untuk exact da4:** belum full; workflow manual/targeted lokal belum terpasang pada main dan belum wiring migrasi/apply/fixture/restore14–15 portable. Hasil penuh e2c476/0013 tidak mencakup fitur ini; hasil45550165090/048662e tetapFAIL lama, bukan kelulusan kandidat final. Tidak ada run penuh baru atau akses GitHub mutatif pada fase ini. Gerbang izin pemasangan workflow yang sudah ditanyakan tetap pending; tidak diulang dan tidak dilangkahi. Backup/restore hosted, migrasi resmi, deploymentSHA/HTTPS dan alur contoh setelahlogin juga belum.

Arah0016 sudah direview arsitektur danDB secara mandiri: anchor immutable dan ctx seluruhPMT/REV, floor historis peritem, uniform wrapper Save/Post serta guardrequest **sebelum** menunggu ketika ROOT/DOC sudah dipegang, reader/view failclosed terhadap rollbacklama. Ini kontrak di KOREKSI-BIAYA-DESAIN.md, **belum implementasi/migrasi/tes0016**. Tidak memakai bukti0015 sebagai klaim partial aman.


Penutupan pemeriksaan catatan: `scrum_audit` membaca sendiri laporan QA kanonis, source-reuse, dirty empat dokumen, roster dan gerbang; PASS terlingkup setelah status laporan yang tadinya pending diperbarui. `audit_sre` membaca log runtime old4df terhadap0015 dan menutup celah rollback reader lokal: health200, detail/lineage, kontrolAP0, Ubah404 dan data tetap dengan flag mati. Ini bukan rollback Railway, readerpre14 atau jaminan bagi0016. Pemeriksaan akhir lokal hanya diff/checksum/dokumentasi; tidak mengulang transaksi atau CI.
