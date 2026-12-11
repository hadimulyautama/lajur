# Satu paket berikut: pembayaran, retur, PPN/DP

Keputusan langsung pengguna10Desember2026: tiga agenda setelah fondasi92 harus dikerjakan dan diuji sebagai SATU paket rilis, bukan promosi parsial. CI penuh hanya atas perintah eksplisit. Root satu pemilik implementasi/schema/rilis; reviewer independen tidak deploy. Kode lama/peta Kledo/hasil audit dipakai ulang; tidak memetakan ulang seluruh produk.

Fondasi92 masih dalam rollout saat keputusan dicatat: web calon28b1ab6, Railwayc6c469d2, patch5a9c92fa sudah committed. Jangan mengulang staging/apply/deploy. Tutup verifikasi fondasi dahulu. Kandidat74 ab5daae tetap lokal, belum SQL74/push/deploy. Rebase/integrasikan hanya setelah baseline92 benar-benar terverifikasi, tanpa menimpa sumber pengguna. Fitur DirectInvoice dalam kandidat masih DTO/kontrak, bukan retur siap pakai.

## Urutan internal, satu gerbang promosi

1. Pembayaran bersama: gunakan writer27 yang sudah menyatukan barang/aset. Ekstrak algoritme request/replay yang nyata dari Biaya16, Jasa19/20 dan Penjualan49; pertahankan sumber/anggaran per item, arah kas dan lockplan. Bayar langsung Biaya09 tetap atomik satu Simpan, bukan dua posting/klik. DP/alokasi/refund, pembayaran gabungan dan koreksi73 tetap memakai fakta/writer kanonis, tanpa menyalin histori.
2. Retur bersama: gunakan fondasi return69/50 dan cost29/lot72/jurnal37. Lengkapi sumber pembelian langsung, pengiriman belum ditagih serta aset melalui adaptor yang benar; sumber receipt/invoice dan pembalik salah catat tidak disamarkan. Bedakan kredit pemasok/pelanggan dari refund kas. Tipe/master/nonposting, rework/manufaktur dan transfer bukan otomatis retur dagang.
3. PPN/DP: satukan kontrak snapshot/komponen serta normalisasi consumer yang benar-benar ekuivalen; tutup gap alur dengan review akuntansi/pajak. Tidak mengubah angka sumber lama atau menghitung PPN kedua saat pembayaran/refund. Pembulatan biaya stok, unit aset dan histori69 berbeda, tidak dipaksa memakai satu allocator salah. Dokumen fiskal eksternal dinyatakan, bukan dianggap integrasi Coretax.

Tidak ada satu dari tiga bagian dipromosikan sebelum matriks cakupan dan pengaman paket final lulus. Batas status yang belum aman harus terbaca di UI serta matriks; tidak boleh menyebut seluruh PPN/DP atau retur selesai dari kelulusan satu adaptor.

## Kontrak request pembayaran yang telah direview

Helper replay privat tertutup dapat membaca enam bentuk fakta asal: expense_pay, expense_reverse, purchase_payment, service_receive, service_correct, sales_receive. Input expected dibentuk server dari konteks/argumen bertipe, tidak JSON klien langsung. Tidak ada nama fungsi/tabel bebas, GRANT helper baru, SET ROLE pengguna bisnis, tabel pembayaran ketiga, atau pemindahan histori. VOLATILE diperlukan untuk snapshot baru setelah lock.

Tuple: Biaya bayar[jenis,doc,item,actor,payload]→jurnal; Biaya pembalik[jenis,doc,payment,actor,payload]→jurnal; Pembelian[actor,payload]→payment; Jasa[faktur,actor,aksi,payload]→hasil; koreksiJasa[actor,payload]→pengganti; Penjualan[root,jenis,payload,actor,session_user,OID]→event. Guard cek_konteks_bayar_biaya tetap sebelum RETURN replay. PayloadJasa20 tetap ARRAY[tanggal,kas,amount]. Metadata historis tanpa OID tidak dipalsukan.

Nonce dan source locks tetap pada posisi asli: Biaya replay→nonce→reread→collision→akar; Pembelian replay→nonce→reread→collision→invoice; Jasa20 nonce→akar→guard→replay; koreksiJasa19 replay→ketiga nonce mentah→reread→reservasi/collision→dokumen; Penjualan replay→mutexPesanan→nonce→reread→collision→akar/periode/rekening. Jangan menulis claim request atau mengambil global exclusive lock sebelum writer yang memerlukan transaksi fresh. Koreksi73 mempunyai status cancel/revision sendiri, tidak dipaksa menjadi UUIDreplay ini. Teks/SQLSTATE lama dijaga per adaptor atau perubahan kontrak dinyatakan/dites.

## Gerbang paket final

- Satu sumber kebenaran jurnal; saldo AP/AR/DP/kredit/stok/register direkonsiliasi sampai tanggal dan per tenant.
- BiayaA111.000/B111.000, bayar30.000 padaA: koreksiA20.000 ditolak tanpa pindah alokasi keB. Mixed recipient/rekening/pajak tetap per item; bayar langsung tidak menjadi dokumen setengah jadi.
- Replay request sama konkuren tepat sekali; payload/actor/tenant lain ditolak; collision lintas modul; anak koreksi seluruhnya terkunci sebelum dokumen; gagal pengganti rollback pembalik+semua fakta; bankmatch/cutoff tidak dilemahkan.
- Retur partial/full, sebelum/sesudah bayar/DP, sumber shipping vsinvoice, tidak ada stok/HPP ganda; kredit dan refund nyata terpisah; nilai asal/unit serta sourceversion beku. Aset dua unit sama-model tetap dua identitas. Akumulasi susut/jurnal lama tidak dihapus; race worker memakai acquisition lock sama. Selisih nilai buku/kredit dan dokumen pajak tidak ditebak.
- Snapshot tarif/perlakuan efektif sumber, pembulatan terakhir tuntas, rebate/PPNDP/refund tak dihitung dua kali; batas eksternal jelas dan transaksi tidak dipaksakan ketika data sumber belum cukup.
- React/TypeScript mandiri, OpenAPI3.1, LaravelRust3lapis, satu writer; form/dampak satu Simpan, detail/Ubah/Hapus/Duplikat sesuai status, HP/desktop, error/input/recovery serta hak/currentcompany.
- Successor metadata/registry sync/async/health/System exact, migrasi+rollback kompatibel serta backup/restore pada fixture sintetis, kode rollbackminimum jelas. Semua bagian diuji bersama pada exact final sebelum push/promosi Beta yang sama melalui gerbang resmi.

Bukti100/44 fondasi digunakan hanya untuk bagian/config yang masih exact. Source fungsi73 dan atribut sudah dicapture sebelum fixtureaudit ditutup; referensi hash ada pada receipt audit/cleanup. Fixture selesai dihapus setelah bukti disimpan, tidak menghapus Beta, sourcefixture repo, bukti unik atau backup rilis. Tidak ada fullCI, transaksi nyata, integrasi PadiFlow, infrastruktur baru atau workflow lain yang disentuh dari paket ini.

Prasyarat terpisah: satu invoice campuran stok+aset memerlukan kontrak header dan pengakuan per baris; XOR65 belum mendukungnya. Jangan membuatnya diam-diam dari kata polymorphism. Pembayaran pelanggan/jasa dan saldo sumber tetap adaptor, bukan pemasok palsu. Keputusan domain yang belum terjawab dicatat spesifik dan review internal diteruskan, bukan mengarang default.


## Checkpoint implementasi setelah fondasi92 aktif

Fondasi92 sudah terverifikasi: commit28b1ab6, Railwayc6c469d2, skema0073.
Dokumentasi final999d025 ada pada cabang privat docs/rilis-fondasi-recovery92-des10.
Kandidat gabungan direbase lokal ke28b1ab6; checkpoint sebelum rebase bf0d741
masih dilindungi. Konflik hanya pada dua namespace ignore bukti, keduanya dijaga.
Cabang aktif kini fitur/inti-keuangan-retur-ppn-des10; belum dipush.

Inti replay privat74 mengganti11blok pada6fungsi Biaya/Pembelian/Jasa/Penjualan.
Lock, sumber saldo dan fakta uang tetap. Helper UUID ini baru irisan legacy;
status koreksi73/tombstone bertipe lain belum terintegrasi. Jangan menyebut seluruh
pembayaran/DP sudah memakai satu engine dari keberhasilan irisan tersebut.

Rehearsal PostgreSQL18.7 dibatasi500MB/0,5CPU. Dua belas probe sumber/phase kosong,
empat replay Pembelian, empat collision payload, empat scope perusahaan dan empat
shape negative lulus. Helper VOLATILE dan private; konfigurasi Jasa20 tetap.
Ini uji skema sebagai installer fixture, bukan QA role, aplikasi, posting atau
konkurensi. Seluruh DDL rollback:6body writer,78jurnal dan hash pembayaran sama.
Uji tambahan menolak drift atribut COST dan membuktikan rollback atribut exact.

Kegagalan awal GUC Jasa20 disimpan. Perbaikan mengikuti jalur installer0020,
hanya pada signature tersebut, tanpa GRANT SET atau menghapus konfigurasi reader.
Fixture998b82a2284e47a7983e8df294d49545 sudah dihapus setelah sesi0, prepared0,
helper rollback, dan arsip privat diverifikasi. SHA arsip:
055302449c537b01bff1e71d9e8a900ba22b4d2a4d4567fa25a61c9fa45b4290.

Belum ada SQL74 di Beta. Metadata/readiness, migrasi formal, posting aplikasi,
konkurensi, adaptor retur dan PPN/DP masih harus dituntaskan dalam paket yang sama.


## Checkpoint calon integrasi74 — 10 Desember, belum rilis

Satu paket tetap mencakup inti pembayaran, retur, serta PPN/DP. Tidak ada push
atau deploy paket ini. Fondasi #92 adalah rilis sebelumnya; jangan menyamakannya
dengan penyelesaian paket gabungan.

Adaptor retur pembelian langsung kini memakai parser, sumber, lock, snapshot,
writer, nomor, jurnal dan pembaca69 yang sama. Identitas sumber melalui registry65
mempunyai FK ke versi fisik26 dan provenance ke item26. Kredit pemasok terpisah
dari nilai stok serta PPN Masukan. Refund tetap anak retur69. Tidak ada PO,
penerimaan, invoice internal, produk atau gudang palsu.

Skenario PostgreSQL sintetis dengan sesi aplikasi asli berhasil: pembelian3unit,
biaya101 dan PPN11 dalam satuan minor; tiga retur menghasilkan biaya34/34/33,
PPN4/4/3, kredit38/38/36. Replay eksplisit tidak menambah posting. Refund15 dari
kredit38 menyisakan23; dua refund20 serentak hanya menerima satu dan menyisakan3.
Payload berbeda dan perusahaan lain ditolak. Riwayat menahan Ubah/Hapus retur
yang sudah mempunyai refund. Enam jurnal terkait seimbang; GL akhir: persediaan0,
PPN0, kas35, kredit pemasok77, utang−112. Jurnal baseline tetap sama. Ini SQL
kanonis, bukan bukti browser/HTTP atau transaksi Beta.

Enam fungsi replay lama memakai helper privat bersama; sumber saldo/lock/writer
asal tetap. Belum ada bukti posting native positif untuk seluruh keluarga Biaya,
Jasa dan Penjualan pada calon ini. Jangan menyebut seluruh pembayaran selesai.
Komponen pajak dan anggaran DP telah diuji terhadap oracle Finance, termasuk
kapitalisasi dan pending pajak. Parameter separate_vat berasal dari komponen
pajak yang benar-benar dipisahkan. Pending harus dihitung dari event yang tertaut;
helper scalar belum menggantikan writer, atribusi atau jurnal DP.

Segel pin dan metadata diperiksa PostgreSQL serta QA independen untuk integrasi
sintetis. Perakit `financial74_source.assembled(purpose='beta')` sengaja menolak:
paket belum lengkap. Sumber integrasi40d029ac59853a36a3f9063beb27c6ce7e6e69f6984ab14481f51f60f74581dc.
Readiness sinkron/asinkron dua perusahaan, pemilih health dan Sistem lulus native.
Sebelas tes kontrak74 dan sebelas regresi73 lulus setelah tujuh mock legacy diberi
ketiadaan74 secara eksplisit; tidak melemahkan assertion. Form retur16tes dan
TypeScript lulus. Belum Safari/WebKit atau browser terhubung ke PostgreSQL.

Fixture source-probe32ac2e41 dan integrasi099eca99 sudah dihapus sesudah arsip,
sesi0 dan prepared0. Bukti final tersimpan privat; SHA arsip integrasi:
fe0f2b969844a1757eed35e1e6ec7cd2085997000701a7ab6e037849fdeeb33f.

Masih harus dituntaskan sebelum satu rilis: adaptor aset dan pengiriman belum
ditagih; integrasi writer serta peristiwa pajak/DP; regresi pembayaran per item,
konkurensi/koreksi/cutoff lebih lengkap; browser HP/desktop lewat aplikasi;
operator Beta, backup/restore dan rollback final. Tidak ada CI penuh.

Retur aset menggunakan identitas unit dan pengakuan65, nilai buku serta histori
susut62/63; bukan pembalikan salah catat atau stok dummy. Pengakuan, penghentian
jadwal, proyeksi register dan satu jurnal69 harus konsisten. Kredit harga asal
dapat berbeda dari nilai buku, dengan akun selisih sah. Perubahan harga sumber
memerlukan komponen nota nyata; jangan menghitung PPN dari nilai buku/tarif kini.

## Antrean setelah paket ini — 10 Desember 2026

Arahan koordinasi terbaru: dua fitur Aset Tetap berikut dijadwalkan pada rilis sesudah paket pembayaran bersama, retur serta PPN/DP. Belum diimplementasikan dan tidak masuk kandidat aktif; tidak ada janji tanggal. Agenda laporan/tutup buku/migrasi yang sudah tercatat tetap di backlog dan diurutkan kembali saat paket aktif selesai.

- Kapitalisasi Renovasi dari Detail Aset → Tindakan: sumber biaya memakai Pembelian/tagihan yang ada, tanpa kas/utang/jurnal ganda; pekerjaan belum siap ditampung sebagai Aset dalam Pembangunan, kemudian penyesuaian nilai dan penyusutan prospektif. Oracle: bangunan Rp1 miliar, 120 bulan, setelah tiga bulan akumulasi Rp25 juta; renovasi siap Rp200 juta memberi nilai buku Rp1,175 miliar dan sisa 117 bulan bila umur tidak berubah.
- Penggantian dan penyusutan komponen: satu truk tetap satu baris aset, dengan badan dan bak mempunyai nilai/jadwal di detail. Bak baru Rp70 juta tidak menjadi kendaraan kedua. Nilai buku bak lama dikeluarkan berjejak menurut basis yang sah, bukan disamakan dengan harga bak baru. Penyusutan badan yang sudah tercatat tetap utuh.

Keduanya memakai satu mesin penyesuaian aset/jurnal; uji sintetis, review, bukti, cleanup serta gerbang rilis berlaku saat fase dimulai.


## Checkpoint lanjutan aset dan Sistem — belum rilis

Kontrak API/UI dan proyeksi register berada pada checkpoint lokal c43e3d9. Delta berikut menyegel komposisi aset hanya untuk fixture, memasang pada cluster sintetis baru dan menutup startup/sync/async/health/System-selector, transport Sistem genuine dan stale-dispatch setelah retur. Rincian exact dan batas bukti di QA-ASET-RETUR74-CHECKPOINT.md. Tidak ada push/deploy, CI penuh atau transaksi Beta. Paket tetap HOLD sampai semua tiga bagian lengkap dan QA lintas modul selesai; segel fixture bukan gerbang promosi Beta.

Sumber Retur Pengiriman belum ditagih telah direview PostgreSQL: gunakan mapper fisik _penyerahan_retur47 dan orchestration retur47/50, akun belum ditagih, FK versi46 dan satu lock Pesanan bersama tagihan48. Kuota invoice/reader53/_belum_tagih_pesanan54 harus mengurangi hanya retur efektif sebelum tagihan, bukan menyamar sebagai jumlah tertagih. Jangan membuka DP/PPN pengiriman tanpa kontrak coverage yang benar. Ini hasil review, belum implementasi.


## QA aset ditutup, paket tetap HOLD

Chromium390/1366 aktual menutup Simpan/Ubah/Hapus serta Batal dan isolasi, dengan4jurnal berjejak tanpa perubahan stok/jurnal asal; duaP2copy/statusotomasi ditutup oleh delta baca-saja. Semua lab runtime aset/compiler yang selesai telah diarsipkan dan dihapus sesuai manifest; protected source helpers tetap. Fragmen sumber unbilled74 sudah compile/rollback dengan215tabel/sequence/fungsi tetap, tetapi tidak memiliki kasus kapasitas positif pada fixture aset dan BELUM menjadi alur posting. Rincian/bukti/batas di QA-ASET-RETUR74-CHECKPOINT.md.

Titik lanjut: bangun adaptor orchestration/proof/reader kuota retur unbilled ke mesin47/50 dan invoice48/53/54, dengan fixture Pengiriman yang sah; kemudian event/coverage/cancellation/pending PPN–DP dan penutupan matriks pembayaran bersama. Tidak ada rilis parsial, fullCI atau transaksi Beta. Historical unit65 yang sudah disusutkan dan race masih gerbang nyata, bukan dianggap lulus dari fixture zero-depreciation.


## Checkpoint retur Pengiriman sebelum Tagihan — lokal saja

Source/deferred-proof/kuota dan planner/create bersama47/50 sudah diimplementasikan sebagai fragmen belumassembler. Satu create melalui dispatcher56 genuineA/TLS lulus pada fixture setelah perluasan katalog lot direview dan dipasang statis khususfixture. Retur4/10 memulihkan nilai stok52.000minor dan mengurangi belumditagih80.000minor; reader tagihan tersisa6, replay tanpa jurnal baru. Tidak ada invoice/AR/kredit fiktif. Ubah/Hapus, frozen-source historis, UI React/API Rust, race/cutoff, graphPPN/DP dan segel/operator paket final masih gerbang. Detail dan kegagalan yang dipertahankan: QA-RETUR-PENGIRIMAN74-CHECKPOINT.md. Belum push/deploy atau CI penuh; Beta fondasi92 tidak diubah.


Retur unbilled kini juga lulus SQL genuine Ubah4→2→Hapus dan replay, termasuk kegagalan deferred yang membatalkan pembalik/pengganti/stok/lot seluruhnya. Resolver frozen membedakan cutoff event dari basis valuasi. Dua review independen dan peta fixturehistory diperbarui; belum UI/browser, invoiceinteraction/legacyparity/race/cutoff, PPNDPgraph atau segel rilis. Rincian exact dan sequencegap yang dipertahankan tercatat pada QA-RETUR-PENGIRIMAN74-CHECKPOINT.md.

### Checkpoint 10 Desember — sambungan Retur, belum rilis

Lihat `QA-RETUR-PENGIRIMAN74-CHECKPOINT.md` bagian terakhir untuk bukti aktual, bukan status fixture aktif historis. Independent SQL38tahap mencakup invoice setelah retur dan lifecycle legacy invoice-return; lab selesai, bukti diarsip privat dan container dihapus. Adaptor React/API lokal bertambah: daftar/detail/form/riwayat dan pemulihan exact,12tes runtime tanpaDB serta27tes frontend transport sintetis lulus. Pin API masihNone dan shell/ingress belum terbuka; DTO/reader native dan browser→PG belum selesai. Tidak menganggap ini penyatuan pembayaran/PPNDP yang tuntas atau izin rilis parsial. Paket tetap HOLD sampai graph PPNDP, request recovery73, integrasi penuh dan gerbang pemulihan/rollout lulus.


### Checkpoint11Desember — kontrak PPN/DP dan API

Sumber61c3a06; adaptor SQL API Retur telah diuji genuine-role/TLS, alasan multiline diperbaiki pada writer/proof bersama. Lab API1 selesai/diarsip/dihapus. Rujuk QA-RETUR-PENGIRIMAN74-CHECKPOINT.md untuk bukti exact dan batas; paket tetap HOLD, tidak ada rilis parsial.

Review pajak independen65/66/70/71: DP pemasok adalah nominal utuh kas/uang muka, bukan hanya neto dan tidak mencatat PPN DP terpisah. Alokasi Drutang/CrDP; refund Drkas/CrDP, tanpa stok atau PPN. Sisa mengurangi alokasi dan refund tepat sekali. PPN tagihan aset66 memakai komponen sumber bersama60; konfirmasi belum_dicatat tetap diperlukan. Kasus PPN DP yang sudah dicatat tidak otomatis didukung. Anggaran74 masih helper scalar tanpa callsite bisnis; tidak boleh disebut graph tertaut selesai. Penjualan49 sudah mempunyai coverage/attribution/use/refund; refundDP kena pajak yang memerlukan pembatalan eksternal tetap ditahan. Integrasi harus memperoleh fakta efektif di bawah lock, bukan kapasitas dari cutoff laporan atau angka klien. Jangan membuat kebijakan pajak baru diam-diam.


### Checkpoint integrasi31 dan UI aktual

Lihat bagian terbaru QA-RETUR-PENGIRIMAN74-CHECKPOINT.md. Komposisi31 module3e51b41 dan metadatafixture disegel/direview; shell/API/ReactRetur lulusactualChromium desktop/HP lewat login dan alur staf, denganstok/jurnal/isolasi, tanpa mengulangcreateberACK. EmpatP2UI/UX ditutup lewatdelta baca-saja, bukan lifecycleulang. PaketbelumBeta; DPbudgetbridgec59 source-only, dan matrikspembayaran/race/asethistoris65/recovery/restoreoperator masihharusditutup. Satu rilis gabungan tetapberlaku.


### 11 Desember — alias pengakuan aset diperbaiki; komposisi final32 lokal

Ditemukan bug nyata saat pengakuan65: alias SQL `src` bertabrakan dengan variabel PL/pgSQL pada guard74. Error dikenal dan proof membuktikan event/claim/unit/invoice nol serta B tetap enam jurnal. Delta hanya alias `return_source74`, dengan owner/ACL/OID dan aturan transaksi tetap. Pengakuan yang sama dilanjutkan sesudah rollback terbukti; dua unit dibuat melalui facade resmi tanpa mengulang pesanan/penerimaan.

Komposisi32 memasukkan dua pemeriksaan anggaran DP pada graph canonical existing. Map konstan direview independen; modul `71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206`, katalog `4fe185ba07ffce79d51cb12cd0fc58de78969155ad33566388b57e897f51de5a`. Sepuluh lot pin dan core tetap. Rehearsal bersih73→32, rollback, install fixture dan genuine sync/async/health/System-selector lulus. Sebelas tes kontrak metadata yang terdampak lulus; tes bisnis/UI unchanged tidak diulang.

Metadata historis sintetis mengikuti precedent formal63 yang direview: hanya12 baris pada5tabel, bukan jurnal, tanpa perubahan clock atau kebijakan backfill. Worker Sistem asli kemudian membukukan Oktober untuk dua aset dan November untuk normal: tiga jurnal Rp1juta, akumulasi normal Rp2juta/NBV Rp98juta dan race Rp1juta/NBV Rp99juta. Kas/utang/stok dan tenantA tetap. Backup/restore 215tabel+sequence+katalog exact dan TLS dua role lulus. Dua urutan race memakai writer yang mengambil lock sendiri: return-first menghentikan worker; worker-first menolak retur20November P0003 tanpa retur/stop/kredit setengah. Retur normal setelah dua bulan merekonsiliasi gain Rp2juta. Tidak ada pengulangan retur normal yang telah ACK. Kegagalan harness dipertahankan dengan receipt versi terpisah.

Build final offline `89ea6f1aa67a` lulus, binary SHA `f09793815c40eb49865ba4dce8601bc7790ea7db43f65485b11605dfd6716cd9`. Compiler selesai diarsip privat lalu dihapus. Receipt agregat: `qa/direct_return74/INTEGRATED74-FINAL32-CHECKPOINT.json`. Runtime aplikasi lama sudah drained; dua fixture DB masih diperlukan QA, bukan sisa run selesai.

Status: **HOLD paket gabungan**, belum push/deploy/CI penuh. Six-writer native payments, coupled DP/PPN, invoice-transfer akun berbeda, delta runtime/recovery dan operator/rilis resmi masih gerbang. Bukti scalar/helper lama tidak disebut native positive. Safari/WebKit belum diuji. Koreksi/Hapus retur aset yang telah menghentikan penyusutan tetap tertahan secara eksplisit, bukan diklaim didukung.


### 11 Desember — gerbang QA paket ditutup; aturan dummy mengganti rehearsal tambahan

Enam bridge pembayaran lulus native: Biaya bayar/pembalik; Pembelian27 bayar/pembalik; Jasa terima/koreksi; PenerimaanPenjualan47. Setiap firstpositive memakai overlap lock dua koneksi genuine, dua ACK sama, satu jurnal per kejadian, explicitreplay dan benturan payload/perusahaan tanpa mutasi. Jasa A400+B100→A300 menyisakan600; sumber/pendapatan/PPN9910 dan B tetap. PembelianPB-2026-3 kembali ke saldoAPawal; stok/pajak/sumber tidak berubah. Rujuk PAYMENT74-NATIVE-{BIAYA-v2,PURCHASE-final32,SERVICE-v2,SALES}.json.

Invoice dariPengiriman kini terbukti memindahkan120.000minor dari12002 ke12001 setelah retur4/10, tanpa stok/HPP/pendapatan kedua. Penerimaan40000 menyisakanAR80000. Sourcehash tetap99f29fe6958bc7747d08db4589a638c2. Uji dua retur6 berebut sumber10 membuktikan satuACK dan satuP0003 di bawah lock sebenarnya; metadata periode pada DBrestore sintetis kemudian ditutup dan preview/writer ditolak tanpa jurnal setengah. Ini bukan bukti khusus pasangan retur-vs-invoice konkuren.

DPbudgetguard terhubung pada reader pemasok dan graphSales existing: native supplier20jt−refund8jt=sisa12jt minor; modern DP333minor menghasilkan net300/PPN33, jurnal kas/UM/PPN tepat dan stok tetap. Uncovered taxable refundpreviewP0003; external tax cancellation tetapunsupported. Receipt NATIVE74-DP-BUDGET-DELTA-final32-modern.json memakai ulang supplierproof yang lulus, tidak mengulangnya.

Runtimefinal binaryf097938.../sourcesf49ed57... actualChromium1366/390 masuk normal dan membaca3versi/4jurnal,0commands finansial. BuktiCRUD31 reused karena SQL/UI sama. Nativeasetworker+duaorderrace dan restore215tables tetapvalidterlingkup, bukan diklaimbackupfinalBeta.

Pak Wahid menetapkan bahwa sampai app selesai, migrasi rutin data dummy tidak perlu rehearsalhistori/fullbackup tambahan; boleh menghapus data dummy jika diperlukan. Keputusan dicatat di rebuild/ATURAN-PENGEMBANGAN.md. Operatorheavy financial74_maintenance dan fixture histori73 yang belum tuntas **tidak menjadi jalur rilis ini**. Payload SQL yang sudah teruji tetap atomic dan memeriksa skema; ditambah mutexcanonical selama pemasangan. Beta preflightb914e9de menunjukkan213tabel/schema73 tepat, prepared0, tiga tabelhistori terkait0; reset belum diperlukan.

Promosi menunggu targeted requiredchecks dan rolloutofficialweb+DBreader, lalu activation+runtimeversionreadback. FullCI NOT_RUN. Sesudah rilis terverifikasi, berhenti sesuai instruksiPakWahid dan analisis penyebab durasi; tidak membuka fitur berikutnya.
