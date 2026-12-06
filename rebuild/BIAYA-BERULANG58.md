# Biaya dan Biaya Berulang

Keputusan produk 7 Desember 2026: transaksi Biaya tetap dalam satu daftar. Jenis **Sekali** atau **Berulang** berasal dari relasi tersimpan, dengan filter pada server sebelum batas halaman. Tab **Biaya Berulang** menampilkan jadwal, bukan salinan daftar transaksi.

## Cakupan kandidat

- Daftar Biaya: nomor, tanggal, penerima, referensi, jumlah, dibayar, sisa dan status; cari/filter server serta pilihan 10/20/50/100.
- Tambah Biaya sekali: satu Simpan Biaya; Bayar Nanti dan pengecualian per item; draf lama tetap dapat dibuka.
- Detail: Ubah, Duplikat, Cetak dan Hapus dikelompokkan; pembayaran tetap per item. Pembatalan catatan pembayaran dijelaskan sebagai pembalikan, bukan penggantian nominal/rekening.
- Jadwal: interval 1–120 bulan, tanggal akhir atau tanpa akhir; beberapa item dengan penerima, beban, nominal, tag dan tempo pembayaran.
- Irisan pertama jadwal hanya **Bayar Nanti tanpa PPN**. Bayar langsung otomatis dan PPN pada jadwal belum didukung. Biaya sekali tetap mendukung pilihan pembayaran dan PPN yang telah ada.
- Simpan jadwal tidak langsung membuat jurnal. Setiap kejadian jatuh tempo membentuk satu Biaya terutang melalui mesin Biaya dan jurnal kanonis yang sama.
- Pelaksana otomatis adalah Sistem perusahaan. Pembuat manusia tetap tercatat pada versi; penonaktifan pembuat tidak memindahkan kepemilikan jadwal.

## Kontrol dan audit

Ubah mempertahankan versi lama. Sesudah kejadian pertama berhasil, tanggal mulai dan interval tetap. Perubahan template tidak menulis ulang Biaya yang telah terbentuk; perubahan kejadian tertunda memerlukan pengakuan eksplisit.

Jeda menahan urutan berikutnya tanpa menghapus antrean. Lanjutkan melanjutkan urutan yang sama. Hapus jadwal menghentikan kejadian berikutnya, tanpa menghapus Biaya, pembayaran atau jurnal yang sudah terbentuk. Periode tertutup menahan kejadian; tanggal tidak digeser untuk melewati penguncian.

Ubah Biaya hasil tetap menampilkan asal jadwal. Duplikat hanya membuka formulir baru tanpa nomor, jurnal, pembayaran atau asal jadwal lama sehingga hasilnya menjadi Sekali. Hapus Biaya hasil tidak menjalankan ulang kejadian jadwal yang telah berhasil.

Setiap kejadian menyimpan perusahaan, akar dan versi jadwal, ordinal, tanggal, perhitungan/snapshot, pelaksana serta nomor Biaya/jurnal. Identitas finansial diturunkan dari perusahaan + akar jadwal + ordinal; nonce percobaan dapat berbeda setelah kegagalan yang telah diketahui. Jangan mengulang permintaan dengan hasil tidak pasti sebelum membaca receipt.

Nama penerima dan akun pada detail template menggunakan **master saat ini**, disertai penanda jika tidak aktif atau tidak tersedia. Nama tersebut bukan snapshot historis template. Biaya yang terbentuk memiliki snapshot transaksinya sendiri.

## Kunci permintaan HTTP

Simpan Biaya biasa mempertahankan kedua token Save/Post lama. Guard server mengunci parent HTTP beserta kedua alias secara berurutan dalam transaksi baru READ COMMITTED, memeriksa perusahaan sesi dan receipt lintas alur. Jadwal yang dikenal tetap masuk validator canonical untuk memeriksa aktor, payload dan revisi; tidak ada sukses buatan dari reader. Retry Jeda/Lanjut/Hapus memakai payload revisi dasar yang tidak berubah, bukan template terbaru. Tidak membaca audit privat atau menambah hak. Alias HTTP lama tidak tersimpan di SQL, sehingga perlindungan ini dibatasi pada entry point HTTP; bukan klaim jaminan alias global pada pemanggilan SQL langsung.

## Versi dan gerbang

Baseline Beta adalah #68/schema0056. Kandidat menambah0057 (koreksi utang yang telah lunas) dan0058 (jadwal Biaya); sumber lama tidak diubah. Lima tabel baru memakai isolasi perusahaan/RLS FORCE dan izin terarah. Tidak ada grant tambahan ke writer kanonis untuk Sistem.

Katalog successor58 mengakui perubahan empat guard request bersama dan FK baru, sementara pin historis tetap utuh. Setelah0058 terpasang, rollback kode memerlukan pembaca kompatibel0058 dengan flag writer/runner mati. Kembali ke pembaca0056 tanpa pemulihan database bukan rollback yang sah.

Flag baru `LAJUR_BIAYA_BERULANG_ENABLED` dan `LAJUR_BIAYA_BERULANG_RUNNER_ENABLED` secara default mati. Aktivasi Beta hanya setelah QA, cadangan/pemulihan, drain pembaca lama dan verifikasi exact. Tidak menjalankan CI penuh tanpa perintah khusus.

Bukti berjalan dicatat di `qa/biaya69/`; status kandidat tidak berarti sudah tayang.
