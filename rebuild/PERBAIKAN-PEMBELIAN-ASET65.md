# Patch Pembelian Aset — 8 Desember 2026

Baseline Beta: aplikasi25a37af, skema0065, DBreader575b9db. Dua review P2 #75 ditangani dalam satu patch; bukan modul baru atau migrasi.

- [4837299342](https://github.com/hadimulyautama/lajur/pull/75#discussion_r4837299342): Utang Pemasok membedakan Pembelian Aset dan Pembelian Aset terdahulu. Tautan sumber baru/legacy dipertahankan. Indeks kelompok akun aset tidak ditampilkan sebagai nomor item. Cakupan dan keterangan DP sesuai sumber. Query/saldo/jurnal tidak diubah.
- [4837299358](https://github.com/hadimulyautama/lajur/pull/75#discussion_r4837299358): parser khusus workspace dibatasi2MiB/1200field, termasuk streaming. Parser global64KiB tetap. Batas JSONB SQL262144byte tetap; pemeriksaan sebelum writer memberi pesan jelas dan merender seluruh isian asli ketika rincian agregat berlebihan.

## Bukti sintetis

Kode12ec3bc dilengkapi delta decoded-size dde8301.97tes regresi awal dan6tes batas formulir delta lulus. Review frontend dan QA database independen lulus; CI penuh tidak dijalankan.

Actual Chromium→app.main→PostgreSQL18.7 TLS, login/CSRF normal pada fixture46352:
-1366px: server merender40baris, payload658659byte; Simpan303, Ubah303, harga salah422 dan decoded-overcap422 mempertahankan seluruh isian/nonce/revisi. Hanya satu Penawaran dan satu revisi tersimpan, tanpa pengakuan aset atau posting finansial.
-390px:40baris, hapus baris lokal lalu Batal tanpa write; tidak ada overflow halaman. RoleB normal mendapat404 untuk dokumenA dan409 untuk companyA palsu; faktaB tetap.
- Utang A Rp330.002.220, GL=pembantu, selisih0; B Rp0. Label/tautan aset baru dan legacy benar.16tabel yang dapat dibaca pertenant identik pada audit; fakta jurnal, pembayaran, stok dan aset tetap sebelum/sesudah tindakan browser nonposting. audit_posting tetap privat.
- Ukuran Python sama persis dengan PostgreSQLJSONB pada262144,262145, escaping/Unicode dan40CJK224773byte; batas tepat diterima dan lebih1byte ditolak jelas.

STOP harness disimpan, bukan dianggap kelulusan: selector pemasok salah sebelum dokumenPOST; selector Simpan ambigu sebelum request terkirim; observerB mengasumsikan profil akun/pemasok yang tidak ada. Dilanjutkan hanya bagian belum teruji; dokumen sukses tidak diulang.40baris awal disiapkan sebagai input sintetis lalu dirender server melalui Tambah Baris; Simpan/Ubah menggunakan form/tombol asli.

## Promosi dan rollback

Push cabang terisolasi, targeted checks exact lalu deploy source web saja ke Beta accounting existing. Skema tetap0065 dan DBreader575b9db; tidak perlu operator/cadangan/migrasi ulang. Verifikasi source/runtime pins, health/HTTPS, flags dan empat heartbeat. Rollback kode ke25a37af pada skema0065, tanpa restore atau perubahan transaksi. Tidak ada fullCI, hostedfinancialwrite, Kledo atau Flow.

Bukti runtime lokal: lajur-kas-bank61-runtime/patch77. Hasil remote/deploy exact ditutup di receipt rilis setelah operasi, bukan diasumsikan dari dokumen ini. Safari dan hosted setelah login belum diuji pada checkpoint ini.
