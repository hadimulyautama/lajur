# Inti bersama Lajur — hasil audit dan penerapan bertahap74

Status: audit sumber baseline90 selesai; kandidat lokal, BELUM rilis. Tanggal 10 Desember 2026. Pemilik kode/skema/rilis: root. Baseline aplikasi `7b17705329c9b07f48e9ce42b33daac4699f1bc5`, skema0073. Tidak mengubah data/konfigurasi Beta. Ini delta implementasi terhadap `rebuild/REGISTRI-FITUR.md` dan peta Kledo existing, bukan pemetaan Kledo kedua.

Arahan pengguna: Pembelian barang/aset memakai inti bersama; pembayaran, DP, retur, PPN serta Biaya juga harus diperiksa. Penyatuan berarti algoritme yang berulang benar-benar dipindahkan dan dipakai caller, bukan trait kosong/router di depan seluruh coordinator lama. Perilaku, nilai sumber, hak, audit dan histori tetap. Penawaran/pesanan/master tidak memposting tanpa peristiwa akuntansi.

## Inventaris sumber exact

| Area | Yang benar-benar sudah bersama pada baseline | Delta/gap dan perlakuan |
|---|---|---|
| Jurnal, pembalik, nomor jurnal | `posting_draf`, `balik_jurnal_berjejak`, penomoran37 | Pertahankan satu writer. Jangan buat jurnal tandingan. |
| Penawaran/Pesanan Pembelian barang dan aset | Writer/dokumen65 dipakai67 | Variasi item adalah adaptor; tidak membuat header/nomor kedua. |
| Penerimaan/pengakuan | Stok26/68–69 dan unit aset65/66 berbeda efek | Protokol transaksi dapat dibagi; pengurangan/penambahan stok tidak dipakai untuk register aset. |
| Pembayaran tagihan pemasok barang/aset | `_simpan_pembayaran27` diperluas65; koreksi73 memanggilnya untuk pembalik/pengganti | Sudah satu writer pembayaran untuk dua sumber, jangan dibuat ulang. |
| DP pemasok, alokasi dan refund | Adaptor70 memakai writer65; refund/batch71 | Uang muka, utang, kredit retur dan refund adalah kejadian berbeda. Belum berarti pajak DP universal. |
| Biaya bayar langsung | Posting09 atomik bersama jurnal dokumen; berulang59 memakai writer sama | Tetap satu Simpan; jangan dipecah menjadi posting lalu pembayaran terpisah. |
| Pelunasan/koreksi Biaya | Writer AKTIF override16, jangkar per item | Lifecycle replay/lock/revalidasi berulang; target shared request lifecycle dengan adaptor item, bukan FK invoice27 palsu. A tidak boleh memakai saldo B. |
| Penerimaan Jasa | Writer aktif override20 + koreksi19 | Lifecycle request berulang; arah kas masuk dan kapasitas piutang tetap adaptor. |
| Penerimaan/DP/refund Penjualan | Writer49 dan koreksi50 | Atribusi piutang/PPN per item tetap. Jangan samakan refund DP dengan retur atau pelunasan. |
| Retur Pembelian penerimaan | Mesin69 + cost29 + lot72 | Dipakai kembali DirectInvoice74; sumber nyata/FK dan komponen pajak harus eksplisit. |
| Retur Penjualan dari tagihan | Mesin47/49/50/53 sudah mempunyai entry aplikasi | UI/status/izin exact tetap perlu bukti. Pengiriman belum ditagih belum punya retur mandiri. |
| Retur aset aktual | Belum tersedia | Pengakuan salah entry yang dibalik bukan retur baru. Perlu unit, nilai buku/akumulasi, kredit pemasok, selisih dan cutoff worker; jangan tebak kebijakan. |
| Jasa/Biaya refund bisnis | Belum terbukti ada adaptor kredit/refund bisnis lengkap | Tidak memakai stok dan bukan Hapus salah catat. |
| PPN | Snapshot versioned6; helper beli66 dipakai stok/aset | Metode, perlakuan, pembulatan unit/stok dan batas eksternal berbeda. Dukungan per alur, tidak universal. |
| Persediaan/HPP/lot | Cost29, physical lot72 | Tidak membuat perhitungan biaya tandingan di Rust/browser. Transfer/rework bukan retur dagang. |
| Otomasi | `jadwal_runner.Spec/tick/serve` Sistem perusahaan:41/42/58/62 | Sudah bersama; tanggal/ordinal dan stop policy adaptor, bukan tergantung pegawai. |
| API/repository | Satu DAO/Rpc/genuine-principal boundary untuk lima modul Rust | DTO dan allowlist operasi tetap bertipe, bukan SQL function bebas dari klien. |
| Form/pemilih/daftar | SearchSelect, PagedTransactions, paging server dan transport/error bersama | Validator satuan/nominal dan report tetap sesuai domain; tidak render seluruh histori. |
| Pemulihan Simpan | `exactRecovery` dipakai DP/SupplierMoney/Lot | Receiving/Purchasing baru dipindahkan ke store yang sama di kandidat ini; ID-only legacy dipertahankan, belum full-body replay. |
| Batas aktor/perusahaan dan snapshot | Delapan guard + dua parser fingerprint duplikat | Sudah diekstraksi pada kandidat lokal; tidak menyatukan validator domain yang berbeda. |

Sumber utama: migrasi09,16,19,20,27,49,65,66; backend migrations69–73; backend business/persistence; frontend components/exactRecovery.ts. Review terpisah: accounting_direct_return74, tax_direct_return74, postgres_direct_return74, backend_direct_return74, architecture_purchase_common74, frontend_core_reuse74, UI/UX dan QA. Review baca-saja bukan hasil pengujian transaksi baru. QA bukan pelaksana deploy.

## Keputusan mesin pembayaran, termasuk Biaya

Ekstraksi SQL berikut yang nyata adalah algoritme request privat bertipe: baca hasil request → cocokkan aktor/sumber/aksi/payload → kunci seluruh nonce induk/anak dengan urutan sah → baca ulang pemenang → tolak collision lintas jalur. Blok nyata ada di Biaya16:218–230, Pembelian65:515–526, Jasa19:82–109, Penjualan49:267–280. Hapus duplikasi caller setelah helper dipakai; tidak menyalin pembayaran ke tabel baru.

Lock plan tidak diseragamkan melalui mutex global: Penjualan mengunci pesanan sebelum nonce; Pembelian memakai request sebelum mutex invoice. Writer yang memerlukan transaksi baru tidak boleh didahului INSERT receipt dari coordinator generik. Pengaman akhir pada endpoint/writer lama tetap berlaku untuk kompatibilitas. Helper hanya privat; tidak ada grant helper atau pergantian identitas pengguna bisnis.

Setelah request diterima, adaptor memvalidasi ulang sumber/saldo/snapshot/periode di bawah lock dan memanggil writer kanonis. Pengakuan pembayaran, alokasi DP, refund DP, refund kredit retur, dan koreksi tetap operasi bertipe. Biaya tetap memegang dokumen/item/penerima/rekening historis. Bayar Langsung termasuk dalam transaksi posting Biaya, bukan langkah ekstra bagi staf.

Penyatuan seluruh lifecycle SQL BELUM diimplementasikan/diuji pada checkpoint ini. `authority` dan `financial_envelope` sendiri bukan bukti satu mesin pembayaran penuh.

## PPN/DP dan prasyarat yang tidak boleh disamarkan

- PPN Biaya per item dan Berulang tersedia dengan versi pada tanggal jadwal. Jasa mendukung umum/nilai_lain. Pembelian langsung60 dan aset66 mendukung umum dan snapshot masing-masing; date boundary masih berlaku. Invoice penerimaan69 belum membuka PPN/selisih penuh.
- DP Penjualan berpajak sudah posting; refund DP berpajak yang belum tercakup penyerahan ditahan karena kontrak pajak eksternal belum lengkap. DP pemasok65/70 bukan bukti jurnal PPN DP tersedia.
- Refund/payment tidak menghitung PPN atau mengurangi stok kedua kali.
- Retur aset yang sudah disusutkan memerlukan kontrak derecognition nyata. Jangan menghapus penyusutan atau mengganti tanggal untuk menghindari pengaman.
- Satu invoice CAMPURAN stok+aset tidak dapat dibuat hanya dengan enum: registry65 masih XOR jenis header. Bila masuk implementasi, perlu kontrak header/tagihan kanonis + pengakuan per baris dan jembatan histori. Ini harus diberitahukan sebelum memperluas kandidat; belum dibangun dari audit ini.

## Perubahan lokal dan bukti

1. `services/authority`: satu pemeriksaan admin/perusahaan digunakan delapan caller, pada posisi validasi awal yang sama.
2. Receiving/Purchasing memakai `financial_envelope::validate_fingerprint` existing; pesan error asli masing-masing tetap. Identitas DirectInvoice tidak diperlonggar.
3. Formatter Receiving/Purchasing memakai formatter netral `components/money`, termasuk negatif/pecahan sen tanpa floating point.
4. Receiving/Purchasing memakai `recoveryStore` existing dengan namespace lama. JSON rusak, record tidak lengkap, ID bertabrakan, storage tak terbaca menjadi InvalidPending; bukan dianggap tak ada transaksi. Hilang setelah POST menahan workspace melalui missingRecovery. Tidak ada auto-POST/cancel. ACK harus cocok dokumen dan event. Kegagalan membersihkan browser setelah ACK sah tidak mengubah hasil menjadi unknown.
5. Recovery legacy ini belum memulihkan isi form/full-body. Record hilang total lalu full reload tidak bisa direkonstruksi dari browser. Jangan menyediakan replay body atau klaim pemulihan lengkap tanpa kontrak/tes berikutnya.

Bukti terarah: 100 unit lapisan business PASS (`RUST-UNIT-f3f43277256e.json`); empat file frontend42 kasus PASS sebelum tambahan2 app-entry; 13 kasus recovery final PASS (`FRONTEND-RECOVERY-ENTRY.json`); TypeScript noEmit PASS. Ini mencakup 44 kasus frontend unik pada cakupan tersebut, bukan QA PostgreSQL/hosted. Container compiler selesai sudah dihapus dan diverifikasi; bukti dipertahankan. Tidak menjalankan CI penuh.

## Status rilis dan gerbang berikut

Belum push/deploy74. Beta90 tidak diubah. DirectInvoice74 baru kontrak/DTO/use-case, bukan writer siap pakai. Jangan tampilkan tombol Retur baru sebelum writer/reader/source/proof/locking serta stok/PPN teruji. Urutan implementasi: selesaikan lifecycle retur69 bersama+adaptor sumber langsung, lalu ekstraksi lifecycle uang dengan Biaya sebagai caller wajib, perluas adaptor lain hanya setelah oracle domain tersedia. Setiap delta harus menguji sumber lama, replay/collision, dua tenant, concurrent request, rollback pengganti, periode, jurnal/saldo dan alur HP/desktop yang terdampak.

Bukti lama dipakai ulang hanya bila kode/config/cakupan exact sama. Migrasi successor perlu metadata sync/async/health/System konsisten dan rollback kompatibel, backup/restore fixture serta targeted release gates. Tidak ada CI penuh, writer kedua, data Beta, Kledo tulis, integrasi, atau infrastruktur baru dari checkpoint ini.
