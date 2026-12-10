# Fondasi validasi dan pemulihan Simpan bersama — kandidat92

Status: siap promosi setelah checks exact; BELUM dinyatakan tayang. Baseline Beta90 `7b17705329c9b07f48e9ce42b33daac4699f1bc5`, schema0073, readerDB73 tetap. Worktree/kandidat retur74 `ab5daae` tetap terpisah dan tidak dipush dari rilis ini.

Penerimaan dan Tagihan/Retur memakai recoveryStore existing yang juga dipakai DP/pembayaran. Catatan browser rusak, tidak lengkap atau tak terbaca menahan transaksi baru; hilang setelah POST menahan workspace yang masih terpasang. Pemulihan valid hanya GET atas klik eksplisit; ACK harus cocok dokumen dan event. ACK sah tetap sukses walau pembersihan storage gagal. Namespace lama per aktor/perusahaan tetap; tidak ada auto-POST/cancel atau klaim pemulihan isi form penuh. Record yang hilang lalu full reload belum dapat direkonstruksi.

Validasi admin/perusahaan delapan caller dan sintaks fingerprint dua caller memakai helper bersama, dengan pesan serta urutan lama. Formatter nominal bersama menangani pecahan dan negatif. Tidak ada SQL, perubahan writer/pembayaran/saldo/jurnal/stok, OpenAPI/DTO DirectInvoice, konfigurasi/hak, dependency, integrasi atau migrasi database.

## Bukti dan gerbang

Review independen backend/frontend lulus secara sumber. Bukti97 business relevan dari100tes kandidat74 dapat dipakai kembali (tiga tes DirectInvoice tidak termasuk). Purchasing final10tes diuji ulang karena tiga kasus dan tipe DirectInvoice tidak dibawa; semuanya lulus. Frontend44kasus exact dipakai kembali; TypeScript dan build frontend versi integrasi lulus. Runtime LinuxARM default release optimized lulus, bukan binary opt0. Delapan skenario bundle nyata Chromium1366/390 dengan HTTP bootstrap/status sintetis lulus: korup memblokir form; mismatch ACK tetap tertahan; keyboard/statusGET; tanpa POST atau request eksternal. Safari/WebKit, perangkat fisik dan hosted setelah login belum diuji. Ini bukan QA PostgreSQL baru; writer yang tidak berubah memakai bukti rilis90.

CI baru shared-recovery hanya business boundary, empat berkas tes frontend yang terdampak dan build frontend; bukan CI penuh/PostgreSQL/deploy. Workflow penuh lama tetap disabled/manual. Push harus di repo privat; checks exact harus lulus sebelum promosi. Railway hanya source branch/SHA web accounting berubah; readerDB/schema/flag/worker tetap. Tidak ada pembayaran atau transaksi uji di Beta. Targeted CI dan live smoke dicatat setelah hasil nyata.

## Rollback

Karena tidak ada migrasi atau fakta baru, source web dapat kembali ke7b17705 bila perlu, dengan reader73/skema0073 tetap dan tanpa restore data. Namespace pending lama kompatibel; jangan menghapus catatan browser atau mengirim ulang transaksi yang belum pasti. Arsip QA/raw tetap privat. Fixture selesai dihapus setelah bukti disimpan dan owner/run diverifikasi.

## Batas

Ini bukan penyatuan penuh mesin pembayaran atau Retur Pembelian langsung. Audit/penerapan domain lanjutan tetap pada kandidat74: shared payment lifecycle termasuk Biaya per item; sumber saldo/DP/kredit dan arah kas tetap adaptor. Retur sumber lain, kontrak tagihan campuran, dan kebijakan pajak eksternal tidak diselundupkan ke fondasi ini. WebsiteID/EN dan aplikasi lain tidak berubah.
