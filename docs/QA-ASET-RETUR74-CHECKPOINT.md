# Checkpoint adaptor retur aset — 10 Desember 2026

Status: **kandidat lokal, belum push atau deploy**. Ini bagian dari satu paket pembayaran bersama, retur, dan PPN/DP; tidak ada promosi parsial. Baseline Beta tetap fondasi #92 pada 28b1ab6/schema0073. CI penuh tidak dijalankan.

## Izin dan pemulihan alias telah selesai

Koreksi alias privat `_bukti_retur_aset74` sebelumnya ditolak review otomatis. Setelah pengguna menyatakan “saya ijinkan”, operator resmi berhasil menerapkan tepat koreksi `SELECT x.value FROM jsonb_array_elements(items)x` pada fixture sintetis milik run. Receipt ASSET74-HELPER-ALIAS-APPLY menyatakan PASS; hash body berubah dari 9a67bb930da549a24961848079af30647afea43c8889b7522fa8a86a1163a160 menjadi d84d241d515647ef09e7912d47832131b0a24b793eb1ede050da08789002641f. Tidak ada GRANT, perubahan identitas atau transaksi finansial dari pemasangan helper tersebut. Gerbang izin alias bukan lagi hambatan.

## Bukti aktual yang tersedia

- Façade SQL resmi dengan login tenant asli: retur satu unit lalu seluruh unit, replay, refund sebagian, Ubah referensi dan Hapus retur yang tidak mempunyai dependensi lulus. Retur dengan refund menahan Ubah/Hapus. Enam jurnal baru seimbang; jumlah/ordinal stok tidak berubah. ACK dan penolakan terdahulu tetap disimpan, tidak diulang untuk memperoleh bukti baru.
- Aktivasi jadwal melalui API SQL resmi, lalu retur atomik: jadwal dihentikan dalam transaksi yang sama, replay tidak menambah jurnal, aktivasi baru ditolak. Skenario ini belum memiliki jurnal penyusutan historis. Pemanggilan worker oleh manusia memang ditolak, **bukan bukti worker Sistem**.
- View baca publik `retur_aset_efektif74` dibatasi perusahaan dan SELECT A/B saja. Dua tenant asli melalui TLS verify-full lulus: A melihat dua retur efektif; B tidak melihatnya; sumber asing ditolak dan helper/tabel unit privat tetap ditolak. Tambahan sumber aset, pemilih akun laba dan metadata identitas unit lewat reader resmi lulus tanpa perubahan jurnal.
- DTO Rust, OpenAPI dan tipe TypeScript kini mengakui sumber asset_invoice, treatment kapitalisasi, gudang/tanggal penerimaan nullable dan identitas unit. Tidak mengisi gudang palsu. Form memakai unit utuh, konfirmasi kredit sesuai nilai unit, referensi dan akun laba yang sah bila diperlukan. Server tetap otoritas biaya/nilai buku.
- Tes frontend terarah 19 PASS (mocked HTTP, bukan browser/PG); TypeScript noEmit PASS. Tes Rust delta purchasing terbaru 24 PASS, 88 tidak dijalankan; 102 business tests sebelumnya dipakai hanya untuk bagian yang tetap cocok. Kontainer compiler selesai d55f49a2c9d649fb2fcdd67f5a559c1b43c3b1a5d6555a320a94ebc293c5016e telah dihapus setelah hash log diverifikasi; bukti tetap disimpan.
- Proyeksi register mempertahankan nilai perolehan dan akumulasi historis; nilai buku aktif nol hanya jika sumber/biaya/akumulasi/nilai buku pelepasan cocok. Duplikasi atau ketidakcocokan menahan nilai. Label netral “Diretur”, filter Siap digunakan mengecualikan aset diretur tanpa mengubah tanggal historis, dan detail menautkan dokumen retur.
- Proyeksi: 10 tes delta PASS; 19 regresi backend62, 13 pembaca publik63 dan 27 UI62 PASS. Pembaca lama menggunakan mock kontrak skema lama, bukan melemahkan gate produksi. Probe genuine SQL + komponen proyeksi dua tenant PASS: A memilih 20 ID termasuk dua aset diretur, B dua ID tanpa retur; jumlah/filter dan jurnal tidak berubah. Ini belum membuktikan formal gate/HTTP/browser. Probe pertama memakai jendela 20 ID yang tidak memuat semua target; assertion target diperbaiki, bukti gagal tetap disimpan.
- Review QA independen belum menemukan P1 pada delta yang dibaca, tetapi belum menyetujui rilis. P2 harness ditutup: assertion privasi berjalan sebelum COMMIT; receipt PASS baru ditulis setelah semua assertion. SQL assertion baru juga lulus lewat login tenant asli dalam transaksi baca-saja.

## Batas yang sengaja tetap jelas

Retur aset saat ini hanya identitas unit nyata dari tagihan Pembelian Aset65, satu unit penuh dan kredit bruto sesuai snapshot sumber. Repricing, kredit komersial berbeda, atau pemulihan jadwal yang sudah dihentikan permanen belum didukung. Penghentian efektif/refund menjadi dependensi yang ditampilkan. Status dokumen fiskal operator bukan verifikasi DJP.

Fixture aktif mempunyai 30 unit aset pembelian dan tidak ada yang memiliki penyusutan historis. Auth map fixture hanya manusia A/B/identity, tanpa credential Sistem. Jangan menebak/reset password, mengubah clock, memanggil fungsi privat untuk melewati aktivasi, atau menganggap penolakan manusia membuktikan worker. Wrapper aktivasi63 memang menolak jadwal dengan jatuh tempo pertama sebelum hari aktivasi. Cari fixture historis sah atau gunakan bootstrap Sistem baru pada cluster sintetis baru lewat kontrak resmi; jangan mengubah fixture aktif/Beta untuk mengejar PASS.

## Gerbang paket yang masih terbuka

1. Proof aset dengan penyusutan historis/akumulasi positif dan nol nilai buku melalui data sah; genuine Sistem, race dengan retur, batas periode dan pencabutan keanggotaan.
2. HTTP/browser desktop dan HP melalui entry point sebenarnya, termasuk status/navigasi/register; tes komponen tidak menggantikannya.
3. Installer dan seal final74: wajib mencakup tabel unit, view/definisi/ACL serta seluruh helper/guard baru pada sync/async/health/System. Kehadiran inti74 saja bukan proof view exact. Missing view sekarang fail closed, bukan fallback nilai lama.
4. Retur Pengiriman belum ditagih, serta event/atribusi/coverage/cancellation/pending PPN–DP masih harus dituntaskan sebagai paket yang sama. Helper scalar pajak bukan implementasi event graph atau writer.
5. Integrasi exact, migrasi/rollback/cadangan-pemulihan, QA lintas modul dan gerbang resmi sebelum push/deploy satu Beta. Full CI hanya atas perintah eksplisit.

## Fixture dan kelanjutan

Run aktif operasi 8da542d3ee934669b805ab263425e65c, container 989a93bb01de7edfc9aeb99281eb2003da4375450f6d24b98bb4e0156f24b817, network-none/tmpfs/500MB/0,5CPU, masih dipakai QA. Status terakhir 85 jurnal, ordinal stok35. Tidak ada operasi finansial tak pasti. Jangan ulang ACK lama atau menghapus run aktif. Setelah tahap selesai, arsipkan bukti lalu bersihkan hanya runtime milik run; source fixture/protected helpers tidak dihapus.

Sambungan Mac sempat putus pada operasi baca-saja, kemudian pulih; HEAD/diff dibaca ulang sebelum melanjutkan. Tidak ada deployment, transaksi Beta atau Kledo pada giliran ini.
