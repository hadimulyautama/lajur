# Perbaikan pilihan Konversi dan loading — 11 Desember 2026

Baseline aplikasi: `15289a6077c1d3eda44861fb264d302d19edc537` (#95), skema 0074. Hanya web/API/frontend berubah; tidak ada migrasi, GRANT, perubahan costing atau penulisan transaksi Beta.

## VERIFIED — CONV96-01

Beta direproduksi melalui Chrome pada Tambah Konversi. Bootstrap 200; `/warehouses` dan `/formulas` 503 dengan pesan modul tidak tersedia. Rust DAO masih mematok seal sementara 0072 `5a6ad0ad…`; sumber migrasi final dan registry kompatibilitas 0074 memakai `12cb15cf…`. Python readiness sudah memakai pin final, sehingga health saja tidak menangkap kesalahan kontrak API ini.

Perbaikan: selaraskan konstanta Rust dengan migrasi final yang sudah disegel di repo. Tetap menolak registry yang tidak cocok; tidak mengambil pin dari environment atau permintaan, tidak melemahkan otorisasi/TLS/RLS. Tes kontrak lintas Python/Rust mencegah pengulangan drift.

`HTTP-READONLY.json`: login normal, pilih perusahaan, shell, bootstrap, Gudang/Formula/Produk/Akun/riwayat serta detail formula melalui ingress → signed Rust → PostgreSQL 18.7 verify-full. Dua perusahaan, hasil kosong sah pada tenant B; header tenant salah/hilang ditolak 409. Semua 213 tabel bisnis identik, 0 jurnal tidak seimbang, 0 POST bisnis. Runtime nonroot, semua worker off. Dependensi fixture uvicorn yang belum tersedia dipulihkan dari cache lokal resmi; bukan perubahan aplikasi atau unduhan paket.

## VERIFIED — LOAD96-02

Panel generik “Memuat data…” dan skeleton kartu di shell lama, shell awal React, enam workspace React dan daftar bersama dihapus dari tampilan. Status screen reader 1 px terpotong tetap ada tanpa ruang layout. Marker lama tetap ada sampai data siap agar Kembali/pemulihan scroll tidak mendahului konten. Kerangka/filter, error, Coba lagi, blokir Simpan dan pemulihan hasil Simpan tidak dihapus. Status pencarian pilihan (“Mencari…”) tetap memberi konteks saat filter berjalan.

Bukti: build TypeScript/Vite lulus; 90 tes frontend terarah lulus, kemudian 4 tes daftar dijalankan hanya untuk delta terakhir. 85 unit Python relevan lulus ditambah 4 shell Retur. Satu pemilihan nama file tes yang salah diperbaiki; bukan kegagalan perilaku aplikasi. Build Rust release offline lulus. CI exact kandidat dan smoke hosted final dicatat terpisah ketika tersedia; CI penuh tidak dijalankan.

## Metode Average

Browser baca-saja mengonfirmasi Perusahaan Contoh A sudah aktif Rata-rata bergerak sejak 03-12-2026. Tidak mengubah metode perusahaan lain, kebijakan buku, harga batch, transaksi historis atau integrasi PadiFlow.

## Rilis / rollback

Satu perubahan source web pada Beta accounting existing sesudah targeted checks hijau. Database tetap 0074; rollback kode ke #95 tidak memerlukan restore data. SHA dan deployment aktif harus dibuktikan sesudah rollout. #95 memiliki bug pilihan di atas, jadi rollback itu memulihkan baseline dengan batas yang diketahui.

Belum diuji di sini: Simpan konversi hosted, Safari/WebKit, kapasitas besar. Angka performa bukan sasaran paket ini. Semua fixture runtime selesai dibersihkan; sumber dan bukti dipertahankan.
