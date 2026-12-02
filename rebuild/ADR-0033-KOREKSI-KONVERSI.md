# ADR-0033: Ubah dan Hapus Konversi Produk

Status: Aktif di Beta f8546c7/schema0033/deployment1a02096d SUCCESS; hosted setelah login belum diuji.
Tanggal: 2 Desember 2026 (Asia/Jakarta).
Pemilik implementasi: root. Akuntansi, PostgreSQL dan QA meninjau terpisah.

## Konteks
Baseline aplikasi Beta #42 adalah 4791eca65f1982c119dd9084499aeb260ab9f437, schema0032. Riwayat Konversi belum mempunyai Ubah/Hapus. Pengguna mewajibkan kedua aksi pada fitur transaksi. Kandidat koneksi d6883ab tetap terpisah dan tidak termasuk rilis ini. Tidak ada CI penuh yang diotorisasi.

## Keputusan
Satu operasi immutable membatalkan efek stok, sumber biaya dan jurnal leaf Konversi. Ubah menambahkan Konversi pengganti dalam transaksi yang sama; Hapus meninggalkan efek net nol dan status Dihapus. Tidak menghapus fakta historis. Inti balik_jurnal_berjejak dan _rencana_balik_biaya29 digunakan kembali; adapter modul menyediakan dokumen fisik inverse dan bukti lengkap.

Tanggal, gudang, produk utama dan versi formula sumber tetap. Pemakaian bahan, jumlah hasil, biaya produksi aktual, hasil samping, alokasi eksplisit dan referensi dapat dikoreksi bila aman. Formula yang sudah berubah memerlukan penanganan khusus; tidak diganti diam-diam. Setiap pasangan lama dan baru wajib bebas aktivitas setelah sumber, periode asal terbuka dan akun jurnal lama dapat diposting. Sumber lama yang sudah dikoreksi/dihapus tidak boleh menjadi leaf aktif lagi. Uji dua Ubah lalu Hapus wajib menggunakan leaf terbaru.

Pratinjau pengganti menggunakan prefix sebelum sumber untuk memulihkan keadaan virtual. Perbandingan dampak mengabaikan hanya metadata penghitung kejadian/ordinal/tanggal terakhir di objek saldo; jumlah/nilai, sumber finansial, snapshot master, periode dan kebijakan tetap dibandingkan. Setelah inverse dicatat, pengganti dihitung ulang di bawah lock sebelum posting. Snapshot normal yang tersimpan tetap lengkap.

## Alternatif dan konsekuensi
Overwrite akan merusak jejak biaya/jurnal dan ditolak. Membalik melalui parameter leg pada writer lama tidak cukup: generator dan proof lama hanya mengenal forward Konversi. Adapter inverse baru diperlukan. Pembukaan koreksi dengan aktivitas lanjutan akan memerlukan perhitungan ulang rantai biaya; ditahan pada irisan ini dengan alasan terlihat. Tidak ada kebijakan valuasi baru, lot fisik atau integrasi PadiFlow.

## Gerbang
- [x] Review akuntansi/DB dan oracle independen.
- [x] UI/UX dan QA browser desktop/390; Batal tanpa tulis. Enam POST diuji88cb, delta presentasi893 diperiksa terpisah tanpa mengulang transaksi.
- [x] PostgreSQL terarah: FIFO/AVERAGE, multi-hasil/self, net-jurnal-nol, replay/race/rollback/isolasi/periode.
- [x] Installer/restore32–33 sintetis; protokol operator byte-exact juga PASS pada fixture baru. Reader42 tidak kompatibel sesudah migrasi; rollback minimum reader33 dengan flag0. Pemeriksaan hosted masih wajib.
- [x] Push/targeted checks exact293 dan rilis Beta resmi selesai; reader33/drain/cadangan-pemulihan/migrasi/aktivasi/runtime/HTTPS lulus. Detail terbaru pada CI-TERTUNDA.md.


## Batas bukti dan operasi

Koreksi mempertahankan tanggal, gudang, produk utama dan versi formula. Semua aktivitas fisik setelah source pada pasangan terkait menahan koreksi, termasuk aktivitas lanjutan yang sudah dibalik. Ini batas irisan; tidak menjanjikan kalkulasi ulang rantai biaya otomatis. Formula yang berubah menahan Ubah; Hapus dinilai dari fakta asal dan guard terpisah. Nilai sumber FIFO/AVERAGE serta kebijakan samping yang sudah ada tetap.

Uji unit pemulihan membuktikan retensi input/fingerprint jika akses masih dapat diperiksa. Jika autentikasi database seluruhnya gagal, respons tetap menutup akses tanpa menampilkan data; bukan klaim form selalu tampil saat outage. Hosted, Safari, HP fisik dan seluruh alur tanpa JavaScript belum dibuktikan oleh pack browser ini.

Perubahan kode aplikasi finansial pada e3c4e1b, guard reader40e52, perbaikan koleksi form88cb, lalu presentasi/query parent893c2d0 dipisahkan dalam receipt. Tidak memindahkan label PASS transaksi88cb ke893 tanpa kualifikasi. CI penuh tidak dijalankan.
