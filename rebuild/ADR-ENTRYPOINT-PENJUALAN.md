# ADR: Entry point paket Penjualan

**Status:** Proposed — implementasi kontrak tetap privat; aktivasi akses belum disahkan.
**Tanggal:** 6 Desember 2026.
**Pemilik implementasi:** root. Reviewer independen: PostgreSQL dan QA.

## Konteks dan batas

HTTP menggunakan `web._principal` dan koneksi principal manusia/perusahaan yang sah. Dispatcher aplikasi sebelumnya langsung memanggil API47; kelima fungsi yang dibahas tetap mencabut EXECUTE. Audit dan pengujian tanpa perubahan hak membuktikan panggilan tersebut ditolak42501. API45/31 bukan pengganti, dan identitas Sistem/owner tidak boleh dipakai untuk melewati pembatasan manual.

Paket tetap satu rilis. Tidak ada GRANT, pergantian identitas, aktivasi, fixture berhak tambahan, perubahan Beta/data nyata atau CI penuh pada pekerjaan kontrak ini.

## Keputusan desain

1. Tambahkan kontrak SQL56 **privat** `permintaan_penjualan56(text,jsonb)` dengan whitelist26 operasi:18 pratinjau/penulisan dan 8 pembaca. Semua panggilan internal adalah CASE/literal signature; tidak ada SQL dinamis atau nama fungsi dari browser.
2. Konteks manusia/admin, perusahaan dan principal berasal dari `_konteks_pemesanan44` yang sudah dipakai aplikasi. Payload tidak menerima tenant, actor, role, principal atau mode Sistem. Koneksi tetap principal asli; `session_user` tidak diganti ketika fungsi SECURITY DEFINER memanggil helper privat.
3. Fungsi internal47/49/50/53, termasuk lima API yang dibahas dan composer inline, tetap privat. Dispatcher tidak memberikan DML langsung atau hak owner kepada caller.
4. Dispatcher hanya melakukan pemeriksaan baca sebelum Save. Tidak ada XID/tulis/lock eksklusif awal yang melanggar `awal_manufaktur28`; writer yang ada tetap pemilik transaksi atomik, periode, idempotensi, jurnal, audit, stok dan HPP.
5. Envelope hasil tepat `{kind,data}` membedakan preview,object,rows,event. Python memvalidasi whitelist, shape dan kind; tidak fallback ke API privat/legacy apabila entry point baru hilang atau ditolak. Hasil sukses HTTP tetap setelah commit; hasil commit tak pasti tetap memakai nonce yang sama.
6. Metadata menggunakan kontrak privat zeroarg `kontrak_penjualan56()`: hanya map hash47–56. Tidak ada selector, tenant, rahasia, data keuangan, dispatch atau penulisan. Marker56 yang hilang tidak dianggap lengkap.

## Opsi dan trade-off

- Panggilan langsung dengan hak pada lima API internal: tidak diteruskan sesuai batas terbaru; tidak ada perubahan ACL tersebut.
- Dispatcher sempit dengan kontrak akses tersendiri: pilihan rancangan karena whitelist dan pemeriksaan konteks mengikuti pola SECURITY DEFINER existing, sementara internal tetap privat. Ia menambah surface yang harus direview dan diuji, sehingga pembuatan fungsi tidak dianggap izin aktivasi.
- Memakai identitas owner/Sistem atau wrapper publik dengan hak default: dilarang; merusak batas actor/otorisasi dan merupakan jalan memutar.

Metadata hanya untuk identity sempat dipertimbangkan. Reviewer PostgreSQL menyetujui rancangan metadata identity+A/B karena hasilnya zeroarg/hash-only, sesuai registry43–46, dan gate saat ini berjalan pada koneksi identity serta principal. Itu menghindari hopTLS/koneksi identity tambahan. Business dispatcher tetap tidak ditujukan untuk identity. Persetujuan desain ini bukan penerapan izin.

## Perubahan izin yang terpisah dan belum diterapkan

Rancangan minimum yang perlu ditinjau tersendiri:

- EXECUTE `permintaan_penjualan56(text,jsonb)` untuk principal manusia perusahaan A/B yang sah; setiap operasi tetap memeriksa konteks admin aktif.
- EXECUTE `kontrak_penjualan56()` untuk identity dan A/B, hanya metadata.

Diff disimpan sebagai qa/penjualan47/ENTRY56-PERMISSIONS-UNAPPLIED.diff di area review sebagai **UNAPPLIED**, bukan dijalankan, diimpor fixture, atau ditambahkan sebagai hak aktif pada migrasi. Tanpa kontrak akses yang benar-benar disahkan, API56 juga tetap ditolak. Jangan membuat proxy lain, mengubah principal, atau menyalakan gate untuk menghindarinya.

## Gerbang penerimaan

- Review aktual SQL/Python independen: tenant/actor, whitelist, transaksi, audit, retry, rollback dan bentuk hasil.
- Tes transport dan penolakan langsung ke lima API serta dispatcher privat, tanpa hak tambahan.
- Setelah akses resmi disahkan: positif DP → Pengiriman → Tagihan melalui aplikasi dengan role sebenarnya; carry sen dan PPN, tidak ada stok/HPP/pendapatan ganda; browser desktop/HP.
- Registry/katalog/ACL dan pin versi exact; pemulihan serta rollback. Placeholder0 tetap menahan readiness.

Tidak ada klaim GO, push, deploy atau rilis parsial dari ADR ini.

## Implementasi dan bukti revisi56

Kontrak privat SQL56/Python telah selesai dan disambungkan ke tiga adapter aplikasi serta pemeriksaan aksi. Keputusan preview: koneksi principal RR/RW terpisah selalu rollback dan close, untuk mempertahankan helper43/PPN13 yang share-lock tanpa menduplikasi kebijakan. Preview tidak memakai committing connection context, tidak bisa memanggil event dari wrapper; Save membuka koneksi RC/RW baru dan revalidasi asli.

Membership 10 migrasi/136 fungsi mengikuti source exact, tetapi pin katalog runtime tetap 0/failclosed. Laporan QA-JALUR-RESMI-TANPA-GRANT.md mencatat 78 tes source/mock dan 7 checkpoint native, termasuk 14 penolakan SQLSTATE 42501 dan cleanup fixture. Belum ada panggilan facade positif, E2E aplikasi, browser paket final atau izin akses; status keputusan akses tetap Proposed/UNAPPLIED.
