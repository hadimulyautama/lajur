# Checkpoint adaptor retur aset — 10 Desember 2026

Status: kandidat lokal, bagian paket gabungan pembayaran bersama, retur, dan PPN/DP. Tidak ada push/deploy parsial atau CI penuh. Baseline Beta tetap fondasi #92; tidak ada perubahan Beta pada fase ini.

## Bukti yang sudah ada

- Pembaca sumber melalui façade resmi dan login tenant asli: 14 tagihan aset positif (tanpa PPN, PPN Masukan, dan kapitalisasi), 15 akses lintas tenant ditolak; helper privat tetap ditolak. Satu sumber yang dibalik memang tertahan. Jurnal tidak berubah.
- Planner privat dalam rehearsal rollback: 28 unit positif, 16 dengan PPN terpisah, satu kapitalisasi, dan 84 penolakan; bukan bukti posting/API/browser. Penambahan pengaman jatuh tempo tidak mengganti histori penyusutan.
- Empat pratinjau melalui façade resmi lulus, delapan input tidak sah ditolak. Writer masih ditahan pada tahap bukti itu; tidak ada jurnal baru.
- Hook stop63, writer69, proof unit, guard mutasi dan view stok lulus kompilasi/rollback pada ASSET74-APPLY-REHEARSAL-v2. Helper dan view masih privat. Ini bukan bukti versi paling baru atau posting berhasil.
- SQL QA pada fixture yang sama menemukan lock profil penyusutan salah mengacu aset_id. Profil itu per perusahaan. Delta lock terpasang hanya di fixture dan jurnal tetap utuh.
- Simpan berikutnya ditolak deferred proof karena alias value ambigu. Semua penolakan memiliki SQLSTATE server dan transaksi dibatalkan, tidak ada ACK finansial. Receipt tetap disimpan, tidak dibuat sumber baru untuk menghindari kegagalan.

## Gerbang aktual yang terbuka

Koreksi kode proof hanya mengubah `SELECT value FROM jsonb_array_elements(items)` menjadi `SELECT x.value FROM jsonb_array_elements(items)x`.

- Body lama SHA256: 9a67bb930da549a24961848079af30647afea43c8889b7522fa8a86a1163a160.
- Body baru SHA256: d84d241d515647ef09e7912d47832131b0a24b793eb1ede050da08789002641f.
- Rehearsal ASSET74-HELPER-ALIAS-ROLLBACK PASS; definisi lama tetap sama setelah rollback, jurnal hash d0445a7590bd3b2e25e4aab6ad092d61 dan jumlah retur 0.
- Penerapan persisten memakai peran pemilik pada fixture network-none/tmpfs milik root, operasi 8da542d3ee934669b805ab263425e65c; container 989a93bb01de7edfc9aeb99281eb2003da4375450f6d24b98bb4e0156f24b817. Tidak ada port, koneksi Beta, GRANT atau perubahan identitas.
- Review otomatis menolak COMMIT koreksi helper privat dua kali; penolakan kedua secara eksplisit mensyaratkan persetujuan pengguna baru. Operator asset_helper_apply.py belum dijalankan. Jangan mengulang atau menjalankannya melalui jalur lain tanpa persetujuan tersebut.

## Titik lanjut setelah gerbang terpenuhi

1. Verifikasi receipt/operator dan scope fixture; jangan menganggap pemasangan telah terjadi.
2. Terapkan hanya koreksi alias yang disetujui, baca balik hash/atribut dan jurnal.
3. Lanjut skenario yang sama dengan --resume; jangan ulang langkah ACK atau hasil tak pasti. Belum ada ACK finansial pada skenario aset ini.
4. Tutup source/detail/refund, Ubah/Hapus pada status yang didukung, kasus penyusutan/stop/worker/race, dan proyeksi buku aset. Akun laba wajib bila ada selisih sah; jangan membuka repricing atau mengubah basis unit.
5. Integrasikan DTO/OpenAPI/UI serta sumber yang belum ditagih dan kontrak PPN/DP sebagai paket yang sama; kalibrasi ulang segel metadata final. Source assembler tetap menolak promosi selain fixture.
6. Simpan bukti, bersihkan hanya fixture selesai yang terbukti milik run ini; fixture aset sekarang masih aktif untuk QA, bukan run selesai. Helpers sumber yang dilindungi tidak dihapus.

Review independen akuntansi, Finance, PostgreSQL, arsitektur dan QA dipakai sebagai review kontrak, bukan diklaim menjalankan posting/browser. QA meminta assertion privasi, bukan hanya mencetak boolean; kode harness sudah diperketat. SELECT view A/B layak secara desain tetapi belum diberi izin atau diuji sebagai permukaan baca publik.
