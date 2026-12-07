# Keputusan jadwal penyusutan — Pak Wahid, 7 Desember 2026

Keputusan langsung pada chat implementasi:

1. Hanya tanggal mulai dan aktivasi yang dilakukan manusia. Sesudah aktif, jurnal bulanan otomatis atas nama Sistem perusahaan. Tidak perlu klik posting atau review bulanan; kedatangan/pembayaran tidak mengaktifkan sendiri. Tidak ada Jeda.
2. Eksekusi setiap tanggal **20**. Jawaban eksplisit contoh: **penyusutan Februari, jurnal bertanggal20Februari**. Jadi bulan berjalan, bukan bulan sebelumnya/akhir bulan.
3. Arahan berikutnya: **“catat dulu nanti bisa diatur di setting”**. Agenda Pengaturan mencakup hari eksekusi/pembukuan ini. Implementasi menyimpan versi aturan dan hari pada jadwal/snapshot, sehingga perubahan pengaturan nanti tidak menulis ulang jurnal historis atau mengubah jadwal aktif diam-diam.

Batas keputusan: aktivasi terlambat yang menimbulkan periode sebelum aktivasi belum mendapat persetujuan catch-up. Jangan menyamakan instruksi tanggal20 dengan izin membukukan seluruh bulan lampau. Kasus itu harus terlihat tertahan/ditinjau sekali; bukan syarat review bulanan normal. Gangguan worker setelah jadwal sudah aktif tidak boleh melewatkan urutan, menggeser tanggal jurnal atau menggandakan jurnal.

Sumber referensi baca-saja: FAQ resmi Kledo https://kledo.com/detail-faq/bagaimana-cara-melakukan-penyusutan-aset-tetap/ menyebut prosesotomatis tanggal1, tetapi keputusan20bulanberjalan di atas adalah tambahan pengguna Lajur. Referensi itu tidak menetapkan tanggal jurnal atau kebijakan catch-up HMU.

Status saat keputusan dicatat: transport runner Sistem62 sudah14unitmurniPASS, tetapi workerSQL/startup/integrasi belum lulus. Jangan menyebut otomatisasi sudah bekerja atau tayang sebelum bukti aktual. Beta tetap71, tidak ada push/deploy parsial72.
