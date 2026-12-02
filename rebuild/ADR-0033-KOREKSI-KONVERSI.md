# ADR-0033: Ubah dan Hapus Konversi Produk

Status: Usulan, menunggu review dan QA exact kandidat.
Tanggal: 2 Desember 2026 (Asia/Jakarta).
Pemilik implementasi: root. Akuntansi, PostgreSQL dan QA meninjau terpisah.

## Konteks
Baseline aplikasi Beta #42 adalah 4791eca65f1982c119dd9084499aeb260ab9f437, schema0032. Riwayat Konversi belum mempunyai Ubah/Hapus. Pengguna mewajibkan kedua aksi pada fitur transaksi. Kandidat koneksi d6883ab tetap terpisah dan tidak termasuk rilis ini. Tidak ada CI penuh yang diotorisasi.

## Keputusan yang diusulkan
Satu operasi immutable membatalkan efek stok, sumber biaya dan jurnal leaf Konversi. Ubah menambahkan Konversi pengganti dalam transaksi yang sama; Hapus meninggalkan efek net nol dan status Dihapus. Tidak menghapus fakta historis. Inti balik_jurnal_berjejak dan _rencana_balik_biaya29 digunakan kembali; adapter modul menyediakan dokumen fisik inverse dan bukti lengkap.

Tanggal, gudang, produk utama dan versi formula sumber tetap. Pemakaian bahan, jumlah hasil, biaya produksi aktual, hasil samping, alokasi eksplisit dan referensi dapat dikoreksi bila aman. Formula yang sudah berubah memerlukan penanganan khusus; tidak diganti diam-diam. Setiap pasangan lama dan baru wajib bebas aktivitas setelah sumber, periode asal terbuka dan akun jurnal lama dapat diposting. Sumber lama yang sudah dikoreksi/dihapus tidak boleh menjadi leaf aktif lagi. Uji dua Ubah lalu Hapus wajib menggunakan leaf terbaru.

Pratinjau pengganti menggunakan prefix sebelum sumber untuk memulihkan keadaan virtual. Perbandingan dampak mengabaikan hanya metadata penghitung kejadian/ordinal/tanggal terakhir di objek saldo; jumlah/nilai, sumber finansial, snapshot master, periode dan kebijakan tetap dibandingkan. Setelah inverse dicatat, pengganti dihitung ulang di bawah lock sebelum posting. Snapshot normal yang tersimpan tetap lengkap.

## Alternatif dan konsekuensi
Overwrite akan merusak jejak biaya/jurnal dan ditolak. Membalik melalui parameter leg pada writer lama tidak cukup: generator dan proof lama hanya mengenal forward Konversi. Adapter inverse baru diperlukan. Pembukaan koreksi dengan aktivitas lanjutan akan memerlukan perhitungan ulang rantai biaya; ditahan pada irisan ini dengan alasan terlihat. Tidak ada kebijakan valuasi baru, lot fisik atau integrasi PadiFlow.

## Gerbang
- [ ] Review akuntansi/DB dan oracle independen.
- [ ] UI/UX, QA browser desktop/390 dan Batal tanpa tulis.
- [ ] PostgreSQL: FIFO/AVERAGE, multi-hasil/self/rework, net-jurnal-nol, replay/race/rollback/isolasi/periode.
- [ ] Instalasi/restore/rollback dan reader exact schema0032→0033, tanpa full CI.
- [ ] Push/targeted checks/rilis Beta resmi hanya setelah bukti lengkap; belum tayang.
