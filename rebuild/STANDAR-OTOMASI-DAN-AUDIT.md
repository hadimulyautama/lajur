# Standar kepemilikan perusahaan, otomasi dan audit

Keputusan Pak Wahid, 5 Desember 2026. Berlaku untuk seluruh modul Lajur, baik yang sudah tersedia maupun berikutnya. Ini menggantikan desain penanggung jawab pribadi pada rilis58. Pengaturan peran dan batas akses rinci tetap agenda halaman Pengaturan; perbaikan ketergantungan orang pada otomasi tidak menunggu halaman tersebut.

## Kepemilikan dan pelaksanaan

1. Transaksi, dokumen, jadwal dan saldo adalah milik **perusahaan**. Pembuat atau editor bukan pemilik operasional data.
2. Jadwal yang sudah sah berjalan otomatis menggunakan eksekutor **Sistem/perusahaan**. Penonaktifan pegawai, perubahan perannya, hilangnya credential pegawai atau pergantian staf tidak menghentikan jadwal dan tidak memerlukan pengalihan dokumen satu per satu.
3. Pembuat dan pengubah historis tetap disimpan. Sistem tidak berpura-pura menjadi pegawai atau mengubah actor jurnal lama.
4. Tindakan manusia baru memakai izin perusahaan yang sah saat tindakan dilakukan. Ubah/Hapus tidak mensyaratkan pembuat lama masih aktif atau harus menjadi pelaksana.
5. Isolasi perusahaan dan kontrol pembukuan tetap berlaku. Otomasi dapat tertahan karena periode, akun, status perusahaan/jadwal atau gangguan sistem yang nyata; alasannya harus terlihat. Jangan melewati bulan, membuka periode atau mengganti tanggal/akun diam-diam.

## Audit yang harus dapat dijelaskan

- **Manual:** siapa, perusahaan, apa tindakannya, kapan, dokumen/versi, nilai sebelum/sesudah, alasan koreksi/pembalikan dan identitas permintaan.
- **Otomatis terjadwal:** eksekutor Sistem, perusahaan, mesin/jenis proses, dokumen atau template sumber, versi efektif, tanggal efektif, periode/ordinal, nominal, aturan dan rincian perhitungan, waktu mulai/commit, hasil serta identitas posting/idempotensi.
- **Efek otomatis dari tindakan manusia:** simpan pelaku pemicu dan tautkan hasil turunan ke transaksi sumber beserta snapshot perhitungannya. Contohnya jurnal/HPP yang dibentuk saat faktur disimpan. Jangan menyamakan pemicu manusia dengan job tanpa pengguna.
- Integrasi berikutnya mengikuti pola yang sama: identitas sumber eksternal dan verifikasi yang sah, bukan nama pegawai sebagai pengganti sumber proses.

Audit harus dapat ditelusuri dari jurnal ke sumber. Histori immutable dan pembalik tetap dipakai. Tidak ada penggantian nama actor historis menjadi Sistem untuk mempercantik laporan.

## Ribuan jadwal dan kegagalan

Operator cukup menangani pengecualian yang nyata, bukan mengingat ribuan jadwal atau memilih pengganti akun pegawai. Daftar harus menjelaskan Terjadwal, Tertunda beserta alasan, Menunggu coba ulang, Selesai, atau Dihapus. Tanggal tertua yang belum diproses, ordinal berikut, saldo/sisa, kegagalan terakhir dan waktu retry dapat ditelusuri dari sumber.

Status jadwal aktif tidak boleh dipakai sebagai bukti worker sehat bila transport gagal atau belum memproses jadwal. Bedakan konfigurasi jadwal dan bukti eksekusi. Retry, batas batch dan antrean harus adil; satu jadwal terhalang tidak membuat jadwal sah lain kelaparan. Kapasitas ribuan jadwal harus diuji secara sintetis, bukan diklaim dari beberapa contoh.

Satu kejadian menghasilkan maksimal satu jurnal efektif walau klik ulang, retry, worker bersamaan atau restart. Catch-up berjalan dari ordinal tertua dan memakai tanggal efektif asal. Sukses hanya setelah COMMIT.

## Penerimaan minimum perbaikan awal

- Creator A nonaktif atau credential A dihapus sebelum pengakuan pertama maupun setelah sebagian: Sistem tetap memproses jadwal perusahaan.
- Pembayaran 12.001 minor / 3 bulan tetap 4.000; 4.000; 4.001. Pengakuan berhenti setelah nilai habis; total tidak melampaui pembayaran.
- Admin B yang sah pada perusahaan sama dapat mengoreksi/Hapus tanpa assignment, termasuk dokumen yang pengakuannya sudah selesai.
- Koreksi 10.001 minor / 3 bulan memakai 3.333; 3.333; 3.335. Reversal/pengganti tetap atomik dan histori lama utuh. Hapus sah menetralkan saldo dan menghentikan jadwal; bukan refund.
- Periode tertutup menahan seluruh operasi terkait tanpa perubahan sebagian atau pemindahan tanggal. Jadwal lain tetap berjalan.
- Audit membedakan creator/editor manusia, eksekutor Sistem dan dasar dokumen/versi. Perusahaan lain tidak dapat mengakses atau mengeksekusi sumber tersebut.
- Uji fairness, konkurensi, replay, gangguan worker dan keterlihatan kegagalan pada fixture representatif ribuan jadwal. Tidak ada transaksi nyata, full CI tanpa perintah atau layanan baru.

Representasi principal Sistem dan jalur posting teknis harus direview sebelum implementasi. Jangan mencabut syarat pengguna aktif pada seluruh akses manusia, membypass RLS, meminjam identitas pegawai, atau mempercayai company GUC yang dapat dipalsukan pemanggil. Mesin jurnal kanonis tetap satu.

## Gerbang review untuk seluruh fitur

Setiap modul baru atau perubahan pada modul existing harus mencatat bukti untuk daftar berikut. Bagian yang tidak berlaku diberi alasan; jangan menandai selesai hanya dari review source.

- [ ] Kepemilikan dokumen, saldo dan jadwal terikat perusahaan, bukan pegawai.
- [ ] Identitas manusia historis dipertahankan; pembuat nonaktif tidak menahan operasi perusahaan yang sah.
- [ ] Tindakan manual baru memeriksa hak pelaksana saat ini. Eksekutor Sistem tidak dapat dipakai untuk login manusia atau tindakan manual arbitrer.
- [ ] Eksekusi otomatis memiliki identitas Sistem perusahaan dan sumber/versi/ordinal/perhitungan yang dapat ditelusuri, tanpa meminjam credential staf.
- [ ] Retry, restart, dua worker dan hasil COMMIT yang tidak diketahui tetap menghasilkan maksimal satu kejadian efektif.
- [ ] Gangguan sementara dicoba ulang secara terbatas; kegagalan yang perlu tindakan terlihat bersama alasannya. Tidak ada pengalihan satu per satu atau langkah manual tambahan untuk proses normal.
- [ ] Catch-up tidak melewati urutan, periode terkunci, tanggal efektif atau sisa nilai. Otomasi berhenti sesuai akhir jadwal atau nilai yang telah habis.
- [ ] Pencabutan hak manusia tidak menonaktifkan mesin perusahaan atau menggagalkan startup infrastruktur. Akses manusia yang dicabut tetap ditolak.
- [ ] Antrean banyak perusahaan dan ribuan jadwal diuji dengan batas kerja serta fairness; satu kegagalan tidak menahan seluruh antrean.
- [ ] Hasil direkonsiliasi ke jurnal kanonis; isolasi perusahaan, audit, backup/pemulihan dan rollback sesuai dampak perubahan teruji.

Daftar ini menjadi kriteria penerimaan, bukan fitur pengaturan tambahan bagi operator. Rincian otorisasi tetap dikerjakan dalam agenda Pengaturan. Status penerapan aktual dicatat per modul pada matriks audit; keberadaan standar ini tidak berarti seluruh implementasi existing sudah memenuhinya.

## Ketuntasan fase dan kelanjutan

Arahan tetap Pak Wahid, 5 Desember 2026: fase yang mengubah aplikasi belum selesai sebelum tes relevan lulus, perubahan dipush, dideploy ke target yang disetujui, dan rilis aktif exact terverifikasi. Laporan menyebut perubahan, bukti dan batas uji; audit tanpa perubahan tidak membutuhkan deploy kosong.

Atasi hambatan yang dapat dipulihkan dalam wewenang yang sudah diberikan tanpa konfirmasi rutin. Persetujuan wajib platform, gerbang rilis, isolasi dan batas data tetap berlaku. CI penuh hanya dengan perintah eksplisit untuk run tersebut; tes terarah mengikuti risiko perubahan.

Saat eksekusi terputus, simpan checkpoint dan status proses/permintaan yang belum pasti. Lanjutkan dari receipt ketika sambungan pulih; jangan mengulang posting, migrasi atau deploy yang hasilnya belum jelas. Kerjakan bagian aman yang independen saat satu gerbang tertahan. Tidak memindahkan sumber privat atau membuka infrastruktur baru sebagai jalan pintas tanpa wewenang.

## Pembersihan fixture setelah pengujian

Arahan Pak Wahid, 10 Desember 2026: fixture pengujian yang selesai langsung dihapus. Setelah seluruh pemakai suatu fixture selesai, hentikan proses milik pengujian, hapus database/container/data sementara yang dibuat untuknya, dan verifikasi tidak ada koneksi atau resource tertinggal. Jangan menumpuk fixture selesai sebagai cadangan kerja.

Simpan laporan hasil, log yang diperlukan, hash versi, serta bukti QA/audit yang unik. Salinan penuh data sintetis, arsip fisik duplikat dan cache yang dapat dibangun ulang tidak perlu dipertahankan setelah kegunaannya selesai. Ini tidak menghapus backup/rollback rilis yang masih wajib atau data usaha. Fixture yang masih dipakai QA, menjadi dependensi uji aktif, atau menyimpan hasil operasi yang belum pasti baru dibersihkan setelah kondisinya direkonsiliasi. Catat pemilik, resource/ID spesifik, hasil pembersihan dan pengecualian aktif; jangan menghapus resource proyek lain atau memakai perintah massal tanpa inventaris.
