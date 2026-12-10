# Kandidat74: bukti lokal inti bersama, belum rilis

Baseline kode90 `7b17705329c9b07f48e9ce42b33daac4699f1bc5`, skema0073 tidak diubah.

- Rust business delta:100 PASS,10 di luar filter. Mencakup caller guard/fingerprint, DTO DirectInvoice dan batas domain DP, SupplierMoney serta Lot. Receipt `RUST-UNIT-f3f43277256e.json`; sourcehash dalam receipt. Container compiler offline milik run ini sudah dihapus dan diverifikasi.
- Frontend delta awal:4file42 kasus PASS (Receiving ReceiptForm, Purchasing DocumentForm, money, legacyRecovery). Sesudah dua kasus app-entry ditambahkan, hanya file legacyRecovery yang diulang:13PASS,0FAIL. Total44kasus frontend unik untuk cakupan ini. Bukan44kasus PostgreSQL.
- TypeScript `tsc --noEmit`:PASS.
- Vite production build:PASS,127modul; Bootstrap/Sass deprecation warnings existing, bukan build failure. Tidak mengubah dependency atau lockfile.
- Review independen backend dan frontend: tidak menemukan perubahan kontrak guard/error order atau masalah baru yang menghalangi irisan recovery. Review ini tidak menggantikan uji browser/PostgreSQL.
- Raw evidence dan source pins dipertahankan privat/lokal. Hash manifest source: 35730a635c8f0f8952bdfee1aa3eaceae6c59226a16e8843de5b8766452923c3.

Belum diuji: SQL74/writer dan migrasi/restore74; browser nyata HP/desktop final74; hosted setelah login; Safari/WebKit; dukungan seluruh lifecycle pembayaran dan semua jenis retur. DirectInvoice74 masih kontrak/DTO, bukan fitur siap. Tidak ada fullCI, push, deploy atau transaksi Beta dari bukti ini.

Kegagalan awal harness Rust (fixtureJSON kompilasi belum disalin) dan kegagalan tooling path lokal telah direkonsiliasi; tidak diklaim sebagai tes bisnis gagal atau kelulusan DB. Hasil lama tidak dihapus. Dua modul lama baru memakai shared recovery store untuk ID-only/status: tidak ada replay/cancel otomatis atau jaminan pemulihan field setelah storage dihapus.
