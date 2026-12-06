# QA jalur resmi tanpa perubahan hak — 6 Desember 2026

Status terbaru: **HOLD akses/rilis — kontrak entry point56 sudah diimplementasikan dan disambungkan, tetapi tetap privat dan belum diberi EXECUTE.** Tidak ada pertanyaan GRANT lama yang aktif. Kelima fungsi internal tetap privat. Bukti terdahulu dipertahankan; checkpoint56 merupakan status terbaru.

## Bukti baru yang lulus

- Native PostgreSQL18.7 terisolasi, frozen `probe13-source`: migrasi47–55 terkompilasi, rollback kembali ke baseline114 tabel/fungsi; kandidat137 tabel dengan RLS/FORCE RLS dan DML langsung tetap dicabut.
- Kedua koneksi aplikasi menggunakan `session_user=current_user=lajur_pilot_a` atau `lajur_pilot_b`; konteks perusahaan berasal dari mekanisme asli. Tidak mengganti identitas atau memakai owner untuk mengeksekusi DP/Tagihan.
- Sepuluh percobaan langsung (5 fungsi ×2 role) semuanya ditolak `42501`. `has_function_privilege` juga false. Seluruh fingerprint137 tabel sebelum/sesudah penolakan identik.
- API Pemesanan44 dan Pengiriman46 yang sudah berwenang di baseline: barang5kg, netoRp100.000, fixture PPN11%, dua pengiriman3kg+2kg → hak tagihRp111.000, pendapatanRp100.000, PPNRp11.000, HPP FIFO Rp55.000 /rata-rata Rp65.000. Replay tidak menggandakan transaksi. Ini **tanpa DP atau Tagihan47**, dan bukan tes browser.
- Fixture beserta prosesnya sudah dihapus; absence terverifikasi. Tidak ada GRANT tambahan, perubahan role, mutasi Beta, push, deploy atau CI penuh.
- Pemeriksaan visual komponen navigasi asli: desktop1366 tombol Kembali di kanan; ponsel390 tombol Kembali di kiri dan breadcrumb tersembunyi. Bukti static-component, bukan aplikasi autentikasi.
- Tiga tes breadcrumb baru lulus: penerimaan kembali ke faktur tepat, refund kembali ke retur tepat, Ubah kembali ke detail dokumennya; tidak menciptakan tautan detail dana yang tidak tersedia.

Receipt privat: `SALES47-53-COMPILE-NO-GRANT-REPORT15.json` dan `...ATTEMPT15.json`; source `PROBE13-SOURCE-MANIFEST.json`; visual `back-position/REPORT.json`,1366.png,390.png. Runner14 gagal sintaks sebelum SQL berjalan; receipt gagal dipertahankan, diperbaiki/AST diperiksa sebelum15, tanpa mengubah source bisnis.

## Jalur sebelum revisi56 — historis, sudah diganti pada kandidat

`tagihan47_web.py` / `tagihan47_aksi_web.py` → `web._principal` → `db.perusahaan(role)` memakai principal LOGIN perusahaan yang sah → dispatch `tagihan47.py` memanggil API47 secara langsung.

SQL48/49 mencabut EXECUTE dari PUBLIC, identity, roleA/B dan automation. `SECURITY DEFINER` tidak memberi caller hak masuk saat EXECUTE dicabut. Tidak ditemukan facade existing yang meneruskan panggilan DP47/Tagihan47 secara sah. Legacy45/31 memiliki semantik berbeda; tidak dipakai sebagai pengganti atau jalan memutar.

Registry55 dan pembaca53 juga masih privat. Gate katalog tetap sengaja tertutup (EXPECTED/SYSTEM_AFTER/PRIOR_AFTER belum disahkan), sehingga UI fail-closed. Daftar membership dan checksum migrasi telah diperbarui ke source terbaru; tidak ada pin yang disamakan otomatis dengan runtime untuk mengaktifkan fitur.

## Yang belum dapat dibuktikan

DP modern → Pengiriman → Tagihan +alokasi inline/pelunasan melalui aplikasi; carry PPN DP0,06 pada dua pengiriman; akses pembaca/registry dan startup exact; browser autentikasi desktop/HP; pemulihan/rollback paket final; keseluruhan syarat promosi/rilis. Receipt native terdahulu tetap bukti parsial dan tidak dianggap membuktikan jalur akses aplikasi kandidat saat ini.

## Kontrak minimum sebelum dapat melanjutkan gerbang rilis

1. Tetapkan entry point aplikasi resmi dan actor/principal perusahaan yang sah untuk pratinjau/simpan DP serta Tagihan, sambil mempertahankan lima fungsi privat bila itu ketentuan desain. Kontrak akses ini belum tersedia; jangan membuat proxy publik, mengubah actor, atau memberi GRANT sebagai jalan memutar.
2. Tentukan akses tepat untuk pembaca53 dan registry55 yang diperlukan UI; alokasi mandiri memiliki pasangan API tersendiri, berbeda dari composer inline yang tetap privat. Bukan akses owner, DML langsung atau EXECUTE seluruh schema.
3. Setelah kontrak akses benar-benar disahkan melalui gerbang resmi, bekukan signature/ACL/katalog/marker exact; buktikan caller sah berhasil melalui entry point tersebut dan caller lain tetap ditolak. Tidak mengesahkan placeholder0 atau melewati readiness.
4. Tutup rangkaian fungsional yang belum diuji, browser, pemulihan dan rollback. Baru setelah seluruh paket lulus lakukan satu push/deploy Beta sesuai mandat. Tidak ada perubahan hak atau data Beta pada fase QA ini.

Batas ini adalah HOLD implementasi/akses, bukan permintaan ulang untuk menjalankan GRANT yang ditolak.

## Checkpoint kontrak56 — implementasi selesai, akses belum diterapkan

Satu pemilik integrasi root. Backend membuat kontrak56/Python; PostgreSQL dan QA melakukan review independen. Ketiganya tidak mengubah hak atau Beta. Review menerima source kontrak dan batas transaksi; bukan GO runtime.

- HTTP tetap memilih principal manusia/admin perusahaan melalui mekanisme asli. Adapter Tagihan/DP/penerimaan/alokasi/retur/refund dan delapan pembaca sekarang memakai satu panggilan parameterized permintaan_penjualan56. Tidak ada direct-internal, legacy, identitas owner/Sistem, atau retry sebagai fallback ketika ditolak.
- Dispatcher privat memiliki 26 operasi literal: 18 preview/write dan 8 pembaca. Outerpayload tidak menerima tenant/actor/role/SQL. Event sukses tetap dilaporkan setelah COMMIT milik boundary HTTP. Normalisasi raw berupa dict, UUID/tanggal eksplisit, envelope kind/data tervalidasi.
- Metadata kontrak_penjualan56() terpisah, zeroarg, hanya 10 hash47–56; marker parsial gagal tertutup. Membership katalog 136 fungsi/24 relasi dan 10 checksum cocok source exact. EXPECTED/SYSTEM_AFTER/PRIOR_AFTER tetap 0; bukan runtime pin yang disahkan.
- Ditemukan incompatibility pratinjau RO dengan FOR SHARE di helper43/PPN13. Perbaikan memakai RR READ WRITE pada koneksi principal terpisah, selalu ROLLBACK lalu close pada sukses/error, dan savepoint untuk kelayakan aksi. Wrapper tidak mengekspos COMMIT; API menolak event-kind dari wrapper sebelum SQL. Save tetap koneksi RC/RW baru, guard awal_manufaktur28 dan validasi di bawah lock tidak berubah. Data-list murni tetap RR READ ONLY.

### Bukti exact revisi56

| Lingkup | Hasil | Batas bukti |
|---|---|---|
| Kontrak API/private SQL/Python |17 tes PASS +review PG/QA menerima source | Mock/source; bukan eksekusi facade positif |
| HTTP Tagihan |15 tes PASS | Stub transport, termasuk commit-tidak-pasti/Batal/nonce/CSRF |
| HTTP DP/penerimaan/alokasi/retur/refund |26 tes PASS | Stub transport; bukan saldo database end-to-end |
| Adapter asli menuju kontrak56 |5 tes PASS | Lima jenis write, unwrap reader, penolakan tanpa retry/fallback, envelope salah |
| Boundary preview root |5 tes PASS | Mode sebelum konteks, rollback/close, gagal rollback, larangan posting |
| Integrasi rute/aksi/status/histori |5 tes PASS | Paidinvoice tetap dapat retur; kontrak envelope baru |
| QA independen boundary preview |5 tes PASS | Savepoint pulih, preview terpisah, selalu cleanup |
| Native PG18.7 network-none |7 checkpoint PASS | Compile47–56, rollback baseline114→137→114, FORCE RLS, hak langsung;14 panggilan negatif (5 internal + 2 entry point) × A/B), semuanya SQLSTATE 42501 |
| Fixture native |Dibersihkan | receipt fixture_removed=true |
| Kesetaraan source |PASS | Seluruh app/migrasi identik PROBE16-SOURCE-MANIFEST;10pin dan136fungsi lengkap |
| DP → Pengiriman → Tagihan via aplikasi |BELUM DIUJI final | Entry56 tetap tidak boleh dipanggil |
| Browser autentikasi HP/desktop paket final |BELUM DIUJI | Screenshot Back hanya komponen statis |
| Restore/migrasi/rollback paket final &rollout |BELUM GO | Bukan pengesahan dari compile/rollback ini |

Total 78 tes source/mock (73 pemilik/backend +5 QA independen), terpisah dari 7 checkpoint native. Tidak menggabungkan hasil dengan 15/9/4 checkpoint keuangan terdahulu menjadi kelulusan seluruh paket.

Source SQL56 SHA256:2c9fcf03e6772fd5eacbc789a7a12889af7931f3e245d84ad0b3435f10edc179.
Source API SHA256:78993fa4a9eb35497a0639c1289aa72287dbe6c94643c43c147357bd623a3881.
Receipt privat: PROBE16-SOURCE-MANIFEST.json, SALES47-53-COMPILE-NO-GRANT-REPORT16.json dan ATTEMPT16.json. Native bukan Railway, CI penuh atau permission activation.

### Gerbang konkret yang masih terbuka

ADR-ENTRYPOINT-PENJUALAN.md dan ENTRY56-PERMISSIONS-UNAPPLIED.diff menjelaskan delta minimum: business entry hanya A/B; metadata zeroarg hanya identity+A/B; PUBLIC/automation dan seluruh internal tetap dicabut. Diff di area review, bukan migration/installer input, belum diterapkan di fixture atau Beta. Tidak ada permintaan ulang lima GRANT yang ditolak.

Setelah kontrak akses terpisah benar-benar disahkan, baru dapat dibuktikan positif aplikasi DP → Pengiriman → Tagihan, carry sen/PPN, rekonsiliasi dan rollback, browser HP/desktop, exactACL/catalog pins dan pemulihan paket. Satu push/deploy hanya setelah seluruh paket lulus. Tidak ada rilis parsial atau perubahan hak/data Beta.

Review otomatis sebelumnya menolak penambahan EXECUTE untuk fungsi internal dan penambahan sementara pada fixture. Operasi itu tidak diulang; implementasi aman di atas mempertahankan REVOKE. Tanpa kontrak akses baru yang sah, mengeksekusi facade melalui owner/proxy/Sistem juga bukan alternatif.
