# QA independen refund — frozen probe11

Tanggal: 6 Desember 2026. Penguji: `qa_penjualan_utuh`, terpisah dari implementasi dan deploy.

Lingkungan: PostgreSQL 18.7 native ARM64 image `14599cc88040`, satu fixture sementara per sesi, network none, tanpa port, koneksi Unix socket, shared_buffers 32 MB, max_connections 20. Data dan akun sintetis. EXECUTE API diberi hanya pada fixture; ini bukan bukti GRANT/startup aplikasi atau TLS. Tidak ada CI penuh/Beta/data nyata.

Source immutable: `lajur-penjualan-utuh-runtime/probe11-source`, manifest `PROBE11-SOURCE-MANIFEST.json`, SHA256 manifest `b451f1d7e097af28819b747a732ba05da3b660ce525a3dee4bd624b94535e23b`. SQL49 `71e31a657156f1cf96bea0b8cbcf88088d6a0b43c8623fe34ee0ec62ac654230`, SQL55 `5b2725d2228d6de5c0095c080c98541270d0846f7d49b2087ff358eb3c331b23`. Seluruh SHA source dan hash `pg_get_functiondef` runtime ada pada receipt JSON, bukan disimpulkan dari HEAD yang bergerak.

## PASS native parsial — 15 checkpoint

Receipt: `lajur-penjualan-utuh-runtime/qa47/14c4a8b49bcf/{attempt,report}.json`, `stdout.log`, `stderr.log`.

| Kasus baru | Hasil terukur |
|---|---|
| Bayar penuh 100, retur 20, refund 7 lalu 13 | Kredit 20→13→0; debit/kredit refund hanya kas dan kredit pelanggan. |
| Replay tiap refund | ID event sama, digest seluruh row bisnis tidak berubah. |
| Same key, payload berubah | P0003; tidak ada perubahan row bisnis. |
| Dua akar retur A kredit30/B kredit20, refund40 dari A | Ditolak22023/P0003/23514 yang diterima oracle; sumber B tidak dipinjam. A habis juga tidak dapat memakai B. SQLstate dan pesan aktual ada di JSON. |
| Dua refund13 distinct key bersamaan dari kredit20 | Satu commit, satu ditolak; kredit tersisa7. |
| Same key concurrent refund7 | Dua pemanggil menerima event sama, hanya satu posting. |
| Periode ditutup setelah pratinjau | Save ditolak, digest bisnis sebelum/sesudah identik. |
| Tenant A/B memakai UUID faktur sama | Kredit A13 dan B20 tetap terpisah; B tidak dapat memakai sumber/fingerprint A; RLS tak menampilkan row A. |
| Fault AFTER INSERT baris jurnal | Error sintetis memaksa rollback; digest137 tabel bisnis (kecuali periode yang dikendalikan fixture) identik. Retry key yang sama sesudah fault dilepas sukses. |
| Ubah rekening/Hapus refund7 ketika refund13 lebih akhir masih aktif | Sah untuk sumber retur; kredit7 kembali setelah Hapus, refund13 dipertahankan, jurnal faktur asli dan GL persediaan/HPP identik. Ini bukan bukti aturan later-handover untuk DP. |

Istilah stok/HPP pada sesi ini terbatas pada GL akun persediaan/HPP dan jurnal faktur asli. Hash stok fisik, lapisan biaya, dan seluruh jurnal sumber diperkuat pada suplemen ber-PPN berikut; jangan mengangkat cakupan sesi ini menjadi semua bukti tersebut.

## FAIL terkonfirmasi — nominal refund desimal

Receipt: `lajur-penjualan-utuh-runtime/qa47/46d96eb39bf7/{attempt,report}.json`, `stdout.log`, `stderr.log`.

Reproduksi pada API yang nantinya dipanggil form: buat faktur net100 + pajak sintetis11% =111; terima111; retur0,2 barang dengan dokumen retur pajak sintetis lengkap menghasilkan kredit22,20; simpan refund7 sukses; pratinjau refund15,2 sukses; Simpan gagal22P02 `invalid input syntax for type bigint: "1520.0"`.

Sumber: `simpan_refund47`, INSERT `refund_penjualan47`, cast `(snap->>'neto_minor')::bigint` dan cast sejenis. Plan `numeric jumlah*100` mempertahankan skala JSON1520.0 yang integral secara matematis tetapi bukan literal teks bigint. Parser mengizinkan nominal dua desimal, sehingga ini kegagalan source writer terhadap input sah, bukan kegagalan fixture. Pemilik implementasi dan backend sudah menerima temuan. QA tidak mengubah SQL bisnis.

Suplemen berhenti pada kegagalan ini. Klaim berikut **belum lulus**: refund desimal, seluruh rangkaian ber-PPN, koreksi/Hapus refund ber-PPN, hash stok fisik/lapisan biaya/jurnal asal sesudah seluruh rangkaian. Assertion sesudah refund7 memang lewat sebelum kegagalan, tetapi belum menjadi penerimaan seluruh alur.

## Pembersihan dan batas rilis

Kedua attempt menyatakan `fixture_removed=true`, `cleanup_verified_absent=true`, sesuai inspect hanya container berlabel milik QA sendiri. Tidak ada fixture yang ditinggal. Tidak ada transaksi hosted.

Status paket: **bukan GO**. Menunggu perbaikan sumber dan uji regresi desimal exact; DP/later-handover, QA browser HP/desktop termasuk Batal, ACL/startup successor, serta gerbang Sales lain tetap terpisah dan belum dinyatakan lulus oleh laporan ini.
