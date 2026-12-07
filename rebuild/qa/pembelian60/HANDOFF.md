# PPN Tagihan Pembelian — kandidat schema0060

Belum push/deploy. Integrasikan dengan Neraca Saldo dan Cetak Biaya dalam satu paket. Beta tetap #70 sampai gerbang gabungan selesai.

## Kontrak

- PPN per item: tanpa PPN, termasuk, atau belum termasuk; pilihan PPN Masukan atau PPN menambah nilai persediaan harus eksplisit. Referensi header dibekukan sebagai `referensi_bukti` setiap item sebagaimana Biaya09; nomor faktur pemasok tidak dianggap bukti Faktur Pajak.
- VAT baru hanya bila **tanggal sebenarnya faktur = penerimaan**. Ini batas kemampuan sementara, bukan aturan pajak atau persetujuan pengguna untuk menggeser tanggal. Tanpa PPN lama tetap mendukung faktur lebih dahulu. Penerimaan/tagihan terpisah tetap gap.
- Item `nilai` tetap biaya persediaan untuk costing29, `nilai_dasar` neto uang, `nilai_input` input asli, `ppn` pajak, `bruto` kewajiban. `dasar` tetap kode satuan. Header `total` bruto AP. PPN Masukan dipisahkan; nonkredit menambah biaya stok, bukan beban langsung.
- Empat field canonical legacy dan snapshot/payload noVAT tetap; mode tanpa pajak tidak menambahkan default baru ke SQL payload. Nilai inklusif saat Ubah/Duplikat dipulihkan dari input asli, bukan biaya stok.
- Resolusi memilih versi terakhir efektif dahulu lalu menolak metode/perlakuan yang belum didukung; tidak fallback. Pembulatan HALF_UP per item; neto nol ditolak. Nol PPN tetap memiliki snapshot berbeda dari tanpa PPN.
- Tidak ada writer jurnal kedua: `posting_draf` dan `balik_jurnal_berjejak` tetap. Bridge biaya29 efektif dipertahankan. Pembayaran tetap menggunakan bruto dan setiap riwayat pembayaran (termasuk dibalik) menahan Ubah/Hapus.

## SQL, akses dan konkurensi

Migrasi `0060_ppn_pembelian.sql` SHA256:
`1420b1c54064729cd54fc8878f8e57020ecf833d87664816db60f84704a3e1fb`.

Tujuh penggantian tubuh fungsi26 memeriksa SHA sumber pendahulu dan atribut/OID/ACL. Enam fungsi baru: lima helper privat dan satu registry baca; hanya registry mendapat EXECUTE aplikasi/identity/automation group. Tidak ada grant fungsi bisnis baru.

Writer mengambil semua lock produk/profil existing26 terlebih dahulu. Hanya bila ada PPN Masukan, helper mengambil SHARE tabel profil **NOWAIT**, lalu SHARE akar pajak berurutan. Master yang sedang menulis menghasilkan55P03/no-write; UI memetakan409 dan mempertahankan input. Guard akun memeriksa semua profil tenant termasuk nonaktif, histori akun persediaan, aset debit leaf aktif, dan hierarki Kas & Bank existing1100. Lock ini menjaga konsistensi saat commit; **bukan larangan permanen atas pemetaan master setelah transaksi**. Kontensi tabel dapat terjadi antartenant. Tidak mengklaim seluruh sistem bebas deadlock.

Successor60 memetakan satu expected hash query pendahulu tanpa mengubah pin historis. Native expected catalogue `50d864c4e4bade387f41478a32c86d6fb530cd042a755cb915de09172163b3c0`; system catalogue tidak berubah. `verify_pilot` mendahulukan60; gate59 dispatch ke60 berdasarkan footprint terlepas dari flag tulis.

## Bukti yang tersedia

Runtime privat lokal: `/Users/wahidnurhani/Documents/Codex/2026-11-25/task/lajur-ppn-pembelian-runtime/`.

Final fixture baru: `native60/e1633e0f17c7`, PostgreSQL18.7 arm64, CID `e6d8d365d0d1e46bedaec304769ff52e59898af226f1328649687a3c3591f9bd`, loopback65486, database `sales56_fixture`, manifest `FIXTURE60-FINAL.json`. Bukan database hosted. A FIFO dan B AVERAGE adalah kebijakan fixture existing; tidak diubah.

- Fresh backup58 `pg_verifybackup` PASS, exact59 lalu migrasi60 rollback/commit;142 tabel fakta lama tetap; kelima helper privat ditolak identity/A/B/System group. Raw `migration60-final.stdout.private.json`, `calibration60.final.json`.
-61 unit Pembelian/Pembayaran/PPN/UI dan7 unit successor/startup PASS; bukan full CI.
- `financial60/receipt.json`:8 kelompok memakai adapter Python aplikasi dan public SQL dengan login A/B asli serta gate60 native terpaku, **bukan HTTP/browser posting**. Stok Rp1.272.000 + Masukan Rp110.000 = AP Rp1.382.000. Koreksi Rp1.372.000/Rp121.000/Rp1.493.000, Hapus berjejak, replay, isolasi, pembayaran Rp382.000/sisa Rp1.000.000 dan pembalik.
- `financial60/READBACK-CORE.json`: seluruh jurnal aktual sumber/inverse/pengganti/hapus/bayar/balik, jejak stok per SKU, snapshot sumber tetap dan receipt tepat satu. SHA256 `4f1f5a02e0fe36f1c4eeda19e60369e1cb4f04563ac284008ff2ffafcd93fd85`. Intermediate pembayaran dilabeli rekonstruksi dari receipt immutable, bukan tangkapan pada waktu kejadian. Reviewer akuntansi independen telah memeriksa oracle.
- `edges60/receipt.json`:7 kelompok literal pembulatan (2×5sen10%=2sen), nol vs tanpa PPN, latest unsupported, profil NOWAIT/no-write dan retry request sama, replay bersamaan, invoice unik bersamaan, legacy F<P, publikasi akar pajak terblokir hingga commit/frozen snapshot.
- `cost-bounds60/receipt.json`:5 kelompok public preview5kg: FIFO kredit/nonkredit Rp50.000/Rp50.000; AVERAGE Rp75.000/Rp80.500 dari stok Rp300.000/Rp322.000. Rasio input0,4sak×25=10kg. Kutipan tidak menulis. Hapus bersejarah bayar ditolak, Hapus katalog diarsip membalik persis, expired/gap menolak tanpa fallback.
- `period60/receipt.json`: public preview pada periode fixture terkunci ditolak/no facts; konfigurasi periode dipulihkan persis. App tidak diberi SELECT/GRANT periode; perubahan fixture setup dilakukan terpisah oleh pengelola fixture.
- `startup60-resume/receipt.json`: dua siklus ASGI aktual memakai koneksi TLS asli: health/login200, signed-out Pembelian401, flag PPN1 maupun0, semua worker mati. Tidak financial POST.

Kegagalan DEV pertama (alias SRF `v` menabrak variabel numeric26) ditemukan sebelum dokumen finansial pertama; receipt tersimpan. Fixture DEV diperbaiki untuk diagnosis dan berlabel PATCHED_DEV_NOT_FINAL. **Seluruh kelulusan di atas berasal dari fixture FINAL baru dan migrasi bersih**, bukan substitusi checksum DEV. Dua masalah observer berikutnya (tanggal successor katalog harus masa depan; quote numeric-string) diperbaiki tanpa mengulang posting yang sudah sukses; ATTEMPT1 dipertahankan.

## Tertunda dan promosi

- SRE memegang satu rehearsal resmi baru untuk raw golden maintenance59/60, backup/restore/quarantine. Tidak duplikasi oleh backend.
- QA independen HTTP/browser desktop/HP pada kandidat gabungan, exact targeted checks, health guard flag1/schema59 root, dan promosi satu Beta belum selesai.
- Belum WebKit atau hosted after-login VAT posting. Tidak ada financial POST Beta, migrasi hosted, push, deploy atau CI penuh dari pekerjaan ini.
- Flag baru `LAJUR_PPN_PEMBELIAN_ENABLED`:0 saat reader60 dipasang,1 hanya sesudah migrasi/gerbang selesai. Reader60 tetap wajib sesudah migrasi60 walau flag0. Rollback kode harus pembaca60 yang kompatibel, **bukan reader59**; rollback DB hanya lewat cadangan/prosedur rilis yang tervalidasi.
