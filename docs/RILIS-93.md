# Paket pembayaran bersama, Retur dan PPN/DP — kandidat93

Baseline aktif92 `28b1ab63b6a9a49bb23f8f06c3b7baa6eb0650be`, schema73. Kandidat memakai schema74 module `71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206`. Rilis belum dinyatakan aktif sebelum receipt Railway/readback.

## Perubahan

- Enam keluarga pembayaran memakai validasi replay bersama tanpa mengganti sumber saldo, writer kanonis, alokasi per item atau jurnal lama.
- Retur Pembelian mendukung sumber tagihan langsung dan unit Aset Tetap. Nilai buku/akumulasi dan penghentian jadwal tertaut atomik; kredit pemasok berbeda dari refund kas.
- Penjualan mendapat halaman Retur dengan daftar, detail, formulir, Ubah/Hapus/Duplikat sesuai status dan riwayat. Retur Pengiriman yang belum ditagih memakai kuota sumberfisik serta akun belumditagih, bukan piutang atau penjualan kedua.
- Pemeriksaan anggaran PPN/DP memakai graph atribusi/cakupan/alokasi/refund yang sudah ada.

## Bukti

Bukti9scope disegel di docs/qa/direct_return74/RELEASE74-PIN.json; rincian docs/QA-RETUR-PENGIRIMAN74-CHECKPOINT.md. Native genuineA/B/TLS, firstpositive dengan actualblockedconnection/replay/collision, saldo/jurnal/stok/PPN, dua urutan worker-retur, periode tertutup, install/rollback schema dan browserChromium1366/390 lulus. BuildLinuxARM release optimized final lulus. Bukti kode unchanged dipakai ulang; CI penuh tidak dijalankan. Required targetedchecks dan platform rollout dicatat pada receipt exact setelah berjalan.

Aturan fase dummy mengikuti rebuild/ATURAN-PENGEMBANGAN.md: tanpa rehearsalhistori/fullbackup tambahan, pemasangan tetap satu transaksi pada skema/targetexact. Resetdummy diizinkan bila perlu tetapi belum dilakukan.

## Cara mencoba setelah aktif

Penjualan → Retur untuk Pengiriman yang belum ditagih; buka detail untuk jejak versi/jurnal dan aksi yang sah. Pembelian → Tagihan/detail → Retur memakai sumber barang atau unit aset; refunddicatat sebagai kejadian kas terpisah. Pembayaran Biaya tetap per item.

## Batas

Safari/WebKit serta hosted setelahlogin belum diklaim. Status requestRetur404 tetapHOLD, belum ada cancel/closure baru. Pembatalan pajak eksternal, barang rusak/karantina dan pemulihan Ubah/Hapus retur aset yang telah menghentikan penyusutan masih ditahan secara eksplisit. Tidak ada integrasiPadiFlow, rewritecoreledger, transaksi nyata atau layananbaru. Sesudah rilis terverifikasi berhenti dahulu sesuai arahan pengguna.
