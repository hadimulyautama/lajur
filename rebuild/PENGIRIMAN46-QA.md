# Pengiriman Penjualan #67 — kandidat, belum tayang

Baseline aplikasi3bd2d79/schema0045, catatancb1bfc6. Satu pemilik implementasi root; SQL46, frontend, arsitektur, akuntansi, UX, QA dan SRE mempunyai lingkup terpisah. Peta existing REGISTRI-FITUR.md serta PERSEDIAAN-HPP.md247–251/410–422 tetap kanonis.

## Kontrak yang direview

Satu item barang dari satu gudang per Pengiriman. Sumber adalah UUID item dan versi pesanan immutable, kuantitas dalam satuan pesanan dan rasio snapshot (100karung×25kg=2.500kg). PengirimanA60=1.500kg, sisa40; B40=1.000kg, selesai. Harga/neto parsial membawa sisa pembulatan terakhir. Seluruh instruksi PPN ditahan pada fase ini.

Pengiriman fase ini HANYA untuk barang yang sudah diterima pelanggan, kendali telah berpindah dan hak tagih tanpa syarat timbul pada tanggal yang sama; konfirmasi operator dan validasi server wajib. Barang masih milik perusahaan dalam perjalanan/acceptance bersyarat belum didukung, bukan diasumsikan pendapatan. Jatuh tempo eksplisit>=tanggal penyerahan. DrPiutangBelumDitagih/CrPendapatan dan DrHPP/CrPersediaan memakai mesin jurnal/biaya yang sudah ada. Akun dipilih eksplisit, tidak disisipkan migrasi. Metode FIFO/AVERAGE mengikuti Pengaturan existing.

DP, rekening kas/bank, kewajiban uang muka dan receipt tidak berubah. Hak bruto belum ditagih, DP efektif serta posisi neto kontrak ditampilkan terpisah; posisi itu bukan alokasi DP atau sisa tagihan. Faktur bersumber berikutnya hanya reklasifikasi/metadata, tidak mengeluarkan stok/HPP atau pendapatan kedua. Writer Faktur Barang31 tidak dipanggil ulang.

Simpan sekali, dampak inline, Batal tanpa mutasi, source/price/ratio tidak diketik ulang. Ubah/Hapus salah catat berjejak dibatasi sourceleaf, periode dan tanpa dependensi; pembalik memakai biaya asal, bukan biaya terbaru. Bukan retur barang nyata. Pesanan dengan histori pengiriman dibekukan pada fase pertama agar sumber tidak dipindah atau kuantitas memperoleh jatah baru lewat revisi.

## Oracle independen, belum bukti runtime

Akuntansi: stokG1 1.000kg×10rb+1.500kg×15rb=2.500kg/32,5jt; order100karung×25kg, harga500rb/karung. A60:pendapatan30jt; FIFO HPP17,5jt/sisa15jt atauAVERAGE19,5jt/sisa13jt. B40:pendapatan20jt; FIFO15jt/AVERAGE13jt. Totalstok0/HPP32,5jt, gudang2tetap. DP10jt tetap; posisi neto sesudahA20jt/sesudahB40jt, tanpa pengalokasian/penerimaan kas kedua. QA memakai oracle tambahan independen 28jt untuk mendeteksi hasil yang menyalin kode.

Rujukan reviewer: [IFRS15](https://standards.xrb.govt.nz/standards-navigator/nz-ifrs-15/) paragraf31–38/105–108 dan [IAS2](https://standards.xrb.govt.nz/standards-navigator/nz-ias-2/) paragraf25–27/34. Referensi Kledo terarah: [alur parsial](https://kledo.com/faq/kategori/penjualan/2/), [stok/piutang belum ditagih](https://kledo.com/faq/kategori/penjualan/3/), [status Pengiriman](https://kledo.com/faq/kategori/penjualan/8/). Label Open Kledo bukan bukti kendali berpindah. Tidak ada akses tulis Kledo.

## Bukti saat checkpoint

21unit input/form/presentasi/startup baru PASS lokal. Source review independen akuntansi/arsitektur/PostgreSQL/UX selesai; implementasi SQL/backend/frontend serta adapter operator telah mulai. Belum ada PASS PostgreSQL46, browser transaksi46, migrasi/restore46, CI exact atau rilis67. Pin46 nol dan gate fail-closed. FullCI tidak dijalankan/tidak diperintahkan; Beta66 tetap aktif.

Gerbang berikut: review source final, native18.7 discovery/digest, pin exact yang direview, core/race/rollback/restore/coldstart resmi, QA browser HP/desktop terang/gelap dan UI independen; checkexact dan promosi reader/DBbridge46, backuprestoreprivat, migrasi, aktivasi/observer/HTTPS. Setelah skema46 rollback minimum reader46/bridge46 dengan writer dijeda; tidak kembali ke45 yang tidak memahami stream stok baru.
