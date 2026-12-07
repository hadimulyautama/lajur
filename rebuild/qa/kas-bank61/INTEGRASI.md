# Kas & Bank0061 dan keselarasan header — kandidat integrasi

Satu pemilik integrasi/rilis: root. Tim Kas & Bank menyerahkan domain084ce3c, diadopsi2df370f. Baseline Beta71 eeb26af/schema0060 tetap aktif sampai rollout diverifikasi. App setelah penutupan review UX: ec766296db435208b6c7b77be52647997acef673. SQL0061 bae445211c261105015615ede952592bbf7348a3522bb4080f3aef661fbe3a53. Tidak ada push/deploy pada checkpoint ini; fullCI NOT RUN.

## Implementasi

- Bukti rekening koran manual BB dan kelompok pencocokan RC bernomor per perusahaan/tahun; referensi eksternal tetap terpisah. Bukan jurnal atau bukti kas fisik.
- Alokasi banyak bukti/baris pada rekening dan arah yang sama, preview sisa sebelum/sesudah; konfirmasi eksplisit. Bukti/alokasi tidak membuat jurnal.
- Ubah/Hapus bukti berjejak, asal tetap immutable, pengganti mendapat nomor baru. Alokasi aktif harus dibatalkan eksplisit sebelum mengubah bukti. Tidak memindahkan pasangan.
- Sumber transaksi yang dibalik/dikoreksi ditandai Perlu tinjau dengan tautan asal/pembalik/pengganti yang dapat diverifikasi; keterbatasan akses ditampilkan.
- Entry Kas & Bank melalui nama rekening; status mutasi dibaca hanya untuk jendela yang tampil pada snapshot tenant yang sama. Daftar menggunakan pager/append bersama.
- Reader61 terpin memilih metadata successor berdasarkan footprint, terpisah flag tulis. Registry RPC membuktikan seluruh57 predecessor+0061 tanpa SELECT tabel registry privat.52 checks mencakup attachment trigger penjaga rekening. Fallback NOLOGIN60/61 tidak mengurangi predicate izin.
- Header bersama: breadcrumb desktop di atas satu baris judul/Kembali; tombol tetap kanan desktop, ikon44px pada HP. Selisih posisi judul akibat tombol dihilangkan tanpa spacer per halaman. `sisi` rekonsiliasi dipertahankan saat Back.
- Validasi diketahui422 mempunyai pesan dan isian editable/kunci tetap; server rejection yang terkonfirmasi dibedakan dari hasil transport ambigu409. Hasil ambigu mempertahankan payload, penjaga navigasi dan tautan Periksa hasil. Hapus menampilkan dampak tanpa pengganti/nomor baru. Scaffold bukan prototipe dan sisi aktif jelas.

## Bukti yang sudah ada

Domain tim: nativePG18.7 dua tenant, lifecycle43, source11, cancel-source5, HTTP19, edges15, browser/integrity11, unit13. Bukan penjumlahan klaim seluruh cakupan; rincian dan continuations ada pada ../kas-bank60/HANDOFF61.md. Review akuntansi dan PostgreSQL independen menutup delta source; temuan audit pembuat/tanggal dan trigger attachment diperbaiki root.

Root operator resmi fresh0060→0061: op81ae72e74709443bbd1d7fa9272d251c PASS/COMPLETED/UNFROZEN. Backup4.522.426byte SHA3f52a2d0767de6db7a1752bf77ebbcdc729238723a29973850b15a2f8ccbfe5a, restore quarantine142tabel/4sequence. Seluruh fakta lama dan System binding/security identik;150 tabel/58marker setelah migrasi. SQL renderer52check e52261ef656798785ac224e0ab3d9d1b797fdec2df6295be9476955010a848bc, policyc05fb8cd… dan delta87106988… diperiksa independen. Percobaan awal berhenti PRELIGHT sebelum freeze karena tmpfs384MiB di bawah headroom512MiB. Baseline dipindahkan secara fisik ke fixture1GiB; tidak mengulang transaksi atau menurunkan guard.

Reader60/61:12+20 probe terarah PASS, termasuk flag0/1, NOLOGIN A/B, readiness identity tiga worker tanpa posting, dan DROP/DISABLE trigger yang ditolak lalu rollback. Startup verifier aktual lulus pada kedua skema. Worker dispatch berisi antrean bukan cakupan probe ini.

Header: sebelum pada Beta baca-saja selisih23,85px desktop/44pxHP;126rect renderer aktual sesudah menjadi0,15alur/7konteks dan8screenshot UI independen.34regresi tambahan PASS. Ini bukan paint/streaming benchmark. QA integrasi akan menambah dua jalur masuk relative-toolbar dan Back filter/append; WebKit belum.

34file unit terarah PASS pada d4bd853 (dua import entrypoint tes sempat gagal lalu diperbaiki tanpa mengulang tes lain).42regresi terkait delta UX ec76629 PASS. Belum kelulusan GitHub exact atau CI penuh.

## Gerbang yang masih terbuka

QA aplikasi utama dengan TLS/SCRAM genuine, login normal, data sintetis: entry manual/match/cancel/Ubah/Hapus, validasi, hak/tenant, daftar HP/Back serta regresi berisi data Neraca Saldo, Cetak Biaya, PPN Pembelian. Restore final150tabel harus mencakup bukti bank yang sudah diisi, bukan hanya kosong.

Fixture TLS loopback networknone memperlihatkan health200/login200/signedout401. Probe sandi salah tiga role dan plaintext ditolak. Socket-only health503 lama dipertahankan sebagai bukti pengaman, bukan kelulusan health. Nama DB fixture sementara lajur_fixture61 mempertahankan OID/ACL; dikembalikan postgres sebelum final restore. Tidak ada data Beta, kredensial Kledo atau transaksi asli.

Sesudah QA dan restore: push, targeted checks exact, reader61/flag0 pada60, drain worker, DBreader61, cadangan baru/restore serta migrasi Beta, aktivasi dan verifikasi exact SHA/HTTPS/flags/heartbeat/header. Rollback sesudah migrasi minimal reader61/flag0, tanpa downgrade60 atau menimpa transaksi dengan dump lama. Satu Beta existing dan satu release window. BankFeed, impor rekening koran, rekonsiliasi kas fisik dan penutupan saldo rekening belum dicakup.

Neraca Saldo71: filter/paging/CSV seluruh hasil dan enam total dibuktikan pada fixture (lihat ../paket71/QA-GABUNGAN.md). Hosted71 setelah login hanya pembacaan tiga fitur, bukan ekspor data nyata atau seluruh ukuran halaman. Tidak mengulang ekspor hosted.
