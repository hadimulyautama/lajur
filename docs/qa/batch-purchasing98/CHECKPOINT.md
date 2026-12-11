# Paket UI batch Konversi dan navigasi Pembelian

Basis exact #97 `454436269070c737bed5bf39b75b901f2fd14df6`. Dua kandidat Tim Dua `69491d8` dan Tim Tiga `a5b1c63` digabung tanpa konflik. Tidak mengubah SQL, Rust, kontrak API, HPP, jurnal atau hak.

Petunjuk pencarian memakai label lot sesuai pembaca #97. Metadata nomor/asal tetap ditampilkan dalam hasil. Proposal pencarian nomor/asal tidak diterapkan: memerlukan upgrade dan kalibrasi tersendiri.

Bukti exact kedua tim dipakai ulang: Konversi19 delta+55 regresi; Pembelian60 pemeriksaan. Integrasi menambahkan1 tes petunjuk, TypeScript/build gabungan dan HTTP7 shell+2 aset; semua PASS. Runtime cloud native #97: PostgreSQL18.7/schema74,69 catalogue checks,71 registry rows dan seal availability exact; HTTP bertanda tangan melalui Rust ke PG untuk2 tenant200, unsigned/mismatched tenant403, jurnal0→0. Ini bukan browser/staff-ingress atau benchmark p95. Fixture native selesai dibersihkan.

Status HOLD: browser resmi belum dapat mencapai preview loopback cloud. Desktop1366/HP390, keyboard, layout dan kembali ke daftar/filter kandidat belum terverifikasi. Tidak mengganti bukti dengan jsdom, tidak membuka tunnel publik atau melewati izin. Belum push/deploy; Beta#97 tetap. CI penuh tidak dijalankan. Workflow penuh tetap workflow_dispatch; workflow targeted pada PR dinilai terpisah.

Rollback cukup revert commit UI dan build ulang. Tidak ada migrasi/schema/data rollback. Lanjut dari worktree yang sama setelah jalur preview privat resmi tersedia, lalu targeted required checks dan satu rilis Beta.
