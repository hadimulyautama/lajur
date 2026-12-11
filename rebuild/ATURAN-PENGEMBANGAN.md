# Aturan pengembangan Lajur Beta

Keputusan langsung Pak Wahid, 11 Desember 2026. Berlaku sampai aplikasi selesai, selama data masih dummy.

- Kerjakan fitur sampai tes relevan lulus, push, deploy pada satu Beta accounting existing dan verifikasi versi aktif. Tidak perlu meminta persetujuan rutin ulang; persetujuan platform yang wajib tetap berlaku.
- Migrasi rutin tidak wajib rehearsal histori, hash seluruh data, backup/pemulihan penuh atau operator freeze tambahan per fitur. Tetap gunakan target dan versi skema yang tepat serta transaksi atomik agar tidak ada pemasangan setengah jadi. Aturan ini menggantikan syarat tambahan itu pada checkpoint lama selama fase dummy.
- Pak Wahid mengizinkan penghapusan data dummy Lajur Beta bila diperlukan untuk melanjutkan migrasi/rilis. Bukan izin menghapus database, akun akses, layanan lain, Kledo atau data produksi. Bila migrasi dapat berjalan tanpa reset, pertahankan data untuk uji UI.
- Gunakan kembali bukti tes lulus bila kode/artefak, konfigurasi dan cakupannya tetap sama. Uji ulang hanya delta, hasil tak pasti, atau gerbang wajib. CI penuh hanya atas perintah eksplisit untuk run tersebut; targeted required checks tetap berlaku.
- Simpan receipt sebelum membersihkan fixture sintetis yang telah selesai. Jangan mengulang posting yang hasilnya belum pasti.
- Saat beralih ke data nyata, tinjau kembali kebijakan migrasi/cadangan sebelum cutover. Integritas jurnal, audit, isolasi perusahaan, periode dan idempotensi tetap bagian perilaku aplikasi.
