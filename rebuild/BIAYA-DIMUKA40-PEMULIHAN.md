# Pemulihan penanggung jawab Biaya Dibayar di Muka — 58 / skema0040

Dokumen ini merekam kontrak kandidat yang diuji pada `4c244ce24f09a7936fedb9c8074d8853929131b3`, di atas Beta57 `c9604492a1312e89ac38ac722ad3cdff28f49034` / skema0039. Status deployment harus dibuktikan melalui PR dan readback Railway; hasil fixture bukan bukti transaksi hosted. [QA dan batas bukti](BIAYA-DIMUKA40-QA.md), [manifest bukti](bukti-pemulihan40.json).

## Perilaku pengguna

Dari **Biaya Dibayar di Muka → detail jadwal berstatus Akses dijeda → Alihkan penanggung jawab**, admin aktif memilih admin existing yang sah pada perusahaan yang sama dan mengisi alasan. Tidak ada sidebar atau pembayaran baru.

Konteks nomor, referensi, perusahaan dan pemilik sekarang tampil sebelum isian. Pilihan target dimulai kosong. Ringkasan sebelum satu **Simpan pengalihan** menunjukkan pemilik lama→baru, alasan, nilai, beban, sisa aset, serta ordinal/tanggal berikut yang tetap. Batal kembali ke detail tanpa menulis. Setelah COMMIT, detail menunjukkan pemilik efektif dan riwayat pengalihan; pencatat jurnal lama tetap ditampilkan sebagai pencatat lama.

Pengalihan hanya tersedia bila masih ada kejadian berikut dan pemilik efektif tidak lagi sah. Pemilik lama masih berhak, dokumen selesai/dihapus, perusahaan tidak aktif atau target tidak sah ditolak. Tidak menciptakan pengguna, role, grant atau kredensial untuk mengisi pilihan. Tanpa target yang sah, jadwal tetap tertahan; tidak ada fallback ke identity atau perusahaan lain.

Tindakan administratif ini tidak mengubah pembayaran, jurnal, draf, nomor, akun, nilai, tanggal, versi finansial, himpunan pengakuan, ordinal berikut, failure receipt atau cooldown. Pengakuan dapat dilanjutkan dari tanggal tertua yang tertahan, hanya bila akun, periode, hak dan worker memenuhi syarat. Pengalihan tidak membuka periode atau menjanjikan posting langsung.

## Pemilik efektif dan audit

Fakta `penugasan_biaya_dimuka` append-only terikat perusahaan, akar dan versi finansial; menyimpan revisi/pendahulu, basis, actor pengalih, pemilik lama/baru dengan name/OID, alasan, request dan waktu. Fakta historis tidak diikat pada role yang harus tetap aktif selamanya. FK perusahaan/akar/versi dan deferred guard menjaga konsistensi baru pada COMMIT.

Pemilik efektif adalah assignment terakhir versi aktif, atau actor versi finansial bila assignment versi itu belum ada. Receipt pengakuan baru mengikat UUID assignment yang mengotorisasi dispatch. Snapshot, receipt, nomor dan actor jurnal lama tidak diubah.

Sesudah pernah dialihkan, seluruh Ubah/Hapus berikutnya wajib dilakukan oleh pemilik efektif yang masih sah dengan user/name/OID tepat. Helper privat `pernah_dialihkan40` membaca histori lintas versi. Ini juga berlaku setelah koreksi sebelum pengakuan: versi2/3 dapat memiliki assignmentNULL, tetapi pemilik tidak boleh kembali diam-diam ke admin lain. Dokumen legacy yang sama sekali belum pernah dialihkan mempertahankan aturan39. Koreksi finansial tetap memakai pembalik/pengganti kanonis, bukan menulis ulang jurnal.

## Otorisasi dan konkurensi

Pelaksana dan target adalah admin aktif perusahaan yang sama. Target harus mempunyai principal existing dengan OID tepat, LOGIN, bukan superuser/BYPASSRLS, CONNECT/USAGE serta hak registry/due/run. Pilihan server juga memerlukan transport yang dikonfigurasi; keberadaan konfigurasi bukan bukti password masih berlaku. Gagal autentikasi tetap fail-closed.

Urutan lock: shared authority771, kemudian root38. Periksa ulang konteks, target, pemilik lama masih tidak sah, versi finansial, assignment dan basis pengakuan di bawah lock. Dua pengalihan dari basis sama hanya mempunyai satu pemenang. Perubahan otoritas aplikasi memakai lock771; `ALTER ROLE`/DROP-recreate oleh administrator DDL di luar jalur tersebut tidak diserialisasi. Tidak ada lock katalog atau perubahan privilege global.

Pratinjau/HMAC mengikat actor/perusahaan, versi finansial, assignment, target, alasan dan himpunan pengakuan. A→B→A tetap mempunyai generasi berbeda walaupun tuple akhir sama. Tiket worker membawa assignment hasil seleksi ke writer; tokenNULL adalah generasi default, bukan permintaan memakai generasi terbaru. Parser menolak field hilang/kosong/rusak. Antrean legacy38 menyaring assignment sebelumLIMIT; worker40 tetap membaca owner efektif walaupun tombol alih dimatikan.

Kunci jurnal/pengakuan tetap versi finansial+ordinal; owner tidak ditambahkan ke identitas. Replay request/isi/basis tepat mengembalikan receipt lama tanpa assignment baru atau mengembalikan pemilik sebelumnya. Request pengalihan memakai namespace tindakan/tabelnya, bukan namespace global semua mesin transaksi. Replay tidak melewati konteks pengguna yang sudah dicabut.

## Gagal dan pemulihan

Sukses dikirim setelah transaksi COMMIT. Perubahan hak/target/basis menolak Simpan sambil mempertahankan isian yang masih sah. Hasil COMMIT yang belum pasti mengunci intent dan menawarkan pemeriksaan receipt; tidak membuat key baru atau melakukan POST otomatis.

Skema0040 menambah satu tabel assignment dan dua kolom nullable, tanpa backfill. Pembandingan migrasi hanya memproyeksikan `basis_penugasan` pada Biaya Dimuka dan `penugasan_id` pada pengakuan; keduanya wajibNULL. `basis_pengakuan` lama tetap dihitung. Backup/restore dan snapshot hasil tetap seluruh kolom, termasuk OID mentah.

Rollout: reader40 dengan lima flag pemeliharaan mati, drain reader lama, backup dan restore karantina terverifikasi, installer0040 exact, readback, lalu aktivasi. Rollback minimum reader40 dengan tombol/worker dijeda bila perlu; tidak menurunkan skema atau memakai reader39 setelah assignment dipakai. Tidak menghapus histori. Operator mempunyai lease/fence berjejak, intent unik, deadline, rescue milik nonce dan readback baca-saja untuk hasil UNKNOWN; jangan mengulang bootstrap yang hasilnya belum pasti.

## Oracle utama

Angka berikut dalam minor. Pembayaran12.001 untuk tiga bulan menghasilkan4.000;4.000;4.001. Pengalihan sendiri mempertahankan bank−12.001/aset12.001/beban0. Setelah ordinal pertama, aset8.001/beban4.000; pemilik baru melanjutkan ordinal2, bukan memulai pembayaran lagi.

Alur UI n0: pembayaran12.001 → alihB → koreksi10.001 → koreksi9.001 → pengakuan3.000 → Hapus. Saldo akhir nol per akun dan tanggal efektif; delapan jurnal tepat, seluruh fakta sebelumnya tetap. Koreksi9.001/3 memiliki residu3.000;3.000;3.001; bukti native delta menjalankan ordinal pertama, bukan ketiga. Kasus residu akhir12.001 diwarisi bukti fungsi yang tidak berubah dengan pin lama dinyatakan terpisah.
