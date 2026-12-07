# Paket70 — PPN Biaya Berulang dan semua daftar ponsel

Status: **kandidat lokal; Beta masih69**, belum push/deploy70. Baseline aplikasi `bfffc6795ec765c08cb9ef2599b6673df7c5820a`, schema58. Peta kanonis tetap `rebuild/REGISTRI-FITUR.md`; tidak membuat peta Kledo kedua. Neraca Saldo bukan bagian paket ini.

## Kontrak dan sumber

- Template PPN menyimpan `pajak_id`, mode termasuk/belum termasuk dan masukan/beban. Versi terbaru dipilih pada tanggal kejadian, baru diperiksa dukungannya; tidak fallback ke versi lama. Metode umum terutang/nol mengikuti mesin Biaya biasa. Referensi jadwal bukan verifikasi Faktur Pajak.
- Legacy tanpa PPN dan snapshot/receipt sukses tetap utuh. Resolver mengunci master berurutan; katalog tidak tersedia menghasilkan receipt Pajak tertahan, tanpa jurnal/dokumen atau ordinal maju.
- Source59 final `b79f82daf246f90f5a7c981d2947f3632b0c323781da0861f57e8526a487d9af`. Source awal `e6e83d36…` superseded karena benturan alias SQL yang ditemukan melalui Simpan nyata; transaksi gagal rollback. Revisi dipasang ulang terbatas pada fixture, diuji fresh58→59 dan rollback.
- Snapshot aplikasiF:271berkas, SHA `109b13651122d517bf614cdd9c5b07f06c950eeda89b141d27369a52abcb3740`. Seluruh migrasi dan11berkas form/writer/preview/runner finansial identik dengan faseA yang diuji melalui browser. DeltaC/D meliputi presentasi semua daftar/riwayat, identitas baca dan perbaikan pembaca nomor.

## Bukti yang sudah selesai

| Bagian | Hasil | Batas |
|---|---|---|
| Clone fisik58 |142tabel/4sequence dan semua fingerprint cocok |Sintetis lokal, bukan backupBeta |
| Migrasi59/rollback |Native18.7 PASS, OID/ACL/role/fakta lama tetap |Bukan deploy |
| O4 native |Dr beban336.000 +PPN Masukan22.000 =Cr utang358.000 |Fixture awal memakai2pemasok dan akun1131 yang termasuk Bank; jangan menyebut cash0 dari fixture ini |
| O1 native |Beban213.300 +PPN Masukan16.500 =utang229.800 |PPN total19.800;3.300 menjadi biaya |
| Pembulatan/hold |Setengah sen per item, termasuk PPN, neto0 ditolak, tarif0 bersnapshot; gap/metode/akun/arsip tertahan |Tidak menetapkan tarif legal |
| Replay/pemulihan |Kejadian sukses tidak dihitung ulang; gagal pulih pada ordinal sama; snapshot lama tetap |Eksekusi lintasbulan D≠E hanya oracle tanggal, bukan manipulasi jam native |
| Konkurensi/otoritas |Lock posting/arsip dua arah; tick ganda satu jurnal;14penolakan privateRPC; tenant lain tetap |Dua koneksi nyata dengan bukti tunggu lock |
| UI finansial baru |13pemeriksaan bisnis: Save303, tick sekali, Ubah template/Jeda/Lanjut/Hapus, Batal no-write,3pemasok dan VAT1197 nonKasBank |Ubah template bukan koreksi jurnal hasil |
| Batas50/51 |50baris seimbang44,40;51ditolak atomik tanpa draf/posting/jurnal/baris/ordinal maju |Dataset baru root, bukan mengulang UI lama |
| D4 koreksi hasil |Sesudah publikasi versi masa depan7,5%, koreksi hasil bertanggalD tetap11%: neto41,00 +PPN4,51 =utang45,51; pembalik/pengganti tertaut dan replay tepat sekali |DatasetCAP50 baru; tidak mengubah hasil UI9a7244 |
| Operator rilis |Rehearsal142→142/4sequence/55→56, backup+restore terkarantina, cleanupUNFROZEN PASS independen |Pemulihan dalam cluster sintetis, bukan PITR/lost-volume |
| Jurnal Umum |Pembaca UNION UUID/text diperbaiki; native51baris dan Buku Besar PASS |BrowserC/D JurnalUmum10baris serta Compact/Expanded lulus; batas visual terpisah |
| Identitas baca |KasBank menambah ordinal field7; stok menambah key komposit aktual field13, first6/12nilai dan urutan sama |Tidak membuat kolom/UUID stok rekaan |

Fase UI finansial memiliki satu keterbatasan rekonsiliasi transport: preview formulir kosong di root CTA yang ditinggalkan menghasilkan origin422 tanpa observasi respons selesai di browser. Semua lima aksi finansial303 dan hasil Sistem terkonfirmasi. Laporan mentah tetap `STOPPED_NO_RETRY`; penutupan terpisah: `FINANCIAL_SCOPE_PASS; STRICT_TRANSPORT_UNMATCHED_READONLY_PREVIEW`. Tidak ada replay finansial untuk menutup keterbatasan ini.

## Daftar dan kontrol

Semua daftar biasa di HP memakai satu kolom dan data yang diambil per halaman; desktop, filter, urutan, seluruh nilai dan tindakan native dipertahankan. Daftar primer memakai kartu ringkas; rekaman audit/laporan mempertahankan semua pasangan label–nilai serta aksi aslinya. Identitas item/ordinal/versi mengalahkan URL agar beberapa baris menuju dokumen sama tidak terhapus saat deduplikasi. Matriks rekonsiliasi dan kisi isian tidak diperlakukan sebagai daftar faktur.

Cakupan: Biaya/Sekali–Berulang; Penjualan semua tahap; Pembelian; master Akun/Kontak/Grup/Produk/Satuan/PPN/Gudang/Barang/Formula; jadwal; Jurnal Umum/Manual; riwayat/detail/pembayaran/audit; Buku Besar Compact/Expanded; KasBank; piutang/utang; saldo/kartu stok; transfer dan konversi. Nilai debit–kredit, perubahan dan saldo kuantitas/nilai harus tetap lengkap.

BuktiA: Chromium360 append10→12unik untuk11Desember+1November, heading bulan sekali, Back kartu11 ke konteks logis, filter/urut dari server dan readonly142/4 tetap. TanpaJS390 nativehalaman1→2 PASS. Review visualA **FAIL** pada kolom lama dobel, nama terlalu sempit dan rupiah terputus; sourceC memperbaikinya dan gambar pengganti Chromium360 terang lulus independen. SourceE menutup temuan caption/kontras BukuBesar dan lebar kolom desktop; bukti gulir kolom kanan sedang ditutup.

## Gerbang tersisa dan kepemilikan

Root satu pemilik integrasi/rilis. Backend: `backend_penjualan_utuh`; frontend primer/shared: `frontend_penjualan_utuh`; daftar lain: `frontend_daftar_lain70`; master/audit: `frontend_daftar_master70`; QA: `qa_penjualan_utuh`; review UI: `ui_ppn70`; UX: `ux_ppn70`; PostgreSQL: `postgres_ppn70`; akuntansi: `akuntansi_ppn70_final`; pajak: `pajak_ppn70`; SRE: `sre_ppn70`. Ini penugasan pada chat ini, bukan pemindahan instance lama.

QA Chromium enam konteks, riwayat/detail, gagal/ulang/stale GET, tanpaJS dan konteks Kembali lulus; WebKit crash sebelum halaman/login sehingga BELUM DIUJI. Sisa sebelum rilis: penutupan gambar kanan desktop, commit/push/check GitHub exact, reader59+worker0/drain, backup freshBeta, migrasi59 lewat operator resmi, aktivasi dan verifikasiSHA/HTTPS/health. Tidak ada CI penuh. Workflow428957709 diverifikasi `disabled_manually`; workflow terarah tetap aktif. Jika offline: baca receipt/proses/HEAD dahulu, jangan ulang operasi yang hasilnya belum jelas.

DeltaD terhadapC hanya renderer daftar akun LabaRugi serta whitelist konteks GET pada Kembali (tipe Kontak dan halaman/rincian BukuBesar). Perhitungan/status penutupan tidak berubah; Neraca Saldo tetap di luar paket.

## Penutupan SourceE

DeltaD→E tepat empat renderer: KartuStok, BukuBesar, Biaya dan BiayaBerulang. Writer/migrasi finansial tetap exact faseA. KartuStok memperbaiki pembacaan label snapshot retur immutable serta wrapper pager semantik; browser membuktikan10→18 event unik, server10+8, enam field dan rekonsiliasi0 pada360/390/1366. Tidak lookup master kini atau mengubah nilai historis.

Pemeriksaan lokal berbasis perubahan memilih **129 file unit**, semuanya lulus. Dua kegagalan pemanggilan tes ditutup: import test70 langsung yang belum menyertakan folder tes, dan assertion `<table>` lama yang tidak menerima atribut semantik. Assertion bisnis/kerangka/query dan hasil gagal mentah tetap disimpan;115 file yang sudah lulus tidak diulang pada penerusan terakhir. **CI penuh NOT RUN**; pemeriksaan GitHub exact belum dimulai. Fullworkflow428957709 masih `disabled_manually`; cabang baseline69 tidak dilindungi, rulesetsAPI tidak tersedia pada paket repo sehingga tidak diklaim berhasil diperiksa.

Matriks sumber: [CAKUPAN-DAFTAR70.md](CAKUPAN-DAFTAR70.md). QA aktual membedakan24rute utama berisi data versus kosong, riwayat, laporan, dan runtime WebKit yang belum tersedia. Matriks tidak mengklaim semua keadaan transaksi telah ditulis ulang melalui browser; finance hasil native/browser mempunyai receipt terpisah. Tidak ada transaksi hosted70.

Readback Railway terakhir: web69 `43dea1c5-229c-4764-95f9-df220415f4d2` dan DB `4e7b8d03-53ea-4de5-ac7d-112eeaf0e154` SUCCESS, staged kosong. DB source `060cc5d68cb029bc15ffa2805b3f652cf4b625fa`, rootconfig/DockerfilePG dan volume khusus cocok. Promosi70 belum diterapkan. ReviewerSRE baru `sre70_promotion_review` menegaskan freshbackup/restore, minimumrollbackreader59, namespacebaru0700 dan tidak memakai assertion tabel baru kosong dari69.

## Delta akhir F dan gerbang promosi

F berbeda dariE hanya satu properti CSS nama akun LabaRugi: memakai `var(--ink,#213d31)` agar nama tidak hilang pada tema gelap. Delapan belas regresi laporan lulus; source query/HTML/nominal tidak berubah. Bukti finansial, migrasi, operator, semua daftar dan StockE tetap exact untuk bagian tidak terdampak. Foto LR pengganti390/1366gelap lulus: kontras nama13,376:1, field/nominal/THscope tetap. Tidak mengulang transaksi.

QA E membuktikan kolom kanan desktop Biaya/Berulang terjangkau melalui keyboard di wrapper terbatas, tanpa overflow halaman atau nominal terpotong. Foto Biaya diambil ulang setelah scroll benar-benar stabil; receipt lama dipertahankan. Akun kini termasuk inventaris:24rute utama, enam konteks Chromium;20key nyata, server10+10, kartu20unik/desktopNext dan aksi Ubah/BukuBesar sekali.

Kandidat E lokal `6d778a29102562b9c8f398394ade7636576d18b2`, belum push. Pemeriksaan metadata hosted baca-saja PRE70A lulus pada DB69 source060cc5/schema0058,55marker142tabel/4sequence; tidak ada freeze/migrasi/penulisan. Ini inventaris awal, bukan pengganti checks_before/golden dan pemeriksaan footprint operator resmi.

Bukti akhir QA: F390gelap `ebbeb50318` dan F1366gelap `cc34e0934b` lulus tiga pemeriksaan per konteks. Foto Biaya kanan stabil `aabf74e3f5`/`36a85cfc4f` menjaga geometri sebelum–sesudah gambar. Semua konteks/proxy/koneksi QA sudah ditutup,142tabel/4sequence tidak berubah pada sesi baca. Penutupan visual independen serta CI GitHub exact dicatat terpisah; tidak ada klaim WebKit atau hosted financialPOST.


## PENUTUPAN — AKTIF BETA70

Semua checkpoint kandidat di atas merupakan histori. Aktif `7635d1d2f5673ec767269c6361afdff87936382d`/schema0059, webfc602eb6/DBacb81a8f SUCCESS; lima flag1/6heartbeat siap. Empat checks GitHub exact SUCCESS, freshbackup/restore142tabel–4sequence, golden/fakta lama tetap dan cleanupUNFROZEN. Web212hash+DB271hash diverifikasi; HTTPS200/401. CUA bind timeout sehingga UI hosted sesudahlogin belumdiverifikasi. [Rilis](../../BIAYA70-RILIS.md), [receipt](../../bukti-biaya70-rilis.json). Tidak mengulang operasi yang sudah PASS.
