# Kontrak domain paket gabungan — belum diterapkan di Beta

Review ini meneruskan peta dan kode yang sudah ada. Akuntansi diperiksa oleh
`accounting_direct_return74`, pajak oleh `tax_direct_return74`, dan Finance
secara terpisah oleh `finance_shared_core74`. Rancangan berikut disetujui untuk
pengujian internal; bukan bukti implementasi atau kebijakan perusahaan yang
sudah diterapkan. Angka contoh bersifat sintetis. Tarif dan akun tidak dihardcode.

## Retur pengiriman yang belum ditagih

Pengiriman46/54 sudah mencatat pendapatan, piutang belum ditagih, stok keluar,
dan HPP. Tagihan48 kemudian mereklasifikasi piutang tanpa gerakan stok kedua.
Retur memakai tanggal barang benar-benar diterima kembali, gudang tujuan,
jumlah, kondisi, bukti dan snapshot pengiriman aktif. Jangan membuat tagihan
fiktif atau mengembalikan kas otomatis.

Contoh: pengiriman 30 November sebanyak 10 kg, pendapatan Rp200.000 dan HPP
Rp130.000. Pada 10 Desember, 4 kg barang layak jual dikembalikan.

| Dampak retur | Debit | Kredit |
|---|---:|---:|
| Pengurang pendapatan | Rp80.000 | — |
| Piutang belum ditagih | — | Rp80.000 |
| Persediaan gudang penerima | Rp52.000 | — |
| HPP | — | Rp52.000 |

November tetap memuat pengiriman asal; Desember memuat retur. Penagihan
berikutnya maksimal 6 kg/Rp120.000, tanpa stok atau HPP kedua. Retur tidak
menghapus riwayat pernah dikirim dan tidak menjanjikan pengiriman pengganti.
Retur dan penagihan serentak harus memakai kapasitas sumber di bawah lock yang
sama. Bagian yang sudah ditagih memerlukan atribusi eksplisit, bukan diperlakukan
sebagai seluruh sumber belum ditagih. Kondisi barang yang belum didukung ditahan.

Pengiriman54 mengkredit hanya PPN tambahan di luar PPN yang sudah timbul dari
DP. Retur harus menelusuri total PPN sumber, cakupan DP dan bukti koreksi pajak.
Membalik jurnal pengiriman saja tidak cukup. DP yang belum dialokasikan tetap
kewajiban sampai ada kejadian penyelesaian yang sah; cakupan tidak dilepas dua kali.

## Retur aktual unit aset

Input mengacu pada identitas unit dan pengakuan sumber, tanggal penyerahan
kembali, persetujuan pemasok, kredit yang benar-benar disetujui, dan bukti pajak.
Snapshot membekukan biaya, akumulasi, nilai buku, penyelesaian sumber dan ordinal.
Identitas serta jurnal perolehan/penyusutan lama tetap dapat ditelusuri.

Jadwal berhenti efektif pada tanggal pelepasan, atomik dengan retur, memakai
acquisition lock yang sama dengan worker63. Contoh 10 Desember: biaya Rp100 juta,
dua penyusutan sah 20 Oktober/20 November masing-masing Rp1 juta, akumulasi
Rp2 juta, nilai buku Rp98 juta. Kredit pemasok Rp98 juta menghasilkan:

| Dampak | Debit | Kredit |
|---|---:|---:|
| Kredit kepada pemasok | Rp98 juta | — |
| Akumulasi penyusutan | Rp2 juta | — |
| Aset | — | Rp100 juta |

Jurnal lama tetap. Tidak ada penyusutan 20 Desember. Bila kredit hanya Rp95 juta,
rugi Rp3 juta memerlukan pemetaan akun yang sah; jangan membalik beban susut lama.
Refund aktual Rp40 juta kemudian hanya Dr kas/Cr kredit pemasok; sisa kredit
Rp55 juta. Utang, DP dan pembayaran asal tidak berubah otomatis.

Retur yang sudah mempunyai refund atau dampak penghentian permanen mempunyai
dependensi. Jangan menjanjikan koreksi atau restart jadwal tanpa model yang benar.
Untuk aset berpajak, snapshot unit dan dokumen fiskal harus dinilai terpisah dari
nilai kredit komersial; angka contoh tanpa PPN bukan izin menebak perlakuan pajaknya.

## Rekaman pajak sumber bersama

Setiap kejadian menyimpan perusahaan, jenis/root/versi/baris sumber, relasi
DP–tagihan–retur/refund, neto/PPN/bruto, dasar pengenaan, versi pajak, akun serta
perlakuan buku. Simpan nomor/tanggal faktur DP, pelunasan, pengganti, pembatalan
atau nota retur; tanggal kas, kejadian bisnis dan dokumen pajak tetap terpisah.

Status eksternal merupakan pernyataan operator dengan bukti, aktor dan waktu;
bukan persetujuan DJP otomatis. Status fiskal dikreditkan/belum dikreditkan berbeda
dari akun PPN terpisah/dikapitalisasi. Status menunggu pembatalan tidak dianggap
pembatalan selesai. Rujukan resmi:

- [Status waiting](https://pajak.go.id/id/coretaxpedia/status-waiting-for-amendment-cancellation)
- [Faktur uang muka dan pelunasan](https://www.pajak.go.id/id/coretaxpedia/faktur-pajak-uang-muka-dan-pelunasan)
- [Retur barang](https://www.pajak.go.id/id/coretaxpedia/retur-barang)

Jangan menghitung ulang fakta sumber memakai tarif master sekarang. Refund kas
sendiri tidak menghitung PPN atau menggerakkan stok kedua kali.

## Finance: budget kas dan nilai buku DP berbeda

Gunakan G untuk bruto, N untuk neto, dan V untuk PPN. Contoh berikut memakai
satuan nominal sintetis; bukan penetapan tarif. Untuk DP G333=N300+V33:

| Kejadian | Debit | Kredit |
|---|---|---|
| Bayar DP | DP300 + PPN Masukan33 | Kas333 |
| Tagihan N1000/V110, cakupan DP V33 | Aset1000 + PPN Masukan77 + DP33 | Utang1110 |
| Alokasi DP333 | Utang333 | DP333 |

Hasil: PPN Masukan110, DP0 dan utang777. Ini arah cermin pola Penjualan54 yang
telah ditinjau Finance untuk QA. Cakupan pajak dipakai saat tagihan diakui,
terpisah dari waktu alokasi kas. Jangan memakai asumsi lama bahwa saldo akun DP
selalu sama dengan budget kas yang tersisa.

Tanpa refund yang mendahului koreksi pajak, invariant-nya:

`nilai buku DP + PPN DP belum tercakup/belum dibatalkan = sisa budget kas DP`

| Keadaan | DP buku | PPN belum tercakup | Budget DP | Utang |
|---|---:|---:|---:|---:|
| Sesudah DP | 300 | 33 | 333 | 0 |
| Tagihan penuh; alokasi ditunda | 333 | 0 | 333 | 1110 |
| Tagihan penuh; baru alokasi200 | 133 | 0 | 133 | 910 |
| Tagihan parsial111; cakupan11; alokasi111 | 200 | 22 | 222 | 0 |

Pada keadaan terakhir, PPN33 terdiri dari11 pada barang yang sudah ditagih dan22
pada DP tersisa. Setelah tagihan penuh dan alokasi200, refund133 tidak membalik
PPN lagi. Setelah tagihan parsial111, refund222 dengan koreksi pajak sah lebih
dahulu adalah DrDP22/CrPPN Masukan22, lalu DrKas222/CrDP222.

Jika kas pemasok diterima lebih dahulu: DrKas222/CrDP200 dan Cr kewajiban
penyelesaian pajak22; saat koreksi sah, Dr penampung22/CrPPN Masukan22.
Pemetaan akun penampung tidak ditetapkan otomatis. Pemilih akun existing dapat
meminta akun transaksi yang sah secara bersyarat. Jika belum tersedia, tahan
kasus dengan alasan jelas dan jangan memalsukan tanggal pajak.

Untuk pelanggan, DP333 awalnya DrKas333/CrDP300 dan CrPPN Keluaran33. Pembatalan
pajak sah: DrPPN Keluaran33/CrDP33; refund kas: DrDP333/CrKas333. Jika refund kas
lebih dahulu, diperlukan aset penyelesaian pajak yang sah, kemudian DrPPN
Keluaran/Cr aset penampung saat koreksi diselesaikan. Kedua kejadian tertaut;
tanggal serta batas nominalnya tetap, tanpa pembalikan PPN ganda.

DP lama65/70/71 tetap pada kontrak tanpa PPN. Jangan merekonstruksi pajak lama
dari tarif sekarang. Versi baru perlu komponen G/N/V, cakupan dan koreksi yang
immutable, berikut rekonsiliasinya. DP yang sudah habis dialokasikan tidak boleh
direfund lagi; pengembalian barang/aset memakai kredit retur tersendiri.

## Gerbang yang belum selesai

Uji tagihan penuh/parsial, alokasi tertunda/sebagian, kedua urutan kas–pajak,
refund sebelum/sesudah cakupan, status dokumen eksternal, cutoff, dua perusahaan,
retry, konkurensi, rollback di tengah transaksi, serta rebuild dan jurnal/saldo.
Alur aplikasi HP/desktop tetap wajib. Uji skema bukan penggantinya.

Paket belum dipush atau dirilis. Tidak ada CI penuh, data nyata, integrasi
PadiFlow, atau promosi parsial dari rancangan ini.
