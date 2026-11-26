# Faktur Jasa dan Piutang

Faktur Jasa dan PPN Jual sudah tayang sejak PR13–14 untuk jasa nonstok yang telah diberikan, dalam rupiah. Barang, persediaan, pengakuan HPP, pelaporan pajak, koreksi faktur/retur, uang muka, proforma, termin, dan penggabungan dokumen tidak termasuk. Tidak memindahkan dana di bank. Jangan memakai data pembukuan sungguhan.

- Faktur memakai nomor terpisah dan unik per perusahaan, tanggal, jatuh tempo dan referensi, pelanggan aktif, serta satu atau lebih jasa aktif yang dijual.
- Simpan draf tanpa dampak ke saldo. Posting mengunci snapshot SKU, satuan, akun, harga dan nama saat dipakai. Jika versi jasa berubah sebelum posting, tinjau ulang draf. Jasa tidak menulis stok atau HPP.
- Posting satu jurnal: debit Piutang Usaha, kredit pendapatan. Terima pembayaran dengan jurnal terpisah: debit rekening kas/bank, kredit akun piutang asal. Jumlah penerimaan tidak boleh melebihi sisa. Tanggal, akun, hak perusahaan, periode dan kunci idempotensi diperiksa di server.
- Uji dua jam jasa contoh × Rp500.000. Sebelum penerimaan piutang Rp1.000.000, setelah Rp400.000 masuk saldo Rp600.000; umur piutang dihitung dari jatuh tempo. Rekonsiliasi mengenali jurnal yang bersumber dari modul ini saja.
- Koreksi satu penerimaan sudah tayangPR21. Berikutnya fondasi barang/persediaan/HPP; koreksi faktur dan bukti tetap alur tersendiri. DP dan termin terpisah dari ringkasan tagihan serta Faktur Pajak gabungan.

## PPN Penjualan (live PR14)

PPN per item bersumber dari versi bertanggal pada katalog **Jual** milik perusahaan. Pilih tanpa pajak, harga termasuk, atau harga belum termasuk; tidak ada tarif otomatis. Pengakuan menambah satu akun PPN Keluaran di jurnal yang sama, sedangkan piutang memakai nilai bruto dan penerimaan hanya mengurangi piutang. Versi, tarif nominal, faktor, acuan, dan pembulatan dibekukan ketika posting. Rincian memakai pembulatan ke satuan minor per item. Metode khusus, fasilitas, Faktur Pajak, pelaporan dan penentuan status PKP tidak termasuk. Konfigurasi contoh 12 × 11/12 adalah data uji, bukan penetapan tarif HMU. Rujukan pemodelan pemisahan tarif dan DPP: [PMK 131/2024](https://jdih.kemenkeu.go.id/dok/pmk-131-tahun-2024/overview).

## Koreksi satu penerimaan (live PR21, schema0019)

Dari detail faktur → Riwayat penerimaan → Koreksi, operator mengubah rekening atau nominal pada satu form. Dampak penerimaan lain, total penerimaan, sisa piutang tercatat dan perubahan saldo buku per rekening tampil inline sebelum Simpan koreksi. Batal, pratinjau, serta pindah halaman tidak membuat draf/jurnal. Tanpa JavaScript, Periksa dampak menampilkan tinjauan pada form yang sama. Tanggal mengikuti tanggal penerimaan asal, wajib satu periode terbuka. Catatan opsional. Koreksi faktur, pelanggan, tanggal penerimaan, pendapatan dan PPN tidak termasuk.

Schema0019 menambah bukti koreksi dan tiga reservasi request append-only dengan FORCE RLS. Sumber tidak ditimpa: jurnal pembalik eksak dan penerimaan pengganti tertaut dibuat atomik. Penerimaan B tetap. Angka oracle faktur Rp1 juta/A400rb/B100rb: rekening A berubah → sisa500rb; A menjadi300rb → sisa600rb. Kapasitas A900rb, bukan hanya sisa500rb. Penerimaan baru, daftar/detail/piutang/aging dan kontrol GL memakai semua receipt mentah(+) ditambah pembalik(−); pengganti tidak dihitung dua kali. Fingerprint mengikat semua penerimaan faktur tanpa batas100. Lock REQUEST seluruh key sebelum DOC invoice, sama dengan penerimaan biasa. Retry aktor/payload sama mengembalikan hasil lama, termasuk sesudah koreksi selanjutnya/periode ditutup.

`LAJUR_KOREKSI_PENERIMAAN_ENABLED=0` menutup aksi tulis, tetap membaca signed events dan jejak koreksi. Rilis wajib reader19/flag0 terlebih dahulu, drain semua worker≤18, backup internal/restore schema18, migrasi19 exact, verifikasi, lalu aktivasi. Marker private membuat readiness Biaya Terutang lama gagal ketika flag modul tersebut1; marker bukan pagar universal semua konfigurasi. Sejak schema0019 terpasang, jangan rollback reader≤18. Recovery reader19/flag0 atau fix-forward; pemulihan backup tidak boleh menimpa aktivitas baru tanpa rekonsiliasi. Bukti terarah dan gerbang tersisa dicatat di CI-TERTUNDA.md.

Rilis26Nov2026: SHA `c89b069`, deployment `57e2e03d-472a-4a07-bd31-0461b9842363` SUCCESS, flag koreksi1. Cara mencoba: Penjualan → detail faktur → Riwayat penerimaan → Koreksi → ubah rekening/nominal → periksa dampak inline → Simpan koreksi. Hosted setelah login BELUMDIUJI; bukti transaksi berasal dari fixture sintetis native390/1366. Backup, restore internal, migrasi, runtime dan HTTPS telah diverifikasi; CI penuh NOTRUN.
