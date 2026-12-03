# Laba Rugi — satu outline dan oracle, belum aplikasi

Tahap ini hanya rancangan dan validasi angka offline. Tidak ada rute, query aplikasi, model, migrasi, fixture PostgreSQL atau kandidat aplikasi Laba Rugi baru. Kandidat Neraca Saldo 923a139 dan seluruh hasil ujinya tetap dibekukan.

## Baseline dan batas bukti

Acuan tetap [REGISTRI-FITUR.md](REGISTRI-FITUR.md), keluarga laporan formal dan katalog profit-loss (baris67,139–144 pada basis B39). Bukti Kledo yang sudah ada adalah tautan katalog, bukan rincian hitung atau perlakuan penutupan. Tidak membuka Kledo atau data nyata.

Kontrak Neraca Saldo terdapat pada NERACA-SALDO-RANCANGAN.md dan catatan kandidat/profilnya. Buku Besar existing /buku-besar masih agregasi debit/kredit sepanjang histori; ia bukan laporan Laba Rugi per periode. Rancangan L/R harus merekonsiliasi baris jurnal pada rentang yang sama.

Sumber akun mempunyai lima kategori dan saldo_normal. ubah_rekening menahan perubahan kategori/saldo normal bila sudah ada jurnal/subakun (0003_jurnal.sql:171–189). Sumber jurnal canonical mempunyai tanggal, baris dan audit; belum ada penanda jenis jurnal penutup yang andal. Kata closing pada domain NS berarti saldo akhir, bukan classification closing-entry.

## Kontrak angka satu perusahaan dan rentang

S–E inklusif memakai tanggal efektif jurnal, bukan waktu posting/audit. Tampilan tanggal-bulan-tahun dan rupiah eksak; hitung integer minor (100 minor = Rp1), tanpa float atau absolut yang mengubah tanda.

| Komponen | Rumus dari mutasi periode |
|---|---|
| Pendapatan, kategori pendapatan | kredit − debit |
| Beban, kategori beban | debit − kredit |
| Laba/(rugi) | total pendapatan − total beban |
| Rekonsiliasi NS | −Σ(mutasi debit − mutasi kredit) dua kategori tersebut |

Saldo awal/akhir NS tidak menggantikan mutasi periode. Saldo normal tidak membalik tanda aktual. Potongan pendapatan dan pengurang beban dapat negatif. Akun nonaktif berhistori tetap masuk. Induk mempunyai aktivitas langsung; jangan menghitung subtotal anak dua kali.

Modal, pinjaman, pembelian aset/persediaan, transfer kas dan pelunasan piutang/utang bukan otomatis pendapatan/beban. Pendapatan akrual masuk ketika jurnalnya terposting walau kas belum diterima. Draf, proforma, master dan simulasi tidak masuk. Pembalik mengikuti tanggal canonical; pembalik Mei tidak menghapus beban April.

Dua kelompok awal: Pendapatan dan Beban, lalu hasil bersih. Tidak menetapkan subtotal HPP/laba kotor/operasi/nonoperasi/pajak dari nama atau prefix akun. Alias HPP pada fixture hanya contoh akun kategori beban, bukan pemetaan produksi yang di-hard-code.

## Gate: jurnal penutupan

Dua jurnal penutup tambahan dalam oracle adalah kontrol diagnostik, bukan kebijakan produk atau field model yang sudah tersedia.

Sebelumnya, laba April 55.001 minor. Bila semua jurnal penutup dimasukkan ke mutasi canonical April, pendapatan/beban dan laba neto April menjadi 0; ekuitas bertambah 55.001. Keduanya merekonsiliasi sumber masing-masing, tetapi neto sesudah closing bukan hasil April sebelum closing.

Jangan mengecualikan jurnal berdasarkan kata tutup, keterangan, akun lawan EQ, arah debit/kredit atau ID oracle. Jangan membuat reset/jurnal penutup implisit. Jangan menyebut hasil sebagai sebelum penutupan tanpa kontrak eksplisit.

Kontrak representasi telah disetujui secara terlingkup di keputusan berikut. Sebelum implementasi, klasifikasi eksplisit yang dapat diaudit harus tersedia. Membaca semua canonical tetap kontrol yang sah; tanpa verifikasi jenis, jangan mengklaim laba sebelum penutupan final.

Mengunci periode berbeda dari membukukan jurnal penutup. Flag periode tertutup mengendalikan posting; tanpa tambahan baris canonical, angka laporan tidak berubah karena flag itu saja.

Tahun fiskal/default rentang, subkategori, opsi akun nol dan cakupan drill-down juga belum diputuskan.


### Keputusan representasi setelah review independen — 2 Desember 2026

**ACCEPT_SCOPED dari accounting_cash_baseline.** Kontrak berikut adalah keputusan representasi dan laporan untuk implementasi berikutnya, bukan fitur schema 0032, generator penutup, otorisasi buka periode atau klasifikasi impor otomatis. backend_cost_trace42 memeriksa sumber secara terpisah. Root tetap satu pemilik.

**Bukti sumber exact #42:** `4791eca65f1982c119dd9084499aeb260ab9f437`, runtime rebuild/schema 0032. Seluruh 32 migrasi cocok byte dengan pin; digest urutan path + NUL + isi adalah `4bd30f2792c08c0c31886823478bea330a052f0ced9b051744976af66c3eabbf` (674.985 byte).

| Sumber pada pin #42 | Kesimpulan yang dibuktikan |
|---|---|
| migrations/0003_jurnal.sql:3–9,16–48,73–84 | Flag periode terbuka, identitas jurnal/draf/request/tanggal/audit dan larangan ubah buku tersedia. Tidak ada jenis penutup, periode penutupan atau closing-reversal universal. |
| Migrasi 0004–0032;0032:1–3 | Tidak menambahkan klasifikasi closing pada jurnal/baris/audit;0032 hanya indeks baca. |
| app/jurnal.py:26–49; app/web.py:475–486,511 | Kontrak posting/reader belum menerima jenis closing; Buku Besar menjumlah seluruh baris. |
| 0014_koreksi_dokumen_biaya.sql:3–17;0019_koreksi_penerimaan_jasa.sql:2–14 | Lineage asal/pengganti/pembalik ada untuk koreksi modul tersebut, bukan jurnal penutup. |
| 0021_hapus_faktur_jasa.sql:2–10,37–48;0027_pembayaran_pembelian.sql:3–18 | Mirror jurnal dan jenis bayar/balik tersedia; keduanya bukan klasifikasi closing. |
| 0003_jurnal.sql:224;0029_konversi_produk.sql:9–15 | Akun Saldo Laba dan provenance biaya stok tidak mengidentifikasi penutup. |
| REGISTRI-FITUR.md pada pin #42:66,138–142,196–202 | Peta migrasi pembukaan/histori dan katalog laporan sudah ada. Provenance/ID sumber impor belum terverifikasi/diimplementasikan; tidak ada pemetaan typed-closing Kledo yang dapat dipakai. |

Ini audit kode, bukan inspeksi isi Beta. Ketidaktersediaan marker tidak membuktikan bahwa jurnal penutup manual tidak pernah dicatat. Tidak mencampurkan source legacy di luar runtime rebuild. Tidak membuka Kledo atau Beta dan tidak membuat peta kedua.

**Satu kontrak minimal:**

1. Setiap jurnal atau set jurnal yang diverifikasi mendapat klasifikasi eksplisit: **BUSINESS**, **STRUCTURAL_CLOSE**, **STRUCTURAL_CLOSE_REVERSAL**, atau **UNRESOLVED**. Nama ini adalah istilah kontrak, bukan kolom/enum yang sudah dibuat. BUSINESS mencakup transaksi, penyesuaian serta pembalik/pengganti transaksi usaha. Ia tidak berarti hanya laba operasi; seluruh pendapatan/beban yang sah tetap masuk.
2. Penanda dan bukti bersifat append-only dan dapat diaudit. Null, legacy, manual native dan impor **tidak otomatis BUSINESS**. Metadata sumber modul dapat mendukung verifikasi, bukan membenarkan backfill menyeluruh. Koreksi klasifikasi memerlukan bukti/revisi tertaut, bukan menulis ulang jurnal atau mengganti label bebas agar angka terlihat cocok. Snapshot laporan kelak harus memakai jurnal dan versi klasifikasi yang konsisten.
3. Penutup struktural mengikat perusahaan, scope/rentang dan basis penutupan yang dinyatakan, snapshot vektor akun/nilai, set jurnal kanonis, akun ekuitas yang dipilih, tanggal efektif, actor dan request/audit. Jurnal usaha atau penyesuaian tidak boleh dicampurkan lalu disembunyikan dengan marker struktural; pisahkan dari set penutup. Validasi akun/nilai/basis serta otoritas berada pada writer/prosedur terkontrol, bukan pilihan label reader.
4. Pembalik penutup menaut penutup sumber dalam perusahaan yang sama dan membalik seluruh set secara eksak, tepat sekali. Reclose membuat event/jurnal baru setelah penutup sebelumnya dibalik, bertaut ke penutup **dan pembalik** tersebut, dengan basis terbaru. Tidak mengaktifkan kembali versi lama. Rantai wajib bebas siklus dan duplikasi. Pembalik transaksi usaha tetap BUSINESS; bukan semua mirror dianggap struktural.
5. Ledger dan Neraca Saldo selalu mencakup seluruh jurnal kanonis. L/R sebelum penutupan memakai kontribusi BUSINESS. Wajib ada bridge per akun dan rentang tanggal aktual, termasuk penutup serta pembaliknya: **Canonical = Business + Structural + Unresolved**. Semua event bertipe struktural yang efektif dalam rentang dihitung, bukan hanya leaf yang aktif. Tidak menghapus penutup atau mengubah ledger agar kedua tampilan terlihat sama.
6. Penutup dan pembalik struktural tidak mengubah hasil BUSINESS. Tanggal efektif tetap tanggal kanonis sah; scope yang ditutup berbeda dari tanggal pembalik. Pembalik penutup April yang efektif Mei menjadi Structural Mei. Koreksi usaha yang sah efektif Mei masuk BUSINESS Mei dan tidak menulis ulang April. Jika koreksi secara sah efektif April melalui prosedur yang berwenang, hasil April boleh berubah. Stabil terhadap closing tidak berarti membekukan koreksi usaha; kontrak ini tidak membuka periode atau mengubah aturan tanggal writer.
7. Jika terdapat aktivitas P/L UNRESOLVED yang relevan, hasil tidak boleh diberi label laba prapenutupan final/terverifikasi, **meskipun neto unresolved nol**. Reader kelak boleh memperlihatkan subtotal terverifikasi, angka kanonis dan selisih unresolved dengan peringatan yang jelas; tidak memilih satu laba final melalui narasi/tanggal/akun/pola. Klasifikasi histori menunggu bukti sumber sah, referensi eksternal berlingkup perusahaan dan rekonsiliasi yang diaudit. Tidak ada impor/cutover atau penandaan otomatis dalam keputusan ini.

**Tambahan kecil, bukan pengulangan 13 kasus:** [closing_contract_oracle.json](qa/laba_rugi/closing_contract_oracle.json) menyimpan 3 kelompok/9 snapshot baru, dengan anotasi future-contract yang eksplisit. Oracle lama tetap berhash `0bdc258586b1f0c6cc9465d51dacf63b3a953558cf60cae3ea88693248232180` dan tidak dijalankan ulang.

Semua angka berikut integer minor. Usaha April: pendapatan 10.000/beban 4.000/laba 6.000; satu penutup Dr REV 10.000/Cr EXP 4.000/Cr EQ 6.000.

| Kasus baru | Business laba | Structural laba | Canonical laba | Status representasi |
|---|---:|---:|---:|---|
| Sebelum → tutup → balik → tutup ulang, efektif April | 6.000 pada 4 tahap | 0/−6.000/0/−6.000 | 6.000/0/6.000/0 | Tetap 6.000 sebelum penutupan |
| April setelah pembalik penutup efektif Mei | 6.000 | −6.000 | 0 | April tidak direstate oleh tanggalMei |
| Mei: mirror penutup + pembalik biaya 4.000/pengganti 5.000 | −1.000 | 6.000 | 5.000 | Mirror usaha tetap BUSINESS |
| April–Mei pada kasus tersebut | 5.000 | 0 | 5.000 | Bridge sesuai rentang |
| Impor/manual untyped menyerupai penutup | subtotal terverifikasi 6.000 | 0 | 0 | Unresolved −6.000; laba final **null/belum terverifikasi** |
| Semua jurnal pada kasus sebelumnya untyped | 0 | 0 | 0 | Unresolved neto 0 tetapi ada aktivitas P/L; final tetap **null** |

Bila jurnal ambigu kelak terbukti penutup, laba sebelum penutupan 6.000; bila terbukti penyesuaian usaha, hasil 0. Dua interpretasi atas baris sama menunjukkan mengapa pola debit/kredit tidak cukup. Tidak ada interpretasi yang dipilih otomatis.

Batas oracle: aritmetika, bridge akun/tanggal dan anotasi lineage sintetis saja. Belum menguji model, writer, izin, RLS, constraint, UI, PostgreSQL, periode terkunci atau workflow closing runtime. Receipt/review tambahan dicatat di [closing_contract_evidence.json](qa/laba_rugi/closing_contract_evidence.json).

**Urutan penerapan sesudah #43 dan Neraca Saldo:** rekonsiliasi baseline/skema aktual dahulu; rancang perubahan metadata dan verifikasi histori dalam irisan tersendiri; baru reader L/R yang memakai klasifikasi terverifikasi beserta bridge. Jangan memakai reader #42 pada skema masa depan atau mengubah kandidat `923a139` untuk keputusan ini. Tahun fiskal/default laporan, pemetaan akun ekuitas, otoritas/tanggal closing, prosedur reopen/reclose, dan sumber klasifikasi impor masih harus diputuskan sebelum generator/migrasi histori dikerjakan. Tidak ada pertanyaan produk tambahan yang diperlukan untuk menutup kontrak representasi ini. Tidak ada implementasi, push, CI, deployment atau operasi data pada tahap ini.

## Satu oracle kanonis

Data hanya berada di qa/laba_rugi/oracle.json: 20 jurnal dasar A, 2 jurnal B sentinel isolasi, 2 kontrol di luar tanggal, dan 2 jurnal penutup diagnostik. Semua sintetis; alias bukan UUID/akun perusahaan nyata. Status master adalah keadaan akhir setelah posting ilustratif.

| Periode A | Pendapatan | Beban | Laba | Ledger D=K |
|---|---:|---:|---:|---:|
| April2026 | 139.001 | 84.000 | 55.001 | 893.401 |
| Mei2026 | 19.002 | 12.000 | 7.002 | 39.002 |
| April–Mei | 158.003 | 96.000 | 62.003 | 932.403 |

Semua nilai tabel dalam minor. KP April −12.000; KB −4.000; NET0 mempunyai D/K 700/700 tetapi net0. OPER nonaktif tetap mempunyai beban 25.000.

Kontrol: 1–14Apr laba53.000; 1–29Apr58.000; 1Mei saja3.000 karena pembalik; 30Apr–1Mei1 minor; 10Apr saja rugi12.000. Tambahan31Maret500 minor adalah opening, bukan laba April; 1Juni700 minor setelah cutoff. B memakai kode sama, laba800.000 terpisah dari A.

Counterexample:
- Akhir akun P/L Mei mencerminkan62.003, tetapi laba Mei **7.002**. Memakai saldo akhir NS adalah salah.
- Dengan dua jurnal penutup, April canonical net0; April–Mei net7.002. Gross ledger1.132.402 dan1.171.404 per sisi.
- Draf ilustratif A9.999.999 tidak masuk koleksi canonical. Ini rancangan fixture, bukan bukti perilaku aplikasi.

validate_oracle.py hanya validator offline, tanpa import aplikasi/SQL/DB/browser. Root memeriksa13 skenario; QA menghitung ulang secara mandiri dan menerima13 skenario serta3 vektor akun. Akuntansi memberi angka pembanding terpisah. Anotasi owner draf ditambah sesudah review; diff membuktikan semua angka/jurnal/expected tetap tanpa pengulangan hitung.

## Outline UI dan penerimaan berikut

Setelah gate kebijakan selesai, satu layar baca-saja per perusahaan/rentang: judul/perusahaan, filter tanggal, Tampilkan; kerangka dahulu, hasil/kosong/gagal/retry jelas. Pendapatan, beban dan laba/(rugi) bertanda benar; rincian dapat direkonsiliasi. Ubah/Hapus berada pada transaksi sumber.

Reuse kontrak tanggal/money, principal/RLS, snapshot RR/read-only dan stale-response guard dari NS sesudah prefix promosi aktual diketahui. Lease/profil NS tidak dianggap telah menguji L/R. Tidak membuat pool/cache/worker atau integrasi untuk outline ini.

| Cakupan | Status |
|---|---|
| Rumus/tanda,13 oracle, mutasi NS dan ledger | PASS offline, review independen |
| Penutup dan kontra contoh | PASS diagnostik; kontrak representasi disetujui terlingkup, belum implementasi |
| Katalog profit-loss existing | Bukti tautan lama saja |
| Aplikasi/UI desktop/HP/DB/RLS/izin runtime | BELUM DIUJI / belum dibuat |
| Closing/fiskal/subkategori/nol/drill-down | Kontrak closing di bawah; model/writer, kebijakan generator dan opsi laporan belum dibuat |
| CI/push/deploy/integrasi | Tidak dilakukan |

Tidak ada kandidat aplikasi paralel. Root satu pemilik; accounting_cash_baseline memberi oracle/review, qa_neraca_saldo42 memeriksa angka independen.

## Irisan kanonis atas instruksi pengguna — 3 Desember 2026

Rancangan dan gate prapenutupan di atas tetap menjadi acuan. Instruksi langsung pengguna untuk fitur berikutnya ditindaklanjuti sebagai reader kontrol kanonis pada baseline43 f854/schema0033, cabang fitur/laba-rugi-kanonis-des3; bukan reader BUSINESS/prapenutupan final. Accounting_laba_rugi33 dan postgres_laba_rugi33 memberi ACCEPT/ACK scoped sebelum implementasi: kontrak7 memperbolehkan angka kanonis dengan status jelas. Seluruh aktivitas tetap belum diklasifikasi dan verified_profit selaluNone, termasuk net0; tidak ada tebakan/backfill atau metadata penutup baru. NSf2 tetap dibekukan dan tidak menjadi dependensi.

UI berlabel Pendapatan dari jurnal/Beban dari jurnal/Selisih jurnal, dengan status Belum diverifikasi terhadap penutupan yang terlihat sebelum angka. Default rentang tampilan adalah tanggal1bulan berjalan→hariini Asia/Jakarta, bukan aturan tahunfiskal. Dua kelompok akun berdasarkan kategori existing; semua pembalik/tanggal/inaktif/net0 tetap dihitung. Akun induk hanya aktivitas langsung. Koreksi tetap melalui transaksi sumber; laporan tidak memiliki aksi Ubah/Hapus palsu.

Reuse shell/principalRRREADONLY/terminalguard rilis43 dan helper tanggal/rupiah. Helperstream mendapat retry_query opsional; pemanggil lama tetapdefault. Filter dan kerangka tampil sebelum read berat, placeholder bukan0. Dua gapUX ditutup: retry default membekukan rentang efektif melintasi pergantian bulan, dan kerangka netral sesudah gagal; target sentuhpenjelasan44px. Tidak ada migrasi/writer/grant/pool/cache/integrasi baru. Uji readeraktual terhadaporacleexisting adalah deltaimplementasi, bukan mengulang validator desain lama atau111tesNS. PostgreSQL/browser/benchmark/performa dan gerbang rilis belum dianggap lulus hanya karena source/unit.
