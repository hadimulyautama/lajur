> Kelanjutan terbaru: [CHECKPOINT-INTEGRATION-RECOVERY.md](CHECKPOINT-INTEGRATION-RECOVERY.md) membuktikan strictcandidate readiness, restoreterpisah, wholecandidatecomposition dan browser1jurnal→2bank. Tetap belumrilis; scope/batas terdokumentasi.

> Pembaruan terbaru: blocker baseline13/47 sudah terjelaskan dan fresh47/47 PASS; API/UI matching kini teruji hanya di fixture. Lihat [CHECKPOINT-EXACT59-HTTP.md](CHECKPOINT-EXACT59-HTTP.md). Bukti lama di bawah adalah checkpoint historis; tidak berarti kandidat sudah rilis.

# Fondasi bank manual — checkpoint terisolasi

Status: **DRAFT, BELUM RILIS / BELUM TERHUBUNG KE RUTE APLIKASI**. Berangkat dari cc2172fa8c175e3bb4d1ae63a8948831c920e0a3. Pemberitahuan sebelum membangun fondasi bank sudah dipenuhi melalui continuation Jimmy. Kas fisik, impor file, Bank Feed dan registry jenis akun permanen belum dibangun.

## Hasil konkret

- Draft SQL menyediakan baris rekening koran manual bertanda masuk/keluar, IDR saja, per akun/perusahaan, dengan konfirmasi asal bank eksplisit. Ini designation sumber bukti, bukan klasifikasi ulang akun/histori.
- Alokasi beberapa bank↔beberapa baris jurnal mendukung sisa sebagian; identitas jurnal mencakup ordinal. Cocok/batal menjadi peristiwa immutable berversi. Receipt unik tenant+key terikat aktor/principal/OID dan payload; replay sukses mendahului stale version/period checks. Account serialization menjaga concurrent/retry/over-allocation.
- Fresh writes human-only, READ COMMITTED, periode financial tunggal terbuka untuk semua tanggal endpoint. Replay receipt bisa read-only. Sistem/identity/private helpers tidak diberi izin write publik.
- Guard minimum menolak reparent semua subtree yang punya jurnal/bukti, termasuk descendant nonaktif. Bukti-only juga melindungi kategori/normal serta pembuatan/pemindahan/aktivasi subakun yang akan menjadikan akun bukti nonleaf. Rename/nonaktif mengikuti writer existing; batal cocok pada rekening nonaktif tetap dapat diaudit.
- Reader/filter/paging 10/20/50/100 berasal dari alokasi aktif, memakai satu snapshot READ ONLY REPEATABLE READ. Histori tanpa evidence tetap Belum diverifikasi; pembatalan tidak menghapus jejak. Prototype mempunyai nilai/dialokasikan/sisa/status, audit aktor/waktu/pasangan serta link jurnal. Tombol perubahan nonaktif dan label belum Beta jelas.
- Tidak ada INSERT/UPDATE jurnal oleh engine rekonsiliasi. Pengujian membandingkan hash seluruh142tabel lama dan4sequence; identik selama rekonsiliasi. Penyiapan canonical source journal dilakukan terpisah sebelum snapshot.

## Bukti dan review

PG18.7 exact dari image existing sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8. Satu container milik tugas, network none, tanpa port,512MiB/0.75CPU. Seluruh source migrasi0001–0059 dipasang, registry56modul. Tiga receipt: matching32, reader13, delta14 =59pemeriksaan terarah; unit renderer/state4 PASS. Bukti awal R0/core3 tetap terpisah. Ini bukan CI penuh atau acceptance rilis.

Review independen `/root/review_policy` menutup source tanpa blocker tambahan setelah: variable ambiguity ditutup, guard evidence-only/aktivasi child, batal rekening nonaktif, validasi tanggal/control chars/isolation, snapshot reader, audit endpoint/actor/time dan pager. QA rollback delta memakai endpoint baru: alokasi pertama valid, mencapai endpoint kedua yang invalid, lalu seluruh group/edges/events/receipt/revision rollback. Fungsi matching non-guard dibanding byte terhadap source yang diuji32checks; delta guard diuji khusus.

Prototype dari actual synthetic read projections ditampilkan di chat via Browser resmi Chrome1366/390: unknown/full/partial pada buku, unmatched/full pada bank, audit membuka dua endpoint dan actor/time, no document overflow. Perapian CSS spacing/tanggal terakhir hanya kosmetik; belum retest screenshot sesudah delta itu. Header company menggunakan mock data sintetis; bukan browser financial POST atau navigasi route integration.

## Blocker nyata: baseline katalog, sebelum draft dipasang

`baseline59-checks.json`: **13 dari47 pemeriksaan katalog source59 gagal pada fresh fixture**. Indeks0-based:4,8,13,16,19,22,28,31,34,37,39,43,45. Seluruh expected pins tetap. Contohcheck4 expected3d81b627e1917290b2654dac671ef4c058a5b25ed2e6449550494550c14c8513, actualf7c45f33f1ed0696a9eb074329f26316d27de60d6380109c8073d14bcbcb8a8a. Katalog functions-only57 dan beberapa katalog lain cocok. Gagal ini terjadi SEBELUM draft rekonsiliasi diterapkan.

Locale C→C.UTF-8 dan sesi search_path=pg_catalog tidak menutup mismatch; source line-ending diperiksa, tanpaCRLF pada contoh. Byte source host/container diverifikasi. Belum ada akar sebab terbukti. Pin tidak diganti, tidak diberi skip, tidak menyatakan Beta rusak berdasarkan fresh-fixture ini. Integrasi API/route/flag/formal migration pins ditahan sampai baseline yang benar dapat direproduksi dan perbedaan metadata dibanding golden yang diterima. Draft menambah FK/trigger metadata sehingga nanti tetap membutuhkan successor readiness dan review delta tersendiri; hash data lama identik bukan bukti metadata lama tidak berubah.

## Kledo follow-up dan sisa scope

Tab sendiri memakai Browser resmi; asli tetap read-only. Ikon setting pada detail akun terkonfirmasi. Menu setelah klik gear belum dapat diamati melalui kontrol yang tersedia; tidak diasumsikan fitur/paket tidak ada. Setting akun terdalam, filled partial/matching/cancel state tetap pending; tidak menyimpan/mencocokkan/mengubah apa pun. Source Kledo asli tidak diekspor atau disalin ke artefak.

## Kelanjutan dan cleanup

Prioritas berikut: bandingkan decoded metadata baseline fresh dengan golden/fixture59 yang diterima; selesaikan penyebab13mismatch tanpa mengubah ekspektasi sembarang. Setelah itu ulang baseline exact lalu integrasikan form/route guarded dan uji HTTP/browser dua tenant; impor dan kas fisik tahap terpisah. Nomor migrasi belum dialokasikan karena paket aktif Tim Transaksi sedang memakai jalur0060. Kas & Bank tetap rilis tersendiri melalui slot Jimmy sesudah kandidat lulus.

Container `lajur-kas-bank-d7-cc2172f` dan PG/server preview milik tugas sudah dihentikan. Checkpoint SQL seluruh fixture sintetis, tanpa password role,0600: `/private/tmp/lajur-kas-bank-d7-fixture-synthetic.sql`, SHA256e0f3d70cab6552db5dda366dbbd61251b5c014d2b72a298b0036a24cf41cb2a1. Restore belum diuji; bukan backup hosted. Tidak push/deploy, hosted schema/financial POST, fullCI, perubahan layanan eksternal atau gangguan proses tim lain.
