# QA independen ringan — Pengiriman → form Tagihan56

Status: **PASS6 di tingkat source function + DTO sintetis**, bukan native PostgreSQL/HTTP/browser/hosted GO. Tidak ada fixture, GRANT, perubahan identity/role, instalasi, CI penuh, Beta atau source aplikasi yang diubah.

Perintah: `python3 -B rebuild/qa/penjualan47/test_shipments_form56_qa.py`. Enam tes selesai OK pada6Desember2026. Script memuat fungsi source asli `_uuid`, `values_from_shipments`, `_blank`, `_duplicate`, `initial`; memakai domain/form komersial pure asli dan satu transport sintetis `rincian_sumber_tagihan53`. Import web/DB opsional sengaja tidak dijalankan karena interpreter host tidak mempunyai psycopg. Ini bukan bukti import/integrasi aplikasi.

| Kasus tambahan, belum dicakup tes builder yang hanya di-mock | Bukti PASS |
|---|---|
| Versi sumber dan sisa kuantitas | UUID versi SJ dipakai, bukan rootSJ; sisa0,000001 dan2,5 tetap teks tepat, tidak lewat float. Item baru dipasangkan dengan sumber dan akun4100 yang benar. Master produk/revisi/satuan mengikuti DTO source. |
| Pajak penyerahan aktual | Versi PPN dari `snapshot.pajak47.pajak.versi_id` dipakai walaupun berbeda dari estimasi pesanan. Tanggal/kejadian pajak baru tetap kosong; canonical remaining neto/PPN tetap di source details, bukan menjadi input browser yang dipercaya. |
| Legacy tanpa snapshot pajak | Versi pajak estimasi pesanan dikosongkan untuk SJ lama tanpa snapshot; sumber modern lain tetap memakai versi aktualnya. |
| Identitas dan data sumber | Form baru memperoleh root/request/item UUID baru, revisi0, modebuat, fingerprint kosong, DP kosong; nomor/status/pembayaran/jurnal lama tidak masuk raw form. Company/CSRF mengikuti sesi saat ini. Membentuk dua form tidak mengubah DTO atau memanggil writer; transport hanya satu operasi baca per form. |
| Tanggal | Tagihan tidak diisi mendahului SJ masa depan. Jatuh tempo sumber yang sudah lewat dikosongkan agar tidak diam-diam menghasilkan tanggal tidak sah. |
| Sumber berulang | UUID sama dengan ejaan huruf besar/kecil ditolak sebelum transport/API dipanggil. |

Catatan semantik: diskon nominal sumber tetap disalin sebagai kesepakatan sumber. SQL48 memakai sisa neto/PPN canonical saat harga/diskon/versi tidak berubah; jangan memproratakan angka itu di klien lalu menganggapnya kesepakatan baru. Tes ini tidak menggantikan pembuktian perhitungan/carry pada SQL.

## Bukti existing yang dirujuk, tidak diulang

- `test_tagihan47_tampilan.py`: linked form roundtrip source/account/DP; Batal berupa link; render tidak memutasi values; gate fingerprint serta kondisi hasil belum pasti.
- `test_tagihan47_detail.py`: kreditA tidak melunasi piutangB, histori/current/deleted tanpa aksi mutatif yang tidak sah, pembayaran/DP terpisah, penomoran jurnal tidak dibuat dari nomor faktur, dan render tidak mengubah DTO.
- `test_tagihan47_aksi_web.py`: sourceGET memakai builder yang benar tanpa writer, sumber berulang/parameter tak dikenal ditolak, konfirmasi Hapus/Batal dan detail historis.

Tes existing tersebut sudah mempunyai bukti owner pada delta yang dilaporkan; laporan ini hanya merujuk cakupan dan tidak menghitungnya sebagai run QA baru. Tidak ada klaim telah klikBatal atau melakukan entry/Edit/Hapus di browser dari enam tes ini.

## Batas yang tetap terbuka

Kuota/saldo sumber aktual di PostgreSQL, versi yang berubah setelah GET, canonical PPN/rounding/DP composition, transaksi/fault/concurrency melalui facade56 yang mendapat hak sah, import aplikasi penuh, serta browser HP/desktop dan Beta tetap memerlukan bukti tersendiri. Tidak ditemukan P1 source baru pada builder yang diperiksa.

Pin source yang diperiksa: builder `tagihan47_read.py` SHA256 `f56b49e8984b15410fccd36de0c0857a5d751c5e23de2e6e69bcd59f791cd5bd`; form `b3e1a3c3964def7ee095e16e5fee7611dcdc4a781c7e7760afad6d5673100bdb`; detail `d1e99943f341d7febeee85371fdaf7ecf90376eab2d4afbd9331aa919c34d39a`; editor `9ad1ce771f66a7a33d1cd4c0d1b9c75f34c299941476def54b5d9f1ec54a841f`; runner QA `036294580f78aba87fee2341f72d23229569fdbe42a9579a236e9c6de2e4ede8`.
