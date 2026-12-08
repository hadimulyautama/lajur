# Satu alur Pembelian, adaptor jenis barang

Keputusan Pak Wahid, 8 Desember 2026: jangan membuat mesin Penawaran, Pesanan, Penerimaan, Tagihan, pembayaran dan pembalik yang berulang untuk Produk dan Aset Tetap. Perbedaan perlakuan barang ditangani adaptor bertipe tetap. Bukan alasan untuk mengganti framework, membuat posting kedua, atau mengubah fakta lama.

## Temuan pada kandidat, belum di Beta

Review independen `backend_quote75_contract` mengonfirmasi bahwa prototipe `group65.sql` mengulang reducer saldo dan cabang DP/alokasi/bayar/pembalik pada `0062/0027`. Memakai `posting_draf` yang sama saja belum cukup untuk menyebutnya satu mesin pembayaran. Prototipe ini **belum layak dipromosikan** dalam bentuk tersebut. Simpan sumbernya sebagai bahan refaktor; jangan memasangnya sebagai migrasi atau menguji ulang transaksi lama.

Ada pula bug pembaca: settlement induk tidak masuk saldo anak legacy. Invoice100juta − alokasiDP20juta − pembayaran30juta harus menyisakan utang50juta pada satu induk. Saldo100juta pada daftar anak salah; jangan menyalin pembayaran atau membuat jurnal penyelaras untuk menutupnya.

## Kontrak bersama

- Satu header/versi/baris/sumber komersial dan satu alur tahap; jenis dokumen berbeda dari jenis barang. Pemasok, nomor, tanggal, harga, snapshot dan relasi sumber tidak ditentukan adaptor barang.
- Sumber tagihan bertipe `stok` atau `aset`, tenant-komposit, memberi versi, pemasok, nomor/tanggal, jatuh tempo, akun utang, total dan status aktif. Nilai berasal dari dokumen sah yang dikunci, bukan bebas dari browser. FK dan keunikan wajib tetap kuat; tidak ada SQL dinamis dari nama tabel pengguna.
- Inti pembayaran existing `0027` diperluas melalui resolver sumber tersebut. Satu pembaca saldo, validasi, receipt, writer pembayaran dan pembalik untuk kedua jenis. DP/alokasi memakai kontrak existing `0062` yang diekstrak ke inti settlement bersama, bukan salinan baru di65. Histori/ID/payload pembayaran lama tetap dapat diverifikasi.
- Aturan source khusus dipanggil di dalam transaksi yang sama: stok menjaga gudang, satuan, valuasi dan mutasi; aset menyiapkan/menautkan identitas unit pada pengakuan sah serta basis penyusutan. Keduanya memakai inti jurnal, periode, retry dan audit yang sama.
- Pembayaran hanya di induk tagihan. Register/unit tidak menjadi tagihan baru; detail unit menaut ke induk. Identitas aset baru pada pengakuan, bukan Penawaran/Pesanan/DP atau penerimaan belum diakui. Tidak ada jurnal pengakuan induk tambahan bila keseluruhan sudah dicatat jurnal unit.

## Mengapa perlu adaptor, bukan memanggil stok memakai data aset

`0027_pembayaran_pembelian.sql`: FK `pembayaran_pembelian.tagihan_id` langsung ke `pembelian_barang_stok`; `_snapshot_pembayaran27` memakai ROWTYPE stok. `0026` juga menghasilkan gerakan stok dan menuntut profil/gudang. Jangan membuat produk atau gudang semu supaya aset lolos. `0062` sebaliknya mengikat perolehan ke satu register. Perluasan dilakukan pada kontrak sumber tagihan dan settlement; mesin stok/penyusutan tetap digunakan.

## Gerbang refaktor dan uji

1. Pertahankan kontrak publik/receipt dan hasil legacy stok serta aset, termasuk penolakan hak/periode dan replay setelah error.
2. Buktikan kedua adaptor melalui satu entrypoint pembayaran dengan fixture dua tenant; tidak ada writer settlement baru yang tersisa di jalur65.
3. Invoice100/DP20/alokasi20/bayar30 => register bernilai100, DP0, utang50, kas keluar50. Pembalik pembayaran memulihkan utang80 tepat sekali; bukti bank tidak dihapus. Jangan menyamakan pembatalan rekonsiliasi dengan pembalik pembayaran.
4. Dua unit model sama dan pembelian berikutnya menghasilkan identitas berbeda tepat sekali; transaksi gagal di unit terakhir rollback seluruhnya. Quote/order/DP0register,0pengakuan. Tagihan asli tidak diberi suffix perunit.
5. Pembaca parent/child, laporan, nomor jurnal, worker dan readiness harus memahami sumber yang sama; tidak menutup selisih dengan jurnal atau pembayaran tambahan. Regresi rencana penyusutan sebelum jurnal pertama tetap wajib.
6. Rute/UI satu workspace, HP/desktop, CSRF/tenant/peran, Batal tanpa tulis. Migrasi dan pemulihan exact serta rollback kompatibel sebelum rilis. Tidak ada CI penuh atau transaksi Beta untuk QA.

Status: review statis selesai; kontrak ini menggantikan rencana settlement terpisah pada prototipe65. Generalisasi writer, pengujian runtime integrasi dan rilis **belum selesai**. Beta terakhir terverifikasi tetap#73/skema0064. Tidak ada izin atau gerbang yang dilonggarkan.
