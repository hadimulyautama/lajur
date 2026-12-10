# Prepared seed mixed71 — belum dieksekusi

Pemilik eksekusi: integrator/root. Berkas `tests/supplier_money71/seed_mixed71_sources.py` baru disiapkan untuk review; tidak dijalankan terhadap database.

Target dibatasi ke functional fixture541, database `lajur_supplier71_http_bcf0c53f266d`, module `e0730539…`, source runtime `2ff657b4…`, baseline99 jurnal. Tidak ada Beta, CI, browser, owner, SET ROLE, GRANT, DDL, DML tabel langsung, master baru, atau pemilihan metode biaya.

1. Preflight genuine Client lajur_pilot_a/TLS verify-full/network-none. Baca pemasok CV Integrasi Bank61, gudang aktif39f77301-3a3c-4d31-8172-19023901a794, produk dibeli aktif beserta profil/akun persediaan-HPP aktif, periode terbuka pada tanggal WIB server, dan fakta policy existing. Tidak mengisi policy yang kosong.
2. Pilih akun AP yang ada (default2100, wajib lolos choices public69) dan GRNI yang ada dari public68, berbeda dari AP. Tanpa pilihan eksplisit, hanya satu akun berlabel GRNI/belum ditagih yang boleh dipilih. Bila tidak ada/ambigu, STOP sebelum menulis apa pun; tidak membuat akun atau memakai liabilitas lain secara tebakan.
3. Buat satu PO barang baru nonposting via public65 dengan pratinjau pengadaan67, satu base unit harga Rp10.000 tanpa PPN. Snapshot unit/rasio berasal dari server. Lakukan preview receipt68 dan direct26 sebelum financial posting; bila writer resmi membutuhkan metode biaya, STOP dengan pesan asli, jangan menetapkan FIFO/rata-rata. PO baru nonposting pada tahap ini dapat sudah tersimpan; ID-nya tetap dicatat untuk rekonsiliasi, tanpa diulang.
4. Buat satu direct_goods baru via public26 (Rp10.000), refresh preview lalu satu penerimaan diakui via public68 (Rp10.000), kemudian satu tagihan dari penerimaan via public69 (Rp10.000). Tidak mengubah source lama, DP, master, atau dokumen aset. Tagihan69 tidak boleh menambah stok lagi.
5. Semua UUID/intents/FP tersimpan sebelum satu panggilan writer. Setelah setiap save, readback request/dokumen resmi; bila ACK hilang/gagal, coba baca saja lalu STOP, tanpa resend, zero-result retry, atau resume otomatis. Receipt existing membuat skrip menolak start kedua. Kegagalan sesudah satu step sukses dapat meninggalkan seed parsial; integrator harus merekonsiliasi ID yang tersimpan.
6. Target sukses99→102 jurnal (3 jurnal seimbang); stok pair terpilih +2 base unit/+Rp20.000, AP +Rp20.000 dan GRNI net0. Semua99 jurnal/line lama, aset, DP, dan tagihan lama harus utuh. Dua sumber baru dibiarkan belum dibayar untuk QA mixed types berikutnya.

Eksekusi setelah review root: `PYTHONPATH=tests/supplier_money71 <PY> tests/supplier_money71/seed_mixed71_sources.py --execute-reviewed --grni-account <kode-sah-existing>`. Tanpa flag tersebut skrip hanya mencetak PREPARED_NOT_EXECUTED dan tidak membuat Client/koneksi. Receipt: `docs/qa/paket-pemasok-lot71/MIXED-SOURCES-SEED.json`.

Batas bukti saat persiapan: hanya syntax/static check; nama akun GRNI, kecocokan katalog dan prasyarat writer belum diuji runtime. Tidak ada klaim seed atau posting telah lulus. Integrator meninjau kontrak dan menjalankan sendiri ketika slot fixture aman.
