# Batas integrasi paket85 yang tersisa

**Disposisi akhir9Desember:** izin khusus diterima, QA dan gerbang resmi lulus; paket85 aktif. Isi proposal/penolakan berikut dipertahankan sebagai histori. [Rilis dan batas](PEMBELIAN85-RILIS.md).

9 Desember 2026. Proposal konkret untuk melanjutkan paket yang sama, bukan
fitur baru atau permintaan deploy rutin. Riwayat penolakan di bawah disimpan;
disposisi terakhir sudah menyatakan izin khusus diterima dan fixture diterapkan.
Beta tetap84. Pemilik kode/skema/rilis: root.

## Disposisi izin sebelumnya

Pengguna telah menyetujui validator bukti pada empat tabel baru dan EXECUTE
dua entrypoint preview/simpan pada `lajur_pilot_a` dan `lajur_pilot_b` di
fixture sintetis. Keduanya sudah diterapkan hanya di database disposabel
`lajur_pembelian69_97abc2060fcc`. Helper privat tidak diberi EXECUTE.
Izin tersebut tidak dianggap sebagai izin menerapkan patch costing berikut.

Peninjau persetujuan otomatis menolak patch sambungan Retur karena mengubah
fungsi costing bersama, view stok, CHECK modul dan validator sumber existing;
dinilai lebih luas daripada validator empat tabel yang baru disetujui.
Patch itu **tidak ditulis ke source atau dieksekusi di fixture**. Tidak ada
percobaan melalui identitas, runner, database atau jalur lain.

## Perubahan minimum yang memerlukan penyelesaian

### 1. Adaptor sumber Retur pada mesin stok/biaya existing

- Tambah sumber `retur_pembelian` pada `dokumen_fisik_stok` dan
  `peristiwa_stok`, mempertahankan kolom, security_barrier dan filter tenant.
  Tagihan dan refund tidak masuk kedua ledger stok.
- Tambah literal modul itu pada CHECK `dokumen_biaya_stok_modul_check`.
- Tambah satu cabang sumber pada `jaga_dokumen_biaya29` dan adaptor dispatch
  `_generasi_biaya29`; seluruh cabang lama diteruskan tanpa perubahan.
- Tidak mengubah algoritme `_pakai_biaya29`, `_rencana_biaya29` atau
  `_rencana_balik_biaya29`, metode FIFO/rata-rata, saldo sumber, ataupun
  kebijakan pengakuan. Alokasi bahan tetap dalam urutan item; jangan
  menggabungkan produk sebelum menghitung sisa pembulatan.
- Pembalik Ubah10→7 mengambil **10 dari versi asal**, kemudian pengganti
  mengeluarkan7. Biaya stok keluar harus sama dengan kredit pemasok yang
  sah; selisih yang belum didukung menahan transaksi, bukan akun tebakan.

Pin prosrc existing yang sudah dibaca (harus dibuktikan ulang sebelum patch):

| Fungsi | SHA256 sebelum perubahan |
|---|---|
| `jaga_dokumen_biaya29()` | `01bb811fbc1d9d3e0d719203eeba24e6f0a4c4722078c9d500908c57b5a11c24` |
| `_generasi_biaya29` versi68 | `5742aafa866f566156efc1de08208c246ff28f5106c9fd0a271a74f8467c3e2c` |

Owner, signature, ACL, search_path dan atribut volatility/security existing
harus dipertahankan; definisi yang tidak cocok menghentikan instalasi.

### 2. Pembaca terotorisasi dan proyeksi

Satu RPC baca tertutup yang diusulkan:
`lajur.baca_penyelesaian_pembelian69(text,jsonb) RETURNS jsonb`.
Operasi terbatas pada sumber, pilihan, daftar, detail, riwayat, status request,
saldo kredit pemasok/riwayatnya dan **`payable_position`**. Operasi terakhir
menghasilkan posisi tagihan dari penerimaan, pembayaran/pembalik tertaut,
akun kontrol dan total pada cutoff `as_of` yang diminta. Total bukan jumlah
halaman aktif. `utang_pemasok.py` menggabungkannya dengan sumber legacy
melalui adaptor baca yang sama sebelum filter agregat/pagination laporan;
tidak meminta SELECT atau fungsi publik tambahan belakangan.
Filter wajib memuat perusahaan sesuai
sesi, jenis dokumen, identitas, pencarian dan paginasi terbatas. Aksi yang sah
dan alasan blokir berasal dari kontrak server, bukan tebakan frontend.

EXECUTE pembaca hanya untuk role aplikasi existing `lajur_pilot_a` dan
`lajur_pilot_b`, mula-mula di fixture. Tidak memberi SELECT tabel privat,
EXECUTE helper privat, LOGIN baru, role owner/System, atau lintas tenant.
Proyeksi Utang Pemasok menambahkan sumber Tagihan dari Penerimaan tepat sekali
melalui registry/payment existing. Kredit retur/refund ditampilkan terpisah;
tidak otomatis dinetkan dengan AP. Tidak perlu mengganti view AP68.

### 3. Pemeriksaan versi, kanal aplikasi dan pemulihan

- Successor `registri_penyelesaian69()` memverifikasi footprint lengkap,
  fungsi/ACL/marker exact dan delegasi rantai lama tanpa rekursi69↔68.
  Fungsi existing yang masuk scope kompatibilitas ialah
  `registri_penerimaan68()` dan, bila delegasi perlu disesuaikan,
  `registri_pengadaan67()`. Rantai sebelumnya tetap menghasilkan kontrak
  yang sama pada footprint68, dan mengenali69 hanya bila lengkap.
  Metadata-only EXECUTE mengikuti role readiness existing: pilot_a, pilot_b,
  pilot_identity dan automation_executor; fungsi bisnis baru tetap manusia.
- Startup/health, empat worker, katalog Python/Rust serta reader lama harus
  mengenali successor yang benar dan menolak instalasi parsial. Jangan
  menerima marker tambahan hanya dengan melonggarkan hash atau hitungan.
  Integrasi pin berada pada `rebuild/app/receiving_startup68.py`,
  `backend/src/persistence/dao/receiving.rs` dan adaptor startup/DAO69 baru;
  health/worker memakai kontrak successor terverifikasi, bukan akun pegawai.
- Wiring REST `/api/v1/purchasing/settlements/*` memakai kanal existing,
  genuine principal/OID, HMAC, CSRF, Origin, TLS VerifyFull, timeout/budget
  dan pemulihan unknown-ACK yang sama. Tidak ada listener publik, token,
  kredensial, server, layanan, atau infrastruktur baru.
- Operator69 menguji drain, backup, source/target restore dan rollback.
  Setelah skema committed, rollback kode memakai reader successor dengan
  fitur tulis mati; jangan menjalankan installer68 atau menghapus histori.

## Batas dan gerbang

Tahap pertama perubahan source dan PostgreSQL18.7 sintetis disposabel saja.
Tidak ada data/transaksi Beta, Kledo, NPz3, integrasi atau CI penuh. Tidak
mengubah RLS, hak perusahaan, TLS, metode HPP atau fungsi helper menjadi publik.
Promosi Beta tetap satu paket, setelah QA gabungan, pemulihan dan gerbang
resmi/platform yang berlaku; proposal ini bukan bukti gerbang sudah lulus.

Risiko utama: kesalahan adaptor dapat menggandakan/menghilangkan stok atau
biaya, membalik versi yang salah, atau membuat reader/worker gagal saat
successor aktif. Pembuktian wajib meliputi kuantitas/nilai/GL/AP/kredit,
FIFO/rata-rata, nol turunan, replay/race, dua tenant/principal, penolakan
helper privat, fault akhir transaksi, empat heartbeat dan restore exact.

Bagian yang tetap dikerjakan tanpa menerapkan patch ditolak: kontrak dan UI,
uji Tagihan yang tidak mengubah stok, inventaris dependensi, serta bukti
read-only dan checkpoint. Retur tidak boleh dinyatakan siap atau dipromosikan
sebelum adaptor dan semua gerbangnya terbukti.

## Hasil baru yang sudah nyata

Fixture dengan validator aktif: PO100karung×25kg, terima60=1500kg/Rp15juta;
Tagihan40=Rp10juta. Sembilan pemeriksaan SQL/principal lulus: saldo canonical,
satu gerakan stok, retry tepat sekali, penolakan payload request berbeda,
kelebihan21 saat sisa20, helper privat, dan akses silang dua perusahaan.

Tagihan kedua20 membuat AP15juta/GRNI0; Ubah ke15 membuat AP13,75juta dan
GRNI1,25juta; Ubah kembali20; Hapus berjejak mengembalikan AP10juta dan
GRNI5juta. Stok pada setiap tahap tetap1500kg/Rp15juta. Ini uji SQL resmi di
fixture, **bukan** bukti HTTP/browser atau Beta. Temuan alias `value` pada
snapshot baru sudah diperbaiki; metadata sisa setelah Hapus masih perlu
diperjelas sebelum UI diterima. Seluruh paket belum selesai/push/deploy.

## Checkpoint lanjutan tanpa penerapan patch ditolak

Instruksi lanjut sampai rilis telah diterima. Peninjau otomatis kembali
menolak patch shared-engine karena instruksi itu belum dianggap persetujuan
khusus boundary tersebut. Readback: SQL69 tetapSHA20610251c679532be71646d1e656e169955c273db3d2b734f1c28b50a9bacd43;
return_bridge69 dan dispatcher baru tidak ada. Tidak dilakukan eksekusi
melalui runner/fixture sebagai pengganti penerapan yang ditolak.

Pekerjaan aman yang selesai: draft OpenAPI bertambah menjadi9path/31schema,
validasi baca tertutup7tes lulus, tipe frontend memakai DTO terbangkitkan,
12tes formulir lulus termasuk dua kegagalan storage. ACK server yang sah
tidak lagi menjadi unknown-write hanya karena removeItem browser gagal.
Kontrak baca belum terpasang di runtime atau database. TypeScript dan
diff-check akhir lulus. Tidak ada push, deploy, CI penuh atau transaksi Beta.

## Perbaikan kendala metadata Hapus

Dua uji baru sourceSQL69 SHA6ae1c359ce36053b56ebbd3193c2ffd85064adcb7bb1276b25541129be096ebe lulus melalui principal sah di
fixture yang sama: Tagihan baru20 lalu Hapus. Sisa pratinjau Hapus kini20,
bukan0; AP kembali10juta/GRNI5juta, stok tetap1500kg/Rp15juta. Definisi
fungsi baru diperbarui dengan pin body lama; ACL/owner/config dan histori
jurnal/versi tidak berubah oleh patch fungsi. DDL/rollback sumber68 juga
lulus dengan192tabel/65marker/definisi identik. Bukti tersimpan pada
DELETE-PREVIEW-PROOF.json. Ini tidak menerapkan sambungan costing bersama;
izin khusus tersebut tetap belum terverifikasi diterima. Beta tidak berubah.

## Disposisi: izin khusus diterima, adaptor fixture teruji

Pengguna menjawab eksplisit “ya mengijinkan” atas scope adaptor bersama,
pembaca terotorisasi dan pemeriksaan versi. Adaptor diterima tool review,
diterapkan hanya pada fixture dan lulus DDL/rollback source68. Algoritme,
ACL/owner/config guard, serta histori/jurnal tidak berubah saat instalasi.

Retur10→Ubah7→Hapus lulus: stok1250→1325→1500kg, nilai/kredit
menyesuaikan dan AP/kas tetap. Oracle tagihan15juta→bayar10juta→retur2,5juta
→refund1juta berakhir AP5juta, kredit1,5juta, stok1250kg/Rp12,5juta;
kelebihan refund dan Hapus retur berhistori refund ditolak, retry tidak ganda.
Uji kanonis7unit/nilai2 menegaskan urutan baris tidak boleh digabung sebelum
pembulatan. AppSec independen tidak menemukan P1 baru pada delta; guard
installer tetap harus menyegel definisi/security view dan CHECK predecessor.

Ini bukti SQL fixture, belum HTTP/browser/rilis. Pembaca, successor/readiness,
UI, race, dua metode, migrasi/pemulihan dan gerbang gabungan masih dikerjakan.
Beta tetap84; tidak ada full CI, push atau deploy.
