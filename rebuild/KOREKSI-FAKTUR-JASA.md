# Koreksi Faktur Jasa tanpa penerimaan

Live PR23, aplikasi7639d73, deploymenta4c9ced1 SUCCESS, schema0020. Baseline sebelumnya aplikasi1d73904, catatan ce1c727, schema0019. Peta fungsi tetap REGISTRI-FITUR.md; dokumen ini menjelaskan kontrak domain, bukan pemetaan Kledo kedua. Koreksi faktur berbeda dari koreksi satu penerimaan. Hapus serta transaksi sebagian/lunas menjadi irisan terpisah.

## Batas dan alur

Detail faktur → Koreksi faktur → satu formulir dengan dampak inline → Simpan koreksi. Batal, preview, cari, tambah/hapus baris tidak menulis dokumen atau jurnal. Tanpa JavaScript, Periksa dampak tetap di form yang sama. Tanggal transaksi tetap tanggal asal; jatuh tempo memakai DD-MM-YYYY di layar dan ISO di domain. Tidak ada draf atau halaman tinjau wajib.

Hanya versi terbit terkini yang sama sekali belum pernah mempunyai raw penerimaan pada seluruh rantai. Saldo efektif nol tidak cukup. Periode asal harus terbuka dan akun jurnal asal dapat diposting; jangan mengaktifkan master otomatis. Sebagian/lunas atau histori pembayaran tetap ditahan dengan alasan dan tautan riwayat pembayaran. Pelanggan, jasa/jumlah/harga, referensi, jatuh tempo dan instruksi PPN dapat diubah. Pemetaan akun mengikuti master yang dipilih. Perubahan nama/pemetaan piutang pelanggan pada master juga dapat ditinjau walau input dokumen lainnya tetap; master tersebut dikunci dan hash revisi/pemetaan harus sama dengan tinjauan.

## Bukti dan konsistensi

Migrasi0020 menambah lineage dan empat reservasi request immutable, FORCE RLS serta FK gabungan perusahaan. Koreksi membuat pembalik persis jurnal versi pendahulu dan faktur fisik pengganti memakai writer/kalkulator PPN0013 normal. Seluruhnya atomik. Tidak memperbarui atau menghapus faktur/jurnal asal. Nomor logis tetap nomor akar; nomor fisik baru hanya untuk audit. Koreksi kedua membalik versi2. Detail lama merupakan bukti historis dengan tautan versi terbaru. Duplikat dan koreksi penerimaan memakai nomor logis+versi yang sama untuk identitas pengguna.

Daftar/posisi/umur piutang memakai satu leaf. Kontrol GL menyertakan seluruh original+mirror+pengganti pada akun piutang snapshot masing-masing, serta peristiwa penerimaan bertanda0019. Karena semua versi memakai tanggal asal, laporan periode terbuka sejak tanggal tersebut mengikuti koreksi; waktu audit tetap waktu dibuat. Reader tetap memahami lineage saat flag tulis mati.

Lock: authority shared → konteks → semua REQUEST terurut → ROOT → DOC sumber/pengganti terurut → row sumber → periksa ulang fingerprint/raw receipt/master → tulis. Namespace induk/balik/simpan/posting diperiksa dua arah terhadap penulisan lain. Completed replay aktor/perusahaan/payload sama kembali tanpa posting ulang. Receipt dari tab versi lama ditolak setelah koreksi; tidak dialihkan diam-diam ke versi/pelanggan/akun baru.

Pratinjau hanya read_snapshot. HMAC mengikat sesi/aktor/perusahaan/root/source/key/revisi/fingerprint sumber/master/semua isian/catatan. Respons usang dibuang; perubahan input mengosongkan token dan menonaktifkan Simpan. Jumlah/harga mengikuti batas leksikal SQL sebelum kalkulasi, tanpa notasi eksponen. PPN dijeda menahan perubahan jika sumber ATAU usulan melibatkan pajak, termasuk menghapus baris sumber berpajak. Gagal Simpan mempertahankan isian; sumber terminal mempertahankan usulan yang terbaca dengan tautan latest, tanpa aksi posting lama.

## Gerbang uji dan rilis

Oracle sintetis PPN11%:1.110.000→1.332.000→777.000. Verifikasi snapshot sumber, mirror eksak, satu nomor logis, akun piutang yang berubah, cutoff, receipt setelah koreksi serta koreksi receipt0019, retry/race/master/otorisasi/periode dan rollback akhir. Identitysequence audit boleh memiliki gap pada rollback PostgreSQL; seluruh baris bisnis dan nomor faktur transaksional tetap harus rollback. QA browser independen390/1366 menguji satu Simpan, Batal, input salah, hapus-item saja, tanpaJS, respons usang dan pemulihan. Fresh19→20 dua kali tanpa repair dan restore20 diperiksa terpisah.

Reader20/flag `LAJUR_KOREKSI_FAKTUR_ENABLED=0` harus tayang dahulu pada Beta existing, lalu drain semua worker≤19. Backup internal/restore schema19 yang dikarantina sebelum migrasi20 sekali. Marker pada writer penerimaan membuat gate reader19 lama gagal; reader baru mensyaratkan metadata20 lengkap. Setelah migrasi, verifikasi dan pulihkan penulisan sebelum mengaktifkan flag1 melalui jalur resmi. Recovery setelah20: reader20/flag0 atau fix-forward; jangan rollbackreader≤19 atau menimpa aktivitas baru dengan backup lama. CI penuh tidak dijalankan tanpa perintah khusus pengguna. Push/deploy, backup/restore internal19, migrasi20 dan aktivasi sudah diverifikasi. Browser hosted detail→Koreksi→Batal diuji baca-saja; transaksi bisnis hosted dan fullCI belum diuji. Bukti rilis terperinci di CI-TERTUNDA.md.
