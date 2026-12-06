# DP Pemesanan — kandidat #66

Status: kandidat, belum tayang. Baseline aplikasi #65 `6757d3a`, PostgreSQL skema0044; worktree dari checkpoint catatan `e85aba2`. Satu pemilik implementasi; review akuntansi, pajak, arsitektur, PostgreSQL, UI, UX, QA dan SRE terpisah dari keputusan deploy.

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

## Gerbang yang belum ditutup

QA fungsional/native exact kandidat final, race, error setelah kaki pertama, restore setelah data, browser entry/Ubah/Hapus/Batal pada HP/desktop; review receipt independen; required checks exact; promosi reader45/DB bridge45 pada satu Beta; cadangan/pemulihan aktual; migrasi0045; aktivasi dan verifikasi SHA/HTTPS/read-only setelah deploy. Tidak ada CI penuh atau transaksi hosted pada tahap ini.

Setelah skema0045, rollback kode hanya ke reader45/bridge45 yang kompatibel, dengan pencatatan DP dijeda; tidak kembali ke reader44. Backup hanya pada volume privat existing; fixture bukan bukti PITR atau pemulihan kehilangan volume. Tidak ada Kledo tulis, data produksi, integrasi atau layanan baru.
