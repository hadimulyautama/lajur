# Paket Penjualan56 — bukti dan gerbang promosi

Status: kandidat lokal; Beta tetap #67/schema0046 sampai receipt promosi menyatakan aktif. Satu pemilik integrasi/rilis: root. CI penuh **TIDAK DIJALANKAN**; tidak ada skip/bypass required check. Referensi kanonis tetap REGISTRI-FITUR.md dan PAKET-PENJUALAN-UTUH.md.

## Source dan izin

Source aplikasi/migrasi yang diuji memakai manifest fixture `d114137e2b31739fcc60b5e90955b11351264857ac491375e57e9c148cb437f5`. Kandidat mengadopsi byte file pin startup yang sama setelah review katalog. Satu delta aplikasi sesudah manifest: dua guard awal `pengiriman_gate.ready/async_ready`, SHA file `0e25cbd7a260211908f8c9b11826d60ee6cb6937af90c59f79b21a2888c9479a`; pin belum sah ditolak sebelum kueri. Sembilan tes startup, review frontend independen, serta preflight nyata TLS A/B/identity, async, health200/signed-out401 lulus terhadap source kandidat. SQL, aktor, hak dan jalur positif tidak berubah.

SQL47–56 dipin pada penjualan47_startup.py. Renderer resmi `fe3e5a8887d0bfaf14238b74ec76926c265b1e9dfa888de877a5b013bcea96a1`; core maintenance `50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14` digunakan tanpa perubahan. Pin bukan aktivasi flag atau izin deploy.

Persetujuan pengguna 6Desember berlaku pada dua facade di fixture terlebih dahulu: business `permintaan_penjualan56(text,jsonb)` untuk A/B; metadata `kontrak_penjualan56()` untuk identity/A/B.26 API internal tetap privat; tidak ada DML langsung atau akses Sistem ke facade bisnis. Instalasi Beta mengikuti gerbang rilis resmi, bukan menyamakan izin fixture dengan penerapan Beta. Metadata47 yang sudah didefinisikan migrasi tetap dibedakan dari dua facade baru.

## Matriks hasil sintetis

| Cakupan | Hasil | Bukti privat pada lajur-penjualan-utuh-runtime |
|---|---|---|
| Native resmi A/B, FIFO/rata-rata, DP→dua SJ berpajak→tagihan+inlineDP | PASS | entry56/617b79bbafdd,6 kelompok |
| Pelunasan/replay, koreksi rekening/referensi, retur dibayar, refund/koreksi/Hapus, batas dibayar per item, fault transaksi | PASS | entry56/3f4156b6cdc0,16 kelompok |
| Browser alur operator A/B pada1366/390 | PASS | qa47/actual56-resume-invoice-a1366-8619412d8ccd; actual56-a390-608de6c95af2; actual56-b1366-871d709973de; actual56-b390-61ab11711e85 |
| P2 detail/riwayat: pemisah aksi, timestamp DD-MM/WIB, label ID pengguna, blok histori | PASS terlingkup | qa47/actual56-p2-readonly-6f14465b0092,16GET/40HTTP; tidak ada POST finansial |
| UI faktur unpaid→Batal Hapus→Tinjau→Hapus | PASS | qa47/actual56-a390-unpaid-delete-ceb2085f9f0f,18HTTP; stok/saldo pulih, jurnal asal utuh+satu pembalik |
| Carry1sen, race same-key/different-key, Hapus unpaid/replay, tenant | PASS | entry56/247d60437435/DELTA22-REPORT.json,10 kelompok |
| Backup fisik+WAL/checksum, restore network-none, operator verify tanpa perubahan,137 tabel/4sequence/OID/ACL/GL/stok/biaya | PASS | entry56/247d60437435/recovery21-75c7ef3c1867; clone dibersihkan |
| Pengguna nonaktif dan periode dikunci setelah preview; cutoff Desember/Jan | PASS | entry56/247d60437435/lifecycle24-f4787ee58a68;3 kelompok, baris precondition dipulihkan; source tak diubah |
| Operator resmi46→56: rollback lock-timeout, backup/restore, migrasi, replay dan legacy | PASS+review independen | operator23/df0eb1683aee;8 kelompok,62 artefak tervalidasi; golden SHA f5a3b74bec0add95795e4c36d6d6e369e8dbfb8e8727ee4d096fe322a1c2154f |
| Unit terarah sesuai berkas berubah | PASS terlingkup | final-units56/report.json;54 entrypoint/71 AST, satu regresi guard diperbaiki; hasil gagal awal dipertahankan |
| Koreksi nominal sah pada faktur dibayar sebagian A/B | PASS | entry56/247d60437435/correction25-65ff0304f738; harga200→150, pembayaran50 tetap, sisa100; kas/stok/HPP/receipt/jurnal asal tetap, replay tanpa efek |
| CI terarah exact GitHub, rollout/backup/migrasi/aktivasi dan smoke Beta | BELUM DILAKUKAN | gerbang promosi berikutnya; belum tayang |

Angka pembanding: stok awal10kg/Rp130.000 (5kg55.000+5kg75.000), jual5kg100.000+PPN11.000, DP33.300, piutang77.700. HPP FIFO55.000/rata-rata65.000. Retur0,5kg membentuk kredit11.100 dengan HPP balik5.500/6.500; refund tidak mengubah stok/PPN/HPP kedua kali. Setelah refund salah dihapus, kredit11.100 kembali, piutang0. Ini tarif/data fixture, bukan kebijakan pajak atau biaya perusahaan nyata.

Kasus dua item111.000/111.000 dengan pembayaran30.000 pada A: menurunkan A menjadi20.000 ditolak tanpa mengalihkan pembayaran ke B. Konkurensi dua penerimaan120 pada tagihan200 menghasilkan satu penerimaan120 dan piutang80, bukan dua penerimaan atau penyesuaian diam-diam. Same-key50 memperoleh satu peristiwa/piutang150.

Cutoff tiny: DP bruto6sen (neto5/PPN1); SJ3 pada31Des mencatat HPP3, pendapatan3, unbilled4 dan UM6; SJ2 pada1Jan melengkapi HPP5/pendapatan5/unbilled6. Tagihan+alokasi pada2Jan mengosongkan AR/unbilled/UM tanpa PPN/HPP/stok kedua. Worker membandingkan SELECT saldo aktual dengan oracle; sampel raw per-cutoff tidak diarsipkan terpisah. Review backend membatasi signoff pada source/receipt, bukan native rerun independen.

Koreksi nominal25 memakai clone cadangan dan mencatat before/after mentah: posisi, ledger, stok fisik, receipt, audit dan tenant lain. Kedua metode biaya lulus; source TLS/Beta tidak diubah. Ini berbeda dari uji penolakan item di bawah pembayaran dan koreksi referensi.

## Histori kegagalan dan perbaikan

- API fixture17 memakai ID root DP yang salah: harness diperbaiki melalui reader resmi. SQL18 menemukan cast gudang kosong pada mode sumber; NULLIF diperbaiki di48/50 dan native19/20 lulus.
- Browser pertama berhenti setelah SJ sudah commit303: detail memakai FOR SHARE pada RO. Konteks detail/preview diperbaiki menjadi snapshot rollback-only; tidak mengulang Simpan. Berikutnya detail tagihan memakai SELECT periode privat; dibuang, aturan dikembalikan ke preview/writer resmi. Dokumen commit yang sama dipulihkan lewat resume, bukan dibuat ulang.
- P2 renderer terkonfirmasi dan diperbaiki. False-positive harness label/gap dikoreksi terhadap kontrak sebenarnya; tidak dianggap bug aplikasi.
- Operator23 percobaan cc47ed3f567b meluluskan delapan check tetapi ekspor rinci gagal sebelum cleanup; sebab Docker cp tidak terukur. Receipt/hasil lama tetap HOLD. Transport bukti diperbaiki dengan bounded JSON/base64/SHA dan cleanup hanya setelah verifikasi;18 tes lokal lulus. Hanya rehearsal ini diulang dengan instance baru untuk bukti yang hilang; df0eb1683aee PASS lengkap.
- Lifecycle24 pertama9fd0297b73cf gagal sebelum intent bisnis karena modul preview mengimpor dependensi web yang tidak tersedia pada image PG. Probe readonly mengonfirmasi Starlette hilang. Native worker memuat kelas preview AST source terverifikasi tanpa impor web; aplikasi/SQL/izin tidak diubah. Percobaan f4787ee58a68 lulus; histori lama disimpan.
- Unit startup46 menemukan probe successor dijalankan saat pin predecessor belum sah. Dua early guard menutup regresi; tidak melemahkan assertion atau mengubah pemeriksaan successor.

## Batas bukti dan aturan rollout

Browser memakai Chromium151/Playwright1.62.0, TLS PostgreSQL verify-full dan proxy origin sintetis menuju ASGI aktual; body dibuffer. Bukan ukuran paint/performa, Railway sesudah login, Safari/WebKit atau perangkat fisik. Tinggi aksi aktif44px di390 terukur; lebar Ubah36,45px dicatat, bukan klaim44×44. Tidak ada transaksi Beta nyata/Kledo/Flow/NPz3, full CI, benchmark besar atau server baru.

Ubah/Hapus ditahan jika dependensi/periode/biaya asal tidak aman. Retur layak jual dan biaya asal yang tersedia diuji; barang rusak, perpindahan tarif lintas DP/penyerahan, dan koreksi pembayaran lintas riwayat retur/refund tetap memerlukan kontrak terpisah. Jangan menyebut paket ini parity seluruh Kledo atau membuka kunci dengan menghapus fakta yang benar.

Promosi: exact source dan check terarah; reader/bridge56 kompatibel46 dengan flag paket mati; drain writer/worker; pastikan project/accounting/service/volume existing, kapasitas dan backup/pemulihan; migrasi atomik47–56 melalui operator tersegel dan dua ACL final; verifikasi tabel114→137, registry43→53, histori lama/proyeksi nullable,3sequence lama+satu identity baru belum dipakai, katalog dan binding Sistem; baru aktivasi dan readback HTTPS/runtime. Rilis tidak selesai sebelum versi aktif terbukti.

Rollback minimum sesudah56 adalah reader/bridge56 dengan flag penulisan paket mati. Jangan downgrade schema/histori, memakai writer46 terhadap fakta56, atau restore cadangan yang menghapus transaksi sah sesudah backup. Dua ACL baru dicabut hanya sebagai maintenance fail-closed yang disetujui; readiness juga dapat gagal. Worker kembali hanya ke konfigurasi lama yang memang sebelumnya aktif setelah drain/validasi; jangan mengaktifkan antrean lama yang sebelumnya dijeda atau menjalankan catch-up manual.
