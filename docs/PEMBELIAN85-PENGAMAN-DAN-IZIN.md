# Pengaman akhir paket Pembelian — proposal untuk ditinjau

**Disposisi akhir9Desember:** izin khusus diterima, QA dan gerbang resmi lulus; paket85 aktif. Isi proposal/penolakan berikut dipertahankan sebagai histori. [Rilis dan batas](PEMBELIAN85-RILIS.md).

Status terkini9Des2026: **izin validator dan dua entrypoint fixture sudah
diterima dan diterapkan di database sintetis saja**. DDL rollback lulus;
posting Tagihan, koreksi berulang, Hapus dan pemeriksaan replay/dua tenant
telah dijalankan melalui entrypoint resmi dengan validator aktif. Paket
tetap belum siap rilis. Pemilik implementasi/rilis root; Beta #84 tidak berubah.

Isi proposal di bawah dipertahankan sebagai histori permintaan sebelumnya.
Penolakan baru untuk sambungan costing bersama beserta seluruh dependensi
yang masih diperlukan dicatat di [Batas integrasi](PEMBELIAN85-BATAS-INTEGRASI.md).

## Mengapa perlu persetujuan khusus

Automatic approval review menolak patch validator akhir dengan alasan:

> Patch menambahkan constraint unik dan SECURITY DEFINER deferred trigger yang memeriksa empat tabel, identitas, jurnal, stok, dan registry pembayaran; ini adalah perubahan luas pada batas akuntansi/otorisasi yang belum secara spesifik disetujui atau dibuktikan aman, meski tujuan paketnya diotorisasi.

Patch ditolak tidak ditulis ulang atau dieksekusi lewat runner lain. Readback
memastikan `jaga_bukti_penyelesaian69` dan constraint unik yang diusulkan belum
ada dalam source kandidat. Ini bukan permintaan ulang persetujuan deploy rutin.

Penolakan sebelumnya terhadap patch yang mengganti view dan guard lama sudah
ditangani dengan alternatif yang berbeda dan lebih sempit: constraint trigger
tambahan, tanpa mengganti snapshot68/viewAP/guard68. Adaptor nonce dibatasi
tiga definisi exact, pin hash sebelum/sesudah, seluruh atribut pg_proc tetap.
Alternatif itu diterima auto-review dan DDL rollback source68 sudah lulus.
Hal tersebut **tidak** menjadi izin untuk mengulang validator akhir yang ditolak.

## Perubahan konkret yang diusulkan

Hanya pada lima tabel kandidat69; empat tabel bukti mendapatkan validator:

- `dokumen_penyelesaian69`: sumber/pemasok/nomor dan identitas dokumen immutable.
- `versi_penyelesaian69`: pelaku/principal/OID, request, versi, tindakan dan
  snapshot yang telah dikonfirmasi harus cocok.
- `item_penyelesaian69`: jumlah, satuan, nilai dan akun sama dengan snapshot
  sumber; total dan alokasi sumber harus direkonsiliasi.
- `leg_penyelesaian69`: jumlah kaki posting/pembalik, tanggal, akun, nilai,
  jurnal kanonis dan audit harus cocok. Tidak ada jurnal palsu untuk nilai nol.

Proposal menambahkan satu fungsi `jaga_bukti_penyelesaian69()` beserta
constraint trigger `bukti_penyelesaian69` pada empat tabel tersebut, dan UNIQUE
`(perusahaan_id,versi_id,jenis)` pada leg agar satu versi tidak punya dua kaki
posting atau pembalik sejenis. Function security-definer memakai pemilik
database yang sudah resmi dan `search_path=pg_catalog`; diperlukan untuk
memeriksa tabel privat, bukan untuk memberi staf SELECT/UPDATE langsung.

Validator berjalan pada akhir transaksi. Bila satu fakta tidak sesuai,
seluruh perintah rollback: dokumen, nomor, alokasi, jurnal, stok dan audit
tidak setengah tersimpan. Validator harus menolak actor/tenant/sumber palsu,
menjaga jurnal asal utuh dan memeriksa posting/reversal dari mesin bersama.

## Batas izin dan risiko

Tahap pertama hanya source kandidat dan PostgreSQL18.7 **sintetis disposabel**.
Tidak ada perubahan role, GRANT helper privat, RLS, TLS, akun pengguna, data
Beta, Postgres-NPz3, Kledo, layanan atau integrasi lain. Tidak ada CI penuh.
Pengaman tidak boleh menyalurkan pembayaran atau refund diam-diam.

Risikonya: validator yang salah bisa menahan transaksi sah atau gagal menangkap
ketidakcocokan jurnal/tenant. Karena itu diperlukan fault injection, dua tenant,
race/replay, perbandingan jurnal/saldo dan rollback sebelum promosi.

Apabila QA membutuhkan EXECUTE baru, lingkup yang disiapkan untuk ditinjau
adalah dua entrypoint bisnis baru pada `lajur_pilot_a`/`lajur_pilot_b` di fixture:
`pratinjau_penyelesaian_pembelian69(jsonb)` dan
`simpan_penyelesaian_pembelian69(jsonb)`. Jangan berikan sebelum pengaman,
adaptor retur, proof dan kontrak rilis lengkap. Tidak termasuk helper privat,
role owner/System atau penerapan izin Beta. Persetujuan platform tetap berlaku.

## Bukti dan rollback yang harus dipenuhi

1. Entry melalui principal sah dan rute aplikasi, tanpa impersonation/SET ROLE.
2. Mutasi terakhir sengaja gagal: seluruh dokumen, alokasi, jurnal, nomor dan
   stok rollback; fakta legacy, ACL, definisi dan sequence tetap.
3. Invoice tidak menambah stok; retur menghasilkan kredit, bukan refund atau
   offsetAP otomatis. Koreksi memakai pembalik/pengganti atomik.
4. Pembatasan sumber/tenant/periode dan nonce lintas mesin, dua arah race
   GRNI/AP dan AP/pajak, dependency receipt↔invoice serta pembayaran/retur.
5. Fixture migrasi source68/target69, backup/restore dan kompatibilitas rollback
   kode successor dengan fitur mati. Reader68 lama tidak diasumsikan cocok.
6. QA browser HP/desktop dan exact targeted checks gabungan sebelum satu rilis.

Rollback awal: transaksi instalasi dan uji pada database sintetis dibatalkan,
metadata sumber68 harus identik. Bila suatu saat skema baru committed di Beta,
jangan menghapus histori atau restore menimpa data aktif; gunakan reader
successor yang kompatibel dengan fitur mati melalui prosedur rilis resmi.

## Bukti yang sudah ada (belum QA paket lengkap)

- 10 tes kontrak Rust awal dan5alokasi, lalu delta agregat-versus-lineage
  ditambahkan; tes bisnis akhir dicatat pada checkpoint.
- TypeScript lulus, 19 tes formulir baru+Penerimaan lulus dengan HTTP mock.
- 21 kasus SQL/DDL awal rollback lulus pada sumber69 versi awal.
- DDL terkini SHA `6b1975863577d38c62c0cdf52b53911f51a078e79ac5f02a388e5ac78be4ac54`
  lulus rollback:192tabel/65marker/source68 tetap; digest definisi fungsi
  sebelum/sesudah `86a3356b44a02977e34946ad0a25d828`.
- AppSec independen merekonstruksi tiga hash nonce secara offline; readback
  fixture sama. Atribut owner/signature/ACL/config dipertahankan dalam probe.
- Tidak ada posting ke Beta atau GRANT baru dari pekerjaan ini. Form/API baru
  belum dipasang; retur masih fail closed sampai adaptor costing selesai.
