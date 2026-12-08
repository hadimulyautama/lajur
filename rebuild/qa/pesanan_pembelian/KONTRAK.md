# Pesanan Pembelian — kontrak irisan berikut setelah paket72

Status: RANCANGAN TEREVIEW; belum ada implementasi, QA runtime, nomor migrasi, PR atau rilis fitur ini.
Baseline aplikasi aktif: 889c6b005fddc67582b1d9d47486fd36966beddd, schema0063, Railway d63cb208-9cbe-46e4-b54a-845e9343d52d.
Cabang ini terpisah; tidak mengubah Beta, writer existing atau pekerjaan tim lain.

## Sumber kanonis dan gap

Gunakan REGISTRI-FITUR.md baris74 dan pembaruan rilis71 sebagai baseline yang sama, bukan peta Kledo baru. Pembelian sekarang mempunyai Tagihan Barang26, Pembayaran27 dan PPN60. Form pembelian_web.py adalah barang diterima sekaligus ditagih; jangan mengganti judulnya menjadi PO. Pembelian Aset paket72 adalah modul berbeda.

Gap yang dipilih: Pembelian → Pesanan Pembelian mandiri → satu Simpan → detail, lengkap Ubah, Hapus berjejak, Duplikat dan riwayat versi. Penerimaan, penagihan bersumber, DP pemasok dan retur menyusul; tidak ditawarkan sebagai tombol aktif sebelum tersedia.

Bukti resmi terarah:
- https://kledo.com/detail-faq/apa-perbedaan-menu-pemesanan-dan-tagihan-di-pembelian/
- https://kledo.com/detail-faq/bagaimana-cara-mencatat-transaksi-pemesanan-pembelian-purchase-order/
- https://kledo.com/cara-membuat-pesanan-pembelian-purchase-order/
- https://kledo.com/detail-faq/arti-status-transaksi-pesanan-pembelian/
- https://kledo.com/faq/tag/pesanan-pembelian/

Dokumentasi mendukung PO sebelum penerimaan, satu Simpan, status Disetujui dan pembatasan setelah diteruskan. Tidak membuka atau menulis akun Kledo. Perilaku lengkap harga/diskon/gudang/termin pada form akun belum diperiksa ulang; jangan menamainya parity terverifikasi.

## Batas akuntansi dan status

PO adalah komitmen komersial, bukan peristiwa pembukuan. Semua aksi PO pada irisan ini harus mempertahankan seluruh jurnal/baris, stok/nilai, kas/bank, utang, pendapatan, HPP, pembayaran dan pelaksanaan otomasi.

Satu Simpan pengguna yang sah menerbitkan PO berstatus Disetujui. Artinya diterbitkan secara sah di Lajur, bukan vendor telah menyetujui, email terkirim atau approval terpisah sudah dilakukan. Audit menyimpan siapa menerbitkan dan versinya. Tidak ada draf/approval wajib baru.

Status Dikirim Sebagian/Selesai kelak berasal dari pemenuhan tertaut, bukan pilihan manual atau akibat pembayaran. UI awal menyatakan: pesanan tersimpan; belum ada penerimaan barang atau tagihan. Tidak ada reservasi stok tersembunyi.

Tanggal PO tidak digeser untuk melewati periode GL. Karena PO tidak posting, jangan menciptakan jurnal penyeimbang atau menerapkan aturan periode finansial secara tersirat pada dokumen komersial. Kontrak dengan Tim Tutup Buku harus diselaraskan sebelum wiring; transaksi finansial turunannya tetap wajib menjaga periode.

## Isian dan antarmuka

Pemasok, tanggal pesanan, termin/jatuh tempo opsional yang jelas maknanya, referensi/pesan, kemudian rincian produk/deskripsi/jumlah/satuan/harga/diskon dan estimasi pajak. Tidak meminta nomor faktur pemasok, akun utang, rekening bayar atau bukti Faktur Pajak sebagai syarat PO.

Gunakan master pemasok dan produk dibeli milik perusahaan yang aktif, revisi produk, satuan/rasio, presisi kuantitas6desimal serta uang eksak. Gudang tujuan dan seluruh opsi termin belum terverifikasi pada form PO akun; jangan membuat kewajiban baru atas asumsi.

Nilai per baris adalah harga per satuan PO, berbeda dari field nilai TOTAL Tagihan26. Transformasi ke dokumen berikut harus eksplisit dan belum dilakukan oleh irisan ini.

PPN pada PO hanya estimasi komersial: katalog arah beli, tanggal dasar serta versi tersimpan, hitungan server/pembulatan per item. Bedakan Tanpa PPN dengan versi tarif0%. Tidak mengakui PPN Masukan atau menentukan perlakuan kredit pajak. Pada faktur nyata, validasi ulang sesuai tanggal sebenarnya; PO lama tetap utuh.

Ringkasan jumlah/nilai serta tidak adanya efek stok/utang/kas terlihat inline sebelum Simpan. Gagal validasi mempertahankan field dan baris terkait. Batal/pindah tidak menyimpan. Tidak ada halaman tinjau wajib.

Daftar/detail memakai komponen bersama, serverpaging10/20/50/100 dan kartuHP satu kolom. Kerangka/filter muncul sebelum data; kosong/gagal/ulang jelas. Seluruh kartu membuka detail benar. Kembali desktop di kanan; ponsel mempunyai Kembali tanpa breadcrumb/tombol cepat desktop. Filter, append tanpa duplikasi dan posisi daftar dipulihkan.

## Mesin dan data

Reuse validator murni angka/teks/tanggal, format/shell/list, pola nomor transaksional, fingerprint, request/revisi, audit dan otorisasi yang sudah teruji. Snapshot bisnis pembelian tetap khusus pemasok/produk dibeli/pajak beli.

JANGAN menggunakan _snapshot_penawaran43 langsung: ia memakai pelanggan, produk dijual dan pajak jual.
JANGAN memanggil simpan_pembelian_barang26 dari Simpan PO: writer tersebut selalu mengakui stok dan utang.
JANGAN menaruh ID PO pada asal_id/akar_id26 karena kolom itu adalah lineage koreksi.

Struktur disarankan: counter perusahaan/tahun, akar/nomor, versi append-only, item per versi. Seluruh PK/FK, request, source dan query berlingkup perusahaan, FORCE RLS, konteks prinsipal sah. Helper privat tetap privat; hanya entry point preview/writer resmi yang perlu dibuka.

Nomor PO Lajur tersendiri, dialokasikan hanya pada Simpan sukses. GET/pratinjau/Duplikat/Batal tidak mengambil nomor. Lock pemeliharaan, namespace request Pembelian dan akar/revisi konsisten. Payload+aktor sama mengembalikan receipt sama; key dengan payload/aktor berbeda konflik tanpa perubahan. Hanya satu editor basis revisi sama menang. Master diperiksa ulang di bawah lock sebelum commit.

Ubah menambah versi, Hapus menandai versi audit tanpa jurnal pembalik, fakta lama tetap. Duplikat membuka form berisi salinan dengan akar/item/request baru; tanpa nomor, pembayaran, jurnal atau pemenuhan lama dan tanpa write sebelum Simpan.

Source PO→penerimaan→tagihan kelak memakai relasi bertipe ke perusahaan/versi/item. Setelah dependensi ada, jangan menurunkan jumlah di bawah realisasi atau menghapus diam-diam. Jangan menyamakan Hapus salah catat dengan refund uang nyata.

## Oracle sintetis dan gerbang

Oracle mesin ada di oracle.json pada direktori ini. Data contoh bukan data Beta atau Kledo. Gabah awal3000kg/Rp18juta, kemasan500lembar/Rp1juta, kasRp50juta dan utang0 harus tetap setelah seluruh aksi PO.

Wajib: create/retry/key-conflict, dua Ubah, tambah item, dua editor, Duplikat+Batal, Hapus, tenantA/B, hak dicabut setelah preview, master berubah, rollback sesudah counter, payload/versi/form tablama, desktop1366/HP390, keyboard/label/tema serta rekonsiliasi seluruh fakta jurnal/stok/AP. Gagal separuh tidak menyisakan nomor atau versi.

Review aktual selesai terpisah:
- accounting_purchase73: batas nonposting/oracle; usulan Open dicabut, label Disetujui dan estimasi PPN diterima dengan batas di atas.
- db_purchase73: reuse, empat kelompok data, tenant/request/lock; no runtime.
- ux_purchase73: daftar→form→detail dan aksi; no visual/browser runtime.

Belum diuji: seluruh aplikasi/SQL/migrasi baru, HTTP/browser dan data sintetis eksekusi. Jangan menganggap review source sebagai kelulusan QA.

## Koordinasi dan urutan pelaksanaan

Satu pemilik transaksi/rilis tetap root. Tree dan158branch remote pada saat audit berakhir pada0063; belum terlihat cabang baru Pengaturan/Tutup Buku, tetapi ini bukan bukti checkout lokal tim lain kosong. Jangan mengambil0064 atau mengubah shared main/web/nav/startup/registry/rilis sebelum koordinasi.

Mac offline menghalangi checkout, fixture serta browser; review source dan kontrak tetap dilanjutkan melalui GitHub resmi. Jalur notify_parent yang dicoba mengembalikan404 Action not found; tidak mengklaim pesan koordinasi telah diterima. Checkpoint ini disampaikan di chat Lajur yang sama. Tidak ada slot benchmark/deploy yang diambil.

Saat executor kembali: periksa checkpoint/head/diff/proses, selesaikan smoke UI72 baca-saja, selaraskan lease skema/file/slot, implementasikan dalam checkout terisolasi, QA sintetis terarah dan review independen, backup/migrasi/rollback bila perlu, lalu push/deploy satu Beta existing dan verifikasi exact. CI penuh hanya atas perintah eksplisit. Tidak ada Rust, PadiFlow, Postgres-NPz3, data nyata atau perubahan writer existing di rancangan ini.
