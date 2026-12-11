# Aturan pengembangan Lajur Beta

Keputusan langsung Pak Wahid, 11 Desember 2026. Berlaku sampai aplikasi selesai, selama data masih dummy.

- Kerjakan fitur sampai tes relevan lulus, push, deploy pada satu Beta accounting existing dan verifikasi versi aktif. Tidak perlu meminta persetujuan rutin ulang; persetujuan platform yang wajib tetap berlaku.
- Migrasi rutin tidak wajib rehearsal histori, hash seluruh data, backup/pemulihan penuh atau operator freeze tambahan per fitur. Tetap gunakan target dan versi skema yang tepat serta transaksi atomik agar tidak ada pemasangan setengah jadi. Aturan ini menggantikan syarat tambahan itu pada checkpoint lama selama fase dummy.
- Pak Wahid mengizinkan penghapusan data dummy Lajur Beta bila diperlukan untuk melanjutkan migrasi/rilis. Bukan izin menghapus database, akun akses, layanan lain, Kledo atau data produksi. Bila migrasi dapat berjalan tanpa reset, pertahankan data untuk uji UI.
- Gunakan kembali bukti tes lulus bila kode/artefak, konfigurasi dan cakupannya tetap sama. Uji ulang hanya delta, hasil tak pasti, atau gerbang wajib. CI penuh hanya atas perintah eksplisit untuk run tersebut; targeted required checks tetap berlaku.
- Simpan receipt sebelum membersihkan fixture sintetis yang telah selesai. Jangan mengulang posting yang hasilnya belum pasti.
- Saat beralih ke data nyata, tinjau kembali kebijakan migrasi/cadangan sebelum cutover. Integritas jurnal, audit, isolasi perusahaan, periode dan idempotensi tetap bagian perilaku aplikasi.

## Sasaran performa — keputusan Pak Wahid, 11 Desember 2026

Ralat terbaru: 250 ms adalah sasaran optimasi, bukan syarat mutlak rilis pada pengembangan awal. Upayakan seringan mungkin. Bila setelah pengujian dan optimasi yang wajar hasil masih di atas sasaran, pertahankan hasil pengukuran yang jujur dan lanjutkan pengembangan/rilis setelah gerbang fungsi, integritas, keamanan dan platform yang relevan lulus. Jangan menahan rilis hanya karena sasaran latency belum tercapai.

- Sasaran operasi interaktif normal 250 ms; sasaran p95 API daftar rutin 200 ms tetap dipantau. Laporkan p50, p95, p99 dan maksimum, bukan hanya rata-rata. Ini sasaran engineering, bukan jaminan setiap kondisi jaringan atau klaim versi aktif sudah memenuhinya.
- Optimalkan agar seringan mungkin. Bila operasi tetap lebih lambat, nyatakan penyebab yang sudah dibuktikan, batas pengetahuan, hasil sebelum/sesudah dan peluang perbaikan. Laporan kompleks, ekspor dan batch boleh punya sasaran terpisah yang dijustifikasi.
- Bandingkan dataset, tenant/peran, resource, cache dan konkurensi yang sama. Bedakan HTTP/API, klik ke kerangka/data, SQL, koneksi dan commit. Status sukses transaksi hanya sesudah commit.
- Jangan mengurangi fitur, data, validasi, tenant/RBAC, audit atau akurasi demi angka. Regresi performa yang terbukti tetap diselidiki dan dilaporkan. CI penuh hanya atas perintah eksplisit; gunakan kembali bukti valid dan uji delta yang relevan.
