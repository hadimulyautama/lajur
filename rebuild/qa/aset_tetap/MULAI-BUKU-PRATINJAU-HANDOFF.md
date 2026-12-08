# Mulai buku manual dan pratinjau — kandidat Aset Tetap

7 Desember 2026. Penerus a447848706a117b0114202e7f4adc3168ef80841, masih berbasis exact #71 eeb26afecb29498e1ed0118948e0d288a8a1d7ec/schema0060. Worktree khusus fitur/aset71-susut; branch sebelumnya tetap utuh. Ini handoff kandidat metadata dan pratinjau, belum push/deploy atau persetujuan Finance. Bagian status start manual pada handoff sebelumnya digantikan dokumen ini.

## Hasil yang tersedia

Tindakan **Tetapkan mulai buku** hanya membuat rencana dan audit setelah pengguna berwenang memilih pengakuan aset aktif dengan typed bukti/revisi, aset Dengan Penyusutan, serta kesiapan faktual diketahui. Basis diambil dari event pengakuan, bukan biaya bebas dari formulir. Tanggal mulai, metode, umur, residu, prorata, scope kebijakan dan alasan wajib eksplisit. Tidak ada default tanggal atau penyalinan dari tiba/siap/tagihan/pelunasan.

Scope yang dapat dibuktikan sekarang adalah `fixture_buku_eksplisit`, metode garis lurus, prorata bulan penuh dengan mulai tepat tanggal1. Tanggal lain **ditolak**, tidak dibulatkan. Ini konvensi fixture yang dipilih pengguna, bukan metode/umur/residu/prorata HMU. Jadwal fiskal dan pajak HMU tetap terpisah serta belum dipetakan.

Rencana/audit berada pada dua tabel kandidat tersendiri, satu rencana immutable per aset. CHECK NULL pada kolom tanggal_mulai register lama tetap dipertahankan; **tanggal efektif rencana dibaca dari sumber rencana baru**. Tampilan register, detail pembelian dan bukti memakai sumber tanggal/status tersebut. Kedatangan, pengakuan, kesiapan dan tanggal mulai tetap berbeda. Tidak ada tabel entry penyusutan, worker, cron atau writer GL baru.

Sebelum tindakan manual, tidak ada rencana mulai atau entry. Tanpa Penyusutan, pengakuan belum ada/dibalik, belum siap, input belum lengkap, kebijakan tak didukung atau periode tidak sah ditahan. Mulai masa depan menyimpan konfigurasi dengan label Terjadwal—belum dimulai; hanya estimasi di memori yang dapat ditampilkan. Bahkan saat tanggal sudah tercapai, paket ini **tidak memposting penyusutan**.

Pratinjau berlabel **belum dibukukan**, tidak menyimpan baris estimasi sebagai entry. Periode tertutup/belum tersedia ditandai; tidak ada backdate/geser tanggal otomatis. Rumus fixture menggunakan minor integer, bukan float: C(k)=half_up((basis−residu)×k/N), estimasi periode=C(k)−C(k−1). Total akhir tepat basis−residu dan nilai buku akhir tepat residu. Nol minor dapat muncul pada estimasi untuk basis sangat kecil; tetap bukan entry tersimpan.

## Penghentian permanen sebagai kontrak fixture

Aksi berwenang `hentikan` menyimpan tanggal efektif, kejadian, referensi review/otorisasi, alasan dan aktor dalam audit immutable. Saat ini hanya `pelepasan_terverifikasi_fixture`, batas tanggal1 setelah mulai dan tidak di masa depan. Ini **kontrak kejadian sintetis**, bukan pembuktian legal pelepasan produksi atau jurnal pelepasan. Penyimpanan bukti pelepasan produksi dan otorisasi Finance nyata belum diimplementasikan.

Estimasi sebelum tanggal efektif tetap tampil; estimasi setelah batas dihentikan tanpa mempercepat sisa nilai menjadi beban. Tidak ada Jeda/Lanjut atau rencana kedua setelah stop. Pergantian mode tidak menghapus rencana atau membolehkan mulai baru. Koreksi kesalahan start/stop harus melalui jalur audit khusus yang belum tersedia; UI tidak menawarkan edit/hapus diam-diam.

Idle/jeda bukan alasan yang diterima. “Habis disusutkan” juga ditahan: proyeksi yang mencapai residu bukan bukti posting aktual. Dukungan alasan habis basis memerlukan rekonsiliasi entry aktual dari mesin resmi, bukan menambah sakelar pada kandidat ini. Stop sebelum tanggal mulai, di tengah bulan, alasan lain dan efek pajak belum didukung; tidak diberi asumsi kebijakan HMU.

## Penguncian, akses dan perubahan sumber

Writer memakai lock otoritas bersama → claim request kandidat → acquisition lock yang sama dengan pengakuan/pembalikan → asset row share lock. Membership/admin/manusia diperiksa melalui konteks kanonis. Start/stop hanya lolos bila **tepat satu** periode mencakup tanggal dan periode itu terbuka. Perubahan otoritas/periode kanonis memakai guard existing; tidak diubah.

Claim sekarang meliputi6 rute kandidat termasuk penyusutan. Receipt replay exact dapat dibaca tanpa membuat rencana/audit baru; payload/aktor/rute berbeda ditolak. Request, event dan isian yang sama dipertahankan saat respons hilang. Runtime tidak mendapat akses helper nonce privat atau DML tabel rencana/audit. RLS tenant dipaksa; audit/header tidak dapat di-update/delete/truncate.

Preview membaca snapshot konsisten dan memeriksa ulang event pengakuan aktif, pilihan mode dan kesiapan. Pengakuan dibalik atau mode berubah menghasilkan **Ditahan**, tanpa menulis ulang konfigurasi/audit. SQL FK mengikat sumber berjenis pengakuan yang sah pada fixture; referensi UUID dibanding bertipe, sehingga format kapital/kurung/hex tidak membuat rencana immutable yang tak terbaca.

Gate rencana memeriksa katalog, owner nonsuperuser/nonlogin, ACL/RLS, request, register dan dependency nonstok operasional/bukti. Financial gate tetap terpisah dan tertutup pada schema0060 lengkap. Tidak sekadar mengganti pin finansial untuk membuat demo lolos.

## Bukti final

- **41 tes baru**:12 kontrak murni,18 PostgreSQL dan11 HTTP. Mencakup blank/Tanpa/belum siap/belum pengakuan/future, basis sumber, pembulatan dan residu, pergantian tahun, rentang tanggal, periode tertutup/hilang/overlap, input tak didukung, otorisasi/revocation/subjek otomasi, dua tenant, runtime DML/immutability, konkurensi start/stop, retry lost-response, konflik payload dan matrix6×6 rute, UUID alternatif, source reversal/mode change, dependency drift, XSS dan konsistensi tanggal pada tampilan sumber.
- **63 regresi terkait PASS12.773s**: register17 + request19 + penerimaan27. Setelah penyamaan tampilan sumber,10 HTTP nonstok dan10 HTTP penerimaan diuji lagi bersama41tes baru; pengulangan penerimaan bukan10 kasus baru. Tidak mengulang suite desain/pure lama atau CI penuh.
- Browser Chrome aktual: masuk dari detail register sintetis→rencana awal kosong tanpa estimasi→form seluruh pilihan/tanggal/umur/residu kosong→pilih pengakuan100juta, mulai1Mar, garis lurus/bulan penuh/3bulan/residu1rupiah secara eksplisit→preview3periode dengan nilai akhir1rupiah→stop permanen fixture1Mei beralasan→previewMaret/April tetap, auditstart+stop2, tanpa tombolLanjut. Pengakuan/BAST/siap di-seed SQL dan diberi label; tidak diklaim dibuat viaUI pada sesi ini.
- Oracle browser: snapshot register termasuk tanggal_mulaiNULL **sama seluruhnya**, fingerprint GL/historis tidak berubah. Rencana dan audit2 tersedia, tanpa entry atau postingGL. Server QA dihentikan SIGINT setelah oracle PASS; KeyboardInterrupt sesudah finally bukan kegagalan bisnis.
- Fullschema0060 lokal: seluruh source0001–0060 dipasang di cluster disposable fresh (57modul setelah fondasi), SQL rencana/gate operasional lolos, financial gate tetapfalse. HTTP rencana200 dengan Mulai ditahan karena belum ada pengakuan; POST sumber rekaan409. Plan/audit0, GL dan tanggal register tetap sama. **Tidak** menyisipkan pengakuan palsu ke ledger lengkap demi membuka demo.
- Review statis independen menutup temuan serialisasi date→ISO, perbandinganUUID, exactly-one-period dan dependency gate. Tidak menemukan blocker material baru pada kandidat metadata/pratinjau; bukan approval Finance/rilis.

Percobaan awal: satu typo SQL `0THEN` diperbaiki sebelum smoke; tes matrix sempat memanggil helper privat dan diperbaiki menjadi pemanggilan6 writer publik tanpa grant tambahan; HTTP awal gagal karena datetime.date tak serializable, lalu dinormalisasiISO. Harness prareview dihentikan sebelum aksiUI dan tidak dihitung lulus. Log final yang menjadi bukti disertakan terpisah.

## Reproduksi terarah

Python3.11 + requirements rebuild/httpx, PostgreSQL18.7 Postgres.app. Sesuaikan binary PG hanya pada salinan fixture sendiri. Semua harness memakai cluster `/private/tmp/ar-pg-*`, Unix socket privat, TCP disabled dan data sintetis.

```
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -m unittest test_susut_contract test_susut_pg test_susut_http -v
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -m unittest test_register_pg_http test_request_pg test_request_http test_penerimaan_pg test_penerimaan_http -v
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -m unittest test_nonstok_http test_penerimaan_http -v
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -u rebuild/qa/aset_tetap/susut_browser.py
PYTHONPATH=rebuild:rebuild/qa/aset_tetap <python> -u rebuild/qa/aset_tetap/susut_full71_probe.py
```

Browser oracle meminta input seperti skenario di atas dan SIGINT setelah audit2. Loopback session/proxy adalah QA, bukan verifikasi login/TLS/worker produksi. Fixture terarah memakai helper ledger kanonis terpilih; probe lengkap terpisah dan mempertahankan financialhold. SQL fresh berurutan request→register→nonstok→penerimaan→penawaran→susut; jangan CREATE ulang pada database yang sudah berisi data. Kandidat ini bukan migrasi hosted atau operator produksi.

## Handoff integrasi dan gate tersisa

File baru: app/aset_susut.py,_gate.py,_web.py; candidate/aset_susut.sql; susut_fixture.py,susut_browser.py,susut_full71_probe.py; test_susut_contract.py,_pg.py,_http.py; dokumen ini. Perubahan lain hanya UI aset dan candidate request/gate milik tim. Tidak mengubah main.py,web.py,db.py,ledger/registry/numbered migrations bersama, branch timlain, data nyata, Kledo atau Beta. Tidak mengambil nomor migrasi/slot Kas & Bank.

Owner perlu menyepakati sumber pengakuan produksi, storage/hash dokumen dan keputusan biaya/pajak pada handoff a447848; formal migration/ACL/registry/wiring dan cutover nonce seluruh modul tetap gate. Untuk penyusutan: Finance menetapkan metode/umur/residu/prorata dan aturan tanggal/koreksi/stop sah; fiskal review terpisah. Mesin posting perperiode, idempotensi jurnal, rekonsiliasi historis/openingNBV dan pembalikan/penyesuaian **belum** dibuat dalam irisan ini.

Belum diverifikasi: Beta setelahlogin, TLS/worker/lease hosted, perpindahan baseline sesudah#71, skenario pajak/biaya/bunga nyata, metode/prorata lain, bukti pelepasan aktual, koreksi setelahentry dan posting penyusutan. Tidak menyatakan seluruh Aset Tetap sudah siapdeploy. Yang siap adalah kontrak dan implementasi **rencana manual/pratinjau sintetis** untuk integrasi owner.

Paket source terpilih, patch cumulative dari exact#71 dan delta a447848, inverse source, manifestSHA256 serta log diberikan lewatLibrary. Patchapply→sourcebytematch→inverse harus exact pada archive disposable. Tidak memuat inlineHTMLmockup/env/secrets/PGdata/Githistory. Inverse patch hanya rollbacksource, bukan penghapusan data. Bila integrasi ditunda,tutup gate rencana, pertahankan request/header/audit/GL dan jangan kembali ke writerlama sambilwrite terbuka. Rilis seri oleh owner saja setelah tes terarah exactSHA dan slot disepakati.
