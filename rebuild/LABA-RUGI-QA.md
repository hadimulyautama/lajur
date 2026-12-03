# Laba Rugi — rincian pendapatan dan beban kanonis

Irisan pertama menambah **Laporan → Laba Rugi**, untuk satu perusahaan dan rentang tanggal inklusif. Kerangka, filter, dan status tampil sebelum pembacaan selesai. Pengguna mengisi DD-MM-YYYY atau memilih kalender, lalu menekan Tampilkan. URL ISO lama tetap diterima. Saat gagal, isian tetap tersedia dan Coba lagi mempertahankan periode yang diterapkan.

Pendapatan = kredit−debit; beban = debit−kredit; selisih = pendapatan−beban. Perhitungan memakai integer minor, 100 minor = Rp1. Akun kontra, histori akun nonaktif, dan aktivitas neto nol tetap tampil. Aktivitas langsung pada induk dan anak dihitung masing-masing, tanpa rollup ganda. Draf tidak masuk. Jurnal asal, pembalik, dan pengganti dihitung menurut tanggal efektifnya.

## Batas akuntansi

Skema 0033 belum mempunyai klasifikasi jurnal penutup universal yang dapat dipercaya. Status **Belum diverifikasi terhadap penutupan** karena itu terlihat sebelum angka. Jurnal penutup yang ada masih dihitung. Ringkasan memakai Pendapatan dari jurnal, Beban dari jurnal, dan Selisih jurnal; `verified_profit` tetap null, termasuk periode kosong atau neto nol.

Ini laporan kontrol kanonis, belum laporan laba prapenutupan BUSINESS yang terverifikasi. Klasifikasi tidak ditebak dari narasi, tanggal, akun, atau modul. Generator penutupan, klasifikasi histori, subkategori, dan drill-down belum termasuk.

Laporan hanya membaca data. Ubah/Hapus dilakukan pada transaksi sumber dengan jejak audit; tidak tersedia aksi untuk menulis angka laporan atau mengubah jurnal langsung.

## Bukti lokal

Kode awal `95b22af`, delta tanggal `41fc97774542ad7acdfcc9278cb75498255f5d45`; 108 berkas aplikasi dengan digest `ca304a40fa60a8d277c841f8c5a814de90fce00ff966a2a760c32984a717abc6`. Commit dokumentasi dan head rilis dapat berbeda tanpa perubahan aplikasi. Receipt dan hash lengkap ada pada [bukti-laba-rugi.json](bukti-laba-rugi.json).

| Pemeriksaan | Hasil dan batas |
|---|---|
| Selector lokal | 57 unit dalam 7 berkas PASS. Bukan 111 tes NS atau CI penuh. Database dan browser diperiksa terpisah. |
| BASE | 10 kasus PostgreSQL/RLS dengan perbandingan raw ledger, lalu Chromium desktop 1366 dan HP 390 PASS pada `95b22af`. |
| Penutupan | 3 kasus PASS: April neto nol tetap mempunyai aktivitas; gabungan April–Mei dan pembalik Mei direkonsiliasi. Angka nol bukan laba final yang terverifikasi. |
| Tanggal | 14 kelompok pada `41fc977` PASS: manual DMY, ambigu hari/bulan, kabisat, penolakan format/kalender/rentang, ISO deeplink/error/retry, keyboard, dan native picker. Pilih/batal kalender memakai API aktual serta trusted change. Cabang unsupported/throws disimulasikan dalam browser uji. Tidak ada request otomatis dari perubahan tanggal. |
| Kelengkapan/presisi | Seluruh 501 akun B dan nominalnya tampil; pendapatan 125751 minor. A menghasilkan 9007199254742443 minor: REV 9007199254741009, induk langsung 1234, dan anak historis nonaktif 200. SQL, raw ledger, dan DOM cocok tanpa float atau penghitungan ganda. |
| UI dan tanpa JS | A/B pada 1366/390, escaping nama panjang, angka bertanda dan sen utuh, tanpa overflow halaman. Tabel lebar dapat digulir dengan keyboard. No-JS 390 aktual: kalender tetap tersembunyi, manual DMY → Tampilkan GET memberi hasil tepat. Reviewer visual menerima dua gambar tanggal baru. |
| Integritas baca | 83 tabel bisnis dan sequence identik selama masing-masing fase QA. POST login fixture memang membuat sesi; POST bisnis = 0. Respons browser dipastikan TLS ke loopback. Browser/kontrol dibersihkan dan koneksi aplikasi tersisa = 0. |
| Rollback | Kode `f8546c7` pada fixture 0033 lulus 5 GET ASGI: health/login 200, draf/buku-besar 401, laporan baru 404. Tanpa restore atau migrasi. Ini bukan smoke browser/hosted. |

QUERY, reader, model angka, auth, stream, dan route terbukti AST-identik antara `95b22af` dan `41fc977`. Bukti BASE/penutupan diwarisi hanya untuk bagian yang tidak berubah dan tanggal logis yang sama; tidak dijalankan ulang agar terlihat sebagai bukti baru.

## Kegagalan yang dipertahankan

Adapter browser awal sempat meneruskan redirect ke hostname fixture yang tidak terprovisi. Dua sesi sintetis dicabut; runner diganti dengan resolver native dan pin SPKI. Kegagalan awal tidak disebut lulus.

Role admin tambahan pada fixture ditolak golden ACL. Tambahan itu dicabut tanpa melonggarkan health atau mengganti role lama. Pengujian satu aktor berpindah perusahaan secara sah tetap belum dilakukan; aktor A/B terpisah dan penolakan company palsu merupakan bukti berbeda.

Satu posting fixture terlalu besar ditolak dan rollback. Sebanyak 501 dokumen B yang sudah committed diperiksa tanpa replay; agregat A kemudian dibuat melalui 91 dokumen sah dan dua aktivitas induk/anak. Batas writer tidak diubah dan jurnal tidak ditulis langsung.

## Gerbang rilis dan rollback

Baseline Beta #43 `f8546c729d6ad714b408e4b763692445dabe52a6`, skema 0033. Tidak ada perubahan writer, migrasi, dependensi, flag, resource, atau konfigurasi database. Promosi hanya mengganti `source.branch` dan `source.commitSha` pada web Beta accounting yang sama, setelah pemeriksaan exact dan gerbang platform lulus.

**Full CI NOT RUN** tanpa perintah per-run. Workflow legacy tetap disabled_manually; required checks tidak diubah. Ini tidak menghapus utang penuh PR18 atau rilis sebelumnya. Status remote/push/deploy dicatat terpisah setelah benar-benar terverifikasi.

Rollback ke kode `f8546c7` kompatibel dengan skema 0033; tidak memerlukan restore database. Jangan memakai reader #42/skema 0032. Promosi NS `f2c2add` kelak wajib menggabungkan router/menu Laba Rugi dan kedua parameter stream `identity` serta `retry_query`, bukan menimpa helper dengan versi lama.

Belum diuji: hosted setelah login, Safari/HP fisik/VoiceOver, perpindahan sah satu aktor antarperusahaan, serta performa 100 ribu/1 juta/beberapa juta dan SLO p95 Railway. Tidak ada klaim seluruh modul cepat, CI penuh hijau, atau laba final terverifikasi.
