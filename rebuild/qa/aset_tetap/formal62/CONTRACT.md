# Integrasi formal62 — rancangan operasional paket72

Owner schema/writer/rilis: root. Domain final fc9a03d diadopsi byte-identik 73 berkas pada012ef0a; bukti kandidat bukan kelulusan integrasi. KasBank/header fd1dc57 dan regresi71 sudah QA independen; tidak diulang kecuali delta.

- Delapan SQL kandidat tetap arsip privat terpin. Formal62 mengadopsinya sebagai implementasi internal, menambahkan wrapper publik A/B dengan daftar tertutup, registry/readiness successor atas0061, nonce kanonis dan sumber nomor jurnal. Tidak menerima fallbackLAMA bagi event aset baru atau membuka guard hanya dengan mengganti label.
- Semua root/child request dikunci7146071 dalam urutan hashtext tenant/key sebelum lock dokumen/acquisition. Own exact replay diperiksa sebelum penolakan global. Fresh root diperiksa terhadap receipt transaksi lama dan bank. Receipt finansial aset disisipkan setelah jurnal dan domain entry, dalam transaksi yang sama, supaya posting_draf kanonis reentrant tidak menolak reservasi sendiri. Tidak memakai bypassGUC/aktor masukan.
- Bridge KasBank62: shared request lock→own replay→fresh guards→existing account flow. Perilaku matching dan saldo tidak berubah. Common helper menolak request aset/bank milik transaksi lain; private helper tetap tanpa EXECUTE A/B.
- Profil akun eksplisit per aset, versi append-only: aset/uang muka/utang, beban/akumulasi opsional berpasangan, referensi, actor/waktu. Bukan seed kode akun atau kebijakan perusahaan. Koreksi profil sebelum riwayat finansial; sesudah digunakan ditahan jelas. Akun kontrol persediaan tidak boleh menjadi aset tetap/uang muka.
- Metode garis lurus/bulan penuh hanya kemampuan yang dipilih pengguna; umur/residu/start kosong sampai diisi. Tanpa penyusutan didukung. Review tanggal dan aktivasi mengikat objek serta alasan/ref, bukan klaim FinanceHMU menyetujui. Tidak ada auto-start saat penerimaan, Jeda, fiskal atau integrasiFlow. Sesudah aktivasi manual, worker Sistem wajib membukukan bulanan otomatis tanggal20bulanberjalan sesuai KEPUTUSAN-JADWAL.md; bukan klik posting manual bulanan.
- Pengakuan harus punya bukti penguasaan manual terverifikasi dan invoice. Hanya pokok tanpaPPN/biaya/bunga untuk irisan pertama. Tanggal tidak digeser. DP→pengakuan→alokasi→pelunasan memakai jurnal kanonis dan sumber terpisah; pelunasan tidak menambah aset/memulai penyusutan.
- Pembalik penyusutan penuh terminal pada tanggal asal terbuka, tail terlebih dahulu. Original tetap; pengganti/nominal revisi/lintas periode belum. Stop hanya menghentikan jadwal, NBV tetap, bukan disposalGL.
- Nomor aset otomatisAST-tahun-urut; jurnal tiap mesin DPA/AT/AAP/BAT/SUSUT mendapat nomor kanonis sendiri. Referensi pemasok dan nomor bank tetap makna asalnya.

Belum menjadi rilis: formalSQL, setup/rute operasional, native61→62, rollback/readiness, QA finansial end-to-end/UI, restore finalasset-inclusive dan exact targeted checks masih harus ditutup sebelum satu push/deploy72. Tanpa CI penuh/data nyata.

Kontrak manualposting prototipe telah digantikan arahan otomatisasi perusahaan; hanya inti hitung/jurnal/rekonsiliasi yang dipakai ulang. Aktivasi harus mengikat jadwalSistem yang nyata, plainplan tidak cukup.
