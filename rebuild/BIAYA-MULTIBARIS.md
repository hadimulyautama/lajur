# Tambah Biaya: satu dokumen, rincian mandiri

## Yang diminta

- Kepala dokumen: nomor, tanggal transaksi dan referensi. Nomor dibentuk atau divalidasi server dalam lingkup perusahaan; ekspose nomor draf tanpa menjanjikan nomor akhir sampai transaksi commit.
- Satu dokumen memiliki beberapa item. Setiap item dapat memakai penerima, rekening pembayaran, akun beban, tag, uraian dan pajak yang berbeda. Sediakan Tambah item, Hapus item dan Duplikasi isian item sebelumnya, tanpa simpan tersirat.
- Penerima dan rekening tidak dikunci di kepala dokumen. Ini sengaja berbeda dari pembanding pengguna. Baris bayar nanti menyimpan penerima dan jatuh tempo, bukan rekening fiktif; rekening dipilih saat pembayaran dicatat. Baris bayar sekarang memakai rekening nyata yang berbeda bila dibutuhkan.
- Pilihan pajak per item: tanpa pajak, harga termasuk pajak, harga belum termasuk pajak. Gunakan versi pajak pembelian tepercaya yang efektif pada tanggal transaksi; simpan snapshot, termasuk pemetaan akun dan perlakuan. Contoh angka dalam tes sintetis bukan penetapan tarif, status PKP, kelayakan kredit, ataupun metode pajak HMU. Jangan diam-diam menganggap PPN Masukan dapat dikreditkan. PPh dan metode khusus memerlukan model dan uji tersendiri; jangan memprosesnya sebagai PPN persentase biasa.

## Fondasi di cabang ini

Validasi bidang serta formulir/decoder berindeks, dan pratinjau debit–kredit persis dalam satuan minor. Seluruh rekening, keanggotaan penerima, dan versi pajak diberikan oleh server; form tidak boleh mengirim tarif atau rekening pajak. Nilai asli per baris tetap terpisah walaupun akun yang sama digabungkan pada jurnal. Model tidak memasang rute dan tidak menulis database.

## Gerbang sebelum dibuka di Beta

1. **Sumber data.** Tambah identitas kepala dan item dengan FK memakai pasangan tenant + ID. Draft bernomor unik per perusahaan setelah server menetapkan nomor. Tetapkan sumber nomor yang terkunci, kebijakan konflik nomor manual dan nomor otomatis. Simpan draf/revisi dan ambil kembali setiap nilai, termasuk tag list dan pilihan tiap item. Masukan lama tidak diubah. Pertahankan identitas yang stabil untuk item sesudah posting.
2. **Posting atomik.** Dalam satu transaksi, otorisasi ulang Admin/tenant/periode dan versi, kunci dokumen serta idempotensi, hitung ulang dari account/tax catalog untuk snapshot final. Jurnal kanonis, jejak audit, dokumen dan rincian utang harus commit atau rollback bersama. Jangan kirim jurnal bebas dari browser. Satu dokumen satu jurnal pengakuan; jangan membuat satu jurnal baru per penerima. Laporan utang menggabungkan sumber lama dan item baru tanpa menghitung jurnal kontrol dua kali. Bayar/koreksi berikutnya merujuk ID item, bukan sekadar nama/waktu/nominal.
3. **Layar.** Kerangka kepala, satu item, kontrol tambah, total dan pratinjau terlihat sebelum opsi dikuasai. Pisahkan dari tombol posting; validasi field spesifik tidak menghapus entri lain. Tampilkan kolom jelas di desktop dan kartu item pada HP, pilihan rekening/jatuh tempo sesuai cara bayar, serta ringkasan bruto, pajak, dibayar, dan utang. Navigasi/tutup/ubah mode tidak menulis. Versi yang tidak didukung harus jelas, bukan hilang diam-diam.
4. **Bukti.** Buka ulang dokumen contoh dengan dua penerima dan rekening berbeda, dan satu baris terutang. Periksa Rp100.000 bank, Rp75.000 kas kecil, Rp111.000 utang contoh (tanpa uang keluar untuk utang). Uji pajak masuk/di luar, tag per item, nomor dari dua sesi, edit draf, kesalahan pertahankan input, replay, konflik revisi, tenant lain, periode terkunci, pajak berubah, audit gagal, dan pemulihan. Jangan pasang database atau tampilan ke Beta sebelum gerbang exact ini. Koreksi pembayaran dan Penjualan/Piutang dilanjutkan setelah fondasi Biaya.

## Pembuktian berikutnya

- Kandidat draf SQL `0008` dan editor yang dipasang hanya dalam fixture HTTP telah lulus CI sebelum kode posting ditambahkan. Rute editor, posting, dan laporan **tidak** dipasang pada aplikasi Beta.
- SQL `0009` memposting draf tersimpan: rekening dan penerima divalidasi ulang dari database, satu jurnal kanonis terbentuk, dan rincian per baris serta tautan jurnal disimpan dalam transaksi yang sama. Dokumen yang sudah posting tidak bisa diedit. Tahap ini khusus item **tanpa pajak**; masukan berpajak tidak dianggap bruto biasa dan ditolak sebelum jurnal dibuat. Posting PPN membutuhkan snapshot versi efektif dan keputusan kredit yang eksplisit.
- Oracle gabungan: Rp100.000 dari Bank dan Rp75.000 dari Kas Kecil, ditambah dua utang Rp111.000 kepada dua pemasok dengan tanggal/tag berbeda. Akun utang dikreditkan Rp222.000 sekali, tetapi laporan per item harus tetap punya dua catatan. Laporan ini baru mencakup **pengakuan** dokumen multibaris, bukan saldo sesudah pelunasan atau gabungan historis dengan laporan 0007. Sebelum rilis fitur lengkap, tentukan dan uji pelunasan per item dan penyatuan laporan kontrol tanpa duplikasi.

## Koreksi pembayaran per item

Koreksi adalah satu jurnal balik atas pembayaran yang dipilih, dengan tanggal terbuka pada atau sesudah tanggal pembayaran, alasan, nilai dan dua akun asal. Ini tidak menghapus transaksi dan tidak mengembalikan dana melalui bank. Akun asal yang nonaktif tidak dialihkan otomatis. Pembayaran berikut untuk item yang sama tidak boleh bertanggal sebelum koreksi terakhir. Saldo historis menghitung setiap pembukuan pada tanggal jurnalnya. Laporan memeriksa pengakuan, pembayaran, dan pembalikan sebagai peristiwa terpisah, tidak menambah ulang kredit gabungan dari dokumen.

Migrasi tambahan `0011` dipasang hanya pada DB khusus Lajur Beta setelah cadangan baru. Web readback wajib. `LAJUR_KOREKSI_ITEM_ENABLED=0` menutup penulisan koreksi, tetapi kode rilis ini tetap membaca koreksi yang sudah dicatat. Jangan kembali ke versi web sebelum rilis ini jika sudah ada jurnal balik, karena versi lama tidak menampilkan saldo laporan yang benar. Perbaiki maju atau gunakan mode baca yang menghormati koreksi.
