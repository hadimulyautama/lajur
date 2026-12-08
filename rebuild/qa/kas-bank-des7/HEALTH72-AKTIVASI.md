# Pemulihan aktivasi paket72

Aktivasi sumber69737 pada deployment f190b648 gagal pada healthcheck. Build dan startup selesai, tetapi health tidak lolos jendela pemeriksaan Railway. Reader sebelumnya tetap aktif dan skema0063 tetap terpasang; tidak ada migrasi ulang atau pemulihan atas database aktif.

Diagnosis baca-saja dengan konfigurasi aktif, kode exact dan koneksi aplikasi yang sama menghasilkan HTTP200 tetapi sekitar12detik. Katalog successor Aset Tetap juga dibaca kembali melalui gerbang modul pendahulu. Kandidat awal penggabungan empat pemanggilan langsung hanya turun12,527→10,583detik, sehingga belum dipromosikan.

Perbaikan akhir:
- Satu hasil readiness Aset Tetap dibagi oleh pengaman bank/aset dalam request yang sama.
- Health membuka transaksi REPEATABLE READ READ ONLY. Hanya query dan parameter katalog publik yang sama persis dengan manifest startup63 dapat memakai kembali satu baris hasil.
- SQL lain tetap dieksekusi langsung; error dan hasil kosong tidak disimpan. Cache milik satu koneksi/request, tanpa cache global atau lintas pengguna.
- Writer, jurnal, worker, jadwal, ACL, snapshot bisnis dan SQL migrasi tidak berubah.

Satu pasangan diagnosis pada host/koneksi yang sama: sebelum HTTP200 11,634detik /1652query; sesudah HTTP200 1,250detik /261query; masing-masing2koneksi. Ini bukan p95 dan tidak menjalankan startup, worker atau posting. Receipt asli tersimpan privat. Field hash fungsi lama di receipt pembanding berasal dari generator tahap awal; bukti exact memakai hash program SSH beserta payload AST fungsi/helper/modul yang telah direkonsiliasi, bukan field tersebut.

Review independen tahap pertama membandingkan768kombinasi status instalasi/flag tanpa perubahan keputusan boleh/503. Unit batas menolak partial/drift, kebutuhan otomasi63, posting/write nonaktif, cache lintas request, query/parameter lain, error dan hasil kosong. Review tambahan wrapper dan regresi exact tetap menjadi gerbang rilis.

Rollback kode minimum tetap reader0063. Jangan rollback ke reader0060 atau restore database aktif. Jika kandidat gagal, reader sebelumnya tetap aktif dan periksa bukti sebelum mencoba lagi. Tidak ada CI penuh; tes terarah serta verifikasi runtime empat mesin dan HTTPS wajib sebelum menyatakan paket72 aktif.
