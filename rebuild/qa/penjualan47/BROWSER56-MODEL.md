# Kontrak runner halaman aktual56 — handoff root

Runner: `browser56_actual_flow.run(page, context, model, helpers, read_observer)`. Hanya ditulis dan di-parse; belum dieksekusi. Root menyiapkan satu fixture TLS21, memasang dua ACL yang disetujui, menyediakan page/context Playwright1.62.0+Chromium cached dan transport origin sintetis. Runner tidak memanggil `run()` lama43 yang mempunyai versi/path guard berbeda.

Model dalam memori (jangan cetak keseluruhan karena berisi password sintetis):

```text
origin: https://quote-fixture.up.railway.app atau origin sintetis yang disetujui
who: a / b
width: 1366 / 390
day: YYYY-MM-DD
company, customer, product, warehouse, tax_version: UUID fixture root
login: {email, password} # memory only
accounts: {cash1,cash2,advance,credit,unbilled,receivable,revenue,vat,inventory,cogs}
sell_hpp_minor: 5500000 FIFO / 6500000 AVERAGE
return_hpp_minor: 550000 FIFO / 650000 AVERAGE
out: direktori kasus baru yang belum ada
handoff: {scope:'synthetic-sales56',fixture_owner:'root',acl_approved:true,manifest_sha256:64hex}
```

Account codes boleh berimpit pada akun liabilitas yang memang dipetakan; oracle menjumlahkan komponen per kode, bukan menimpa dictionary. Tidak ada kebijakan metode baru: aFIFO/bAVERAGE dan basis stok berasal dari fixture root yang sudah disetujui.

`helpers` boleh berisi `ready(page)` untuk menunggu streaming shell; fallback menunggu `#loading-state` tersembunyi. Kesiapan Simpan tetap memerlukan fingerprint64hex dan tombol enabled; loader saja tidak menjadi bukti siap.

`read_observer(ids)` adalah callback root baca-saja pada principal asli. `ids` membawa who,width,company,product,warehouse serta root order/dp/shipment/invoice/receipt/retur/refund setelah terbentuk. Ia mengembalikan:

```text
business_digest: hash financial documents/counters/stock/journals scoped; exclude login/session timestamps
stock: {quantity: numeric-as-string, value_minor: exact integer-sen}
ledger: {kode_akun: exact integer-sen debit-minus-credit}
journal_hashes: {journalUUID: hash seluruh header+baris original} # boleh bertambah; nilai lama harus tetap
position: {sisa_minor, kredit_minor, ...} # saat invoice sudah ada; selain itu boleh null
```

Saldo akun diuji sebagai DELTA terhadap baseline setelah login/company selection, sehingga seed dan viewport lain tidak dicampur. Stok harus scope produk+gudang yang ditugaskan (awal10kg/nilai13.000.000sen). Jurnal lama harus tetap identik; versi/jurnal baru boleh menambah hash.

Urutan alur terlihat: login→pilih perusahaan→Tambah Pesanan5kg×20.000 net+PPN11.000→DP33.300→Pengiriman5kg→Buat Tagihan dari link nyata pada SJ dengan inlineDP33.300→Terima77.700→koreksi rekening receipt→koreksi referensi faktur berbayar→Retur0,5kg dengan dokumen pajak sintetis→Refund11.100→koreksi rekening refund→Hapus refund yang salah→Duplikat faktur lalu Batal. Ada Cancel sebelum Save pada tiap form utama, termasuk konfirmasi Hapus. Tidak ada direct POST bisnis atau retry otomatis.

CTA yang diharapkan: `[data-dp-entry-link]` menuju `/penjualan/pemesanan/{order}/dp/baru`, tanpa form legacy45; `Buat Pengiriman`; lalu `Buat Tagihan` yang terlihat pada detail SJ. Bila CTA tidak ada, runner berhenti dan melaporkan gap, bukan menyusun URL tersembunyi. Link lainnya mengikuti label aktual `Terima Pembayaran`, `Ubah`, `Retur`, `Kembalikan uang dari kredit retur ini`, `Hapus`, `Duplikat`.

Expected state setelah jual: quantity5, nilai7.500.000sen FIFO /6.500.000sen average; HPP5.500.000/6.500.000sen. Setelah retur0,5: quantity5,5, nilai8.050.000/7.150.000sen; HPP net4.950.000/5.850.000sen. Refund/correction/Hapus refund tidak mengubah quantity/value/HPP/PPN lagi. Faktur final tetap piutang0/kredit1.110.000sen setelah refund salah dihapus. Jurnal asal dan nomor/audit tetap.

Root bertanggung jawab setup/cleanup seluruh fixture dan menjaga no-network-external. QA runner mencatat langkah, request key sebelum POST, HTTP303 yang terlihat, screenshot/layout dan oracle readback. Jika outcome tidak jelas, StopForReceipt mewajibkan readback key sebelum klik ulang. File helper/runner import tidak membuka fixture, DB, browser atau jaringan; source app dan ACL tidak pernah diubah oleh runner.

## Mode resume sesudah Pengiriman sudah commit

Jangan gunakan run baru yang mengulang Pesanan/DP/Pengiriman. Root menyerahkan `model.resume` dan `model.resume_baseline` sebelum launch:

```text
resume:
  ids: {order,dp,shipment} # exact existing roots; tidak ada root baru
  known_journal_hashes: journal hashes dari readback kasus yang berhenti
  parent_evidence: path/evidence reference kasus sebelumnya
resume_baseline:
  provenance: typed-seed-journals-readonly
  seed_journal_ids: UUID jurnal yang benar-benar ditautkan header saldo awal/pembelian
  state: {ledger,stock,journal_hashes,position} # hasil baca seed terpisah, bukan current minus expected
```

Untuk A1366 yang berhenti: root menyediakan `entry56/247d60437435/resume-baseline-a1366.json`, berisi2header saldoawal+2pembelian dan4hash jurnal seed. Ledger awal perusahaan asli:1300=26.000.000sen,2100=−15.000.000sen,3200=−11.000.000sen; stok kasus10kg/value13.000.000sen. Gunakan `baseline` dari file itu tanpa mengubah jumlahnya. `resume_ids` adalah order168be920-ae0b-4e27-8d93-65c069a08fb2,DP0fef4a4c-4efe-432a-93c9-771a61fbd40a,SJe0d6b0f0-9507-4a81-ba5b-6460d9ca77d9. Bukti lama di `qa47/actual56-a1366-58fade6b7898/readback-after-stop.json` memuat hash jurnal DP/Pengiriman asli.

Runner mode ini tetap login/pilih perusahaan melalui halaman asli, lalu GET SJ yang ada dan memeriksa quantity5/value7.500.000sen dan GL terhadap baseline seed sebelum klikBuatTagihan. Semua Save Pesanan/DP/Pengiriman dilewati. Output memakai direktori baru dengan tautan bukti induk. Mode ini hanya disiapkan, belum dijalankan; tunggu source frontend fix dan manifest baru dari root.

## Mode resume sesudah Tagihan+inlineDP sudah commit

`resume.stage='after_invoice'`, `resume.ids` tepat `{order,dp,shipment,invoice}`. Rootinvoice existing `3ae0875c-9dda-4f8a-9f6b-2b074e54669d`; request key `42c4e080-a9c2-4085-ae88-9ade3ab65c98`. Gunakan hash jurnal asal dari `qa47/actual56-resume-a1366-6d3893bab305/readback-after-invoice-stop.json` dan bukti induk folder itu. Baseline tetap file4typedseedjournal yang sama; jangan mengurangkan hasil yang diharapkan dari saldo sekarang.

Mode ini melewati seluruh SavePesanan/DP/Pengiriman/Tagihan dan inlineDP. Sesudah login/pilih perusahaan asli, GETTagihan existing harus merender, lalu oracle memeriksa piutang7.770.000sen/kredit0, stok5kg/value7.500.000sen, HPP5.500.000sen, PPN−1.100.000sen, UM0 dan piutang belumditagih0 terhadap baseline seed. Baru setelah itu runner mengklik `Terima Pembayaran` dan melanjutkan alur yang belum pernah dijalankan. Mode masih code-only sampai root menyalin freeze dan menyerahkan manifest baru.
