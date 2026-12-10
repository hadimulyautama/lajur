# Paket pemasok dan lot — satu kandidat, belum tayang

Baseline aplikasi `4b96d19`, skema `0070`, Railway `8a2aae4d`. Checkout
berawal dari `0869016`, yang hanya menambahkan catatan rilis. Satu integrator,
satu rilis gabungan sesudah semua gerbang lulus. Tidak ada perubahan Beta,
transaksi nyata, integrasi Flow, atau CI penuh pada tahap ini.

## Review yang benar-benar dilakukan

- `accounting_purchase85_order`: kontrak dan oracle akuntansi refund/bulk.
- `qa_dp86_browser`: audit UI/UX serta rancangan QA desktop dan HP.
- `inventory_lot87_review`: audit database, persediaan dan prasyarat lot.

Ketiganya adalah review awal baca-saja. Implementasi keuangan kemudian diuji
di PostgreSQL dan browser sintetis (checkpoint di bawah); ini tidak membuktikan
lot fisik atau paket gabungan telah siap. Root tetap memegang skema, integrasi
dan rilis. Bukti #86 dipertahankan sebagai histori.

## Mesin dan dependensi

Refund DP berbeda dari refund Retur69 maupun pembalikan salah catat.
`posting_draf` dan `balik_jurnal_berjejak` tetap menjadi inti jurnal.
Sumber65 menyatukan tagihan barang/aset. Pembayaran27 mengikat satu invoice
pada satu jurnal; pembayaran gabungan perlu adaptor header dan alokasi,
bukan loop writer27 atau beberapa POST dari browser.

Ledger lot fisik belum ada. Sumber dan alokasi biaya29 adalah provenance
finansial; AVERAGE menggabungkan sumber. Metode biaya existing berlaku per
perusahaan, hanya FIFO/AVERAGE. Tambahan lot membutuhkan subledger kuantitas
yang terikat pada `peristiwa_stok`, beserta sambungan penerimaan/saldo awal,
transfer, konversi, penjualan/pengiriman, retur dan koreksi. Jangan membangun
writer stok/jurnal kedua atau mengarang batch untuk saldo lama.

Prasyarat ini sudah dilaporkan di chat implementasi sebelum penulisan core lot.
Notifikasi koordinator melalui `notify_parent` tidak terkirim (404 Action not
found); jangan mengklaim Jimmy menerima. Pekerjaan independen refund/bulk
serta rancangan lot tetap dapat berjalan tanpa menetapkan kebijakan buku.

## Refund sisa DP

Sumber barang70, dokumen aset65 dan aset legacy dipetakan ke event DP tetap.
Refund memakai tanggal uang diterima: Dr Kas/Bank, Cr akun DP sumber.
Batas per DP: DP aktif dikurangi alokasi aktif dan refund aktif. Refund tidak
mengubah utang, stok/HPP, register, penyusutan atau pajak.

Refund aktif wajib menghalangi Ubah/Hapus/pembalikan DP asal pada seluruh
jalur65/70. Koreksi atau Hapus refund membalik jurnal refund pada tanggal
asal; pengganti harus atomik. Periode tertutup menahan tindakan. Dokumen atau
pemasok historis yang ditutup tidak boleh memaksa staf membalik DP untuk
menerima refund. Akun kas harus sah; akun DP berasal dari sumber, bukan
pilihan bebas pada formulir refund.

## Pembayaran gabungan

Satu perusahaan, pemasok, IDR, tanggal dan rekening; 1–100 tagihan eksplisit.
Satu header, satu jurnal dan satu kredit kas agregat. Setiap alokasi positif
dan tidak melebihi sisa invoice itu. Total header harus sama dengan jumlah
alokasi; sisa invoice lain tidak boleh menutupi kelebihan satu baris.

Adaptor mencakup tagihan barang langsung26, penerimaan69 dan aset65. Debit
AP boleh digabung per akun, tetapi alokasi invoice tetap terpisah. Batas inti
jurnal existing adalah 50 baris: maksimal 49 akun AP berbeda ditambah kas,
bukan alasan menaikkan batas inti atau memecah satu pembayaran diam-diam.
Ubah/Hapus parent harus membalik seluruh jurnal berjejak secara atomik;
child tidak boleh dibalik melalui aksi pembayaran tunggal.

Seluruh reader saldo, cutoff, Utang Pemasok, riwayat pembayaran, guard invoice,
nomor jurnal dan pencocokan bank wajib mengenali transaksi baru tepat sekali.

## Lot dan harga

Kuantitas aktual tidak boleh melebihi sisa lot maupun stok kanonis pada
perusahaan/gudang yang sama; presisi enam desimal. Lot hasil selalu baru;
bahan berasal dari lot yang sudah ada. Self-SKU dan manufaktur berjenjang
boleh, tetapi event hasil tidak dapat menjadi bahan transaksi itu sendiri.
Transfer mempertahankan lineage. Tagihan dari penerimaan tidak membentuk
stok/lot kedua. Nilai nol yang terbukti sah berbeda dari nilai belum diketahui.
DP, refund dan bulk payment tidak boleh mengubah snapshot stok/lot.

Metode buku berasal dari Pengaturan server dan versinya masuk fingerprint.
Harga asal lot dan biaya buku harus dibedakan. Keinginan pengguna untuk biaya
sesuai batch tidak ditanyakan ulang. Metode tambahan berdasarkan lot perlu
kontrak, peralihan eksplisit, semua writer yang kompatibel, serta kelompok,
cakupan dan tanggal efektif yang ditetapkan Finance. Default Beta tetap.
Opsi yang belum aktif bukan bukti biaya batch terpilih sudah didukung.

Peralihan saat stok nol mensyaratkan kuantitas dan nilai nol, tanpa transaksi
tertunda yang masih memakai snapshot lama. Total GL yang cocok pada pool
AVERAGE tidak membuktikan pembagian nilai per lot historis. Rujukan umum,
bukan penetapan PSAK atau kebijakan HMU: [IFRS Foundation—IAS 2](https://www.ifrs.org/issued-standards/list-of-standards/ias-2-inventories/).

## Oracle lintas modul — Rp juta

| Sumber | Gross | DP | Alokasi DP | Bayar lama | Refund DP | AP sebelum bulk | Sisa DP |
|---|---:|---:|---:|---:|---:|---:|---:|
| Barang dari penerimaan | 60 | 20 | 10 | 5 | 8 | 45 | 2 |
| Dua unit aset | 100 | 30 | 20 | 30 | 4 | 50 | 6 |
| Barang langsung | 40 | 0 | 0 | 10 | 0 | 30 | 0 |

Bulk75 dibagi20/30/25 menghasilkan AP25/20/5, total50; DP tetap8.
Stok100 + aset100 + DP8 − kas neto158 = AP50; HPP0. Satu jurnal bulk:
Dr AP20+30+25, Cr Kas75. Refund9 pada DP yang hanya tersisa8 ditolak.
Koreksi bulk20/55/25 ditolak karena invoice aset hanya tersedia50,
walaupun total100 tidak melebihi seluruh AP125.

Fakta pengguna: A dan B dengan SKU sama boleh dipakai sendiri atau dicampur.
Contoh A5kg × Rp6.000 + B5kg × Rp6.500 = Rp62.500. Pilih B2kg:
kuantitas fisik A5/B3, biaya batch produksi Rp13.000. Buku FIFO mengalihkan
Rp12.000 dari bahan ke hasil (bahan tersisa Rp50.500); AVERAGE mengalihkan
Rp12.500 (bahan tersisa Rp50.000). Total buku bahan+hasil tetap Rp62.500,
bukan saldo bahan tetap. Tidak ada jurnal selisih Rp1.000/Rp500. Biaya
operasional Rp13.000 disimpan terpisah; pada multi-hasil tidak otomatis
menyalin alokasi nilai buku hasil samping. Lot7kg/nilai2 minor, konsumsi
2→1,1→0,4→1; pengosongan terakhir menyelesaikan sisa pembulatan.

## Gerbang UX dan QA

Satu field ketik/pilih, satu Simpan, dampak inline, sumber/nomor/tanggal/sisa
serta audit di detail. Ubah/Hapus sesuai status. Recovery memakai exact body,
ACK dan tombstone70, bukan pola IDs-only69. Daftar server10/20/50/100,
bawaan20; HP append. Seleksi lintas halaman tidak hilang ketika filter berubah.
Pilihan formula legacy berjumlah40 tidak cocok langsung dengan SearchSelect20.
Guard tanggal aset65 pernah memakai CURRENT_DATE UTC. Delta exact71 kini
memakai tanggal Asia/Jakarta pada branch DP/alokasi aset; positive hari ini
dan negative besok sudah dibuktikan melalui public65 pada fixture, tanpa
memundurkan tanggal input.

QA memakai dua tenant sintetis, race alokasi/refund/bulk/lot, kelebihan baris,
retry/drop ACK, perubahan sumber setelah preview, periode, kegagalan sesudah
inverse, jurnal asal, cutoff stok/AP/DP/kas/aset, serta backup/restore exact.
Browser desktop/HP melalui pintu masuk staf. Safari/hosted belum diuji sampai
ada bukti. Tidak ada rilis parsial dari tiga fitur ini.

## Semantik preview yang dibekukan

`before` adalah saldo aktual sekarang, termasuk transaksi yang akan dikoreksi.
Untuk utang/DP: `after = before + applied_before - applied_after`. Pada Hapus,
`amount_minor` adalah nominal terakhir yang dibalik, dengan label Jumlah yang
dihapus; bukan nol. Preview menyertakan `action` secara eksplisit. Kas neto
adalah jumlah semua efek rekening; perpindahan rekening bernilai sama tetap
memperlihatkan dua efek meskipun kas neto nol.

Oracle koreksi refund4→3 pada rekening sama: kas−1 dan sisaDP+1. Refund4
berpindah A→B: A−4/B+4, net0 dan DP tetap. Bulk75 yang dialokasikan20/30/25
menjadi10/40/25 mengubah APaktual25/20/5 menjadi35/10/5; kas neto tetap0.

Identitas sumber: `direct_goods` memakai ID tagihan immutable sebagai dokumen
dan versi, dengan revisi dari `pembelian_barang_stok.versi` (bisa lebih dari1); `receipt_invoice` memakai dokumen69 serta ID/revisi versi69;
`asset_purchase` memakai dokumen65 dan ID/revisi versi65. Repository wajib
membuktikan tipe serta versi tersebut, bukan hanya menerima UUID valid.


## Checkpoint integrasi 10 Desember 2026 WIB

Belum commit/push/deploy; Beta tetap #86. Pin finansial lokal
`e0730539108175fe710e7637b6ec7f7b1f762c85bd356f5cfe0540bd1c8c38a6`.
Runtime fungsional sintetis source `2ff657b498813897559031665e320dc70fb3a8c68cc7b6b411facf5e5fea5e86`;
workers seluruhnya mati. Source DB native72 jurnal dan fixture HTTP99 jurnal
adalah dua database berbeda, bukan saldo Beta. Bukti gagal sebelumnya tetap
tersimpan dan ditutup oleh receipt delta, bukan ditimpa.

Penugasan nyata yang selesai pada tahap ini:

- `qa_supplier71_browser`: refund barang/aset dan bulk dua aset lewat Chromium
  desktop1366/HP390; delta label sumber; positive refund DP aset; HTTP race dua
  browser/proxy/session normal. Bukan Safari atau uji hosted.
- `backend_lot72_domain`: domain/wire/HTTP/repository lot, 24 targeted tests,
  registry masih None/fail-closed. Belum SQL runtime/persisted replay.
- `frontend_lot72_components`: editor lot/biaya20 RTL; parent App/API15 RTL mock
  dan TypeScript lulus, belum browser terpadu; Ubah/Hapus UI masih kurang.
- `lot_contract72`: resolver sumber privat sembilan modul, kemudian mirror
  privat sedang disiapkan. Root memverifikasi kompilasi katalog dalam ROLLBACK.
- `accounting_lot72_policy`: review pemisahan biaya batch/buku, unknown vs nol,
  multi-hasil dan batas histori. Bukan pemilik implementasi atau deploy.

Bukti keuangan utama di `docs/qa/paket-pemasok-lot71/browser/`:
`qa-independent-financial-final.json`, `qa-independent-label-delta-final.json`,
`qa-independent-asset-refund-1366/receipt.json`,
`qa-independent-http-race-final.json`.
Race: dua refund Rp120.000 dari saldo Rp200.000, interval client.request overlap
0,737 detik; satu201 dan satu409, status diperiksa, tanpa retry. Pembalik UI
parent uji mengembalikan saldo; empat jurnal lifecycle aset dan dua jurnal
race seimbang, source DP/utang/stok/aset tetap. Overlap bukan trace lock PG.

Lot privat: planner19 kasus PG18 rollback lulus; sembilan pin katalog sumber
terkompilasi. Inisialisasi saldo lama menyebut asal/batch/biaya operasional
belum diketahui; tidak merekonstruksi cutoff lot historis atau menebak harga
pembelian. Tanggal baseline adalah batas snapshot, bukan tanggal asal batch.
Kartu Stok dan laporan buku kanonis tetap sumber histori resmi.

Gerbang yang belum ditutup: mirror sumber dan seluruh outbound, legacy inverse/
retur tanpa identitas fisik, aktivasi/penulis/fingerprint dan UI konversi aktual
terpadu, race/rollback lot; sumber sintetis direct_goods+receipt_invoice untuk
bulk campuran (inventaris public71 hanya aset), periode terkunci dan atomic
failure injection yang relevan; backup/restore exact paket final; gerbang
push/Railway dan smoke. Tidak ada rilis parsial. Tidak ada CI penuh dijalankan.


## Checkpoint lanjutan — sumber72 `9980befa`, installer resmi

Checkpoint ini memperbarui status sebelumnya, bukan kelulusan hosted.
Sumber finansial71 tetap `e0730539`; sumber lot72 final saat ini
`9980befa641a64e4e363319aee1c2eb94e39c92af87dad8fb739ab5dcf69f741`.
Root tetap satu pemilik integrasi/rilis. Belum commit, push atau deploy.

Jawaban pengguna telah ditegaskan: bahan SKU yang sama boleh dipilih dari A,
B atau campurannya. Editor memilih lot beserta jumlah per bahan. Biaya batch
operasional dan nilai pembukuan FIFO/AVERAGE ditampilkan terpisah; tidak ada
peralihan kebijakan atau jurnal variance diam-diam.

Bukti tambahan yang benar-benar selesai:

- Browser finansial campuran tiga sumber (barang langsung, tagihan penerimaan,
  dua unit aset melalui satu tagihan): create, koreksi alokasi, pindah rekening,
  Hapus melalui UI1366/390. Enam jurnal berimbang; AP, DP, kas, stok dan aset
  kembali baseline. Fixture finansial berakhir108 jurnal, bukan fixture lot78.
- Lot native: FIFO vs AVERAGE, self-SKU, pembulatan micro0/1/0, multi-hasil,
  nilai nol yang diketahui vs NULL, transfer nilai nol, pembalik serta replay.
  Bukti modul sembilan sumber termasuk retur tersimpan terpisah; tidak semua
  kasus itu diulang atau disebut sebagai pengujian browser.
- P1 legacy30 terkonfirmasi dan diperbaiki: flush constraint IMMEDIATE dahulu
  memeriksa parent sebelum allocation rows. Satu DML-CTE kini memasukkan
  parent/lot/baris atomik; proof dan FK tidak dilemahkan. QA independen old/new
  pada kedua urutan:4 commit, masing-masing12 sampel lock auxiliary. Empat
  pembalik publik mengembalikan GL/stok/nilai dan78 jurnal. Read-only owner
  mengonfirmasi masing-masing inverse membuat0 lot baru dan2 baris alokasi.
- Delapan panggilan negatif public72 dengan genuineA selalu rollback. FutureWIB
  dan kuantitas alokasi keliru ditolak. Tanggal sebelum lot dan gudang lain
  ditolak lebih awal oleh guard kanonis; bukan bukti guard lot spesifik.
- Gate native dua principal:65 checks per role lulus. Full install70→71→72
  rollback terisolasi juga lulus setelah getter fixture disamakan byte dengan
  installer resmi; source200/67marker kembali identik, target212/69marker,
 12 tabel baru kosong, seluruh fakta/4 sequence/System bindings lama utuh.

Runtime browser lot yang sedang dipakai: source
`fa0727899d7598897dba7499130791cd9aa2cfa73aaf3d2e1c87d372678f7131`,
Linux ARM binary `40e55e2bd83cbef3929b505e9d091eb5ffcbe06b5d871b36744efc0cdfddd13f`,
module9980, UID65532, empat worker0. Login200 bukan bukti lifecycle selesai.
Reviewer frontend menyiapkan satu parent tiga aksi UI; QA independen memegang
pengujian actual browser. Review database/operator tidak menemukan P1/P2 baru
pada delta CTE/paket atomik, tetapi tidak menggantikan rehearsal pemulihan.

Gerbang masih terbuka: lifecycle lot actual browser HP/desktop, kasus periode
tertutup yang terisolasi, rehearsal source/target backup-restore/freeze-cleanup,
exact targeted GitHub dan rollout serial reader/flags0/drain/migrasi/aktivasi
serta smoke. Safari/WebKit, hosted setelah login, skala histori besar dan
integrasi PadiFlow belum diuji. CI penuh tetap TIDAK DIJALANKAN. Bukti historis
yang gagal tetap tersimpan beserta rekonsiliasinya; tidak ada retry transaksi
yang hasilnya belum pasti atau rilis parsial.
