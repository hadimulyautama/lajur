# Persiapan QA independen Biaya69 — belum menjalankan fixture

Pemilik QA `qa_penjualan_utuh`; root tetap pemilik integrasi, migrasi, fixture dan rilis. Inventaris ini baca-saja terhadap source/backup; tidak menjalankan database, Docker, browser, tes/CI, Beta atau akun Kledo. Source yang terlihat saat mulai: branch `fitur/biaya-ux-des7`, HEAD `c7a2e97b0558cb5929f29ac9bee7f1df8d5c81a8`, dengan delta list/form/interaksi/tampilan yang sedang dikerjakan. Belum ada file0057 saat inspeksi; kasus AP kemudian lunas harus menunggu kontrak dan source57 final, bukan dianggap sudah tersedia.

## Satu fixture yang disarankan

Gunakan **satu clone baru milik root** dari backup sintetis yang sudah diverifikasi, bukan memulai/reset/reseed container247d yang telah dihapus. A/B dan identity, OID, RLS, ACL, data contoh, hash bukti serta kredensial sintetis privat tetap dipertahankan melalui salinan backup; tidak menambahkan hak lewat QA.

Sumber tersedia:

- Runtime lama: `/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-penjualan-utuh-runtime`.
- Backup immutable: `entry56/247d60437435/recovery21-75c7ef3c1867/basebackup` dengan `PG_VERSION=18` dan `backup_manifest` SHA`197dab295f5bc2614077201dfca2eb39aed6a4a323cd322c9d131602d477ff4a`.
- Receipt `recovery21-75c7ef3c1867/report.json`: PASS_PHYSICAL_RECOVERY21, clone lama removed,137tabel/struktur/ACL/sequence/ledger/cost/tenant/OID parity. Image native arm64 PG18.7 `sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8`.
- Contoh prosedur salin read-onlybackup→tmpfs: `entry56_recovery21.py` baris399dst. Jangan menjalankannya verbatim: skrip itu mensyaratkan source container lama yang kini sudah ditutup.
- Contoh TLS/transport asli: `start_entry56_tls21.py` dan `entry56_app21.py`. Jangan jalankan bootstrap21: ia membuat ulang seed dan ACL; clone tidak membutuhkannya.

Path baru yang diusulkan, **belum dibuat/dijalankan**: `/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-biaya69-runtime/biaya69/<run-id>/`. Satu container berlabel owner/root/run-id, salinan PGDATA baru tmpfs, max_connections24/shared_buffers32MB. Backup mounted read-only. Hanya port DB acak127.0.0.1 yang diperlukan app lokal; tidak memakai port/volume/soket instance lain. Sertifikat fixture baru dengan SAN synthetic domain dan verify-full; jangan melemahkan TLS atau memakai sertifikat lama satu-hari yang mungkin kedaluwarsa. Bootstrap autentikasi bukan mock: login form→CSRF asli→pilih perusahaan→principalA/B, identity hanya konteks yang memang diizinkan. Workers/catch-up nonaktif.

Urutan sebelum GO root:

1. Root mengecek cleanup68 dan tidak ada operasi lama ambigu, ruang tmpfs/disk serta source backup digest. Clone baru tidak mengubah backup asli.
2. Capture clone sebelum upgrade: katalog, function hashes, marker, RLS/ACL, ledger, stok dan originaljournalhash. Backup adalah snapshot historis56; jangan menyatakan identik dengan live68 atau kandidat69 tanpa membandingkan hash. Rekonsiliasi delta source/katalog yang datang sesudah backup melalui prosedur owner yang sah.
3. Root memasang hanya migrasi57/frozen successor yang telah direview serta menyelaraskan pins/gate dengan source kandidat69 exact. Capture hash runtime dan privilege diff; tidak ada GRANT ad hoc QA atau fallback owner.
4. Satu immutable app copy dari kandidat final, manifest, target fixture, dan factory transport scoped. Gunakan actual app health/gate/signout dan genuineA/B terlebih dahulu; tidak menonaktifkan gate supaya UI lolos.
5. Root menyerahkan fixture aktif dan kontrak57. QA menjalankan kasus berurutan dengan key/receipt tahan lama, stop first failure tanpa retry Save yang hasilnya tidak pasti. Hanya dokumen69 baru yang boleh diubah/dihapus. Fixture tetap milik root untuk recovery/rehearsal kemudian cleanup.

Observer: genuineA/B READ ONLY untuk ledger/saldo/riwayat/audit/canonical item anchors; administrative READ ONLY hanya digest tabel/sequence/katalog, tidak memanggil financial API. Baseline fresh sebelum tiap kasus; immutablejournalhash dijaga. UI membaca detail terkini dari daftar biasa; tidak lewat route tersembunyi untuk menghindari aksi yang tidak tersedia.

## Data pembanding dan urutan kasus

Semua nominal berikut rupiah; API/jurnal memakai integer sen. Master sintetis A/B: dua penerima aktif, bank1131/1132, beban5600 serta akun beban kedua yang sah dari master, utang2100, PPN masukan1291 dan versi PPN pembelian11% yang berlaku pada tanggal uji. Backup lama mempunyai tax jual dan bank; ketersediaan tax beli/penerima/akun kedua perlu inventaris clone sesudah GO. Master yang kurang disiapkan secara eksplisit melalui jalur fixture sah; tidak memakai source kontak acak atau menyalin data nyata.

| Kasus | Langkah entry point dan oracle | Status |
|---|---|---|
| Tambah bayar langsung | Daftar→Tambah Biaya, dua item penerima/bank berbeda; Simpan sekali tanpa draf wajib. Detail nomor otomatis/status/item benar;Drbeban/PPN=Crbank, satu posting. | PREPARED |
| Tiga item campuran + pajak | A100.000 belum termasuk11%, PPNmasukan, bank1→111.000. B111.000 termasuk11%, PPNmenjadi beban, bank2. C200.000 tanpaPPN/BayarNanti. Total422.000, cash222.000, utang200.000;Drbeban411.000+Dr1291 11.000,Crbank1 111.000+Crbank2 111.000+Cr2100 200.000. Penerima/tag per item berbeda. | PREPARED oracle independen |
| Batal baru/mengubah/pembayaran | Isi lengkap termasuk tambah/salin/hapus baris, pajak dan rekening; Batal/pindah tanpa perubahan digest bisnis, nomor/audit/jurnal. Isi gagal tetap ada, tidak tersimpan implisit. | PREPARED |
| Bayar Nanti dan preview bayar | Item200.000 terutang; pilih bank/nominal50.000→tampilkan sisa150.000 sebelum Save; bayar sekaliDrAP50.000/Crbank50.000, tidak menambah beban/PPN. Nominal/rekening invalid tidak menulis. | PREPARED; label/preview final tunggu owner |
| Ubah biaya seluruhnya langsung | A100.000+PPN11.000 bank1, B50.000 tanpaPPN bank2. Ubah A menjadi120.000+13.200 dan pindah bank2 bila diizinkan: delta expense+20.000/VAT+2.200, bank1+111.000/bank2−133.200; B tetap. Jurnal asal immutable; koreksi atomik dan satu Save. | PREPARED |
| Floor pembayaran per item | AP A111.000/B111.000, bayar30.000 hanya A. Ubah A20.000/B111.000 ditolak; tidak menggeser alokasi ke B, tidak jurnal koreksi, saldo/digest tetap. Ubah sah A≥30.000 diuji tersendiri. | PREPARED wajib |
| AP kemudian lunas57 | AP111.000 dilunasi111.000 lalu Ubah nominal/akun. Dana dan anchor pembayaran tetap; nominal di bawah paid ditolak; kenaikan121.000 menghasilkan sisa10.000 bila kontrak57 menyetujuinya. Penerima/akun utang/identitas pembayaran tidak dipindah diam-diam. | CONTRACT PENDING57, bukan PASS |
| Detail/status/riwayat | Buka nomor daftar→detail tepat; Draf/Belum/Sebagian/Lunas/Dihapus dan versi lama dibedakan. Ubah/Hapus/Duplikat/Bayar hanya keadaan sah; alasan jelas saat tertahan. Jurnal terhubung dan nomor tampil, waktuDD-MM/WIB. | PREPARED |
| Duplikat | Detail→Duplikat membuka form baru pra-isi, identitas/nomor/status/bayar/jurnal tidak diwariskan. Batal no-write; bila Save dilakukan hanya root69 baru. | PREPARED |
| Hapus | Awali dokumen69 tanpa payment dependency; konfirmasi dampak+Batal no-write, Hapus satu kali pembalik sah, biaya/utang/kas sesuai keadaan tanpa menghapus jurnal asal. Dokumen berbayar mengikuti kontrak57/18 yang direview; jangan menebak penghapusan pembayaran. | PREPARED, guard terbayar perlu kontrak |
| Filter dan paginasi | Status,penerima,tanggal,q,sort berkombinasi; minimal11 dokumen69 untuk10perpage+1lookahead. Cocokkan nominal/jumlah dan tenant. Pilihan10/20/50/100 benar dikirim dan LIMIT page+1, bukan mengunduh semua. HP append halaman berikut tanpa duplikasi dan mempertahankan filter. | PREPARED; bukan benchmark |
| Tax switch/timeout | Pajakmasukan→tanpapajak→termasuk/eksklusif; nilai yang aktif sesuai pilihan, respons usang diabaikan. Delay/abort hanya preview/render: timeout jelas, input/fokus/scroll tetap, Retry preview aman. Tidak sengaja menghambat Save lalu mengulang write. | PREPARED |
| UX1366/390 terang/gelap | Kerangka/filter tampil sebelum data, empty/loading/error/retry, label/keyboard/Enter, tabel lebar, tindakan44pxheight, tidak overflow, kontras. Minimal satu entry/detail/save/cancel per ukuran; screenshot state sama per tema tanpa memposting ulang untuk screenshot. | PREPARED |
| Replay/race/isolation/cutoff | Key sama replay satu transaksi; payload berubah ditolak. Beda key bersamaan tidak melampaui sisa/floor. B/identity tidak membaca/mengubahA; company switch menolak respons usang. Periode terkunci/fault rollback tak menulis sebagian; jurnal lama utuh. | PREPARED native/HTTP sesuai handoff |

Cakupan ini tidak mengulang Sales68, tidak menuntut CI penuh, dan tidak memakai rekening atau transaksi Beta. Pending paling awal: **freeze source57/pins dan GO root untuk satu clone baru**. Belum ada klaim PASS runtime/browser/migrasi69.

## Clone baru siap — pelaksanaan GO root

Tahap inventaris di atas dilanjutkan setelah root memberikan GO khusus **satu clone/initTLS/baseline56 baca-saja**, tanpa migrasi57 atau entry. Hasil `PASS_NEW_CLONE_TLS_READONLY_BASELINE56_READY_FOR_ROOT_HANDOFF`.

- Runtime baru `/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-biaya69-runtime`, pointer privat `BIAYA69-CLONE-ACTIVE.json`; root menerima target dan sumber kredensial sintetis secara path privat, tidak dicetak.
- Receipt `biaya69/b6d981b9d38c/report.json`, manifest `SOURCE-MANIFEST.json`, checksum seluruhfungsi `function-body-hashes56.json`, capture `baseline-full56.json`/`baseline-tenant56.json`, dan hasil `identity-metadata56.json`.
- Container baru `lajur-biaya69-tls-b6d981b9d38c`, label owner=root/run=b6d981b9d38c; tmpfsPGDATA maksimum768MB, sharedbuffers32MB, maxconnections24. Host binding hanya127.0.0.1:63024, DB`sales56_fixture`, TLSverify-full dengan sertifikat baruSAN`biaya69-fixture.railway.internal`.
- `pg_verifybackup` terhadap backup read-only lulus sebelum restore. Capture137tabel, RLS/ACL/struktur/sequence,ledger/jurnal/cost,registry dan roleOID/systemidentifier identik dengan backup; tidak mengubah sourcebackup, tidak menjalankan ulang bootstrap/seed/ACL lama.
- GenuineprincipalA/B membaca tenant masing-masing dan penolakan password salah terbukti. Identity hanya metadatazeroarg56 yang memang tersedia. Semua koneksi pemeriksaan ditutup; container diserahkan aktif kepada root, tidak dihapus oleh QA.

Belum ada migrasi57, Save/entry, browser, CI atau Beta. Belum ada factory/pinsaplikasi69 yang dipasang. Clone adalah baselinehistoris56 yang terbukti, bukan klaim currentlive68/69; migrasi serta rekonsiliasi marker57 tetap tahap pemilik integrasi. Tidak memulai tes mandiri atau seed tambahan setelah handoff.
