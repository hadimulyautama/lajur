# QA independen browser finansial pemasok 0071

PASS untuk cakupan terarah pada runtime fixture asli, bukan mock atau Beta.

- Runtime source SHA256: `b5db03d610b016f4178e6209eb7ce9d77d49f3d1dedc43fbc3972f20aa08c9a8`; schema finansial `bcf0c53f266d476552f73780597610da6ecec0a29e2392bcecb34356578f924a`.
- Database disposabel: `lajur_supplier71_http_bcf0c53f266d`. Network none, worker mati, TLS verify-full. Pembacaan saldo memakai role aplikasi A/B asli dan transaksi READ ONLY; tanpa owner/SET ROLE/GRANT.
- Browser: Chromium 151.0.7922.34; viewport 1366×900 dan 390×844.

| Kasus | Status | Bukti |
|---|---|---|
| Batal form refund terisi tanpa mutasi | PASS kedua lebar | snapshot before/after_cancel dalam receipt financial |
| Refund DP barang Rp1.000 → Ubah Rp800 + pindah rekening → Hapus QA | PASS kedua lebar | financial-1366 + resume1; financial-390 |
| Bayar dua tagihan aset Rp1.000 masing-masing → koreksi alokasi Rp500/Rp1.000 → pindah rekening → Hapus parent QA | PASS kedua lebar | bulk-1366; financial-390 |
| Sisa DP/AP, GL, histori dan jurnal seimbang | PASS | final JSON dan receipt per langkah |
| B mencoba detail dua dokumen A | PASS API404, tanpa aksi Ubah/Hapus | tenant-b-390 |
| Daftar/detail tanpa overflow halaman | PASS 1366/390 | layout-readonly-* |
| Hosted, WebKit/Safari, refund DP aset via browser | BELUM DIUJI | tidak diklaim |
| Replay/concurrency, cutoff dan recovery respons tak pasti via browser | BELUM DIUJI | gunakan bukti terpisah pemilik bila ada |

Empat parent QA baru dibalik melalui UI milik sendiri; fakta audit dipertahankan. 14 command unik, seluruhnya ACK201. Jurnal 72→92 (20 jurnal audit baru seimbang), saldo GL akhir sama baseline; sumber DP/tagihan tidak diubah atau dihapus. Sisa tagihan setelah pembalikan kembali, stok/register aset tetap; tenant B tidak berubah. Semua browser/proxy milik QA ditutup.

P2 untuk keputusan integrator: nomor DP pada picker `UMP-2026-000001` berubah menjadi `PB-2026-000007` setelah preview. Event DP tetap sama dan saldo benar, tetapi identitas yang terlihat kurang konsisten. Bukti discovery receipt dan screenshot refund-create-before. QA tidak memperbaiki aplikasi.

Dua penghentian harness terdokumentasi: status 201 semula diasersi200 setelah refund berhasil; dilanjutkan lewat receipt dokumen sama tanpa POST ulang. Sesudah pembalikan refund, read detail semula memakai per_page100 dan ditolak sesuai kontrak20; diperbaiki hanya helper QA. Discovery awal juga tidak mengosongkan popup sebelum berpindah field; belum ada command finansial.

Rujukan mesin: [qa-independent-financial-final.json](qa-independent-financial-final.json). Semua screenshot dan rpc.jsonl ada pada direktori qa-independent-*; auth/cookie/password tidak disalin ke laporan.
