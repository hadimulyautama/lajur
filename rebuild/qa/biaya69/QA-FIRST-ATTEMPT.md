# QA browser pertama Biaya69 — STOP sebelum Save, P1 pratinjau500

Factory `lajur-biaya69-runtime/app69_factory.py`, clone baru `biaya69/b6d981b9d38c`, immutable appsource manifest `90092ff4dfea6e31dc25256e389bb0e2a262e9c082fc9aa9edf28bc4811ce894` (app+migrasi≤57, tanpa58). Preflight actualsyncidentity/A/B+async57, expense/correctiongate,health200/login200/signedout401 PASS; semua workers nonaktif. Autentikasi melalui login/CSRF/pilihperusahaan asli; hanya transport syntheticTLS/loopback.

Percobaan harness awal `qa69/first-a1366-920fa04fd808` berhenti pada helper `ready()` yang mengasumsikan#main-contentada di halaman perusahaan. Diperbaiki di QA saja. Percobaan `first-a1366-ec9ea0022796` berhenti karena prasyarat dua supplier yang berlebihan; baca-saja membuktikan satu supplier aktif, lalu runner memakai supplier sah yang sama untuk dua item. Keduanya hanya POST autentikasi; tidak ada entry/SaveBiaya/key/dokumen. Bukti lama dipertahankan dan bukan cacat bisnis.

Percobaan actual `qa69/first-a1366-447bf4b07f9d` menemukan **P1 sumber aktual**:

1. Login adminA asli, pilih perusahaanA, bukaBiaya→TambahBiaya.
2. Aktifkan BayarNanti, Tambahitem (POSTaksi=tambah200, belum menulis).
3. Dua item masing-masingRp111.000 tanpaPPN, supplier aktif yang sama, akunbeban5600, jatuh tempo14hari sesudah tanggal transaksi.
4. POST `/biaya/dokumen/9a79e4a0-21d2-47b9-a4da-6d2173622ba0/pratinjau` mengembalikan500. Ringkasan menampilkan “Ringkasan belum dapat dimuat. Coba hitung lagi.”; Simpan disabled. Tidak ada Savefinancial diklik.

12/12HTTP matched; no external/page/proxy errors. Browser/proxy dan47koneksi aplikasi ditutup. `report.json`, `failure.png`, `flow/steps.json` menyimpan bukti. Pemeriksaan baca-saja berikutnya `readback-after-preview500.json`: dokumen formcount0 dan digest seluruhfakta/sequence sebelum=sudah`20d0ca8eb30a08b759ca66cb78a4652a49c7fa4d9a78eb503d7a9d6812e0f29d`; tidak ada write bisnis.

Kandidat penyebab source: `_preview_period()` pada frozen `dokumen_biaya_draf_web.py:377` membaca langsung `lajur.periode` sebagai principalA, sedangkan akses tabel periode pada baseline dibatasi. Jalur invoiceSales sebelumnya pernah ditutup memakai pembacaan resmi, bukan GRANT. **Belum mengklaimSQLSTATE/traceback aktual** karena bukti browser hanyaHTTP500; root diminta memeriksa lewat operator source/catalog yang sah. QA tidak mengubahappcopy, ACL, database, atau mengulangPOST pratinjau500.

Sisa alur bayarfull→Ubahakun→naiknominal→Cancel/Duplikat **belum dieksekusi**. STOP bukan GO69, bukan deploy. Butuh fixsource/pin+handoffroot sebelum melanjutkan.

## Penutupan P1 dan hasil kasus pertama R2

Root mengonfirmasiSQLSTATE42501 untuk SELECT langsungperiode sebagaiA; `PERIOD69-CAUSE.json` menyimpan bukti. Fungsi existing `periode_jurnal_manual35(date)` scoped mengembalikanTrue. Root memperbaiki hanya pembaca periode pada dua file app (previewBiaya dan konfirmasiHapus), tanpa GRANT/SQL baru. R2 diturunkan dari frozen90092, bukan menyalin pekerjaan58: manifest `c9fbb27aee107d46ef00a3ae7662a2f7e63de7ef4923a2385ec7ccabb9041c56`; oldcopy/receipt tetap. MinimalgenuineA/helper/gate/health/login/signedout PASS.

ActualpreviewR2 kemudian PASS dan CreateBiaya303 committed **sekali**: root`53abc1aa-5934-4ef9-8fc5-4c2391ed8954`, key`9d23505b-7023-454e-9e8d-f3ce6f5451b4`, receipt `qa69/first-r2-a1366-e89cece5b2a1`. Perhentian berikutnya adalah adapterQA untuk Decimal/string, selector scaffold tersembunyi dan variasi formatRp0, bukan cacat finansial. Nilai/currentroot diperiksa baca-saja; resume memakai GETdokumen committed, tidak Create ulang atau menukar data agar tes lolos.

Finalindependen: `qa69/resume-create-r2-a1366-65dcfba8a992/report.json`, `QA-RESULT.json`/`.md` — **PASS satu kasusA1366light**,29/29HTTP matched, empatSave303 berbeda untuk dua pembayaran dan dua koreksi. Lima oracle: AP222.000→111.000→0; koreksi akunA5600→5500 dengan gross111.000 tetap/utang0; naikA121.000→utangA10.000/B0. Paymentfacts/anchorsasal/jurnalhistoris tetap, ledger tepat. Listfilter q/status membuka detail yang benar; CancelUbah dan Duplikat→Batal no-write, root/revisi/nomorsalinan baru. Semua193koneksi aplikasi/browser/proxy ditutup.

Ledgerbaseline bersumber typed captureclone pra57+INSTALL57 nooldfactchanges, bukan saldoakhir dikurangi oracle. Hash jurnal readback committed dipertahankan. Pending69menyeluruh: cash/mixed/tax, paidfloornegative, Hapus, pagination, dark/mobile, timeout/race/cutoff, delta58 dan recovery/rehearsalfinal. P1preview500 tertutup pada alur aktual; belum GOseluruhrilis69.
