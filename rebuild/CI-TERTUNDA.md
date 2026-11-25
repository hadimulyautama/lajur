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
