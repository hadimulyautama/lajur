# DP Pembelian → Tagihan dari Penerimaan — satu paket berikut85

Baseline aplikasi Beta85 `7d11883a24ffa166231f2108bb891b34aeca1b99`, schema0069.
Worktree `lajur-dp-pembelian-des9`, cabang `fitur/dp-pembelian-des9` berawal dari
catatan rilis f1abc46 yang identik source aplikasinya dengan7d11883.
Root satu pemilik implementasi/skema/rilis. Status: review kontrak selesai,
implementasi/QA/push/deploy86 belum selesai;85 tetapaktif.

## Gap yang terverifikasi, bukan mesin DP baru

- DP Pemesanan Penjualan dan DP Pembelian Aset sudah tayang; tidak dibuat ulang.
- Detail Pemesanan Pembelian barang (`pengadaan67_ui.detail`) belum mempunyai
  CatatDP. Definisi efektif `_snapshot/_simpan_uang_muka_pengadaan65` berada
  di migrasi67; guard menolak dokumen barang lewat jalur aset.
- Engine65 sudah menulis DP/alokasi/pembalik melalui posting/pembalik kanonis.
  Tabel peristiwa65 menyimpan fakta keuangan. Gunakan penulis ini juga untuk barang.
- Tagihan69 sudah memakai payment27, tetapi sumber65 pada69 mengembalikan
  `alokasi_dp=0`; ringkasan69 hanya mengurangi pembayaran. Keduanya harus
  membaca helper alokasi yang sama dengan posisi Utang Pemasok dan cutoff.
- Saldo65 lama mengasumsikan satu eventpengakuan per dokumen; tidak cocok
  dengan satuPO→beberapa receipt→beberapa invoice69. Gunakan adaptor fakta
  dari invoice69 kanonis, tanpa membuat eventpengakuan palsu.

Review independen akuntansi `accounting_purchase85_order` selesai baca-saja
pada7d11883. Disetujui bersyarat; ini bukan bukti pengujian runtime86.
Tidak ada pertanyaan produk yang menghalangi kontrak dasar.

## Cakupan

Pemesanan Pembelian barang aktif/disetujui → CatatDP → riwayat/detail DP,
Ubah/Hapus berjejak → Tagihan dari Penerimaan yang berasal dariPO sama →
AlokasikanDP sebagian/bertahap keinvoice tersebut → sisaDP/sisaUtang/pembayaran.
Satu alur Pembelian; tidak mewajibkan membuat register aset atau draf jurnal.

DP: DrUangMukaPemasok/CrKasBank. Sebelum alokasi tidak mengurangiAP.
Alokasi: DrAP/CrUangMukaPemasok, tanpa kas kedua.
Pembayaran invoice tetap writer27: DrAP/CrKasBank.
Tidak ada stok, HPP, pendapatan atau pengakuan aset dariDP/alokasi.
KreditRetur/Refund tidak dinetkan otomatis. Uang muka bukan dokumen PPN.

Di luar paket: PPNDP, variance/harga/pajak baru, DP lintasPO, offset kreditRetur,
refund nyata atasDP dan integrasiPadiFlow. Jangan menambahkan capDP terhadap
nominalPO: engineexisting hanya mempunyai batasnominal teknis, bukan kebijakan
capPO. Mempertahankan itu bukan kebijakan overpayment baru.

## Satu sumber dan satu penulis

Scope `dokumen_barang` pada sharedengine65 dengan adaptor source/saldo
berbasisPO daninvoice69. Shared65 tetap penulis faktaDP/alokasi/pembalik dan
memanggil inti jurnal yang sama. Metadata dokumen/versi/nomorUMP/ADP menjembatani
event65↔PO/version↔invoice69/version, bukan saldo atau penulis keuangan kedua.
Seluruh FK/validasi berlingkup perusahaan, pemasok/PO konsisten, sumber pinned.

Public bounded preview/simpan/baca70; helper tetapprivat. Perintah luar menjaga
idempotensi/versi dan mengorkestrasi inverse+replacement engine65 atomik.
Childkeys deterministik dan berbeda; actor/principal sah dari server. Source69,
payment27, detail/daftar/cutoff/Utang memakai satu helper alokasi kanonis.
Tidak menyimpan tagihan fiktif atau mengubah data lama untuk memenuhi adaptor.

## Pengaman dan koreksi

Alokasi≤sisaDP sumber DAN≤sisa invoice tujuan sesudah pembayaran/alokasi lain;
saldoPO agregat tidak dapat menutupi kelebihan pada satuinvoice.
Ubah/HapusDP ditahan selama ada alokasi aktif: balik alokasi dahulu.
Pembalikan alokasi boleh sesudah invoice lunas: APbertambah, DPpulih, kas tetap.
Replacement dicek pada saldo sesudahinverse; jika gagal seluruhinverse rollback.
Inverse memakai tanggal asal/periode harus terbuka; tidak digeser. Ini koreksi
salahcatat, bukan refund pemasok tanggal baru. Histori/pelaku/jurnal asal utuh.

Untuk irisan awal, invoice dengan riwayat alokasi ditahan Ubah/Hapus sebagaimana
kontrak konservatif aset67; jangan memindahkan alokasi keversi invoicepengganti.
UI memberi alasan/tautan sumber, tidak menawarkan tindakan yang belum tersedia.

Lock: urutan request/nonce dan seluruh businesslocks terurut→PO yang sama
(dipakaiinvoice69/payment27)→dokumen/sumber terurut→akun/periode. Jangan mengambil
PO kemudian businesslock yang berlawanan dengan sharedengine. Snapshot hitung
ulang di bawahlock, replay mengembalikan hasil sama tanpa counter/jurnal tambahan.

## Oracle sintetis (Rp juta; belum hasil QA86)

| Kejadian | DP sisa | Stok nilai | GRNI | AP | Kas keluar kumulatif |
|---|---:|---:|---:|---:|---:|
| 28Nov PO100 |0|0|0|0|0|
| 29Nov DP20 |20|0|0|0|20|
| 30Nov terima60 |20|60|60|0|20|
| 1Des invoice60 |20|60|0|60|20|
| 2Des alokasi10 keI1 |10|60|0|50|20|
| 3Des terima40 |10|100|40|50|20|
| 4Des invoice40 |10|100|0|90|20|
| 5Des alokasi10 keI2 |0|100|0|80|20|
| 6Des bayar30 keI1 |0|100|0|50|50|

Akhir I1=20/I2=30. Balik keduaalokasi→DP20/AP70/kas50; balikDP20→DP0/AP70/
kasneto30. Kasus invoice60/alloc10/bayar50: inversealokasi→AP10/DP10;
replacement5→AP5/DP5 sah, replacement15 harus rollback seluruhkoreksi.

## Gerbang yang belum ditutup

React/TypeScript mandiri, OpenAPI3.1/tipebangkit, LaravelRust tiga lapis fisik.
Kerangka/filter siap sebelum data; satuSimpan dengan dampakinline, inputtetap
saatgagal, Batal tanpawrite, responsusang diabaikan, unknownACK tanpaautoPOSTretry.
Desktopserverpaging10/20/50/100 default20, HPappend kartu/stablekeys/Back.

Fixturedua perusahaan/genuineprincipal, peran/periodetutup, replay/raceDPvs
alokasi, alokasivspembayaran terakhir, invoiceberubah, fault setelahinverse,
sourceaset65 danpayment27 regression, jurnal/AP/DP/GL/cutoff, HP/desktop.
Migrasi/rollbackkode/cadangan+source/targetrestore dan kapasitas sebelumBeta.
CIpenuh hanya perintah eksplisit, targetedexact wajib; jangan bypass gerbang.
Tidak ada write transaksiBeta/produksi/Kledo/Flow atau perubahan layanan lain.
Push/deploy satuBeta accounting setelah aman, verifikasiSHA/flags/schema/HTTPS/
workers, catat dampakWebsiteID/EN. Jangan klaim86tayang sebelumterverifikasi.

## Penajaman review dan jawaban status9Desember

Pemeriksaan source detailPemesanangoods67 memastikan tombolDP belumada.
DPsales danDPasetsudahada. Sharedguard67 secaraeksplisit menolakscope
`dokumen` barang padaengineDPaset; jangan menghapus guarditu. Scopebarang
baru masukhanya melaluiadaptor70 tertutup.

Tidakperlu capDP terhadapPO. Invoice60/alloc10/paid50: deletealokasi
menjadikanAP10/DP10; updateke5→AP5/DP5; updateke15 rollbacksemua.
SatuPOdenganbeberapainvoice tidakmemerlukan eventakui65fiktif.

Preview luar mengikat seluruhsaldo/versisumber/periodedanrencana, lalu
writerdi bawahlock memeriksanyalagi. Orkestrasi koreksi memanggil shared65
untukinverse danpengganti; fingerprint internal dihitung dari fakta aktual
setelahinverse pada transaksi yang sama. Jangan menyamarakan fingerprint
pratinjau sebeluminverse dengan fakta sesudahnya atau mengabaikan mismatch.
MetadataFK/nomor/versi hanya bukti lineage; saldo berasal dari event65/
pembayaran27, dibaca bersamauntuksource65, ringkasan69 danlaporanAP.
