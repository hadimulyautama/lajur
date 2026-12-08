# Aset Tetap — bukti penguasaan pada basis #71

Checkpoint 7 Desember 2026. Kandidat terisolasi, belum push/deploy, bukan persetujuan Finance. Dokumen ini menggantikan batas kompatibilitas dan status bukti pada checkpoint 9cbb96b; dokumen terdahulu adalah riwayat tahap sebelumnya.

## Basis dan hasil

Basis exact #71: eeb26afecb29498e1ed0118948e0d288a8a1d7ec, migrasi terakhir0060_ppn_pembelian. SHA GitHub diperiksa dan object diambil ke repo bare milik tugas menggunakan fetch baca-saja. Enam commit aset dari base#70 direbase lokal ke #71 pada branch fitur/aset71-bukti; sourceparent9cbb96b1a58bb31f2ffb40baa9b06ff5b42ec1e2 tetap utuh pada branch lama. Parent hasil rebase:82e9bcccd1301f2c398458f6a2e941ac71c9424b. main.py,web.py,db.py, numbered migrations dan registry bersama tidak diubah. Tidak mengambil nomor migrasi atau slot rilis Kas & Bank. Status live Railway hanya informasi parent; tidak diverifikasi ulang sebagai operasi deploy dalam tahap ini.

Siap diserahkan untuk review/integrasi kontrak bukti dan UI nonposting. Belum siap mengaktifkan posting produksi atau deploy register sendiri. Pada skema0060 lengkap, financial gate dan guardSQL menahan posting; operational gate memungkinkan metadata tetap dipakai. Jangan mengganti pin finansial hanya agar gate hijau.

## Kontrak bukti yang diimplementasikan

- Tiba fisik pada register, tanggal serah terima, tanggal bukti diterima, tanggal penguasaan hasil review, tanggal pengakuan manual, tanggal siap digunakan, dan tanggal mulai buku adalah fakta berbeda. Tidak ada default pengakuan/mulai dari penerimaan atau pembayaran.
- Bukti memiliki tenant/perolehan/aset/pemasok dari sumber kanonis, jenis BAST/serah terima, nomor, digestSHA256 dan referensi sumber. Ini **metadata sintetis**; belum ada unggah binary, validasi isi/hash server atau keputusan legal keabsahan BAST produksi.
- Catat→draf, terima→diterima, review→revisi baru, tolak/cabut beralasan. Default penilaian Belum jelas dengan tanggal penguasaan kosong; status ini menahan pengakuan. Terverifikasi_skenario membutuhkan tanggal eksplisit serta referensi review; label ini bukan approval HMU.
- Header dan audit immutable dengan RLS tenant; aktor dari sesi. Satu bukti aktif per perolehan. Replacement hanya dari versi ditolak/dicabut, root dokumen dipertahankan dan satu pengganti per sumber. Digest file sama boleh untuk koreksi metadata dalam root yang sama; duplikat mandiri ditolak. Tidak membuat hash rekaan untuk koreksi.
- Lima rute writer kandidat berbagi claim tenant/request yang mengikat aktor, rute, payload dan hasil. Retry mempertahankan request/event/payload. Konflik payload, lintas rute dan lintas tenant ditolak. Kunci perolehan menyelaraskan review/cabut dengan pengakuan finansial.
- Pengakuan baru membutuhkan penerimaan_id dan penerimaan_audit_id **bertipe UUID** dengan FK komposit ke audit. Snapshot menyertakan bukti serta revisi review; perubahan review membuat preview lama kedaluwarsa. Raw string UUID pada JSON tidak menjadi guard pemakaian.
- Review/cabut setelah pengakuan aktif ditahan sampai pembalikan beserta dependensinya selesai. Jurnal sumber mempertahankan bukti/revisi asli; koreksi tidak menulis ulang sejarah.
- Pada fixture pokok terpisah: DP→uang muka, pengakuan eksplisit→debit aset/kredit utang, alokasi DP sekali, pembayaran parsial mengurangi utang, memakai GL/pembalik kanonis terpilih; tidak ada stok/HPP atau kas ganda. Scope pajak tidak dipetakan, bunga atau biaya yang belum pasti tetap ditahan, bukan ditandai bebas PPN.

## Bukti uji final

PostgreSQL18.7 disposable, Unix socket privat tanpa TCP. Tidak ada data Kledo, Beta atau transaksi nyata.

1. 27 acceptance tests PASS (17PG+10HTTP), 5.202s: fakta tanggal, tanpa default, unknowncontrol, typedFK, revisi/stalepreview, digest/koreksi, concurrent recognition/revoke dan acceptance, crossroute retry, lostresponse, tenant, immutable audit, closedperiod, formatUUID alternatif. Setelah perubahan label UI saja:10 HTTP PASS2.659s. Pengulangan ini bukan10 kasus baru.
2. 99 regresi terarah PASS18.761s: register17, DP/utang30, penawaran23, request19, pratinjau bukti10. Matrix request kini mencakup5 rute kandidat. Tidak fullCI, tidak mengulang suite desain16/pure30.
3. Fullschema probe: semua source migrasi kanonis0001–0060 terpasang pada fixture fresh (57modul setelah tiga fondasi). Gate request/register/bukti lolos, gate operasional lolos, finansial tertutup. HTTP metadata200/303, financial503. DirectSQL pengakuan ditolakP0003 dengan pesan adapter sumber/penomoran belum disahkan. Tidak ada mutasi jurnal/start.
4. Browser aktual Chrome dari entry Pembelian Aset Tetap (ledger fixture terarah): quote/pesanan **di-seed SQL**, DP20juta15Jan viaUI→tiba10Feb viaUI→catatBAST12Feb/bukti15Feb→terimaunknown tanpa tanggal→review eksplisit12Feb→pilih bukti revisi3→pratinjau dan pengakuan manual100juta16Feb viaUI. Detail/jurnal menampilkan sumberBAST revisi3. Oracle:DP20juta,aset100juta,utang100juta,kas20juta,mulaiNULL. DP belum dialokasikan pada smoke ini, maka utang100juta benar. Dua jurnal historis sintetis byte-identik. Rangkaian alokasi20+bayar30+50=kas100/utang0 tetap tercakup tesPG/HTTP, tidak diklaim diklik seluruhnya pada sesi ini.
5. Browser aktual dengan **seluruh schema0060**: detail menunjukkan finansial ditahan/tombol finansial tidak ditampilkan; metadata catat→terimaunknown→review eksplisit sukses, audit3. Seluruh fingerprintGL tidak berubah, semua saldo0,mulaiNULL. Bukan smoke Beta/TLS/login/worker.

Dua harness dihentikan dengan SIGINT setelah oracle finally PASS, lalu cluster disposable dibersihkan. Exit130/KeyboardInterrupt sesudah oracle adalah penghentian server QA yang disengaja. Tidak ada operasi rilis tertunda. Review statis independen menutup tiga temuan:typedUUIDguard, operationalgate, dan rootdokumen untuk koreksi digest sama; tidak menemukan blocker material baru pada perubahan ini. Itu bukan persetujuan akuntansi/deploy.

## Reproduksi

Gunakan Python3.11 dengan requirements rebuild dan httpx, Postgres.app18.7; PG_BIN pada register_fixture.py harus mengarah ke binary lokal resmi yang sesuai. Fixture membuat roles/database hanya di cluster disposable miliknya.

```
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -m unittest test_penerimaan_pg test_penerimaan_http -v
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -m unittest test_register_pg_http test_nonstok_pg test_nonstok_http test_penawaran_pg test_penawaran_http test_request_pg test_request_http test_bukti_contract -v
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -u rebuild/qa/aset_tetap/full71_probe.py --candidate
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -u rebuild/qa/aset_tetap/nonstok_browser.py --penawaran --seed-quote --acceptance-ui
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -u rebuild/qa/aset_tetap/nonstok_browser.py --penawaran --full71-ui
```

Mode acceptance-ui meminta rangkaian UI dan angka oracle di atas sebelumSIGINT. Mode full71-ui meminta3audit bukti untuk satu perolehan, tanpa posting. URL session fixture hanya loopback; bukan jalur login produksi. App fixture merangkai router register/nonstok/bukti/penawaran; main.py produksi belum di-wire.

Fullprobe adalah bootstrap DDL sintetis, bukan operator migrasi hosted: tidak memanggilCLI--apply,worker,atau configBeta. SQL candidate belum bernomor dan hanya freshfixture. Tidak menjalankan CREATE candidate berulang pada database lama. CHECK bukti pengakuan NOT VALID menjaga receipt kandidat lama tetap tersimpan, sementara INSERT baru wajibtypedproof; cutover/backfill nyata perlu desain owner.

## Gate konkret untuk Jimmy/owner

1. Formal adapter sumber dan penomoran aset ke ledger0060. Saat ini sumber aset belum terdaftar; fallback nomor LAMA tidak diterima. Sepakati nomor jenisDP/pengakuan/alokasi/pembayaran/pembalik serta lookup sumber, lease/nonce lintas modul dan registryhash. GuardSQL sengaja menahan **semua posting baru** jika antrean_nomor_jurnal37 ada; replay receipt lama diperiksa lebih dulu dan tidak membuat posting baru. Jangan menyalin writer kedua atau membuka gate dengan sekadar kalibrasi hash.
2. Dokumen produksi: storage terotorisasi per tenant, hash dihitung server dari bytes, tipe/ukuran/retensi dan tautan sumber immutable. Review kriteria BAST/penguasaan oleh Finance; jangan menyamakan tanggal datang, tanda tangan, diterima dokumen, dan tanggal pengakuan secara otomatis.
3. Finance perlu mengunci contoh:DP20Jan uang muka; faktur100Feb denganbukti penguasaan; DP20 dialokasikan sekali; bayar30lalu50 pada tanggal berbeda. Keputusan biayaangkut/instalasi/commissioning, bunga bila ada, pajak masukan/dasar nilai dan periode koreksi belum disahkan. Tagihan sebelum bukti penguasaan, biaya/bunga/pajak ambigu tetap hold. Tidak ada asumsi basis fiskal HMU.
4. Rilis serial: exactbaseline terbaru+slotowner→reviewkontrak→formal migration/ACL/registry/wiringmain→startupdan workerfixture→tests directed exactSHA→rilis owner→smokeBeta baca-saja setelahlogin. Kandidat ini tidak mengambil slot atau migrationnumber.

## Penyusutan: langkah berikut yang terarah, belum implementasi writer

Register menyimpan pilihan Dengan/Tanpa Penyusutan; tanggal_mulai masih CHECKNULL. Tidak ada tombol/JalurMulai atau mesinposting dalam paket ini, sehingga **belum siap fitur penyusutan lengkap**. Ini mempertahankan batas keselamatan, bukan mengklaim startmanual sudah tersedia.

Writer start baru hanya setelah kontrak Finance disahkan: tindakan user berwenang dengan requestid, aktor, alasan, versi kebijakan, pilihanDengan, tanggalmulai eksplisit, metode, basisbuku, umur/nilairesidu dan snapshot sumber. Form awal kosong; tidak menyalin tanggal datang/tagihan/pelunasan/siap. Kosong/belumjadwal/future/Tanpa berarti tidak ada entri atau barisnol; preview tidak tersimpan sebagai entry. Saat tanggal tercapai, satu posting per aset/periode dengan idempotensi+lock; periode tutup ditahan tanpa backdate otomatis. Perubahan setelahposting melalui audit/koreksi dengan aturan periode; tidak rewrite jadwal/jurnal historis. Penghentian permanen harus kejadian/alasan sah,tanggaleffektif,otorisasi,jejak audit. Tidak adaJeda/Lanjut atau TahanPosting peraset. Guard operasional existing tetap utuh.

Peta fiskal dan kebijakan pajak HMU disimpan sebagai kebutuhan review **terpisah dari buku**, tidak dihasilkan otomatis dari opsiDengan/Tanpa atau tanggalbuku. Ini spesifikasi review, bukan tafsir fiskal atau keputusan Finance.

Belum didukung tahapini: multiasset/multiinvoice, refund/return, kapitalisasibiaya kompleks/pajak/bunga, perolehan historis/opening-NBV lengkap, pelepasan dan posting penyusutan. Jangan melabeli seluruh modul selengkapKledo sudah selesai. Matriks gap lama tetap berlaku.

## Handoff dan rollback

Paket terpilih menyediakan cumulative patch dari exacteeb#71, delta dari rebased82e9, inversepatch, selectedsource, manifestSHA256, logs dan catatan UI. Tidak menyertakan inlineHTMLmockup,env,secrets,PGdata atau Githistory. Cumulative patch hanya file kandidat aset; tidak membawa delta shared#70→#71. Verifikasi apply→sourcebytematch→inverse pada archive#71 terpisah sebelum uploadLibrary.

Owner dapat mengimpor source/patch untukreview; ini bukan instruksi deploy atau migrationrollback. Jika cutover dibatalkan,tutup write/readgate kandidat sesuai kebutuhan dan simpan request/receipt/audit/jurnal. Jangan DROP/TRUNCATE,refundotomatis,atau restore writerlama saatwrite masihterbuka. Inversepatch hanya rollbacksource; rollbackdata perlu owner dan rekonsiliasi. Metadata bukti yang sudah jadi sumber jurnal wajib dipertahankan.
