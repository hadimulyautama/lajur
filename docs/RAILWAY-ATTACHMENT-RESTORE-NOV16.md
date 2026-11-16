# Gerbang penyimpanan lampiran untuk staging Railway

**Status: tertahan.** Ini audit dan rancangan penerimaan, bukan adapter penyimpanan, alat backup, atau bukti Railway siap. Tidak ada koneksi ke PostgreSQL, penyedia penyimpanan, atau layanan luar pada audit ini. Startup hosted tetap fail-closed.

## Bentuk penyimpanan saat ini

- `lajur/local_files.py` menyimpan metadata dan relasi dokumen pada ledger, sedangkan bytes disimpan sebagai blob filesystem beralamat SHA-256 di bawah root lampiran perusahaan. Penambahan ulang memakai intent yang sama dapat mengembalikan identitas yang sama; blob yang sudah ada diperiksa hash-nya dan pembuatan memakai exclusive-create. Ini perilaku lokal, bukan jaminan object storage atau transaksi atomik database–berkas.
- `lajur/adjustment_uploads.py` menyimpan bytes bukti tertentu dalam ledger, bersama hash, ukuran, pemilik, dan intent. Backup blob filesystem saja tidak mencakup bentuk ini; backup ledger saja tidak mencakup seluruh lampiran filesystem.
- `CompanyConnection` saat ini menurunkan path file dari `storage_root` dan ID perusahaan. Keselamatan identitas perusahaan pada PostgreSQL hosted masih harus dibuktikan dengan koneksi, role dan policy sebenarnya; nama direktori atau hash saja bukan bukti otorisasi.

## Bukti yang sudah ada dan batasnya

`tests/test_local_files.py` memeriksa replay/deduplikasi dan pemisahan database/root dua perusahaan pada SQLite lokal. [Drill pemulihan aplikasi](APPLICATION-RECOVERY-DRILL-NOV15.md) memeriksa dua jenis lampiran serta peran/perusahaan pada fixture PostgreSQL terpisah. [Drill publisher](FIXTURE-PUBLISHER-RECOVERY-NOV16.md) memeriksa checksum, penolakan target lama/asing, staging tidak lengkap pada kegagalan tertentu, dan restore dua lampiran sintetis; sumbernya arsip `97a1fa9`, bukan kandidat hosted `dc12d05`. Hasil tersebut tidak membuktikan Railway, object storage, seluruh penulis, atau backup online yang konsisten. Audit ini tidak mengulang drill tersebut.

## Kontrak yang harus dibuktikan sebelum staging

1. Pilih dan implementasikan penyimpanan persisten yang cocok dengan lifecycle service; verifikasi perilaku restart/redeploy pada penyedia yang benar. Jangan mengandalkan filesystem container sementara. Backend, konfigurasi, biaya, hak akses dan retensi belum dipilih.
2. Simpan dan ambil setiap objek dalam ruang perusahaan yang ditentukan otorisasi server. Metadata ledger harus menunjuk objek versi yang tepat, termasuk ukuran dan digest; nama file yang sama di perusahaan berbeda tidak boleh menukar dokumen atau isinya. Idempotensi harus memakai intent dan identitas perusahaan, dan payload yang berubah untuk intent yang sama harus menghasilkan konflik yang jelas. Periksa kegagalan antara penulisan blob dan commit metadata, termasuk orphan, retry dan konkurensi, tanpa menimpa objek yang sudah terikat.
3. Backup perlu titik pemulihan yang mengikat snapshot ledger dan versi seluruh objek yang direferensikan. Jika penulis tidak dapat dihentikan atau versi objek yang tepat tak dapat dibuktikan, tahan hasil sebagai incomplete. Simpan manifest identitas perusahaan/dokumen, cakupan, ukuran dan checksum, tanpa kunci atau kredensial. Checksum saja tidak membuktikan asal ataupun kelengkapan.
4. Restore hanya ke database dan namespace penyimpanan baru yang teridentifikasi, tidak menimpa target yang ada. Verifikasi seluruh relasi, isi/digest dan akses peran sah melalui aplikasi, termasuk dua perusahaan dan satu nama file sama dengan isi berbeda; verifikasi data ledger, bytes yang disimpan dalam ledger dan blob eksternal. Kunci sintetis untuk uji dipisahkan dari rancangan dan penjagaan kunci bisnis.
5. Buktikan retry restore tidak menggandakan relasi atau menimpa target, dan kegagalan menengah tidak menerbitkan status lengkap. Kemudian uji pemulihan pada target penyedia yang benar, termasuk redeploy, dan tentukan prosedur operasi/rollback sebelum memberi akses ke data bisnis.

## Langkah berikut

Rancang adapter dan mekanisme snapshot untuk backend persisten yang dipilih, lalu uji dengan fixture sintetis privat dan penyedia yang diizinkan. Database hosted, trust HTTPS/proxy, storage/restore dan pengelolaan kunci tetap gerbang terpisah; tidak ada alasan untuk membuka startup berdasarkan audit ini. Pemeriksaan proses lokal dibatasi lingkungan (`ps` ditolak), sehingga tidak ada klaim bahwa suatu cluster fixture sedang aktif atau tidak aktif. Jangan gunakan demo atau database pengguna sebagai fixture.

## Kandidat volume dan validasi path

Dokumentasi [Railway Volumes](https://docs.railway.com/volumes/reference) menyatakan volume bertahan melewati deployment/restart, satu volume per service, replika tidak didukung untuk service bervolume, dan redeploy dapat menimbulkan jeda. [Dokumentasi backup](https://docs.railway.com/volumes/backups) menjelaskan backup per volume dan restore dalam project serta environment yang sama. Tidak ada jaminan dari itu bahwa snapshot volume lampiran dan PostgreSQL merupakan satu titik konsisten.

`django_runtime/hosted_volume_candidate_nov16.py` membatasi usulan string path pada mount tetap `/data/lajur-staging`, subpath perusahaan UUID kanonis, dan target restore terpisah dengan UUID operasi dan perusahaan. Satu tes in-memory menerima dua usulan terpisah dan menolak path sementara, path berbeda, perusahaan silang dan target ambigu. Parser ini tidak mengakses filesystem, memverifikasi mount nyata atau symlink, memeriksa otorisasi perusahaan/identitas database, membuktikan target kosong, mengerjakan backup/restore, atau terhubung ke aplikasi. Nilai path yang diterima bukan bukti bahwa ada volume Railway; penggunaan tetap ditahan. Bukti runtime, sinkronisasi ledger–lampiran, identitas target, recovery dan uji lintas perusahaan tetap wajib.
