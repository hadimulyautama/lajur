# QA independen DP Pembelian 86

Hasil: **PASS pada cakupan browser yang diuji**, bukan pernyataan bahwa rilis sudah aktif.

Runtime: checkout `d3caaba2c605e9751901d99743b9a68d75a6d738`, database sintetis `lajur_dp70_runtime_final`, registry `fd5d77f539d91c4332cac55b8afa99039f46ef57333808d2b4040e29587700e0`, START5. Identitas binary, source fingerprint, receipt dan hash lengkap ada pada `QA86-BROWSER-INDEPENDENT.json`.

QA memakai login dan pemilihan perusahaan biasa, browser Chromium 390/1366, origin HTTPS sintetis tertutup yang meneruskan HTTP hanya melalui Docker ke loopback BFF → Rust → PostgreSQL. Container tanpa jaringan/port publik. Database tetap TLS verify-full. Tidak ada trafik eksternal pada enam kasus lulus; tidak ada page error. Semua browser, context dan proxy milik QA ditutup. Tidak mengakses Beta, Kledo, akun usaha atau data nyata; tidak menjalankan CI penuh/deploy.

## Bukti yang lulus

| Kasus | Bukti | Hasil |
|---|---|---|
| Desktop: daftar/detail DP, rekening/akun, sumber DP terpilih dengan saldo resmi | `probe-1366-a-5/receipt.json` | PASS |
| Ponsel: kartu dimuat, pengelompokan bulan, filter kosong, pratinjau siap Simpan, Batal menerima dialog tanpa mutasi | `probe-390-a-1/receipt.json` | PASS |
| Alokasi: pilih tagihan dengan keyboard, Simpan Rp10 juta, Ubah Rp8 juta, Hapus | `allocation-crud-390-2/receipt.json` | PASS |
| Klik ganda Simpan alokasi hanya menghasilkan satu POST/ACK | receipt alokasi yang sama | PASS |
| POST diputus sebelum dispatch → 404 → reload pending → pembatalan intent resmi → isian dipulihkan dengan identitas baru | `unknown-recovery-1366-1/receipt.json` | PASS |
| Batal pada isian yang dipulihkan menampilkan guard; menolak dialog mempertahankan isian | receipt pemulihan yang sama | PASS |
| ACK diputus setelah commit → pemeriksaan membuka detail dokumen server yang benar tanpa posting kedua; lanjut Ubah/Hapus | receipt pemulihan yang sama | PASS |
| Saldo DP/utang kembali ke baseline setelah kedua siklus CRUD; semua jurnal seimbang; hash seluruh jurnal sebelum tes tetap utuh | snapshot ledger di kedua receipt CRUD | PASS |
| Tenant B tidak dapat membaca pesanan/DP tenant A; UI menampilkan penolakan, GET 404 | `probe-390-b-1/receipt.json` | PASS |
| Pada scroll nol, H1 tidak tertutup toolbar; field yang menerima fokus tetap terlihat; Menu → Escape mengembalikan fokus | `geometry-390-1/receipt.json` | PASS |

Satu penerimaan 60 kg dan tagihan Rp60 juta disiapkan melalui RPC publik tenant A. Tidak mengulang seed, pesanan, DP asal atau race yang sudah tercatat. Setup dan identitas ada pada `SETUP-INVOICE.json`. Satu alokasi baru dan satu DP baru milik QA kemudian dikoreksi/dihapus melalui aplikasi; jurnal asal dan audit tetap tersimpan.

Pada 390 px: toolbar 0–80 px, H1 daftar dan form 108–136,8 px saat scrollY=0. Setelah fokus Referensi, field berada 424,9–468,9 px dan terlihat. Screenshot full-page sebelumnya menunjukkan posisi gulir/fokus; pemeriksaan viewport nol tidak mereproduksi judul yang tertutup. Semua pengukuran overflow halaman pada capture lulus sama dengan lebar viewport.

## Temuan dan batas

Temuan P2 riwayat DP mengembalikan 503/SQLSTATE42702 diterima serta diperbaiki pemilik implementasi pada reader sebelum enam kasus final. Re-probe GET documents 200 dan daftar termuat. Percobaan gagal terdahulu dipertahankan, termasuk kesalahan harness sebelum dispatch (redirect, bootstrap induk, logger, header perusahaan dan pagination.total); tidak dihitung sebagai kelulusan. Tidak ada financial POST dengan hasil yang belum jelas.

Tidak ada P1/P2 terbuka yang ditemukan pada cakupan final ini. Perbaikan sumber/detail DP, saldo preset, validasi storage dan guard isian pemulihan yang dilaporkan pada review awal sudah ditinjau ulang; bukti runtime mencakup alur yang disebut di tabel.

Tindak lanjut kecil: tautan jurnal pada versi koreksi masih sama-sama berlabel “Buka jurnal”; label pembalik/pengganti akan memudahkan penelusuran. Detail rekening menampilkan kode akun, belum nama lengkap. Ini tidak mengubah hasil keuangan dan bukan penolakan gerbang cakupan ini.

Belum diuji di sini: Safari/WebKit, Beta setelah login, benchmark/performa, dan klik manual “Kirim ulang yang sama” sebagai kasus browser terpisah. Exact-body retry tersebut ditutup pada unit/native pemilik, bukan diklaim sebagai tes browser ini. Input tanggal native mengikuti formatter Chromium (capture 12/02/2026); nilai ISO terkirim 2026-12-02 dan tanggal detail tersimpan tampil 02-12-2026. Tidak mengubah datepicker global.

Review visual memakai panduan Unslop oleh Damir Sokolovsky, `~/.agents/skills/unslop/SKILL.md`, tanpa mengubah desain atau kode aplikasi. Satu pemilik implementasi/rilis tetap root; agent ini hanya menulis runner dan bukti QA pada jalur yang ditugaskan.
