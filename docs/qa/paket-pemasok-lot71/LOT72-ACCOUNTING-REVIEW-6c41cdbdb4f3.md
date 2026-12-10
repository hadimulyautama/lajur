# Lot72 — review independen angka dan copy

Reviewer: `accounting_lot72_policy` (Akuntansi/Finance independen).
Tanggal review: 10 Desember 2026. Pemilik implementasi/rilis tetap root.
Disposition: **PASS untuk konsistensi angka pada receipt dan copy yang diperiksa;
bukan persetujuan rilis keseluruhan atau bukti fitur telah aktif di Beta.**

## Lingkup dan identitas

Source assembled SQL pada receipt:
`6c41cdbdb4f33681a77713bc8cce4cb865c609a2fed5b1146c0ec9461d403698`.
Ini hash source assembled, bukan klaim Git commit atau hash bundle frontend.
Reviewer membaca receipt existing dan source frontend, serta menjalankan
assertion aritmetika atas JSON receipt secara baca-saja. Tidak ada koneksi DB,
transaksi ulang, perubahan SQL/frontend, CI, push atau operasi Beta.

Fakta pengguna yang menjadi kontrak: bahan A, B, atau campurannya boleh dipakai
sesuai kebutuhan produksi. Pilihan fisik lot dan biaya batch operasional tidak
mengubah metode buku perusahaan FIFO/AVERAGE yang sudah berlaku. Review ini
tidak menetapkan kebijakan buku baru atau mengaktifkan SELECTED_LOT financial.

## Hasil pemeriksaan receipt

Semua nilai JSON keuangan dalam minor IDR: 100 minor = Rp1. Jangan membaca
`1200000` minor sebagai Rp1.200.000.

| Bukti | Hasil yang diperiksa | Status |
| --- | --- | --- |
| CREATE-v2 | A5kg × Rp6.000 dan B5kg × Rp6.500; pilih B2kg: buku FIFO Rp12.000, operasional Rp13.000, selisih Rp1.000. Bahan tersisa Rp50.500 dan hasil Rp12.000; total Rp62.500. GL dan jumlah jurnal tidak berubah pada akun persediaan yang sama. | PASS |
| CORRECTION | Ubah pilihan B ke A: operasional Rp13.000 menjadi Rp12.000; nilai buku tetap Rp12.000. Snapshot kuantitas/nilai stok sebelum dan sesudah koreksi sama, GL tetap. Hapus memulihkan bahan10kg/Rp62.500 dan hasil0. Riwayat/replay tersedia. | PASS |
| AVG-v3 | Pilih B2kg: buku AVERAGE Rp12.500, operasional Rp13.000, selisih Rp500. Bahan Rp50.000 + hasil Rp12.500 = Rp62.500. Hapus memulihkan saldo dan replay tidak menambah jurnal. | PASS |
| MULTI-ZERO-resume | Tanpa alokasi operasional, total batch Rp13.000 diketahui tetapi biaya per hasil tetap NULL. Dengan alokasi eksplisit nol ke hasil samping: buku samping0/op0; hasil utama opRp13.000. Transfer nilai nol dan pembaliknya tercatat pada receipt. | PASS |
| SELF | SKU dapat menjadi bahan dan hasil dengan lot berbeda: konsumsi1kg menghasilkan0,8kg; total SKU5 menjadi4,8kg sementara nilai tetap Rp30.000 pada fixture. Pemakaian hasil aktif transaksi sendiri ditolak. | PASS |
| MICRO | Tiga konsumsi0,000001kg dari lot0,000003kg/1minor menghasilkan biaya0,1,0minor; total1minor tetap, sumber habis, hasil memiliki1minor. Nol adalah nilai diketahui, bukan unknown. | PASS |
| SOURCES-SUMMARY / OPENING-SALE | Reader baseline historis unidentified2kg menyimpan `operational_cost_minor=null` dan `origin_operational_cost_minor=null`. Ringkasan sumber mencatat parity kuantitas per SKU/gudang, histori jurnal utuh dan isolasi dua tenant pada cakupannya. | PASS terbatas bukti yang dirujuk |

Selisih kedua dasar tidak dijurnal sebagai variance. Konversi antar-SKU pada
akun persediaan yang sama boleh menghasilkan nol jurnal GL jika efek akun neto
nol; receipt tetap menunjukkan dokumen/peristiwa stok dan audit. Nol jurnal
bukan bukti tidak ada peristiwa stok, dan bukan klaim seluruh konversi selalu
tanpa jurnal. Akun berbeda/biaya proses mengikuti writer kanonis dan memerlukan
buktinya sendiri.

## Copy dan pemetaan tampilan

- `CostImpact.tsx` menampilkan Nilai pembukuan dengan metode FIFO/rata-rata,
  Biaya batch produksi dengan penjelasan dasar operasional, serta Selisih kedua
  dasar dengan teks tidak membentuk jurnal selisih. Tidak mengklaim biaya batch
  adalah nilai GL atau HPP resmi.
- `LotAllocationEditor.tsx` menjelaskan pilihan lot untuk mencatat asal bahan;
  nilai pembukuan tetap mengikuti FIFO/rata-rata perusahaan dan server memeriksa
  kembali saat Simpan. Asal/tanggal/batch yang tidak diketahui tidak direka.
- `money.ts` memformat `null` menjadi Belum dinilai; string nol menjadi Rp0,00.
  Kedua keadaan tidak tertukar. `App.tsx` memetakan field biaya dari preview
  server dan menjelaskan kosong vs nol pada hasil samping.
- Risiko komunikasi tersisa: biaya operasional per hasil dapat tetap belum
  dinilai meskipun total batch diketahui; ini sah ketika dasar pembagian belum
  ditetapkan, bukan alasan mengambil nilai hasil samping dari sisi buku.

## Batas bukti dan gerbang yang tetap berlaku

Tidak ada P1/P2 angka atau copy baru pada lingkup ini. Receipt merupakan uji
PostgreSQL sintetis existing; reviewer ini tidak menjalankan HTTP/browser,
Safari/WebKit atau hosted smoke. Frontend bootstrap yang sedang diperbaiki root
dan hasil browser final harus ditautkan secara terpisah pada kandidat rilis.

Ringkasan sumber secara eksplisit belum membuktikan race lama/baru disjointSKU,
receipt concurrency, closedperiod, dropped-response/forced deferred timing,
prefrontier salesreturn, rawconversion historical inverse bookNULL dan reversal
unknown-mapping multilot. Ini batas receipt tersebut, bukan klaim seluruh paket
belum mempunyai bukti dari reviewer lain. Integrator perlu mengaitkan bukti
yang relevan atau menahan skenario yang belum didukung sebelum promosi.

## SHA256 berkas yang diperiksa

| Berkas | SHA256 |
| --- | --- |
| LOT72-CREATE-6c41cdbdb4f3-v2.json | `39685dcd770b51fc28a740e14353a02831bf268ee89a05c44b07e14df8778391` |
| LOT72-CORRECTION-6c41cdbdb4f3.json | `e522a8331ae44795d55f4d1b77f86e3b4412e5447f5da862c9ab917e82387f7f` |
| LOT72-MULTI-ZERO-6c41cdbdb4f3-resume.json | `84cc917d88fd31e937199410b3dbab54e0328789601797380749f9851eef6105` |
| LOT72-AVG-ORACLE-6c41cdbdb4f3-v3.json | `31a7ffa96ad71bb54dc1acdebf015f2fda08eb4f0043ad59fa31e65850ee0d80` |
| LOT72-SELF-ORACLE-6c41cdbdb4f3.json | `2702b53b051baf92839efc0348d06c443ab03d0ba79b7aa0ec41e8b2ec6b9631` |
| LOT72-MICRO-ORACLE-6c41cdbdb4f3.json | `2e0b1c200c6ebb6619e45f5e36131a77e142d6826928e16fac4a93ccd2bb4a94` |
| LOT72-SOURCES-SUMMARY-6c41cdbdb4f3.md | `6cf5972231132d1fa1bfe27b6e4f3db853256a97ab6ed21f6eef3bf665a190b9` |
| frontend/src/lot-conversion/CostImpact.tsx | `1bf4ec438f5c8e3067472b3869aaad2713eed263082b43a6c1ad12a690a1ee40` |
| frontend/src/lot-conversion/LotAllocationEditor.tsx | `fa5f0df7054f2e9aff720cfdfb6f50eab42b5a8e57abbbfbb4ecce27ba7962e6` |
| frontend/src/components/money.ts | `fc683dd138567e27830884c8426e3c0a8d1b87ffe778495f5fb32565006f58b8` |
