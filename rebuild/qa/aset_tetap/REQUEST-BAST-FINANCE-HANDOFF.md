# Checkpoint request lintas jalur dan validasi bukti aset

7 Desember 2026, Asia/Jakarta. Lanjutan `a398c6d165d10ec998a1b17ac75674d7da6f8aca`, tetap basis kode #70 `7635d1d2f5673ec767269c6361afdff87936382d`. Exact commit terbaru tersedia pada manifest paket. Branch `fitur/aset-nonstok-kandidat`; tidak rebase, push, deploy, mengubah shared ledger/registry, konfigurasi Beta atau data nyata. Paket gabungan tetap milik Tim Transaksi.

**Pencegahan penggunaan request ganda pada empat writer kandidat sudah ditutup dan diuji.** Validasi bukti/tanggal tersedia sebagai kode dan entry pratinjau baca-saja. Ini belum mengintegrasikan typed BAST ke writer pengakuan, belum menetapkan kebijakan Finance, dan belum membuktikan kompatibilitas seluruh ledger/Beta terbaru. Dokumen ini memperbarui blocker nonce pada PENAWARAN-STATUS-DAN-GAP.md; batas lain dan matriks refund/koreksi di sana tetap berlaku.

## Keunikan request yang diimplementasikan

`candidate/aset_request.sql`: satu tabel append-only `request_aset_kandidat`, PRIMARY KEY `(perusahaan_id,permintaan_id)`. Klaim mengikat **pelaku, jalur, payload JSONB exact dan hasil ID**. Writer register, penawaran, perolehan/pesanan langsung dan nonstok/DP/alokasi/pembayaran/pembalik memanggil helper sebelum receipt/document lock masing-masing. Pembuatan klaim dan hasil berada pada transaksi yang sama. Gagal validasi/commit berarti keduanya rollback.

- Key sama + pelaku/jalur/payload/hasil sama mengembalikan receipt yang sama. Key yang dipakai jalur lain atau payload/actor lain ditolak, termasuk arah penawaran→pembayaran dan pembayaran→penawaran yang sebelumnya belum simetris.
- Dua perusahaan boleh memakai UUID request sama secara independen; forced RLS tetap memisahkannya. Runtime tidak memiliki direct DML tabel klaim atau EXECUTE helper internal; helper hanya dipakai writer berwenang.
- Klaim baru wajib READ COMMITTED. Receipt exact yang sudah ada tetap dapat dibaca tanpa posting ulang. Reuse key yang sudah dipakai jurnal kanonis juga ditolak. Ini **bukan** registry lintas semua modul produksi; kontrak nonce modul lain tetap perlu pemilik integrasi.
- Konversi quote memiliki root request untuk tindakan quote dan child deterministik `md5('aset-order/' || root || '/' || quote_id)::uuid` untuk perolehan. Child dipakai sebagai identitas request, bukan credential. Root/child berbeda dan masing-masing unik dalam tenant; hasil perolehan tetap satu. Retry root tidak membuat child/pesanan tambahan.
- Seluruh lock root+child diambil dalam urutan UUID deterministik **sebelum** lock penawaran/perolehan. Status/revisi tetap dibaca ulang sesudahnya. Reviewer menemukan cycle convert-versus-close memakai child key; perbaikannya dibuktikan dengan transaksi sungguhan yang menahan child, menunggu converter, lalu menutup quote. Close selesai tanpa deadlock/timeout, converter ditahan konflik, root claim/perolehan tidak tersimpan.
- Receipt kandidat lama tetap dilindungi melalui pemeriksaan audit lama. Konversi a398c6d dahulu memakai root key pada dua receipt terkait. Replay masing-masing receipt asli yang cocok diizinkan baca-saja, tanpa menulis ulang audit/backfill atau menganggap sejarahnya telah menjadi satu receipt. Key lama tersebut tidak dapat memulai tindakan baru. Tes mengganti sementara dua fungsi lama dalam fixture, membuat data lama, memulihkan fungsi baru, lalu membuktikan replay dan audit utuh.

Tabel klaim memakai forced RLS, owner NOLOGIN/NOSUPERUSER/NOBYPASSRLS dan trigger immutable. Gate register/nonstok/quote memeriksa gate request terpisah beserta pin katalog. Pin baru:

| Katalog kandidat | SHA256 |
|---|---|
| request | `e2beaeeb229aee598273e565637af2b99ad02d28c9e326b593edd4fc6e4faa25` |
| register | `60f826137080b45350eb19c422cb33a6c3a6a01ff0048e3112fd1ffbe27ac34e` |
| nonstok | `54ed2a215cb08776a62fd0b4b395901ba7fe672bacc38c195044246d87eb8bd5` |
| penawaran | `1d381815cf8c9d347e44211e4ecba545786de8f72e90fe1eb95cc5c183812fb5` |

Ini pin fixture terpilih, bukan pin produksi. Jangan mengganti pin agar perbedaan target terlewati tanpa review.

## Validasi bukti dan tanggal: yang tersedia dan yang belum

`aset_bukti.py` memisahkan tipe Evidence dari Dates. Evidence membawa tenant/perolehan/aset/supplier, nomor dan digest dokumen, tanggal serah terima, tanggal bukti diterima, status pemeriksaan, pelaku dan referensi review skenario. Dates membawa fakta tiba/kesiapan, tanggal invoice, input pengakuan eksplisit, pilihan buku dan input mulai manual. Tidak ada fallback antar tanggal.

Entry kandidat `/pembelian-aset/{id}/validasi-bukti` dapat dibuka melalui **Tinjau bukti dan tanggal — tanpa posting**. Default semua input tanggal kosong, status bukti Belum Ada dan penguasaan Belum Jelas. Pelaku pratinjau berasal dari session, bukan actor ID yang dapat diganti di form. Form menerima CSRF/company canonical dan source pembelian tenant yang sah. Tidak menerima field request pembayaran. GET/POST sama-sama memakai read snapshot.

| Kondisi | Hasil validasi |
|---|---|
| Tiba sudah dicatat, BAST belum ada/menunggu/ditolak atau penguasaan belum jelas | Ditahan; tidak ada pengakuan atau tanggal mulai yang disimpan |
| BAST bernomor tetapi digest/tanggal/pelaku/review tidak lengkap | Ditahan; nomor atau tanggal tiba saja tidak membuktikan kontrol |
| Bukti berasal dari tenant/aset/supplier/pembelian lain | Ditolak |
| Bukti diterima sebelum tanggal serah terima / tanggal fakta future | Ditolak untuk diperiksa, tidak dikoreksi diam-diam |
| BAST diterima sintetis dan penguasaan terverifikasi skenario, input pengakuan kosong | Tetap ditahan; tidak menyalin tanggal BAST/tiba/invoice |
| Invoice sebelum tiba, usulan pengakuan sebelum sumber yang sesuai, periode tidak terbuka | Ditahan untuk kontrak Finance; tidak menggeser tanggal |
| Dengan Penyusutan, mulai kosong | Belum Dimulai; tanpa entri |
| Mulai manual masa depan | Usulan masa depan; tanpa entri dan belum disimpan sebagai jadwal |
| Tanpa Penyusutan | Tanpa entri; input mulai ditolak bila diberikan |
| Mulai sebelum tiba/bukti lengkap, atau kesiapan berbeda/belum jelas | Ditahan; membutuhkan penjelasan dan kebijakan Finance, tanpa auto-start |

Setiap hasil memiliki `recognition_saved=None`, `start_saved=None`, `depreciation_entries=0`, `posting_allowed=False`. Pratinjau tidak membuat baris nol, audit posting, klaim request, dokumen BAST tersimpan, jadwal buku/fiskal atau jurnal. Membuka form lagi mengosongkan isian. Tidak ada menu Jeda/Lanjut.

**Batas penting:** penerimaan BAST yang dapat dipakai writer belum menjadi tabel acceptance/FK yang disimpan dan diverifikasi. `akui.bukti` pada writer sintetis masih referensi teks tahap pertama. Validator ini bukan gerbang otorisasi Finance yang telah dihubungkan ke SQL pengakuan. Sebelum produksi, owner harus menetapkan kontrak acceptance immutable, attachment/digest asal, legal control, actor/role, versi bukti dan FK/snapshot di writer, lalu menguji perubahan sumber dan koreksi. Kolom `tanggal_mulai` register tetap CHECK NULL; setter tanggal manual serta mesin penyusutan belum dibangun. Tidak mencabut guard keselamatan tersebut.

## Keputusan Finance yang masih harus dikunci — contoh konkret

Seluruh nominal berikut **contoh domain sintetis**, bukan keputusan kebijakan HMU atau tarif pajak. Tidak ada posting produksi yang dilakukan.

| Keputusan | Contoh untuk direview | Perilaku kandidat sekarang |
|---|---|---|
| Bukti diterima/dikuasai dan waktu pengakuan | Tiba fisik10Feb; BAST bertanggal12Feb baru diterima15Feb; siap instalasi20Feb; input pengakuan16Feb | Tidak menyimpulkan tanggal legal pengakuan dari rangkaian itu. Finance menentukan bukti dan tanggal yang sah; input tetap eksplisit |
| DP sebelum tiba | DP20 pada15Jan, tanpa invoice/penerimaan | Pada oracle pokok: uang muka20 / kas20; tidak membuat aset/AP atau penyusutan. Rekening dan bukti aktual tetap perlu owner |
| Cicilan dan alokasi DP | Invoice pokok100, DP20 dialokasikan sekali; bayar30 lalu50 pada tanggal berbeda | AP100→80→50→0, advance20→0, kas20+30+50=100. Pelunasan tidak mengubah tanggal mulai. Ini pokok terpisah, bukan asumsi gross tanpa pajak |
| Kapitalisasi biaya | Pokok mesin100, angkut5, instalasi10 | Finance menentukan bagian C yang masuk aset/CIP dan E yang menjadi beban, dengan C+E=15 pada contoh. Akun, bukti, tanggal, readiness dan dasar pengukuran belum dipilih; posting komponen ini ditahan |
| Pajak pada tagihan | Dokumen contoh berisi pokok100 dan komponen pajak7, gross107; angka7 bukan tarif | Jangan menyimpan107 sebagai pokok aset otomatis atau menganggap pajak0/bebas PPN. Finance menentukan hak/perlakuan pajak dan akun; kontrak settlement gross/DP harus disepakati. Kas100 dari contoh pokok tidak membuktikan kasus107 |
| Bunga/biaya pendanaan | Pokok100, tambahan biaya pendanaan6 dari pihak yang mungkin berbeda | Tidak menambah6 ke pokok aset atau AP pemasok diam-diam. Finance menentukan pihak utang, pokok/biaya, tanggal pengakuan, akun dan periode. Scope sekarang menolak bunga/biaya nonnol/unknown |
| Periode tutup dan koreksi | DP Januari salah, Januari sudah tutup | Tidak menggeser DP atau pembalik ke Februari otomatis. Jalur koreksi periode tutup dan otorisasinya perlu keputusan Finance |
| Mulai penyusutan buku | Dengan Penyusutan, kosong atau user mengusulkan1Mar setelah review | Kosong berarti belum mulai;1Mar tetap usulan sampai setter/policy berwenang tersedia. Tidak berasal dari tiba/BAST/lunas, tidak menyalin jadwal fiskal |

Finance perlu memutuskan basis kapitalisasi vs CIP, bukti kontrol yang sah, pajak/biaya/interest/payee, aturan koreksi/periode dan kebijakan mulai buku. Fitur penghentian permanen sah dan auditnya tetap di backlog; tidak ada jeda sementara. Actual refund, return, credit note, multi-invoice/multi-asset dan opening/NBV tetap menurut matriks checkpoint sebelumnya, belum didukung oleh nonce baru ini.

## Bukti pengujian dan batasnya

- **19 tes nonce terarah**:12 PG +7 HTTP. Seluruh pasangan arah empat writer, beda payload/pelaku, key sama dua tenant, concurrent identical cash request, concurrent quote-versus-cash, respons hilang setelah commit finansial/konversi, root/child retry, preclaimed child rollback, legacy receipt replay tanpa audit rewrite, runtime privilege, catalog drift dan gate-off rollback. Test cycle convert-versus-close menggunakan child key adalah transaksi PG nyata, bukan simulasi Python.
- **10 tes bukti/tanggal**:7 kontrak +3 HTTP. Tanpa/belum/future, BAST tidak lengkap/ditolak/unknown, tanggal dan sumber berbeda, kesiapan/periode, no default pengakuan, CSRF/company/tenant, snapshot seluruh tabel kandidat/GL/claim sebelum/sesudah sama.
- **70 regresi terarah writer terkait PASS dalam11.186s** setelah klaim baru. Perubahan urutan lock quote kemudian diuji ulang pada23 tes quote plus18 nonce dan10 bukti: **51 PASS dalam9.179s**. Satu tes gate-off rollback tambahan PASS dicatat terpisah. Tidak menghitung pengulangan sebagai tes baru, tidak full CI. Suite desain16 dan pure-review30 tidak diulang.
- Percobaan PG awal memiliki satu kesalahan nama kolom fixture actor (`peran` vs `role_name`), bukan kegagalan guard bisnis; diperbaiki dan final actor conflict PASS. Review menemukan cycle lock sebelum final; sudah diperbaiki dan test12 PASS. Log final dan bukti percobaan relevan disertakan, bukan diganti klaim semua percobaan langsung lulus.
- Browser aktual dari entry pembelian→pratinjau bukti: input awal kosong; submit unknown menahan pengakuan; isi BAST sintetis dan mulai masa depan tetap tanpa simpan/entri; kembali ke form menunjukkan kosong lagi. Console error/warn0. Seed quote diberi label `SEEDED_QUOTE_SQL_NOT_UI`; bukan diklaim membuat quote lewat UI pada sesi ini.
- Shutdown browser: `HISTORICAL_JOURNALS_UNCHANGED True` dan `NONPOSTING_LEDGER_UNCHANGED True`. Cluster disposable berhenti dan dibersihkan; SIGINT dapat mencetak KeyboardInterrupt sesudah finally. Tidak ada data Kledo/Beta/riil di fixture.

Fixture memakai PostgreSQL18.7 Unix socket dengan TCP disabled dan source kanonis terpilih (0001–0004 + helper0007/0021), bukan seluruh schema0059, numbering0037, worker atau produksi. Tidak mengklaim kode kandidat kompatibel dengan Beta terbaru sebelum pemadanan owner.

## Reproduksi, integrasi dan rollback

```
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -m unittest test_request_pg test_request_http test_bukti_contract -v
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -m unittest test_register_pg_http test_nonstok_pg test_nonstok_http test_penawaran_pg test_penawaran_http -v
PYTHONPATH=rebuild <python> -u rebuild/qa/aset_tetap/nonstok_browser.py --penawaran --seed-quote
```

Python3.11 + requirements rebuild + httpx, Postgres.app18.7; path binary disesuaikan hanya pada salinan fixture sendiri. SQL fixture fresh berurutan: canonical0001–0003 → candidate request → candidate register → canonical kontak/helper terpilih → candidate nonstok → candidate penawaran. Tidak menjalankan SQL CREATE candidate berulang pada database yang telah berisi tabel.

Handoff menyediakan patch source maju dan inverse terhadap a398c6d serta base70, source terpilih, manifest SHA256 dan log. Patch source **bukan** migration produksi atau rollback database. Penambahan klaim pada database dengan data lama memerlukan cutover owner dengan writer ditahan, install/ACL/registry formal dan pemeriksaan audit; tes legacy tidak menggantikan gerbang itu.

Rollback operasional kandidat: tutup gate read/write register/nonstok/quote, pertahankan seluruh request/receipt/audit/GL; jangan DROP/TRUNCATE atau menghapus klaim, melakukan pembalik/refund otomatis, atau mengembalikan writer lama sambil masih membuka write. Test gate-off memastikan semua entry tertutup dan snapshot klaim/GL tetap utuh; receipt kembali terbaca saat gate dipulihkan. Owner menentukan pencabutan grant writer/lease pada cutover resmi.

Sebelum rilis seri: exact baseline Beta baru terverifikasi → kontrak nonce seluruh modul dan typed acceptance/Finance disahkan → formal migration/registry/penomoran/wiring main termasuk router bukti → startup/worker dan tes terarah pada exact SHA → slot owner → smoke Beta baca-saja setelah login. Tidak membuka rilis paralel atau menerapkan perubahan shared saat paket Tim Transaksi berjalan.

Review akhir baca-saja mengonfirmasi cycle yang ditemukan telah tertutup pada urutan terbaru; bukan approval deploy. Fixture legacy menyertakan exact dua body fungsi lama beserta hash sumber a398c6d, sehingga tes receipt tidak memerlukan Git history lokal dari kandidat yang belum dipush.
