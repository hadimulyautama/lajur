# Rilis Lajur Beta #131 — RELEASED

[Buka Beranda](https://lajur-beta-lajur-pg187-build-qa.up.railway.app/beranda) · [PR #131](https://github.com/hadimulyautama/lajur/pull/131)

Commit aktif `49eda03414f1db2ba9365f86513ead0f6b2eef83`; kandidat teruji `e0e415dbb9d0d6d8ae9f01e17997821a6796dd99`. Tree merge `2d9f30b3a3ef1acdbfaff0363cf13582e872b5e0` identik dengan tree kandidat. Railway deployment `8c9adc4d-e52c-4ac6-bebc-aa9440cbbaff` SUCCESS, 1/1 online, health HTTPS200, tanpa staged/pending work atau peringatan aktif pada readback.

## Ruang lingkup
Beranda revisi02 menampilkan saldo buku dan pergerakan dari snapshot Arus Kas kanonis. Total faktur/jatuh tempo/draf tanpa sumber agregat lengkap tetap “Belum tersedia”. Jurnal Umum diperjelas untuk desktop/kartu HP; alurnya tetap melalui Laporan dan Jurnal Manual tetap tersedia. Pengaturan memiliki halaman kosong yang informatif, tanpa input/aksi palsu. Kedua menu baru bisa dibuka dari sidebar/drawer.

Login, pemilihan perusahaan, sesi30 hari, izin, writer finansial, stok, SQL/API bisnis, dependensi dan skema76 tidak berubah. Pengajuan satu anchor Beranda diterima melalui jalur resmi setelah pembuktian delta30 byte. Perubahan root header opsional yang ditolak tidak diterapkan atau dialihkan.

## Bukti kandidat dan rilis
- [Required targeted checks49987345429](https://github.com/hadimulyautama/lajur/actions/runs/49987345429):125 unit terpilih dan pemeriksaan presentasi penjualan PASS.
- [Native palette49987338472](https://github.com/hadimulyautama/lajur/actions/runs/49987338472):8 profil1366/768/360/390 terang/gelap PASS; minimum kontras teks pada permukaan datar5,70:1 terang dan7,61:1 gelap. Tidak ada overflow/error browser; cleanup PASS.
- Bukti yang masih cocok dipakai ulang secara eksplisit:40 kasus konten/alur gabungan,6 komponen Dashboard,31 model+6 entry,16 toolbar/menu, dan bukti Jurnal sebelumnya. Run keseluruhan yang dahulu gagal tetap gagal; hanya subset selesai yang terbukti dipakai ulang.31 aset frontend sama; dua aset Dashboard dibangun ulang untuk palet, dan nama aset teruji cocok pada live.
- [Review resmi commit final](https://github.com/hadimulyautama/lajur/pull/131#issuecomment-7796722303):completed, has_any_findings=false, has_unresolved_findings=false. Seluruh temuan ditangani dengan bukti; tidak mengubah kontrol untuk melewati review.
- Smoke baca-saja setelah login dengan sesi existing: Beranda mounted/saldo siap, Pengaturan satu keadaan kosong, Laporan→Jurnal Umum→detail→Kembali, Manual tetap, tidak ada duplikat Jurnal Umum sidebar. Live desktop Chrome; HP melalui fixture Chromium, bukan klaim Safari live.
- Empat startup worker (aset, prepaid, biaya berulang, jurnal berulang) menyelesaikan scan tanpa timeout/kegagalan, selected/committed0. Ini bukti scan, bukan bukti posting positif saat jatuh tempo.

## Kebersihan dan batas
Server, konteks browser, dist terbangkit, kontainer sementara dan venv native ditutup/dibersihkan. Tidak membuat fixture database lokal/hosted dan tidak menulis transaksi Beta untuk QA. Dua arsip bukti sintetis disimpan privat di Library sebelum kedaluwarsa:
- libfile_fde3_f-131af65ad954819191469e35d4f6acf0_97f143682cdc8191895645f28a6c24f3, SHA256 18b273aa7a746f44f0b58dfdcda6dd3ffed0b89ff3eb60c61330a421c1ed6e41
- libfile_fde3_f-b2f1bdc78ac081919cfc44a7f61ea4c0_97f143682cdc8191895645f28a6c24f3, SHA256 e48eeac85e5fc8168f6503d3d509ba343291ded538ac74daa94993738d46ad19

CI penuh tidak dijalankan. Fixture identitas/DTO bukan bukti posting finansial atau autentikasi PostgreSQL. Tidak ada uji beban hosted atau klaim kapasitas/latensi baru. Pemulihan yang disiapkan adalah pin aplikasi+aset #130, tanpa restore database; tidak dieksekusi di Beta.

## Readback CI payung #101 — terpisah, tetap belum hijau
Pembaruan cabang rilis otomatis menyinkronkan PR lama#101 terhadap base4a68bf6, bukan delta#131 terhadap#130.25 workflow terminal:21 skipped,1 success,3 failure; tidak ada yang aktif. Kegagalannya tetap tercatat, tidak diulang/dinonaktifkan/dinyatakan lulus:
- [Worker profile49988051105](https://github.com/hadimulyautama/lajur/actions/runs/49988051105):guard mengharuskan tepat lima path lama tetapi menerima seluruh akumulasi perubahan cabang. Profil tidak dijalankan; unggahan gagal lanjutan karena output tidak dibuat.
- [Umbrella targeted49988051107](https://github.com/hadimulyautama/lajur/actions/runs/49988051107):tiga galat test_metadata_catalogue111, “Incomplete public catalogue probe set”; perlu tindak lanjut kontrak fixture. File validator/fixture tersebut tidak diubah oleh paket UI; baseline tidak dijalankan ulang.
- [Penawaran49988051066](https://github.com/hadimulyautama/lajur/actions/runs/49988051066):20 kasus browser login/buat/ubah/riwayat/batal/hapus selesai; berhenti pada assertion semua koneksi fisik sudah tertutup sebelum blok finally menutupnya. Kompatibilitas lifecycle fixture dengan pool perlu ditinjau; ini bukan bukti kebocoran koneksi Beta. Artefak17085498145 dan source assertion tetap tersedia. Tidak ada rerun.

Paket UI sudah tayang dan smoke sehat; CI payung dan pekerjaan performa umum tidak dinyatakan selesai. Slot uji berat bebas.
