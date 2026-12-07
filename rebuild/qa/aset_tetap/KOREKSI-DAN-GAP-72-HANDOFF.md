# Handoff Aset Tetap untuk satu paket Beta #72

Penerus b2d33aa35fa540a03a4261e6fd359d706c1d4d00, branch fitur/aset72-koreksi. Basis source tetap exact#71 eeb26afecb29498e1ed0118948e0d288a8a1d7ec/schema0060. Paket ini kandidat independen untuk integrator #72, **bukan rilis #72 yang sudah aktif**. Aset Tetap/Kas&Bank/perataan Kembali tetap satu rilis oleh owner; tidak ada push/deploy atau perubahan sharedschema/writer/registry dari tim ini.

## Yang siap dan batasnya

Pembalik penuh **terminal** satu entry penyusutan pada fixture sudah diimplementasikan dan diuji. Jurnal kanonis asli tetap immutable, pembalik memakai helper balik_jurnal_berjejak yang sudah ada tanpa mengubahnya. Tanggal pembalik harus tanggal sumber; periode asal tertutup/hilang/overlap ditahan, tidak dipindahkan ke tanggal sekarang. Ini bukan keputusan kebijakan koreksi HMU atau dukungan pembalik lintas periode.

Jika beberapa periode sudah dibukukan, entry aktif terakhir harus dibalik dahulu. Snapshot/fingerprint mengikat entry asli, header/baris/audit kanonis, data review koreksi, periode dan riwayat pembalik. Request8rute kandidat mengikat aktor/payload/hasil; exact replay tidak membuat jurnal lagi, nonce baru untuk source yang sama ditolak. Lock request→acquisition sama dengan posting→asset/akun/periode; pembalik/jurnal/audit/claim atomik. ForcedRLS dan immutabletable; runtime SELECT/EXECUTE saja.

Layar menunjukkan akumulasi asli, pembalik dan bersih secara terpisah. Neto hanya dinyatakan terverifikasi jika original dan mirror punya dua kaki eksak, mapping akun, header/request/actor/draftrev/audit yang cocok. Snapshot sumber dibanding entry asli, tenant eksplisit. Gate koreksi lokal memvalidasi katalog/ACL/RLS tanpa memanggil parent; parentgate dan directread ikut failclosed jika dependensi koreksi drift, tanpa rekursi.

Setiap koreksi menahan posting baru, termasuk mengulang periode yang dibalik. **Belum ada rencana pengganti, nominal revisi, pembalik parsial, perubahan estimasi prospektif atau buka-lanjut.** Ini pengaman penyelesaian koreksi, bukan fitur Jeda. Setelah seluruh entry dibalik, guard historis tetap menahan pembalikan pengakuan/pergantian mode sampai jalur koreksi perolehan dan rencana pengganti disepakati. Tidak menghapus entry untuk membuka guard.

Pilihan Dengan/Tanpa, mulai manual kosong, kesiapan/pengakuan/tiba/aktivasi/tanggal efektif terpisah dan fiskal terpisah tetap dipertahankan. Penerimaan/DP/invoice/pelunasan tidak mengaktifkan penyusutan. Scope/konfirmasi/referensi/alasan koreksi wajib eksplisit dan berlabel simulasi; bukan approval Finance HMU.

## Bukti yang baru dijalankan

14tes final PASS (lihat log final): mirror penuh/neto, urutan tail3periode, retry dan nonce baru, konkurensi identik/berbeda, periode asal tertutup tanpa geser, post/repost ditahan sesudah koreksi, tenant/role/review, rollback atomik, stale preview serta reversal/post race, immutableDML/histori source tetap terkunci, HTTPpreview tanpa mutasi, submit/jurnal, lostresponse, CSRF, gateparent/directread drift.

94regresi terkait PASS25.883s: posting34,request19,rencana41. Tidak fullCI, tidak mengulang desain16 atau pure-review30 lama. Fungsi kanonis dan numberedmigrations tidak diubah.

Browser Chrome aktual: riwayatposting→koreksi→formscope/review kosong→input referensi/alasan sintetis→preview tanggal31Mar tanpa posting→submitpembalik→neto0/NBV100juta→tautan original dan mirror. Originaldebitbeban33.333.333/kreditakumulasi33.333.333 tetap; mirror membalik dua kaki. Oracle original jurnal byte-identik. Pengakuan/plan/review/entry awal di-seedSQL dan diberi label, bukan diklaim dibuat lewatUI pada smoke ini. ShutdownSIGINT sesudah oraclePASS; exit130/KeyboardInterrupt adalah berhentiQA, cluster dibersihkan.

Probe fullschema0060 dipasang fresh di cluster privat (source0001–0060), tanpa operatorhosted. Postinggate lengkap tetapfalse, directSQLposting dan pembalik ditahanP0003, HTTPposting503; tabelkoreksi/entry/review/plan kosong danGL tidak berubah. Ini bukti terhadap source#71, belum membuktikan baseline gabungan#72 atau startup/worker/loginBeta.

Review statis menutup gap optionaldependencyhealthcheck, tenant dan snapshot-source; tidak menemukan blocker material baru. Bukan approval Finance atau deploy.

## Matriks gap alur end-to-end

| Jalur | Terbukti pada kandidat sintetis | Gap produksi/fungsi |
|---|---|---|
| Master/register Dengan/Tanpa | CRUDinformasi/fakta/isolasi/pagination, awal kosong | CRUDkategori lengkap, opening/NBVhistori, import dan rekonsiliasi data asli belum |
| Penawaran pemasok→pesanan | Nonposting, approve/close/duplicate/tenant dan link sumber | Formal kontrak Purchasing/registry, bukan mesin pembelian baru |
| Beli langsung | Tidak mengada-adakan quote/order | Formal sourcekind nonstok/ACL owner |
| DP sebelum tiba | Uang muka, belum kapitalisasi/penyusutan | Adapter pembayaran nonstok resmi; biaya/pajak belumdipetakan ditahan |
| Tiba logistik | Fakta tanggal saja; tidak mulai otomatis | Bukti logistik produksi/storage belum lengkap |
| BAST/penguasaan | Referensi/digestmetadata, reviewberversi, typedFK | Uploadbytes/hashserver/otorisasi dan kriteria legal Finance |
| Invoice/perolehan | Satuaset/pemasok/invoiceIDR; pengakuan eksplisit dengan bukti | Invoice sebelum penguasaan, multiasset/multiinvoice, biaya/bunga/pajak kompleks ditahan |
| DPdialokasikan sekali | DP20+faktur100+bayar30+50:kas100,utang0 pada checkpointb2 | Kontrak Purchasing/ledger global belumdiwire |
| Cicilan/pelunasan | Sisa utang/jurnal/sumber, retry; pelunasan takubah mulai | Refund,retur,koreksi komersial penuh belum |
| Mulai manual | Rencana eksplisit dan review tanggal/aktivasi | Kebijakan/metode/umur/residu/prorata HMU harus ditetapkan |
| Posting buku | Peraset/periodeunik, positif/urut, saldoaktual vsestimasi, residual | Source/penomoran/lease/nonce resmi0060, bukan pinfixture |
| Pembalik penyusutan | Penuh/tanggalasal/urutanakhir/neto/originaltetap | Pengganti/parsial/lintasperiode/koreksiestimasi belum |
| Penghentian permanen | Kontrak fixture beralasan/audit; takmemangkasentry | KriteriaFinance/bukti pelepasan aktual/disposalGL; bukan Jeda |
| Laporan/pajakfiskal | Link jurnal dan rekonsiliasi peraset fixture | Registervaluasi/depreciationreport lengkap, fiskal/reconciliation historis belum |

BarisDP/komersial merujuk bukti checkpointb2 dan pendahulunya, bukan seluruhnya diulang pada14tes baru. Jangan menyebut seluruh modul setaraKledo/siapproduksi dari bukti parsial ini.

## Keputusan Finance yang benar-benar menghalangi

1. Kerangka buku HMU dan kebijakan tanggal efektif saat siap20Feb tetapi usulan1Mar/aktivasiDesember. Apakah dan bagaimana periode lampau terbuka dibukukan, serta prorata yang sah—fixturebulanpenuh bukan default. Selisih tetap ditahan tanpa review yang mengikat objek.
2. Metode/umur/residu/materialitas dan perubahan estimasi, akun beban/akumulasi, kejadian/alasan penghentian permanen yang sah. Konfirmasi simulasi bukan approval nyata.
3. Basis kapitalisasi pokok vsangkut/instalasi/commissioning/bunga dan perlakuan pajak, termasuk invoice sebelum bukti penguasaan. Nilai100/pembayaran20+30+50 tidak menyatakan seluruh100 otomatis basisfiskal/buku untuk semua kasus.
4. Koreksi saat periode asal tutup: jalur penyesuaian yang berotorisasi, tanggal dan bukti yang diperlukan. Kandidat hanya originaldate/openperiod, tidak menyarankan pembukaan periode atau backdate.

Gap rencana pengganti, uploaddokumen, sourcekind/penomoran/lease/nonce, openingdata dan laporan lengkap adalah **pekerjaan engineering/integrasi**, bukan pertanyaan Finance yang boleh dipakai menunda pekerjaan independen. Jadwal fiskal tetap review terpisah, tidak disalin dari buku.

## Delta konkret untuk integrator #72

- Gabungkan delta exact terhadapb2 hanya pada file kandidat milik TimLaporan. CandidateSQL baru aset_susut_koreksi.sql dan tambahan routekoreksi_susut; snapshot posting ditahan jika koreksi ada. Tidak meminta nomor migrasi Kas&Bank atau mengubah sharedwriter sendiri.
- Owner perlu formal sourcekind/journalnumber untuk entry dan mirror, source lookup, ACL/RLS/schemahash, runtimelease, nonceglobal dan prosedur cutover. Tidak membuka guardqueue37 atau menerima fallbacknomorLAMA hanya dengan mengganti pin.
- Terapkan dependencyhealthcheck koreksi pada readparent; jangan cherry-pick UIreader tanpa schema/gate/fungsi/guard yang berpasangan. Tetap simpan originalentry/review/mirror/audit meski posting dinonaktifkan.
- Koreksi pengganti memerlukan kontrak versi rencana baru yang mengikat saldo bersih terverifikasi dan kebijakan yang ditinjau, tanpa edit konfigurasi/jurnal lama atau melepas UNIQUEnya. Sampaiitu ada, setelahpembalikstatus perlu review dan postditahan. Jangan melabeli terminalcancellation sebagai fitur koreksi nominal lengkap.
- Cocokkan dengan baseline aktualintegrator, full0060/source registry dan rute Kembali sebelumtes seri serta satu rilisBeta#72. main.py,web.py,db.py,numberedmigrations/sharedledger tetap tidak berubah pada kandidatini. Kartuponsel/PPN dan Kas&Bank milikowner tetap dijaga.

Kontak task parent/Jimmy melalui send_message_to_thread ke6afcafd8-41f8-8191-88e3-99910c6dd00e dicoba sekali dan gagal **thread not found**; tidak ada pesan itu terkirim. Handoff permanen melaluiLibrary dan hasil chat ini disiapkan untuk notifikasi parent otomatis agar diteruskan ke integrator slot#72. Tidak mengklaim integrator sudah menerapkan patch.

## Reproduksi dan rollback

```
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -m unittest test_susut_koreksi -v
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -m unittest test_susut_posting_pg test_susut_posting_http test_request_pg test_request_http test_susut_contract test_susut_pg test_susut_http -v
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -u rebuild/qa/aset_tetap/susut_koreksi_browser.py
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -u rebuild/qa/aset_tetap/susut_koreksi_full71_probe.py
```

Python3.11+requirementsrebuild/httpx,Postgres.app18.7,Unixsocketprivat/TCPdisabled. FreshSQL kandidat request→register→nonstok→penerimaan→penawaran→susut→posting→koreksi. Bukan operator/migrasi produksi. UIQAproxy/session bukan buktiTLS/login/workerBeta. Belum ada tulisan keBeta,Kledo,dataaktual,fullCI,pushatau deploy.

Patchdelta b2 dan cumulative exact#71 beserta inverse source/manifest/log diberikan. Verifikasi apply→sourcebytematch→inverse padaarchive terpisah; tanpaenv,secrets,Githistory,inlineHTMLmockup atauPGdata. Rollbacksource bukan rollbackdata: tutup writegate, pertahankan source/mirror/audit, jangan DROP/TRUNCATE atau kembali writerlama sambilwrite terbuka. Paket#72 hanya dirilis integrator setelah baseline, kontrak, tes dan slotterverifikasi.
