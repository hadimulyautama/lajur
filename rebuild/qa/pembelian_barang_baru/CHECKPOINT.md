# Checkpoint Penawaran barang baru — 8Des2026

## Aktif dan selesai: hotfix #73

Web `77dadc2de9d6dc08a7b36d17024092a1df78c0c9`, deployment `722d893d-2205-4829-a8e1-1adfdf0f05ab` SUCCESS. DBreader `ae9a47d1cc972a4cf401ede4b9e3b41edad7f821`, deployment `a5df81d5-e578-4931-996d-16ed4f23dcb0`, skema0064. PR73/74. Dua targeted Actions47977523634/47978244345 SUCCESS; browserCI pathselector skipped, bukan browserCIyangdijalankan. FullCI tidak dijalankan.

Beta operator `5a74cbadfb0046ebafd3e7f1d13a2438` PASS/COMPLETED/UNFROZEN. Kedua cadangan/pemulihan172tabel/4sequence lulus, metadata dan fakta lama tidak berubah selain registry60→61. Cadangan dan dump tetap internal, bukan proof lost-volume/PITR. Runtime14flag1, empatengine×dua perusahaan heartbeat siap sejak aktivasi, antrean0, TLS dan HTTPShealth200. Tidak membuat transaksi bisnis hosted.

Bukti durable: runtime root `lajur-kas-bank61-runtime/hotfix64/promotion/RELEASE73-ACTIVE.json` dan tiga RESULT hotfix64-{postop-beta,web-active,workers-active}. Rollback minimum reader64 dengan flag0; jangan kembalikan reader63 atau restore di atas data aktif.

## Kandidat berikut, BELUM TAYANG

Worktree `lajur-penawaran-barang-baru-des8`, cabang `fitur/penawaran-barang-baru-des8`, basis exact77dadc2. Owner perubahan dan rilis root. Tidak push, deploy, staging Railway, migrasi65 atau perubahan Beta untuk kandidat ini. Kandidat lama691e259 tidak dipasang karena membuat register lebih dahulu dan tidak memenuhi koreksi Wahid.

Tersimpan:
- input normalizer dan total Decimal, parser form multibaris, adaptor baca/store dan render editor baru; belum ada wiring rute.
- `source65.sql` di direktori QA SAJA: prototipe additive header/versi/item/nomor/sumber, satu writer nonposting memakai requestledger existing, source versi immutable, FORCE RLS dan constrainttrigger. Bukan installer/migrasi rilis.
- `KONTRAK.md` memuat arahan terakhir: pemasokdicari; nama/jenis/merek/model/spesifikasi opsional sesuai kebutuhan; jumlah/satuan/harga; tanpa register awal; serial/lokasi pada penerimaan; akun/penyusutan bukan syarat Penawaran; data dibawa sampai pencatatan. Tidak ada kebijakan pajak/kapitalisasi yang ditebak.

Bukti kandidat:
- 15unit terarah PASS untuk normalisasi, pembulatan, tipe tanggal, bentuk form, penambahan/penghapusan baris tanpa mengubah request dan render/recovery. Perintah: `cd rebuild; <venvpython> -B -m unittest discover -s tests -p 'test_pembelian_dokumen*.py' -q`.
- Prototipe SQL final yang dipasang di clone hash `47f5df5cb364bf487b0960d81e25dad71453cb1ac233dea717424c16ed487781`. Install PASS pada PostgreSQL18.7 networknone milikroot.
- 13cek publicRPC TLS +3cek balapan/aksesprivat PASS. Duaunit model sama, Penawaran→Setujui→Pesanan exactsnapshot, penolakan tanggal di luar sumber, dua pembelian model sama, Tolak/Batal, requestberbeda ditolak, lintastenan, pembulatan0,5sen, concurrentidenticalrequest1versi dan duaPesanan1winner. Hash10tabel register/keuangan/penyusutan dan jumlah tetap, bukan sekadar hitungjurnal.
- `compile-proto-result.json` adalah kompilasi v2 sebelum constrainttrigger; bukan finalinstall proof. `install-proto-result.json`/public/races merujuk sourcefinal47f5. Gagalcompile awal (CASE) sudahrollback; clone yang sama dipakai, tidak seed ulang.
- Review backend/accounting/UX independen baca-saja: earlyFKregister dan invoiceunik satuaset terbukti; guardtanggal/pemasok sumber, receiptOID dan FKversisumber telah ditutup pada draft sebelum runtime. Review terakhir tambahan UI belum dilakukan.

Fixture tersimpan, jangan reset atau ulang transaksi:
container `044a6f4635712734eb8b71d1b921886450883a59c63e724f325d7382e72c28e4` owned/PG18.7/networknone, DB `lajur_dokumen65_proto_v1` OID42536, source `lajur_aset64_p2_after_v2` OID42519 tetap. `/tmp/qa-dokumen65/{public-proto-result,races-proto-result}.json` menyimpan request/event/dokumen yang sudahcommit. Sourcefixture64 dan Beta tidak diubah. Tidak ada runnerfixture tertinggal pada akhir proses yang terkonfirmasi.

## Berikutnya, gerbang nyata

1. Review/selesaikan editor, serverfallbacktotal dan errorfield/fokus; wiring rute daftar/detail/form/status/Ubah/Hapus/Duplikat dengan legacy tetap terbaca. Uji lewat pintu aplikasi, CSRF/role/perusahaan, HP390/desktop1366 dan respons tidak pasti. Jangan klaim renderunit atau publicRPC sebagai browserQA.
2. Penanda registry/startup65 dan successor selector/worker/adaptor harus lengkap danfailclosed. SourceQA saat ini sengaja registry64untukprototipe, BUKAN proofreadiness65. Jangan melonggarkan pin atau menambah marker65 langsung.
3. Pencatatan unit harus satu identitas perunit, replay/konkurensi tepatsekali, sambungan sumber dan atribut/serial/lokasi. Duaunit dan pembelian kedua harus dibuktikan. Mode/akun yang belum ditentukan tidak boleh ditebak atau memaksa asetdiPenawaran. Belum diimplementasikan.
4. Jalur finansial multiunit memerlukan satu faktur pemasok/utang/DP plus alokasi basis unit; legacy perolehan unik peraset/invoice tidak dapat dipanggil perunit memakai invoice rekaan atau menyalin kas/DP. Belum ada adaptor; jangan tampilkan aksi keuangan seolah tersedia dan jangan klaim alur end-to-end selesai.
5. QAexact/migrasi/rollback/pemulihan, targetedCIselector, push dan satu rolloutBeta resmi hanya setelah irisan yang dimaksud lengkap. Tidak fullCI tanpa perintah. Tidak mutasi transaksi nyata/Kledo/Flow/NPz3, layananbaru atau perubahanhak Beta.

## Delta berikutnya — batas sebagian, 8Des2026

Arahan tambahan hanya regresi, bukan perluasan scope:5ditawarkan→3dipesan→1diterima. SisaPenawaran2 dan sisaPesanan2 terpisah. FAQresmi dibaca dan dirujuk KONTRAK.md.

- Implementasi tetap hanya konversi penuh; tidak membangkitkan patch691e259.
- Celah yang diperbaiki: Pesanan bersumber sebelumnya dapat diedit turun sehingga sumber penuh terlihat sudahdipesan. Writer sekarang menahan perubahan kumpulanID/jumlah/satuan sumber; pemasok tetapterikat, harga/atributsah tetapberjejak. Parameteritem untuk meminta konversisebagian ditolak jelas, bukan diabaikan menjadi seluruhjumlah.
- Editor menyatakan batas; render dan editbaris wajib menerima recordserver terkini, sehingga jumlah/satuanreadonly serta tambah/hapusbarisnonaktif tetap setelahparse/error/retry. Penanda client tidakdipercaya. Belum ada wiringrute; controller nantinya wajib memuatulangrecord dalamprincipal yangsah dan memasukkannya ke keduaentrypoint. DBguard tetap berlaku walauUIbypass.
-18unit PASS (15existing+3regresibatasUI/pemulihan). Delta6cekpublicTLS PASS pada clone42536 yangsama; bukan mengulangtransaksilama. SourceSQL baruSHA256 `f74d49c82af5470897bec75d46b0a9baf3cae5ea590499ec691b5a36e0d8b765`. Hanya fungsiwriterprototipe diganti setelahprosrcoldexactcocok; OID/owner/ACLtetap.
- Tambahanpembacaan171tabelprior+4sequenceraw PASS terhadapsource42519;5tabeldokumenbaru danreceiptrequestexisting adalah perubahan yang disengaja. Stock jugaidentik.
- `partial-bound-result.json` menyimpanrequestyangsudahcommit. Jangan ulangSave/Setujui/konversifull/retryharness. Alurpartial5→3→1diberistatusBELUMDIDUKUNG, bukanPASSend-to-end; penerimaan1tidakdijalankan.
- Tidak ada CI,push,deploy,migrasi65,Beta/Kledowrite. Hotfix#73tetapaktif. Sisa gerbang fase baru tidakberubah dari daftar diatas.

Review independen backend untukdelta SQL menyatakan tidak ada bypass kuantitas/satuan/baris; satuP2 hilangnya lockUIsetelahparse ditutup denganargumenrecordserver wajib dan2regresibaru. Rute/browser/readiness65 tetapbelumteruji. Tidak ada pekerjaan uji berat atau proseswrite yang masihberjalan pada hasil terakhir.


## Koreksi arsitektur: satu mesin Pembelian (8 Desember)

Arahan Wahid terbaru dan review independen dirinci pada `REUSE-PEMBELIAN.md`. Prototipe finansial `group65.sql` belum boleh dipromosikan: cabang settlement perlu disatukan dengan mesin existing27/62 melalui adaptor sumber bertipe. Semua perubahan lokal yang belum commit dipertahankan; tidak ada push/migrasi/Beta write. Editor20unit telah lulus pada putaran sebelumnya, belum browser/rute. Source formal belum siap dan startup65 sengaja failclosed.

Operasi kalibrasi terakhir direkonsiliasi: session5199 EXIT1, syntax42601 sebelum commit, clone `lajur_aset65_formal_v1` OID43118; transaksi DDL rollback,0businesscalls. Penyebab: extractor fungsi mengira literal nama fungsi dalam DOclone sebagai deklarasi. Ekstraksi sekarang dibatasi awal baris deklarasi;2regresi terarah lulus (literal palsu dan fungsi penomoran asli). Ini bukan kelulusan migrasi atau izin memasang prototipe yang sedang direvisi. Tidak menjalankan ulang kalibrasi/receipt/transaksi setelah koreksi arsitektur.

Review tambahan menegaskan saldo legacy anak tidak boleh ditampilkan sebagai kewajiban mandiri sesudah settlement induk. Sisa utang50juta pada contoh invoice100−DP20−bayar30 harus berasal dari satu sumber induk. Belum ditutup melalui runtime; jangan klaim fitur sudah tayang.


## Implementasi inti bersama — hasil nyata, masih kandidat (8 Desember)

HEAD tetap47103b9; perubahan fase ini masih lokal/belumcommit/push. Migrasi kandidat0065 dan renderer exact SHA256 `cf84098f304334ad45a5588bc9b7378a89c3ca5a09c5fc8fc07cada0fc8962b8` tersimpan. Tidak ada operasi Railway untuk paket ini. Beta terakhir terverifikasi tetap#73/schema0064.

- `tagihan65.sql` +`pembelian_pembayaran65_source.py` memperluas dua fungsi private payment27 di tempat. Registry bertipe tenant-komposit menjaga FKnyata stok/aset; pembayaran tetap satu tabel `pembayaran_pembelian`, satu receipt/jurnal dan nomorBPB. Payload/snapshot stok lama tetap identik bilaalokasiDP0. Endpointadaptor khususaset memeriksa tipe sebelumdispatch.
- `uang_muka65.sql` mengekstrak satu kebijakan/writer DP/alokasi dari62; adaptor hanya membedakan sumber/penyimpanan legacy versus dokumen. `group65` tidak lagi memposting jurnal settlement; hanya orkestrasi pengakuan/pembalikunit. Reducer bersama memakai grossinvoice, alokasi dan paidterpisah. Lockbuktibisnis lintasadapter diambil setelahrequest/sebelumdoc; pembaliklegacy tetap pada tanggalasal tanpa batasPO baru. Pembayaran27 tidak masuknamespacelegacy.
- Proyeksi `posisi_utang_aset65` membaca jurnal kanonis: anakpengakuan dijumlah sekali keinduk, alokasi/pembayaran diinduk, dan asetlegacybelumlunas masuktanpa menyalin jurnal. Jenissumber+IDdipisahpadagrouping agarUUID lintasscope tidakbercampur. `utang_pemasok.py` menambahsumber hanya jikasucc65exactready, tetapfailclosedpadapartial.
- `aset_startup65.py`57pin checks lulus; katalog185tabel,4rawsequence. Footprinthanyatabelbaru65, bukanpembayaranlama. Selectoraset danstatusotomasi sudahmengenali65; runner diarahkanexact65. Integrasistartup/worker/HTTPbelumdiuji, janganmengartikanpin sebagaiPASSworker.
- Reviewindependen backend danakuntansi telahdijalankan;3temuanDPditutup: deduplikasilintasjalur, tanggallegacy dannamespacesaldo. Reviewstatis bukanruntime.

Fixture formal khususQA: container044a6f…/DB`lajur_aset65_formal_v1` OID43118. Awalnyaclone64 OID42519, sumberitu tetaputuh. `install-v1.json` PASS_INSTALL_FOR_SYNTHETIC_QA_ONLY:185tabel/registry62, metadata beforeabc7c2c7…→aftere323b017…, deltae43feda4…; tidakmengubahACLobjectlama. Sourcehashexactcf84098…. Dua principalA/Breadiness/proyeksi utangbaca/privatewriterEXECUTEdeniedlulus. Kalibrasiv2syntaxextractor gagalrollback, v3/v4lulusrollback, v5aliasdaygagalrollback, v6/v7lulus; janganulangsemuanya.

`finance-v1.json` PASS_CORE_FINANCE_NOT_BROWSER:9cek,8publicRPCcommitted melaluiroleA TLSverify-full. Dokumen `0d242001-12e1-4706-819e-aad3cca51ff4`: Pembelian2unit→DP20jt0register→penerimaan2rencana0register→pengakuan2register/total100jt/0jurnalpengakuaninduk→alokasi20jt=utang80jt→bayar30jtvia27=utang50jt→retry0duplikat→pembalikpembayaran=utang80jt,asetutuh. Cutoffsebelumalokasi100jt/sesudahalokasi80jt, tenantBtidakmelihat sumber/kewajiban. HasilinibukanbrowserQAatauhosted. JanganulangharnessatauPOSTyangsudahcommit.

Receipt/runner lokal: `lajur-kas-bank61-runtime/dokumen65/{install-v1.json,finance-v1.json,probe65_finance_v1.py}`; diDocket `/tmp/qa-aset65/{install-v1.json,finance-v1.json}`. Kredensialfixturetetapprivate,jangandicetak. Calonasesyangdibuat sintetis, bukantransaksinyata.

Gerbangyangmasihterbuka: UI/workspacePembelianAsetterpadu+jalurlangsung/dariPenawaran, batasUbah/Hapus/Duplikat+recovery/CSRF/tenant; redireksidetailunitkesumberinduktanpasaldoutangganda; legacy/race/rollbackbisnis+regresistok; APdetailkontrolGLindependen; startup/workerHTTP/browserHPdesktop; operatorbackup/restoremigrasi185tabel; targetedchecks/finalreview/push/rolloutBetaresmi. Belumadayangtayangdari0065. QAindependenbaru `qa_pengadaan65_readonly` ditugaskanbaca-sajareceipt/rekonsiliasijurnal;roottetapsolewriter.


## Checkpoint workspace + QA nyata (8 Desember, lanjutan)

Beta belum berubah dari #73. Semua delta aplikasi masih lokal di cabang yang sama. Satu owner root; frontend/UX/QA independen baca-saja telah mengembalikan hasilnya sendiri.

Final SQL0065 SHA256 `aeba7ec71962376dd95b37dd13c68182683491e860e54f498ad2a87d77988a01`; source172→target185tabel,4sequence,61→62marker. Clone baru `lajur_aset65_final_v1` OID46352 pada Docker044a6f… (fixture lama43118/42519 tidak diubah). Kalibrasi rollback dan install-v1 PASS; after metadata0b4439c6…, deltaefde41c9…, catalogue65 7709a721…. Appstartup65 dipin dari hasil nyata, bukan None lagi. Publicsaldo_pengadaan65, dua indeks histori dan receipt batal→catat ulang termasuk di final ini.

UI satu workspace sudah tersambung dengan Penawaran/Pemesanan/Penerimaan/Tagihan; CariPemasok dan barangbaru, jalurlangsung,0register sebelumpengakuan,2unit otomatis saatakui. Form recovery/nonce/CSRF, receiptUbah/Hapus, DuplikatBatal, daftarstatusperstage, arsiplegacymengecualikananakgrup, rekeningDPsearchpaged, detailTagihanaktual dan riwayatversi tersedia. Statusrequest membaca receiptpublik, bukan membuka ledgerrequestprivat.

HTTP nyata via login/CSRF/principalTLS: v2 membuktikan quote→edit→approve→PO→unitadd/remove→receipt→hapus→POedit→recat+retry tanparegister/jurnal. V5 menutup 2Saveakui concurrent→2register/0parentjournal; DP20/alloc20/pay30→AP100/80/50. V6 menutup foreign404, arsip, perstage, sourcepaymentreverse→AP80. V6 STOP hanya NameError `units` saat ringkasan setelah seluruh cek/POST sukses; tidak diulang. QA independen SELECTREADONLY mengonfirmasi6jurnalseimbang,2aset100jt,DP0/AP80jt/kasnet20jt, legacy200jt sekali dan app.utang_pemasok.report terpadu selisihGL0. Failedfixture steps tidak dianggapPASS: salahkolomkontak sebelumbusiness; akunasset=DP ditolak; privatelogSELECTditolak tanpaGRANT; csrf sesi lama ditolak tanpawrite. Semua dilanjutkan dari hasil yang terbukti, tidak replay business yang sukses.

Browser nyata `dokumen65/ui65`: Chromium direct1366-r2 PASS oneDirect→2receiptunits→oneAck/2register/2GL→DuplikatBatal. Chromium-read390 PASS4tabs, daftar/status,sourceunit,Cancel,keyboard,0mutasi. R1 berhenti strictselector sebelumPOSTbisnis karena CSSmembuat hiddenbuttonterlihat; NO-BUSINESS-POST proof tersimpan, CSSsudahdiperbaiki. WebKit2336 crashSIGSEGV sebelumpage/login, BELUM TERUJI, bukanFAILfitur/PASSSafari. Review12screenshots independen menutup3deltaUX: tabaktifHPscrollXtanpaY, sumberregisternomordokumen+labeljurnalpenyusutan, bannerDuplikat. Delta ini perlu browserread ulang; writer tidak berubah.

Tests terarah:20editor,5extraction/payment,18workspace/readiness,9dependency64,14worker65 (66unik); workerfixture awal gagal karena fake64takpunyaasync_ready, stubdisesuaikan,14PASS. Belum fullCI dan tidak diizinkanmemicunya.

Berikutnya: browserread delta UI; nativeoperator65 menggunakan frozen4seqengine (aset65_maintenance/bundle), source64coldfixturef5e9… saatini61marker/NOACTIVElease; belum menjalankannya. Tutup backup172/restore185, oldfacts/sequence/ACL dan workeractual65. Kemudian commitfinal/targetedchecks/push/DBreaderflag0/drain/migration/activation/HTTPSreadback lewatRailwayresmi. Tidak ada Beta writes, PadiFlow/Kledo, data nyata atau fullCI.


## Pembelian Aset terpadu65 — 8 Desember2026, prapush
Aplikasi/operator identik15f746a; head tes026a0bde2469e979a6eeef1283ce471e5f93ae9e. FullCI NOT RUN, belum ada perintah per-run; legacy428957709 tetapdisabled_manually pada readback dan full.yml manual-only. Tidak skip atau bypass checks.

Selector lokal51berkas selesai:10 PASS unchanged digunakan ulang dan41 PASS kelanjutan; perubahan tes hanya bootstrap dan fixture65absen. ActualHTTP quote→PO→receipt→hapus/edit/recat dan sharedsettlement100/80/50/pembalik80juta lulus. HarnessSTOP NameError pada ringkasan setelah transaksi sukses ditutup QA SELECTindependen, tidak replay. Duaunit100jt,6jurnalseimbang; app.utang_pemasok.report terpadu GL=pembantu/selisih0,legacy200jt sekali. Ledgerrequestprivat tetap privat; status UI memakai receiptpublik.

Chromium1366 actualdirect→2receiptunits→2register/2GL→DuplikatBatal PASS; Chromium3904tabs/unitlink/Cancel/keyboard PASS. DeltaUI15f390 PASS: tabaktif terlihat tanpa scrollhalaman,sumber bernomor,nilaibuku perunit25juta dan0jurnalpenyusutan,bannerduplikat. WebKit2336 SIGSEGV sebelumpage: BELUM TERUJI,bukanPASS Safari. ActualSystemworker65 dua perusahaan antreankosong,2healthsiap/0financialpost/semuakoneksi tutup PASS; bukan uji dispatch rencana baru.

Nativeoperator e0ccb1b5e09e4b73929f5500e833b287 PASS/COMPLETED/UNFROZEN,sourcebackup+restore172tabel→migrasi65→targetrestore185tabel,keduanya4rawsequence. Fakta/jurnal/Sistem lama utuh. Dua restoreduplicateQA64 dibersihkan setelah reviewSRE/hash/OID/0sessions/karantina; backup/proof tetap dan snapshot database sumber identik. Dump tetap internal,bukanPITR/lost-volumeproof.

Gerbang promosi:exactremote targeted,reader65flags0 pada64,DBreader,drain,backup/migrasi/restoreBeta,aktivasi14flags/4workers/queues/HTTPS/SHA. Sesudah65 rollbackkode minimumreader65flags0; janganreader64 atau restoreditimpadataaktif. Belum push/deploy pada checkpointini; RailwayaccountingSTAGEDkosong,#73SUCCESS. APIprotection/rules privateplan403 tidak diubah atau dianggapbuktiadministrasi.

Batas:konversi/penerimaanpenuh≤200unit,pokokrupiah. PPN/biaya/bunga aset,sebagian dan koreksiTagihan bersejarahbayar/rencanasusut belumdibuka. Tidak hostedfinancialPOST,transaksinyata,Kledo/Flow atau fullCI.
