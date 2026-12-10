# Rilis #90 — Ubah pembayaran pembelian tunggal

Aktif dan terverifikasi pada10Desember2026 di satu Beta accounting. Aplikasi `7b17705329c9b07f48e9ce42b33daac4699f1bc5`, Railway `8a1a0ba4-f33b-48a8-8cee-1625dce58f0f` SUCCESS. ReaderDB `a5d960608c81bf38af64834c4c439be1662240d5`, deployment `b914e9de-6bf9-428a-8eb5-9caee6d40f53` SUCCESS. Skema0073,70marker,213tabel. PR90 dan companion91; checks48517135155/48517277940SUCCESS. CI penuh NOT RUN sesuai instruksi perrun.

## Cara mencoba

Pembelian → buka Tagihan → Riwayat Pembayaran → Ubah. Pembayaran tunggal barang langsung, dari penerimaan, dan aset memakai editor yang sama. Nominal, rekening dan referensi bisa dikoreksi; alasan wajib, dampak terlihat sebelum satu Simpan. Pemasok, tagihan/versi dan tanggal asal tetap. Batal tidak menyimpan. Hapus mengikuti pembayaran aktif melalui pembalik berjejak. Anak pembayaran gabungan tetap dikelola melalui induknya.

Periode asal harus terbuka, akun sah dan belum ada pencocokan bank aktif. Pembayaran awal/jurnal tetap utuh; koreksi menulis pembalik/pengganti atomik dan bernomor BPB. Stok, pajak, DP dan pembayaran lain tidak bergeser diam-diam.

## Bukti dan batas

QA terarah Rust/Python/React, build frontend/default Rust produksi, PostgreSQL18.7 dua tenant, replay, kegagalan atomik, rekening asal diarsipkan/periode terkunci dan kedua race bank lulus. Browser independen Chromium1366/390 menjalankan Ubah/Batal, koreksi kedua, Hapus dan return ke sumber. Bukan full CI, Safari atau perangkat fisik.

Rehearsal operator500MB/0,5CPU source212/target213/empatsequence restore lulus,21,802detik, puncak tersampel409767936byte, tanpa OOM. Operator Beta `1f3acf65a63c49059cabde1441b56d57` PASS: backup/pemulihan sumber dan target internal terkarantina, fakta dan identitas lama utuh, UNFROZEN. Dump tetap di volume Beta; bukan PITR/lost-volume proof. Audit baru kosong dan antrean jadwal lama nol sebelum aktivasi.

Runtime293filePython/14bundle dan11flag cocok, empat engine Sistem memberi heartbeat baru untuk dua perusahaan. Health/login HTTPS200, empat rute UI/API401 signed-out, patch kosong dan reader sementara sudah berhenti. Probe heartbeat pertama belum fresh dan timeout HTTPS pertama dipertahankan; observasi berikutnya lulus. Health pada satu probe7,66detik; bukan bukti p95 atau target performa200ms. Tidak menyembunyikan ekor latensi sebagai hasil optimasi.

Chrome resmi berhasil membuka halaman pembayaran, tetapi meminta masuk. Hosted setelah login BELUM DIUJI; tidak mengambil cookie, meminta password atau mencoba transaksi Beta. Standalone SSH readiness diagnostic tidak mewakili konfigurasi koneksi proses web dan tidak dipakai sebagai proof; heartbeat berasal dari worker otomatis yang berjalan. Tidak ada transaksi bisnis Beta/Kledo ditulis untuk smoke. Tidak mengubah WebsiteID/EN karena perubahan hanya alur internal Lajur; tidak menerbitkan website atau integrasi.

11container dan6database sintetis selesai dibersihkan; binary/bukti unik diarsipkan privat dan byte verified. Runtime web/Rust73 sudah dihentikan. Resource bersama atau yang kepemilikannya belum jelas dicatat SKIP. Cadangan/restore Beta dilindungi dan bukan fixture yang dihapus. Manifest bukti: docs/qa/payment_correction73/EVIDENCE-ARCHIVE-MANIFEST.json.

## Rollback

Pertahankan reader73 yang memahami skema0073; matikan empat flag pemasok/lot dan empat worker bila investigasi memerlukannya, kemudian perbaiki maju. Jangan kembali ke reader72 atau menimpa aktivitas baru dengan backup72. Rekonsiliasi receipt sebelum tindakan yang hasilnya tak pasti; jangan ulang SQL migrasi. Dokumen penutupan berada pada cabang docs terpisah; SHA aplikasi live tetap7b17705.
