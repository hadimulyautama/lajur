# Tim Tiga — provenance Arus Kas exact108

Status **PRIVATE IMPLEMENTATION / PARTIAL SOURCE COVERAGE / NOT RUNTIME75 OR HTTP PASSED**. Basis sumber resmi1081308f6f714f8dc7afa482610ac80d4ef99113ece; parent reader20e7147842520bdf32ab3f2efc57d25af61e42d4. UIc4aee7a tetap terpisah dan tidak diubah. Tidak ada host, schema, role, query/writer existing, seed, dataBeta, PR, merge, push, deploy atau CI penuh yang diubah/dijalankan.

## Implementasi konkret

`arus_kas_provenance.py` menambahkan reader/aggregator read-only privat. Satu principal tenant, transaksi eksplisitRR/RO, lalu strict readiness75 existing; tidak ada pin/flag/weak-mode baru. Ledger tetap readerkas yang sudah dibuktikan. Capability probe memakai cara existing has_table_privilege; tidak GRANT atau membaca raw tabel privat.

Dua adapter aktif: (1) pembayaran_pembelian + tagihan_pembelian65 yang memang SELECT A/B: jenis stok/penerimaan→operasi, aset→investasi; (2) receipt pelanggan jasa dari view peristiwa_penerimaan_jasa bila SELECT tersedia, jika tidak hanya base receipt terima_faktur_jasa. View mencakup pembalik; view dan base tidak diunion agar tidak ganda. Semua receipt historis dipakai, tanpa filter invoiceaktif sekarang. Source/journal/tanggal/posted dan cash-account actual dijoin pada tenant yang sama; amount dan arah harus cocok persis dengan gross kas pada snapshot. Missing proof/mismatch/duplikasi/konflik tetap unmapped. Semua kategori+unknown+internal harus merekonsiliasi seluruh debit/kredit dan saldo. Tidak membuat fee, menghapus pembalik atau menjumlahkan laba/nominal sebagai kas.

Kategori berasal dari kontrak source yang divalidasi writer dan enum registry, bukan label/nama/prefix/memo/nominal atau tagfixture. Finance manual tidak diklasifikasikan otomatis. Report mengembalikan bukti perjournal dan alasanunknown, fingerprint ledger+cashset+ruleset+source yang deterministik. `period_complete` berbeda dari `source_coverage=PARTIAL_IMPLEMENTATION`; satu periode yang seluruh mutasinya punya bukti tidak berarti semua modul telah didukung.

`arus_kas_provenance_tampilan.py` adalah preview privat, bukan route. Menampilkan Operasi/Investasi/Pendanaan, **mutasi belum terpetakan**, transfer, alasan perjournal dan kontrol saldo. Preview HTML memakai model sintetis kecil, bukan oracleDesember atau receipt aplikasi.

## Audit13 jalur dan gap pembaca

Matriks PROVENANCE108-MATRIX.csv membedakan implementasi, semantik terverifikasi dan akses belum tersedia. Supplierbatch71 bisa campur barang/aset; scope alokasi direct_goods/receipt_invoice/asset_purchase adalah bukti. RefundDP71 dan DP65/70 mengikuti sumber ekonomi sebenarnya; engine65 juga menyimpan barang. Refund69/74 dapat berupa aset melalui historical effect_kind=asset, jadi bukan semua refund operasi. Raw leg/versi/alokasi71 privat; RPCdetail hanya terbaru dan history tidak membawa snapshot/alokasi lama. Jangan SELECTraw, memakai detaillatest untuk histori, atau membaca adapter pembayaran71 ditambah leg71 sehingga doublecount.

Proposal reader projection historis resmi ada di HISTORICAL-PROJECTION-CONTRACT.json. Ini perubahan kontrak pembaca yang perlu diselaraskan Jimmy/TimSatu **sebelum implementasi**. Belum dibuat fungsiSQL/RPC, migrasi, grant atau seal. Kewenangan dan registry tetap milik integrator. Projection hanya boleh membuka bukti existing; **ia tidak menciptakan purpose yang tidak ada**. Untuk setoran pemilik/pinjaman manual, jurnal_manual belum punya economic-purpose contract. Jika ingin klasifikasi otomatis kasus itu, diperlukan keputusan/fondasi evidence tersendiri; tidak dibangun atau ditebak di patch ini.

Supplier71 tidak punya fieldfee; sumallocations=amount dan satu cashcredit dibuktikan writer/deferredguard. Additional fee harus sudah menjadi posting kanonis dan mempunyai purpose evidence sendiri. Jurnal campuran dengan grossmismatch tidak dipotong/diperkirakan. Current adapter menahan seluruh claimyangtidakcocok sebagai unknown, menjaga jumlahkas.

## Bukti delta dan batas tepat

37 pemeriksaan **model sintetis + mocked adapter contracts**, bukan DB/receipt/role enforcement aktual, lulus. Mencakup stok vs aset pada tabel payment yang sama, service/reversal, duplikat/konflik, determinisme, grossfee, tenant/out-of-snapshot, puretransfer, privilege probe, preference view dan gagalstrict75 tanpa fallback. Tidak ada seed ulang, ujiangkaoracleDesember atau suitekosmetik. Bukti reader16PGcore/12model sebelumnya tidak diulang.

Setelah37cek, SQL diberi join eksplisit tenant+journalDATE+posted. Logic model/rule/loader contract tidak berubah; exact source sebelum join direkonstruksi dan hashcocok receipt37cek. SOURCE-FINAL-REUSE.json merekam ini. DeltaSQL final ditinjau source/sintaks, **belum dieksekusi pada75**; jangan mengklaim37cek membuktikan SQL75. Needed: caller75 dan receipt fixture Desember yang sama dariTimSatu untuk targeted integration; tidak membuat fixture pengganti.

Source17 berkas acuan exact108 byte-identik dan hashdicatat, termasuk filehost yang sebelumnya ditolak; tidak ada edit pada file tersebut. Dua helper source audit berjalan via connector; attach child ditolak previousDot dan tidak diulang. Root attachcloud resmi; helper tidak menjalankan terminal/seed. Tidak ada upaya memperoleh sesi/kredensial lain.

## Host /laporan — review saja

HOST-LAPORAN-REVIEW-SCOPE.md siap untuk Jimmy jalurkan ke review resmi. Menguraikan exact routeGET, router registration, asset helper allowlist, satu linksidebar dalamguardlama dan safeBack **exact**/laporan+closedkategori. Tidak memakai wildcard/fetchdata semua laporan, tidak mengubah bisnis/hak, dan tidak membuat deadlinks untuk laporan belum siap. Source masih tidak memiliki host/entry sidebar tersebut. Tidak mencoba ulang edit ditolak atau memindahkannya keowner/tool/path lain.

Bukti penolakan lama hanya handoffreview yang menyebut scopePython global ditolak sebelumeksekusi; rawreason tidaktersedia. Menyimpan proposal bukan approval resmi. Tidak ada action review non-eksekusi umum callable di thread; tidak menjalankan operasi host hanya untuk memancing approval. Jimmy/TimSatu harus menyelesaikan review yang asli. Bila nanti alat menolak, jangan bypass; relay kartu/hasil yang sebenarnya.

## Koordinasi, rilis dan rollback

Kontrak Desember26cek tetap direuse, bukan diujiulang dan bukan bukti posting75 otomatis. Mohon receipt/IDs posted yang sama serta handoff exact calon110 dariTimSatu. Satu paket juga mencakup TutupBuku, Persediaan dan PenyesuaianAset; tidak ada rilisparsial.

Rollback patch ini adalah revert tiga modul/QA/dokumen baru pada cabangprivat, tanpa rollbackdata. Tidak mengubah jurnal, reader75 atau pinregistry. Belum ada runtime baru untuk dibersihkan: hanya model/HTML/bukti/source disimpan. Tidak ada claimsiapdeploy atau metriklatensi. Integrasi projection/readiness baru, peran75, HTTPdanbukti lintasmodul tetap gerbang berikutnya.
