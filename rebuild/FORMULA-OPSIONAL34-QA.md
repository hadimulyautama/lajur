# QA acuan formula opsional34

**Revisi permintaan 4 Desember:** kolom acuan dihapus seluruhnya pada kandidat2418, bukan hanya opsional. Lihat [QA delta](HAPUS-ACUAN46-QA.md). Bukti berikut tetap histori pada aplikasi c565, bukan kelulusan independen revisi2418. Beta45 tetap aktif; kartu250 lama tidak boleh diterapkan.

Jumlah rencana boleh dikosongkan bila rendemen belum diketahui. Komposisi, satuan dan versi tetap dicatat; jumlah aktual konversi tetap wajib. Kosong berarti belum ditetapkan, bukan nol. Tidak ada default 1 atau pengali rendemen otomatis. Formula numerik lama tetap dapat dipakai dengan hasil aktual berbeda.

Aplikasi yang diuji: `c565d42d76c7772a5ea3986387957512f6417d26`, manifest `decc6a83cfcfb3ca9fbfa9a889fa78319dcb454ab73201de4d895ae66d04a7d9`, schema0034. [Receipt ringkas](bukti-formula-opsional34.json) membedakan bukti lokal dari distribusi. Status commit rilis, CI dan deployment dibaca pada PR serta receipt operator.

QA independen lulus 14 kelompok / 55 varian, dengan 20 percobaan POST writer dan nol respons tak pasti. Dua master NULL dibuat melalui UI; empat konversi NULL/legacy × FIFO/AVERAGE diposting dan direplay. Pratinjau parsial, input kosong/nol, cutoff, viewer403, tenant409, Batal dan pratinjau usang tidak menulis bisnis. Pengecualian setup membership sementara dipulihkan persis. Tidak ada perubahan role/ACL PostgreSQL atau SQL tulis bisnis langsung.

Oracle aktual: bahan 10.000 kg/Rp60 juta + proses Rp1 juta → PK 6.700 kg/Rp59 juta + bekatul 1.000 kg/Rp2 juta. Alokasi samping adalah input contoh eksplisit, bukan kebijakan harga. Pratinjau 5.000 kg membuktikan FIFO Rp25 juta dan AVERAGE Rp30 juta. Nilai sumber tetap dihitung mesin stok yang ada di bawah lock. Dua snapshot/payload formula numerik lama tetap identik. Selisih GL−stok lama A Rp110/B Rp0 tetap; ini bukan klaim rekonsiliasi global bersih.

Koreksi turunan NULL ke 6.600 kg mempertahankan Rp59 juta, dengan pembalik/pengganti tertaut dan jurnal sumber tetap utuh; efek GL neto nol. Hapus pengganti terakhir mengembalikan bahan 10.000 kg/Rp60 juta serta mengeluarkan PK 6.600 kg/Rp59 juta dan bekatul 1.000 kg/Rp2 juta. Pembalik tercatat tepat sekali. Batal/replay keduanya tidak menambah efek.

Review visual terpisah: master dan pratinjau desktop1366/HP390, serta Koreksi/Hapus390 lulus dalam cakupan gambar. Catatan P3 “Belum ditetapkan kg” dipertahankan tanpa mengubah aplikasi yang telah diuji. Belum ada pengujian Safari, HP fisik, gangguan jaringan nyata, beban konkuren atau performa menyeluruh. Tidak ada transaksi hosted.

Migrasi pertama ditolak karena penanda custom GUC; rollback utuh dibuktikan. Penggantinya memakai metadata body-diff/helper-exists tanpa izin baru. Rehearsal rollback, installer resmi melalui Unix socket, idempotensi, empat kasus metadata parsial/tamper dan helper pada identity/A/B lulus. Backup33 sintetis dipulihkan ke cluster terpisah: 85 COPY, tiga sequence, autentikasi dan konteks perusahaan cocok. Gate/form reader34 pada33 lulus baca-saja; ini bukan browser smoke. Lab/browser ditutup dan dua container milik tugas dipause. Arsip final34 tersedia tetapi belum diuji restore; bukti pemulihan yang lulus adalah backup33 sebelum migrasi.

Urutan rollout: reader kompatibel34 → drain reader lama → backup/pemulihan → migrasi34 → aktivasi → verifikasi runtime SHA/HTTPS. Setelah34, rollback tetap memakai reader kompatibel34 dengan penulisan manufaktur/konversi dijeda. Jangan kembali ke reader33 atau menurunkan snapshot/audit. Writer stok/jurnal yang ada, valuasi, integrasi dan data nyata tidak diubah. Pemilihan batch/lot manual dan PadiFlow belum aktif. CI penuh NOT RUN; CI terarah exact dan gerbang platform tetap wajib sebelum promosi.
