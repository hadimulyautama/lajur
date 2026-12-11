# Sasaran latency yang berlaku

Ralat langsung Pak Wahid, 11 Desember 2026: 250 ms hanya target optimasi, tidak mutlak untuk pengembangan awal. Upayakan jika bisa. Bila sesudah tes dan optimasi yang wajar target belum tercapai, terima hasil nyata, dokumentasikan dan lanjutkan rilis yang aman; jangan menjadikan target latency saja sebagai penghalang rilis.

Operasi interaktif normal: sasaran 250 ms. API daftar rutin: sasaran p95 ≤ 200 ms. Ukur p50/p95/p99/maksimum beserta error, ukuran sampel, resource, dataset dan konkurensi. Operasi berat bisa memiliki target terpisah. Integritas, hak akses dan ketepatan hasil tetap wajib; jangan mengurangi pekerjaan hanya untuk memperbagus angka.

Versi aktif belum diklaim memenuhi seluruh sasaran. Hasil komponen metadata bukan latency HTTP atau waktu sampai data tampil. Skala 100 ribu, 1 juta dan 10 juta transaksi serta 1/5/10/25/50/100 pengguna tetap cakupan audit yang belum terbukti selesai.
