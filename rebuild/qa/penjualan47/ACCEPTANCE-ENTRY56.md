# QA penerimaan pintu masuk Penjualan56 — belum dieksekusi

Pemilik QA: `qa_penjualan_utuh`, independen dari implementasi/deploy. Status awal: **kontrak sedang dibangun; bukan GO**. Tidak menginstal56, tidak memberi GRANT sementara/permanen, tidak memakai identity/owner sebagai jalan eksekusi positif. SQL/API56 belum terlihat saat checklist ini disiapkan; nama field final mengikuti source yang benar-benar diserahkan, bukan diasumsikan dari checklist.

Bukti15/9/4 sebelumnya tetap parsial pada source dan fixture yang tercantum pada receipt masing-masing. Tidak diulang oleh checklist ini. Uji negatif tanpa hak yang sudah dimiliki root juga tidak diklaim ulang.

| Area | Kasus penerimaan baru | Oracle dan bukti wajib | Status |
|---|---|---|---|
| Hak masuk | RoleA/B memanggil API lama yang tetap private; facade56 juga tanpa ACL yang disetujui | 42501; tidak ada event/nomor/jurnal/stok/dana baru. Catat `session_user`, `current_user`, membership dan source exact. Bukan execute sebagai owner. | BELUM DIUJI facade56 |
| Principal | Jalur HTTP sesiA/perusahaanA menuju koneksi principalA; UUID dokumen sama juga ada di B | Identitas pengguna/perusahaan diambil dari konteks DB resmi, bukan field yang dibawa browser. Tidak bocor metadata/angka B; catatan audit tetap actorA. | BELUM DIREVIEW |
| Override | Sisipkan tenant/company/actor/role di envelope atau argumen yang tidak sah; targetkan sumberB | Tolak struktur/identitas sebelum write, tanpa `SET ROLE`, perubahan session authorization atau koneksi owner/Sistem. Tidak membenarkan override hanya karena UUID valid. | BELUM DIREVIEW |
| Dispatch | Operasi tidak dikenal, case/tipe operasi salah, nama fungsi/SQL sebagai operasi | Closed whitelist; penolakan sebelum writer/penomoran. Tidak membentuk nama SQL dari input bebas, tidak ada fallback yang mengganti semantik. | BELUM DIREVIEW |
| Bentuk input | Field tambahan/hilang, null, string bukan object, boolean sebagai integer, versi kontrak/revisi tidak sah | Validasi strict dan pesan field yang sesuai; tidak mengabaikan field tidak dikenal. Untuk kesalahan API tidak ada mutasi. | BELUM DIREVIEW |
| Metadata | Panggilan kontrak metadata/capability/hash yang memang didefinisikan | Hanya versi/hash/kontrak yang perlu; tidak memuat saldo, transaksi, pelanggan, actor lain, kredensial, atau isi data. Capability tidak otomatis mengubah hak. | BELUM DIREVIEW |
| Pratinjau | DP/faktur/alokasi yang sah melalui operasi preview; panggil dalam transaksi READ ONLY | Tidak membuat root/nomor, adopsi dokumen legacy, dana, stok, jurnal, audit finansial atau reservasi. Fingerprint merepresentasikan snapshot exact dan konteks perusahaan. | BELUM DIUJI |
| Save | Form biasa → preview → Save dengan fingerprint terakhir | Satu koneksi/transaksi write baru; pemeriksaan di bawah lock; 303/sukses setelah COMMIT context exit. Hasil output memakai envelope exact yang didokumentasikan. | BELUM DIUJI |
| Retry | Key sama/payload sama dua kali serta concurrent; key sama diubah nominal/operasi/target/actor | Satu event/jurnal; replay mengembalikan hasil yang sama. Payload/operasi/target berbeda ditolak. Tidak mengganti key otomatis saat hasil belum pasti. | BELUM DIUJI facade56 |
| Stale | Preview lalu ubah saldo/sumber/revisi/komposisi pajak, baru Save | Ditolak atau wajib hitung ulang; input pengguna tetap. Tidak menggunakan snapshot preview sebagai pengganti verifikasi write di bawah lock. | BELUM DIUJI facade56 |
| Nominal/fiskal | Pecahan0,01 dan15,20;0,001 ditolak; neto/PPN dan sisa per item, tanggal kas/penyerahan/cutoff | Semantik API langsung tetap: integer sen tanpa blind rounding, komponen/carry/floor terjaga, tidak mencatat PPN/HPP/stock dua kali. Tambahkan kasus baru saja pada exact delta56. | BELUM DIUJI facade56 |
| Rollback | Fault setelah event/nomor atau baris jurnal pertama; error/fail COMMIT; putus respons | Tidak ada perubahan setengah jadi pada digest bisnis; retry key sama aman sesudah hasil diperiksa. Output tidak mengklaim sukses sebelum commit atau mengubah status validasi menjadi ketidakpastian yang menyesatkan. | BELUM DIUJI facade56 |
| Output | Return kosong, tipe salah, extra/missing field, fingerprint atau versi envelope tidak cocok | Adapter menolak output yang tidak sesuai; jangan menerima dict sembarang atau mengalihkan ke writer legacy. Penolakan bentuk output setelah write tidak boleh menghilangkan kunci untuk pengecekan hasil. | BELUM DIREVIEW |
| Penutupan QA | Exact source/fungsi/ACL runtime, konfigurasi resmi, rollback, per-device browser | Bukti source review dipisahkan dari native/HTTP/browser/hosted; semua fixture milik sendiri dibersihkan. Tidak ada klaim positif sampai jalur dan otorisasi yang sah benar-benar tersedia. | TERTAHAN |

Langkah pengguna yang nanti diuji setelah gerbang sah: buka daftar Penjualan → detail Pesanan/Tagihan yang tepat → DP/Tagihan/Alokasi → isi → baca dampak → Simpan satu kali → lihat detail, jurnal dan saldo terkait; ulang dari HP/desktop. Batal dan pindah halaman tidak menulis. Ini daftar penerimaan, bukan bukti pelaksanaan.

## Review source56/API aktual — belum install/execute

Source awal yang diserahkan backend: SQL56 `2c9fcf03e6772fd5eacbc789a7a12889af7931f3e245d84ad0b3435f10edc179`, API Python `539ebcdfa9e14ad95a04d020b2fb4b79b81e2d7fd4adefa83067e1ba9a96a9eb`. Review ini baca-saja; hash final perlu dikunci lagi jika ada delta. Tidak ada instalasi, fixture positif, GRANT, pergantian identitas atau fallback owner.

**Sesuai sumber yang diperiksa:**

- Dua fungsi baru tetap private: business `permintaan_penjualan56(text,jsonb)` dan metadata zero-argument `kontrak_penjualan56()`. Rencana izin masih komentar UNAPPLIED. Metadata bila kelak disetujui hanya identity+A/B; business hanya principal manusia perusahaan. Tidak ada izin diterapkan oleh review.
- Whitelist26 operasi SQL dan Python cocok secara inspeksi:18 preview/write dan8 reader. Pemetaan argumen wrapper ke signature internal terlihat konsisten; nama SQL bukan input bebas dan tidak ada dynamic EXECUTE pada dispatcher.
- Outer payload strict, required/allowed keys, UUID, integer (bukan boolean), jenis aksi, pilihan jumlah halaman, batas40 sumber serta fingerprint ditolak sebelum writer jika salah. `raw` diperiksa object lalu validator domain internal tetap dipakai.
- Konteks manusia/perusahaan diambil dari `_konteks_pemesanan44()` berdasarkan konteks DB, bukan actor/tenant dari payload. Wrapper tidak commit, tidak membuka koneksi/role baru dan tidak mencoba API lain jika ditolak.
- Envelope exact `{kind,data}`; Python memeriksa jenis dan bentuk preview/event/rows. Metadata hanya10 hash47..56 dengan fieldset exact dan nonzero; tidak ada saldo, transaksi atau data pengguna.

**Gerbang integrasi yang masih terbuka:**

1. Saat inspeksi ini `tagihan47.py`, `tagihan47_read.py`, dan `tagihan47_aksi_read.py` masih mempunyai directSQL API lama; root sedang mengerjakan wiring. API baru menerima plain normalized dict untuk `raw` dan tipe integer strict. Wrapper `Jsonb(raw)` dari dispatch lama tidak boleh diteruskan sebagai nilai raw API baru.
2. Pratinjau HTTP memakai `web._principal(read_snapshot=True)` → `REPEATABLE READ, READ ONLY`, sementara jalur preview snapshot43 serta PPN13 masih mempunyai `FOR SHARE`. PostgreSQL tidak mengizinkan row lock tersebut dalam READ ONLY. Reviewer PostgreSQL sudah melaporkan runtime incompatibility; trace sumber QA juga menjangkaunya melalui pratinjau faktur baru. Mock kontrak tidak membuktikan alur ini berfungsi.
3. Keputusan guard pratinjau masih ditunggu. Penerimaan minimal: pratinjau tidak membuat/adopsi root/dana/nomor/reservasi/jurnal/stok; fresh Save tetap mengambil lock dan menghitung ulang. Uji wajib memakai pelanggan/produk baru serta PPN agar tidak lolos hanya karena snapshot lama dipakai ulang dan jalur `FOR SHARE` terlewati.
4. Positif HTTP/native facade, output saat error/COMMIT gagal, katalog/startup final dan ACL yang disetujui tetap belum terbukti. REVOKE private tidak boleh dilewati dengan temporary GRANT/owner/proxy.

Tidak ada temuan baru pemetaan26 operasi yang terkonfirmasi gagal dari inspeksi ini. Preview boundary dan wiring di atas adalah pekerjaan integrasi nyata, bukan alasan untuk menyebut API sudah siap dipakai atau paket sudah GO.

## Delta final source — preview rollback-only dan adapter

API Python final yang dikabarkan backend `78993fa4a9eb35497a0639c1289aa72287dbe6c94643c43c147357bd623a3881`; SQL56 tetap `2c9fcf03e6772fd5eacbc789a7a12889af7931f3e245d84ad0b3435f10edc179`. API menolak sembilan operasi event sebelum `execute` bila koneksi mempunyai penanda pratinjau. Root memilih konteks preview **REPEATABLE READ READ WRITE, selalu rollback**, untuk mengizinkan row lock `FOR SHARE` yang dipakai core lama; Save tetap koneksi/transaksi baru dan core fiskal43/13 tidak disalin.

Pembungkus `penjualan47_preview.py` yang diperiksa (`def60c8443a58d5c91496f2e2093267d22d4ba7ab5343f4901b0012d97e8bed7`) mempunyai `execute`, penanda preview, dan delegasi savepoint `transaction()`. Ia tidak memakai context manager koneksi yang melakukan commit. `finally` selalu rollback, dan close tetap dijalankan bila rollback sendiri gagal.

Temuan sementara wrapper belum expose `transaction()` sudah tertutup pada source final. Callers `_actions`, `_eligibility`, Edit dan konfirmasi Hapus memakai savepoint untuk menampung penolakan satu aksi tanpa merusak transaksi pembacaan berikutnya. Konteks itu sekarang rollback-only. Tiga adapter (`tagihan47.py`, `tagihan47_read.py`, `tagihan47_aksi_read.py`) sudah melalui `api.request`; plain normalized dict dan integer cocok, urutan key/fingerprint seluruh aksi cocok dengan fieldmap26 operasi. SQL SELECT pembacaan row scoped yang tersisa bukan jalan writer alternatif.

**QA independen unit PASS5** melalui `python3 -B rebuild/qa/penjualan47/test_preview56_boundary_qa.py`:

1. Preview sukses tetap rollback+close, tanpa committing connection context.
2. Error preview tetap error dan membersihkan transaksi/koneksi.
3. Rollback gagal tetap menutup koneksi.
4. Penolakan eligibility di savepoint dapat diikuti pemeriksaan aksi berikutnya, lalu outer rollback.
5. Dua permintaan preview memakai dua koneksi principal terpisah.

Test memuat source pembungkus nyata dengan stub `web` kecil dan stdlib; tidak mengimpor DB/HTTP dan tidak menyentuh PostgreSQL. Kesalahan path awal pada runner QA sendiri diperbaiki; lima tes kemudian PASS. Ini bukan bukti native row-lock, snapshot isolation, output facade PostgreSQL, HTTP/COMMIT, ACL, atau browser. Tidak mengulang17 mock backend ataupun15/9/4 checkpoint native lama.

Gerbang yang tetap terbuka: otorisasi facade/metadata yang sah; source/katalog/registry/pins final; native preview fresh-master+PPN pada guard terpilih; replay/rollback/fiskal melalui facade resmi; HTTP dan browser HP/desktop. Tidak ada fixture, GRANT, identity switch, instalasi56, push atau deploy dari review ini.

## Pembaruan bukti fixture resmi dan browser — 6 Desember 2026

Bagian awal di atas dipertahankan sebagai histori sebelum izin dan instalasi; statusnya bukan status terakhir. Pengguna kemudian menyetujui **dua izin56 pada fixture sintetis dahulu**. Root memasang business facade A/B dan metadata hash yang sempit; API internal tetap private. QA tidak menambah GRANT, mengganti identitas, mengedit source bisnis, atau menyentuh Beta. Status paket keseluruhan: **BELUM GO rilis**; bukti di bawah memenuhi bagian yang disebutkan saja.

Root menyediakan fixture PostgreSQL18.7/TLS verify-full dengan principal autentik, source/pins exact, sesi login asli, dan observer baca-saja. Empat browser memakai app-fixture manifest `156d992df05b61e7349f283a8cb442c9bbf509d87228cc95d7eb412fdbbb2a0a`. Setelah overlay dua renderer tanpa perubahan SQL/ACL, pemeriksaan baca-saja memakai manifest `d114137e2b31739fcc60b5e90955b11351264857ac491375e57e9c148cb437f5`.

| Area | Bukti terakhir dan lingkungan | Status / batas |
|---|---|---|
| Pintu masuk resmi | Root melaporkan core19/20 facade16 kasus FIFO/rata-rata; preflight fixture mencakup sync3role, async gate, bridge, health200 dan signed-out401. Browser QA sendiri login asli → pilih perusahaan → koneksi principal asli melalui facade56. | PASS pada cakupan fixture; bukti native milik root dibedakan dari eksekusi QA. Bukan proof Railway. |
| Alur penuh empat kombinasi | A/FIFO1366 dan390; B/rata-rata1366 dan390. Pemesanan→DP33.300→pengiriman5kg→faktur111.000 ber-PPN dengan DP inline→penerimaan77.700→Ubah rekening→Ubah referensi faktur lunas→Retur0,5kg→Refund11.100→Ubah rekening→Hapus refund keliru. | PASS alur yang benar-benar diluncurkan. Final kredit pelanggan11.100, tidak dinetokan diam-diam. Bukan seluruh parity Kledo/status/fitur. |
| Stok, HPP, PPN, piutang dan kas | Oracle independen: stok awal10kg/Rp130.000; FIFO keluarRp55.000, rata-rataRp65.000; retur0,5kg mengembalikanRp5.500/Rp6.500. Akhir5,5kg/nilaiRp80.500 atauRp71.500. Ledger dibandingkan baseline asli; AR/kredit dibandingkan facade; hash seluruh jurnal lama tetap. | PASS setiap tahap cakupan empat kasus; tidak memakai perhitungan baseline dari saldo akhir dikurangi hasil yang diharapkan. |
| Batal/Duplikat | Kasus baru masing-masing10 Batal,11 Save303 dan11 pemeriksaan oracle; Duplikat hanya membuka root baru/revisi0/tanpa alokasi DP, lalu Batal. Observer lengkap sebelum/sesudah identik pada Batal. | PASS. Tidak menguji semua aksi master atau jenis dokumen di luar alur ini. |
| Error aktual dan pemulihan kasus | A1366 menemukan loader pengiriman sesudah Save303 dan loader faktur sesudah Save303. Root memperbaiki konteks preview row-lock dan pembacaan periode private. Receipt dan IDs dipertahankan; QA melanjutkan GET dokumen yang sudah committed setelah login ulang. | Kedua cacat terkonfirmasi tertutup pada alur ulang yang tepat, tanpa Save dokumen lama lagi. Receipt kegagalan tetap disimpan. |
| HTTP/browser transport | A1366 selesai dalam tiga receipt tersambung; tiga kasus baru masing-masing76/76 HTTP. Proxy origin sintetis tertutup; tidak ada request eksternal/pageerror/proxy error pada receipt final; koneksi dan browser ditutup. | PASS transport fixture. ASGI proxy melakukan buffering, bukan pengukuran paint/waktu Railway atau uji jaringan produksi. |
| P2 rendering |16 GET detail faktur/retur/penerimaan/refund ×4case;40/40 HTTP;8 POST autentikasi saja,0 POST finansial. Empat digest bisnis sebelum/sesudah identik. DD-MM-YYYY/WIB, actor fallback di-escape, histori block, flex gap positif dan tanpa overflow. | PASS pada state akhir. Tautan aktif Ubah/Hapus tidak eligible pada16 halaman itu sehingga tinggi44px keduanya **belum diukur**. Screenshot/link aksi lain tidak membuktikannya. |
| Native delta terkini | Root sesudah freeze browser melaporkan DELTA22 PASS10 genuineA/B: tinyVAT, dua race, Hapus faktur unpaid/replay, tenant; semua koneksi ditutup dan empat SKU browser tidak berubah. | Bukti pemilik native; bukan eksekusi ulang QA. Baseline tambahan UI harus fresh sesudah delta ini karena ledger tenant bertambah dari SKU lain. |
| Hapus faktur unpaid lewat UI | Runner QA tambahan source-only `browser56_unpaid_delete_flow.py`; model wajib proof FIFO1kg/Rp15.000 yang telah dibaca root, fresh observer dan proof pasangan jurnal pembalik; melalui Tambah Faktur Barang yang terlihat. | **BELUM DIJALANKAN**, menunggu review dan handoff root. Native positif tidak disamakan dengan UI. |
| Pemulihan dan gerbang | Physical backup/restore, rehearsal topology operator, guard final exact, commit/required check, rollout dan hosted smoke masih perlu ditutup oleh root sesuai receipt terakhir. | PENDING; tidak disimpulkan dari browser. CI penuh tidak diotorisasi/dijalankan oleh QA. Tidak ada push/deploy dari pekerjaan QA ini. |

Receipt independen tersimpan di direktori runtime `lajur-penjualan-utuh-runtime/qa47/`:

- A1366: `actual56-a1366-58fade6b7898` → `actual56-resume-a1366-6d3893bab305` → `actual56-resume-invoice-a1366-8619412d8ccd` (final PASS). Kegagalan lama dan readback bukan diganti atau dihapus.
- A390: `actual56-a390-608de6c95af2`.
- B1366: `actual56-b1366-871d709973de`.
- B390: `actual56-b390-61ab11711e85`.
- P2 baca-saja final: `actual56-p2-readonly-6f14465b0092/report.json` dan16 screenshot. Percobaan harness `c25eb9879114`/diagnostik `63454054c1f1` disimpan sebagai histori; assertion runner yang terlalu spesifik diperbaiki, bukan dinyatakan bug bisnis.

Tiap receipt finansial menyimpan key sebelum klik, status303, IDs, observer/oracle, screenshot dan rekonsiliasi transport. Tidak ada retry otomatis pada hasil write yang belum jelas. Scope light-theme Chromium1366/390, fixture sintetis terisolasi, workers nonaktif; belum Safari/WebKit, tema gelap, beban besar, seluruh keyboard/a11y, seluruh gap Kledo, atau hosted setelah login. Fixture tetap milik root untuk pemulihan dan dibekukan setelah QA; QA tidak membersihkan/reset DB milik root.

### Tambahan positif UI Hapus faktur unpaid — selesai setelah tabel di atas

Handoff root berikutnya mengotorisasi satu kasus tambahan A390 saja. Runner final `browser56_unpaid_delete_flow.py` SHA`60a5fdd4bc69ce8079e9f15c75bb81220e453d7967272650d4959023adc24170`; receipt `qa47/actual56-a390-unpaid-delete-ceb2085f9f0f` **PASS**18/18HTTP. Ini menutup status BELUM DIJALANKAN pada baris Hapus unpaid di atas, tanpa menghapus histori.

Baseline genuine fresh sesudah delta22; proof FIFO independen root satu kg/Rp15.000. Faktur baru1kg/Rp20.000 tanpaPPN/DP tersimpan303, Cancel Hapus no-write, Tinjau200 no-write, Hapus303. Stock/value dan seluruh ledger pulih ke baseline fresh; AR/kredit0. Jurnal asal immutable dan satu pembalik terkait tetap tersedia. Audit/peristiwa baru sengaja tidak dihapus sehingga digest keseluruhan bukan disamakan dengan sebelum create. Hanya faktur tambahan itu yang dihapus; tidak ada retry atau mutasi dokumen lama. Tinggi tombol Ubah/Hapus eligible aktual44px pada390 telah diukur; lebar Ubah36,45px dan Hapus44px, bukan klaim keduanya44×44. Browser/proxy/koneksi ditutup dan fixture dibekukan kembali.

Tidak mengubah status gerbang recovery/rehearsal/rollout/hosted yang masih perlu diselesaikan root; QA tidak menyatakan paket GO sebelum bukti tersebut.
