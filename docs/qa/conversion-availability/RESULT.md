# Stok siap dikonversi — handoff Tim Satu

Status: **IMPLEMENTED / VERIFIED pada fixture untuk irisan ini**. Siap review dan integrasi, **bukan RELEASED atau go/no-go paket gabungan**. Basis #96 `92f07444a5463cfc00d613507aeb13663aebf90c`; cabang `fitur/stok-siap-konversi-des11`. Tidak push, PR terpisah, deploy, full CI, atau transaksi Beta. Katalog PPN/tab tidak dimasukkan ke cabang ini.

## Hasil yang dapat dicoba setelah integrasi

Tambah Konversi → pilih Gudang dan Produk/formula → setiap bahan menampilkan **Stok siap pada tanggal itu · Dipakai · Sisa** dalam satuan dasar. Pemakaian SKU yang berulang dijumlahkan lintas baris/satuan memakai integer enam desimal. Hasil aktual tetap diisi sendiri; tidak ada acuan rendemen baru.

Contoh fixture Average: saldo 10.000,025 kg; pemakaian 10.000 kg + 0,001 g = 10.000,000001 kg; sisa 0,024999 kg. Ringkasan menghitung seluruh 26 lot, bukan hanya 20 pilihan pertama. Formula dan pilihan lot memakai tanggal yang sama. Saat tanggal/gudang/perusahaan/formula berubah, respons lama tidak ditampilkan sebagai saldo baru. Cache pilihan mengikuti fingerprint sumber. Saldo pada lot terpilih dilabeli **Saldo saat lot dipilih** supaya tidak disamakan dengan saldo terbaru.

Nol, belum dipilih, sedang diperiksa (ikon dan status pembaca layar), gagal/ulang, dan tertahan dipisahkan. Tidak ada panel Memuat data atau skeleton baru. Angka panjang HP kini tetap utuh, bukan pecah di tengah angka.

Ringkasan bersifat informatif, bukan reservasi/izin posting. Pratinjau dan Simpan kanonis tetap memeriksa seluruh isian, akun, biaya, output, tanggal dan lot di bawah lock. Average tidak diubah; biaya batch unknown tidak dijadikan nol. Tidak ada writer stok/jurnal kedua, stok global lintas perusahaan, atau integrasi PadiFlow.

## Bukti dan batas

| Cakupan | Hasil | Bukti |
|---|---|---|
| Frontend/form/pemulihan | PASS 70 pemeriksaan awal; delta 2 respons usang/Batal, 14 helper respons, 24 pemilih (jumlah antar-run bertumpang tindih) | log FRONTEND-*, output awal sesi 23255 |
| Rust runtime-feature | PASS 5 tes delta; 155 tes lain tidak dijalankan | RUST-RESUMED-PASS.json, RUST-resume-1536.log |
| Native PostgreSQL18.7/TLS/principal asli | PASS saldo ledger, registry tetap, tenant lain ditolak | PG-READ.json |
| Average, SKU kg/g berulang, banyak halaman | PASS 25 lot awal, 26 setelah perubahan stok, jumlah/nilai lewat writer resmi | AVERAGE-SOURCE.json, HTTP-PROBE.json |
| Historis, mikro, periode tutup, stok berubah setelah preview | PASS. P0003 menolak fingerprint lama; permintaan tidak tercatat; tidak dikirim ulang. Periode fixture dikembalikan | PG-DELTA-RESUME.json |
| Baca HTTP tanpa mutasi bisnis | PASS 213 tabel di luar sesi/login identik, jurnal tidak seimbang 0, header lintas perusahaan 409, query tertutup 422 | HTTP-PROBE.json |
| Alur browser masuk aplikasi, pilih konteks, jumlah, tanggal, Batal | PASS Chromium1366/390, tidak ada POST bisnis | BROWSER.json |
| Bundle final + pemilih lot bertanggal + label snapshot + angka utuh | PASS Chromium390/1366, API pilihan lot26, overflow0 | BROWSER-CANDIDATE-FINAL.json, browser/CANDIDATE-FINAL-* |
| Rollback tambahan pembaca | PASS drop di transaksi lalu rollback, kedua registry kanonis tetap dan reader kembali | ROLLBACK.json |

Tidak diuji: Safari/WebKit, runtime Beta fitur baru (belum dirilis), beban 100 ribu/1 juta/10 juta dan konkurensi beban tinggi. Perubahan stok dari koneksi kedua diuji antara preview dan Simpan; penguncian writer tetap mesin existing, bukan implementasi race baru. Review independen/go-no-go integrator dan pemeriksaan kandidat gabungan masih diperlukan.

Kompilasi tes pertama OOM pada cap1GB, terkonfirmasi Docker; dilanjutkan dari cache yang sama pada1,5GB dan5 tes lulus. Tidak menaikkan resource Beta. Bootstrap lama yang menyalin auth kontainer lain ditolak sebelum berjalan; fixture ini memakai kredensial acak baru. Kegagalan harness/fixture dan rekonsiliasinya disimpan, tidak disembunyikan atau dihitung sebagai PASS.

## Performa — tidak diklaim mencapai target

- SQL tunggal awal 28,667ms pada tenantA/satu bahan: **bukan p95** atau before/after.
- API langsung di dalam fixture debug PG18.7, cap0,5CPU, satu pengguna, 26 lot/dua baris bahan: 12 sampel, 11 hangat. p50 hangat400,918ms; p95/p99479,7ms; maksimum479,7ms. Sasaran200/250ms **belum tercapai** pada profil ini. Ini bukan Railway atau profil rilis representatif.
- Klik formula→angka pada browser awal: 2.123,6ms desktop /2.620,8ms HP, termasuk jembatan HTTPS→Docker uji dan pemuatan formula; tidak boleh dibandingkan langsung dengan latency API tadi.
- Query count internal, p95 SQL, CPU/RAM per request, dan atribusi koneksi/guard/render belum diukur. Tidak mengklaim penyebab angka400ms.
- Satu batch untuk semua bahan; costing state sekali per request, sumber SKU berulang sekali; tidak mengambil seluruh lot ke frontend demi ringkasan. Helper kanonis masih dapat membaca histori costing tenant; skalanya perlu profil terpisah. Tidak memasang cache saldo turunan atau mengurangi validasi demi target.

Batas operasi existing tetap berlaku: maksimum20 bahan/100 alokasi lot dan basis planner10000 lot, serta batas jumlah kanonis. Pembacaan ini tidak memperluas kemampuan operasi tersebut; validasi penuh tetap pada preview/Simpan. Uji lot di sini25/26, bukan10001.

## Integrasi dan rollback

1. Integrator memegang satu kandidat/rilis bersama PPN dan tab. Rekonsiliasi HEAD sebelum cherry-pick; jangan deploy cabang ini sendiri.
2. Titik bersama: enum/routing RPC di `backend/src/persistence/dao/receiving.rs`. Perubahan hanya satu varian baca dan pemilihan registry/SQL; anggaran koneksi, TLS, identity, transaksi tulis dan SQL writer tetap. File lain milik modul Konversi, ingress-nya dan kontrak terpisah.
3. `backend/migrations/pending_conversion_availability.sql` adalah ekstensi baca **belum diberi nomor migrasi formal**. Integrator menetapkan nomor/registry compatibility pada paket, bukan menyalin ke Beta tanpa jalur migrasi. Native SHA256 SQL `140e57aba9f7748af247a8efff1c8f653aa846000e86e27a3d2cb5543df1c8a4`; registry reader baru `dcf6aefc3771362790470239f8076054ea9f87e4d431eb906b56862c14e0604d`.
4. Tidak mengganti fungsi/seal `%lot72`: registry lot tetap `12cb15cffbc9618109742d7a35491b84011f7e48bbb08a735bb84839a73aa0fc`; financial74 tetap `71f8d9ca93e8342b93edfa37a6495a0daa0c8c4342048846c54d7e67d58db206`. Ekstensi punya gate sendiri; bila belum terpasang/tidak cocok, pembaca gagal503, tidak mengarang saldo0.
5. Pasang ekstensi baca melalui migrasi paket yang sah/kompatibel sebelum frontend baru memerlukannya. Tambahan fungsi tidak mengubah tabel bisnis dan terbukti menjaga registry lama. Jangan mengulang migrasi74. Rollback kode berupa pembalikan **delta** ini pada kandidat gabungan, jangan checkout seluruh file bersama ke versi lama. Pembaca tambahan bisa dibiarkan tidak terpakai; pelepasan setelah konsumen berhenti tidak memerlukan restore transaksi.
6. Build produksi dan QA delta kandidat gabungan, required checks yang relevan serta persetujuan platform tetap milik integrator. CI penuh belum diminta/dijalankan. `PROOFS.json` mengikat bukti per irisan. Cleanup runtime ditutup di `CLEANUP.json`; sumber fixture dan bukti dipertahankan.
