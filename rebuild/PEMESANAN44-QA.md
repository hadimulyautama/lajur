# Pemesanan Penjualan #65 — bukti rilis

Aplikasi exact `6757d3aebf7ab763451518109ec41c139f3d67e5`, PR [#65](https://github.com/hadimulyautama/lajur/pull/65), skema `0044`. Beta accounting yang sama, tanpa layanan baru atau integrasi. Web `616eb67f-a754-4fce-9332-929cb2d95e22` dan PostgreSQL `56796ca0-da0c-464d-bb92-7eb908af177c` SUCCESS. DB bridge `0a58ac0aa881cca2e9b412e9e93345831f57acbc` hanya berbeda root railway.json dari kandidat teruji: bytes konfigurasi PG existing, seluruh objek Git selain root config identik.

## Cakupan dan batas

Pemesanan mandiri atau dari versi Penawaran diterima; snapshot sumber/item dipin, pelanggan sumber tidak diganti diam-diam. Nomor PS otomatis, satu Simpan, Ubah/Hapus berversi, riwayat baca-saja dan daftar server10/20/50/100. Tidak ada jurnal, piutang, kas, HPP atau gerakan stok dari writer pesanan.

Satu accepted quote VERSION hanya untuk satu akar pesanan; Hapus mempertahankan akar dan batas itu. DP, Pengiriman, penagihan dari sumber dan reservasi stok belum termasuk. Fitur ini belum disebut setara penuh dengan alur penjualan Kledo.

Renderer/JS formulir dan SQL normalisasi/perhitungan komersial digunakan bersama Penawaran43; RLS/FK/CAS/request replay/konteks manusia dan audit tetap diperiksa. Tidak ada mesin jurnal baru. Penawaran lama tidak berubah saat pesanan disimpan atau sumber diedit kemudian.

## Bukti sintetis exact

- [47605521970](https://github.com/hadimulyautama/lajur/actions/runs/47605521970): targeted-units dan sales-ui PASS; bukan CI penuh.
- [47605521954](https://github.com/hadimulyautama/lajur/actions/runs/47605521954): regresi Penawaran PG18.7/browser/operator PASS.
- [47605521946](https://github.com/hadimulyautama/lajur/actions/runs/47605521946): 27 pemeriksaan inti PostgreSQL, 20 metrik layout +8 hasil fungsional browser (empat journey1366/390 terang/gelap), native operator/cold-start/migrasi/pemulihan PASS. Tidak berarti28 ukuran perangkat.
- Native membuat/mengubah/menghapus, replay sama/beda payload, pelanggan sumber, sumber immutable, batas satu versi, akses dua tenant, DML langsung ditolak, pencabutan hak, CAS dan race sumber/dua request diuji. 96 tabel nonkomersial/autentikasi tetap setelah browser. Angka/satuan6desimal, diskon dan PPN dibanding oracle.
- HTTP:197 origin events/196 browser events;189 respons selesai cocok method/URL/case/status/transportID, tujuh pratinjau dibatalkan, tambahan favicon404 saja. Tidak ada Simpan hilang. 310 percobaan layanan background Chromium semuanya diblokir403 tanpa DNS/forward; nol unknown/context/WS/error. Tidak diklaim nol external attempts.
- Restore106 tabel, dump1.348.089bytes;0,273s dump/0,783s restore; seluruh baris/katalog/tenant sama, koneksi dan fixture bersih. Ini fixture kecil, bukan benchmark Railway/PITR/volume hilang.
- Review independen: PostgreSQL menutup guard pelanggan dan registry prasyarat; QA mencocokkan raw HTTP/SQL/restore; UI memeriksa8PNG1366/390/terang-gelap (GO, tanpaP1/P2); SRE menilai golden hanya+177definitions/+51ACL, tanpa penggantian objek/hak lama. Semua77constraint/71column tambahan milik objek baru. DelapanPNG bukan seluruh perangkat/Safari.

## Rollout aktual

Reader web44 dipasang dengan Pemesanan0 dan kedua runner0; antrean Sistem aktual kosong, TLS/registry/health200. DB bridge kompatibel diverifikasi209file; log startup resmi56796ca0 menunjukkan existing_installation_verified sebelum listenerTLS. Verifier socket-only sengaja tidak dipakai untuk server online; pemeriksaan online memakai kontrak bridge/gate/scope/TLS tanpa melonggarkan guard.

Operasi native `da5f41b29f7146d0a7def6b4e9a73f4e`, SQLraw `985bd23bed1010a6c264f6312ee111d464a4c982dd0b0d9ae96db9226e1fd70f`; renderer `a74c150cb8f119fad810aa1e6afd44861b797d8519796aa132837904f74e1be6`, maintenance core tetap `50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14`. Backup/internal restore PASS, migrasi102→106,101tabel nonregistry lama tetap/3sequence,4tabel baru kosong dan UNFROZEN. Binding/OID/privilege Sistem tidak berubah.

Aktivasi menghidupkan Pemesanan dan memulihkan dua flag runner asli1. Observer membandingkan semua106tabel/metadata/ACL/sequence terhadap frozen-after, hanya menerima empat heartbeat baru setelah baseline pada dua perusahaan yang sah;104tabel nonregistry/nonhealth tetap, tidak ada penulisan finansial teramati. Tidak memanggil tick/dispatch atau menulis cache secara manual.

HTTPS trusted CA/hostname health200/login200/Pemesanan signed-out401. Hosted sesi sah Perusahaan ContohA: daftar kosong → Tambah → skeleton sebelum data → formulir siap → Batal → daftar tetap kosong. Tidak klik Simpan/Ubah/Hapus hosted, tidak mengubah perusahaan/user tab/Kledo. Entry/koreksi/hapus dibuktikan pada fixture sintetis, bukan transaksi Beta nyata.

## Catatan bukti beku dan rollback

CORE44 memiliki tiga boolean ringkasan lama false untuk browser/cold/operator meskipun directreports BROWSER44/OPERATOR44/COLDSTART43/44 dan review independen membuktikan PASS. Intermediate AFTER44 juga mempertahankan label ringkasan43/102/quote lama; assertion aktual memeriksa106 snapshot sama, receipt migrasi dan final strict106 observer adalah rujukan. Artefak beku tidak diedit. Label laporan diperbaiki pada QA berikutnya; bukan alasan mengklaim tes yang tidak ada.

Setelah skema44, rollback kode harus mempertahankan reader44/bridge44 yang paham FK/pin baru; jangan kembali ke reader43 lama. Nonaktifkan fitur baru bila perlu, pertahankan audit dan transaksi. Backup/karantina tetap privat di volume DB, tidak diunduh. Pemulihan destruktif membutuhkan prosedur terpisah sesuai keadaan data; tidak ada rollback otomatis ke snapshot yang menghapus transaksi baru.

CI penuh tidak dijalankan sesuai kebijakan Wahid. Safari, keyboard semua kontrol44px, scale/performance dan lost-volume/PITR belum dibuktikan. UI P3: qty/sisa mobile dan sumber lebih awal; kalimat daftar perlu diperjelas saat irisan DP/Pengiriman.
