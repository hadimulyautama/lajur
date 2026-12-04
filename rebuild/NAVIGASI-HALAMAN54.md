# Navigasi halaman dan sidebar

Baseline terverifikasi: #53 `f81553c3210db57b4af23b74c6c68ca749ccb5ac`, skema0037. Permintaan Wahid4Desember2026: halaman yang sudah ada di sidebar tidak perlu tautan umum berulang di isi; perpindahan halaman jangan tampil sebagai tab.

## Hasil audit dan perubahan

| Lingkup | Temuan | Tindakan |
|---|---|---|
| Jurnal Manual/Umum, Transaksi Berulang | Tautan umum menuju daftar sidebar berulang | Hapus tautan umum; Tambah, jadwal, detail, Ubah/Hapus dan riwayat tetap |
| Produk/Satuan, Manufaktur/versi formula | Semua produk, Produk manufaktur dan kembali ke daftar mengulang sidebar | Hapus; Kelola Satuan, Tambah, versi/detail dan Batal tetap |
| Konversi, koreksi dan pengaturan biaya | Produk Manufaktur/Konversi/Kartu Stok/Pengaturan bercampur seperti tab; Pengaturan muncul dua kali | Sidebar untuk perpindahan modul, satu tautan Pengaturan berlabel navigasi halaman; detail/sumber biaya dan Kartu Stok terkait tetap |
| Pembelian, Utang Pemasok | Navigasi Tagihan/Utang/Kartu Stok bercampur; `/pembelian` sebenarnya membuka Tagihan | Hapus duplikasi Tagihan dan tautan stok dari kelompok navigasi; Utang tetap tautan halaman; konteks dokumen/pembayaran tetap |
| Penjualan Jasa/Barang, piutang, riwayat hapus | Kembali ke Penjualan berulang; Faktur Jasa di header Barang mengulang sidebar | Hapus; Faktur Barang/Piutang tetap dapat dibuka, aksi faktur dan penerimaan tetap |
| Persediaan, Gudang/Barang, Saldo Awal, Transfer, Kartu Stok | Lima halaman penuh tampak seperti tab; `/persediaan` membuka Gudang | Label terlihat Halaman Persediaan, tautan biasa bergaris bawah dengan panah; halaman aktif berupa teks, Gudang tidak diulang sebagai tautan dari subhalaman |
| Biaya multibaris/lama, duplikat, detail dan riwayat hapus | Kembali ke Biaya dan bantuan menuju Kontak/Akun berulang | Hapus tautan navigasi umum; bantuan menyebut menu; CRUD, pembayaran, audit, daftar format lama dan Batal tetap |
| Kas & Bank, akun, detail jurnal lama | Tautan umum Akun/Kas & Bank/Buku Besar mengulang sidebar | Bantuan menunjuk nama menu; tautan Buku Besar **per akun dengan filter** tetap |
| Kontak/Grup/Impor dan PPN | Kembali ke daftar berulang, tetapi beberapa merupakan satu-satunya aksi keluar form | Hapus navigasi umum; aksi keluar form dipertahankan dengan label Batal; detail dan grup/satuan/impor tetap |

Tidak memakai penghapusan DOM menyeluruh, CSS menyembunyikan link, atau pencocokan prefix URL. Hak/feature flag sidebar tidak berubah. Alias diperiksa dari router, bukan menganggap semua subhalaman sama dengan root.

## Kontrak yang dipertahankan

- Batal adalah aksi formulir, termasuk jika kembali ke daftar sidebar; tidak menyimpan.
- Tambah/Ubah/Hapus/Duplikat, posting, pembayaran, penerimaan, detail/jurnal/versi tetap sesuai hak dan status lama.
- Tautan akun/gudang/barang/periode tertentu membawa konteks; pagination, mode laporan, filter dan Coba lagi tetap.
- Halaman pemulihan login/perusahaan mandiri tidak mempunyai sidebar; tautan pemulihannya tetap.
- Lookup Produk/Akun dalam formulir persediaan diganti arahan nama menu sesuai aturan Wahid; tidak mengubah pilihan/validasi.
- Tidak menambahkan ARIA tab untuk navigasi halaman. Komponen bersama `navigasi_halaman.halaman` memakai nav, link dan aria-current pada teks. Label bagian terlihat dan panah menandakan membuka halaman.
- Tidak ada perubahan writer, SQL, skema, izin, penomoran, perhitungan atau data bisnis. Rollback cukup kode #53 pada skema0037; tidak ada migrasi.

## Verifikasi/rilis

Tes terarah mengikuti berkas presentasi yang berubah. QA independen desktop1366/HP390 memakai fixture sintetis schema0037: pemeriksaan GET, kecuali login. Saldo/jurnal/nomor kedua perusahaan dibandingkan sebelum/sesudah. CI penuh tidak dijalankan. Receipt dan SHA final, hasil visual/browser serta status Railway dicatat pada checkpoint rilis; dokumen ini bukan klaim sudah tayang.
