# Audit ketergantungan orang — baseline rilis58

Sumber exact `e1345bce9bd8806986e782d284b6585cec03390f`, schema0040. Audit baca-saja oleh root, postgres_prepaid56 dan appsec_recovery58. Review fungsi bisnis masih berupa source; satu pemeriksaan runtime baca-saja di bawah hanya memastikan jalur startup. Belum ada uji kegagalan runtime baru atau klaim perbaikan sudah tayang. [Standar yang berlaku](STANDAR-OTOMASI-DAN-AUDIT.md).

| Bagian | Temuan | Sumber |
|---|---|---|
| Worker bersama | Memilih principal admin manusia aktif dan login memakai password masing-masing. Credential pegawai hilang dapat menghentikan proses tanpa mengubah status jadwal. | app/jadwal_runner.py:48–68; app/db.py:24–36 |
| Transaksi Berulang | Antrean dan eksekusi terikat pengguna/principal/OID versi terakhir. Creator/editor nonaktif dapat menahan jadwal perusahaan. | migrations/0036_jurnal_berulang.sql:208–209,265,294; wrapper0037:226 |
| Ubah/Hapus Transaksi Berulang | Admin sah lain dapat membuat versi baru, tetapi versi itu kembali diikat ke editornya. Ini bukan pemulihan otomatis. | migrations/0036_jurnal_berulang.sql:118–170 |
| Prepayment otomatis | Queue, writer dan deferred guard memerlukan effective owner aktif yang sama dengan eksekutor. Pengalihan40 mempertahankan ketergantungan pribadi. | migrations/0040_penanggung_biaya_dimuka.sql:143–145,193,211,362 |
| Prepayment Ubah/Hapus | Setelah pengakuan atau pengalihan, pembatasan owner aktif juga berlaku pada koreksi/Hapus. Dokumen selesai tidak bisa dialihkan, sehingga owner nonaktif dapat menutup jalur koreksi. | migrations/0040_penanggung_biaya_dimuka.sql:110,256–257,316; app/biaya_dimuka_web.py:25–32 |
| Biaya, Faktur Jasa/penerimaan, Pembelian/pembayaran, stok/konversi, Jurnal Manual | Pada operasi yang tersedia dan source yang diperiksa, tidak ditemukan keharusan pembuat sumber lama tetap aktif. Actor baru, snapshot dan replay tetap diperiksa. Ini bukan klaim seluruh status/fitur sudah tersedia atau uji lintas pengguna baru. | Review AppSec:0008:119;0016:238,283;0017:85;0018:121;0012:136,202;0019:110;0020:119;0021:41,99;0026:513,559;0027:121;0025:237;0033:127;0035:89–128 |
| Startup PostgreSQL dan transport | Verifier startup mensyaratkan akun pilot A/B, membership admin dan perusahaan tetap aktif. Jika prasyarat itu dicabut, jalur restart berpotensi tertahan sebelum server TLS normal berjalan. Allowlist TLS sekarang juga hanya mengenali identity/pilot A/B; executor Sistem memerlukan jalur resmi tersendiri. | app/verify_pilot.py:44–51; pg-start.sh:40–43,51–74; bukti runtime di bawah |
| Draf dan inti posting | Baca/ubah menurut perusahaan; dibuat_oleh historis immutable. Pelaku posting saat ini dicatat tanpa harus sama dengan pembuat lama. | migrations/0001_draf.sql:79–86,103–129;0016:490–558;0037:205 |

Pembanding receipt.pengguna_id pada request UUID yang sama mencegah pengambilalihan replay; NEW.pengguna_id dibanding actor transaksi saat ini menjaga audit. Kedua hal itu bukan alasan mempertahankan kepemilikan operasional pembuat lama.

Prioritas sekarang adalah memperbaiki **Prepayment dan Transaksi Berulang bersama mesin pelaksana yang dipakai ulang**, termasuk audit Sistem dan sumber perhitungan. Penjualan Barang ditunda sampai celah ini tertangani. Riwayat assignment40 dipertahankan sebagai fakta historis, bukan syarat proses baru. UI pengalihan tidak menjadi solusi operasional.

Status: standar dan audit dicatat; review arsitektur independen menyarankan principal Sistem per perusahaan yang terpisah dari keanggotaan manusia; kontrak migrasi dan transport belum diimplementasikan. Belum ada perubahan aplikasi, migrasi, provisioning, CI, push atau deployment perbaikan59. Jangan mengklaim desain company automation sudah lulus hanya karena QA58 lama lulus kontrak ownership pribadi.

## Bukti startup runtime baca-saja

Pada 5 Desember 2026, root memeriksa berkas dan dua nilai konfigurasi terbatas melalui SSH Railway resmi pada DB Beta deployment `9562ed18-dbf2-4394-a843-b308bc244286`. Tidak ada koneksi atau query database, perubahan konfigurasi, restart, ataupun penonaktifan akun.

- Mode `private-tls`, action `verify-existing`.
- `/app/app/verify_pilot.py`: SHA-256 `0a9af28f20593c309465953bbd8ecc8ed85ee74669e4f7bf9f6958e9f87c5633`, cocok dengan source baseline.
- `/usr/local/bin/lajur-pg-start`: SHA-256 `f0e8c918392983084d92604da1cf6a84cc82735b6506d54bdaf09552de7a469b`, cocok dengan source baseline.
- Receipt privat lokal: `lajur-company41-runtime/STARTUP-RUNTIME-READ.json`.

Ini membuktikan runtime memakai jalur source tersebut, bukan bahwa layanan pernah gagal restart atau otomasi pernah melewatkan jurnal. Uji penonaktifan akun dan restart harus dilakukan pada fixture sintetis. Startup baru harus memeriksa integritas instalasi, mount, TLS, schema, role/ACL dan RLS tanpa mensyaratkan pegawai tertentu tetap aktif. Jalur transport Sistem harus sempit dan terikat perusahaan, tanpa wildcard role atau pelonggaran TLS.

## Pembaruan implementasi41

Kandidat9024 menutup ketergantungan pegawai pada BDM/worker/koreksi/startup dan empat gate kesiapan legacy. QA terlingkup lulus, promosi belum dilakukan pada checkpoint ini; lihat [matriks41](BIAYA-DIMUKA41-QA.md). Temuan awal di atas merupakan baseline58, bukan status terbaru. Transaksi Berulang tetap agenda berikut.
