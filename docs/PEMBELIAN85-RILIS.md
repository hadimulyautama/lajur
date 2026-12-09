# Pembelian #85 — aktif9Desember2026

PR85, aplikasi `7d11883a24ffa166231f2108bb891b34aeca1b99`, Railway
`960b3383-2482-4501-9808-ea85194f31aa` SUCCESS. Database reader
`0d735836d3b66a8a9f5f72b0bfbf779a714463b3`, deployment
`9133dc4e-a746-4a95-a4c9-3a18d1181daf`, schema0069/197tabel/66marker.
Catatan ini cabang dokumentasi terpisah, tidak mengganti pin aplikasi.

## Yang tersedia dan cara mencoba

Buka Pembelian → Penerimaan, pilih penerimaan yang diakui → Buat Tagihan.
Baris, gudang, satuan/rasio dan biaya memakai snapshot sumber. Tagihan hanya
memindahkan Barang Belum Ditagih ke Utang, tidak menambah stok/HPP lagi.
Tagihan parsial memakai sisa sumber dan pembulatan terakhir. Pembayaran
memakai mesin pembayaran existing; Utang Pemasok membaca sumber baru sekali.

Buka detail Tagihan dari Penerimaan untuk Retur; stok turun dan kredit pemasok
terbentuk. Utang/tagihan dan pembayaran asal tidak dihapus/dinetkan otomatis.
Refund dari detail Retur adalah penerimaan uang terpisah.

| Dokumen baru69 | Aksi tersedia sesuai status | Penahanan server |
|---|---|---|
| Tagihan dari Penerimaan | Detail, Ubah, Hapus berjejak, Duplikat, pembayaran, Retur | Riwayat pembayaran/downstream, periode atau alokasi berikut yang aktif |
| Retur dari tagihan69 | Detail, Ubah, Hapus berjejak, Duplikat, Refund | Riwayat refund/downstream, periode, ketersediaan/biaya stok dan alokasi berikut |
| Refund kredit pemasok69 | Detail, Ubah, Hapus berjejak, Duplikat | Periode dan alokasi sumber berikut |

Duplikat membuka formulir baru tanpa nomor/pembayaran/jurnal lama dan belum
menyimpan; Batal tidak menulis. Semua aksi Ubah/Hapus dokumen posted memakai
pembalik/pengganti atomik, audit dan fakta asal tetap. Sibling yang sudah
dihapus tidak mengunci alokasi sebelumnya, tetapi riwayat anak/pembayaran
dokumen target tetap dijaga. Form dan pratinjau menunjukkan dampak sebelum
satu Simpan; unknownACK diperiksa, bukan autoPOSTretry.

Batas: Retur69 baru untuk Tagihan dari Penerimaan, bukan seluruh tagihan
langsung lama. PPN/selisih harga/variance kredit vs biaya stok yang belum
didukung ditahan; bukan klaim parity Pembelian penuh. Tidak ada retur/DP
netting/refund otomatis, integrasi Flow, atau migrasi histori nyata.
Penawaran/Pemesanan/Penerimaan existing digunakan kembali; bukan CRUD baru
seluruh dokumen aplikasi.

## Bukti

Targeted exact48298124500, dua job unit/presentasi SUCCESS; status Railway
PR85 juga SUCCESS.61berkas unit lokal:5hasil sah dipakai ulang,56PASS,
deltaoperator29PASS. Rust/TypeScript/Vite/LinuxARM lulus terarah. FullCI
NOT_RUN sesuai instruksi pengguna; tidak skip, bypass atau ubah workflow.

PG18.7 genuine SCRAM/TLS dua tenant: FIFO/AVERAGE, alokasi turunan0, sisa
pembulatan terakhir, crossdate penerimaan/faktur, replay, race satu pemenang,
AP/kredit/stok dan jurnal canonical cocok. Chromium1366/390 actual login→
form→API→PG: Tagihan/Retur/Refund dan Ubah/Hapus, Duplikat/Batal, filter/
keyboard/Back. Dua P1 awal ditemukan, diperbaiki dan delta independen lulus.
Bukti kasus yang sempat merah tetap disimpan, tidak dihitung PASS retroaktif.

Rehearsal500MB/CPU0,5 source192→target197 +dua restore4sequence PASS;
late-fault akhir rollback semua fakta/DDL/marker. Operator awal salah
membandingkan hash baris dengan kolom NULL baru; kini hash seluruh kolom lama
wajib sama dan referensi baru NULL. Percobaan kapasitas dengan salinan
restore tmpfs gagal, dipulihkan; empat duplikat restore karantina dibersihkan
setelah hash archive valid, seluruh DB finansialQA dan bukti dipertahankan.
Putaran final lulus tanpa OOM baru.

Beta operator481edc2090974a9cad27c827cef1ce95 lulus24,392detik. Backup dan
restore source192/target197,4sequence masing-masing cocok; semua fakta lama
utuh,6tagihan lama seluruh nilai asli identik/referensi baruNULL, UNFROZEN.
Puncak kernel391.725.056byte di batas499.998.720byte/CPU0,5; bukan benchmark
UI/p95. Arsip/dump tetap privat pada DBservice, tidak diekspor.

Sesudah aktivasi: exactSHA/flags/proses Rust+web,3entri JS/assets benar,
HTTPShealth/login200. Kontrak signedout existing: HTML401 halaman pemulihan
dengan tautan login tanpa data; APIJSON401. Skrip awal salah mengharapkan303;
diagnosis dan koreksi skrip disimpan, tidak mengubah aplikasi/autentikasi.
Empat engine Sistem siap/fresh masing-masing2perusahaan, antrean lama0.
Jurnal14/baris28 tidak berubah; lima tabel69 kosong, tidak ada hosted financialPOST.

## Batas verifikasi dan rollback

Visual hosted sesudah login belum diverifikasi: browser resmi gagal nativepipe.
Safari/WebKit belum terverifikasi: proxyTLS fixture gagal sebelumHTTP.
Tidak mengakuinya PASS, tidak melemahkanTLS atau memakai sesi lewat jalur lain.
Belum PITR/lost-volume, printer fisik atau fullCI.

Minimum rollback kode setelah0069 adalah reader69 dengan dua flag purchasing0,
serta pengendalian receiving/worker yang sesuai; jangan reader68, jangan
restore menimpa data baru. WebsiteID/EN tidak berubah: hanya Beta accounting
privat, tidak ada sumber/publiccontent Website tersentuh.

[Receipt dan hash](qa/pembelian85/LIVE-RELEASE.json),
[bukti QA lokal](qa/pembelian85/FINAL-LOCAL-QA.json).
