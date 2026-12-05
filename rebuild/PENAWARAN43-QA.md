# Penawaran Penjualan — skema0043 / PR64

Status checkpoint: kandidat belum tayang. Beta tetap PR63 `8e5cfef`, skema0042. Registry Kledo tetap [REGISTRI-FITUR.md](REGISTRI-FITUR.md); dokumen ini mencatat implementasi dan bukti fase Penawaran, bukan peta fitur kedua.

## Perilaku dan batas

Penjualan mempunyai kelompok Penawaran dan Tagihan ketika Penawaran diaktifkan. Faktur Jasa/Barang tetap pilihan di dalam Tagihan; Umur Piutang tetap laporan. Pemesanan, Pengiriman dan Overview belum dinyatakan tersedia.

Penawaran menyimpan pelanggan, tanggal, jatuh tempo opsional, termin, referensi, harga termasuk PPN, pesan dan1–40baris produk. Setiap baris mempunyai identitas stabil, produk/revisi, deskripsi, jumlah maksimal6desimal, satuan, harga dan diskon maksimal2desimal serta versi PPN opsional. Produk tidak harus mempunyai stok/profil persediaan untuk ditawarkan. Perhitungan memakai helper PPN bertanggal yang sudah ada; perlakuan yang didukung adalah terutang/nol dengan metode umum/nilai lain. Tidak ada tarif baru yang ditetapkan oleh modul.

Satu Simpan membuat dokumen bernomor `PN-YYYY-NNNNNN`. Nomor tidak dialokasikan saat membuka atau membatalkan formulir. Draf adalah status komersial awal, tanpa langkah posting berikutnya yang diwajibkan. Terkirim adalah penandaan manual, bukan pengiriman email. Ubah menambah versi; Hapus mengeluarkan dokumen dari daftar aktif dan mempertahankan fakta/audit. Riwayat versi dapat dibuka baca-saja. Penawaran dan seluruh aksinya tidak membentuk jurnal, piutang, kas/bank, HPP atau gerakan stok. Uang muka tetap peristiwa tersendiri.

Belum termasuk lampiran, biaya transaksi, email/cetak dokumen khusus, Duplikat Penawaran, hubungan ke Pemesanan/Pengiriman/Tagihan, dan parity seluruh field Kledo. Jangan menganggap status diterima sebagai pengakuan pendapatan atau pengurangan stok.

## Mesin yang dipakai bersama

- Konteks otorisasi manusia/perusahaan dan guard transaksi segar memakai fungsi yang sudah ada; PPN memakai helper13.
- Shell streaming, navigasi, tanggal DMY dan pagination10/20/50/100 memakai komponen existing. Pencarian dibatasi; respons perusahaan usang ditahan.
- Inti pemeliharaan di `tools/maintenance_core.py` identik dengan core rilis42 yang telah direhearsal, SHA256 `50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14`. Modul43 hanya memberi callback transisi dan kontrak targetnya.
- Mesin jurnal tidak dipanggil karena Penawaran bukan peristiwa akuntansi. Tidak ada jurnal alternatif.

## Bukti yang sudah tersedia

| Lingkup | Bukti | Batas |
| --- | --- | --- |
| Input |10uji batas/normalisasi;2regresi alias indeks | Unit, tanpa DB |
| Parser/HTTP |19kasus router/CSRF/perusahaan/render;3histori baca-saja | Session/DB boundary dimock; bukan bukti PostgreSQL |
| SQL inti |25kasus pada nativePG18.7, run47566830364/`14481f0` | Belum UI/installer pada run ini |
| Rollback/restore |31kasus pada run47567564255/`f0a7876`; rollback98tabel, restore102tabel/229baris serta tenant/metadata identik | Dump tetap di container sintetis; bukan PITR atau volume hilang |
| Operator native |Rehearsal SIGTERM sesudah backup sebelum SQL → FAILED/UNFROZEN/source42tetap; operasi baru normal → backup98/restore karantina/installer resmi43/102tabel/97lama/3sequence tetap | Run47570025986/`e6be17b` keseluruhan FAIL pada browser; keberhasilan native dipisahkan |
| Reader43 |Pin lengkap, identity/A/B sync dan async; perubahan ACL menutup gate dan rollback memulihkannya | Fixture, bukan aktivasi Beta |
| Pembacaan DB nyata |Run47571700220/`bdbda21` READ43 PASS: daftar/detail/versi/histori/receipt/pilihan/filter/dua tenant | Browser run keseluruhan masih FAIL pada adapter redirect |
| Review independen |Akuntansi, PostgreSQL, AppSec, UX, UI, frontend dan SRE terpisah sesuai scope | Review sumber tidak disebut kelulusan browser |

Riwayat run gagal tetap dipertahankan:47566470485 keliru mewajibkan standalonegate30 yang telah digantikan rantai31→42;47570025986 menemukan seam SQL baca;47571064908 menemukan kurung/kondisi filter referensi;47571700220 mencapai Simpan303 tetapi adapter browser melepas redirect ke domain sintetis. Perbaikan mengikuti bukti; tidak mererun run merah tanpa perubahan dan tidak melemahkan assertion.

## Gerbang rilis

SQL43 SHA256 `f811ca26743cc793922675a5f8c9dd0ca3ddaa4f1a1d6c6c28a8fb88a08157a0`; katalog43 `9774917ed624012649a8f1ca44ae109fcab38bedcd526b362c902fa9fc38fda2`; render installer `af97a3e887031b504297bf7c0434611eee97329b4f48e00614c29b3b2161fa18`. Hanya dua pin katalog lama berubah akibat FK masuk; semua pemeriksaan lain tetap diwarisi. Reader43 dibutuhkan sebelum migrasi; rollback setelah43 tetap reader43 dengan fitur mati, tanpa menurunkan skema/histori.

Target hanya Beta accounting existing. Preflight baca-saja42 lulus:98tabel/39marker, dua binding Sistem sah, antrean kedua otomasi nol, kapasitas memenuhi. Itu bukan izin mengubah transaksi. Rollout menunggu QA browser terisolasi dan review hasil exact terakhir, kemudian reader43/worker0, drain, backup/pemulihan, migrasi bersegel, verifikasi, aktivasi dan runtime/HTTPS exact. Tidak memakai `--apply` langsung untuk melewati backup/drain. Persetujuan wajib platform tetap ditaati.

Full CI tidak dijalankan; hanya atas perintah eksplisit per-run. Lihat [CI-TERTUNDA.md](CI-TERTUNDA.md). Tidak ada transaksi Beta nyata, integrasi Flow, Kledo tulis, data produksi atau layanan duplikat dalam QA ini. Hasil hosted setelah login, Safari/perangkat fisik, skala besar dan perilaku daemon produksi tidak diwarisi dari fixture.
