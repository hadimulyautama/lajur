# DP Pemesanan — rilis #66

Status: **LIVE terverifikasi 6 Desember 2026**, aplikasi `3bd2d79c12e27bf164c6991ceebe39a66eb3c474`, skema0045. Riwayat kandidat dan kegagalan diagnostik di bawah dipertahankan; penutupan rilis ada pada bagian terakhir. Fase dimulai dari baseline aplikasi #65 `6757d3a`, PostgreSQL skema0044; worktree dari checkpoint catatan `e85aba2`. Satu pemilik implementasi; review akuntansi, pajak, arsitektur, PostgreSQL, UI, UX, QA dan SRE terpisah dari keputusan deploy.

## Perilaku dan batas fase

Pemesanan sendiri tidak mengubah jurnal, piutang, stok atau HPP. Terima DP pada detail pesanan membukukan Dr Kas/Bank dan Cr Uang Muka Pelanggan, satu Simpan tanpa draf wajib. Rekening dan akun kewajiban dipilih eksplisit; tidak membuat atau mengubah akun perusahaan pada migrasi. Nomor penerimaan `DPJ-YYYY-nnnnnn` terpisah dari nomor PS dan jurnal `LJ-DPJ-YYYY-nnnnnn`.

Dua penerimaan Rp300.000 dan Rp200.000 atas pesanan Rp1.000.000 menghasilkan DP Rp500.000, sisa nilai pesanan Rp500.000, tanpa piutang atau pendapatan. DP penuh tidak mengubah status pemenuhan barang. Histori DP tetap dapat dibaca saat pencatatan DP dijeda.

Ubah salah catat memakai pembalik dan pengganti atomik; Hapus salah catat hanya memakai pembalik, tanpa menghapus jurnal asal. Tanggal koreksi tetap tanggal sumber dan periodenya harus terbuka. Batal tidak menulis. Pembayaran lain tidak dipindahkan. Hapus bukan pengiriman refund bank.

Pesanan dengan DP positif tidak boleh dihapus atau diturunkan nilainya di bawah DP efektif. Pelanggan tetap setelah pernah ada histori DP, termasuk jika DP akhirnya dibalik. Pesanan tidak boleh diam-diam diubah menjadi berpajak setelah histori DP. Guard server dan bukti deferred berlaku di bawah kunci akar pesanan yang sama.

Fase ini hanya menerima pesanan tanpa instruksi pajak apa pun; tarif nol dan campuran tetap ditahan. Tidak menetapkan status PKP atau menghasilkan Faktur Pajak. Alokasi ke faktur, refund, pengiriman dan tagihan bersumber belum tersedia. Ketika alokasi tersedia nanti, Dr Uang Muka/Cr Piutang; tidak mendebit kas lagi. Jangan memakai writer Faktur Barang lama setelah pengiriman karena writer lama mengeluarkan stok/HPP.

## Mesin bersama dan keamanan

Posting melalui `jurnal_biaya_terutang` → `posting_draf` canonical; pembalik melalui `balik_jurnal_berjejak`. Inner posting16 tetap utuh, wrapper37 mempertahankan antrean nomor dan completed non-DP replay tanpa late lock. Keenam guard request lama21/23/24 dipertahankan. DP mengunci parent dan seluruh key anak sebelum GL; reservasi ditulis setelah kaki jurnal dalam transaksi yang sama. Parent mengikat satu aksi dan payload immutable. Tidak menjanjikan namespace UUID global bagi audit komersial/template nonposting lama.

Tabel baru: counter, akar DP, versi receipt, reservasi; FORCE RLS, tenant FK, append-only, tanpa raw DML actor/identity/System. DP manual tidak memperluas hak Sistem. Source order/version/customer serta actor/principal/OID dibekukan pada receipt. Histori lama tidak dihitung ulang dari master terbaru.

## Bukti yang sudah tersedia

- Discovery native PostgreSQL18.7 `6330ff3`, run47612865847: migrasi SQL berhasil; rollback ke0044 mempertahankan106 tabel/baris/katalog. Run berhenti secara sengaja karena pin masih nol; bukan functional PASS.
- Review PostgreSQL: hanya katalog dp45/order44/stock34/System41/number37 berubah; quote43 dan pemeriksaan lain tetap. SHA SQL45 `ea7d72053c3628f9bbac3efa5f6005543747c7c2aab3cc6b65a0422213e8a7da`.
- `0ed872c`, run47613595998: cold-start nyata44 dan45 PASS, partial/ACL/prasyarat rusak ditolak. Maintenance core tetap SHA `50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14`. Backup/restore106 tabel, migrasi ke110, interupsi SIGTERM dengan UNFROZEN, dan replay installer PASS.
- Run0ed kemudian berhenti pada pembanding fixture yang belum mengenali `audit_draf` sebagai keluaran wajib trigger posting. Oracle dua DP, penomoran, presisi, koreksi dua kali dan Hapus telah dilewati, tetapi run keseluruhan belum PASS. Perbaikan QA menambahkan pemeriksaan satu audit per draf terposting dan histori lama identik; tidak melemahkan SQL.
- Review UI:12 render sintetis desktop/390px dan tema terang/gelap, delapan gambar diperiksa; bukan browser fungsional. Dua P2 diperbaiki: tindakan dekat nomor/status, dan Hapus dibedakan dari pembalik+pengganti. Regresi unit ditambahkan.

## Gerbang yang masih terbuka pada checkpoint kandidat awal

QA fungsional/native exact kandidat final, race, error setelah kaki pertama, restore setelah data, browser entry/Ubah/Hapus/Batal pada HP/desktop; review receipt independen; required checks exact; promosi reader45/DB bridge45 pada satu Beta; cadangan/pemulihan aktual; migrasi0045; aktivasi dan verifikasi SHA/HTTPS/read-only setelah deploy. Tidak ada CI penuh atau transaksi hosted pada tahap ini.

Setelah skema0045, rollback kode hanya ke reader45/bridge45 yang kompatibel, dengan pencatatan DP dijeda; tidak kembali ke reader44. Backup hanya pada volume privat existing; fixture bukan bukti PITR atau pemulihan kehilangan volume. Tidak ada Kledo tulis, data produksi, integrasi atau layanan baru.


## Penutupan rilis #66 — 6 Desember 2026

Aplikasi exact `3bd2d79c12e27bf164c6991ceebe39a66eb3c474`, PR66 READY, web Railway `818859e9-2eac-4b1e-92a3-acc519a6fd70` SUCCESS. DB bridge `da9cfed5cb80035c8e7b683d1662d26a857d164f`, deployment `3be4e06c-335b-46d1-907e-684742071b04` SUCCESS. Hanya root railway.json pada bridge berbeda dari aplikasi, byte-identik konfigurasi PostgreSQL yang disetujui. Skema0045 dan DP aktif; kedua runner Sistem serta penomoran tetap aktif. Dua layanan online tanpa masalah dan staging kosong.

### Bukti kandidat final

- Lima check exact SUCCESS pada empat run terarah: [DP native/browser/operator](https://github.com/hadimulyautama/lajur/actions/runs/47616302131), [regresi Pemesanan](https://github.com/hadimulyautama/lajur/actions/runs/47616302140), [regresi Penawaran](https://github.com/hadimulyautama/lajur/actions/runs/47616302227), dan [unit/presentasi Penjualan](https://github.com/hadimulyautama/lajur/actions/runs/47616302246). Full CI **TIDAK DIJALANKAN**, tidak diperintahkan; tidak ada skip atau bypass.
- 41 checkpoint inti PostgreSQL18.7 dan 40 hasil browser (32 metrik layout + 8 hasil fungsional), empat perjalanan 1366/390 terang/gelap: DP A300.000/B200.000, dua kali Ubah, Batal, Hapus A tanpa perubahan B, nomor, jurnal, cutoff, pajak nol/campuran ditolak, perusahaan/peran/periode, replay/CAS/konkurensi serta kegagalan setelah pembalik sebelum pengganti. Seluruh transaksi memakai fixture sintetis, autentikasi/CSRF dan writer aplikasi nyata.
- 48 draf posting =48 audit baru, histori lama identik. Tidak membentuk piutang, pendapatan, HPP atau gerakan stok. Keenam guard request lama tetap. 168 respons selesai dipasangkan dengan request transport exact; tidak ada origin bisnis tanpa pasangan atau selisih status/key. Permintaan eksternal browser diblokir; seluruh koneksi lab ditutup.
- Perbaikan eligibility Ubah memakai public preview read-only; tidak memberi actor SELECT ke tabel periode privat. Pemeriksaan gagal hanya untuk SQLSTATE bisnis yang diharapkan; kegagalan tak dikenal tetap terlihat.
- Cold-start44/45, prasyarat/marker/ACL rusak ditolak, migrasi interupsi SIGTERM menghasilkan UNFROZEN, installer/replay dan pemulihan sintetis PASS. Restore final110tabel:1.425.787byte, dump0,162detik/restore0,423detik, isi/katalog serta pembacaan dua tenant identik; cleanup terbukti. Angka fixture kecil, bukan kapasitas Railway/PITR.
- QA dan UI independen memberi GO terlingkup exact3bd2; 20 screenshot tersedia pada artefak privat sintetis. Pengujian visual terpisah dari pemilik deploy. Run diagnostik merah terdahulu tetap FAIL, tidak dihitung sebagai kelulusan.

### Promosi dan verifikasi Beta

Reader45 dipasang dahulu pada schema44 dengan DP/runner dijeda; reader lama didrain, bridge45 kompatibel diverifikasi. Operator bersegel melakukan cadangan dan restore karantina di volume privat existing:2.685.661byte/106tabel/3sequence. Migrasi0045 PASS,110tabel, empat tabel baru kosong,105tabel lama nonregistry dan tiga sequence tetap. Tidak mengunduh dump atau mengubah data finansial lama.

Sesudah aktivasi, manifest174berkas aplikasi dan218berkas DB, SHA dan pin katalog45 diperiksa. Sistem dua perusahaan memakai TLS, empat due-list kosong; empat heartbeat baru timbul dari worker biasa. Observer110tabel mengizinkan hanya pembaruan health yang ditentukan;108tabel nonregistry/nonhealth, registry, sequence, binding dan keamanan Sistem tetap. Tidak ada tick/dispatch atau penulisan health manual pada probe.

HTTPS `/health`200, `/login`200, rute Pemesanan signed-out401 dan cache no-store terverifikasi sesudah aktivasi. Sesi browser sah pada Perusahaan Contoh memverifikasi daftar→detail, pintasan Terima DP dengan scroll/fokus, form dan Batal; histori DP tetap kosong. **Entry/Ubah/Hapus hosted belum diuji**; bukti tulis berasal dari fixture, bukan Beta. Tidak mengulang Simpan/Hapus hosted yang pernah ditolak. Tab pengguna dipertahankan; tab pemeriksaan ditutup.

### Cara mencoba dan batas yang tetap

Penjualan → Pemesanan → buka pesanan → Terima DP. Pilih tanggal, rekening penerimaan dan akun kewajiban khusus Uang Muka Pelanggan, isi nominal/ref, baca dampak lalu satu Simpan. Akun tidak dibuat otomatis oleh migrasi; buat akun kewajiban yang benar melalui Daftar Akun bila belum ada. Detail DP menyediakan Ubah/Hapus salah catat berjejak.

Fase ini belum menerima instruksi PPN apa pun (termasuk nol/campuran), belum memasukkan DP pada form awal pesanan, belum mengalokasikan ke faktur atau melakukan refund, dan belum menambahkan Pengiriman/Tagihan bersumber. Hapus DP bukan pengembalian uang nyata. Safari/perangkat fisik, skala besar dan PITR kehilangan volume belum diuji. Rollback minimum reader45/bridge45 dengan DP dijeda; tidak kembali ke44 atau menghapus histori.
