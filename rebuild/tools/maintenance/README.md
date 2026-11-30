# Pemeliharaan internal Lajur

`operator_core.py` menyimpan komponen lease, kepemilikan freeze, fingerprint streaming, cadangan/restore terisolasi dan pelepasan freeze. `maintenance_main.py` adalah wrapper khusus indeks Buku Besar0032 dengan target Beta accounting, checksum sumber31 dan SQL tersegel. Kedua berkas disalin byte-identical dari bundleV2 yang direview SRE; hasil QA aktual dicatat pada matriks performa, bukan dianggap lulus karena berkas ada di sini.

Ini alat operator, tidak dipanggil oleh web/Docker runtime. Tidak ada konfigurasi/nonce operasi, sandi, dump atau data transaksi yang disimpan di folder ini. Wrapper menolak pemanggilan tanpa config+hash tersegel pada direktori volume yang ditetapkan serta kecocokan target/deployment/owner. Jangan menjalankannya sebagai uji biasa atau menggunakannya untuk melewati gerbang rilis/platform.

Kontrak saat audit32: PostgreSQL18.7,84 tabel/3sequence, sumber schema31,90detik anggaran kooperatif dengan timeout per langkah. Sebelum dipakai ulang pada footprint/schema lain, kontrak tersebut harus diverifikasi; jangan menyalin mesin atau melonggarkan guard agar operasi lolos. Aturan migrasi32 berada pada wrapper, SQL/installer kanonis tetap di folder migrasi/tools.

Cadangan serta seluruh baris sumber tetap di layanan database. Restore dibuat di database baru, akses aplikasi dicabut dan hasilnya dikarantina; tidak pernah direstore di atas sumber atau dihapus otomatis. Jurnal/data bisnis tidak diubah oleh indeks. Cadangan ini membuktikan restore dalam cluster yang sama, bukan PITR, penyimpanan luar volume atau pemulihan ketika volume hilang.

COMMIT SQL mendahului verifikasi Python. Error sesudah COMMIT atau hasil SSH yang tidak pasti mewajibkan readback receipt, registry dan indeks; bukan retry bootstrap/migrasi atau restore otomatis. Pelepasan freeze memiliki token operasi dan lease terpisah; rescue lama tidak boleh melepas freeze baru. Cleanup bersifat kooperatif, bukan jaminan hardOS/powerloss: sebagian parentdirectory belum di-fsync dan rescue menolak secara aman jika receipt hilang.

Rollback indeks menggunakan kompensasi bernomor berikutnya yang benar-benar tersedia pada saat dibutuhkan, mempertahankan marker0032 dan seluruh histori. Jangan menerbitkan file0033 yang belum digunakan, menghapus marker atau menimpa aktivitas baru dari backup. CI penuh tetap hanya atas perintah eksplisit; file alat ini tidak memberi otorisasi tersebut.
