# Identitas jurnal dan peristiwa — schema0037

Baseline aplikasi: Buku Besar PR52 `d98249509fadd103bf98f33f3a68b2af0086093d`, schema0036. Kandidat penomoran dipisahkan; status rilis exact dicatat pada PR/receipt, bukan diasumsikan dari dokumen ini.

Setiap jurnal kanonis mempunyai satu identitas tersimpan `LJ-<mesin>-<tahun tanggal jurnal>-<urutan>`. Counter terpisah per perusahaan, mesin dan tahun. Nomor faktur/biaya/manual/transfer yang sudah ada tetap menjadi nomor dokumen asal. Nomor sumber eksternal dan kunci impor tetap harus terpisah ketika migrasi histori kelak diimplementasikan.

| Kode | Mesin/peristiwa |
|---|---|
| BT / BBT | Biaya terutang lama / pembayarannya |
| BY / BBY / HBY | Biaya multibaris / pembayaran / penghapusan beserta kaki pembalik |
| FJ / TFJ | Faktur Jasa / penerimaan |
| SA | Saldo Awal stok |
| PB / BPB | Tagihan Pembelian / pembayarannya |
| KP / FB | Konversi Produk / Faktur Barang |
| JU / JUB | Jurnal Manual / keluarga pelaksanaan Transaksi Berulang |
| LAMA | Sumber belum teridentifikasi melalui relasi yang sah; tidak diasumsikan jurnal manual |

Asal, pembalik dan pengganti mempunyai identitas berbeda. Metadata `peristiwa_id`, `kaki` dan `asal_jurnal` merekam hubungan yang dapat dibuktikan. Seluruh versi dan pembalik akar manual yang berasal dari pelaksanaan berulang tetap memakai JUB. Operasi tanpa jurnal—master, draf, transfer fisik tanpa dampak buku, atau konversi tanpa jurnal—tidak mendapat nomor jurnal buatan; nomor dokumennya tetap mengikuti modul.

Penomoran dilakukan melalui antrean constraint deferred pada transaksi yang sama dengan posting, setelah header sumber lengkap. `posting_draf` mempertahankan signature/OID/ACL dan menggunakan inti0016 yang disalin persis; wrapper pelaksanaan berulang juga mencakup replay seluruh keluarga akar. Classifier memakai24 relasi tetap, bukan keterangan, UUID, flag klien atau tebakan nomor induk. Binding yang sudah tersimpan tidak boleh diganti. Replay tidak mengalokasikan nomor lain. Kegagalan commit membatalkan jurnal, header/receipt, nomor dan counter bersama. Tidak ada janji nomor tanpa celah.

GET hanya membaca satu batch metadata. Jurnal Umum tetap empat kolom; nomor dokumen dan nomor jurnal ditampilkan terpisah dalam kolom Nomor. Buku Besar dan detail mempertahankan akses ke sumber. Riwayat pembayaran menampilkan nomor peristiwa yang benar, bukan memakai nomor faktur induk sebagai nomor pembayaran.

Backfill memberi nomor sekarang dengan penanda `backfill` dan waktu alokasi sekarang; tahun mengikuti tanggal jurnal. Ini tidak merekonstruksi nomor historis yang tidak pernah ada. Urutan backfill deterministik perusahaan/tanggal/waktu posting/ID. Installer memverifikasi prasyarat004–036, katalog, hak, cakupan seluruh jurnal dan antrean kosong. Nomor dan jurnal asal tidak diubah pada pemasangan ulang.

Bukti awal:691 backfill pada88 tabel fixture, rollback menjaga seluruh88 tabel dan3sequence; pemasangan menjaga87 tabel selain registry migrasi. Oracle independen membaca711 jurnal dan16 pembalik dengan hasil saldo exact;14/24 cabang ada pada snapshot awal itu. Kasus tambahan backend dan browser menutup cabang pembayaran/penghapusan secara terpisah; jangan menyamakan review source dengan uji transaksi. Pergantian2026→2027, backdate2026, periode tertutup, failed recurring, BT/BBT, koreksiSA, serta BPB bayar/hapus memiliki receipt terarah tersendiri.

Operator cadangan/pemulihan memakai namespace dan nonce baru khusus0037, bukan menjalankan ulang operasi0036. Latihan sintetis21,138detik memverifikasi backup internal, restore karantina, migrasi, replay installer dan rescue tanpa menimpa sumber. Angka tersebut bukan waktu Railway atau jaminan skala lain.

Promosi: reader37 flag0 pada0036 → drain reader52/runner → preflight/cadangan/pemulihan → installer37 → readback/health → aktivasi. Sesudah0037, rollback minimum adalah reader37 kompatibel dengan flag tampilan0, mempertahankan schema/registry; binary52 lama tidak cocok dengan fingerprint wrapper baru. CI penuh tetap menunggu perintah eksplisit; hanya tes terarah dan QA yang relevan dijalankan.
