# Fase70 — QA independen PPN per item Biaya Berulang

Status: **DESAIN / BELUM DIJALANKAN**. Tidak ada DB, browser, data baru, migrasi, CI atau deploy dari dokumen ini. Pemilik implementasi/rilis tetap root. File QA ini tidak mengubah berkas Tim2/Tim3.

## Baseline dan batas bukti

Baseline sumber yang dibaca: rilis69 `bfffc6795ec765c08cb9ef2599b6673df7c5820a`, schema58. Bukti fase69 yang tidak berubah dipertahankan pada `../biaya69/QA69-FINAL-ACCEPTANCE.md`; delta H2 ada di runtime `qa69/startup-label-delta-58h2-20261207/`. H2 membuktikan tiga gate asli, label tanggal desktop/HP dan tanpa perubahan fakta, bukan PPN berulang70.

Titik reuse yang nyata:

- `app/dokumen_biaya.py:_item/pratinjau`: termasuk/belum termasuk PPN, pembulatan per item, beban versus PPN Masukan, minimum neto, batas total dan 50 baris jurnal.
- `app/dokumen_biaya_preview.py:hitung`: katalog perusahaan, PPN beli aktif/metode umum/versi efektif; pratinjau tidak menjadi izin posting.
- Migrasi0009 dan writer turunannya: validasi ulang serta snapshot PPN saat posting di bawah transaksi canonical. Tidak membuat kalkulator atau mesin jurnal kedua.
- Baseline58 masih menutup kolom PPN di `biaya_berulang58_form`, memaksa tanpa PPN di normalisasi/isian SQL58 dan membuktikan PPN0/snapshot null serta debit beban bruto pada proof trigger. Mengubah UI saja belum cukup.

## Kontrak penerimaan terkunci root + domain (belum bukti implementasi)

1. **Template baru menyimpan `pajak_id` stabil per item**, mode termasuk/belum termasuk dan pencatatan masukan/beban. Resolver memilih versi terbaru yang efektif pada tanggal kejadian D. Versi/tarif/akun bukan input tepercaya dari browser. Preview menampilkan versi hasil resolusi; dokumen sukses menyimpan snapshot versi aktual. Template yang memiliki item pajak memakai header `kontrak59` resmi; nilai/tipe persis mengikuti kontrak sumber59 yang dibekukan, bukan asumsi QA.
2. Tanggal pajak, jurnal dan jatuh tempo memakai tanggal kejadian terjadwal D; waktu eksekusi E tetap diaudit terpisah. `tempo_hari` ditambahkan ke D, bukan E.
3. Bila versi terbaru pada D tidak didukung, ada gap tanggal, master diarsipkan/dijeda, atau akun/tenant tidak sah: HOLD **PAJAK** dengan alasan jelas. Jangan memfilter versi baru yang tidak didukung lalu kembali ke versi lama, memperpanjang tarif kedaluwarsa, menghapus PPN atau menurunkan menjadi tanpa PPN. Canonical menerima hanya PPN beli metode UMUM dengan perlakuan terutang/nol.
4. Jadwal tetap Bayar Nanti. Pembayaran dilakukan pada Biaya hasil melalui engine yang sudah ada. PPN pada jadwal tidak menambahkan pembayaran tunai, refund atau metode pajak baru.
5. Referensi berpajak diisi pengguna dan wajib tidak kosong; UI menjelaskan bahwa referensi tersebut disalin ke setiap Biaya hasil. Bukan referensi palsu yang dibangkitkan Sistem, bukan Faktur Pajak atau hak pengkreditan yang telah diverifikasi. Jangan menambah langkah acknowledgement baru. Fixture memakai referensi pengujian dan mempertahankan peringatan tentang bukti.
6. Edit template menjadi versi jadwal baru untuk kejadian berikut/tertunda yang disetujui sesuai alur58 existing. Publikasi versi pajak baru tidak perlu mengedit template: `pajak_id` tetap, tanggal D memilih versinya. Audit versi jadwal, publikasi pajak, versi pajak hasil dan eksekutor Sistem dibedakan. Kejadian sukses/receipt/snapshot/jurnal lama tetap utuh. Hapus jadwal menghentikan berikutnya, bukan menghapus hasil lama.
7. Legacy58 tanpa pajak mempertahankan item mentah **8 field**, payload/header/snapshot dan exact replay; tidak ditulis ulang menjadi kontrak59 atau di-backfill. Satu ordinal berikut tanpa pajak tetap memakai jalur lama yang sah. Referensi/shape baru hanya berlaku pada template baru/versi baru sesuai kontrak.

Tidak ada tarif atau ketentuan hukum produksi ditetapkan oleh oracle. Angka11%,12%,10%,20%,50%,100% di bawah semata fixture matematika, bukan tarif yang dinyatakan berlaku.

## Matriks dukungan

| Alur/perlakuan | Baseline58 | Target70 | Bukti baru minimum |
|---|---|---|---|
| Semua item AP tanpa PPN | Sudah didukung69 | Tetap didukung | Satu legacy replay + satu next ordinal; reuse bukti69 lain |
| AP, belum termasuk, PPN Masukan | Belum didukung | Ya, engine biasa | O1-R1, snapshot+GL+utang |
| AP, termasuk, PPN Masukan | Belum didukung | Ya | O1-R2 |
| AP, belum termasuk, PPN menjadi biaya | Belum didukung | Ya | O1-R3 |
| AP, termasuk, PPN menjadi biaya | Belum didukung | Ya | O1-R4 |
| Campuran seluruh perlakuan per item/penerima | Belum didukung | Ya | Satu O1 lima item, urutan/identitas tidak bercampur |
| Tarif nol, metode umum, snapshot versi tetap ada | Belum didukung di jadwal | Bila kontrak engine biasa dipertahankan | O3; jangan disamakan dengan tanpa PPN |
| Tanpa PPN tetapi masih mengirim pajak_id/pencatatan | Ditolak normalizer58 | Tetap ditolak | N1 tanpa write |
| Master arah jual, nilai_lain/khusus/dibebaskan/tidak_dipungut/bukan_objek/belum_ditetapkan | Tidak didukung engine biaya saat ini | Di luar fase70 | UI menjelaskan/tidak menawarkan; tamper ditolak |
| Bayar langsung/campuran tunai dan AP pada jadwal | Tidak didukung58 | Di luar fase70 | Tidak membuka opsi palsu; engine Biaya biasa tetap tidak berubah |
| Penentuan hak pengkreditan legal otomatis/faktur pajak eksternal | Tidak tersedia | Di luar fase70 | Tidak memberi klaim legal baru |

## Oracle angka independen

Detail literal input/expected berada di `ORACLE70.json`; satuan angka expected adalah **sen rupiah**, bukan rupiah. Seluruh expected dinyatakan di QA, tidak dibangkitkan dari fungsi backend yang sedang diuji.

O1 lima item, semua AP:

| Item | Input Rp | Mode | Pencatatan | Dasar Rp | PPN Rp | Bruto Rp | Debit beban Rp |
|---|---:|---|---|---:|---:|---:|---:|
| R1 | 100.000 | belum termasuk11% | masukan | 100.000 | 11.000 | 111.000 | 100.000 |
| R2 | 55.500 | termasuk11% | masukan | 50.000 | 5.500 | 55.500 | 50.000 |
| R3 | 20.000 | belum termasuk11% | beban | 20.000 | 2.200 | 22.200 | 22.200 |
| R4 | 11.100 | termasuk11% | beban | 10.000 | 1.100 | 11.100 | 11.100 |
| R5 | 30.000 | tanpa PPN | kosong | 30.000 | 0 | 30.000 | 30.000 |

Jumlah dasarRp210.000, PPNRp19.800, bruto/utangRp229.800, bebanRp213.300 dan PPN MasukanRp16.500. Kredit AP penerima S1Rp163.200 (R1/R3/R5); S2Rp66.600 (R2/R4). Saldo kas/bank dan persediaan tidak berubah. Jika akun AP keduanya sama, GL agregatRp229.800 tetap harus disertai oracle subledger per penerima dan per item.

O2 batas pembulatan per item (tarif fixture):

| Input/mode | PPN dihitung | Expected |
|---|---|---|
| Rp0,05, belum termasuk10% | Rp0,005 | PPNRp0,01; netRp0,05; brutoRp0,06 |
| Dua item masing-masing seperti di atas | Dibulatkan per item | PPNtotalRp0,02; brutototalRp0,12; bukan pembulatan atas subtotal |
| Rp0,03, termasuk20% | Rp0,005 | PPNRp0,01; netRp0,02; brutoRp0,03 |
| Rp0,01, termasuk100% | Rp0,005 | Tolak: setelah pembulatan net0sen |
| Rp0,02, termasuk100% | Rp0,01 | Terima: net1sen dan PPN1sen |
| Rp0,00 atau input0,001 | Bukan nominal sah | Tolak; jangan bulatkan input secara diam-diam |
| Batas MAX_MINOR sebagai dasar lalu ditambah11% | Bruto melebihi batas | Tolak di preview/save; tidak boleh baru gagal saat worker |

O3 tarif nol berbeda dari tanpa PPN: dasar/brutoRp100.000, PPN0; versi/snapshot/metode/pencatatan tetap dapat ditelusuri. Pilihan masukan tetap memerlukan akun pajak yang sah sesuai kontrak engine, meski nilainya0.

O4 adalah **kasus accounting lain**, bukan revisi O1: lima item fixture11% dengan A belum-termasuk/masukanRp100.000, B termasuk/masukanRp111.000, C belum-termasuk/bebanRp50.000, D termasuk/bebanRp55.500, E tanpaPPNRp25.000. Expected DrBebanRp336.000 + DrPPNMasukanRp22.000 = CrAPRp358.000. PPNtotalRp33.000, termasuk Rp11.000 yang menjadi beban. S1(A+B)Rp222.000, S2(C+D)Rp111.000, S3(E)Rp25.000; kas0. Literal terpisah pada O4 JSON, berasal dari oracle akuntansi independen; tidak mengganti angka O1Rp229.800.

## Matriks kasus terarah

Semua kasus70 berikut **BELUM DIUJI**. Rencana bukan bukti lulus. Kelompokkan pada satu fixture milik root, satu writer QA dan distinct intent yang dicatat sebelum setiap POST. Root memberi GO sesudah kontrak, source, hash dan harness ditinjau.

| ID | Entry / pengaturan sintetis | Tindakan | Expected / oracle dan bukti |
|---|---|---|---|
| P1 | Login asli A → Biaya → Biaya Berulang → Tambah | O1 lima item, preview, Simpan sekali | Simpan jadwal belum posting. Ringkasan bruto229.800/masukan16.500/PPNbiaya3.300 terlihat; pajak_id+mode/pencatatan dan kontrak59 tersimpan; versi hasil resolusi hanya output/snapshot, no fabricated actor/tenant |
| P2 | Detail P1; controlled genuine System A, root queue-scoped | Satu kejadian jatuh tempo | Satu BY/satu jurnal seimbang sesuai O1; tanggal D, due=D+tempo. Origin root/version/ordinal/doc/journal/System saling menunjuk; utang per item tepat; kas/stok tetap |
| P3 | Detail jadwal/hasil dan akun/buku besar | Buka rincian pajak dan jurnal | Mode, versi, tarif, DPP, PPN, perlakuan, akun, referensi dan nilai snapshot sesuai O1; bukan label dari rate master terbaru |
| P4 | Ubah jadwal yang sudah punya satu hasil | Ganti R1 menjadi termasuk/nominal atau pajak_id sah lain; Simpan | Versi jadwal baru, actor manusia dan nilai sebelum/sesudah jelas; hasil pertama/receipt/jurnal/snapshot tetap. Publikasi versi pajak V2 pada master yang sama diuji terpisah di T2 tanpa edit template |
| P5 | Jadwal baru/future | Jeda → Ubah pajak saat dijeda → Lanjutkan → Hapus jadwal | Tiap status audit berjejak; Ubah tidak melanjutkan diam-diam; stop tidak membalik hasil; retry setiap event tidak ganda |
| P6 | Biaya hasil P2 | Duplikat → Batal; satu salinan baru bila memang disetujui; Ubah/Hapus hasil yang sah | Duplikat tidak mewarisi nomor/pembayaran/origin jadwal. Koreksi/hapus hasil memakai engine biasa dan menjaga original+reversal; ordinal sukses jadwal tidak dijalankan ulang. Perbarui oracle delta saja |
| L1 | Receipt/schedule/hasil58 lama yang belum dikoreksi, rawbaseline disimpan sebelum upgrade | Replay exact key+payload lama setelah upgrade | Receipt/snapshot/ID/output lama sama persis; tanpa rewrite journal/hasil/versi lama. Next ordinal tanpa PPN tetap berjalan sekali. Tidak memaksa backfill PPN field pada record lama |
| T1 | Pure date-policy oracle: D31Jan, E10Feb, tempo7; V1 berakhir31Jan/V2 mulai1Feb | Hitung preview/materialisasi sumber kejadian tertunda | Due7Feb; pajak_id yang sama pada D31Jan resolveV1, bukan V2 karena eksekusi10Feb. Ini oracle fungsi, bukan bukti runtime kalender apabila fixture temporal sah belum ada |
| T2 | Template pajak_id sama, V1 efektifD1 lalu V2 efektifD2 | Preview/kejadian D1 terlambat dan D2; baca ulang receiptD1 | D1 tetapV1 meskiE>D2; D2 memakaiV2 otomatis tanpa edit template. Nilai snapshot/jurnal cocok tarif efektifD; tidak menulis ulang hasil/receiptD1. Boundary sebelum/tepatD2 dan enddate eksplisit/implisit ikut diuji |
| C1 | Hasil D1 sukses V1; lalu master punya V2 efektifD2, E setelahD2 | Ubah nominal hasil D1 yang belum dibayar atau Hapus hasil D1 melalui engine Biaya biasa | Pembalik memakai snapshot/jurnal V1 persis, bukan tarif12% dariE. ReplacementD1 yang sah tetap resolveD1/V1; periodeD1 terkunci harus menolak, bukan memindahkan tanggalE. Origin Sistem asli dan actor koreksi manusia terpisah; ordinal sukses tidak diulang |
| T2N | Pajak_id sama, V2 terbaru efektifD2 tetapi KHUSUS/nilai_lain/unsupported, atau gap tanggal | Preview/kejadian D2 | HOLD PAJAK, bukan fallbackV1 meski V1 dahulu sah. Tidak skip ordinal atau tanpaPPN. Recovery hanya setelah remediasi sah untuk tanggalD atau edit eksplisit pajak_id yang valid; receipt gagal lama tetap sama |
| T3 | Template dibuat saat pajak aktif; lalu master dijeda lewat UI fixture sah | Controlled due, replay kegagalan; aktifkan kembali | Tidak membuat hasil/jurnal sebagian; alasan pajak terlihat. Attempt lama replay identik; attempt baru setelah backoff memvalidasi ulang pilihan yang sama. Tidak memodifikasi waktu DB/backdate receipt |
| N1 | UI/API biasa dengan data tamper | Tax mode tanpa_pajak+pajak_id, blank treatment/ref, UUID salah/asing, unknown fields/rate/account/version client | Preview dan Save menolak sebelum posting; input tetap; tidak membuang kolom untuk meloloskan request |
| N2 | Root-approved period control fixture, restore akhirnya | Period D terkunci walau E terbuka, dan D terbuka walau periode E berbeda | Guard berdasarkan D. Gagal hanya dedicated attempt receipt, tidak BY/journal/anchor orphan; tidak melompati ordinal. Setelah terbuka, recovery otomatis versi sama sekali |
| N3 | Form/worker O2/O3 | Half-sen, minneto, overmax, nol, taxaccount inactive/nonleaf | Preview dan canonical posting sama, atau sama-sama menolak. Tax0 tetap snapshot; net0 tidak lolos. Tidak melonggarkan jurnal2..50 atau hak akun |
| N4 | Template banyak akun dengan kontribusi VAT | Tepat50 grouped journal lines lalu51 | 50 sah jika seluruh valid;51 ditolak atomik di preview/save, bukan disembunyikan dengan penggabungan akun salah. Termasuk akun PPN dalam capacity |
| R1 | Dua request/dua koneksi resmi yang tidak diserialkan proxy | Klik ganda exact save; sama key payload berubah; dua tick berbeda key ordinal sama | Paling satu schedule event/result/jurnal per kejadian; changed-payload conflict; tidak orphan. Catat overlapping request/SQL proof terpisah, jangan sebut dua klik pada proxy serial sebagai race |
| R3 | Public preview sudah resolveV1; publisher/archiver resmi fixture dan canonical post bersamaan | Bounded race publikasiV2/arsip master dengan posting, fresh separate connections | Periksa hasil menurut urutan kunci canonical master: publish/arsip lebih dulu wajibV2 atau HOLD PAJAK; post lebih dulu boleh snapshotV1 yang valid pada serialisasi itu. Snapshot, DPP/PPN, akun dan GL konsisten satu versi; preview tidak menggantikan resolver/guard di bawah lock. Tidak menilai dari katalog final setelah dua transaksi saja |
| R2 | Jadwal baru70 dan satu legacy58, keys tercatat | Request-family collision kedua arah ordinary↔jadwal, replay sukses/failure | Tidak mencuri key ordinary/deterministic save/post; status-basis replay lama masih aman. Reuse family69 bukti untuk jalur tidak berubah, uji hanya payload-tax delta |
| I1 | Genuine B dengan master PPN sendiri, lalu UUID pajak/akun/recipient/schedule A | Preview/save/read/tick terbatas tenant | B legal kecil lulus; semua cross-tenant menolak/tidak terlihat, tidak satu pun fakta A berubah. Identity tidak punya writer; System B bukan manusia A |
| A1 | Fault injection root-reviewed di batas setelah draft/sebelum commit dan restart worker | Gagal terkontrol → exact readback → retry resmi | Semua canonical writes atomik; nomorBY/jurnal dan saldo tidak setengah jadi. Dedicated failure receipt boleh ada; internal audit surrogate sequence gap hanya diterima berdasar immediate rawpair+narrow contract69, tidak setval/reset/globalrelax |
| U1 | Genuine browser A,1366light dan390dark; B hanya scope-negatif | List → detail → Tambah/Ubah; ubah pilihan tax cepat; Batal/Back; Save/Hapus yang diizinkan | Kerangka+filter dulu, item PPN/treatment selalu jelas, 422 jujur, response usang diabaikan, ringkasan terbaru cocok save. Keyboard/labels/scroll table dan origin link dapat dipakai. Preview/Batal/Back tanpa perubahan seluruh fakta dan4sequence |
| M1 | Fresh owned native clone, exact source/pin, official operator | Migrasi/rollback/backuprestore/startup old58 vs new70 | Fakta/receipt/jurnal lama sama, metadata delta whitelist tepat, marker/gate/ACL/RLS tidak parsial. Rehearsal/restore milik root+PG; tidak mengulang heavy cases69 yang tak terdampak |

## Prasyarat temporal dan identitas fixture

Jangan membuat jadwal lampau dengan bypass atau memodifikasi clock/timestamp untuk menghijaukan T1/T2. Untuk bukti native keterlambatan lintas tanggal diperlukan fixture historis sah yang memang sudah jatuh tempo, atau kontrak fixture temporal yang ditinjau root+PG sebelum GO. Jika belum tersedia, pisahkan oracle fungsi T1 dari native **BELUM DIUJI**; jangan menyebut keduanya sama. Versi efektif bisa dipasang relatif D pada fixture lewat jalur resmi yang disetujui. Jadwal baru tetap sah future/today; penggunaan data lampau hanya lewat fixture historis sah/kontrak resmi yang dipilih root, bukan bypass QA. Itu tetap tidak membuktikan E berbeda tanggal tanpa data temporal nyata.

Mapping akun/UUID belum diisi: EXP_A/B/C, VAT_IN, AP_S1/S2, pajak_id stabil TAX_STANDARD, versi hasil V1/V2 dan penerima S1/S2/S3 akan dipetakan dari inventory fixture milik root. Alias bukan perintah membuat akun baru. Perusahaan B memiliki master/ID sendiri; nama/kode boleh sama untuk menguji isolasi. Jika master belum ada, setup melalui jalur resmi setelah GO dan catat sebelum/sesudah; tidak memakai data Beta/Kledo atau tarif produksi.

## Paket bukti dan gerbang

- Source/manifest exact + kontrak root/domain terkunci di atas; expected literal ORACLE70 tetap terpisah dari actual output backend.
- Intent/key/doc/version/ordinal dicatat sebelum POST. Hasil unknown: stop, readback aman, jangan ulang Save.
- Proof sebelum/sesudah terdiri dari raw receipt, item snapshot, origin, hash original journals, GL/subledger, nomor transactional dan sequence relevan. Preview/Batal murni tanpa write harus identik; known failed worker punya kontrak berbeda di A1.
- Worker background tetap0; controlled tick hanya setelah due-queue membuktikan root/version/ordinal target dan tenant lain aman. Pembersihan koneksi/proxy dan kontrol finally dicatat.
- Hanya setelah review akuntansi/pajak+PG+UI/UX dan QA baru terarah lulus, root memproses push/rilis melalui gerbang resmi. Tidak full CI tanpa instruksi; tidak ada klaim tayang dari matriks ini.
