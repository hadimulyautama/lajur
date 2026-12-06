# QA independen Biaya69 — penutupan kandidat G

**Hasil: PASS dalam lingkup fixture yang dicatat.** Keputusan push/deploy tetap milik pemilik rilis setelah gerbang database/backup/rollback dan platform selesai. QA tidak menjalankan push, deploy, CI penuh atau transaksi hosted.

Pin aplikasi akhir: manifest G `c667495d3827b873704a68b4fe768b811e95ee610ce080a50d80d8e3ec287a8d`. Delta E→G berupa scaffold/header; pemilik membuktikan fungsi finansial/auth/RPC/SQL identik. Pengujian finansial E tidak diulang untuk perubahan presentasi itu.

Semua bukti di bawah berada pada runtime privat `lajur-biaya69-runtime/qa69/`, clone TLS sintetis b6d981b9d38c, PostgreSQL18.7; login, perusahaan, CSRF, A/B dan Sistem memakai principal asli. Tidak ada GRANT/SETROLE, data Kledo, produksi atau aplikasi lain yang dipakai. Detailed history dan batas per fase dipertahankan di `QA58-FIRST-ATTEMPT.md`.

| Lingkup | Hasil teruji | Bukti utama |
|---|---|---|
| Biaya AP multibaris | Simpan, bayar penuh peritem, Ubah akun/kenaikan nilai setelah lunas, sisa hanya item terkait, Batal dan Duplikat tanpa tulis | `resume-create-r2-a1366-65dcfba8a992` |
| Batas pembayaran peritem | A dibayar111k tidak dapat diturunkan110k walau B dinaikkan122k; UI/pratinjau dan tamperedHTTP422 tidak menulis | `readonly-mobile-theme-636005d0109f`, `server-boundary58c-a390-29c29e7fdad1` |
| Jadwal milik perusahaan | Buat/Ubah/Jeda/Lanjut/Hapusjadwal; satu kejadian Sistem; audit manusia historis dan Sistem terpisah; replay tidak ganda | `schedule58c-a1366-62e1c2361154`, `finish58c-a1366-4c4ecd603ce2`, `ui-finish58c-a1366-b231097c241f` |
| Pembuat nonaktif/konkurensi | Login manusia nonaktif401, humanSystemendpoint42501; dua actualSystemticks menghasilkan satu commit/satu conflict, jurnal10,01 tepat, userdipulihkan exact | `inactive-creator58c-b390-30ee4806a875` |
| Periode/backoff/pemulihan | Durable immediate rawpair: hanya surrogateauditseq+1, seluruh fakta/counter/GL utuh; failedreplay dan immediatebackoff no-write; setelah326,123808detik otomatis sukses **versi1/ordinal1 yang sama**, tanpa Ubah manusia | `backoff-hold58c-a390-38e8fbb480de`, `automatic-recovery58c-13c2a60b06b2` |
| CRUD hasil berulang | Ubah menjaga asal; DuplikatSave menjadi Biaya biasa tanpa jadwal/pembayaran; Batal/Hapus duplikat dan hasil tidak mengulang ordinal; jurnal lama immutable | `result-crud58c-a390-2f2997892f34`, `result-crud-resume58c-a390-4e0880e57c02`, `result-crud-finish58c-a390-537e58f26c0d` |
| P1 parentnonce | Kegagalan C dikonfirmasi dan dokumen bukti dipertahankan; E menolak tabrakan dua arah409, ordinarySave baru303, exactreplay303/tamper409; canonicallegacyreplay basis0 tetap303/no-write | `nonce-http58e-a390-e29dd81f5c3a`, `legacy-http58e-a390-b7045092ef7d` |
| Race HTTP lintas keluarga | Dua genuineASGIclients/CookieJars/proxylocks, boundedbarrier; overlappingASGIcalls dengan satuordinary303 dan BB409, satu keluarga/jurnal, tanpa orphan | `family-race58e-f7aa24866ea6` |
| Basis status historis | FutureBB→Jeda basis1→Ubah tetapdijeda versi3; replay exactoldJeda303 tanpa perubahan, kind/basis tamper409 | `status-basis58e-a390-2dc49da69e71`; PG menerima24HTTP dan tiga rawpairs |
| Master fixture | Akun1250PPNMasukan/aset/debit/no-parent baru; pemasok kedua/AP2100; taxbeli11%/1:1/1250/effectivefixtureDec7, nama/pasal sintetis; tidak ada jurnal/saldo saat master dibuat | `new-master69-a390-2e593e7bd321`, `new-contact-resume69-a390-2a80e578b031`, `new-tax69-a390-8a38d7677467` |
| Biaya campuran Rp161k | Cashnet100k+VAT11k, AP50k penerima berbeda; header161/111/50; taxsnapshot/cachemode/replay, bayar20k/reversal, Batal/Hapus seluruhsaldo kembali baseline, jurnal asal/master/stok/tenantB utuh | `mixed161-69-a390-56b8958a4751` |
| Dataset daftar | Tepat5ordinarySave baru110–114sen (total560sen), 6→11aktif, masing-masing satujurnal, tidak seedDB | `paging-samples69-a390-e8ab864f678e` |
| Daftar aktual/server | Genuine reader SQL `LIMIT11/OFFSET0` fetch11 dan offset10 fetch1 untuk perpage10; size20/50/100 memakai21/51/101. Filter5sample, A/Bdisjoint. Desktop10→page2satu; mobile scrollGETbounded menambah1 menjadi11 tanpa duplikasi/order berubah | `paging-final58g-c48896881d80` |
| Kerangka/navigasi G |27functionalchecks termasuk filter/pager scaffold, detail tidak memakai scaffold daftar/Tambah, breadcrumb/Back list/detail/Tambah/Ubah/Lanjut/Hapus, breadcrumb disembunyikan di390, Back tetap benar | `paging-final58g-c48896881d80` |
| Penutupan transport G | GuardQA awal terlalu ketat menghalangi4readonlypreview (bukan cacat app). Delta khusus tanpa mengulang27greens: editpreview200/emptynew422 kedua lebar, Back,30/30HTTP correlated; durable A/B142tablehash+4seq/GL/jurnal identik | `readonly-preview-closure58g-797124e4202a` |

## Batas interpretasi

- SQL mengambil **N+1 sentinel** untuk menentukan halaman berikut; UI menampilkan maksimalN. Jangan menyebut DB mengambil persisN.
- 11baris membuktikan perpindahan10→page2 dan konfigurasi20/50/100, bukan batas penuh pada>20/50/100baris atau benchmarkskala besar.
- StrictASGIproxy membuffer body; scaffold diperiksa pada struktur DOM asli dan konteksnya. Ini bukan bukti latensi streaming, paint, Railway atau p95.
- Race membuktikan requestASGI overlap, bukan pengukuran waktu tunggu lockSQL.
- Bukti awal periode105→107 melintasi suksesB+gagalA dan tidak mempunyai durable immediate106; jangan mengatribusikan+2 seluruhnya ke kegagalan. Kasus baru108→109 memiliki immediate rawpair tersendiri.
- Tarif11% adalah fixture hitungan/snapshot, bukan keputusan pajak legal/produksi. Masterfixture dan sampel tidak dipromosikan keBeta.
- Beberapa reportSTOP merupakan kesalahan harness yang dipertahankan: scaffoldselector, tipe JSON/OID, kesiapan AddItem, duefield duplikat, selector tautan, dan guardpreview. Hanya delta yang belum terbukti dijalankan; tidak ada repost transaksi yang tidak pasti.
- Ini tidak mengklaim seluruh fiturKledo, seluruh varianpajak, browserSafari, catch-up data nyata, atau pengujian setelah login diBeta.

## Handoff akhir

Semua proses QA selesai, proxy/browser/koneksi ditutup; tidak ada financialPOST yang belum jelas. Seluruh boundedcontrols user/periode telah `RESTORED_EXACT_ORIGINAL`, ACTIVE kosong. Workerdaemon aplikasi tetap OFF; fixture tidak direset/dihapus. Pemilik rilis dapat melanjutkan prosedur promosi yang berlaku dan review bukti independen. Tidak ada knownP1 yang masih terbuka dalam lingkup teruji; gerbang rilis/platform tetap dinilai pemilik.
