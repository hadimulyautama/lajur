# Lot72 — QA sumber publik terpisah

Pemilik fixture/QA sumber: subagen `lot_contract72`; pemilik integrasi/rilis: root.
Hasil: **PASS untuk cakupan tabel di bawah, bukan persetujuan promosi seluruh paket**.

- Source assembled: `6c41cdbdb4f33681a77713bc8cce4cb865c609a2fed5b1146c0ec9461d403698`.
- DB baru: `lajur_lot72_sources_6c41cdbdb4f3`, container existing `541a94ed…`, network none,
  TLS verify-full. Tidak memakai atau mengubah DB default root/AVG/financial/Beta.
- Arsip pre72: SHA256 `0d48b6b22f7b45a421ba7b5a80c183d43a6cc7d0d99cb8e914f3f689cd05f28c`,
  3.604.685 byte, restore 2,134 detik. Satu opening historis dibuat secara sah
  oleh public writer A sebelum instalasi72, bukan canonical INSERT/ordinal palsu.
- App writes hanya genuine principal A; negatif tenant menggunakan genuine B.
  Operator hanya restore/install resmi dan observer tabel READ ONLY. Tidak ada
  private GRANT, identitas aplikasi pengganti, triggeroff, SQLsource edit atau reseal.
- Kapasitas awal container0,46% CPU/483,4MiB dari1,25GiB; disk80GiB. Bukan benchmark.

## Cakupan aktual

| Receipt `LOT72-SOURCES-…-6c41cdbdb4f3.json` | Bukti PASS |
| --- | --- |
| OPENING-SALE | Opening known; koreksi inverse+replacement ordinal0; public reader baseline historis opNULL; sale31 dan exact replay tanpa delta. |
| RECEIVING-RETURN | PO65 tidak posting. Dua raw baris SKU sama tetap dua incominglot. Penerimaan60+1karung=1525kg; master25→20; penerimaan40+1 tetap1025kg memakai PO snapshot25. Replay receipt identik. Invoice69 tidak mengubah stock/aux. Retur69 create/replay→update1ke2karung→delete; qty kembali ke setelah billing. |
| SHIPMENT | Order44 tidak posting. Shipment46 create60→Ubah50→Hapus memulihkan2500kg; lalu60+40 dan replayA. Invoice56 dari shipmentA tidak menambah stock/lot. |
| PHYSICAL-RETURN | Directphysical51 create4→Ubah3→Hapus memulihkan10kg. Invoicebaru6 memakai A5+B1. Retur2 lalu4 masing-masing membentuk lot actualreturn baru bookactual/opNULL, unknown_mapping true; tidak memulihkan lotasal tertentu atau doubleclaim. |
| EXACT-HISTORICAL | Legacy31 tracked singlelot retur1 memulihkan lotasal tepat/op100000 tanpa lotbaru; Hapusretur memulihkan physical balances exact. Opening original sah pra72 dikoreksi: historical_inverse asal_idNULL, original leg actual, baselineunidentified−2/opNULL. |
| NEGATIVE-CONTROLS | Penerimaan melebihi sisa ditolak; tenantB baca/tulis companyA ditolak; direct private resolver ditolak. Seluruh penolakan tidak mengubah facts.72 jurnal/lini asli tetap exact. |

Pada setiap committed checkpoint: full auxiliary quantity per warehouse/SKU sama
dengan genuineA canonical stock, queue0. Seluruh104 jurnal akhir seimbang.
Final31 auxevents/13 lots/34 rows, active sessions DB sumber0. DB dan receipt
dipertahankan untuk root, tidak dihapus/reset. Script one-shot bukan runner aman
untuk dijalankan ulang; resume hanya dari receipt/intent yang diidentifikasi.

Kontrol histori:72 jurnal asli tetap SHA MD5 `2070fbc2968e04f2e80660ed6dc0bb48`,
baris `f29877cc4a090c57e1b6e5d8bd24545e` sesuai arsip. Penentuan subset memakai
timestamp jurnal sebelum opening pertama yang baru dibuat, jumlah72 diverifikasi.
Nilai0 view stock dari operator tanpa konteks **bukan** klaim histori kosong:
genuineA stock digunakan untuk parity;12 event baseline neto0 tetap dipertahankan.

## Batas dan gangguan fixture yang sudah ditutup

Tidak ditemukan bug aplikasi/SQL baru pada cakupan ini. Beberapa setup/ekspektasi
harness sempat berhenti dan diperbaiki tanpa replay write sukses: SELECT private
policy oleh aplikasi ditolak sesuai desain; query metadata memakai kolom lama;
sale31 preview menolak dueNULL lalu akun1201 tanpa parent; pembuatan anak1202
di bawah1200 berjurnal ditolak sah; assertion pesan tenant peka huruf besar.
Receipt memuat intent/readback/resume masing-masing. Tidak ada guard dilonggarkan.

Shipment memakai1200 existing untuk kontrol belum ditagih dan kontrol invoice
yang sama karena akun1200 sudah berjurnal sebelum fixture shipment; **beda akun
reklasifikasi** tidak diuji di sini. GRNI2199 bukan2200 pajak; kredit pemasok1401
dan master lain dibuat hanya lewat public master APIs.

Belum diuji oleh receipt ini: race lama/baru disjointSKU, receipt concurrency,
closedperiod, dropped-response/forced deferred timing, prefrontier salesreturn,
rawconversion historical inverse bookNULL, reversal unknown-mapping multilot,
browser/HTTP/hosted. Transfer dan multihasil/zero yang root sudah buktikan tidak
diulang. Tidak ada CI penuh, benchmark, push, deploy, hosted write atau klaim Safari.

## SHA256 receipt

| Sufiks | SHA256 |
| --- | --- |
| OPENING-SALE | `9bb3f8a866ba87000729fa8edf66b2aacdb285eb982c0e10ac8cf103412cf04b` |
| RECEIVING-RETURN | `d4a2a04327d5b79c738c6ac29d7b9af46de52b837a2440562f3840470e56e567` |
| SHIPMENT | `b74400408c4a0b330a9c325091edb44abe75ba3467ae20d7f38e8fac7eec6839` |
| PHYSICAL-RETURN | `d9a234041b4308c2991f259c648b18af2e36ec2e054c5a1cd4ef09df54fed0ad` |
| EXACT-HISTORICAL | `15d238c36f3f376671c318a9623795ffdbee282bcb5ebc1f32c311958e12c5a8` |
| NEGATIVE-CONTROLS | `306e12db3533b01071289666c3de3e925100205c387a39a23ff8dfdc98bf9ed0` |
