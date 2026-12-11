# Paket stok siap, Persediaan dan Katalog PPN

Baseline Beta #96: `92f07444a5463cfc00d613507aeb13663aebf90c`. Satu kandidat `rilis/stok-ppn-persediaan-des11`; belum dirilis pada saat catatan ini dibuat.

## Perubahan

- Konversi: stok siap pada tanggal/gudang/formula terpilih, pemakaian SKU gabungan lintas satuan dan sisa enam desimal; lot terpilih diberi label saldo saat dipilih. Average dan pemeriksaan Simpan kanonis tetap.
- Persediaan: kelima tujuan navigasi tetap terlihat; Lihat Stok membuka Kartu Stok dengan barang terfilter. Saldo buku tidak disamakan dengan kelayakan konversi untuk semua tanggal/gudang/status.
- Katalog PPN: persentase efektif dan pemetaan akun lebih jelas, tanpa menebak tarif atau mengubah snapshot transaksi.

## Pemasangan dan rollback

Skema kanonis tetap 0074. Installer resmi `rebuild/tools/conversion_availability_bundle.py` memasang dua facade baca atomik dan memverifikasi seal `dcf6aefc3771362790470239f8076054ea9f87e4d431eb906b56862c14e0604d`. Tidak menambah marker migrasi ke registry inti 71 baris yang tersegel, tidak mengganti registry/writer/tabel kanonis. Nama source SQL `pending_conversion_availability.sql` dipertahankan dari kandidat awal; wrapper dengan pin sumber adalah jalur resmi promosi.

Installer diuji dua kali sebagai no-op exact, instalasi bersih dalam transaksi rollback, dan penolakan footprint parsial. 215 tabel dan registry lama tetap sama. Reader DB existing tidak perlu diganti atau direstart. Rilis: installer tersegel pada dedicated Lajur Beta, lalu sumber web exact. Bila web gagal, #96 masih kompatibel dengan facade tambahan. Rollback utama mengembalikan kode #96; facade boleh dibiarkan tidak dipakai. Penghapusan facade hanya sesudah konsumen baru berhenti dan tanpa CASCADE/restore data.

## Bukti gabungan

- `INTEGRATION-INSTALL.json`: empat kasus installer dan kompatibilitas 0074 lulus.
- `INTEGRATION-PRODUCTION-BUILD.json` dan `INTEGRATION-RUNTIME.json`: Cargo release offline dan runtime produksi dengan source fingerprint; semua worker uji mati.
- `FRONTEND-INTEGRATION-DELTA.json`: tiga kasus frontend terdampak lulus; 30 kasus lain tidak diulang.
- `BROWSER-INTEGRATION97-ACCEPTANCE.json`: Chromium desktop 1366 dan HP390, autentikasi normal, Kartu Stok → Tambah Konversi, 26 lot, pemakaian gabungan dan sisa 0,024999 kg, PPN 12×11/12=11%, Batal tanpa POST bisnis, 213 tabel bisnis tetap.
- Desktop stok/Konversi memakai bukti parsial run COMPLETE sebelum selector header pajak gagal. Kegagalan awal QA adalah selector scaffold tersembunyi, format angka existing, hitungan tautan yang tidak memasukkan halaman aktif, serta rincian DPP yang belum dibuka. Tidak ada patch bisnis untuk mengubah hasil agar tes lulus. Receipt gagal dipertahankan.
- Bukti terarah Tim Dua/Tim Tiga pada commit sumber yang tidak berubah dipakai ulang; tidak menjalankan seluruh suite lagi. Proof awal stok ada di `RESULT.md`/`PROOFS.json`, termasuk penolakan Simpan stale setelah stok berubah.

## Batas

Belum WebKit/Safari, skala 100 ribu/1 juta/10 juta atau konkurensi beban besar. Tidak ada benchmark berulang pada tahap integrasi. PPN p95 sekitar374ms pada fixture dicatat sesuai arahan Ahmad dan tidak menahan paket. Waktu stok sebelumnya adalah runtime debug/transport fixture, bukan Railway. Tidak ada klaim latency produksi atau posting hosted fitur baru. CI penuh tidak dijalankan; targeted required checks dan verifikasi rilis tetap diperlukan.

Fixture runtime masih aktif untuk bukti akhir dan akan dibersihkan sesudah receipt tersimpan; sumber fixture dan bukti tetap disimpan. Tidak ada data Beta/Kledo/produksi diubah untuk QA.
