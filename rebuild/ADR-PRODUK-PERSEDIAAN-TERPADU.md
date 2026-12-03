# Produk dan persediaan dalam satu formulir

Barang biasa dan Produk Manufaktur memilih akun aset persediaan dan HPP langsung pada formulir produk. Barang baru membuat profil aktif melalui satu Simpan; Jasa tidak membuat profil. Barang lama tanpa profil dapat dilengkapi dari detailnya. Tidak ada default kode akun atau penambahan stok/jurnal.

Komposisi memakai fungsi PostgreSQL existing: simpan produk/manufaktur dahulu, simpan profil sesudahnya, satu koneksi READ COMMITTED non-autocommit. Kegagalan validasi/commit membatalkan seluruh master/formula/profil/audit. Tidak ada DDL, perubahan writer SQL, hak atau skema0033.

Konteks formulir bertanda tangan memakai secret CSRF existing dengan domain terpisah; mengikat aktor, perusahaan, sesi, produk dan seluruh revisi dasar. Manufaktur juga mengikat versi formula dan UUID permintaan. Tidak mengeluarkan konteks baru saat render POST gagal.

Produk biasa mengunci shared authority lalu produk sebelum membaca revisi untuk membedakan fresh/replay. Writer canonical memvalidasi kesetaraan produk. Replay hanya membaca audit profil base+1 milik aktor dan tuple yang sesuai; tidak menulis profil. Manufaktur harus menjadi writer pertama karena fresh-XID guard. Replay manufaktur juga mencocokkan waktu/aktor receipt master dengan audit profil immutable.

Setiap Simpan terpadu fresh membuat satu revisi profil, termasuk bila pemetaan tetap, sebagai receipt pasangan yang stabil. Replay tidak menambah revisi. Retry lama setelah perubahan berikut tidak mereset profil saat ini. Form unsigned/legacy tidak dapat dipakai sebagai permintaan terpadu dan tidak menyimpan setengah jadi; isian dipertahankan dengan alasan konflik.

Akun berhistori saldo awal atau penerimaan pembelian tampil read-only dan tetap dijaga trigger existing. Profil lama yang diarsipkan mempunyai status eksplisit; menyimpan nama tidak mengaktifkannya diam-diam. Jalur arsip/status-only existing dipertahankan dan tidak menyinkronkan profil secara implisit.

Rollback kode ke Beta44/schema0033 tidak memerlukan downgrade data: struktur dan fungsi lama tidak diubah. Data master/profil yang tersimpan tetap ada. Perbaikan acuan formula opsional dan Neraca Saldo adalah kandidat terpisah dan tidak tercakup.

Validasi: 39 tes unit terarah lulus sebelum fixture; QA PostgreSQL, browser HP/desktop dan review final belum dinyatakan lulus. CI penuh tidak dijalankan.
