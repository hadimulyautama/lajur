# Rilis69 — Biaya dan Biaya Berulang

**AKTIF terverifikasi7Desember2026.** Aplikasi `bfffc6795ec765c08cb9ef2599b6673df7c5820a`, webRailway `43dea1c5-229c-4764-95f9-df220415f4d2` SUCCESS, schema0058. DB `060cc5d68cb029bc15ffa2805b3f652cf4b625fa`/deployment `4e7b8d03-53ea-4de5-ac7d-112eeaf0e154` tetap; payloadDB tidak berubah oleh delta tools/tests/docs terakhir, sehingga tidak direbuild ulang. Bukti ringkas: [receipt](bukti-biaya69-rilis.json).

## Yang dapat dipakai

- **Biaya** memuat transaksi sekali dan hasil jadwal pada satu riwayat, dengan penanda/filter sumber dan pagingserver10/20/50/100; ponsel memuat halaman berikut ketika digulir. API memakai N+1 sentinel, bukan klaim DB hanya mengambil persisN.
- Tambah langsung satuSimpan, ringkasan tunai/utang/pajak inline, detail dan Ubah/Hapus/Duplikat berjejak. Koreksi Biaya terutang yang sudah lunas menjaga pembayaran pada item semula; jumlah peritem tidak boleh di bawah yang telah dibayar.
- Tab **Biaya Berulang** khusus mengawasi jadwal. Tambah/Ubah/Jeda/Lanjut/Hapus, nomorBB, versi dan riwayat pelaksanaan. Sistem perusahaan membentuk Biaya perkejadian tepat sekali; pembuat nonaktif tidak menghentikan otomasi. Hasil jadwal tetap memiliki jejak sumber saat dikoreksi atau dihapus.
- Cakupan jadwal awal: beberapa item **Bayar Nanti tanpa PPN**, interval1–120bulan, tanggal akhir atau tanpa akhir. Belum mencakup PPN/bayar langsung otomatis, interval lain, lampiran/impor. Jatuh tempo dihitung dari tanggal kejadian terjadwal, bukan waktu prosesSistem:31Jan+7hari=7Feb meski diproses10Feb.

Coba melalui **Biaya → Biaya Berulang → Tambah Biaya Berulang**. Periksa ringkasan sebelumSimpan. Untuk transaksi biasa bukaBiaya→Tambah, lalu kliknomor di riwayat untukdetail/aksi.

## Bukti dan batas

QA independen melalui browser asli pada fixturePostgreSQL18.7 mencakup input, pembayaran/pembalik, koreksi peritem, Hapus/Duplikat/Batal, PPNBiaya biasa, jadwalSistem, pembuat nonaktif, periode/backoff, replay dan konkurensi. Bukti finansialG tetap valid; deltaH mengubah hanya startup/form/detail. Enamscreenshot1366terang/390gelap,30HTTPcorrelations dan empatpasangan snapshotA/B142tabel–4sequence cocok;185koneksi ditutup. [Penutupan QA](qa/biaya69/QA69-FINAL-ACCEPTANCE.md) dan [matriks](qa/biaya69/MATRIKS.md) mempertahankan batasnya. Helper delta yang benar-benar dijalankan disimpan di `qa/biaya69/startup_label_delta.py`.

Exactremote bfffc67: targeted47732326959, Penawaran47732326939 dan Pemesanan47732327016 SUCCESS. CI penuh **NOTRUN** tanpa perintah perrun; workflowlegacy tetapdisabled, tidak ada bypass requiredchecks. Dua regresi coldstartup42/43 f91 ditutup dengan tupleversi fisik yang persis; [diagnosis](qa/biaya69/STARTUP-EPOCH-DIAGNOSIS.md).

OperasiBetaV2 gagal pada validasi akhir dan rollback56/UNFROZEN telah dibuktikan. DuatransaksiBiaya manusia sesudahunfreeze dipertahankan;14jurnal terkini masukbackup baruV3. Delta operator hanya menonaktifkan JIT pada childpsql, tanpa mengubahSQL/render/pin/timeout. Rehearsal0,5CPU/500MB lulus. V3 `dc3f8ba7b926443399e6e12b2a07880d` backup/restore137tabel–4sequence PASS, lalu migrasi142tabel/55modul dengan seluruhfakta/sequence dan golden cocok. Backup4.314.259byte SHAa19857…568 disimpan privat pada volumeBeta; restore dikarantina. Semua runs/dump dan arsipkodeV2 dipertahankan.

Aktivasi4flag1 diverifikasi dari runtime; heartbeatSistem kedua perusahaan **siap**, antrean lama tidak ditemukan dan ketiga worker aktif. Health/loginHTTPS200 serta tiga ruteBiaya signedout401 lulus. Tidak ada financialPOST hosted selama verifikasi ini; heartbeat bukan bukti posting jadwalbaru hosted. Safari/perangkatfisik, SLO Railway, cakupan semua peran dan backupPITR/lost-volume belum dibuktikan.

## Rollback dan berikutnya

Minimum pembaca yang sah adalah reader58 kompatibel. Untuk menahan fitur, matikan flagBiayaBerulang dan ketiga runner, drain dan readback; jangan downgrade reader/schema56 atau restore backupV2 yang lebihlama daripada transaksi pengguna. Prinsip jurnal kanonis, audit dan transaksi atomik tetap.

Agenda setelah69: **PPN peritem pada Biaya Berulang**, kemudian CetakBiaya dari detail; sesudah gapBiaya tertutup lanjutPembelian sesuai registriKledo, dimulaiPPNtagihan, pemesanan/penerimaan/retur. Ini antrean, bukan klaim implementasi sudah tersedia. PetaKledo kanonis tidak diganti.
