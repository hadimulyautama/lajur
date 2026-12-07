> Kelanjutan terbaru: [CHECKPOINT-INTEGRATION-RECOVERY.md](CHECKPOINT-INTEGRATION-RECOVERY.md) membuktikan strictcandidate readiness, restoreterpisah, wholecandidatecomposition dan browser1jurnal→2bank. Tetap belumrilis; scope/batas terdokumentasi.

# Checkpoint exact59 dan HTTP kandidat — 7 Desember 2026

**Kandidat lokal, belum rilis.** Melanjutkan9f7ac45; tidak push/deploy, nomor migrasi, main router, hosted schema, pin readiness lama atau fullCI. Paket aktif Tim Transaksi tidak disentuh.

## Blocker13/47 selesai dengan bukti

Arsip lokal runtime #70 run4c06f88ce83d mempunyai report `PASS_PHYSICAL_CLONE58_FOR70` dan backup fisik sintetis terverifikasi. Backup dipasang read-only pada container baru milik Kas & Bank, network none/tanpa port. `pg_verifybackup` lulus. Salinannya lulus45/45schema58, lalu47/47schema59 setelah source0059 exact. Coreguard golden juga cocok. Semua59source migrasi, renderer Sales56 dan startup59 (61file) byte-identik terhadap7635d1d2f5673ec767269c6361afdff87936382d.

Penyebab bukan versi PG atau kerusakan Beta: golden dan fresh sama-sama PG18.7 Debian18.7-1.pgdg13+5. Ada dua perbedaan bootstrap:

1. Fresh menggunakan C/C.UTF-8; golden `en_US.utf8`. Ini mengubah urutan agregasi `trigger JSON text` pada12hash; check16 juga urutan definisi index. SELECT diagnostik yang mengurutkan C pada golden mereproduksi hash merah lama, tanpa DDL/pin berubah.
2. Check39 juga kehilangan ACL dua entrypoint Sales56: `permintaan_penjualan56(text,jsonb)` untuk A/B, dan `kontrak_penjualan56()` untuk identity+A/B. Raw0056 sengaja belum memberi ACL tersebut; renderer resmi `tools/migrasi_penjualan_utuh.py` menambahkan `APPROVED_ENTRY_ACL` setelah raw SQL. Setelah locale benar, decoded fresh39 vs golden hanya berbeda pada kedua ACL itu. Kombinasi metadata tanpa ACL dan urutan C mereproduksi hash merah39 exact.

Bootstrap QA kini memakai locale golden serta mengimpor constant ACL resmi pada tahap0056; tidak menciptakan izin baru. Fresh schema59 lulus47/47 sebelum draft, registry56, enam puluh satu file sumber unchanged. Artefak merah `baseline59-checks.json` tetap tersimpan. Bukti `checksum-resolution.json`, tiga proofchecksum, `golden59-core-proof.json`, dan `exact59-baseline-result.json`.

## Yang sudah dapat dicoba di fixture

Modul kandidat `rekonsiliasi_bank_api.py` dan `rekonsiliasi_bank_web.py` belum di-include `app.main`. Factory QA membutuhkan marker exact baseline, socket lokal dan explicit fixture flag; rute menolak environmentRAILWAY. Tidak ada bypass readiness produksi.

| Jalur kandidat | Hasil yang teruji |
|---|---|
| GET akun → Bank/Mutasi buku → filter | Scaffold lebih dahulu, satu snapshot READ ONLY REPEATABLE READ; unknown/partial/full/unmatched berasal dari evidence, bukan posted; server10/20/50/100 |
| Tambah bukti manual | Tanggal, masuk/keluar, nominal IDR positif (contoh1250,50 tanpa pemisah ribuan), referensi/deskripsi, konfirmasi sumber bank; tidak posting GL |
| Pilih pasangan | Native select bank+journal ordinal; pager pilihan20baris, mempertahankan selectedID saat pindah halaman; tambah sampai50pasangan; satu-banyak/banyak-satu |
| Periksa → Konfirmasi | Preview tanpa write; tenant+akun/sign/sisa/revisi/unique open period/batas nominal+total diperiksa; konfirmasi manusia sebelum RPC atomic |
| Batal beralasan | Eventversi2, tidak menghapus bank/jurnal/edges; status terkini dihitung ulang; akun nonaktif tetap dapat dibaca/dibatalkan sesuai guard |
| Audit → pasangan → jurnal | Aktor/principal/waktu/reason/dua endpoint/ordinal/amount; history20baris dan pager; tombol batal memakai bukti aktif global, bukan absennya event pada page |
| Error/retry | CSRF ASCII+Origin/Host, company UUID, bound humanprincipal; requestkey/payload/revision tetap pada retry. Commit tak pasti tidak disebut gagal tersimpan. Recheck context sebelum error/preview/redirect dan setelah stream load |

HTTP memakai guard sesi/principal asli dengan connector socket fixture; ASGI nyata dan PG18.7, bukan mock SQL. Viewer/revoke/tenant restrictions tidak diberi privilege baru untuk meloloskan API.

## Bukti QA dan batas hasil

- Regresi engine32+reader13+guarddelta14=59PASS di baseline fresh yang benar. Label `WITH_BASELINE_CATALOGUE_BLOCKER` pada receipt mentah ulang berasal dari versi harness lama saat dijalankan; konteks pre-draft47/47 ada pada bukti terpisah, label output harness berikutnya sudah dirapikan.
- HTTP32+reviewdelta13+lookup8+UI GETdelta7=60PASS; total119pemeriksaan PG terarah, terpisah dari baseline. Termasuk CSRF kosong/asing/nonASCII, Origin, stalecompany, foreign pair, path/payload-account, staleversion, preview read-only, replay setelahbatal, lost-ack sesudahcommit→retry satu receipt, periode tertutup/tumpang tindih, revoke saatload/error, companyswitch setelahcommit→tanparedirect membingungkan. Snapshot142tabel lama dan4sequence identik selama operasi engine/HTTP (penyiapan sesi dan source kanonis dilakukan sebelum snapshot).
- Unitregresi41PASS pada KasBank, state/renderer, listpaging, BukuBesar, shellstream. Bukan fullCI.
- Browser resmi menjalankan **POST sintetis nyata**: bankRp25,00 → preview alokasiRp10,00 → konfirmasi → `Sebagian cocok`, sisaRp15,00 → batal beralasan → `Belum cocok`, allocated0/sisaRp25,00. Query readback: satu bankrow, satu edge, dua peristiwa. Tidak ada sourcejournal baru dari matching.
- Desktop1366 memakai tabel, HP390 memakai kartu; tidak ada documentoverflow. Pager pilihan lama halaman2 mempertahankan bank yang telah dipilih; Tab nominal→referensi. Screenshot desktop, preview, HPpartial dan HPsetelahbatal ditampilkan di chat. Browser memakai loopback bridge yang membuffer ASGI: ini bukan benchmark performa stream. Hanya rute kandidat tersedia lewat bridge; sidebar/source links aplikasi utama tidak diklaim terintegrasi oleh browser ini.
- Prevalidasi filter/paging422 dan pelestarian history_page diperiksa dengan7GET delta setelah review. Perubahan aria-label terakhir tidak mengubah visual screenshot. Error validasi dapat diperbaiki lewat Back; formulir error editable langsung masih residual UX.

## Gerbang rilis yang tetap nyata

**47/47 adalah sebelum draft, bukan successor readiness.** Sesudah draft, frozen check22 (`pengguna`) dan coreguard berubah karena incomingFK/guard baru. `post-draft-metadata.json` memuat actual vs prior, bukan pin baru yang diadopsi. Check22 actualf317942a… vs priorcca06873…; coreactuald44d965c… vs prior0fe37d6d…. Enam tabel baru FORCE RLS. Butuh review allowlist queryhash→afterhash, katalog/ACL/registry modul baru, formal migration numbering dan minimum-reader rollback; jangan melonggarkan prior guard. Bukti oldrows identik tidak membuktikan metadata lama unchanged.

Tidak ada fondasi tambahan di luar pemberitahuan manual-bank yang sudah disampaikan Jimmy/Ahmad. Account kind permanen, kas fisik, import file, Bank Feed, koreksi sumber matched dan export tetap irisan roadmap terpisah. Rekening ditandai oleh konfirmasi sumber bank per evidence, bukan reclassify histori. Jika registry jenis akun/fondasi lain diperlukan, laporkan dahulu.

Kledo tetap baca-saja. Temuan live sebelumnya dan batas paket/role pada MATRIKS tetap berlaku; setting gear terdalam, filledpartial dan pembatalan belum teramati. Tidak menyimpulkan fitur tidak ada. Tidak ada data rekening asli di artefak ini.

## Urutan berikut

Review successor metadata + slot nomor migrasi → rebase terisolasi ke paket aktif yang sudah SUCCESS → targeted successor gate/rollback + HTTP/source-link/account aggregate integration → QA dua tenant HP/desktop → Jimmy mengatur satu slot Beta setelah paket gabungan Tim Transaksi. Jangan deploy kandidat ini mandiri.

## Reproduksi akhir dan cleanup

Bootstrap source yang sudah diperbaiki dijalankan lagi **dari container kosong baru**, bukan sekadar memperbaiki grants pada instance sebelumnya: clean-bootstrap59-result.json = PG18.7/en_US.utf8,142tabel,56marker,47/47PASS. Container repro yang selesai sudah dihentikan. Unit41 diulang sesudah delta UI terakhir dan tetap PASS.

Browser tab tugas ditutup dan viewport direset; proxy18874 dihentikan setelah PID/path diverifikasi. Kedua server PostgreSQL di container `lajur-kas-bank-d7-golden59` sudah STOPPED. Container tetap running idle `tail`, networknone/noports, agar tmpfs PGDATA `/var/lib/postgresql/fresh59` serta salinan golden tidak hilang; **jangan stop/reset container ini tanpa review kelanjutan**. Ini bukan worker atau layanan rilis. Lab lama `lajur-kas-bank-d7-cc2172f` tetap untouched/exited.

Checkpoint SQL sintetis seluruh fixture, tanpa rolepassword,0600: `/private/tmp/lajur-kas-bank-d7-exact59-fixture-synthetic.sql`,2051401byte, SHA256 `e67957af6345378b4c1b8f6a3ecd2ef76618d5dfb20c402f858f7b17157e2d7c`. Restore belum diuji; bukan backup hosted. Resume harus memeriksa receipts/intent dan PGDATA sebelum menyalakan/menjalankan apa pun. Tidak ada operasi bisnis tak pasti yang perlu diulang.
