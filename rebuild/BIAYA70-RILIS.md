# Rilis70 — PPN Biaya Berulang dan daftar ponsel

**Aktif terverifikasi 7 Desember 2026**, aplikasi `7635d1d2f5673ec767269c6361afdff87936382d`, schema 0059. Web `fc602eb6-693b-442c-8432-1310d5c3aaa4` dan DB `acb81a8f-f21f-4266-b352-c55c28e4a7a0` SUCCESS. [Bukti ringkas](bukti-biaya70-rilis.json).

Biaya Berulang kini menyimpan PPN per item: identitas pajak stabil, termasuk/belum termasuk, masukan/beban, serta versi efektif pada tanggal jadwal. Perhitungan/posting memakai mesin Biaya kanonis. Pajak tidak tersedia menahan kejadian tanpa jurnal/dokumen setengah jadi; replay tidak menggandakan posting. Jadwal tetap bulanan, 1–120 bulan, Bayar Nanti. Metode umum terutang/nol yang sudah didukung; fitur ini tidak menetapkan tarif pajak legal atau memverifikasi Faktur Pajak.

Daftar biasa ponsel pada modul existing memakai kartu satu kolom dan halaman server yang ditambahkan saat scroll. Filter/urutan/identitas dan seluruh aksi asli tetap. Riwayat/laporan mempertahankan field debit–kredit, kuantitas, nilai dan saldo. Desktop memakai tabel serta pembatas lebar kolom yang dapat digulir. Form/kisi item dan matriks rekonsiliasi mempertahankan struktur aslinya. [Matriks cakupan](qa/biaya70/CAKUPAN-DAFTAR70.md).

Perbaikan terkait menutup pembaca nomor jurnal UUID/text, identitas jurnal+ordinal Kas & Bank, snapshot retur serta pager Kartu Stok, caption/kontras Buku Besar, nama akun Laba Rugi gelap dan pemenggalan kolom desktop Biaya/Berulang. Tidak ada mesin posting baru atau perubahan writer modul lain.

## Cara mencoba

1. Buka **Biaya → Biaya Berulang → Tambah**. Pilih PPN pada item yang memerlukan pajak dan lihat dampak sebelum Simpan. Tanggal jadwal menjadi dasar versi pajak dan jatuh tempo.
2. Di ponsel buka daftar Biaya, Penjualan, Pembelian, master atau laporan existing. Pilih ukuran10/20/50/100; gulir untuk halaman berikut. Ketuk kartu menuju detail. Filter, urutan dan konteks Kembali tetap.
3. Kartu Stok membedakan perubahan jumlah/nilai dan saldo akhir. Buku Besar tetap menyediakan Compact/Expanded dan rincian baris jurnal.

## Bukti

- 129 file unit terarah lokal lulus; deltaF satu warna laporan lulus 18 regresi. Exact GitHub [targeted](https://github.com/hadimulyautama/lajur/actions/runs/47751012121), [Pemesanan](https://github.com/hadimulyautama/lajur/actions/runs/47751012001), [Penawaran](https://github.com/hadimulyautama/lajur/actions/runs/47751012171), [Pengiriman](https://github.com/hadimulyautama/lajur/actions/runs/47751012123) SUCCESS. **CI penuh NOT RUN** sesuai arahan perrun; tidak ada skip/bypass.
- PostgreSQL18.7 sintetis: oracle, pembulatan,50/51 baris, hold/pemulihan/versi, replay/konkurensi/isolasi, privateRPC dan koreksi hasil historis. Browser finansial 13 pemeriksaan memakai3 pemasok dan PPN pada akun 1197 di luar Kas & Bank. Chromium pada 24 rute utama pada 360/390/1366 terang–gelap, detail/riwayat, append/Back/urut, gagal/stale/ulang dan tanpaJS. UI independen menutup P2 yang ditinjau. Keadaan kosong dipisahkan dari bukti berisi.
- Reader 59 / flag 0 diverifikasi sebelum operasi. Cadangan baru `4485230`byte SHA `ff3ead31e02e2ead05e989a5d3621f367901df33d810028dd96baf484ca02d91`, restore terkarantina 142 tabel / 4 sequence, registry 55→56, fakta lama dan sequence tetap; ACL lama dipertahankan dan delta metadata cocok golden. Cleanup UNFROZEN.
- Sesudah aktivasi: 212 hash berkas aplikasi web dan schema59 melalui registry publik, lima flag 1, enam heartbeat siap untuk3 mesin / 2 perusahaan. Health/login HTTPS 200; Biaya/Berulang/Akun/Kartu Stok signed-out 401. Tidak ada POST finansial hosted #70.

## Batas dan rollback

WebKit berhenti sebelum halaman/login sehingga belum diuji. Binding browser hosted melalui CUA timeout; UI sesudah login belum terverifikasi online. Bukti UI di atas berasal dari fixture sintetis. Satu preview kosong yang ditinggalkan mempunyai origin422 tanpa observasi respons browser selesai; rawSTOPPED tetap dan seluruh commit finansial sudah direkonsiliasi tanpa replay. Worker lintastanggal nyata, SLO Railway, PITR/lostvolume dan seluruh nilai ekstrem tidak diklaim. Ringkasan Laba Rugi desktop dengan angka fixture ekstrem masih dapat memenggal digit desimal; ini di luar perbaikan kartu/nama akun.

Rollback setelah migrasi minimalreader59 yang kompatibel, flag/runner0 dan drain. Jangan downgrade58 atau restore dump lama di atas transaksi baru. Dump tetap privat pada volume Beta; yang diterbitkan hanya metadata verifikasi.

Berikutnya: cek Cetak Biaya yang sudah ada, lalu tutup gap Pembelian berdasarkan registri Kledo. Neraca Saldo Tim 2, migrasi Tim 3, integrasi PadiFlow dan layanan lain tidak termasuk rilis ini.
