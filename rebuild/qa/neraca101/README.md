# Neraca privat dari ledger posted — Tim Tiga

Basis exact #101 `7c6724f9d69ab37637db5e92a1d8c8fa7583ba48`, tree `e3ee46cf61342a6b439d5f8cbb2e36259be54113`. Commit/tree dari GET konektor resmi diverifikasi hash,169 tree objects dan860 blob scope reader/tests/migrations/tools/contracts tersedia; sparse code-only, bukan klaim full clone/fsck. Worktree/cabang sendiri `laporan/neraca101-tim3`; PPN dibekukan pada `a5a0a8a` dan tidak dibawa ke kandidat ini.

## Batas produk

`app.neraca.read` hanya menerima cutoff tanggal dan expected company server, membaca tabel jurnal/line/rekening kanonis. Tidak ada route/host/sidebar/main/Laporan writer baru, skema, registry, posting, close/reopen, reclassification atau label penutup dari browser. Prototipe HTML terpisah tidak memiliki form/script/action. Tidak ada push/deploy/full CI atau data Beta.

Caller harus membuka satu transaksi eksplisit REPEATABLE READ READ ONLY melalui principal perusahaan. `INTRANS` diperiksa sebelum query; default RR/read-only pada autocommit tidak cukup. Konteks harus tunggal, company cocok, session role bukan superuser/BYPASSRLS dan ketiga tabel tetap FORCE RLS. Pemanggil integrasi tetap wajib memakai guard schema/role existing; reader ini bukan pengganti readiness0074/System41.

Cutoff `jurnal.tanggal<=E`, bukan waktu posting/scan. Default tanggal buku dari aware instant di Asia/Jakarta; naive datetime ditolak. Ledger dan chart fingerprint dihitung server pada snapshot yang sama; timestamp fingerprint dinormalisasi UTC agar tidak berubah karena zona tampilan koneksi. Tidak memakai cache lintas request/tenant.

## Angka dan penutup

Aset = debit−kredit akun kategori aset; liabilitas/ekuitas = kredit−debit kategori eksplisit. Contra aset tetap negatif dalam kategori aset; akun nonaktif yang punya histori tetap dihitung. Saldo langsung akun induk/anak dihitung sekali tanpa menjumlahkan subtotal induk berulang. Kode/nama/memo bukan pengganti kategori atau bukti penutup.

Total ekuitas tampilan = saldo akun ekuitas kanonis + saldo kumulatif kredit−debit seluruh akun pendapatan/beban sampai cutoff. Tidak ada parameter laba periode yang dapat ditambahkan lagi. Sebelum penutup:2000+60=2060. Setelah penutup bersyarat:2060+0=2060, bukan2120. Reader memeriksa total ledger/rincian, tiap jurnal seimbang dan A=L+E. Unknown category/akun hilang/duplikasi/fractional minor ditolak, tidak ditebak atau dibuang.

`classification_state=UNRESOLVED`, revision null, structural_events kosong, verified_operating_profit null. Ini tetap demikian ketika net akun nominal nol tetapi ada aktivitas. Produk0074 belum punya identitas penutup universal. Pada QA saja, set business receipts dan satu receipt penutup disimpan sebagai bukti sintetis eksplisit; historical operating result60 dari set itu tidak diangkat menjadi klaim laba final produk.

Kontrak Tim Satu v1 dipertahankan untuk company, tanggal efektif, timezone, integer minor, fingerprint, state/revision/events. Neraca adalah as-of seluruh ledger; tidak memalsukan `range.from`, tahun fiskal atau event snapshot/reopen yang belum ada. Chart grouping menggunakan metadata akun eksplisit yang terbaca dalam snapshot, bukan klaim snapshot COA historis terpisah. Kategori akun yang telah bertransaksi dijaga writer kanonis; reader tidak mengubahnya.

## Bukti

-17 unit/composer/guard: shared seed, cutoff, Jakarta boundary16:59UTC→31Des/17:00UTC→1Jan, kontra aset/arsip, akun induk, unknown, mismatch tenant, kumulatif tahun sebelumnya, nominal net0 tetapUNRESOLVED, close/reopen/mirror bersyarat, autocommit ditolak.
-23 cek core PostgreSQL18.7 memakai DDL/writer1–3 exact #101, termasuk setup. Actual RLS dua tenant, oracle2090=30+2060, zero double counting, RR tetap pada ledger lama ketika koneksi lain commit penutup, snapshot baru berubah, fingerprint B stabil, draft diabaikan, effective-date cutoff, retry tidak ganda, operating60 dari explicit QA receipt set, cash QA−70, ordinary reversal tidak dikeluarkan, read-only ditegakkan DB, wrong company/owner/transaction ditolak.
-6 cek native delta setelah penajaman guard (1 setup+5 delta): autocommit RR/RO ditolak, idle ditolak, transaksi eksplisit diterima, fase reader tidak menciptakan jurnal pemindahan, conditional close receipt terikat tenant/cutoff. Core QUERY/CONTEXT/compose/render tidak berubah dari checkpoint core23; bukti itu dipakai ulang, tidak menjumlahkan setup berulang menjadi tes baru.
-Harness awal berhenti pada census audit_posting yang memang tidak dapat dibaca role aplikasi. Guard tetap; harness dipersempit ke census ledger tanpa grant tambahan. Receipt gagal/cleanup disimpan. Seluruh fixture sesudahnya juga berhenti dan dihapus; tidak ada cred/key/DB yang disimpan dalam paket bukti.

Ini bukan full schema0074/System41, worker/penutupan pengguna, UI native, benchmark p95/p99 atau final laporan keuangan. Core fixture tidak memakai serializer/provisioner System41 atau socket yang ditolak; hanya TLS verify-full localhost/127.0.0.1 pada runtime baru sendiri. Kontrak/seed Tim Satu tidak diubah. Shared seed asli byte-identik, unit Rp ribu dikonversi100000minor per unit.

## Menjalankan QA di lingkungan yang disetujui

Unit: `PYTHONPATH=rebuild python -m unittest discover -s rebuild/tests -p test_neraca.py -v` (dependency psycopg sesuai lock/requirements existing).

`native_core_fixture.py` adalah harness khusus cloud ini, membutuhkan binary PG18.7 resmi yang sudah tersedia read-only pada path yang dicatat. Jangan jalankan pada hosted atau mengganti target ke database existing. Ia memeriksa baseline ancestor, membuat cluster baru dengan cert localhost, memakai installer kanonis fresh-empty, menguji sebagai role tenant terbatas, lalu stop+hapus runtime miliknya di finally. Argumen `--snapshot-delta` hanya menjalankan delta guard/receipt setelah setup. Integrator harus menyesuaikan resolver path resmi untuk lingkungan QA yang diotorisasi; tidak mengganti guard atau memalsukan host.

## Berikutnya dan rollback

Integrasi perlu gate metadata0074/System41 existing, otorisasi reader, fixture native full-schema yang sah dan review kontrak penutup Tim Satu. Tidak menghubungkan `/laporan`/sidebar/main yang ditolak. Arus Kas menunggu kontrak berikutnya; QA−70 bukan implementasi Arus Kas.

Rollback kandidat privat: tidak cherry-pick atau revert hanya berkas baru; tidak ada migrasi/data/flag hosted yang perlu dikembalikan. Pemeriksaan/performa lintas modul setelah integrasi hanya untuk delta yang benar-benar terpengaruh, bukan full CI.
