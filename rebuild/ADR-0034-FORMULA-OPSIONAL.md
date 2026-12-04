# Acuan produksi opsional

**Kontrak UI terbaru 4 Desember:** kontrol takaran hasil utama dihapus. Master baru menyimpan NULL, satuan tetap dipilih dan hasil aktual diisi saat Konversi. Ubah/replay menjaga angka versi lama dari receipt immutable perusahaan yang tepat; input browser tidak dapat mengubah kolom yang sudah dihapus. Ini tidak menghapus histori atau mengubah validator schema34. Detail dan batas bukti ada di [HAPUS-ACUAN46-QA.md](HAPUS-ACUAN46-QA.md).

Komposisi master tetap menentukan produk, satuan, bahan, hasil samping dan versi. Jumlah rencana utama/bahan boleh JSONnull jika belum ditetapkan; bila jumlah utama diisi harus positif. Nol bahan tetap berarti tidak dipakai pada rencana, bukan belum diketahui. Tidak ada default1 atau pengali rendemen.

Pemakaian bahan, hasil utama dan hasil samping aktual tetap diperiksa oleh mesin29/30. Hasil utama aktual positif, minimal satu bahan positif, biaya sumber di bawah lock, dasar/alokasi samping eksplisit dan total debit-kredit tidak diubah. Form aktual tidak dimuat ulang dari rencana saat validasi gagal. Produk/profil terpadu45 dan perlindungan replay/XID tetap.

Migrasi0034 mengganti hanya validator snapshot_formula_manufaktur28 dan menambahkan helper rilis registri_formula34() tanpa parameter untuk membaca hash versi34. Tidak memberi akses tabel registry. HelperSECDEF tetapowner nonlogin, search_pathpg_catalog, EXECUTE hanyaidentity/A/B. Catalog34 mem-pin body,proconfig,owner danACL. Ready memeriksa footprint,roles,catalog sebelumhelperhash. Validator-only/helper-only/registryinvalid tidak siap. Rowregistryorphan tanpaSQLfootprint tidak mengaktifkan capability34; operator menolaknya dan reader hanya mendukung33.

Snapshot/payload/audit/versi lama tidak diubah. Pembaca kompatibel34 harus dipasang pada33 dan readerlama didrain sebelumbackup/pemulihan/migrasi. Setelah34 atau rencananull tersimpan, rollback memakai pembaca kompatibel34 dengan penulisan dijeda; jangan downgrade data/audit atau kembali ke reader33.

Status bukti:121 unit awal dan10 tes delta terarah lulus; catalog34 dipin dari rehearsal yang rollback. QA independen14kelompok/55varian, installer/idempotensi/gate negatif dan pemulihan33 sintetis PASS. Tidak ada CI penuh atau bukti transaksi hosted. Lihat FORMULA-OPSIONAL34-QA.md dan receipt ringkas untuk batas serta gerbang distribusi.


Pemeriksaan migrasi sintetis menemukan penolakan PostgreSQL saat owner non-login memasang custom GUC melalui ALTER FUNCTION. Seluruh migrasi rollback; 85 tabel, tiga sequence dan snapshot lama tetap cocok. Penanda diganti dengan footprint metadata: helper34 ada atau body validator berbeda dari pin33. Footprint hanya memaksa verifikasi catalogue34/registry SHA; bukan bukti siap. Tidak menambah parameter privilege atau hak aplikasi. Uji migrasi ulang memakai receipt terpisah dan fase kegagalan yang tidak ditimpa saat rollback.
