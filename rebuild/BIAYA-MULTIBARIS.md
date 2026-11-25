# Tambah Biaya: satu dokumen, rincian mandiri

## Yang diminta

- Kepala dokumen: nomor, tanggal transaksi dan referensi. Nomor dibentuk atau divalidasi server dalam lingkup perusahaan; ekspose nomor draf tanpa menjanjikan nomor akhir sampai transaksi commit.
- Satu dokumen memiliki beberapa item. Setiap item dapat memakai penerima, rekening pembayaran, akun beban, tag, uraian dan pajak yang berbeda. Sediakan Tambah item, Hapus item dan Duplikasi isian item sebelumnya, tanpa simpan tersirat.
- Penerima dan rekening tidak dikunci di kepala dokumen. Ini sengaja berbeda dari pembanding pengguna. Baris bayar nanti menyimpan penerima dan jatuh tempo, bukan rekening fiktif; rekening dipilih saat pembayaran dicatat. Baris bayar sekarang memakai rekening nyata yang berbeda bila dibutuhkan.
- Pilihan pajak per item: tanpa pajak, harga termasuk pajak, harga belum termasuk pajak. Gunakan versi pajak pembelian tepercaya yang efektif pada tanggal transaksi; simpan snapshot, termasuk pemetaan akun dan perlakuan. Contoh angka dalam tes sintetis bukan penetapan tarif, status PKP, kelayakan kredit, ataupun metode pajak HMU. Jangan diam-diam menganggap PPN Masukan dapat dikreditkan. PPh dan metode khusus memerlukan model dan uji tersendiri; jangan memprosesnya sebagai PPN persentase biasa.

## Fondasi dan status audit

Validasi bidang serta formulir/decoder berindeks, dan pratinjau debit–kredit persis dalam satuan minor. Seluruh rekening, keanggotaan penerima, dan versi pajak diberikan oleh server; form tidak boleh mengirim tarif atau rekening pajak. Nilai asli per baris tetap terpisah walaupun akun yang sama digabungkan pada jurnal. Model hitung tidak menulis database. Rute Biaya multibaris, posting, pembayaran, PPN umum dan koreksi pembayaran sudah tayang pada Beta pembanding b120576 (0008–0011).

## Gerbang sebelum dibuka di Beta

1. **Sumber data.** Tambah identitas kepala dan item dengan FK memakai pasangan tenant + ID. Draft bernomor unik per perusahaan setelah server menetapkan nomor. Tetapkan sumber nomor yang terkunci, kebijakan konflik nomor manual dan nomor otomatis. Simpan draf/revisi dan ambil kembali setiap nilai, termasuk tag list dan pilihan tiap item. Masukan lama tidak diubah. Pertahankan identitas yang stabil untuk item sesudah posting.
2. **Posting atomik.** Dalam satu transaksi, otorisasi ulang Admin/tenant/periode dan versi, kunci dokumen serta idempotensi, hitung ulang dari account/tax catalog untuk snapshot final. Jurnal kanonis, jejak audit, dokumen dan rincian utang harus commit atau rollback bersama. Jangan kirim jurnal bebas dari browser. Satu dokumen satu jurnal pengakuan; jangan membuat satu jurnal baru per penerima. Laporan utang menggabungkan sumber lama dan item baru tanpa menghitung jurnal kontrol dua kali. Bayar/koreksi berikutnya merujuk ID item, bukan sekadar nama/waktu/nominal.
3. **Layar.** Kerangka kepala, satu item, kontrol tambah, total dan pratinjau terlihat sebelum opsi dikuasai. Pisahkan dari tombol posting; validasi field spesifik tidak menghapus entri lain. Tampilkan kolom jelas di desktop dan kartu item pada HP, pilihan rekening/jatuh tempo sesuai cara bayar, serta ringkasan bruto, pajak, dibayar, dan utang. Navigasi/tutup/ubah mode tidak menulis. Versi yang tidak didukung harus jelas, bukan hilang diam-diam.
4. **Bukti.** Buka ulang dokumen contoh dengan dua penerima dan rekening berbeda, dan satu baris terutang. Periksa Rp100.000 bank, Rp75.000 kas kecil, Rp111.000 utang contoh (tanpa uang keluar untuk utang). Uji pajak masuk/di luar, tag per item, nomor dari dua sesi, edit draf, kesalahan pertahankan input, replay, konflik revisi, tenant lain, periode terkunci, pajak berubah, audit gagal, dan pemulihan. Jangan pasang database atau tampilan ke Beta sebelum gerbang exact ini. Koreksi pembayaran dan Penjualan/Piutang dilanjutkan setelah fondasi Biaya.

## Bukti pembanding dan kandidat peninjauan

Audit exact Beta b120576 mengulang PostgreSQL 18.7, browser 390/1366, jurnal, replay, cutoff, isolasi dan restore. Oracle gabungan Rp100.000 dan Rp75.000 langsung ditambah dua utang Rp111.000 menghasilkan beban Rp397.000 dan utang Rp222.000. Pembayaran Rp30.000 dan pembaliknya menjaga akun sumber serta laporan historis. PPN umum memakai keputusan eksplisit masukan atau biaya; metode khusus dan PPh belum termasuk. Laporan utang multibaris belum menggabungkan dokumen lama atau seluruh GL kontrol.

Kandidat peninjauan menghubungkan Periksa isian ke ringkasan bruto/PPN/kas/utang dan rencana jurnal, lalu meninjau versi draf tersimpan sebelum posting. Konfirmasi memiliki kerangka sebelum data dan hanya membuka tombol setelah validasi. Detail menampilkan referensi, tag, akun dan snapshot pajak. Pilihan master yang sudah tidak tersedia dipertahankan dan harus diperiksa, bukan diganti kosong. Mengubah isian menandai ringkasan perlu dihitung ulang; Batal tidak menyimpan. Belum dianggap rilis sampai SHA kandidat, QA, CI dan deployment diverifikasi. Tidak ada migrasi atau perubahan fungsi posting.

## Koreksi pembayaran per item

Koreksi adalah satu jurnal balik atas pembayaran yang dipilih, dengan tanggal terbuka pada atau sesudah tanggal pembayaran, alasan, nilai dan dua akun asal. Ini tidak menghapus transaksi dan tidak mengembalikan dana melalui bank. Akun asal yang nonaktif tidak dialihkan otomatis. Pembayaran berikut untuk item yang sama tidak boleh bertanggal sebelum koreksi terakhir. Saldo historis menghitung setiap pembukuan pada tanggal jurnalnya. Laporan memeriksa pengakuan, pembayaran, dan pembalikan sebagai peristiwa terpisah, tidak menambah ulang kredit gabungan dari dokumen.

Migrasi tambahan `0011` dipasang hanya pada DB khusus Lajur Beta setelah cadangan baru. Web readback wajib. `LAJUR_KOREKSI_ITEM_ENABLED=0` menutup penulisan koreksi, tetapi kode rilis ini tetap membaca koreksi yang sudah dicatat. Jangan kembali ke versi web sebelum rilis ini jika sudah ada jurnal balik, karena versi lama tidak menampilkan saldo laporan yang benar. Perbaiki maju atau gunakan mode baca yang menghormati koreksi.
