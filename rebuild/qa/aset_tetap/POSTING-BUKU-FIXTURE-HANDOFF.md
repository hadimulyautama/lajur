# Posting penyusutan buku — kontrak fixture dan adapter pemilik rilis

7 Desember 2026. Penerus058226fbca0315e10d630d245e42ca690413bc06 pada worktree fitur/aset71-posting, basis exact#71 eeb26afecb29498e1ed0118948e0d288a8a1d7ec/schema0060. Branch/checkpoint lama tidak diubah. Ini kandidat sintetis terisolasi; belum push/deploy, belum terintegrasi dengan shared writer, bukan persetujuan Finance HMU.

## Hasil

Fixture kini memiliki kontrak review kebijakan/tanggal dan posting buku per aset/periode, dengan satu entry positif dan satu jurnal kanonis seimbang beserta audit. Canonical posting_draf digunakan **tanpa mengubah implementasinya**, hanya di database disposable milik tugas. Tidak membuat mesin jurnal, kas/pembayaran atau fiskal kedua. Nominal dan periode berasal dari rencana eksplisit yang dibekukan, bukan input bebas saat posting.

Mulai tetap tindakan manual. Tidak ada entry sebelum rencana manual, review simulasi sah untuk objeknya, tanggal efektif tercapai, dan akhir bulan fixture jatuh tempo. Tiba, kesiapan, pengakuan, tanggal mulai usulan, waktu aktivasi manual, tanggal buku dan waktu posting merupakan fakta terpisah. CHECKNULL tanggal_mulai register lama dipertahankan; rencana baru tetap sumber tanggal buku.

Tanggal siap20Feb, mulai usulan1Mar, aktivasi pada7Des adalah **selisih dan retroaktivasi yang harus ditinjau**, bukan bukti perlakuan HMU yang sah. UI menampilkan ketiganya dan menahan posting tanpa review. Tidak mengubah waktu aktivasi ke tanggal historis atau menggeser tanggal buku ke periode terbuka lain. Review fixture memerlukan pilihan eksplisit kebijakan, konfirmasi tanggal/kesiapan, konfirmasi aktivasi/periode lampau, referensi dan alasan. Itu simulasi keputusan, **bukan** approval Finance nyata atau izin retroaktivasi produksi.

Kombinasi yang didukung tetap terbatas: input fixture eksplisit, garis lurus, bulan penuh/tanggal1, umur/residu diisi pengguna. Tanggal pembukuan pada akhir bulan yang dipilih merupakan konvensi fixture yang ditampilkan sebelum submit, bukan default kebijakan HMU. Metode/prorata lain, pajak/biaya/bunga ambigu, fiskal dan kebijakan belum ditetapkan tetap ditahan.

## Kontrak review dan posting

Profil akun fixture immutable menetapkan akun beban leaf aktif berkategori beban/normaldebit dan akumulasi leaf aktif berkategori aset/normalkredit, scope serta referensi. Profil hilang/scope tak dikenal atau pemetaan tak sesuai menahan review/posting. Rename label akun tidak mengganti mapping; status/kategori/normal/leaf tetap diperiksa ulang.

Review immutable berversi membekukan binding plan, nominal sumber pengakuan aktif, typed proof/revisi, fakta kesiapan/tiba/mode, waktu/aktor aktivasi manual, jurnal pengakuan dan profil akun. Form review membawa fingerprint objek yang ditampilkan dan versi sebelumnya; perubahan sumber menahan simpan. Review baru hanya sebelum ada entry; koreksi setelah posting belum tersedia.

Posting memperoleh lock otoritas bersama→claim request kandidat→acquisition lock yang sama dengan pengakuan/pembalikan/stop→asset share lock→akun/periode. Keunikan database tenant–aset–periode mencegah nonce baru menggandakan bisnis; event/request terpisah. Claim kini mencakup7 rute kandidat, review/post berbagi rute tetapi payload aksinya berbeda dan tidak dapat saling memakai request. Request sama/aktor/payload/fingerprint sama mengembalikan receipt asli. Setelah respons hilang UI mempertahankan request/event/isian yang sama.

Jurnal, baris, audit_posting kanonis dan entry disimpan dalam satu transaksi. Rollback menghapus seluruh hasil sementara beserta claim. Entry memiliki FK tenant–aset–review dan journaltenant, CHECK jumlahpositif/awalbulan/akhirbulan, snapshot sumber/review/riwayat, aktor dan waktu tindakan. Runtime hanya SELECT/EXECUTE; helper binding privat tetap tidak mendapat EXECUTE. Header, review, profil dan entry immutable dengan forcedRLS.

Periode buku harus tepat satu periode terbuka yang mencakup seluruh bulan; hilang/tertutup/overlap/pecah ditahan, tanpa pergeseran tanggal. Posting sebelum mulai, sebelum jatuh tempo, di luar umur atau setelah penghentian ditolak. Periode positif harus urut: jumlah dan hitungan entry terdahulu harus cocok kumulatif jadwal. Estimasi nol tidak membuat entry, jurnal, auditposting atau claim tersimpan; periode positif berikut dapat lewat setelah nol sesuai rumus.

Perhitungan menggunakan minor integer/numeric HALF_UP kumulatif yang sama dengan pratinjau. Basis100juta, residu1rupiah, umur3bulan menghasilkan3jurnal33.333.333rupiah; total99.999.999 dan NBVakhir1rupiah. Tidak mempercepat sisa nilai setelah stop. Pratinjau selalu estimasi; saldo aktual dihitung dari jurnal yang sudah diverifikasi, bukan total jadwal penuh.

## Rekonsiliasi dan koreksi

SQL posting serta pembacaan layar memeriksa dua kaki eksak, akun beban/akumulasi, headerid/draft/revisi/tanggal/request/actor dan audit posting. Nominal harus sesuai jadwal. Jika sumber ditahan atau data jurnal tidak cocok, UI tidak menyatakan clean/NBV aktual; nilai entry ditandai belum tervalidasi. Tes read-only proxy menunjukkan akun salah, kaki tambahan, request/aktor salah dan audit hilang ditolak tanpa mengubah database.

Penghentian permanen beralasan tetap kontrak pelepasan fixture. Stop yang melintasi entry terposting ditahan; jurnal asli tidak dipangkas, dihapus atau dibalik otomatis. Guard kandidat juga menahan pembalikan pengakuan dan pergantian mode setelah entry. Guard memakai acquisition lock yang sama, tanpa request lock baru setelah lock dokumen. Sebelum posting, perubahan sumber menjadikan review/fingerprint usang; koreksi harus ditinjau ulang.

Tidak ada Jeda/Lanjut, mode stop sementara, worker otomatis atau backdate tersembunyi. Pembalik/koreksi entry penyusutan, perubahan estimasi prospektif, impairment, disposalGL, basis habis dengan bukti entry nyata dan migrasi opening/NBV belum diimplementasikan. Tidak boleh memakai nonce baru sebagai pengganti jurnal koreksi.

## Bukti

- **34 kasus baru unik:**23PG+11HTTP. Run33 sebelum perbaikan labelPASS13.302s; run22HTTP final (11posting+11book lama)PASS6.430s. Satu kasus tambahan menandai entry tersimpan pada tabel rencana, termasuk saat postingflag ditutup. Pengulangan bukan kasus baru.
- **167 regresi aset terkait PASS31.628s:**register17,nonstok30,penawaran23,request19,pratinjau bukti10,penerimaan27,rencana buku41. Dijalankan karena guard/pin register,pengakuan,stop dan request berubah. Bukan CI penuh repo; suite desain16/pure-review30 lama tidak diulang.
- Kasus mencakup tanpa aktivasi/review/policy, selisih tanggal/aktivasi masa depan, urutan positif, residual, estimasi nol, periode tertutup/hilang/overlap, rollback atomik, retry lostresponse, requestpayloadkonflik, konkurensi identik/berbeda, matrix7×7 rute, stop/post dan reversal/post race, stale snapshot/review, dua tenant, viewer/unbound/revocation, privatehelper dan immutableDML.
- Browser Chrome aktual: sumber pengakuan/BAST/kesiapan disediakanSQL dan diberi label, **plan/review/entry awal kosong**. Userflow detailregister→formmulai kosong→input eksplisit→pendingFinance terlihat→periodeMaret tanpa review ditahan→review simulasi eksplisit→preview31Mar→submit→jurnal asli seimbang→stop1Apr beralasan→Maret tetap→April ditahan. Oracle:entry1/review1/auditplan2; akumulasiaktual33.333.333,NBV66.666.667. Snapshot register, jurnal pengakuan dan dua jurnal historis byte-identik. Rangkaian3periode hinggaresidu diujiPG, bukan diklaim semua diklik pada smoke ini.
- UI menemukan label tabel jadwal yang masih menyebut Maret belumdibukukan. Diperbaiki menjadi **Entry buku tersimpan—lihat rekonsiliasi**, diujiHTTP lalu dibuktikan browser baca-saja pada fixture lain dengan seluruh aksi di-seedSQL dan labelSEED yang jelas. Smoke label bukan bukti ulang aksi posting viaUI.
- Fullschema0060 disposable: seluruhsource0001–0060 (57modul setelahfondasi) dipasang tanpa operatorhosted. Planmetadata gateTrue, postinggateFalse. DirectSQL postingP0003 adapter/penomoran belumdisahkan; HTTP503. Entry/review/plan0,GLtidakberubah. Tidak menyisipkan pengakuan palsu atau mengendurkan guard ledger lengkap untuk demo.
- Review statis independen menutup kekurangan readreconciliation, CHECKperiod/EOM dan FKreviewasset; tidak menemukan blocker material baru. Bukan approval Finance atau rilis. Satu tes renameakun prareview sempat memakai catchAssertionError yang tidak layak; diganti assertion suksesrename label/entrycount yang jelas sebelum bukti final. Tidak ada failure tersisa pada run final.

Server QA dihentikanSIGINT setelah finallyoraclePASS dan cluster dibersihkan. Exit130/KeyboardInterrupt setelah oracle adalah shutdown QA yang disengaja. Tidak ada operasi rilis tertunda.

## Acuan dan batas akuntansi

[IAS16 pada IFRS](https://www.ifrs.org/issued-standards/list-of-standards/ias-16-property-plant-and-equipment/) dipakai sebagai acuan desain pengakuan/pengukuran/penyusutan, **bukan konfirmasi kerangka HMU**. Overview resmi dibaca7Des2026. Percobaan membukaPDFIAS16 tahun2022 diarahkan ke halamanlangganan IFRSDigital; tidak mengklaim telah membaca ulang teks55 dariPDF pada tahapini dan tidak melewati aksesnya. Kriteria tanggal sah, prorata dan koreksi perlu keputusan Finance berdasarkan kerangka yang ditetapkan.

[PMK72/2023 pada JDIH Kemenkeu](https://jdih.kemenkeu.go.id/dok/pmk-72-tahun-2023) adalah referensi review fiskal terpisah. Metadata resmi judul/dokumen dibaca; tidak menyimpulkan kelompok/umur/tarif/tanggal fiskal HMU dari sini dan tidak menyalin metode/tanggal buku. Tidak ada jadwal atau writer fiskal baru.

## Delta adapter untuk pemilik rilis

1. Formalisasikan sourcekind penyusutanbuku: identity tenant–aset–periode, FKsourceplan/review/entry/jurnal, ledger-source lookup dan penomoran resmi. Canonical helper versi lengkap#71 dan queue37 harus diadaptasi oleh owner; pin fixture bukan cara membuka financialgate. Jangan menerima fallback nomorLAMA.
2. Integrasikan nonce/lease/subject runtime dan ACL ke kontrak seluruhmodul. Kandidat membuktikan7rute sendiri, belum mengklaim nonceglobal seluruhaplikasi atau workerlease. Formal migration/registryhash/numberallocation milik owner; tidak mengambil nomor Kas&Bank.
3. Kunci akun beban/akumulasi, kebijakan metode/umur/residu/prorata, tanggal efektif yang sah vs waktuaktivasi, catch-up periode terbuka, otorisasi reviewer, batas periode dan jalur koreksi. Review simulasi admin tunggal padafixture bukan workflow Financeproduksi atau persetujuan HMU.
4. Pertahankan guard pengakuan/stop/mode setelahentry serta rekonsiliasi originalGL. Rancang pembalik/koreksi resmi sebelum mendukung perubahan setelahposting; janganhapus histori. Pertahankan data lama/openingNBV dengan pemetaan dan rekonsiliasi tersendiri.
5. Wiring main.py/router/sumberlaporan dan startup/worker baru setelah baseline/kontrak/slotowner. Jalankan tes terarah exactSHA dan smokeBeta baca-saja setelahlogin. Tidak rilis paralel atau deploy register sendiri.

File baru:app/aset_susut_posting.py,_gate.py,_web.py; candidate/aset_susut_posting.sql; susut_posting_fixture.py,_browser.py,_full71_probe.py; test_susut_posting_pg.py,_http.py; dokumenini. Perubahan lain hanya SQLcandidate register/nonstok/request/susut, pin dan UIaset milik tim. **main.py,web.py,db.py,numberedmigrations,sharedledger/registry tetap byte-identik basis#71.**

## Reproduksi dan rollback

Python3.11 dengan requirementsrebuild/httpx, PostgreSQL18.7 Postgres.app. Fixture Unixsocket privat/TCPdisabled. SQL fresh berurutan request→register→nonstok→penerimaan→penawaran→susut→susut_posting; bukan migrasiproduksi dan jangan CREATEulang padaDBberisi.

```
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -m unittest test_susut_posting_pg test_susut_posting_http -v
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -m unittest test_register_pg_http test_nonstok_pg test_nonstok_http test_penawaran_pg test_penawaran_http test_request_pg test_request_http test_bukti_contract test_penerimaan_pg test_penerimaan_http test_susut_contract test_susut_pg test_susut_http -v
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -u rebuild/qa/aset_tetap/susut_posting_browser.py
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -u rebuild/qa/aset_tetap/susut_posting_browser.py --seed-status-smoke
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -u rebuild/qa/aset_tetap/susut_posting_full71_probe.py
```

Mainbrowser membutuhkan startmanual1Mar,3bulan,residu1rupiah, reviewfixture, postingMaret lalu stop1Apr sebelumSIGINT. Mode seed-status-smoke seluruhaksinyaSQL, untuk bacaUI saja. Loopback proxy/session adalah QA, bukan verifikasi login/TLS/worker hosted. Bukti belum mencakupBeta, baseline sesudah#71,kerangka/kebijakanFinanceyangdisahkan, perpajakan nyata, koreksi/reversal penyusutan atau datahistoris asli.

Handoffsource terpilih dan patchdelta058226f/cumulativeexact#71 disertai inverse source, manifestSHA256 dan log. Verifikasi apply→byte-match→inverse dilakukan pada archive terpisah; tanpaenv,secrets,PGdata,Githistory,inlineHTMLmockup atau dataaktual. Rollbacksource bukan rollbackdata. Tutup writegate jika integrasi dibatalkan, pertahankan entry/review/request/audit/jurnal dan guardkoreksi; jangan DROP/TRUNCATE,melakukanpembalikotomatis atau mengaktifkan writerlama sambilwrite terbuka.
