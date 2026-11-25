# Faktur Jasa dan Piutang

Irisan Beta pertama untuk penjualan: jasa nonstok yang telah diberikan, dalam rupiah, tanpa PPN dan tanpa pengiriman. Barang, persediaan, pengakuan HPP, pelaporan pajak, koreksi/retur, uang muka, proforma, termin, dan penggabungan dokumen tidak termasuk. Tidak memindahkan dana di bank. Jangan memakai data pembukuan sungguhan.

- Faktur memakai nomor terpisah dan unik per perusahaan, tanggal, jatuh tempo dan referensi, pelanggan aktif, serta satu atau lebih jasa aktif yang dijual.
- Simpan draf tanpa dampak ke saldo. Posting mengunci snapshot SKU, satuan, akun, harga dan nama saat dipakai. Jika versi jasa berubah sebelum posting, tinjau ulang draf. Jasa tidak menulis stok atau HPP.
- Posting satu jurnal: debit Piutang Usaha, kredit pendapatan. Terima pembayaran dengan jurnal terpisah: debit rekening kas/bank, kredit akun piutang asal. Jumlah penerimaan tidak boleh melebihi sisa. Tanggal, akun, hak perusahaan, periode dan kunci idempotensi diperiksa di server.
- Uji dua jam jasa contoh × Rp500.000. Sebelum penerimaan piutang Rp1.000.000, setelah Rp400.000 masuk saldo Rp600.000; umur piutang dihitung dari jatuh tempo. Rekonsiliasi mengenali jurnal yang bersumber dari modul ini saja.
- Rencana lanjut: aturan PPN jual bertanggal, koreksi pembayaran/faktur dan bukti, kemudian barang bersamaan dengan persediaan/HPP. DP dan termin terpisah dari ringkasan tagihan serta Faktur Pajak gabungan.

## PPN Penjualan (kandidat lanjutan)

PPN per item bersumber dari versi bertanggal pada katalog **Jual** milik perusahaan. Pilih tanpa pajak, harga termasuk, atau harga belum termasuk; tidak ada tarif otomatis. Pengakuan menambah satu akun PPN Keluaran di jurnal yang sama, sedangkan piutang memakai nilai bruto dan penerimaan hanya mengurangi piutang. Versi, tarif nominal, faktor, acuan, dan pembulatan dibekukan ketika posting. Rincian memakai pembulatan ke satuan minor per item. Metode khusus, fasilitas, Faktur Pajak, pelaporan dan penentuan status PKP tidak termasuk. Konfigurasi contoh 12 × 11/12 adalah data uji, bukan penetapan tarif HMU. Rujukan pemodelan pemisahan tarif dan DPP: [PMK 131/2024](https://jdih.kemenkeu.go.id/dok/pmk-131-tahun-2024/overview).
