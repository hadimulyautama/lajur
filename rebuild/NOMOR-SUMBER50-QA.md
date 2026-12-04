# Nomor sumber per mesin transaksi pada Jurnal Umum

Status kandidat; belum tayang. Baseline #49 `8aa704a7d7d39ac69c611b7e62b3dc178bb4ae66`, skema0036. Tidak ada migrasi, alokasi nomor saat GET, writer baru, perubahan GL atau izin database.

## Kontrak

Nomor yang sudah tersimpan pada Biaya (BY), Faktur Jasa (FJ), Pembelian (PB), Saldo Awal (SA), Konversi (KP), Faktur Barang (FB) dan Manual (JU) ditampilkan dari relasi yang eksplisit dan berlingkup perusahaan. Satu fakta canonical tetap satu baris; angka berasal dari jurnal kanonis. Resolver dibatasi ID pada halaman, bukan per baris dan bukan memindai narasi. BY/FJ membedakan nomor dokumen akar dan versi fisik; Hapus Biaya tidak menebak versi pembayaran lama. Pembalik PB mengikuti jenis tersimpan. Pembalik manual mengikuti nomor versi asal walaupun versi pengganti mengganti Nomor.

Template berulang JUB dan jurnal hasil JU tetap dua identitas berbeda. Transfer TG tidak menghasilkan GL, sehingga tidak dipaksakan masuk daftar jurnal.

## Gap yang tidak ditutupi

Pembayaran Biaya, penerimaan FJ, pembayaran PB dan beberapa pembalik/koreksi belum mempunyai nomor peristiwa tersendiri. Nomor induk bukan nomor receipt. Data lama tanpa nomor tidak diberi nomor semu dari UUID, narasi atau urutan saat GET. Memenuhi nomor otomatis untuk setiap mesin memerlukan metadata/allocator tersimpan dan atomik sebagai irisan tersendiri; kandidat ini tidak mengklaim mandat itu sudah lengkap.

## Bukti dan gerbang

53 tes unit terarah/5berkas lulus. Query seluruh cabang dikompilasi pada role normal dua tenant. Probe independen awal PB/KP beserta sebagian pembalik dan9detail lulus; tidak mengulang oracle673. Kasus rename manual JU-A→JU-B melalui UI lulus pada faseQA pertama. Owner membuat SA dan PB sintetis melalui domain/fungsi tenant resmi: SA bernomor cocok, PB dibalik dengan nomor sama dan status Pembalik benar. QA independen19kasus pada Chromium390/1366 lulus: BY/FJ baru dan satu koreksi masing-masing lewat UI, nomor akar/versi dan6fakta canonical cocok, Batal tanpa tulis, isolasi tenant; SA/FB hasil seed owner diverifikasi hanyaGET. Nomor PB/KP dan rename manual JU-A→JU-B juga lulus melalui alur UI. Oracle independen delta SA/PB/manual, FB serta enam fakta BY/FJ sesudah koreksi sudah cocok. Dua serialisasi manifest diverifikasi per berkas identik oleh peninjau independen; tidak ada perubahan source di antara QA dan pembekuan. Hasil exact dicatat pada checkpoint. CI penuh tidak dijalankan.

## Rollback dan batas

Rollback kode ke #49 pada schema0036. Tautan, data asal, audit, nomor historis dan mesin stok/jurnal tidak diubah. Tidak melakukan posting hosted. WebKit/perangkat fisik bukan bagian bukti yang sudah tersedia. Acuan Buku Besar Compact/Expanded yang diverifikasi dari Kledo dicatat di registri existing, bukan kandidat implementasi laporan paralel.
