# UI/UX #98 — irisan Tim Satu

Kandidat lokal terverifikasi dalam cakupan yang dijelaskan di sini. Ini belum keputusan GO untuk seluruh #98.

Lima renderer berubah. Filter tanggal Buku Besar, Neraca Saldo, dan Laba Rugi memakai satu kolom pada layar hingga 480 px supaya tanggal lengkap terbaca. Form jurnal menempatkan debit dan kredit bersebelahan, menghindari pengulangan judul, dan tidak menambahkan baris teks saat daftar memuat. Pesan gagal dan pemulihan hasil mendapat fokus keyboard melalui satu helper yang dipakai Jurnal Manual dan Transaksi Berulang. Isian dan identitas permintaan tetap.

Bukti yang tersedia:

- 54 pembukaan rute aplikasi asli pada 1366 dan 390 px, dengan PostgreSQL 18.7 dan skema 0074.
- 24 pemeriksaan tambahan: detail PPN, status permintaan, tanggal tidak valid, isolasi perusahaan, Batal, serta Simpan → Ubah → Hapus Jurnal melalui browser dan penulis kanonis. Pembuatan, pembalik, pengganti, dan penghapusan menambah empat jurnal; selisih debit-kredit nol. Batal dan arsip/aktivasi katalog PPN tidak menambah jurnal.
- 12 pasangan renderer sebelum/sesudah pada 320, 390, dan 1366 px. Delapan pasangan tambahan memeriksa fokus pesan gagal/pemulihan dan keutuhan isian.
- Enam pasangan pengukuran tanggal memakai ukuran teks DOM dengan `tabular-nums`. Pengukuran canvas sebelumnya tidak memasukkan fitur font tersebut dan bukan bukti ukuran teks yang dipakai.
- Tujuh kontrak alias HTTP dan enam penolakan sesi. Ini bukti routing dengan adapter identitas, bukan tujuh halaman visual atau pengujian autentikasi sebenarnya.

Jenis pemeriksaan di atas berbeda; jangan menjumlahkannya sebagai jumlah halaman yang seluruhnya lulus. Matriks memisahkan bukti render awal, tindakan, dan keadaan yang belum diuji. Analisis AST menunjukkan fungsi query ketiga laporan tetap. SQL, Rust, penulis, payload, dan otorisasi tidak berubah. Bukti tindakan normal dari sebelum penambahan helper fokus dipakai ulang; delta helper diuji terpisah.

Runner memakai WebKit 26.5 dan Playwright 1.62.0 resmi yang sudah tersedia. Browser dan aplikasi berjalan dalam satu exec. Server fixture menyesuaikan konfigurasi Host/Origin yang diharapkan dengan HTTPS localhost berport, setelah validator konfigurasi asli diperiksa. Pemeriksaan sesi, CSRF, principal, dan perusahaan tetap berjalan. Pengecualian sertifikat browser hanya untuk sertifikat sintetis; PostgreSQL tetap memakai SCRAM dan TLS `verify-full`. Tidak ada data Beta, Mac, tunnel, unduhan browser, worker, atau CI penuh. Fixture dan profil yang selesai sudah dibersihkan.

Flag awal pada alert kosong tersembunyi dan input kalender `aria-hidden` bukan bug pengguna. Peringatan Sistem belum siap pada jadwal sintetis berasal dari fixture tanpa executor, bukan bukti insiden Beta.

Yang masih terbuka: default daftar bersama 50 dibanding standar 20, integrasi shell/header/tab/Kembali dari tim lain, serta kelengkapan seluruh keadaan kosong, memuat, gagal, dan keyboard pada matriks gabungan. Default bersama diserahkan kepada Tim Tiga; tidak ditutupi dengan override per laporan. Tidak ada push atau deploy parsial. Rollback cukup membalik commit UI dan membangun ulang; tidak ada migrasi atau rollback data.

QA independen menemukan satu celah P2 pada fokus error konfirmasi Hapus. Dua early return sudah memakai helper yang sama; empat profil tambahan lulus. Peninjauan source akhir masih diminta. QA juga mengoreksi flag inferensi pada bukti tindakan native: run itu mengassert jumlah jurnal dan total debit-kredit, tetapi tidak memeriksa hash/ID jurnal asal. Flag tersebut dihapus dan runner diperbaiki; jangan menyebutnya pemeriksaan histori baru.

Pembaruan integrasi: reviewer independen menyetujui irisan lima renderer pada e112404 setelah perbaikan P2. Default daftar bersama kemudian disamakan menjadi20 oleh integrator setelah handoff Tim Tiga; bukti delta ada di `docs/qa/ui98-integration/SHARED-DEFAULT20.json`. Ini tidak mengubah status HOLD untuk seluruh UI98.
