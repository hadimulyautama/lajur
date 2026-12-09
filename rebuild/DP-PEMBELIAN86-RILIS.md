# DP Pembelian86 — aktif terverifikasi

Aplikasi `4b96d192b0b01e72f44275832d25aae81e69a10e`, Railway `8a2aae4d-d265-41e0-904d-2b5d50b12f8d` SUCCESS; pendamping database `dfc7fa233125bd69cb4e0fab58e3391b33d70acd`, deployment `53c72374-dd44-4158-9347-97c9b514bc6d` SUCCESS. Skema0070, registry611eb2ae. Tidak ada patch tertunda setelah aktivasi.

## Cara mencoba

Pembelian → Pemesanan → buka Pesanan barang yang disetujui → **Riwayat DP & alokasi** → **Catat DP**. Isi tanggal, nominal, rekening pembayaran, akun uang muka pemasok dan referensi; dampak terlihat sebelum satu Simpan. Sesudah Tagihan dari Penerimaan tersedia, **Alokasikan DP** memakai DP dan Tagihan sumber yang ditampilkan. Alokasi mengurangi uang muka dan utang, tanpa mengeluarkan kas atau mencatat stok lagi.

Detail memperlihatkan nomor, sisa, rekening, sumber, riwayat dan aksi **Ubah/Hapus** yang sah. DP dengan alokasi aktif ditahan dari koreksi/hapus sampai alokasi dibalik melalui alur sumber. Pembalik adalah koreksi salah catat bertanggal asal, bukan refund pemasok. Pengiriman ulang, hasil Simpan tak pasti, Batal, pemulihan draf lokal dan larangan lintas perusahaan memakai nonce/lock dan pemeriksaan penulis kanonis.

## Bukti dan batas

QA independen Chromium390/1366 serta PostgreSQL sintetis mencakup DP, alokasi, koreksi/hapus, klik ganda/replay, gagal setelah inverse, balapan pembatalan/Simpan, periode dan tenant. Delta WIB lulus12 oracleSQL/3zona sesi; reader69/70, empat unit successorSistem dan21 unit terkait, jalur startup serta empat pemeriksaan role asli lulus. GitHub PR86 run48360330745 dan PR87 run48360328366 lulus checks terarah exact; job sales-ui SUCCESS bukan klaim browser Penjualan baru bila langkah scope dilewati. CI penuh tidak dijalankan.

Operator Beta ae37bad763254d87b401c333ff2e3b88: freeze/drain, backup dan source restore, migrasi atomik, target restore, unfreeze PASS dalam27.359s;197→200 tabel, empat sequence dan fakta lama utuh.14 jurnal/28 baris tetap; tiga tabel baru kosong. Tidak ada antrean jadwal lama. Puncak memori sampel416174080byte pada batas499998720byte, OOM0. Dump dan bukti pemulihan tetap privat pada volume database existing; tidak diekspor ke repo.

Aktivasi: dua flag70, globalposting dan empat worker semuanya1. Health200,286 hashPython dan binaryx86_64 exact. Empat mesin Sistem mempunyai delapan heartbeat baru (dua perusahaan). HTTPShealth/login200, rute tanpa sesi401 sesuai kontrak. Batas8detik harness awal terlalu pendek saat startup; readback akhir memakai30detik, health teramati7.204detik satu sampel, bukan p95 atau target kinerja tercapai. Assertion redirect awal dikoreksi ke401 sesuai test_purchasing_web; health aplikasi tidak dilemahkan.

Safari/WebKit serta browser Beta setelah login belum diverifikasi; jalur CUA resmi gagal native pipe. Tidak ada financialPOST di Beta. Seluruh pengujian tulis memakai data sintetis.

## Pemulihan dan cakupan berikutnya

Rollback minimum mempertahankan app4b96d19 dan DBdfc7fa2 yang memahami schema70; matikan hanya feature70/writer70 bila dibutuhkan. Jangan menurunkan reader ke0cc/8819 atau mengulang SQL, restore ke schema69, maupun menimpa data baru tanpa rekonsiliasi dan prosedur pemulihan terpisah. Backup source/target dan quarantine restore telah lulus.

Paket berikut sesuai keputusan pengguna: **refund sisaDP barang DAN aset tetap**, **pembayaran beberapa tagihan sekaligus**, **pemilihan batch/lot fisik pada konversi** dalam satu agenda rilis.86 tidak mengklaim ketiganya tersedia; DP aset existing bukan refund. Tidak ada integrasi PadiFlow.

Pemeriksaan Website ID/EN: tidak ada rujukan Lajur pada metadata rilis/teknologi existing; panduan Flow/Tera tidak terdampak. Tidak ada deploy Website kosong. Penghapusan cache/artefak GitHub fase ini0; bukti aktif dan unik dipertahankan.
