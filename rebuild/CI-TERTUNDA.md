# CI penuh tertunda — Lajur

## Rilis PR24 — Hapus Faktur Jasa tanpa penerimaan, schema0021

Aplikasi `6acb4ab2808fddf095c482f55e6ea7a55bf95d71` dipush ke [PR24](https://github.com/hadimulyautama/lajur/pull/24), lalu tayang di satu Beta accounting existing. Deployment akhir `ee3e95ac-a446-41fb-bfdc-23eda95e44f5` **SUCCESS**; flag HapusFaktur1, schema0021/18modul. RuntimeSHA/hash55filePython `bd5fd25a2de1eea44fc39f9b2502e8552d4bb120e3df3715ba32e45a16abd66a` dan health200 cocok. Patch reader `b7cf4d09-1c83-4d63-8d6c-c563e1ef8dcd` hanya branch/commit web+flag0; patch aktivasi `5ee7d86e-8694-4020-ae33-7959f7898a32` hanya flag1. Tidak membuat layanan, mengganti DBservice/network atau mengubah produksi/Kledo.

Cara mencoba: Penjualan → buka faktur terbit tanpa riwayat penerimaan → **Hapus** → periksa piutang/pendapatan/PPN sebelum→nol, tanggal asal dan kas tetap → **Hapus** sekali. Batal tidak menyimpan. Seluruh versi menjadi Dihapus, hilang dari daftar aktif/piutang; **Riwayat faktur dihapus** menyimpan sumber, waktu, catatan dan tautan jurnal. Draf dan faktur dengan rawpenerimaan pada seluruh rantai belum didukung; versi historis/periode terkunci ditahan dengan alasan. Tidak menghapus fakta atau jurnal fisik.

| Bukti | Hasil dan batas |
|---|---|
| Tes terarah |55unit lokal PASS exact6acb4ab; [GitHub45784321095](https://github.com/hadimulyautama/lajur/actions/runs/45784321095) SUCCESS exact6acb. Readback hanya satu run targeted pada branch; fullworkflow428957709 disabled_manually, **fullCI NOT RUN**. PR24 tidak melaporkan requiredcheck pada branch; tidak mengubah proteksi atau melewati gerbang. |
| Inti bersama | Helper private INVOKER `balik_jurnal_berjejak` hanya mengubah snapshot baris menjadi mirror dan memanggil `posting_draf` existing (balance/periode/key/audit). Dipakai HapusFaktur dan HapusBiaya; adapter Biaya hanya satu blok mekanik dengan guardMD5prosrc0018. Owner/ACL/config serta aturan/status/pembayaran/replay Biaya tetap. Historical0018/0020 tidak diedit. Reuse dateasal ini tidak dipaksakan untuk retur/periodebaru yang kontraknya berbeda. |
| Oracle dan race pemilik | Dua item bruto1,31juta mirror neto1,2juta/PPN110rb; rantai1110→1332→777 hanya leaf777rb dibalik. Sources immutable, cash tetap, AR/aging/GL/cutoff cocok. Same/differentkey, Hapus↔receipt dan Hapus↔koreksi kedua urutan satu pemenang, kedua key lintas writer/inverse namespace/helperprivate, tenant/viewer/periodclosed/replayafterclosed/partialpaid, latefail seluruhrowsrollback PASS. ARrootA→leafB→Hapus memakaiB dan keduaARnol; sourceakun tidakpostable ditolak atomik. |
| Regresi helper Biaya | Kas berpajak multibaris, APparsial dan pembayaran yang dibalik:1/2/3mirror eksak, sumber utuh, ledger semua eventnetnol, completedreplay0write PASS. Injectedlatefailure sesudah dua mirror menggulung semua baris bisnis. Auditidentity sequence boleh gap pada rollback PostgreSQL; tidak diklaim gapless. Mastersfixture AR diarsipkan kembali. |
| QA independen browser | Native1366 Hapus multibaris bruto1,11juta saatPPNflag0 tetap membalik PPNsnapshot; native390 Hapusleaf777rb. Sebelum masing-masing Batal0write, satuPOST303, receipt sebelumassertion, replay303 tanpa tambahan; sumber/cash/receipt/chain utuh, AR/GL enamcutoff cocok.11kelompok guard; finalerror422 retainsescapednote, scaffoldsebelumdata, keyboard/44px, detail/audit/listdeleted dua ukuran dan NoJSconfirm+Batal PASS. Ini fixture, bukan hosted. |
| Delta frontend final | Source0b→6ac hanya handlerP0002→403 dan unit1; SQL/JS/markup/routes identik, reuseproof tersimpan. Frontend menemukan race hak dicabut yang menjadi500; QA final mengubah hak SETELAHprincipalbound/SEBELUMwriter, actualPostgreSQLP0002 menjadiHTTP403; role dipulihkan, rows/seq tetap. Dua nativeHapus serta freshDDL yang identik tidak diulang. |
| Fresh/restore independen | Fresh20→21 dua kali:51tabel bisnis lama dan3sequence tetap, reader20lama false/new20+21true. Restore15456:54tabel/3seq, definisi/owner/RLS/semanticACL/policy/index/column/constraint(conenforced)/reloptions dan principalbinding cocok. LaporanA/B enamcutoff/semuapage/aging/GL serta4completedcorrection+2completeddelete replay0write cocok. Dump684858byte SHA256`13a06768615a030d8c651cc47c5a0597ba14aa8452300f654d91e16d983a8c18`. PGFREE15455/56 nol; browser/server ditutup; lab/arsip dipertahankan. |
| Reader/backup Beta aktual | Reader21flag0 `91b9f9bd-de56-402b-b83e-f10a6cab8d18` SUCCESS/hash55/health200 di schema20; seluruh30deployment lama REMOVED sebelum DDL. Backup frozen schema20:52tabel/3seq,911326byte SHA256`6bc2480d7e9a12d46e73c6170e218352a6dce6e8166642386a072cb7531778f1`. Restore internal `lajur_restore_hapus_faktur_6acb4ab` cocok data/schema/metadata/ACL dan dikarantina tanpa CONNECTstaf/PUBLIC, ALLOW_CONNECTIONSfalse. Dump tetap internal `/var/lib/postgresql/lajur-release-hapus-faktur-6acb4ab/pre20-frozen.dump`, tidak diekspor. |
| Migrasi/aktivasi aktual |0021 COMMITTED sekali, payload`f6e968123c09e6b4fc119a5041c0c1e746c90f64c50d8ef929c9ae4885f22229`, renderer`fedb1e9ee3a6f833d5a1b20d48719994c6c9f2e814430fce6c5aab411b8dc639`. Guard DBdeployment9562/volume47a0.52tabel lama tetap kecuali registry,3seq tetap,2tabel baru kosong. Tepat5definisi berubah:2view, rootlock, centralguard dan HapusBiaya; owner/security/config/ACL lama cocok dan prosrc tiga fungsi cocok transformasi exact. ARdetail/GL A/B pada1/2/3Juli,25/26Nov/31Des sama. ROdefaultRESET sesuai prior[]. Flag0health200sesudah21, lalu flag1 resmi. |
| Hosted pascadeploy dan batas akses | Runtime55SHA/hash/flag1/health cocok;12GETHTTPS signed-out PASS (health/login200,10business401/no-store termasuk Hapus/riwayat). Pembukaan form contoh sebelum deploy berhasil melalui browser resmi pada PerusahaanContohA, namun Simpan ditolak automatic approval review SEBELUMeksekusi karena izin hosted langsung tidak ditemukan; tidak mencoba jalur tulis lain. ReadbackDB memastikan UUIDfixture belum ada dan0Hapus hosted. Pemeriksaan browser setelahdeploy belum berhasil karena koneksi tab tidak dapatdipulihkan; jangan mengklaim liveconfirm/POSTHapus sudah dicoba. |

Peran yang benar-benar ditugaskan pada irisan ini, semuanya sudah menyampaikan hasil sendiri: `/root/ui_invoice_delete` ahliUIvisual (source+gambar390/1366/error/fokus), `/root/ux_invoice_delete` ahliUXalur (desain+Kledobaca-saja), `/root/frontend_invoice_delete` rendering/akses/errorP0002, `/root/backend_invoice_delete` writer/kontrak/helper, `/root/architecture_shared_reversal` batasmodul/inti, `/root/accounting_correction20_resume` oracleakuntansi source+bukti, `/root/appsec_invoice_delete` isolasi/ACL/HMAC, `/root/qa_correction20_resume` browser/fresh/restoreindependen, dan `/root/sre_correction20_resume` sourceoperator/rollback. Root satu penulis implementasi, koordinator dan pelaksana rilis; QA bukan deployer. Technology-stack, finance/HPP, pajak dan DBA tersendiri tidak ditugaskan ulang pada irisan ini; jangan disebut aktif atau dipindahkan dari instance lama. PostgreSQLfixture/restore dikerjakan QA independen; sourceoperator ditinjau SRE.

Acuan tetap REGISTRI-FITUR.md. Review Kledo akun nyata read-only hanya dua status Lunas terkaitpengiriman dan BelumDibayar: aksi Bagikan/Print/KirimTagihan terlihat; TambahPembayaran/tautanPembayaranKas terpisah di bawah, auditTerakhirdiubah terlihat. Ubah/Hapus/Duplikat tidak tampak pada dua detail/sesi itu; jangan menyimpulkan status/hak lain. Dokumen resmi dan permintaanWahid tetap mendasari kebutuhan tigaaksi; tidak membuat peta kedua atau meniru layout. Lajur source mengelompokkan aksi faktur terpisah dari penerimaan.

Bukti privat QA `/private/tmp/lajur-invoice-delete21-qa-jw6d1z49/REPORT-QA-HAPUS-FAKTUR21-FINAL.md`, `qa-final21.json`, `reuse21-proof.json`, `restore21-proof.json`, `closure21.json`. Owner `/private/tmp/lajur-hapus21-final-owner-r686bp9w/`: owner21-oracle/races21/biaya-shared21/biaya-rollback21/ar-accounts21/owner21-final-reuse. Dua interupsi harness (allowlistP0002 dan setupdraf/privateauditlookup) dipulihkan hanya pada kasus tersisa; transaksi finansial selesai tidak diulang. Prototype15453 dengan payloadawal disimpan terpisah, bukan bukti final; final15454 memakai freshpayloadhelperbaru. QAlocator/scaffoldfont timeout diselesaikan di harness sebelum write terkait. Operator `/private/tmp/lajur-release-hapus-faktur-6acb4ab/` menyimpan release-gates/evidence, reader-runtime/deployments, backup20-restore-verified,0021-receipt,post21-verification,unfreeze21,web-runtime-final,https-signedout-final,final-schema-readback dan hosted-new-fixture(blocked). SRE menangkap comparator md5definisi-vs-prosrc sebelummutasi; comparator diperbaiki dan source diterima sebelum operator dijalankan.

**Batas dan recovery:** Hapus draf, sumber dengan rawpenerimaan, perubahan tanggal dan pemulihan dokumen lewatUI belum tersedia. Screenreader/fullWCAG, seluruhkeyboard, transaksi hosted dan fullCI belum diuji. Tanggal native di formexisting masihlocale; formkonfirmasi/teks memakai DD-MM-YYYY. Setelah COMMIT21 recovery hanya **reader21/flag0 atau fix-forward**; jangan rollback6ac→7639/reader≤20 atau menimpa aktivitas baru dengan backup pra21 tanpa rekonsiliasi. FullCIportable0014–0021 tetap tertunda; hasil terarah dan pengecualianPR19 tidak menggantikannya. Izin Simpan/Posting contoh online menunggu persetujuan langsung akibat penolakan otomatis; tidak menahan rilis yang gerbang sintetis/runtime-nya sudah lulus.

## Rilis PR23 — Koreksi Faktur Jasa tanpa penerimaan, schema0020

Aplikasi `7639d73acac39d255a9ecbc5d039e95b4211b2d2` dipush ke [PR23](https://github.com/hadimulyautama/lajur/pull/23), kemudian tayang di satu Beta accounting existing. Deployment akhir `a4c9ced1-f028-434b-ace8-195d31498a89` **SUCCESS**; flag Koreksi Faktur1, schema0020/17modul. SHA runtime, hash52filePython `6cedcd8c3bd42afaed8b2e35d947d825e8236a125a3ab49971e4f663414316ae` dan health200 cocok. Patch reader `35d931f8-c92c-414d-a9ac-68a4af4f481f` hanya branch/commit web+flag0; patch aktivasi `079f479c-9312-41b1-a092-b043087eb139` hanya flag1. Tidak ada staged change tersisa, layanan baru, perubahan DBservice/network atau businessPOST hosted.

| Bukti | Hasil dan batas |
|---|---|
| Tes terarah exact | 49unit terpilih lokal PASS pada097 dan763; [GitHub45774379339](https://github.com/hadimulyautama/lajur/actions/runs/45774379339) SUCCESS exact7639d73. FullCI **NOT RUN**. Workflow penuh428957709 tetap disabled_manually; hanya targeted430403605 aktif. PR23 tidak melaporkan requiredcheck pada cabang tujuan; tidak mengubah proteksi atau bypass gerbang. |
| QA browser independen | NativeChrome390/1366 di fixture15450/schema20: empat Simpan finansial memiliki receipt; koreksi berulang, hapus-item saja/noJS, perubahan pelanggan/akun piutang, retry dan rekonsiliasi PASS. Bukti finansial097 dipakai ulang untuk763 dengan source/AST/JS/SQL identik kecuali tiga barisSTYLE; retest longcaption390/1366 final tanpa overflow PASS. Batal/pratinjau/tambah/hapus/pencarian tidak membukukan. Stale AJAX final: respons valid lama dilepas setelah422 terbaru, token tetap kosong dan Simpan nonaktif; nol businesswrite. |
| Guard dan akuntansi | 16kelompok HTTPguard PASS. Oracle brutoPPN1.110.000→1.332.000→777.000, mirror eksak, sumber utuh, satu leaf/nomor logis dan GL seimbang. Receipt efektif100rb sesudah koreksi receipt menyisakan677rb; akun piutang sumber nol saat mapping berubah. Namespace empatkey, retry/race/receipt-vs-correction, stale master, periode/viewer/tenant, PPNpause sumber/usulan dan rollbackakhir PASS. Gap identityaudit439→441 pada rollback dicatat, baris bisnis/nomor transaksional tetap. |
| Fresh dan restore sintetis | Fresh19→20 dua kali tanpa repair; tabel bisnis lama/3sequence tetap, newtables kosong, gate readerlama gagal dan readerbaru lulus. Restore independen15452:52tabel/3sequence, data/metadata/owner/RLS/ACL/constraint/reloptions serta laporan A/B enamcutoff cocok;4completedreplay nol tambahan. Dump657360byte SHA256`f2dd4bba2feb2308b80c3542a0733fc4394dd1b0a8424b5b1c676e2d3da9b2e4`. PGFREE15450/15452 nol; browser/server ditutup dan lab+arsip dipertahankan. |
| Reader dan backup Beta aktual | Reader20flag0 `ff4ed10f-74e6-4010-ade1-6654ccfb0a72` SUCCESS, hash52file/health200 pada19; seluruh28deployment sebelumnya REMOVED sebelum migrasi. Backup frozen schema19:50tabel/3sequence,845377byte SHA256`e3bea2952f6297bcaf7d0c712547b3f51cd51e28602c82ac700770fdf65f0158`; restore internal `lajur_restore_faktur_7639d73` cocok seluruh snapshot/metadata/ACL dan dikarantina tanpa CONNECT staf/PUBLIC, ALLOW_CONNECTIONSfalse. Dump tetap di DBservice `/var/lib/postgresql/lajur-release-faktur-7639d73/pre19-frozen.dump`, tidak diekspor. |
| Migrasi dan aktivasi aktual |0020 COMMITTED sekali, payload`5b05ba89c8d4e07073c625ee2dab0989748e42087e647399fe3a7d5af4b9f4cb`, renderedPSQL`64ec03164c887d6093ee50d70a653d5b552bc3f0dc104097121df02dc88ad980`. Operator guard DBdeployment9562/volume47a0.50tabel lama tetap kecuali registry,3sequence tetap,2tabel baru kosong, hanya2fungsi lama berubah sesuai kontrak. ARdetail/GL A/B pada1/2/3Juli,25/26Nov/31Des sama; RORESET sesuai prior[]. Reader20flag0 health200 sesudah20, lalu aktivasi1 resmi. |
| Hosted pascadeploy | SHA/hash/flag1/health cocok,9GETHTTPS tanpa cookie PASS (health/login200,7business401/no-store). Browser resmi sesi sah: detail→Koreksi faktur→form siap→Batal→detail PASS; aksi Koreksi dan Duplikat tampak, Hapus jelas belum tersedia. HanyaGET, tanpa mengisi/periksa/simpan/posting/membalik transaksi hosted. Scaffold sebelum data terlihat. |

Penugasan aktual gelombang penutupan: `/root/accounting_correction20_resume` membaca oracle PostgreSQL15451 secara READ ONLY dan menerima cakupan unpaid; `/root/qa_correction20_resume` menutup browser respons usang, restore15452 dan laporan independen; `/root/sre_correction20_resume` menerima source operator setelah ACL/inventori/metadata diperbaiki. Ketiganya selesai; QA bukan pelaksana deploy. Root satu penulis aplikasi, koordinator dan pelaksana rilis. Review UI/UX/frontend/backend/DBA/AppSec sebelumnya dipakai sesuai source yang diverifikasi, bukan diklaim instance lama pindah atau aktif kembali. Finance/HPP, pajak, architecture dan technology-stack tidak ditugaskan ulang pada gelombang penutupan ini.

Bukti privat QA `/private/tmp/lajur-invoice-correction20-qa-6jjsagox/REPORT-QA-CORRECTION20-FINAL.md`, `qa-final.json`, `reuse-proof.json`, `restore20-proof.json`; owner `/private/tmp/lajur-faktur-0020-final-owner-yucz1fo2/owner-oracle.json`, `owner-oracle-provenance.json`, `owner-guards.json`. Label15449 yang salah pada oracle asli dipertahankan dengan provenance15451/CID dan readback independen. ReceiptFAIL awal karena locator baca-saja tetap disimpan; closure berikutnya menutup kasus tersisa tanpa mengulang empat Simpan. Restore yang responsnya terputus diperiksa outcome-nya, hanya perbandingan/replay tersisa dilanjutkan; dump/restore tidak diulang. Operator `/private/tmp/lajur-release-faktur-7639d73/`: release-gates/evidence, reader-deployments/runtime, backup19-restore-verified,0020-receipt,post20-verification,unfreeze20,web-runtime-final,https-signedout-final,hosted-browser-readonly dan final-schema-readback.

**Batas dan recovery:** hanya faktur terbit leaf tanpa rawreceipt sepanjang rantai, periode asal terbuka. Koreksi sebagian/lunas/pernah menerima, perubahan tanggal transaksi dan Hapus faktur belum didukung. Effective-zero rawreceipt, screenreader/seluruhkeyboard, businessPOST hosted dan fullCI belum diuji. Tanggal form koreksi DD-MM-YYYY; inputnative CatatPenerimaan masih mengikuti localeChrome sebagai gap existing. Setelah COMMIT0020, recovery hanya **reader20/flag0 atau fix-forward**, jangan rollback1d/c89/reader≤19, bahkan sebelum koreksi pertama. Backup pra20 tidak boleh menimpa aktivitas baru tanpa rekonsiliasi. FullCI portable0014–0020 tetap tertunda; targeted dan pengecualianPR19 bukan fullPASS. Hapus faktur menjadi irisan berikutnya, persediaan/HPP tetap ditunda.

## Rilis PR22 — Duplikat Faktur Jasa 1d73904 tayang, schema0019 tetap

Aplikasi `1d739040eb8b7f0a8890bb8fa7295d55a9ea9f1f` dipush ke [PR22](https://github.com/hadimulyautama/lajur/pull/22) dan dideploy ke satu Beta accounting existing. Deployment `aeca61e5-d488-49fc-8e02-3af327ccfb3e` **SUCCESS**. Runtime SHA dan hash48filePython `0618eea737d741c07c2f08df66b57dee2251dcac99f063581aacdd319352b2c0` cocok, health200; flag koreksi penerimaan tetap1. Patch resmi `f88d46cd-5214-40ab-95f4-a8093fb6cf60` hanya branch+commit web, tidak ada perubahan variabel/database/network atau staged change tersisa.

| Bukti | Hasil dan batas |
|---|---|
| CI terarah exact | [45758466929](https://github.com/hadimulyautama/lajur/actions/runs/45758466929) SUCCESS exact1d73904.22unit terpilih lokal PASS;4unit receipt sebelumnya PASS pada c11 dengan file receipt identik pada final. FullCI **NOT RUN**. Workflow428957709 tetap disabled_manually; hanya targeted430403605 aktif. Tidak menjalankan ulang workflow atau memasang manualmain. Readback PR tidak melaporkan requiredcheck; tidak bypass gerbang. |
| QA browser independen | Exact1d73904, localhost15448/schema19, native390/1366 dari daftar→detail→Duplikat. Dua Simpan masing-masing satu draf baru+retry303 tanpa tambahan. Cari/tambah/hapus baris/Batal0writes; input dapat diubah, target/keybaru/rev0, nomor/pembayaran/jurnal sumber tidak disalin; source/GL/receipt hash tetap. Enter pada aksi diuji; bukan seluruh urutan Tab atau screenreader. |
| QA guard | PPNpaused hiddenmode/version+search/Batal0writes; sumber tenantB tidak terbuka. HTTP40item/211fields200,212fields422,CSRF403,wrongcompany409,tenantB404,viewerGET/POST403; perubahan flagPPN1→0 saatSimpan409 mempertahankan isian/konteks tanpa write. Viewer dikembalikan ke kondisi awal. |
| Penutupan lab | PGFREE15448: nol koneksi lain. Tepat2draf/audit baru dan nomor yang terkait; seluruh sourceinvoice/audit setelah mengecualikan2draf cocok baseline. GL/receipt/seluruh tabel bisnis lain serta sequence tetap. Container contoh dipertahankan; tidak mengulang transaksi saat harness gagal. |
| Review terpisah | Akuntansi dan backend menerima sourcecopy allowlist/inputmentah, idempotensi writer normal dan RLS. Frontend menemukan racePPN yang menghilangkan isian; final1d memperbaiki render409 dan unitnya. UI melihat screenshot390/1366 sendiri: toolbar/notice tidak overlap/clip/overflow. UX memberi acceptance langkah/Batal/objekaksi. SRE menerima scope render/form tanpa migrasi. |
| Hosted pascadeploy | Runtimehash/SHA/health cocok;8GETHTTPS tanpa cookie PASS (health/login200,6business401/no-store termasuk Duplikat). Browser resmi pada sesi sah membuka detail→Duplikat→form belum disimpan→Batal→detail PASS. Hanya GET, tidak mengisi, Simpan, posting, membalik atau mengubah transaksi hosted. |
| Data dan rollback | Tidak ada migrasi, writerSQL, dependensi/start/build berubah. Tidak memerlukan freeze/backupDB baru untuk irisan form ini. Schema0019 tetap; recovery aplikasi pin c89/schema19, jangan reader≤18. Backup pra19 lama bukan rollback data schema19. |

Peran yang benar-benar ditugaskan pada irisan ini: `/root/ui_sales_actions` (visual), `/root/ux_sales_actions` (alur), `/root/frontend_sales_duplicate` (render/error), `/root/backend_sales_duplicate` (kontrak/guard), `/root/accounting_sales_actions` (oracle), `/root/qa_sales_duplicate` (browser+PG independen), `/root/sre_sales_duplicate` (rilis/rollback); seluruh review selesai. Root tetap satu penulis aplikasi, pemilik implementasi/rilis dan koordinasi. Spesialis architecture/technology-stack/finance-HPP/pajak/DBA/AppSec tersendiri tidak ditugaskan ulang pada irisan ini; jangan disebut aktif atau dipindahkan dari instance lama. QA bukan pelaksana deploy.

Bukti privat: `/private/tmp/lajur-sales-duplicate-qa-jggw0tb4/REPORT-QA-SALES-DUPLICATE.md`, `qa-final.json`; dua financialcase di `run-1795668799147746000/checkpoint.json`, browser remaining di `run-1795668930316878000/result.json`, HTTPguard di `run-1795669001733371000/result.json`, penutupan di `run-1795669053511002000/PGFREE15448.json`. Operator `/private/tmp/lajur-release-sales-1d73904/` memuat release-gates.json, runtime-final.json dan https-final.json. Kegagalan awal harness (flag sebelumimport, scaffoldbarrier, namafilehttp.py) tercatat sebelum write terkait; dua Simpan yang sudah sukses tidak diulang.

**Batas:** posting salinan baru, sumber draf/lunas/periode terkunci secara terpisah dalam browser, seluruhkeyboard/screenreader, dan businessPOST hosted belum diuji. Nativeinputtanggal masih mengikuti locale; targetsentuh receipt44px dan formpadat tetap gap UI existing. Koreksi/Hapus faktur belum tersedia; Koreksi penerimaan bukan Koreksi faktur. Persediaan/HPP ditunda sampai gap aksi faktur prioritas ditangani. CI penuh portable0014–0019 masih tertunda, bukan ditutup oleh targeted atau pengecualianPR19.

## Rilis PR21 — c89b069 tayang, schema0019

Aplikasi `c89b069a3a047692c1f29bbb30f50c5937b311d3` sudah dipush ke PR21 dan tayang di Beta accounting. Deployment aktif `57e2e03d-472a-4a07-bd31-0461b9842363` SUCCESS; koreksi penerimaan1, Hapus1/Ubah1/Doc1. SHA runtime dan hash47filePython `8e9c0cb1297cc1f2ccd842797691d143044434f968e16fbe6b317d51adcf0bdd` cocok. Tidak ada staged change tersisa. Rilis dilanjutkan26Nov setelah Mac tersambung, dengan readback patch sebelum mengulang permintaan deploy yang terputus.

| Bukti | Hasil dan batas |
|---|---|
| CI terarah | [45670900334](https://github.com/hadimulyautama/lajur/actions/runs/45670900334) exactc89 SUCCESS.58unit terpilih lokal PASS pada d026; c89 hanya menambah satu aturanCSS. FullCI NOTRUN; portable0014–0019 dan workflowmanualmain tetap tertunda. Tidak meminjam pengecualianPR19 atau menyamakan targeted dengan full. |
| Akuntansi/backend/UX | Review independen menetapkan tanggal penerimaan asal, pembalik eksak, akun piutang snapshot dan fingerprint seluruh penerimaan. Oracle1juta/A400rb/B100rb: ganti rekeningA→sisa500rb; A300rb→sisa600rb. B, invoice, pendapatan/PPN dan jurnal sumber tetap. |
| QA browser | Dua nativeSave d026:390ganti rekeningA dan1366nominalA300rb, masing-masing303+receipt sebelum assertion. Jurnal/cutoff/bank/AR serta replay303 tanpa duplikasi PASS. Batal, retain/error, stale/JSON/HTTP recovery dan paidGET diuji; simulasi dibedakan dari server nyata. Fixture inti PPN0; noJS sampai tinjauan/Batal, bukan posting tanpaJS. |
| UI final | QA menemukan hiddenbutton tertimpa CSSumum. C89 hanya menambah `.receipt-actions button[hidden]{display:none}`; seluruhASTlain/JS/SQL/rute identik dengan d026. Retest baca-saja390/1366normal, actualbadreview422→Periksa→Saveenabled→Batal, dan1366noJS PASS,0commit tambahan. Dua transaksi d026 dipakai ulang secara eksplisit. UI visual melihat screenshot HP/desktop sendiri. |
| Oracle/guard pemilik | PPN bruto1,11juta sisa610/710rb tanpa mengubah snapshot/revenue/VAT; cutoff/GL, retry serentak, receipt/correction race, staleFP, tenantB/viewer, namespace dan periode PASS. Injected final failure menggulung semua. Regresi Biaya: duaA/B111rb, bayar30rbA; A20rb ditolak tanpa pindah alokasi, A50rb sah. |
| Fresh/restore sintetis | QA independen fresh18→19 dua kali tanpa repair,48tabel lama tetap kecuali registry;3sequence state/params tetap. Restore19 mencocokkan50tabel, owner/RLS/ACL/constraint termasukconenforced/reloptions/sequence; laporan5cutoff A/B dan10completedreplay0write PASS. Gate reader18 sebelumTRUE/sesudahFALSE pada konfigurasi fixture. |
| Reader dan drain | Reader19flag0 `c4e71399-dbc1-4120-a8eb-f8d22a4352c5` SUCCESS; hash47file/flag0/health200 pada18 PASS. Seluruh25deployment lama REMOVED, termasuk e086; baru kemudian freeze/backup/migrasi. LegacyBiayaTerutangflag1 teramati pada runtime target. |
| Backup aktual Beta | Schema18,785425byte SHA256`e684e7177a5e2a5d303b10c6fa90b9bc178c30f1b7fc258d9c05fd9947a8d3d2`. Dump tetap internal serviceDB di `/var/lib/postgresql/lajur-release-receipt-d17f158/pre18-frozen.dump`. Restore `lajur_restore_receipt_d17f158`:48tabel+3sequence, seluruh definisi/schema/owner/RLS/ACL/constraint/reloptions cocok; CONNECTidentity/A/B/PUBLIC ditolak, ALLOW_CONNECTIONSfalse. Quarantine dilakukan dalam finally juga bila restore gagal. Tidak ada ekspor data atau layanan duplikat. |
| Migrasi aktual |0019sekali COMMITTED, payload`eb04f2c85a21970f38e31c1c88feda3efd14082e8ffbf5c72c293708b31f6b40`, renderedPSQL`260bf23d38b483c43334a441dcdab6a71c1766f31586a85149e815bd7a193b71`. Operator terikat DBdeployment9562/volume47a0, exactHEADc89/clean. Frozen source cocok backup;47tabel bisnis lama tetap, registry19 valid,3sequence tetap, ARdetail/GL A/B pada1/2/3Juli,25Nov/31Des sama. Pengaturan tulis dipulihkan RESET sesuai prior[]. |
| Aktivasi/HTTPS | Runtime setelah19flag0 tetaphealth200, lalu hanya flagkoreksi1 diterapkan lewat patch resmi. Deployment akhir57e2 SUCCESS. SHA/hash/flag1/health cocok;10GETHTTPS tanpa cookie:health/login200 dan8rute bisnis401/no-store, termasuk piutang dan koreksi penerimaan. Hosted setelah login tetap BELUMDIUJI; tidak ada businessPOST hosted. |

Persiapan folder backup pertama gagal PermissionError sebelum koneksiDB/freeze. Outcome diperiksa: schema18, tanpa overrideRO, tanpa19/restoreDB. Folder khusus kemudian dibuatpostgres:postgres700 dan pipeline berhasil; tidak ada pengulangan migrasi atau dump yang sudah tercatat. Log kegagalan dipertahankan. Ini kendala operator yang ditutup, bukan kegagalan journal writer.

Bukti operator privat `/private/tmp/lajur-release-receipt-d17f158`: release-final.json,reader-runtime.json,backup18-restore-verified.json,0019-receipt.json,post19-verification.json,unfreeze19.json,web-runtime-final.json,https-signedout-final.json. QA browser final `/private/tmp/lajur-receipt19-c89-readonly-qa-uvs1_0yc/REPORT-QA19-FINAL.md` beserta reuse-proof/closure-final/PGFREE15445; fresh `/private/tmp/lajur-penerimaan-0019-fresh-qa-3obe_b6f/fresh-proof.json`; restore `/private/tmp/lajur-penerimaan-0019-restore-qa-_a2bbw3e/restore-proof.json`. Lab/receipt dipertahankan, seluruh proses QA ditutup; dua transaksi finansial tidak diulang saat reconnect.

**Batas/lanjutan:** hosted setelahlogin dan fullCI belum diuji. Nativeinput tanggal Catat penerimaan masih mengikuti locale browser (P2 existing), sedangkan tanggal koreksi read-only DD-MM-YYYY; judul kartu berulang P3. Koreksi tanggal/pelanggan/faktur, pembatalan total penerimaan dan retur belum termasuk. Sejak0019COMMITTED, recovery wajib reader19/flag0 atau fix-forward; jangan rollback reader≤18. Berikutnya fondasi persediaan per gudang/HPP dari baseline rilis ini, dengan data sintetis dan QA independen.

## Rilis PR20 — e08664e tayang, schema0018

Perintah terbaru Pak Wahid adalah push dan deploy. Aplikasi `e08664e583b37a1ebe21c8cd812ec27a590ea462` sudah dipush pada PR20 dan deployment akhir `f87a9290-898f-47e8-ab0f-a2e9d06c74e4` berstatus SUCCESS. Runtime Hapus1/Ubah1/Doc1 dan fingerprint45filePython `cde1e46593feea6739d8953cfcae3e0671d80794f7e62a4fbbdbad7bd128e287` sama dengan source kandidat. Ini rilis melalui gerbang relevan yang benar-benar lulus di bawah, bukan klaim CI penuh atau penerapan otomatis pengecualian PR19. CI penuh tetap NOT RUN; main/workflow lama tidak diubah atau dijalankan ulang.

| Bukti rilis | Hasil sebenarnya |
|---|---|
| CI exact | Targeted GitHub45653221717 pada591ae70 dan45656447069 padae08664e SUCCESS; seleksi107unit lokal lulus. Cakupan otomatis mengecualikan PG/Chromium/restore/full; buktinya terpisah. Percobaan lokal pertama tertahan sandbox temporarydirectory lalu diselesaikan dengan izin filesystem yang sesuai, tanpa melemahkan assertion. |
| QA browser Hapus | Exact591/443blob, lima nativeHapus(cash390,partial1366,paid390,reversed1366,draft390), masing-masing303+receipt sebelumassertion;8mirror, immutable originals, actor/tenant,6cutoff perakun/rawGL/buku/rincian PASS. Batal/scaffold/signedout/companyB, daftar/search/KasBank aktif, audit/jurnal, staleactions/replay dan flagoff PASS. Staf nonadmin tidak tersedia, belum diuji. |
| UI penutupan | QA menemukan nomor64 meluber pada paragraf jurnal390. Ahli UI melihat pixel sendiri; e086 mengubah tepat1return journal_detail dengan class/CSSwrap. Arsip443blob total;442selainweb.py identik/ASTlainidentik, jadi finance591 dipakai ulang secara eksplisit. Retest baca-saja e086 original/mirror390/1366 utuh, DD-MM-YYYY, escape dan46business+sequence tetap PASS,0native baru. Bukti591 tetap memuat FAIL yang semula. |
| Restore sintetis18 | Arsip560339byte SHA256f332b12a9a27e63319145533496fe9dcf21e5a83e505bdb178de2b6ca4df0cd7 dipulihkan ke lab15443.48tabel+sequence/schema/owner/RLS/trigger/view/ACL cocok setelah hanya role_oid dinormalisasi menurut role_name; A/Bcutoff dan completedHapusreplay tanpa tulis PASS. |
| Backup aktual Beta | Schema16,723471byte SHA256`0a095051f0e4b408f3fcfd73c6983412d475b65458bc62ddfb13161e6fc62e37`, tetap di volume serviceDB Beta. Restore internal `lajur_restore_591ae70` dicabut CONNECT staf/PUBLIC dan dikarantina ALLOW_CONNECTIONS=false.46tabel,3sequence(state+parameter), owner/RLS/function/trigger/policy/view/index/column/constraintflags dan semanticACL cocok. Tambahan142relkind/reloptions serta gate source/restoredA/B PASS. Tidak mengekspor dump atau membuat layanan baru. |
| Perbaikan comparator | Strict pembandingan awal gagal karena UNIONkey bertipe name terpotong63 dan serializer CHECKnestedAND berbeda. Casttext+keyunique, pg_get_constraintdef(pretty=true) dalam search_pathpg_catalog, seluruh flagtermasukconenforced serta grantor/grantee/grantoption tetap dibandingkan. Data/ACL tidak diubah. Backup/restore tidak diulang; sumber dibekukan kembali dan cocok dengan restore existing. SyntaxError awal pada probe tambahan terjadi sebelum koneksiDB, diperbaiki/compilelokal, lalu lulus. Penulisan selalu dipulihkan melalui finally. |
| Reader dan drain | Deploy `ea468943-31a2-4cc2-a555-1dd723276e68` SUCCESS e086/Hapus0; runtimehash/health200 pada schema16. Deployment lama81 dan seluruhdeploymentsebelumnya REMOVED; satuSUCCESSreader baru terverifikasi sebelum17/18. |
| Migrasi |17 lalu18 masing-masingsekali COMMITTED, payload17`b698ff14…da319`,18`0ea44d0a…e69f`. Wrapper operator terikat project/env/DB9562/volume47a0 memberi PGOPTIONSread-write hanya pada operator, staf dibekukan. Sumberfreezeakhir cocokbackup;46tabel lama diperiksa,45selainmigrasi_modul tetap dan marker17/18 divalidasi,3sequence state tetap. GateA/B/context/jurnalseimbang dan APbook/detail25Nov/31Des tidak berubah PASS. Tidak memposting transaksi bisnis hosted. |
| Aktivasi | Jeda tulis dikembalikan RESET sesuai prior[], reader tetaphealth200 pada18, lalu hanya Hapus1 diaktifkan lewat deployakhirf87a9290 SUCCESS. Runtime source/flag/hash dan HTTPShealth/login200 terverifikasi; Biaya/KasBank/Penjualan/Hapus/arsip/audit signedout401/no-store. Tidak ada auth-staf/POST hosted yang diklaim. |

Receipt operator privat di `/private/tmp/lajur-release-591ae70`: backup-restore-verified.json,backup-options-verified.json,reader-deployments.json,reader-runtime.json,migration-receipts.json,post18-verification.json,final-unfreeze.json,web-runtime-final.json,https-signedout-final.json. Backup/schema/receipt dengan snapshot data tetap internal serviceDB. QA tersendiri: `/private/tmp/lajur-hapus18-independent-qa-3cprhraz/REPORT-QA18-591.md` dan `/private/tmp/lajur-hapus18-ui-e086-independent-qa-3o6p3yy2/REPORT-RETEST-e086.md`. Lab PGFREE; container contoh dan seluruh receipt dipertahankan, browser/server/caffeinate QA ditutup. Gangguan Mac selalu dilanjutkan sesudah membaca outcome, bukan mengulang Hapus baru.

QA publik mandiri melalui CUA Chrome resmi juga menutup login390/1366(label/visual/Tab) dan pemulihan signedout390 pada Hapus/arsip→Masukkembali/login. Signedoutdesktop BELUMDIUJI karena sesi aktif terdeteksi; QA menghentikan rute terlindungi, tidak membuka data finansial, mengisi/menyimpan kredensial, submit, logout atau clearcookies. TabQA ditutup dan viewport dipulihkan. Laporan `/private/tmp/lajur-release-591ae70/independent-public-smoke.md` terpisah dari8GETHTTPS cookie-free milik pemilik.

**Batas:** transaksi hosted setelah login dan staf nonadmin BELUM DIUJI; fixture bukan Beta. Ubah sumber utang yang kemudian seluruhnya lunas, Hapus formatlama0007/KasBankraw, Print, serta parity/migrasi histori di luar cakupan tetap gap. Sejak18COMMITTED, recovery wajib reader18/e086/Hapus0 atau fix-forward; reader≤17 gagal metadata bahkan sebelum Hapus pertama. Jangan rerun17 di atas18, menghapus jurnal asal, rollbackke81, atau memulihkan backup lama menimpa aktivitas baru tanpa rekonsiliasi. FullCIportable0014–0018 dan pemasangan workflowmanualmain tetap tercatat tertunda, bukan ditutup oleh targeted.

## Checkpoint kandidat17/18 sebelum rilis — historis

Ubah seluruh-item Bayar Langsung diuji mandiri pada bb67cb5: dua nativeSave390/1366, oracle186k→161k→72.2k, 2jurnal/4keys tiap koreksi, replay/konflik, immutable sumber/SELF/AP0 dan Batal/isolasi. QA menemukan overflow nama rekening40huruf; patch UI terarah dan tanggal459d7ff/bd446da diretest mandiri tanpa Save tambahan: lebar tepat390/1366, DD-MM-YYYY dengan hiddenISO, disclosure keyboard dan aksi item PASS. Bukti laporan `/private/tmp/lajur-direct0017-independent-qa-tg3nvufh/REPORT-QA17.md` dan `/private/tmp/lajur-ui-bd446da-independent-qa-ey0xmdx7/REPORT-RETEST-bd446da.md`; masing-masing dibedakan SHA, bukan full CI atau hosted.

Hapus0018: satu konfirmasi plainHapus/catatanopsional. Tombstone root + mirror exact currentleaf dan semua PAY/REV pada tanggal asal, atomik; daftar/search/KasBank aktif mengecualikan root, rawGL tetap audit dan saldo kembali. Arsip terpisah memuat waktu/catatan dan tautan asal/pembatalan. Draf0GL. Flagoff menutup tulis sambil tetap memahami hasil Hapus. Source ditinjau backend, frontend, akuntansi, AppSec dan DBA secara terpisah; bukan klaim mereka menjalankan DB.

Pemilik menguji pada lab sintetis15441: unpaid, partial setelah koreksi, paid, PAYdibalik, mixed, draft; replay/konflik/tenant; periode tertutup dan kegagalan faseakhir rollback; timeline PAYmundur/mendatang+REV AP212/112/212/192k→0, saldo semua akun dan rincian/buku/kontrol sama dengan baseline sebelum sumber pada6cutoff; oracle PPN mixed bankA+111k/B+30k/AP−45k/beban−175k/VAT−11k, serta allcashPPN. Crossnamespace parent/child ditolak Faktur/canonical dan arah sebaliknya; PAYdateclosed saat expensedateopen menggulung seluruh mirror, periode dipulihkan; dua samekeykonkuren menghasilkan1receipt/1mirror. HTTP login→Save→daftar/detail→Hapus/Batal→303/replay, CSRF/company, noteescaped, audit, flagoff PASS. Operasi saat Mac putus dikonfirmasi receipt303 dan logEXIT0 sebelum dilanjutkan, tidak diulang.

Kegagalan awal alias SQL INSERTchild menggulung Hapus; writer lokal yang belum rilis diperbaiki dan marker fixture diperbarui. Karena itu lab baru15442 dipulihkan dari arsip17 SHAa8278b84…; finalSQL18 fresh-apply dua kali tanpa repair manual PASS,46tabel lama selain marker dan sequence last_value/is_called tetap, A/Bgate dan healthreader18 sebelum/sesudah lulus, gate reader17 gagal sesudah18. Bukti `/private/tmp/lajur-hapus-0018-fresh-tyk1n8_3/fresh-migration-proof.json`. Tes HTTP tambahan: staleFP sesudahPAY mempertahankan catatanescaped, snapshot/keybaru dan konfirmasi eksplisit; recheckakses serta tabdraf terhapus preview409/editor/posting terminal PASS. Unit legacy dengan string/null connection diberi stub capability absent yang eksplisit; assertion otorisasi/stream lama dipertahankan,44unit Biaya PASS.

Gerbang tersisa: QA browser Hapus exact kandidat, restore pasca18 dan pemeriksaan kompatibilitas/kontrol pemulihan, targeted CI exact remote, backup/restore Beta schema16 serta drain semua workerlama sebelum17/18/Hapus1. Setelah Hapus pertama, rollback≤17 dilarang; reader18/Hapus0 atau fix-forward. Full CI belum dijalankan/diotorisasi untuk kandidat ini; pengecualian#19 tidak diwariskan. Belum ada migrasi hosted atau klaim Hapus tayang. Fixture17/15440 dan data asli tidak diubah oleh pekerjaan18.

Kebijakan Pak Wahid, 25 November 2026: suite penuh hanya dijalankan atas perintah eksplisit untuk run tersebut. Tes terarah tetap boleh berjalan. Hasil tes terarah tidak boleh disebut sebagai kelulusan suite penuh. Jika bukti penuh menjadi gerbang rilis, rilis menunggu; implementasi lokal dapat diteruskan. Catatan ini hanya untuk repo `hadimulyautama/lajur`.

Status rilis PR19 (historis): aplikasi `81d9637b4d0d256660f9643056b1f190340dfa79`, deployment `c63d6e34-0f72-4488-8c30-dfdb3133d605` SUCCESS, migrasi0016. Pengecualian syarat CI penuh pengguna khusus rilis19 tetap tidak diwariskan. Rilis20 dan utang cakupannya dijelaskan di bagian teratas; bagian historis mempertahankan status saat dicatat.

## Kandidat dan gerbang saat ini

| Hal | Status terverifikasi |
|---|---|
| Beta live | `e2c476f499faad14c9c1a9d052df324d869cd703`, PR #17, deployment `4e09f6a6-bec1-4b4d-b134-7d461f8c563b` SUCCESS |
| CI penuh terakhir yang lulus untuk Beta | [45545745258](https://github.com/hadimulyautama/lajur/actions/runs/45545745258), exact `e2c476f` |
| Kandidat rilis beku | [PR #18](https://github.com/hadimulyautama/lajur/pull/18), validasi nilai/neto tiap item Faktur Jasa |
| Head PR remote terakhir diperiksa | `048662ee7687a17962f2df8e27f0a01e0a92cf05` |
| Kandidat lokal setelah koreksi tes | `a808f902b0a0004d0924564d8b40cc97865af51a`; belum dipush saat kebijakan CI dihentikan |
| Aplikasi R4 yang diuji QA | `806354db1df930467dc81ae177fc595fe60f2642`; file aplikasi identik pada `048662e` dan `a808f90` |
| Status rilis R4 | **TAHAN**. Belum ada kelulusan CI penuh untuk kandidat final; belum dideploy |
| Pemicu lama | `Jurnal Lajur`, ID `428957709`, terverifikasi **disabled_manually** sesudah izin spesifik pengguna. Histori tidak dihapus; tidak ada run yang dibatalkan |
| Workflow baru | Source pemisahan sudah direview lokal; belum dipublikasikan. Jangan menganggap tersedia di GitHub sebelum readback default branch dan metadata |

## Run penuh yang belum lulus

| SHA dan run | Hasil/batas bukti | Tindak lanjut |
|---|---|---|
| `806354db`, [45549145323](https://github.com/hadimulyautama/lajur/actions/runs/45549145323) | FAIL pada tes navigasi Biaya `pemulihan_pg.py`; assertion penanda menu dilakukan tanpa barrier navigasi baru | Koreksi tes pada `048662e`: tunggu navigasi `load`, assertion tidak dilonggarkan. QA menguji 10 transisi dengan loader tertunda |
| `048662ee`, [45550165090](https://github.com/hadimulyautama/lajur/actions/runs/45550165090) | FAIL timeout menunggu POST fixture Biaya pada `biaya_review_pg.py`. Penyebab asli belum pasti tanpa trace saat kegagalan. Tes PG R4 baru belum tercapai | `a808f90` menunggu dokumen kedua dan tombol benar-benar siap, memeriksa action/URL, mencatat request/requestfailed/response, mempertahankan 303 dan menambah satu jurnal + baris GL eksak |
| `a808f90` dan head konfigurasi berikutnya | **CI penuh BELUM DIJALANKAN** | Menunggu perintah Pak Wahid untuk SHA final setelah pemicu manual siap. Jangan rerun otomatis, memakai skip CI, atau menyebut hasil terarah sebagai full PASS |

Cakupan yang belum terbukti sebagai satu rangkaian pada SHA final: migrasi dan katalog → transaksi/pembayaran/pembalik → Faktur/PPN → browser Biaya/pemulihan → regresi PG R4 → dump/restore → launcher PostgreSQL. Bukti standalone di bawah tidak menggantikan rangkaian tersebut.

## Tes terarah dan bukti

| Cakupan | Hasil dan SHA eksekusi |
|---|---|
| Unit angka/gate R4 | 11 PASS: item nol, rounded-to-zero, neto nol, half-cent, batas per item/total, PPN efektif dan jeda |
| Preflight PostgreSQL R4 | 5 kasus invalid + 6 oracle valid; preview sama dengan writer, jurnal seimbang, replay dan isolasi; hash seluruh tabel/sequence saat pembacaan tetap |
| QA browser independen | 5/5 kelompok pada `806354db`, 390/1366, 373 blob, 20 screenshot; empat faktur sintetis dibuat satu kali |
| Tindak lanjut navigasi | 10/10 transisi pada `048662e`, 390/1366, loader tertunda, satu menu aktif; hash tetap |
| Preflight Biaya dengan trace | Pada aplikasi identik `a808f90`: kedua ukuran menunjukkan actual form aktif bukan scaffold, POST mulai → 303 (661–672ms), delta satu jurnal dan empat baris GL eksak; Batal tidak menulis |
| Review independen final | QA memeriksa 373 blob, dua berkas tes berubah dari `806354db`; aplikasi, migrasi, dependensi dan Docker identik |
| Hosted | HTTPS publik/kesehatan Beta live lulus. Transaksi setelah login hosted belum diuji; bukti tulis di atas hanya fixture sintetis |

Root bukti lokal: `/private/tmp/lajur-audit-b120576-uyzgdcto/`.

- `evidence/invoice-preview-qa/806354db1df9-u1sjeuts/results.json`
- `evidence/invoice-preview-qa/nav-followup/048662ee7687-_07e9ia7/results.json`
- `evidence/invoice-preview-qa/a808f902b0a0-source-review/review.json`
- `evidence/r4-expense-review-sync-trace-pg.log`
- `evidence/faktur-preview-pg-2.log`

## Aturan pemicu dan pembaruan

Full manual berada di `lajur-full.yml`, dengan target SHA40 dan rujukan perintah pengguna. Pilih cabang aplikasi yang head-nya sama dengan SHA tersebut; guard menolak head yang berbeda. Checkout memakai SHA immutable dan diverifikasi lagi. Input rujukan bukan izin dengan sendirinya: agen tetap membutuhkan perintah pengguna aktual untuk setiap run.

`lajur-targeted.yml` hanya memilih unit dari path yang berubah, memakai check bernama berbeda. Tidak memulai PostgreSQL, Chromium, migrasi, restore atau suite penuh sebagai fallback. Perubahan SQL, startup, otorisasi atau writer tetap menambah kebutuhan bukti integrasi/rilis, bukan mendapatkan pengecualian diam-diam karena targeted hijau.

Sebelum memperbarui status: catat SHA remote/lokal, run ID, cakupan aktual, bukti dan kendala. Sesudah full yang diotorisasi selesai, tulis kesimpulan terminal beserta SHA yang benar-benar diuji. Tutup hanya utang pengujian yang dicakup run tersebut; simpan riwayat kegagalan dan batas hosted. Jangan mengubah required checks, repo lain atau layanan produksi dari pekerjaan ini.

## Checkpoint pemisahan pemicu

Review lokal selesai: 7 unit kebijakan dan 9 probe guard/agregat lulus; 15 langkah, urutan, service dan pin suite lama terpelihara. SRE/AppSec/QA menyetujui source terbaru setelah cakupan startup, Dockerfile, konfigurasi Railway, migrator, launcher dan restore diperbaiki. Python yang belum mempunyai kelompok unit hanya diperiksa sintaksnya, tanpa import/eksekusi, serta tetap ditandai memerlukan review integrasi.

Workflow lama telah nonaktif. Publikasi file manual ke `main` belum terlaksana pada checkpoint ini: auto-review meminta izin spesifik penulisan ke branch default. File tidak ditemukan di `main` pada readback sesudah penolakan. Tidak ada full run baru, push pemicu full, required-check change atau deploy yang dilakukan. Status remote/app dan riwayat merah di atas tidak berubah oleh kelulusan tes kebijakan ini.


## Kandidat terpisah Simpan Biaya langsung

Baseline lokal dibekukan pada `186460b6` (aplikasi R4 tetap identik `a808f90`, konfigurasi CI lokal saja). PR #18 remote tetap `048662ee`; tidak ada push, full CI atau deploy. Irisan berikutnya memakai cabang lokal `fitur/simpan-biaya-langsung-nov25`; tidak mengubah cabang kandidat R4.

Preflight pemilik sebelum commit fitur: 19 unit Biaya terarah PASS (13 domain/form, 2 review stream, 4 state/otorisasi baru). PostgreSQL 18.7 sintetis PASS: campuran bruto Rp422.000 = kas Rp222.000 + utang Rp200.000; debit beban Rp411.000 + PPN Masukan Rp11.000; empat baris GL eksak, replay satu jurnal, payload/key conflict dan tenant B; pratinjau/tambah tidak menulis. Posting gagal setelah save membatalkan draf baru, nomor, audit dan perubahan revisi draf existing. `aksi=simpan` lama tetap draf saja; forged company/CSRF tidak menulis. Bukti `evidence/direct-save-targeted-pg.log` di root fixture lokal.

Review backend dan frontend independen menyatakan blocker source tertutup; QA browser independen masih menunggu SHA kandidat. Full CI dan hosted setelah login **BELUM DIUJI** pada irisan ini. Workflow manual lokal hanya ditambah entry tes fitur; tidak dipublikasikan/dispatch. Tidak ada perubahan skema atau data hosted. Rilis masih **TAHAN**.


### Pembekuan dan review kandidat Biaya

Kandidat browser: `855b7b0d1354d5d2977d61ae551e3f0ff1ca27b5`, arsip QA 381 blob. Patch source `1c4a7bc42b1fb745893db51415c274e710479d5d` hanya menangani `RecursionError` metadata UI, satu probe murni dan docstring; JS/HTML/writer tidak berubah. Lima unit baru lulus; total unit Biaya terarah20, ditambah7 unit kebijakan CI yang lulus. Ini bukan CI penuh.

Readback GitHub pada checkpoint ini: PR #18 tetap draft, head `048662ee7687a17962f2df8e27f0a01e0a92cf05`; workflow428957709 tetap `disabled_manually`. Tidak ada push atau dispatch dari pekerjaan ini. Pada tahap awal contoh tag melebihi 40 karakter; HTTP422 membuktikan penyebab input fixture, lalu fixture diperbaiki tanpa melemahkan validator. Ini checkpoint historis; hasil terminal tercatat di bawah. Jangan mengubah status rilis dari TAHAN.


## Checkpoint terminal Simpan Biaya — lokal, belum rilis

Aplikasi final: `19d4e9c2c1be1c2f9f4ec91cc6e7ae60c6b93cbc` pada cabang `fitur/simpan-biaya-langsung-nov25`. Commit berikutnya hanya menambahkan tes penolakan dan dokumentasi; identitas aplikasi tetap SHA tersebut. Tidak ada migrasi atau perubahan writer PostgreSQL. R4 tetap dibekukan pada cabang sebelumnya dan PR #18 belum dipush ulang.

| Pemeriksaan terarah | Hasil / versi / batas |
|---|---|
| Unit Biaya | 20 PASS terarah: domain/form 13, review-stream 2, direct-state/otorisasi 5. Terpisah dari 7 unit kebijakan CI. |
| Komposisi atomik pemilik | PASS: bruto Rp422.000, kas Rp222.000, utang Rp200.000; GL eksak, pratinjau/tambah tanpa tulis, replay, konflik payload/dokumen, isolasi, rollback draf/nomor/audit/revisi. `evidence/direct-save-targeted-pg.log`. |
| QA campuran via Biaya→Tambah→Simpan | PASS pada 390 `855b7b0`: satu native303, tiga item/dua rekening, lima baris GL eksak; replay/perubahan payload dan concurrent retry; AP nol sebelum 12 Juli lalu Rp200.000 sejak pengakuan, bukan sejak jatuh tempo. |
| Bug klik pertama | Reproduksi nyata 855 pada 390/1366: blur menghitung ulang isian identik dan menelan klik pertama tanpa menulis. Diperbaiki `a7ddd7c`: snapshot kanonis mengabaikan hint UI/pencarian dan tidak invalidasi ulang saat blur. |
| QA penutupan bug + draf existing | PASS `a7ddd7c`, empat kelompok 390/1366: klik koordinat pertama HP dan Enter desktop menghasilkan satu POST303, UUID tetap, revisi 1→2 dan satu GL; replay/rollback, legacy draf tanpa GL, nested JSON 2.401 karakter tidak 500, CSRF/company/signed-out/tenant, respons usang, network/non-JSON retry dan Batal/riwayat tanpa tulis. |
| QA final tampilan/preview | PASS dua kelompok `19d4e9c`, 390/1366: total422k, urutan Simpan/Draf/Batal sebelum rincian, blur/pencarian tidak hitung ulang, tanpa overflow; 40 tabel bisnis non-auth dan sequence tetap selama pemeriksaan baca-saja. 381 blob tiap arsip dan executable writer antarversi diverifikasi. |
| Klik ganda | Kandidat final: dua klik fisik→satu request tertahan di browser, nol mencapai server. Server concurrent retry terpisah pada 855 menjaga hash/jurnal. Ini tidak diklaim sebagai double-click finansial hosted. |
| Periode/master berubah — tambahan pemilik | PASS aplikasi19: preview valid→periode tertutup 409, akun kas diarsip 422, master pajak diarsip 422. Sembilan hash tabel draf/nomor/audit/jurnal tetap, kunci dan revisi formulir asal tetap; retensi semua field pada ketiga penolakan ini tidak diassert ulang satu per satu. Setelah satu posting berhasil, arsip akun+pajak lalu replay 303 tidak menambah jurnal. Status fixture dikembalikan dalam finally. `evidence/direct-save-rejection-pg.log`; QA tidak mengeksekusi tambahan ini sendiri. |
| Review independen | Backend, frontend, architecture, akuntansi, AppSec, UI visual dan UX PASS dalam lingkup source/bukti masing-masing. UI/UX memakai screenshot QA; tidak diklaim mengoperasikan browser fitur ini sendiri. Rincian opsional masih panjang, polesan nonblock berikutnya. |
| Belum diverifikasi | CI penuh final, GitHub targeted untuk kandidat yang belum dipush, transaksi hosted setelah login, posting/double-click hosted. Tidak ada deploy. |

Bukti QA kanonis: `evidence/direct-save-qa/independent-direct-save-final-report.md` dan `.json` pada root fixture lokal. Matriks ini memakai ulang bukti tepat sesuai perubahan source; bukan menyebut seluruh kasus dijalankan ulang pada SHA terakhir.

Status rilis: **TAHAN**. Full suite tidak dipicu tanpa perintah run yang eksplisit; penulisan workflow manual ke `main` masih menunggu izin spesifik pada pertanyaan yang sudah diajukan. Auto-review sebelumnya menolak penulisan default branch karena izin saat itu hanya mencakup penonaktifan workflow lama; tidak ada penulisan ulang ke target tersebut. Gerbang R4/konfigurasi belum diselesaikan dan tidak dilewati. Beta tetap `e2c476f`.


Penutupan reviewer: QA membaca source+log penolakan pemilik dan mengonfirmasi status/digest/finally, tanpa mengklaim menjalankannya sendiri. Reviewer akuntansi menutup gap draf lama, cutoff AP, periode/master berubah serta replay; tidak ada blocker akuntansi tersisa pada irisan ini. Putusan tersebut tidak mencakup koreksi dokumen posted, full CI atau hosted.


## Antrean lokal Detail → Duplikat

Cabang `fitur/duplikat-biaya-nov25` dibuat dari `f1a9d1d`, tanpa mengubah pointer kandidat Simpan Biaya. Tidak ada push, full CI, akses tulis main atau deploy. Uji pemilik terarah:6 unit baru+13 domain/form+5 direct-state PASS dan preflight PostgreSQL GET/pratinjau/Tambah tanpa tulis bisnis (`evidence/duplicate-targeted-pg.log`). QA browser untuk Duplikat masih menunggu commit kandidat. Definisi workflow manual lokal hanya ditambah tes baru; tidak dijalankan. Gerbang dan status rilis tetap TAHAN.


## Checkpoint terminal Detail → Duplikat

Aplikasi `e4627a6763e1dbd45f941c63d36ebafea33f0d1e`, baseline Simpan Biaya `f1a9d1d` tetap beku. `0efe16f` hanya menambah desain Ubah, tanpa mengubah aplikasi/migrasi. Worktree Ubah terpisah `/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-koreksi-biaya` dibuat dari checkpoint itu; bukan perubahan pada kandidat Simpan/Duplikat.

| Bukti | Status dan batas |
|---|---|
| Unit/pemilik | 6 Duplikat +13 domain/form +5 direct-state PASS; 7 unit kebijakan CI PASS terpisah. Preflight PostgreSQL GET/preview/Tambah tanpa menulis sembilan tabel bisnis PASS (`evidence/duplicate-targeted-pg.log`). |
| Core Duplikat ff62 | QA posted/draf/parsial/lunas 390/1366 PASS; nominal penuh, identitas/request/revisi baru, reset instruksi dan no-payment-carry;40 tabel bisnis dan semua sequence tetap pada fase baca.385 blob source diverifikasi. |
| Save clone dan setup lunas | Satu clone baru `8223cd21-00e1-46e8-9bef-3f537988f598`, satu native303, GL422k eksak empat baris; source dan pembayaran lama tetap. Assertion awal harness lupa mengizinkan audit_draf/sequence+1 canonical; hasil direkonsiliasi baca-saja, tanpa repost. Satu pembayaran AP200k pada clone itu saja menjadi setup sumber lunas; bukan efek membuka Duplikat. |
| Bug navigasi baseline dan ff62 | Chrome nyata CariPOST→BatalGET→Back memunculkan ERR_CACHE_MISS. Data tetap, tetapi pemulihan tampilan gagal. GETBack PASS tidak dianggap menutup bug ini. |
| Closure e462 |10 kelompok QA terarah390/1366 PASS: allowlist AJAX tanpa navigasi, target/key/source/revisi stabil, fokus, fullFormData stale guard, auth/HTML/network recovery, pending Back status/tombol pulih, Batal→Back tanpa error. Native Save/Draft tetap documentPOST dengan submitter/context benar; request ditahan di browser, server0, tidak ada transaksi tambahan. |
| Batas Back | Tanpa JS masih error nativePOST; ordinarynoncopy native tidak diubah. BackGET dapat reset isian awal. BFCache actualfalse, persistedbranch simulasi PASS; jangan menyebutnya bukti BFCache asli. |
| Review independen | Backend, frontend, AppSec dan pajak source PASS; UI visual serta UX memeriksa sendiri source/screenshot/bukti QA sesuai lingkupnya. Scrum memeriksa status/claims. Semua bukan pengujian hosted. |
| Rilis | TAHAN. Tidak push/deploy/full CI. GitHub readback: PR18 draft head048662ee; hanya workflow428957709 terdaftar, disabled_manually; run terakhir45550165090 tetap failure, tidak ada run baru. Tidak ada write ulang main atau pertanyaan izin ulang. |

Bukti akhir: `/private/tmp/lajur-audit-b120576-uyzgdcto/evidence/duplicate-qa/independent-duplicate-final-report.md` dan `.json`. Full CI, posting hosted setelah login dan gerbang rilis tetap tertunda. Seluruh data tulis fase ini hanya sintetis dan jelas dipisahkan dari fase baca. Ubah partial/lunas tidak dinyatakan aman atau tersedia.


## Ubah biaya — prototipe lokal, gerbang rilis tetap TAHAN

Worktree `lajur-koreksi-biaya`, cabang `fitur/koreksi-biaya-belum-dibayar-nov25`, baseline `1d4181fd` (aplikasi Duplikat e462). Kandidat Simpan Biaya `f1a9d1d` dan Duplikat tetap dibekukan pada worktree/cabang masing-masing. Tidak ada push, full CI, perubahan ulang workflow main atau deploy.

Implementasi0014: hanya seluruh item terutang tanpa **riwayat pembayaran apa pun**, termasuk yang dibalik. Nomor logis tetap, pengganti fisik bernomor baru, sumber immutable, pembalik baris GL asli persis dan pengganti atomik, alasan serta lineage/reservasi empat kunci. Tanggal tetap tanggal asal dalam periode terbuka; laporan sejak tanggal asal memakai nilai terkoreksi, sedangkan waktu audit tetap terpisah. Cash/mixed/partial/lunas/ever-reversed ditahan eksplisit. Flag tulis mati tetap membaca lineage dan laporan terkoreksi. Setelah event pertama, rollback ke web lama yang tidak mengenal lineage tidak aman: hentikan tulis dengan reader yang memahami lineage atau fix forward. Tidak menghapus schema/histori.

### Bukti terarah pemilik — bukan CI penuh atau hosted

Lab PG18.7 tmpfs terpisah localhost15438, container648efbb…, hasil backup/restore dari fixture sintetis15437. Sumber15437 tidak dimigrasikan atau diubah. Role OID hanya diikat ulang di lab. SQL final14626396… diterapkan dua kali idempotent melalui socket container, bukan Railway/`--apply`. Helper periode scoped own-company mengembalikan boolean/NULL; staff tetap tidak dapat SELECT periode umum.

| Cakupan | Hasil aktual |
|---|---|
| Inti SQL prototipe | 7 kelompok PASS: exact reversal, original immutable, replay, reservasi4kunci, konflik reciprocal, second edit, A111k/B111k paid30kA→A20k ditolak, reversed/cash ditolak, rollback setelah reverse/lineage, RC/RR dan concurrent edit. Tiga body writer diverifikasi byte-identical antara prototipe e79 dan final146; bukti dipakai ulang, tidak diklaim dijalankan ulang pada UI final. |
| HTTP aplikasi | PASS daftar→detail→Ubah, preview read-only, reason/lockeddate/CSRF/company, satuSave303+replay, nomor logis/versi/history, stale source payment blocked, flagofflist/health. Belum browser independen pada checkpoint ini. |
| Reader | PASS chain222k→131k→132k: sebelum tanggal asal0, sejak tanggal asal132k; sumber superseded tidak dihitung dua kali, GL kontrolselisih0, flagoff sama, tenantB terisolasi, helper own/foreign/missing dan privilegeperiode. |
| PPN dan rincian | PASS oracle reviewer: Dexpense211k+Dinput11k/KAP222k →141k/2.2k/143.2k (termasuk itemtambahan) →143.2k/0/143.2k. Snapshot lama dibalik persis; pajak diarsip menggagalkan koreksi baru atomik, completedreplay tetap sama. Pergantian penerima, beban5698 danAP2198 dengan total50k cocok subledger+GL. |
| Kondisi berubah/race | PASS periode/akun asal ditutup sesudah view tanpa business mutation; nilai fixture dipulihkan. Samekeyconcurrent satu hasil, parentkey vs canonicalposting satu pemenang tanpa deadlock, koreksi vs pembayaran satu pemenang tanpa pemindahan pembayaran. |
| Caller posting kanonis | PASS jurnalumum/replay/tenant, FakturJasaPPN1110k=neto1000k+PPN110k, penerimaan400k/replay, AR710k dan kontrol0. Regresi terarah, bukan seluruh Faktur. |
| Pemulihan | PASS dump sesudah0014 ke DB kosong `koreksi_restore_check` di container lab yang sama: seluruh tabel/sequences/binding role/grants/lineage/reservasi, report, replay, oldsource paymentdeny dantenant identik; sumberlab tidak berubah. Restore lintas cluster sebelum0014 juga telah dibuktikan dengan OIDrebind lab saja. |
| Unit komponen | 26 PASS terarah (Duplikat/domain/form/direct/reviewstream); tidak menggantikan integrasi0014. |
| Belum diuji | Browser QA independen final390/1366, CI penuh final, GitHub targeted kandidat belum dipush, hosted setelahlogin/posting, backup/deploy/rollback hosted. Rilis tetap TAHAN. |

Bukti lokal private: path base pada `/private/tmp/lajur-koreksi-0014-current.json`; log `core-targeted-pg.log` (prototipe), `prototype-core-body-reuse.json`, `koreksi_entry_pg-targeted.log`, `koreksi_readers_pg-targeted.log`, `koreksi_edges_pg-targeted.log`, `koreksi_posting_regression_pg-targeted.log`, `koreksi_restore_pg-targeted.log`, `restore-summary.json` dan manifest. Backup sintetis mode600. Tidak mempublikasikan kredensial.

Full suite tetap hanya atas perintah pengguna untuk run tersebut. Workflow manual ke main belum ditulis karena auto-review sebelumnya menolak cakupan izin default-branch; pertanyaan izin yang sudah ada tidak diulang. Tidak ada usaha mengakali proteksi, required checks atau kegagalan lama45550165090. Beta terakhir terverifikasi tetap e2c476f.


### Pembekuan Ubah dan penajaman batas bukti

Kandidat aplikasi/tes lokal `3d47d06406bf8336f84d7ad38ba8a07b4c553f26`, worktree bersih pada handoff QA. QA `audit_qa_ui` mendapat giliran eksklusif lab15438; root berhenti memakai PG. Satu sumber baru allAP222k disiapkan untuk paling banyak dua koreksi UI eksplisit pada sumber lalu leaf, terpisah dari seluruh kasus baca. Fixture lunas dibuat dan dibayar hanya pada dokumen sintetis baru milik setup QA; tidak mengubah pembayaran dokumen lama. Kesalahan launcher penambahan fixture (PYTHONPATH duplikat) berhenti sebelum akses PG, kemudian diperbaiki dan sukses; bukan kegagalan aplikasi.

SRE memeriksa sendiri hash dump354.233 byte (sebelum0014) dan395.629 byte (sesudah), hashSQL14626396…, serta kedua marker apply. Batas restore diperjelas:44 tabel+binding role dibandingkan via data hash; sequence yang dibandingkan hanya **nama/last_value**, belum `is_called`; gate memverifikasi grant0014, bukan seluruh ACL klaster. Restore sesudah event terbukti ke DB kosong dalam klaster15438 yang sama; belum lintas klaster sesudah0014/hosted. `source unchanged` pada tes restore merujuk ke postgres lab15438; fixture15437 tidak diubah berdasarkan setup/manifest terpisah.

Arsitektur, pajak dan SRE menyelesaikan review mandiri source/bukti3d47 dalam cakupan masing-masing. Pajak tidak menjalankan tes sendiri; perubahan referensi/batas tanggal efektif/setengah sen khususUbah belum diassert terarah. UIvisual menunggu screenshot aktual, bukan sourcePASS visual. QA browser belum dinyatakan lulus. Offline JavaScript syntax PASS pada source3d47; 26 unit komponen PASS sebelum freeze. Tidak ada tambahan CI penuh/push/deploy.


Kendala integrasi CI0014 yang belum diselesaikan: workflow manual lokal masih berakhir pada tes modul sebelum0014; belum mempunyai langkah apply/test0014 dan restore portable untuk migrasi ini. Harness restore prototipe sengaja dibatasi pada ID container lab, bukan untuk dipanggil di runner umum. Jadi full manual yang lama, walaupun kelak hijau, tidak dengan sendirinya mencakup Ubah0014. Wiring dan review fixture portable0014 harus disiapkan sebelum suatu run full diminta untuk gerbang Ubah; tidak ada run yang dipicu dari checkpoint ini. Ini terpisah dari izin penulisan workflow manual ke main yang masih pending.


### Hasil mandiri QA aplikasi3d47 dan penutupan visual

QA independen menyelesaikan4 kelompok baca normal390/1366 dan8 kelompok extension (shell/ID, blockedGET, nativeerrors, CSRF/access/tenant/recovery) tanpa perubahan bisnis; fixture berlabel ever-reversed saat itu ternyata mixed dengan pembayaran dibalik. Bukti tersebut menguji alasan mixed, bukan khusus seluruhnyaAP-reversed; kesalahan klasifikasi setup pemilik dipisahkan dari bug aplikasi.

Tepat dua koreksi native melalui UI pada sumber contoh baru:390→versi2 `d5c3f1ad-405b-4bf0-be4f-591eca051814`131k,1366→versi3 `2c43b023-b9b7-4adb-843b-bb0db8e4ac10`132k. Per event:2GL pembalik/pengganti,1physicaldoc,1lineage+4 reservasi,auditsequence+2. Sumber asli dan tabel pembayaran tetap. Replay303/conflict409 tidak menulis; tab lama actualpreview409+latestlink dan AJAX409preserved/disabled/notinitialized PASS. Nomor logis/currentleaf/history dan cutoffAP132k/GLkontrol0 PASS. Artefak financial-results.json di `/private/tmp/lajur-koreksi-independent-qa-xbsvgc0e/3d47d06406bf-lhak_r3x`; kelompok baca dc5iejky danrel3l6z7 pada root yang sama. QA menulis laporan terminalnya sendiri.

UIvisual memeriksa sendiri pixel normal/same-total/blocked/error/konflik/detail390/1366; tidak menjalankan browser/PG. P2terkonfirmasi: Salin/Hapus memakai warna utama. P3: auditwaktuISO bermikrodetik sulit dibaca. Penutupan berikut hanya CSSsekunder pada `_ui` dan format `<time>`WIB pada `_version_markup`, mempertahankan timestamp asli dalam datetimeatribut. AST membuktikan hanya dua fungsi presentasi berubah; financialwriter/schema/JS/form/route/reader identik3d47. Tidak perlu mengulang posting untuk penutupan visual ini; finalread-onlyQA/pixel masih ditunggu.

Setelah giliran financialQA selesai/PGFREE, pemilik memperbaiki klasifikasi fixture dan menyiapkan1dokumenAPbaru dengan pembayaran3k yang dibalik, seluruhnya sintetis, untuk menutup celah screenshot ever-reversedALLAP. Setup ini fase terpisah sesudah dua koreksiUI, bukan efek preview. Tidak mengubah pembayaran dokumen lama. FinalQA hanya membaca source baru itu; tidak ada Simpan native tambahan yang diizinkan untuk penutupan visual.


## Terminal kandidat Ubah — aplikasi4df3165, belum rilis

Kandidat aplikasi adalah `4df3165e318dfbb80286ccb1ca4d173426fd2a74`, cabang `fitur/koreksi-biaya-belum-dibayar-nov25`. Commit setelahnya hanya boleh memperbarui catatan checkpoint ini. Simpan Biaya `f1a9d1d` dan Duplikat pada checkpoint `1d4181f` tetap tersimpan terpisah; tidak ada push, deploy, full CI, atau percobaan ulang penulisan workflow ke main.

**Verdict pemilik setelah laporan mandiri:** implementasi lokal lulus tes terarah dalam irisan seluruh item terutang tanpa riwayat pembayaran. Ini belum merupakan rilis Beta atau kesetaraan seluruh kasus Ubah Kledo.

| Alur / halaman | Dibanding rencana irisan | Hasil dan lingkungan | Bukti utama |
|---|---|---|---|
| Daftar → detail → Ubah | Sesuai; nomor logis tetap, versi fisik tercatat | PASS fixture,390/1366,3d47 | QA normal entry dan dua koreksi native |
| Satu Simpan perubahan | Sesuai; tanpa draf/halaman tinjau wajib | PASS;222k→131k→132k, dua GL per koreksi dan empat reservasi | QA financial receipts; source dan pembayaran asli tetap |
| Perbandingan sebelum simpan | Sesuai; nominal, akun dan penerima, termasuk total yang sama | PASS baca-saja,390/1366 | QA normal/same-total dan pemeriksaan piksel ahli UI |
| Batal, Add/Search/Back, konflik versi | Sesuai; tidak ada simpan implisit, input tetap saat konflik | PASS; actual preview409 dan AJAX409 pada tab lama | QA snapshot bisnis, kontrol nonaktif, tautan versi terbaru |
| Nomor/tanggal, alasan dan hak | Sesuai; tanggal asal terkunci, alasan wajib, CSRF/tenant | PASS fixture; error spesifik dan input dipertahankan | QA extension dan tes HTTP pemilik |
| Riwayat dan waktu audit | Sesuai; lineage/jurnal dapat dibuka, timestamp asli dipertahankan | PASS4df; waktu WIB terbaca pada HP/desktop | QA atribut time dan piksel ahli UI |
| Pembayaran pernah dibalik, seluruhnya terutang | Sengaja ditolak pada irisan ini | PASS penolakan khusus pada fixture ALL-AP baru,390 | QA final; dibedakan dari label mixed yang ambigu pada fase awal |
| Tunai/campuran/sebagian/lunas | Belum didukung untuk Ubah; ditahan dengan alasan | PASS penolakan dalam fixture; bukan klaim edit status tersebut tersedia | QA blocked GET, SQL guard dan oracle akuntansi |
| PPN, perubahan akun/penerima, tambah item | Sesuai kontrak pengganti; GL asal dibalik persis | PASS tes pemilik; oracle independen akuntansi/pajak | Log edges; bukan eksekusi PPN ulang oleh QA |
| Laporan dan pemulihan | Sesuai batas tes yang dicatat | PASS fixture; kontrol AP/GL0, restore sesudah event masih satu klaster | QA reader; log restore pemilik dan review SRE dengan batas sequence/ACL |
| Beta setelah login, full CI dan rilis | Belum diperiksa/dilaksanakan | BELUM DIUJI / TAHAN | Tidak disamakan dengan fixture lokal |

QA independen melaporkan **18 kelompok PASS**:15 pada3d47 dan3 penutupan baca-saja4df. Setiap ekspor exact commit diverifikasi398 blob. Sumber keuangan, skema, parser/form, JavaScript, route utama, domain dan reader sama; dua fungsi presentasi yang berubah diperiksa ulang. Ahli UI visual membuka lima screenshot final sendiri dan menutup P2 warna tombol serta P3 keterbacaan waktu audit. Tidak ada blocker tersisa dari cakupan temuan visual/QA tersebut.

Laporan kanonis milik QA: `/private/tmp/lajur-koreksi-independent-qa-xbsvgc0e/independent-koreksi-final-report.md` dan `.json`. Metadata alias root/leaf, receipt, sumber ekspor, hasil dan path screenshot ada di manifest tersebut. Reviewer UI tidak diklaim menguji ledger; QA tidak diklaim menjalankan ulang oracle PPN/race/restore milik pemilik.

Sesudah QA mengembalikan giliran PGFREE, pemilik menjalankan satu regresi caller tambahan pada aplikasi4df/SQL0014: `biaya_langsung_pg.py`, **3 kelompok PASS**. Simpan campuran bruto422k/kas222k/AP200k, GL eksak, preview read-only, replay/conflict/tenant, rollback posting serta legacy Simpan draf dan CSRF/company lulus. Seluruh dokumen yang ditulis adalah fixture baru. Bukti `biaya_langsung_pg-targeted.log` pada lab15438; ini terpisah dari18 kelompok QA dan bukan koreksi Ubah atau hosted.

**Gerbang yang masih terbuka:** urutan rilis kandidat sebelumnya; izin spesifik pemasangan workflow manual ke main yang sudah ditanyakan; wiring fixture/apply/test/restore0014 yang portable ke workflow manual; CI penuh exact bila diperintahkan pengguna dan diwajibkan gerbang; backup/restore hosted serta verifikasi SHA/deployment/HTTPS/alur contoh setelah rilis resmi. Tidak ada gerbang yang dilewati. Workflow lama yang tidak memasang0014 tidak dapat dijadikan bukti full coverage Ubah.

Batas penting tetap berlaku: sequence dibandingkan nama/last_value, bukan is_called; grant restore yang diuji adalah scope0014, bukan seluruh ACL klaster; restore sesudah0014 baru satu klaster lab, belum lintas klaster/hosted. Setelah event pertama, rollback aplikasi lama yang tidak mengenali lineage tidak aman. Gunakan penghentian tulis dengan reader sadar-lineage atau perbaikan maju.


## Kandidat lanjutan riwayat — baseline4df, lokal saja

Worktree `/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-riwayat-biaya`, cabang `fitur/riwayat-biaya-lanjutan-nov25`, dibuat dari `feeff265` (aplikasi4df identik). Kandidat sebelumnya tidak ditimpa. Target dan status hanya diperiksa lokal; tidak ada full CI, push, deploy, permintaan izin baru, atau percobaan ulang write main.

Celah terkonfirmasi: banner Duplikat dari versi terkoreksi menyebut nomor fisik sebagai nomor utama dan revisi draf sebagai versi dokumen. Patch memakai metadata sumber tepercaya di kedua jalur GET/render ulang. Posted memakai nomor akar + versi dokumen; draf memakai revisi tersimpan. Versi historis beraksi Duplikat versi ini, menjelaskan sumber sudah diganti serta memberi tautan terbaru, tanpa mengalihkan isian diam-diam. Duplikat disebut transaksi baru, bukan cara mengoreksi dokumen berbayar yang belum didukung.

Preflight pemilik:28 unit komponen PASS; `riwayat_duplikat_pg.py` dua kelompok HTTP/PG baca-saja PASS pada lab18.7/15438/SQL0014. Sumber historisv2/currentv3/draf, identitas baru, nomor/referensi kosong, nominal raw penuh, metadata tetap setelah Cari/Tambah/Periksa/422 dan Batal diperiksa. Hash semua tabel bisnis dan sequence last_value tetap. Fixture berpajak awal mendapat422 dengan pesan wajib referensi bukti; input uji diberi referensi baru setelah assert form awal kosong, tanpa mengubah validator. Bukti private `riwayat_duplikat_pg-targeted.log` pada lab yang ditunjuk `/private/tmp/lajur-koreksi-0014-current.json`. UX membaca patch dan menutup acceptance source; QA browser exact masih menunggu SHA.

Urutan aman berikut disepakati review akuntansi, arsitektur dan DBA: mixed tanpa riwayat pembayaran AP terlebih dahulu, dengan penerima/mode/rekening dan bruto posted tiap item kas tetap. Pengurangan A111k dengan pembayaran30k menjadi20k tetap ditolak. Partial memerlukan anchor eksplisit lintas versi, receipt/replay kompatibel, seluruh jalur bayar/pembalik/detail/laporan, floor maksimum pembayaran historis per item dan serialisasi root. Tidak dianggap tersedia hanya karena desainnya dicatat.


### Terminal sambungan Duplikat c36019f — lokal, belum rilis

QA independen melaporkan10 kelompok baca-saja PASS pada390/1366, exact `c36019f205e8297309fccf455ffab4350a81a89c`,399 blob. Riwayatv2 tetap sumber yang disalin, currentv3 dan revisi draf dibedakan, identitas/raw amount/reset baru tetap, Cari/Tambah/Salin/Hapus/Periksa/422 dan Batal/Back mempertahankan konteks serta isian. Hash42 tabel bisnis dan sequence last_value tetap; tidak ada Simpan/posting/pembayaran/setup oleh QA. Laporan kanonis `/private/tmp/lajur-riwayat-independent-qa-0bva5wt1/independent-riwayat-duplikat-final-report.md` dan `.json`. Bukti18 kelompok4df direferensikan terpisah, tidak dihitung sebagai run baru.

Ahli UI visual membuka9 screenshot sendiri dan menyatakan PASS terlingkup, tanpa overlap/angka terpotong pada kasus yang dilihat. Isi disclosure identitas fisik tertutup bukan bukti piksel; integritas ID mengikuti QA/source. Revisi sumber bersamaan, probe Save tertahan yang opsional, CI penuh dan hosted tetap di luar fase ini. Tidak ada push/deploy atau pengulangan izin workflow.

## Prototipe0015 campuran tanpa pembayaran AP — preflight pemilik

Migrasi baru0015 memperluas sumber campuran tanpa mengubah checksum0014 (`14626396…`). SQL0015 `83e39e9c…` diterapkan dua kali idempotent pada container lab648efbb…/PG18.7/loopback15438 sesudah backup; tidak ada operasi15437/hosted. Pointer lab sekarang jujur menyebut `0015-installed-lab-only`; runner lama yang khusus0014 sengaja tidak dipakai untuk klaim schema14 baru.

Source/target wajib mempunyai item AP; seluruh riwayat pembayaran AP tetap menolak Ubah, termasuk yang dibalik. Item kas lama mempertahankan posisi, penerima, rekening dan bruto posted, serta debit DAN kredit setiap akun kas/bank. Item asal pada form campuran tidak dihapus/disalin; item AP baru ditambah di akhir. Guard authoritative sesudah posting target tetapi sebelum lineage/reservasi membatalkan seluruh rangkaian bila melanggar. Tidak ada anchor, backfill pembayaran, atau perubahan writer bayar/pembalik pada0015.

| Pemeriksaan pemilik | Bukti / hasil |
|---|---|
| Unit komponen |32 PASS terarah; default Simpan/Duplikat tetap dan4 batas cash-form baru diperiksa. |
| SQL0015 |7 kelompok PASS: cash111/AP111→cash111/AP20+10; exact reversal, source immutable, replay/tenant/control; perubahan seluruh dimensi cash/posisi/tambahcash/AP→cash/hapusasal/noAP ditolak atomik; gabungan dua rekening sama tidak menutupi perubahan per item; PPN Masukan→beban tetapgross111/AP50; debit/kredit akun bank sama diagregasi tepat; allAP-bankPPN preview selarasSQL; A111/B111 paid30A→A20 tetap ditolak juga setelah pembalik; koreksi kedua dan race bayar–edit satu pemenang. `campuran_koreksi_pg-targeted.log`. |
| HTTP normal |3 kelompok PASS: Simpan langsung→daftar/detail→Ubah campuran, kontrol kas terkunci/perbandingan biaya–AP–pembayaran bruto, error dan retensi, Tambah AP tidak mengubah mode kas; satuSave303/replay/detail/root/flagoff; helper hilang terdeteksi health503 lalu dipulihkan health200, bisnis tetap. `campuran_entry_pg-targeted.log`. |
| Regresi irisan lama | AllAP Ubah3 kelompok, Duplikat HTTP2 kelompok, Simpan langsung3 kelompok PASS pada0015. Masing-masing log `koreksi_entry_pg-targeted.log`, `riwayat_duplikat_pg-targeted.log`, `biaya_langsung_pg-targeted.log`. Test Duplikat mengisi rekening baru sesuai mode setelah reset, tidak menganggap seluruh sumber AP. |
| Restore |PASS ke DB kosong `campuran_restore_check` dalam klaster yang sama:44 tabel, role binding, sequence nama/last_value, gate grant14/15, replay14+mixed15, old-source payment denial, isolasi/APcontrol dan sumber lab15438 tetap. `campuran_restore_pg-targeted.log`, `0015-restore-summary.json`. Percobaan pertama berhenti di CREATE DB lama karena literal nama test salah, tanpa membuat DB/data; log awal dipertahankan dan target diperbaiki. |
| Rollback reader | Source aplikasi4df asli dijalankan terhadap schema 15 dengan flag Ubah mati: health200, detail campuran/lineage dan AP/GLcontrol0, Ubah404, data bisnis tetap. `campuran-old4df-reader-targeted.log`. Ini bukan bukti reader sebelum0014 aman dan tidak berlaku otomatis bagi anchor0016. |
| Review mandiri |BE/DB/akuntansi/AppSec source tidak menemukan blocker tersisa; UX/FE menemukan label sebelumJS, petunjuk terlambat dan wrapping lalu menutup perbaikan pada source. SRE memverifikasi hash backup/SQL/log dengan batas di bawah; mereka tidak diklaim mengeksekusi tes pemilik. |
| Belum diuji |CI penuh, fixture portable14/15 di workflow, hosted setelah login, backup/restore/deploy hosted. QA browser exact da4 sudah selesai pada penutupan di bawah. Rilis TAHAN. |

Bukti private berada pada base yang ditunjuk `/private/tmp/lajur-koreksi-0014-current.json`. Backup sebelum15 hash `d6c1212c…`403.276 byte; sesudah15 `7745afee…`419.990 byte. SRE memeriksa kecocokan. Batas tetap: sequence `is_called` dan seluruh ACL klaster belum dibandingkan; restore setelah15 belum lintas klaster/hosted. App4df adalah minimum pembaca lineage yang diuji dengan Ubah dimatikan; reader pre0014 tetap tidak aman.

QA campuran disiapkan dengan sumber biasa yang belum dikoreksi dan satu sumber tambahan bernama160/kode rekening40 karakter; hanya sumber biasa boleh menerima dua koreksi UI eksplisit. Setup ini terpisah dari fase baca. Kas tetap111k, AP rencana30k lalu31k; nama/kode panjang hanya baca. Tidak mengubah pembayaran lama. Partial0016 masih desain: pemetaan anchor, ctx/replay, wrapper ordinary posting, permission/view fail-closed untuk pembaca lama, dan seluruh jalur bayar/pembalik/laporan harus selesai sebelum kemampuan partial disebut tersedia. Contoh A20<paid30 tetap ditolak sekarang.


## Terminal 0015 — aplikasi da4efac, lokal dan belum rilis

**Exact aplikasi/SQL yang diuji:** `da4efac0ae74edb4710787992cbf5419558e8dae`, branch `fitur/riwayat-biaya-lanjutan-nov25`, worktree `lajur-riwayat-biaya`,407 blob ekspor diverifikasi QA. Commit catatan sesudah SHA ini tidak mengubah aplikasi/SQL. Kandidat Simpan Biaya f1a9d1d, Duplikat1d4181f dan Ubah4df/feeff tetap dipertahankan pada cabangnya. Status lokal dua worktree lama: Ubah bersih; worktree awal hanya mempunyai untracked `rebuild/PERSEDIAAN-HPP.md` milik pekerjaan sebelumnya, tidak disentuh.

**Verdict pemilik:** Simpan langsung → riwayat/detail → Duplikat dan Ubah unpaid/mixed lokal sudah terhubung serta lulus tes terarah dalam batas yang tertulis. Ubah pembayaran sebagian/lunas/pernah dibalik belum tersedia. Ini bukan rilis Beta dan bukan kelulusan CI penuh.

| Alur/halaman | Sesuai rencana irisan? | Hasil exact/lingkungan | Bukti dan reproduksi aman |
|---|---|---|---|
| Biaya → detail campuran → Ubah | Ya, tanpa langkah draf wajib | PASS QA da4,390/1366,PG18.7 sintetis15438 | Buka sumber baru campuran kas111k/AP111k; kas penerima/rekening/mode tetap; AP bisa diubah dan ditambah. |
| Ringkasan sebelum Simpan | Ya; biaya, utang dan kas dibedakan | PASS7 kelompok baca QA +pixelUI | Kas111k, AP30k, biaya141k; label benar tanpaJS, fieldfixed dan rincian opsional terbaca. |
| Simpan HP390 | Ya, satu nativePOST303 | PASS QA ke versi2: biaya141k/AP30k/kas111k | Pembalik source GL eksak, target baru dan4 reservasi; sumber/pembayaran lama immutable. |
| Edit berikutnya desktop1366 | Ya, dari leaf baru | PASS QA native303 ke versi3: biaya142k/AP31k/kas111k | Kas/GL kas sama; nomor akar dan histori versi terhubung. |
| Retry, tab lama, Batal dan state usang | Ya dalam kasus yang dieksekusi | PASS QA | Replay303 tanpa jurnal baru, payloadbeda409, tablama preview/AJAX409 mempertahankan isian dan menonaktifkanSave; baca/Batal tidak menulis. |
| Pembaca, cutoff dan flag Ubah mati | Ya, committed history tetap terbaca | PASS QA kelompokke3 finansial/pembaca | Sejak tanggal asal AP31k, GLcontrol0, netkas111k; leaf/current/history benar ketika penulisan mati. |
| Nilai kas berbeda/teks panjang | Ya; penolakan jelas dan layar utuh | PASS QA +9 screenshot UI | Bruto110k ditolak sebelumSave; penerima160/kodebank40 wrap390/1366, noJS/JS serta rincian terbuka. |
| Dokumen partial/paid/reversed | Belum didukung, ditahan eksplisit | PASS penolakan QA/SQL pemilik; bukan PASS edit | A111k/B111k, paid30kA→A20k tetap ditolak, juga setelah pembayaran dibalik. Tidak memindahkan pembayaran. |
| Hosted dan pipeline rilis | Belum dieksekusi | BELUM DIUJI / TAHAN | Beta terakhir diverifikasi e2c476f; tidak push/deploy/fullCI atau retrywrite main. |

QA mandiri `audit_qa_ui` melaporkan **10 kelompokPASS**:7 baca-saja dan3finansial/readers. Tepat dua koreksi native dilakukan pada sumber sintetis yang telah ditentukan; tidak reseed/post ulang, mengubah pembayaran/masters lama atau menyentuh15437/hosted. PG15438 dikembalikan PGFREE. Bukti fase baca dan finansial masing-masing `/private/tmp/lajur-mixed0015-independent-qa-ng7rupb8/runtime-8n0xfuoh` dan `runtime-7652lqfg`; hasil finansial `financial-results.json`. Laporan kanonis QA: `/private/tmp/lajur-mixed0015-independent-qa-ng7rupb8/independent-campuran-final-report.md` dan `.json`; batas penggunaan ulang source ada pada `source-reuse-verification.json`. Seluruh 42 tabel bisnis dan sequence last_value tetap pada fase baca, dengan tabel auth dikecualikan karena login. Angka32 unit/7 SQL/3 HTTP/restore di bagian preflight adalah tes pemilik, tidak dihitung sebagai eksekusi QA baru. Bukti18 kelompok4df dan10 kelompokc360 tetap terpisah.

Ahli UI `audit_visual_ux` membuka sendiri9 PNG (normal141k dua ukuran; longnoJS/JS empat; rincian terbuka dua; invalid110kHP satu), PASS visual terlingkup. Rincian opsional masih panjang; pemeriksaan screenshot bukan uji ledger. UX/FE/BE/akuntansi/DB/AppSec source selesai dengan cakupan masing-masing. Stack/HPP/pajak tidak ditugaskan ulang pada delta0015; review lama tidak diberi label sebagai run baru.

**CI tertunda untuk exact da4:** belum full; workflow manual/targeted lokal belum terpasang pada main dan belum wiring migrasi/apply/fixture/restore14–15 portable. Hasil penuh e2c476/0013 tidak mencakup fitur ini; hasil45550165090/048662e tetapFAIL lama, bukan kelulusan kandidat final. Tidak ada run penuh baru atau akses GitHub mutatif pada fase ini. Gerbang izin pemasangan workflow yang sudah ditanyakan tetap pending; tidak diulang dan tidak dilangkahi. Backup/restore hosted, migrasi resmi, deploymentSHA/HTTPS dan alur contoh setelahlogin juga belum.

Arah0016 sudah direview arsitektur danDB secara mandiri: anchor immutable dan ctx seluruhPMT/REV, floor historis peritem, uniform wrapper Save/Post serta guardrequest **sebelum** menunggu ketika ROOT/DOC sudah dipegang, reader/view failclosed terhadap rollbacklama. Ini kontrak di KOREKSI-BIAYA-DESAIN.md, **belum implementasi/migrasi/tes0016**. Tidak memakai bukti0015 sebagai klaim partial aman.


Penutupan pemeriksaan catatan: `scrum_audit` membaca sendiri laporan QA kanonis, source-reuse, dirty empat dokumen, roster dan gerbang; PASS terlingkup setelah status laporan yang tadinya pending diperbarui. `audit_sre` membaca log runtime old4df terhadap0015 dan menutup celah rollback reader lokal: health200, detail/lineage, kontrolAP0, Ubah404 dan data tetap dengan flag mati. Ini bukan rollback Railway, readerpre14 atau jaminan bagi0016. Pemeriksaan akhir lokal hanya diff/checksum/dokumentasi; tidak mengulang transaksi atau CI.


## Kandidat0016 parsial — aplikasi cf2c373, menunggu QA browser

Exact kandidat `cf2c3736f86acd578b59f7abeb6f0f02d1adbb75`, cabang `fitur/koreksi-biaya-parsial-nov25`,421 blob, baseline `5367e69`/aplikasi da4. Commit lokal dibekukan; perubahan catatan setelahnya tidak mengubah aplikasi. Tidak ada push, deploy, CI penuh, pemasangan workflow atau percobaan ulang izin main. Target yang diverifikasi hanya lokal. Beta terakhir diketahui tetap e2c476f; status GitHub/hosted tidak diperiksa ulang pada fase ini.

Cakupan lokal baru: Ubah dokumen yang sebagian utangnya telah dibayar, termasuk campuran. Pembayaran asli dan jurnalnya tetap pada item asal. Mapping immutable mewariskan anchor hanya untuk item yang pernah dibayar; konteks setiap PMT/REV mencatat versi yang diminta. Item berhistory mempertahankan posisi/penerima/akun AP, bruto minimum memakai peak pembayaran neto harian sepanjang seluruh histori, termasuk tanggal kemudian. Item asal dipertahankan dan AP baru ditambah di akhir. Pembalik GL asli, pengganti, mapping, lineage dan reservasi atomik. Koreksi sumber yang seluruh utangnya sudah lunas masih diblok; koreksi parsial yang tepat mencapai pembayaran dapat menghasilkan status Lunas. Pembalik pembayaran pada leaf dapat membuka kembali utang.

Nominal UI memisahkan utang bruto, pembayaran tercatat dan sisa; rincian menyebut Utang bruto pengganti. Penerima berbayar tetap dan floor per item tampak sebelum Simpan, termasuk tanpaJS. NativeSave dan preview sama-sama menolak A20 terhadap paid30 secara spesifik. Histori memiliki tautan versi saat pembayaran/pembalik dicatat. Sesi/principal form bayar dan pembalik diperiksa ulang setelah snapshot ditutup. Flag Ubah mati tetap memakai reader anchor.

### Bukti pemilik terarah, bukan CI penuh atau eksekusi QA

| Pemeriksaan | Hasil/batas |
|---|---|
| Unit komponen |34 PASS: domain, Duplikat, direct-state, cash-lock, paid-lock/floor. Tidak menjalankan seluruh unit repo. |
| SQL parsial |7 kelompok PASS pada SQL16 final: A111/B111 paid30A→A20 ditolak tanpa hash bisnis berubah; hanyaA50/hapusB juga ditolak. A50/B111 menghasilkan pengganti161/AP131 dengan P asli tetap; pay10→AP121, balik30→AP151 dan peak40 menolakA35. Future100/reversal/net20 menolak80, hari yang sama net0 lalu20 mengizinkan80; draft-key collision, late request-lock, seluruhnya lunas block/reverse, tenant/SELECT tabel dasar dan edit–pay race satu pemenang. `parsial_koreksi_pg-targeted.log`. |
| Entry HTTP biasa |3 kelompok PASS: Simpan langsung→bayar30→daftar/detail→Ubah; preview/nativeA20 422 spesifik dengan input tetap/B tetap/nol mutasi; A50 Save303/replay; leaf pay10/reverseoriginal30, audit links dan reader dengan flag mati; unknownGET/POST404, tidak500. `parsial_entry_pg-targeted.log`. |
| PPN/tanggal/rollback/hak |4 kelompok PASS: A50 termasukPPN11% net45.045,05+tax4.954,95+B111 →GL161/AP131; A20 exclgross22,2 ditolak; calon50 day15 ditolak/day25 diterima peak 100/net 70; kegagalan reservasi akhir membatalkan mapping/GL/nomor/audit; kedua GET bayar/pembalik menolak user yang dicabut setelah snapshot, aktif dipulihkan finally. `parsial_edges_pg-targeted.log`. |
| Guard dan drift |3 kelompok PASS: grantprivateEXEC/disabledeferredtrigger membuat gatefalse dan rerunmigrasi menolak sebelumCOMMIT; mapping/ctx hilang menolak reader/writer tanpa SELFrepair; writer sintetis yang sengaja tidak menulisctx ditolak deferred saatcommit. Probe dipulihkan dan seluruh hash bisnis sama. `parsial_guard_pg-targeted.log`. |
| Campuran parsial |1 kelompok PASS: kaspengakuan111 tetap, paid30 pada APitem2 tetap, pengganti272/AP161/sisa131; preview/control0 dan perubahan kas/di bawahfloor/hapusitem ditolak atomik. `parsial_mixed_pg-targeted.log`. |
| Transisi lunas |1 kelompok PASS: sumber111 paid30 dikoreksi30 → Lunas/AP0 pada anchor lama; tidak dapat dibayar ekstra/diedit sebagaiseluruhnya lunas. Pembalik pembayaran asli membuka AP30 dan kemampuan Ubah parsial kembali. `parsial_lunas_pg-targeted.log`. |
| Caller jurnal lintasmodul |Tes kanonis existing dijalankan ulang pada0016: jurnal umum/replay, FakturJasaPPN/post/replay/penerimaanparsial/AR710k/tenantcontrol PASS. Nama/output tes menyebut0014 karena testlama tidak diubah. `koreksi_posting_regression_pg-targeted.log`. |
| Pembaca/caller lama |Aplikasi4df asli pada0016: health503/SELECT tabel dasar42501, tetapi POST lama Simpan native+Pay tetap menghasilkan SELFmap/ctx lengkap. Ini bukan penghentian seluruh tulis. `parsial_old_app_pg-targeted.log`. |
| Sebelum migrasi |Kode baru pada schema 15/15438: health/list/mixed detail/Ubah/control PASS, fase baca bisnis tetap. Login menulis auth seperti biasa. Tidak ada0016/financialwrite pada15438. `parsial_compat15_pg-targeted.log` berada pada base lab15. |
| Restore |PASS ke DBkosong `parsial_restore_check` dalam klaster15439 yang sama:46 tabel/map/ctx, binding role, sequence nama/last_value, views/gates/ACL lingkup16, replaykoreksi+legacy/V2 PMT/REV, tenant, oldsourcepaydenial/control0; source tetap. `parsial_restore_pg-targeted.log` dan `0016-restore-summary.json`. |

Base bukti privat ditunjuk `/private/tmp/lajur-parsial-0016-current.json`: `/var/folders/yv/1y5h47g17jgcwg2zngqbwrg80000gn/T/lajur-parsial-0016-juuqkxbx`. Target hanya container `ee5dfc56…`, PG18.7 pinnedimage, tmpfs512m tanpa mount sumber, loopback15439, label sintetis. Salinan fixture15 dari15438 dipulihkan dengan roleOID rebound dan perbandingan data yang dinormalisasi, lalu TLS. Source15438/15437 tidak dimigrasi. Checksum14 `14626396…` dan15 `83e39e9c…` tetap; SQL16 `627f9d3f1f08b1166cc142de689b832a63acbe4fd757208585af0bff475791c8`. Apply16 dua kali lulus idempotent; operator/data/metadata postcondition sebelumCOMMIT, tanpa memakai helper Railway --apply.

Dua kegagalan harness disimpan, bukan disembunyikan sebagai bug aplikasi: (1) nested savepoint menangkap error di dalam konteks sehingga release savepoint menemui transaksi gagal; (2) pemulihan ctx korupsi sebagai operator tanpa principal ditolak deferredguard. Log awal dipertahankan; harness diperbaiki. Prototype15439 dipulihkan dari backup15 sebelum run final; belum ada giliran QA atau data nyata yang dibuang. Seluruh log final di tabel di atas berasal dari schema 16 final. Commit terakhir sesudah tes hanya memperbaiki docstring modul; tidak mengubah executable behavior.

Backup sebelum16 `4a282f87…`423.821 byte dan sesudah16 `f7d3bbf8…`484.370 byte, mode600. SRE membaca hash/source/log dan menyatakan cocok. Batas restore: `is_called`, seluruh ACL klaster, restore lintas klaster sesudah16 dan hosted belum dibuktikan. Sesudah16, rollback14/15 tidak aman: wajib reader16-aware dengan tulis Ubah dimatikan atau fix-forward. Health503 pada pembaca lama tidak berarti semua POST lama berhenti; invariant wrapper/deferred tetap wajib.

### QA browser dan rilis masih tertunda saat freeze

QA `audit_qa_ui` menerima exact cf2/421 blob dan giliran eksklusif15439; root berhenti SQL/apply/reset. Sumber baru disiapkan sekali oleh root sebelum giliran: primary A111/B111 paid30A; seluruhnya lunas10 dan long160/bank40 mixed-paid hanya baca. Budget QA dua Simpan native (A50/B111 pada390, nominal sama/uraian berubah pada1366), kemudian satu pay10 dan satu reverseoriginal30 pada leaf. Owner setup dipisahkan dari pembacaan QA; tidak ada reseed atau perubahan pembayaran lama. Hasil QA belum dianggap lulus sampai laporannya sendiri tersedia. UIvisual menunggu screenshot, Scrum terminal menunggu laporan.

**CI tertunda exact cf2:** belum full; wiring portable migrasi/apply/fixture/test/restore14–16 keworkflow belum selesai. Workflow manual lokal belum dipasang di main; izin spesifik yang sudah ditanyakan tetap pending, tanpa pengulangan. Run penuh tetap hanya atas perintah Pak Wahid untuk run itu. Hasil fullBeta0013 dan kegagalan048662e/45550165090 bukan kelulusancf2. Hosted setelahlogin, backup/migrasi/deploy/resmokeSHA/HTTPS belum dilakukan. Rilis tetap TAHAN; tidak ada gerbang yang dilewati.


### Pemulihan QA0016 setelah komputer tidur

Kandidat tetap exact `cf2c3736f86acd578b59f7abeb6f0f02d1adbb75`,421 blob; hanya empat dokumen checkpoint berubah. Ekspor QA privat berada di `/private/tmp/lajur-parsial0016-independent-qa-zch5eeoz/source`. Run awal `runtime-aeerdyqy` meluluskan satu kelompok baca390 (normal entry, floor422, previewA50, Add/Search/Cancel/Back, CSRF403/perusahaan409), lalu navigasi Duplikat gagal dengan `net::ERR_NETWORK_IO_SUSPENDED`. Screenshot kegagalan menyebut komputer tidur. Ini kegagalan transport, bukan verdict bug aplikasi. Proses/session12293 diperiksa setelah tersambung: sudah tidak aktif. Tidak ada koreksi sah, pembayaran atau pembalik dari tahap itu.

Resume tidak mereset atau melakukan seed ulang. Attempt pertama berhenti sebelum browser pada perbedaan representasi tuple PostgreSQL dengan list JSON; kedua sisi dinormalisasi untuk perbandingan yang sama, tanpa mengurangi cakupan44tabel bisnis dan seluruh sequence last_value. Rekonsiliasi strict kemudian PASS: hash bisnis dan sequence sama dengan baseline sebelum tidur; primary belum dikoreksi. Run lanjutan `runtime-1psvdgzg` melewati kelompok390 yang sudah lulus; Duplikat parsial390 dan native tanpaJS A20→422/floor30/input+B tetap dilaporkan PASS. Kelompok390 yang bertumpang tindih tidak akan dihitung dua kali pada laporan terminal.

Gangguan transport kedua terjadi saat operasi baca status/file. Root reattach exact environment berhasil dan Dockerinspect baca-saja memverifikasi target `ee5dfc56…` masih running, pinnedimagePG18.7, label sintetis, loopback15439, tmpfs512m tanpa mounts. Tidak ada SQL/reset/perubahan container dari root sejak penyerahan QA. Tahap finansial QA masih ditahan sampai proses/receipt dan snapshot terkonfirmasi; anggaran asli tidak bertambah. Script finansial hanya dipersiapkan, belum diluncurkan menurut checkpoint QA saat catatan ini ditulis.

UIvisual telah membuka sendiri tiga PNG390: normal entry (masih loading), penolakanA20 dan previewvalidA50. PASS visual terbatas untuk label floor/pembayaran, input tetap dan pemisahan bruto222→161/pembayaran30/sisa192→131; belum verdict desktop/long/hasilSimpan. Scrum membaca checkpoint awal dan menemukan hanya drift catatan pemulihan yang kini ditambahkan; laporan QA mandiri final dan review terminal masih menunggu.

Pembersihan akhir akan menghentikan hanya proses app/harness/browser milik QA yang teridentifikasi, memastikan transaksi selesai lalu mengembalikan PGFREE. Marker eksklusif baru dilepas setelah konfirmasi. Data/jurnal/fixture, container tmpfs dan bukti tidak di-DROP/TRUNCATE/reset/stop, agar dapat direview. Tidak ada CI penuh, workflow, push/deploy atau data produksi dari pemulihan ini.


## Terminal0016 — aplikasi4ee, QA selesai, gerbang publikasi diperiksa

Aplikasi final `4ee3862510d99b57270be7f4540279ab86ccb3c0`, parent finansial `cf2c3736f86acd578b59f7abeb6f0f02d1adbb75`,421 blob masing-masing. Branch `fitur/koreksi-biaya-parsial-nov25`, satu pemilik implementasi root. Tidak ada perubahan runtime setelah4ee; commit checkpoint berikutnya hanya dokumentasi. SQL14/15 tetap dan SQL16 masih `627f9d3f1f08b1166cc142de689b832a63acbe4fd757208585af0bff475791c8`.

**Verdict pemilik sesudah laporan mandiri:** koreksi biaya parsial lulus cakupan lokal yang tertulis; P2 konteks pembayaran ditutup pada4ee. Edit sumber yang seluruh utangnya sudah lunas tetap belum didukung. Ini belum tersedia di Beta dan belum mempunyai kelulusan CI penuh.

| Alur/halaman | Sesuai rencana? | Hasil, versi dan perangkat | Bukti/reproduksi aman |
|---|---|---|---|
| Riwayat → detail → Ubah, A111/B111 paid30A | Sesuai; satu halaman, satu Simpan | PASS QA CF2,390/1366 | Normal menu, nomor akar, tanggal asal, penerima tetap, minimum bruto30, preview A50:bruto161/paid30/sisa131. |
| A20, dengan B111 tetap | Harus ditolak per item, bukan ditutupi B | PASS preview422 dan native tanpaJS422,390/1366 | Pesan Item1/minimum30, input tetap,44hash bisnis dan last_value tetap. Tidak ada pemindahan alokasi/jurnal koreksi. |
| Duplikat biaya parsial | Transaksi baru tanpa simpan implisit | PASS baca-saja CF2,390/1366 | UUID/key baru, revisi0, nomor/ref/due kosong, harga raw111/111; tidak mewarisi pembayaran/jurnal/sisa. Tidak disimpan. |
| Teks panjang, keyboard, state | Sesuai dalam kasus yang diuji | PASS baca-saja CF2,390/1366 | Penerima160/bank40 sebelum/sesudahJS, rincian via Enter/Tab, ID unik dan tidak ada overflow. |
| Dua koreksi sah | Sesuai; sumber/P/B tetap | PASS native303:390 v2 A50/B111;1366 v3 nominal sama/uraian berubah | AkarBY-2026-105, fisik baru110/111, dua pasang pembalik+pengganti; setiap event empat reservasi. Bruto161,paid30,sisa131. |
| Retry dan tab lama | Tepat sekali dan konflik jelas | PASS CF2,390/1366 | Replay303 tanpa row baru; key sama/payloadbeda409; tab lama preview/AJAX409, input tetap dan Save nonaktif/tautan terbaru. |
| Pembayaran10 pada leaf | Tetap pada anchor asal | PASS browser CF2 | Satu PMT10, rawdoc tetap primary/item1, ctx requestedleafv3; AP121, floor40. Tidak mengubah P30 asal. |
| Pembalik ORIGINAL30 | Membalik akun/nilai asal, tanpa mengubah P | PASS browser CF2 +closure baca-saja | Dua baris GL tepat sebagai multiset: D kas30/K AP30; actor/date/key/ctx tepat, seluruh row lama tetap; AP151/floor40. Tidak mengulang pembalik yang sudahCOMMITTED. |
| Laporan dan audit | Sesuai cutoff dan lineage | PASS CF2; flagoff390/1366 |12Juli AP131,13Juli121,14Juli151; kontrol0. Tautan versi saat P/K dicatat benar; reader tetap ketika Ubah404 karena flag mati. A35 ditolak floor40. |
| Lunas sebagai sumber Edit | Belum didukung, ditahan eksplisit | PASS penolakan CF2,390 | Alasan jelas; tidak ada formaktif atau Save. Bukan klaim fitur Ubah lunas tersedia. Transisi sah parsial→Lunas dan pembalik membuka kembali dibuktikan owner terpisah. |
| Isolasi/CSRF/perusahaan | Sesuai kasus negatif | PASS CF2,CSRF403/company409; roleB denied | RoleB Ubah hanya scaffold kosong disabled/pesan generik tanpa nilai A. Pada4ee, Pay/Reverse A memberi404 tanpa konteks privat. |
| Konteks form bayar/pembalik | P2 CF2 diperbaiki | PASS5 kelompok baca-saja4ee,390/1366 | Header BiayaBY-2026-105/Versi3/Item1, sisa40, bank1110/jumlah10000 diisi laluKembali tanpaSubmit; reverseNEW10 diisi laluKembali. ID/aria/keyboard tepat. Halaman sudahdibalik/lunas memakai konteksnya sendiri tanpa form. |
| UI visual | Penilaian sendiri, terpisah dari ledger | PASS terlingkup; P2 ditutup | Reviewer membuka14PNG CF2 (termasuk temuanP2), lalu6PNG4ee untuk closure. Tidak mengklaim klik/posting dari gambar. |
| Beta, CI penuh dan deploy | Belum diuji/dilakukan untuk kandidat | BELUM DIUJI /TAHAN | Hasil fixture/targeted tidak diganti label sebagai hosted atau fullCI. |

### Bukti independen dan penggunaan ulang

QA `audit_qa_ui` melaporkan17 kelompok unik CF2:12baca-saja dan5finansial/pembaca. Budget unik tepat2Edit+1Pay10+1Reverse30, seluruh receipt disimpan sebelum assertion lanjutan. Laporan kanonis: `/private/tmp/lajur-parsial0016-independent-qa-zch5eeoz/independent-parsial-final-report.md` dan `.json`. Folder finansial `runtime-lby578a2`, closure `runtime-9u7mpzp2`.

P2 form pembayaran ditemukan sendiri oleh UI: nomor biaya/versi/item belum terlihat. Patch4ee menambah helper markup escaped dan dua renderer+aria saja. QA mengekspor421blob4ee sendiri, memeriksa420file lainnya identik byte; setelah menghapus hanya tambahan markup/aria, AST seluruh modul juga identik CF2. Query, input, action, otorisasi, CSRF, JS, SQL dan mutator tidak berubah. Karena itu ledger CF2 dipakai ulang secara terbatas, **tidak diposting ulang pada4ee**.

QA addendum4ee:5kelompok baca-saja PASS, nol POST bisnis (POST hanya login).44tabel bisnis dari46base dan seluruh last_value sama sebelum/sesudah serta sama finalCF2. Laporan kanonis terpisah `/private/tmp/lajur-parsial0016-independent-qa-zch5eeoz/presentation-4ee3862510d9/independent-parsial-presentation-report.md` dan `.json`; manifest `presentation-source-reuse.json`, runtime `runtime-ogqvand6`. Laporan/receipt/attempt CF2 tetap dipertahankan. FE dan AppSec mereview source patch sendiri; UIvisual membuka enam screenshot baru dan menutup P2.

### Attempt gagal dan batas yang tetap terbuka

Seluruh attempt dipertahankan. Sleep/network suspended dan tuple/list normalisasi dijelaskan pada catatan pemulihan. Attempt desktop setelahCari pernah tertahan loading15detik; tidak ada perubahan app saat probe bersih kemudian PASS. Rootcause attempt tersebut belum ditetapkan dan trace request-level lengkapnya tidak tersimpan; jangan menyebut penyebab pasti atau menghapusnya dari riwayat.

Dua assertion harness berikutnya diperbaiki agar sesuai kontrak yang ada: GET lunas memang tidak merender form/Save, dan roleB masih boleh melihat scaffold generik disabled tanpa data privat. DOM serta hash aktual dipakai untuk denial, bukan asumsi source. Setelah pembalik30 sudah303/COMMITTED, harness salah mengharuskan urutan ordinal GL sama seperti pembayaran. Closure memeriksa **multiset dua baris akun/debit/kredit persis**, actor/date/key/ctx dan row lama; tidak mengulang posting atau hanya membandingkan total.

Bukti owner34unit, SQL/HTTP/PPN/race/rollback/restore di bagian preflight tetap terpisah dari eksekusi QA17+5. Sequence hanya last_value, bukan is_called; audit aksesibilitas penuh, beban data besar, restore lintas klaster dan hosted belum dibuktikan. Sumber yang sudah seluruhnya lunas, Print dan persediaan/HPP tetap gap tersendiri.

### Pembersihan dan cadangan final

QA mengembalikan PGFREE15439 pada kedua fase. Semua PID harness/caffeinate yang tercatat sudah hilang, browser/Playwright/server loopback ditutup, klien lain kosong; bukti ada pada dua `cleanup-status.json`. Pencegah idle hanya sementara, tanpa pengaturan OS permanen. Root memeriksa bukti PGFREE lalu melepas marker `QA-EXCLUSIVE`, merekam `qa-release-final.json`. Tidak ada DROP/TRUNCATE/reset/stop container. Fixture/jurnal dan arsip sengaja dipertahankan untuk review, bukan disebut semua resource sudah dihapus.

SetelahPGFREE, root membuat backup read-only dari target15439 yang kembali diperiksa ID/image/port/label/tmpfs/nootherclients. Arsip `after-qa-0016-cf2-4ee.dump`,495.779byte,mode600,SHA256 `daea636673ef8c016f415f31c141986e985c7d991501dae67385ba2b748cdd3c`; daftar/data arsip terbaca serta memuat leaf e91049ab… dan pembalik7c94253e…. Summary `after-qa-0016-backup-summary.json` berada di base lab16. **Arsip final ini belum direstore**; pembuktian restore fungsional tetap arsip sebelumnya f7d3bbf8…, tidak diwariskan sebagai hasil baru. SRE memeriksa hash/format/filecleanup sendiri, bukan menjalankan PG/Docker ulang. Tidak ada operasi15438/15437/hosted dari backup akhir.

### Arahan publikasi terbaru dan readback gerbang

Pak Wahid kemudian memberi instruksi langsung: push dan deploy jika selesai. Ini mengizinkan publikasi kandidat yang siap; aturan CI penuh per-run tetap berlaku dan tidak dianggap otomatis dicabut. Root membaca ulang sumber resmi sebelum mutation:

- GitHub private `hadimulyautama/lajur`, defaultmain `eb1f446b5c3e448acd6f360a2774b1bcd944be49`. Metadata branch menunjukkan protected=false/enforcementoff. Endpoint proteksi/rulesets mengembalikan403 karena fitur paket, bukan alasan mengubah visibilitas atau melewati kebijakan.
- Hanya workflow428957709 `Jurnal Lajur` terdaftar, state `disabled_manually`. PR18 masih draft head048662ee, basis/live e2c476f; riwayat CI merah belum menjadi hasil lulus.
- Source kandidat memiliki `lajur-full.yml` dengan **workflow_dispatch saja** dan `lajur-targeted.yml` dengan **pull_request saja**, unit terpilih saja. Push isolatedbranch tidak menjalankanfull; tidak memakai skipCI. Pemisahan ini belum terpasang sebagai workflowmanual di defaultmain.
- Railway readback hanya service existing lajur-beta di accounting: branchfix/tabel-utang-hp-nov25, commite2c476f, deployment4e09f6a6…SUCCESS, tanpa stagedchanges. Tidak ada konfigurasi/deploy yang diubah pada pemeriksaan.

Source uji terarah lolos dan izinpush terbaru diterima; publikasi dilakukan hanya pada cabang kandidat setelah checkpoint direview. **Deploy tetap menunggu gerbang relevan**, termasuk urutan kandidat sebelumnya/CI exact yang belum lulus, wiring portable14–16, backup+migrasi resmi hosted dan reader16-aware rollout. Tidak ada perintah run penuh baru, pemasangan ulang workflowmain, perubahan requiredcheck atau bypass CI merah. Status push/CI/deploy aktual berikutnya harus ditambahkan berdasarkan readback, bukan diasumsikan dari instruksi pengguna.


### Persiapan gerbang portable — keputusan review arsitektur/SRE

Review baca-saja `audit_architecture` dan `audit_sre` pada source `4ee38625` selesai. Workflow manual existing masih berakhir pada schema0013; belum mencakup upgrade0014–0016. Menjalankan workflow itu sekarang tidak membuktikan cakupan penuh kandidat terbaru. Belum ada implementasi atau run portable baru.

Rancangan yang dapat ditinjau: pertahankan job regresi0013; tambahkan job upgrade mandiri dengan service PostgreSQL18.7 dan seed minimal. Job baru menjalankan core0001–0003, renderer `--sql`0004–0013, lalu apply dua kali dan oracle sesuai tahap0014→0015→0016, serta restore ke database kosong dalam cluster yang sama. Gate akhir harus menunggu kedua job, tanpa melemahkan assertion lama. Seed mencakup pembayaran legacy aktif dan sudah dibalik agar backfill tidak hanya diuji pada tabel kosong.

Manifest CI wajib memverifikasi ID service, image digest, port loopback, run/attempt dan SHA checkout; tolak host bind dan verifikasi anonymous volume milik service bila ada. Jangan menyamarkan runner sebagai adapter lokal15438/15439, memakai pointer `/private/tmp` Mac, mengimpor modul tes yang menulis saat impor, atau menjalankan renderer `--apply` ke Railway. Restore membandingkan `last_value` dan `is_called`; old-app memerlukan checkout SHA lama tersendiri. Source guard, compatibility, replay, race, rollback, browser dan restore tetap bagian gerbang. Full CI tetap hanya atas perintah khusus pengguna untuk run exact SHA.

Review terminal dokumentasi oleh `scrum_checkpoint`: empat diff dokumen dan dua laporan QA dibaca sendiri; klaim17CF2/5baca-saja4ee, reuse source, batas hosted/full CI, cleanup dan arsip final yang belum direstore konsisten. Review ini tidak menjalankan tes atau mengubah remote.


### Publikasi kandidat dan koreksi entrypoint unit

Push atomik pertama berhasil: cabang dependensi `fitur/riwayat-biaya-lanjutan-nov25` exact `5367e693aaabc5a8b0e9399a5e1a1fba38806c6f`, kandidat parsial `fitur/koreksi-biaya-parsial-nov25` exact `42323821f9620086349c125daf7edfa06091d183`. Kedua ref diverifikasi lewat remote; worktree bersih setelah commit checkpoint. PR draf bertumpuk [#19](https://github.com/hadimulyautama/lajur/pull/19) dibuka tanpa mengubah main atau PR18.

Run terarah otomatis [45628814653](https://github.com/hadimulyautama/lajur/actions/runs/45628814653) pada4232382 terminal FAILURE: unit parsial gagal sebelum assertion dengan `ModuleNotFoundError: app`. Runner memanggil script langsung dan tidak menyediakan PYTHONPATH; dua unit sebelumnya lulus. Ini bukan kegagalan posting dan bukan CI penuh. Tidak melakukan rerun head merah yang sama.

Perbaikan terbatas pada bootstrap impor `test_biaya_parsial.py` dan `test_biaya_campuran.py`: resolve direktori rebuild lalu tambahkan ke sys.path sebelum impor app, mengikuti unit existing. Tidak mengubah assertion, runner/workflow, aplikasi, SQL atau data. Masing-masing4tes lulus dari repo dan dari `/private/tmp` dengan PYTHONPATH dihapus; hasil remote head baru harus dibaca setelah push. Bukti QA aplikasi4ee tetap digunakan sesuai kesamaan source, bukan dianggap menjalankan ulang keuangan.

Readback Railway sesudah push pertama tetap deployment `4e09f6a6-bec1-4b4d-b134-7d461f8c563b`, SUCCESS, source `fix/tabel-utang-hp-nov25`/`e2c476f499faad14c9c1a9d052df324d869cd703`. Belum ada deploy kandidat, migrasi hosted atau uji setelah login. Full CI dan persiapan portable0014–0016 masih tertunda; targeted hijau sekalipun tidak menghapus gerbang itu.


## Rilis Beta81d9637 — pengecualian CI khusus dan verifikasi aktual

Pak Wahid memilih secara eksplisit: “Deploy berdasarkan QA dan tes terarah yang sudah lulus, tanpa CI penuh; ubah syarat rilis ini saja. Backup, migrasi dan verifikasi Beta tetap wajib.” Ini menutup gerbang rilis khusus PR19, bukan kelulusan full CI, izin run penuh baru, perubahan main, atau penghapusan utang pengujian. Workflow lama tetap disabled; pemasangan manual main tidak dicoba ulang. PR18 tetap utuh.

| Bukti | Hasil dan batas |
|---|---|
| Source | Beta dipin ke81d9637, aplikasi sama dengan4ee yang ditutup QA; perubahan berikutnya hanya dokumentasi. |
| Target | Project5518c07b…, environment accounting/d88245f4…, webf5691230…, DB83038144…, volume47a0f73c…; tidak ada layanan duplikat atau layanan lain disentuh. |
| Tes |43unit terpilih lokal PASS; targeted GitHub45629326219 exact81d SUCCESS. QA17CF2+5baca-saja4ee tetap bukti terpisah, bukan diulang/disebut full CI. |
| Backup aktual |581.684byte, SHA256 `ba098b7e103735ca71c33bf1638de4273b5e4531792859db0085574dad9ac14d`, disimpan mode600 dalam folder700 di volume Beta; tidak diekspor. |
| Pemulihan backup |Restore schema0013 ke DB terisolasi dalam klaster yang sama:42tabel termasuk roleOID,3sequence last_value/is_called, definisi/owner/RLS/trigger/policy dan ACL semantik schema/tabel/kolom/fungsi cocok. DB restore dicabut akses PUBLIC dan dikarantina ALLOW_CONNECTIONS=false. Ini bukan restore pasca0016, lintas klaster, atau seluruh ACL klaster. |
| Jeda tulis |Default transaksi DB sementara read-only, seluruh koneksi aplikasi lama didrain dan koneksi baru identity/A/B diperiksa. Sumber pada freeze akhir cocok dengan backup yang sudah terverifikasi. Pengaturan semula kosong dipulihkan lewat RESET; status UNFROZEN. |
| Reader dahulu |Deployment e5fa7625… SUCCESS, SHA81, Ubah0. Health/login HTTPS200 pada schema0013 sebelum migrasi; kompatibilitas awal aktual terbukti, bukan diwarisi dari fixture0015. |
| Migrasi |0014→0015→0016 masing-masing sekali COMMITTED, marker dan checksum renderer disimpan. Wrapper terikat project/env/service/deploymentDB9562ed18…/volume/mount; PGOPTIONS read-write diberikan eksplisit di dalam env-i operator, sedangkan sumber aplikasi tetap dibekukan. |
| Pemeriksaan0016 |Baca-saja sebelum unfreeze:41tabel lama selain migrasi_modul dan3sequence persis tetap, seluruh checksum cocok, jurnal seimbang, jumlah backfill lengkap. Kedua role lolos gate/konteks, kontrol AP nol pada25Nov dan31Des, view perusahaan lain0. Tidak memposting transaksi hosted. |
| Aktivasi akhir |Deployment `c63d6e34-0f72-4488-8c30-dfdb3133d605` SUCCESS pada25Nov2026 pukul21:37WIB. Runtime SSH terbatas memastikan SHA81, deployment tersebut, Ubah1 dan fingerprint reader `31eb0ff0…186f9e3` cocok source QA. Tidak ada staged changes tersisa. |
| HTTPS publik |Health/login200; akun, buku besar, Biaya, Kas & Bank, penjualan dan laporan dokumen Biaya menolak signed-out dengan401/halaman masuk generik/no-store. Tidak memakai kredensial staf. |

Receipt privat nondata berada di `/private/tmp/lajur-release-81d9637`: backup-restore-receipt.json, final-frozen-backup-check.json, migration-receipts.json, post16-verification.json, final-unfreeze.json, web-runtime-verification.json, https-signedout-final.json. Arsip dump tetap internal pada service DB. SRE membaca receipt sendiri dan membedakan bukti pemilik dari eksekusi reviewer. QA publik browser dilaporkan mandiri terpisah.

Riwayat kendala tetap dicatat. Rencana awal ekspor dump ke stdout/base64/lokal ditolak review otomatis karena risiko data finansial privat; proses tidak berjalan dan tindakan tidak diulang. Alternatif backup/restore internal tidak mengirim dump ke chat/lokal. Folder backup semula memerlukan pembuatan oleh root; percobaan itu berhenti sebelum perubahan DB. Query drain awal memiliki literal persen yang salah untuk parameter psycopg; finally memulihkan DB dan metadata mengonfirmasinya. Comparator restore awal menganggap NULL ACL kosong; diagnosis baca-saja menunjukkan tabel/sequence/definisi cocok, hanya grant owner eksplisit versus default. Normalisasi acldefault mempertahankan seluruh hak owner/PUBLIC/grant-option serta schema/kolom, direview SRE, lalu lulus. Saat jeda dibuka untuk diagnosis, freeze akhir membuktikan sumber masih sama dengan backup sebelum cutover.

Probe HTTPS pertama keliru mengharapkan303, lalu memakai path daftar yang tidak ada (`/biaya/dokumen`, `/faktur-jasa`). Kontrak source401 dan rute nyata `/biaya`/`/penjualan` digunakan pada pemeriksaan final; tidak ada aplikasi yang diubah untuk memenuhi oracle keliru. Tidak mengulang transaksi, migrasi, backup atau restore yang sudah tercatat berhasil.

**Batas rilis:** posting/edit/pembayaran setelah login pada Beta BELUM DIUJI; kredensial tidak ditebak atau diminta di chat. Uji tulis browser dan angka tetap fixture sintetis yang source-nya cocok. Edit sumber seluruhnya lunas dan Print tetap gap. Recovery setelah0016 wajib reader81/Ubah0 atau perbaikan maju; jangan memilih rollback e2/4e09 atau reader≤15 hanya karena Railway menawarkannya. Full CI portable0014–0016 dan default-main manual tetap pekerjaan tertunda; pengecualian ini tidak berlaku otomatis untuk rilis berikutnya.


Penutupan QA publik mandiri: `audit_qa_ui` membaca laporan sendiri pada `/private/tmp/lajur-release-81d9637/independent-public-smoke.md` dan .json. CUA Chrome resmi390×844/1366×900 dipakai: label/form login terlihat, Tab Email→Kata sandi→Masuk lulus; Biaya dan Penjualan signed-out menampilkan pemulihan generik dan Enter pada Masuk kembali menuju login. Tiga GET cookie-free independen/login200,/biaya401,/penjualan401 no-store. Tidak mengetik kredensial, menekan Masuk, POST atau mengakses Kledo; viewport dikembalikan, tab uji ditutup. Screenshot diamati di output CUA, bukan file lokal. Ini bukan login/posting hosted atau audit aksesibilitas penuh. Root membaca laporan kanonis sebelum menyimpulkan. Scrum `scrum_checkpoint` selesai review empat diff dokumen; tidak menemukan overclaim material dan tidak mengklaim pemeriksaan runtime sendiri.


## Tanggal tampilan DD-MM-YYYY — lokal

Teks tanggal daftar/detail/riwayat/pratinjau di Biaya, Kas & Bank, Jurnal, Pajak dan Faktur memakai DD-MM-YYYY. Nilai input tanggal, URL, parser, snapshot JSON dan CSV tetap ISO. Review source frontend PASS; native datepicker tetap mengikuti browser/OS. Total100 unit terpilih PASS (4 tanggal,44 Biaya,13 dokumen,11 Faktur preview,17 Pajak,6 KasBank,5 shell), bukan suite penuh. Belum diuji browser pada SHA perubahan tanggal atau di Beta. Hapus belum diimplementasikan. Tidak push/deploy atau CI penuh.

## Kandidat0017 Ubah seluruh-item Bayar Langsung — lokal, belum rilis

Arahan user membedakan sumber sejak awal bayar langsung dari utang yang kemudian lunas. Worktree/cabang terpisah `lajur-koreksi-biaya-langsung`/`fitur/koreksi-biaya-langsung-nov25`, baseline b0cbe7e (aplikasi Beta81). Migrasi0017 menambah capability/private guard dan cabang writer;0014–0016 tidak berubah. Klasifikasi memakai seluruh histori root dan tidak ada PAY, bukan sisa AP0. Pengganti1–40item tetaplangsung; nominal/akun/penerima/rekening/pajak/tag/tambah/hapus/susunan boleh diperbaiki. Mixed/partial tetap memakai guard kas dan anchor lama; AP yang kemudian lunas tetap diblok oleh Ubah.

Backend, arsitektur, frontend dan UX meninjau source sendiri; akuntansi memberi oracle186k→161k. P1 gate yang mencoba membaca registry owner-only ditutup dengan deteksi katalog tanpa grant baru. P2 D/K panjang dipisah dan judul bank dibungkus; P3 scaffold kategori belum diketahui dinetralkan. Unit terarah57PASS. Lab baru18.7/tmpfs/localhost15440 (bdf7b72d…) memakai salinan arsip QA sintetis16 SHAdaea6366…, bukan data hosted. Lab15437–15439 tidak diubah/reset. Race pg_isready pada server init pertama diperiksa (role0/schemaabsen) lalu dilanjutkan pada container yang sama.

Bukti pemilik: reader baru sebelum17 pada schema16 health/list/detail PASS, allcash masih diblok eksplisit, hash bisnis tetap. Apply17 dua kali/idempotensi PASS,46tabel selain marker dan sequence last_value tetap, gate staf tanpa SELECT registry. Peringatan shim muncul saat renderer stdlib dipanggil melalui python3 tanpa psycopg; pemanggilan tes diganti sys.executable, tanpa mengulang migrasi yang berhasil. Enam kelompok SQL PASS: oracle dua bank/tiga penerima/PPN (bankA+38.8k/B−13.8k, beban−22.8k/inputVAT−2.2k), immutable sumber/2jurnal/4keys/SELF; replay/konflik/stale/tenant/koreksi kedua; targetAP/41item/bankinvalid dan kegagalan faseakhir rollback; periode tutup/replay/restorestate; konkuren satu pemenang; regresi A20<paid30 ditolak/A50AP131, AP-lunas Ubah tetap diblok, mixedcashlock/control0.

HTTP melalui login contoh→Simpan Biaya→daftar/detail→Ubah→preview/Batal→Simpan native303/replay/konflik/flagoff PASS. Transport Mac sempat terputus; attach strict ke envyangsama dan receipt membuktikan proses sudah selesai/aktivitasPGnol, tidak mengulang transaksi. Perbandingan hash HTTP semula menghitung snapshot berulang per tabel; helper diperbaiki menjadi sekali per pemeriksaan tanpa mengubah assertion atau aplikasi. QA browser independen menunggu arsip SHA kandidat. Seluruh ini **bukan CI penuh/hosted**; pengecualian#19 tidak berlaku untuk rilis berikut. Tidak push/deploy/main.

User juga meminta tanggal tampil DD-MM-YYYY dan Hapus dokumen seperti Kledo. Keduanya masih pekerjaan aktif berikutnya, belum dinyatakan tersedia. Hapus harus hilang dari daftar aktif/laporan dengan satu konfirmasi plainHapus/catatanopsional; audit internal tidak menjadi pekerjaan jurnal manual. Dokumentasi resmi Kledo mendukung unpaid/partial/paid serta kas/bank terkait; pembatas tanpa pembayaran yang semula diusulkan tidak dipakai sebagai aturan produk. Rancangan domain selanjutnya membalik GL leaf serta SELURUH PMT dan REV pada tanggal masing-masing secara atomik, termasuk histori dibalik/net0; periode/akun setiap event harus sah. Oracle dan dampak cutoff diperiksa ahli akuntansi terpisah. Belum implementasi18 atau bukti runtime Hapus.
