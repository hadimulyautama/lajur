# Paket Pembelian berikutnya — satu rilis

Keputusan langsung pengguna, 9 Desember 2026: tiga agenda berikut menjadi
**satu paket dan satu rilis Beta**, bukan promosi per irisan.

1. Tagihan Pembelian dari Penerimaan.
2. Retur Pembelian.
3. Detail, Ubah, Hapus, dan Duplikat pada dokumen Pembelian terkait, sesuai
   status dan dependensi. Bukan audit ulang CRUD seluruh aplikasi.

Status awal (historis; rilis kini mengikuti PEMBELIAN85-RILIS.md). Status awal (superseded oleh checkpoint terakhir di bawah): kontrak/review sumber selesai; implementasi, pengujian runtime,
push dan deployment paket ini **belum selesai**. Paket85 adalah label internal,
belum nomor PR atau deployment. Tidak ada tanggal rilis yang dijanjikan.

Checkpoint implementasi9Des: model/validasi Rust, alokasi minor, draft OpenAPI
dan tipe TypeScript, formulir Tagihan/Retur/Refund serta kandidat SQL69 sudah
tersimpan. UI19tes HTTPmock dan TypeScript lulus; DDL/private source adapters
dan rollbacksource68 lulus, belum QA posting atau browser terpadu.
Validator akhir empat tabel baru telah disetujui pengguna dan diterapkan di
fixture; dua entrypoint preview/simpan mendapat EXECUTE pada dua principal
uji existing saja. Tagihan40+20, Ubah dua kali, Hapus dan9pemeriksaan
saldo/replay/tenant lulus lewat SQL resmi. Ini belum HTTP/browser terpadu.
Sambungan costing Retur ditolak peninjau otomatis, belum diterapkan.
[Batas integrasi yang tersisa](PEMBELIAN85-BATAS-INTEGRASI.md).
Tidak ada push, deploy, mutasi Beta atau CI penuh dari checkpoint ini.

## Baseline dan pemilik

Beta #84 `d85051f05f03c22a662712901dec0a950f75dd05`, skema0068,
deployment web `52da2726-63a3-430f-9088-9048da828ca8` SUCCESS.
Kandidat terisolasi `fitur/pembelian-paket85-des9`. Root satu pemilik
implementasi/skema/rilis; checkout84 tetap utuh.

Review independen selesai baca-saja pada exact baseline: akuntansi/finance
`accounting_purchase85_contract`, PostgreSQL/isolasi `db_purchase85_contract`,
UX/UI `ux_purchase85_contract`, QA `qa_purchase85_contract`. Ini bukan bukti
fixture atau browser telah lulus. Peta kanonis tetap REGISTRI-FITUR.md.

## Kontrak satu mesin

Penerimaan diakui sudah membuat DrPersediaan/CrBarangBelumDitagih (GRNI).
Tagihan hanya DrGRNI/CrAP pada tanggal faktur, **tanpa leg stok/costing baru**.
Jangan panggil writer pembelian-stok26/PPN60 yang selalu menambah stok lagi.
Tambahkan adaptor receipt-invoice ke registry tagihan65, sumber/lock/payment27
serta proyeksi Utang Pemasok. Posting/pembalik kanonis dan stock/costing29
tetap satu; tidak membangun mesin pembayaran kedua.

Invoice dipin ke perusahaan, pemasok, versi penerimaan diakui, leg pengakuan,
barisPO, rasio satuan dan nilai historis. Fisik saja harus diakui eksplisit
sebelum ditagih. Invoice murni boleh setelah stok dipakai bila biaya sumber
tidak berubah. Tanggal fisik/kendali dan tanggal faktur masing-masing tetap.

Alokasi parsial memakai nilai sumber kumulatif dan sisa pembulatan terakhir;
nilai turunan0/quantitypositif sah, tanpa jurnal nol. Hitung ulang sisa setelah
lock. Tidak melebihi quantity/nilai sah; sumber tidak boleh diganti diam-diam.

Retur nyata memakai tanggal kejadian baru, berbeda dari Hapus salah catat.
Stok turun sekali; terbentuk kredit/piutang pemasok tertaut. Faktur/AP dan
pembayaran asal **tidak otomatis dikurangi/dihapus**. Refund adalah aksi uang
terpisah. Kredit hanya mengurangi AP melalui alokasi eksplisit yang berjejak.
Oracle QA awal yang langsung DrAP pada retur tertagih superseded oleh kontrak
Finance ini; jangan gunakan dua semantik yang berbeda dalam implementasi.

Selisih harga, PPN yang mengubah basis stok, atau kredit retur berbeda dari
biaya stok keluar harus ditahan sebelum posting sampai kontrak variance/
revaluasi sah tersedia. Jangan menutup selisih dengan akun tebakan. Estimasi
pajakPO bukan PPN final; snapshot final harus sah pada tanggal faktur.

Ubah/Hapus posted memakai pembalik/pengganti atomik, histori utuh. Pembayaran,
refund, downstream atau periode tutup ditahan dengan alasan dan tautan penanganan.
Duplikat hanya membuka form baru: tanpa nomor/status/jurnal/pembayaran/nonce
atau alokasi lama; Batal tidak menulis. Batas jumlah sumber divalidasi lagi.

## Oracle sintetis (belum hasil pengujian)

PO100karung ×25kg, Rp250.000/karung; identitas pemasok/gudang sintetis.

| Kejadian | Stok kg/nilai Rp | GRNI Rp | AP Rp | Kredit pemasok Rp |
|---|---:|---:|---:|---:|
| PO100, belum diterima | 0/0 | 0 | 0 | 0 |
| 28Des terima/akui60 | 1.500/15.000.000 | 15.000.000 | 0 | 0 |
| 5Jan tagih40 | tetap | 5.000.000 | 10.000.000 | 0 |
| 10Jan tagih20 | tetap | 0 | 15.000.000 | 0 |
| 11Jan bayar faktur pertama10jt | tetap | 0 | 5.000.000 | 0 |
| 12Jan retur10 dari faktur pertama | 1.250/12.500.000 | 0 | 5.000.000 | 2.500.000 |
| 13Jan refund1jt | tetap | 0 | 5.000.000 | 1.500.000 |

Pada31Des Persediaan=GRNI15jt/AP0. Refund bukan pendapatan. Jika kredit1,5jt
kemudian dialokasikan ke faktur kedua secara eksplisit: DrAP/CrKreditPemasok,
AP3,5jt. Penerimaan sisa40 dariPO tetap1000kg meski master diubah20kg/karung.
Snapshot25kg mengikat; tidak menetapkan kebijakan backdate/perpajakan baru.

## UI dan gerbang gabungan

Satu workspace Pembelian: Penawaran → Pemesanan → Penerimaan → Tagihan →
Retur. Utang Pemasok tetap laporan. Sumber→lanjutan satu aksi; pemasok,
barang/gudang/satuan ikut sumber tanpa entri ulang. Detail menampilkan diterima,
ditagih, diretur/sisa per baris, hubungan dokumen, uang dan audit.

Pisahkan aksi dokumen dari pembayaran/refund. Dampak inline sebelum satu
Simpan; gagal/Batal tidak menulis, unknownACK diperiksa tanpa autoPOSTretry.
HP kartu satu kolom; desktop tabel; 10/20/50/100 default20, append/filter/Back,
keyboard/fokus/label/tema, nama panjang dan nominal besar harus diuji.
Teks legacy 'Penerimaan belum tersedia' pada pembelian_web/pengadaan67_ui
ditutup saat wiring baru benar-benar tersedia, bukan sekadar mengganti janji.

Semua gerbang paket baru berikut **BELUM DIUJI**:

- React/TypeScript mandiri, LaravelRust tiga lapis fisik, OpenAPI3.1/typegen.
- Dua tenant/principal sah; FORCE RLS/public entrypoint; helper privat tetap
  privat, tidak SET ROLE untuk melewati hak aplikasi.
- Source version/leg/item allocation; replay/payload berbeda; race invoice,
  retur, receipt Ubah/Hapus, pembayaran/refund/koreksi di bawah lock terurut.
- Guard writer dan deferred proof menjaga dependency simetris, bukan tombol saja.
- 60+40/master25→20; tagih40+20; tolak21 ketika sisa20; nilai0 dan sisa minor.
- Cutoff Des/Jan, periode terkunci, pembalik tanggal asal; GRNI/AP/kredit/stok
  dan jurnal cocok. Invoice tidak menambah stok walau sumber sudah dipakai.
- Retur unpaid/partial/paid, kredit/refund tidak diam-diam netting AP; pemakaian
  stok/variance yang belum aman ditahan. Ubah/Hapus/Duplikat/Batal sesuai status.
- Browser login→UI→API→writer desktop/HP; JS gagal dan unknownACK jujur;
  11Des+1Nov/permuat10→12unik, bulan sekali, Back/filter/urut tetap.
- Regresi invoice langsung barang/aset, payment27, receipt68 dan costing.
- Successor registry/startup menolak partial footprint; migrasi, source/target
  restore dan rollback kompatibel; fault akhir rollback semua fakta/sequence.
- Targeted exact checks, satu promosi/deploy setelah ketiga agenda lengkap,
  platform approval bila wajib, readback SHA/schema/flags/HTTPS/worker.

Tidak ada CI penuh tanpa perintah, uji tulis Beta/data nyata/Kledo, integrasi
Flow, NPz3 atau layanan baru. Nomor migrasi belum dialokasikan.
Saat rilis catat dampak WebsiteID/EN; bukan izin publikasi otomatis.

## Bukti sumber

`0068_penerimaan_barang.sql:398,408,655` pengakuan/frontier/wrapper stock+jurnal;
`0065_pembelian_aset_berunit.sql:373,415,466,505` registry/source/lock/payment;
`0066_ppn_pembelian_aset.sql:516` sumber final saat ini;
`rebuild/app/utang_pemasok.py:18` proyeksi yang perlu adaptor baru.

Dokumentasi resmi dibaca seperlunya, bukan inspeksi akun:
[Retur/debitmemo/refund](https://kledo.com/faq/tag/retur-pembelian/),
[kontrol penerimaan tertagih](https://kledo.com/faq/kategori/pembelian/6/).
Tidak menganggap seluruh field/status Kledo sudah diverifikasi.

## Checkpoint terakhir 9Desember — sebelum operator dan promosi

Implementasi API/React dan sambungan canonical reader/writer69 sudah berjalan di
PostgreSQL18.7 sintetis. Registry final de71c6008c7a...;197tabel/66marker.
Chromium1366/390 benar-benar melakukan entry/Ubah/Hapus Retur dan Refund,
Tagihan dan Duplikat/Batal; dua P1 yang ditemukan QA sudah diperbaiki dan
uji delta independen lulus. Bukti awal yang merah tetap disimpan, bukan
disebut PASS retroaktif. Konkurensi Tagihan: satu menang, satu ditolak,
replay tanpa jurnal tambahan, pembalik sah. Katalog startup sinkron/async
genuine principal A/B pada68/69 lulus tanpa SELECT marker privat.

Operator menggunakan mesin cadangan empat sequence existing, bukan mesin
baru.27unit operator dan5unit startup lulus; kalibrasi migrasi/rollback
katalog lengkap lulus. Cadangan/pemulihan aktual serta promosi belum selesai.
Rata-rata Retur CRUD lulus menurut peninjau independen; uji transaksi alokasi
nilai nol sedang dituntaskan. Tidak ada push/deploy/CI penuh atau write Beta.
Rollback kode sesudah69 minimum reader69 flags0; jangan jalankan reader68
atau restore menimpa fakta baru. Return rilis ini hanya Tagihan dari Penerimaan,
bukan tagihan langsung lama; variance harga/PPN yang tidak didukung ditahan.
Safari/WebKit aplikasi belum teruji karena TLS proxy lokal gagal sebelumHTTP.
Rujukan exact hash, receipt, batas dan gerbang: docs/qa/pembelian85/CHECKPOINT.json.

## Gerbang lokal tuntas, sebelum push #85

Source aplikasi abad88a, modul69 de71c6008c7a..., SQLrender f16599367ee2... .
61berkas unit terarah:5hasil sah dipakai ulang,56PASS; deltaoperator29tesPASS.
QA independen AVERAGE dan zero-allocationCRUD/replay/tenant/cutoff PASS.
Kegagalan awal operator pada hash kolom referensi NULL diperbaiki dengan
hash semua kolom lama secara eksplisit; bukan pengecualian bebas terhadap fakta.

Rehearsal final pada500MB/CPU0,5:22,17detik, source192/target197tabel dan
empat sequence masing-masing restore cocok/karantina, cleanupUNFROZEN.
Sampel20ms menyentuh batas memori499.998.720byte dengan reclaim; tidak ada
OOM baru pada putaran final. Percobaan500MB sebelumnya gagal karena salinan
restore di tmpfs; seluruh kegagalan/cleanup disimpan, empat duplikat restore
yang terkunci dibersihkan setelah hash archive diverifikasi, semua DB finansial
QA dipertahankan. Ini bukan p95, Railway, PITR atau bukti lost-volume.

Bukti akhir docs/qa/pembelian85/FINAL-LOCAL-QA.json. Remotechecks dan rollout
Beta masih wajib. Dampak WebsiteID/EN nihil: hanya aplikasi privat accounting,
tidak ada perubahan konten/publicWebsite.

## Penutupan rilis85
Paket gabungan sudah aktif dan terverifikasi; [cakupan/bukti/batas](PEMBELIAN85-RILIS.md).
App7d11883, web960b3383, DB0d73583/9133dc4e, schema0069. CI penuh tidak dijalankan.
