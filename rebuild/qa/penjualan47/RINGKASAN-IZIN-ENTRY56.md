# Izin paket Penjualan — fixture disetujui, Beta belum diterapkan

Pembaruan 6 Desember: Pak Wahid telah menyetujui dua izin di fixture sintetis dan kelanjutan QA. Kedua izin sudah diuji pada fixture milik root; tidak ada permintaan persetujuan fixture yang perlu diulang. Rilis Beta tetap menunggu seluruh gerbang serta review platform yang berlaku. Bagian rancangan di bawah dipertahankan sebagai riwayat keputusan.

Native19/20:6 dan16 checkpoint lulus dengan API resmi, internal tetap privat. FixtureTLS21: scopeACL,26APIprivat,24RLSrelasi, metadata10hash, akun/TLS/password nyata, gate sync/async, health200 dan signed-out401 lulus. Browser/pemulihan/finalrollout masih berjalan; bukan GO rilis.

Ringkasan untuk Pak Wahid. Ini dokumen review, bukan kartu persetujuan atau perintah yang telah dijalankan.

## Dua izin yang diusulkan

1. **Jalur transaksi aplikasi:** fungsi lajur.permintaan_penjualan56(text,jsonb), hanya untuk role database lajur_pilot_a dan lajur_pilot_b. Ini principal aplikasi yang sudah dipakai; pengguna manusia/admin aktif dan perusahaan tetap diperiksa dari sesi resmi. Jalur ini membatasi operasi Tagihan, DP, penerimaan, alokasi DP, retur, dan refund, termasuk koreksi/Hapus yang diizinkan. Ada 26 operasi tetap; caller tidak bisa mengirim SQL atau memilih tenant/aktor.
2. **Pemeriksaan versi:** fungsi lajur.kontrak_penjualan56(), untuk lajur_pilot_identity, lajur_pilot_a, dan lajur_pilot_b. Fungsi tanpa parameter ini hanya mengembalikan 10 hash versi migrasi, tanpa data transaksi atau kemampuan posting. Identity tidak memperoleh izin jalur transaksi.

PUBLIC, akun otomasi dan akun lain tidak ditambahkan. Tidak ada hak tulis tabel, keanggotaan role, bypass RLS, atau pemakaian identitas owner/Sistem. Kedua fungsi menggunakan SECURITY DEFINER milik owner NOLOGIN; ini bukan pemberian role owner kepada caller. Batas operasi dan pemeriksaan sesi tetap harus terbukti.

## Lingkungan dan urutan

**Tahap pengujian:** hanya PostgreSQL sintetis terisolasi, dengan role/principal asli yang dirancang dan data contoh. Perlu pengesahan tersendiri atas dua izin ini untuk lingkungan uji tersebut sebelum pengujian aplikasi positif dapat dilakukan. Persetujuan desain source bukan izin menjalankan GRANT.

**Tahap Beta:** hanya Lajur Railway accounting existing dan PostgreSQL khususnya. Tidak ada rencana menerapkan izin ke Beta pada giliran review ini. Rilis Beta tetap menunggu paket lengkap, QA, pin katalog/ACL exact, cadangan/pemulihan, kompatibilitas rollback, dan gerbang platform yang berlaku. Izin uji bukan izin penerapan Beta.

Tidak mencakup produksi, Postgres-NPz3, PadiFlow, Kledo, atau layanan baru.

## Mengapa diperlukan dan bedanya dengan permintaan lama

Aplikasi saat ini belum boleh memasuki API baru. Penolakan 42501 sudah dibuktikan; tanpa akses yang sah, alur DP → Pengiriman → Tagihan tidak bisa diuji sampai selesai.

Permintaan lama memberi EXECUTE langsung pada lima fungsi internal. Permintaan itu ditolak review otomatis dan tidak diulang. Rancangan baru mempertahankan fungsi internal privat dan menambahkan satu kontrak aplikasi terbatas serta satu kontrak metadata.

**Tetap ada akses bisnis baru secara tidak langsung.** Mempertahankan REVOKE pada fungsi internal tidak membuat perubahan ini bebas risiko atau otomatis berwenang. Dua izin baru harus dinilai atas dampak bisnisnya; mengganti nama jalur bukan cara melewati penolakan.

## Jika penerapan perlu dibatalkan

Hentikan penulisan paket yang terdampak dan tunggu permintaan berjalan selesai. Cabut hanya dua izin baru ke role tujuan tadi sehingga kembali ke keadaan privat saat ini; cocokkan ulang ACL/katalog. Jangan menghapus dokumen atau jurnal valid yang sudah terkomit, memberi hak ke fungsi internal, atau mengembalikan writer lama yang tidak memahami event baru. Binary kandidat sekarang juga memakai kedua kontrak untuk membaca dan startup. Pencabutan izin membatalkan pin ACL dan dapat membuat readiness/health gagal; rollback ini berarti maintenance yang menolak operasi, bukan jaminan aplikasi tetap tersedia. Reader yang tetap aktif memerlukan paket binary/ACL/pin rollback tersendiri yang benar-benar diuji. Jangan mempertahankan atau menambah izin diam-diam.

## Yang dapat dibuktikan sekarang

Review source/diff, role tujuan, whitelist dan metadata, gate tertutup, bentuk data/transport, render/form/detail dan Batal tanpa panggilan tulis melalui mock. Bukti native sebelumnya mencakup compile/rollback dan penolakan akses, bukan keberhasilan aplikasi memakai entry point baru.

Yang masih memerlukan akses uji sah: pemanggilan positif entry point, alur DP → Pengiriman → Tagihan dengan jurnal/stok/PPN dan replay, lalu browser end-to-end serta pemulihan paket final.

## Jalur pengesahan yang diperlukan

Sahkan scope dan source/diff exact untuk fixture sintetis dahulu. Bila benar-benar berwenang, operasi terpisah harus melalui eksekutor serta review/persetujuan platform yang berlaku. Setelah hasil uji dan pin final lengkap, tahap Beta dinilai terpisah melalui prosedur rilis resmi. Pada giliran ini tidak diterbitkan kartu baru, tidak diasumsikan ada kartu aktif, dan tidak dilakukan penerapan.

Rujukan: ADR-ENTRYPOINT-PENJUALAN.md, ENTRY56-PERMISSIONS-UNAPPLIED.diff dan QA-JALUR-RESMI-TANPA-GRANT.md. Source SQL56: 2c9fcf03e6772fd5eacbc789a7a12889af7931f3e245d84ad0b3435f10edc179. Diff dua izin awal direview pada a39b9a8cc276eff546dfeafcfbebb782fbc5b6328fbf74d2cf9f9a9cd5af2e40. Komentar urutan fixture/Beta dan dampak rollback kemudian diperjelas; diff terbaru: ee79381767056b49499f50a0279afa59c88e20d5d4574697c6d332aff3f21a69. Dua fungsi dan role tujuan tidak berubah.
