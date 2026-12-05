# Koreksi Biaya Dibayar di Muka 39

Baseline aktif56:3518fc84f2514a0f5b72b2e0aa1b3609a520b622, schema0038. Pemilik root; kandidat terpisah fitur/koreksi-biaya-dimuka-des5. Belum push/deploy. Rilis56 tidak diubah. Review kontrak independen akuntansi, finance, PostgreSQL dan UX dilakukan sebelum implementasi; bukan bukti QA kandidat.

## Makna dan batas

Perbaikan salah pencatatan sejak tanggal asal. Jika pembayaran yang seharusnya dicatat10jt tetapi terinput12jt, pembayaran dan seluruh pengakuan efektif versi lama dibalik lalu pengganti10jt dan pengakuannya diposting pada tanggal yang sama dalam satu transaksi. Ini koreksi buku, bukan refund atau pengiriman bank. Perubahan estimasi manfaat prospektif, refund nyata, penyelesaian kontrak dan write-off tidak termasuk.

Setelah pernah dicoba, tanggal pembayaran, pengakuan pertama dan jumlah bulan terkunci. Nilai, rekening pembayaran, akun aset/beban serta referensi dapat diperbaiki. Nominal baru boleh lebih kecil daripada pengakuan lama karena seluruh kaki lama dinetralkan dahulu. Batas minimal satu sen per bulan dan maksimal inti jurnal tetap. Setelah pengakuan dimulai hanya principal penanggung jawab aktif yang sama dapat mengoreksi; pengalihan penanggung jawab merupakan irisan terpisah.

Seluruh tanggal pembayaran dan pengakuan yang benar-benar dibalik/diganti harus terbuka. Tidak mensyaratkan semua periode forecast. Satu periode terkunci menahan seluruh operasi, menyebut tanggal/objek penghalang, tanpa memindah tanggal. Hapus salah pencatatan membalik pembayaran dan seluruh pengakuan efektif, membuat efek bank/aset/beban dokumen neto nol serta menghentikan jadwal. Hapus setelah pengakuan selesai tetap membalik beban walau aset sudah nol.

## Model dan invariants

Pertahankan receipt lama dan nomor jurnal. Tambah metadata pembalikan pengakuan append-only dengan FK tenant, versi koreksi, kejadian asal unik dan jurnal mirror unik. Keunikan sukses baru per versi/ordinal; status, antrean, predecessor dan SUM memakai versi efektif. Semua success sumber ordinal1..n dibalik tepat sekali; Ubah membentuk payment dan success pengganti tepat1..n dengan nilai dihitung ulang. Hapus tidak membentuk pengganti. Guard memeriksa himpunan dua arah, provenance/actor/akun/tanggal/draf/permintaan, bukan hitungan semata.

Snapshot pratinjau mengikat ID success efektif berurutan. Writer39 menerima basis tersebut dan membandingkannya sesudah root lock; worker menang setelah preview menghasilkan dampak usang, bukan koreksi diam-diam atas ordinal tambahan. Simpan basis pada versi untuk replay key+payload+basis yang sama. Authority lock771 dan root lock38 dipakai bersama writer/tick. Replacement yang gagal harus RAISE dan membatalkan semuanya, termasuk receipt gagal sementara. Constraints metadata milik modul boleh ditunda di dalam operasi komposit; core ledger tidak dilonggarkan dan validasi COMMIT tetap wajib.

## Oracle independen

12jt/12→10jt setelah1 kejadian: beban833333,33, sisa9166666,67. Setelah3 kejadian: beban2499999,99, sisa7500000,01. Setelah12: beban10jt, aset0, nextNULL. Bulan1–11 masing-masing833333,33 dan terakhir833333,37.

12jt/12→2jt setelah3: beban499999,98 dan aset1500000,02.100,01/3→100,02/3→100,00/3: versi terakhir33,33;33,33;33,34. Koreksi kedua hanya membalik kaki aktif terakhir. Ganti rekening/aset/beban menetralkan akun lama, memakai akun baru pada pengganti, tidak menyentuh pendapatan. Hapus setelah1/3/12 membuat seluruh efek dokumen nol, audit tetap.

## UI dan rilis

Detail→Ubah/Hapus, satu halaman dan satu Simpan. Before/after pembayaran, beban diakui, sisa aset, dampak per akun serta jumlah pengakuan yang diganti terlihat inline. Pisahkan pengakuan diganti dari jadwal tersisa yang sudah jatuh tempo. Riwayat membedakan asal dibalik, pembalik dan pengganti efektif. Batal tidak menulis; pending/unknown memakai recovery identitas yang sama.

Uji terarah sintetis: edit dua kali/Hapus/selesai, residu, partial failure atomik, locked period, race worker, snapshot stale, replay/COMMITunknown, role/tenant, nomor dan fakta historis, restore serta HP/desktop. Tidak ada CI penuh, data nyata atau integrasi. Gerbang katalog successor39 dan rollback minimum reader39, backup/migrasi/aktivasi resmi satu Beta setelah lulus. Skema38 lama yang sudah tayang tetap utuh sampai promosi.
