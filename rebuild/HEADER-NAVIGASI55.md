# Header dan navigasi halaman — kandidat 55

Pemilik implementasi: root. Baseline Beta 54: c362b514d1a388f20f192fbbfac32dcb0032fdee, skema 0037. Biaya Dibayar di Muka ditunda untuk prioritas UX langsung dari pengguna.

## Perilaku yang diminta

Desktop memiliki tombol cepat Biaya, Jual (Faktur Jasa atau Barang bila aktif), Beli, dan Kas & Bank. Nama perusahaan, Bahasa Indonesia, tema terang/gelap, dan akun berada di toolbar yang sama. Tidak ada POS, opsi bahasa palsu, atau tautan profil yang belum tersedia. Di bawah toolbar terdapat breadcrumb, Kembali, lalu judul dan isi halaman.

Ponsel tetap memakai Menu sidebar. Sesuai koreksi pengguna, tombol cepat dan breadcrumb disembunyikan; Kembali tetap tersedia pada halaman yang memiliki induk atau asal yang sah. Ikon SVG garis bersifat dekoratif, tidak menggantikan nama aksi yang diperlukan.

Kembali menggunakan GET induk yang sah, bukan history.back yang dapat mengulang POST. Konteks daftar disimpan maksimal 30 menit/40 tujuan dalam sessionStorage, dipisahkan menurut pengguna dan perusahaan; tidak menyimpan isian formulir, CSRF, sandi, atau payload transaksi. Filter yang diizinkan, ukuran/halaman daftar dan posisi dipulihkan. Pada daftar ponsel yang sudah memuat beberapa batch, kembali membuka batch server yang berisi baris yang dipilih dan memfokuskan baris tersebut; tidak memuat ulang seluruh histori.

Sumber konteks validasi POST harus cocok dengan rute GET yang terdaftar. Validasi berulang tidak menjadikan endpoint POST sebagai alamat Kembali. Navigasi saat hasil Simpan belum diketahui menampilkan penjelasan; tidak mengklaim transaksi dibatalkan. Pemeriksaan hasil memakai tautan pemulihan yang telah disediakan modul.

## Batas dan review

Perubahan hanya shell, konteks request untuk presentasi, penanda halaman baris daftar, serta tes terarah. Query identitas menambahkan email akun pada SELECT yang sama; tidak menambah query atau mengubah writer, jurnal, stok, skema, izin atau worker. Biaya perawatan tema menggunakan token bersama dan override komponen modul yang masih memiliki warna tetap.

Reviewer terpisah: ux_header55 (alur), ui_header55 (visual), qa_header55 (browser dan hash jurnal sintetis). Ini penugasan baru, bukan pemindahan instance lama. Putaran awal menemukan Kembali ke diri sendiri, Escape menu bersarang, dan dua celah kontras; perbaikan wajib melalui QA delta sebelum rilis. Screenshot awal lulus shell 1366/800/390 tetapi bukan bukti seluruh halaman atau Safari fisik.

Full CI tidak dijalankan. QA hanya fixture sintetis terisolasi dan login; tidak melakukan transaksi bisnis hosted, tidak mereset fixture lama. Rollback aplikasi ke commit 54 tetap kompatibel skema 0037. Kandidat belum boleh disebut tayang sebelum SHA runtime dan deployment Beta diverifikasi.
