# Old30 ↔ new72 — prepared only, belum dijalankan

Hot-pair telah lulus terpisah dalam `LOT72-INDEPENDENT-HOTPAIR-PG.json`. Dua berkas berikut baru dipersiapkan untuk review root dan AST, tanpa DB call/setup/write:

- `tests/supplier_money71/independent_browser/lot72_old_new_lock_pg.py`
- `tests/supplier_money71/independent_browser/lot72_old_new_lock_child.py`

Default driver tidak membuat Client. Eksekusi memerlukan `--execute-reviewed`, slot default72 eksklusif, source/schema16b6 yang sama dan baseline74. Semua transaksi memakai genuine lajur_pilot_a + TLS verify-full; observer koneksi terpisah READ ONLY. Tidak memakai owner, SET ROLE, private tail, GRANT, DML langsung, policy baru, runtime, atau browser.

Setup baru khusus QA melalui writer publik: empat gudang berbeda, empat barang bahan baku dan empat produk manufaktur berbeda, profil1300/5100, serta empat pembelian3kg/Rp18.000. Seluruh dua belas ID gudang/bahan/hasil antar writer harus disjoint. Policy existing dipakai melalui preview resmi tanpa diubah. Empat jurnal pembelian sumber akan menetap: baseline sesudah setup78, tidak diklaim kembali74.

Kasus pertama old30 lebih dulu, kasus kedua new72 lebih dulu. Preview keduanya dibuat sebelum satu bounded pair berjalan. Writer pertama menjalankan BEGIN→writer publik→SET CONSTRAINTS ALL IMMEDIATE→pg_sleep0,4→COMMIT; writer kedua berjalan pada pair gudang/SKU lain. Batas lock4s/statement5s/case<10s. Tidak ada retry pada reject atau hasil tak pasti.

Observer mencatat pg_blocking_pids, wait_event, pg_locks. Kunci auxiliary dihitung dengan fungsi PostgreSQL standar `hashtextextended('lajur/lot72/company/'||tenant,72)` dan dipetakan ke classid/objid/objsubid. PASS membutuhkan waiter locktag sama persis dengan key auxiliary itu dan holder nyata, bukan pair lock bersama atau kesimpulan dari waktu tunggu saja. Kedua writer harus commit tanpa deadlock. Reject yang diketahui dicatat sebagai partial proof dan tidak disamarkan sebagai PASS.

Cleanup hanya empat parent konversi QA baru, urutan kebalikan commit, via public33/public72. Sumber pembelian/master tetap. Bila dependency canonical menolak penghapusan, STOP dan catat IDs; jangan force, hapus fakta, atau mengubah sumber lama. Jurnal/GL/stok agregat harus kembali baseline sesudah setup78. Hasil ini bukan browser/HTTP atau Beta.

Gerbang review tersisa: tinjau semua argumen public master/purchase serta kontrak preview old30/public33, dan tentukan slot sebelum eksekusi. Belum ada bukti runtime untuk kedua kasus old/new ini. Receipt root-run nanti: `LOT72-INDEPENDENT-OLD-NEW-LOCK-PG.json`.

Revisi root: setiap pasangan kasus/kind memiliki gudang, bahan, hasil, dan pembelian sendiri: old_first_old/new serta new_first_old/new. Tidak ada reuse antar ronde agar penghapusan canonical33 tidak diblokir ordinal dari ronde berikut. Child protocol tidak berubah.
