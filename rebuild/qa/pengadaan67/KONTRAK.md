# Penawaran → Pemesanan barang/bahan baku67

Baseline Beta78, aplikasi5750b3fe0f122846cbc9530f2c947ec3874ba1be, DBdcf789560b6f1bef89c5a3db7b1d53bcacc041df, schema0066. Satu owner integrasi/rilis=root. Peta kanonis tetap REGISTRI-FITUR.md, khusus Pembelian dan snapshot Produk/Satuan; bukan peta baru. Review independen arsitektur, akuntansi, pajak, frontend/UX dan oracle QA tersedia sebelum implementasi. Belum tayang.

## Reuse dan batas

Extend dokumen/writer/version/nonce/penomoran/source65 di tempat. Tidak membuat mesin posting, stok, settlement atau register kedua. Irisan ini hanya Penawaran/Pemesanan barang, konversi penuh satu Penawaran→satu Pesanan, bukan penerimaan, tagihan, DP, retur atau integrasi. Dokumen komersial tidak mensyaratkan gudang, akun, HPP atau saldo stok cukup. Semua efek buku/stok/AP/kas/register/penyusutan harus nol.

Tujuan kanonis disimpan eksplisit pada snapshot VERSI PERTAMA append-only: stok baru bertujuan `stok`; default `aset` hanya untuk legacy bila marker benar-benar tidak ada. Root/rev1 hilang, JSONnull, tipe/nilai marker salah harus ditolak; bukan coalesce bebas. Helper DB private STABLE membaca rev1. Seluruh versi, receipt request, konversi sumber dan pembaca harus mengikat tujuan itu. Ini memenuhi discriminator immutable DB tanpa menambah kolom/tabel atau mengubah fakta legacy. Snapshot/receipt aset lama tetap exact, tidak dibackfill. Status kode jenis penawaran/pesanan tetap tahap dokumen; bukan tipe barang.

Semua preview/writer receipt/aset/DP/alokasi/pengakuan/pembayaran harus menolak tujuan stok pada DB, termasuk pemanggilan fungsi langsung yang sah. Semua route aset/get/list/redirect/request-status membatasi tujuan aset, seluruh route goods membatasi stok. Tidak cukup menyembunyikan tombol. Default legacy dan request retry lama tidak ditulis ulang.

## Data barang dan sumber

Input stok memakai header65 plus `tujuan=stok`; per-item mempertahankan11field65 dan menambah produk_revisi, mode_pajak, pajak_id, versi_pajak. Produk wajib aktif/barang/dibeli milik perusahaan. Nama/SKU/revisi serta satuan dasar/input, rasio qty_satuan/qty_dasar dan jumlah dasar disnapshot dari master server. Reuse konversi_jumlah_stok26:6desimal dan exact, reject bukan pembulatan bila jumlah dasar tidak representable. Profil/akun persediaan dan saldo tidak dibaca sebagai prasyarat dokumen komersial.

Konversi Pesanan memindahkan seluruh baris dan versi Penawaran terbaru yang disetujui, sekali. Produk harus tetap aktif/boleh dibeli saat konversi, tetapi perubahan rasio/harga master tidak menghitung ulang sumber: snapshot sumber tetap dibawa. Pemasok/produk/IDbaris/jumlah/satuan/rasio/jumlahdasar dikunci pada PO bersumber. Ubah harga/deskripsi/ketentuan merupakan revisi eksplisit; fisik/sumber tetap. Penawaran yang telah dipakai tidak dapat ditulis ulang. Pesanan mandiri dan Duplikat memakai fakta master baru ketika Simpan; tidak mewarisi identitas nomor/status/order/payment/jurnal sumber.

## Harga dan estimasi pajak

Harga SATUAN dua desimal × jumlah6desimal, HALF_UP nilai minor per baris. Harga nol tetap sah untuk dokumen komersial. Mode `belum_ditetapkan` berbeda dari `tanpa_pajak`; default legacy tanpa field pajak tidak dianggap bebas pajak. Mode `belum_termasuk`/`termasuk` membutuhkan katalog/versi beli efektif pada tanggal dasar estimasi, umum terutang/nol yang sudah didukung; latest unsupported ditolak, tanpa fallback. Nol nominal bukan tarif nol.

Pisahkan aritmetika neto/PPN/bruto murni dari validator invoice66. Invoice66 tetap mewajibkan bukti, akun/treatment dan nilai positif. Estimasi tidak menerima akun Masukan atau bukti palsu, tidak menulis pajak/utang. Resolver komersial hanya membaca katalog perusahaan dan menyimpan versi/tarif/mode/tanggal dasar. Header/detail menampilkan Nilai barang, Estimasi PPN dan Total sementara bila ada pajak belum ditetapkan.

Konversi awal PO menyalin estimasi sumber persis, tidak resolve ulang pada tanggal order. Saat Ubah PO bersumber, satuan fisik dibekukan; jika pilihan pajak tak berubah, perhitungan harga baru memakai versi pajak yang sudah disnapshot. Perubahan pilihan katalog/mode secara eksplisit mengambil versi efektif yang sah untuk revisi. Tagihan masa depan tetap memakai tanggal/bukti sebenarnya; bukan mewariskan estimasi sebagai pajak buku.

Pratinjau readonly menampilkan fakta server, bukan menyimpan draf. Fingerprint pratinjau bila dikirim harus cocok ketika writer menghitung ulang di bawah lock; respons usang dibuang. Produk_revisi/versi_pajak menjaga isian normal terhadap perubahan master. Batal/tambah-hapus baris/pencarian/pindah tab tidak menulis. NoJS tetap punya jalur Simpan tervalidasi server tanpa draf wajib.

## UI dan QA

Satu workspace Pembelian: Penawaran, Pemesanan, Tagihan dan Utang Pemasok. Dua terakhir memakai route/mesin existing. Tidak menambahkan menu sidebar baru, page saingan, atau aksi penerimaan/aset/tagihan sumber yang belum tersedia. Listserver10/20/50/100, kartu HPappend, skeleton/filter sebelum data; detail/aksi/status/riwayat/link sumber jelas. Ubah/Hapus/Duplikat berjejak dan konversi penuh dapat ditemukan. Isian error tetap, submit tak pasti mempertahankan nonce dan memeriksa receipt sebelum retry.

Oracle independen:2karung×25kg +0,125kg=50,125kg; 2×Rp250.000+0,125×Rp10.000=Rp501.250. Tarif fixture12%→estimasiRp60.150,totalRp561.400, semuaGL/AP/stok/register0. Rasio master berubah20 tidak mengubah sumber/PO50,125kg; dokumen baru memakai40,125kg. QA35kasus/oracle11 di runtime pengadaan67 masih BELUM DIUJI. Dua tenant/role, rawassetentrypoints, replay/race, seluruh metadata nonposting dan fakta buku identik, migrasi/rollback/restore serta browser desktop/HP harus dibuktikan sebelum rilis.

FullCI hanya atas perintah eksplisit; targeted diperbolehkan. Tidak ada transaksi Beta nyata/Kledo/Flow/NPz3. Reader rollback minimum67/flag0 sesudah migrasi. Simpan receipt dan periksa outcome sebelum mengulang operasi. Tidak ada kebijakan valuasi atau pengakuan baru.
