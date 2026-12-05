# Perbaikan UI/UX Penjualan — kandidat belum tayang

Baseline Beta `1ac74987926ba6c4f6e0b5abfcdeb5190773940f`, skema0042. Keluhan langsung Wahid: halaman Penjualan membingungkan, UI/UX buruk. Irisan ini mendahului aksi transaksi baru. Peta Kledo tetap [REGISTRI-FITUR.md](REGISTRI-FITUR.md), tanpa peta kedua. Status rilis dan exact final mengikuti receipt promosi; dokumen ini checkpoint kandidat.

## Bukti masalah dan keputusan

Root meninjau dua halaman Beta melalui browser resmi, perusahaan contoh existing, baca-saja: daftar Jasa mencampur linkhalaman dan CTA; daftar Barang memakai susunan berbeda dan uraian kontrak panjang sebelum tabel. Tab pengguna dikembalikan ke daftar semula; tidak ada simpan/pembayaran/hapus atau perubahan tema/akun. Review UIvisual `ui_visual_recurring42` dan UXalur `ux_sales61` terpisah mendukung masalah dari sumber. Frontend `frontend_sales61` menilai rendering/semantik/form dan tema. Ini bukan klaim inspeksi visual independen atas screenshot yang belum tersedia.

Keputusan: perbaiki presentasi existing, pertahankan URL, writer, field, peran dan kontrak transaksi. Koreksi langsung Wahid setelah rilis62: Faktur Jasa dan Faktur Barang harus tetap tersedia saat berpindah jenis. NAVIGASI54 tidak boleh menyembunyikan pilihan jenis faktur hanya karena salah satunya merupakan tujuan awal sidebar. Sharedheader mempertahankan Jasa/Barang/Umur Piutang; satu label halaman aktif dan tautan saudara yang nyata. Kembali/breadcrumb global tetap untuk konteks asal, tanpa halaman pemilih wajib atau tab semu.

| Halaman | Delta kandidat | Bukti/gerbang |
|---|---|---|
| Daftar Jasa | Judul Faktur Jasa; navhalaman terpisah dari Tambah; Riwayat Dihapus sekunder; pencarian lebih ringkas; label Status pembukuan untuk Diposting/Draf | Source/52unitawal lulus; browser390/1366 belum |
| Daftar Barang | Komponen nav sama, Tambahterpisah, batas kredit/satuBarang/gudang/tanpaPPN ringkas | Source/52unitawal lulus; browser belum |
| Piutang dan riwayat hapus | Konteks navigasi Penjualan yang sama, filter/reader/pagination tetap | SQL/POSTASTidentik; browser belum |
| Detail Jasa | Nomor/status, total/sisa dan metadata terkelompok; tabelitem; aksiinvoice terpisah dari CatatPenerimaan; jurnal sebagai rincian | Error/values otomatis membuka disclosure; alertfocusable/autofocus. Bukti interaksi/fokus browser belum |
| Detail Barang | Total/sisa, pelanggan/tanggal/gudang dan barang sebelum rincian stok/HPP/jurnal | Nilai dan sumber snapshot tetap; link KartuStok berfilter tetap. Browser belum |
| Editor Jasa/Barang | Bantu Cari/Periksa/Tambah/Hapusbaris sekunder; Simpan tetaputama; ketentuan Barang diringkas dengan rincian tersedia | TemuanP2darkditutup memakai classsecondaryexisting; field/action/POSTtakdiubah |

## Yang tetap belum tersedia

Barang belum mempunyai Ubah/Hapus/Duplikat/penerimaan/retur; penjelasan tetap nyata dan tidak ada tombol seolah berfungsi. Akuntansi/QA merekomendasikan Hapus aman untuk salahcatat, DBA menilai Duplikat paling siap; keputusan writer ditunda karena arahan UI terbaru. Penerimaan Jasa terikatFKJasa, tidak boleh langsung dipakai Barang. Jasa masih SimpanDraf→Periksa/Posting; tidak diklaim seluruh parity Penjualan selesai. Status Diposting bukan status lunas.

## Bukti terarah dan batas

52unit/6entrypoint lokal lulus, ditambah10kasusdelta padaDuplikat/Hapus setelah perbaikan tema/fokus. Ini tes memori/renderer/HTTPstub, bukan PG/browser/fullCI. ASTseluruh25SQLcalls dan6POSThandlers pada3modul sama denganbaseline; `_write`, auth, parser Jasa juga sama. Domain, migrasi, valuasi, kerneljurnal, penomoran, flags dan izin tidak diubah.

Mac dalam peringatan memori menurut readback koordinasiPadiFlow; root tidak membuka Docker/lab/benchmark atau QA browser berat. PaketQA tampilan sintetis disiapkan QA independen untuk runnerUbuntu existingrepo. Jobbaru `sales-ui` pada workflowterarah hanya aktif untuk pathpresentasiPenjualan/sharedshell/QA terkait; checkoutpinned/readcontents/persistcredentialsfalse, Playwright1.56.0 dari pinexisting, Chrome bawaanrunner, artifactsynthetic3hari. Tidak ada layananDB, aksesBeta, datanyata, rahasia, eksporKledo, Library/cloudtransfer atau CIpenuh. Fullworkflow tetapbyteidentik dan takdipicu. Kandidat belumdipush/deploy pada checkpointini.

Paket browser adalah bukti tampilan/interaksi pada rendererexisting dengan fixtureHTML/readstub, bukan PostgreSQL/RLS atau keberhasilan posting. Harus menutup desktop1366/HP390, terang/gelap, navigasi/Back/Batal/disclosuretanpatulis, status/CTA/hierarkisecondary, error409retained/open/focus, input+control/overflow. Screenshot dinilai terpisah olehUIvisual sebelum rilis. Sourceproof/testlog dan batas disimpan di `lajur-sales-ux-runtime`.

## Promosi/rollback

Push kandidat privat untuk CI terarah exact; tanpa fullCI, skip atau bypass. Deploy hanyaweb Betaexisting sesudah QA relevan lulus; sourcebranch/commit saja, skema0042/DBbridge/flags/worker/sealedmap tetap. Verifikasi source runtime, HTTPS/login/proteksi, heartbeat, serta tampilan authenticated baca-saja bila sesi resmi tersedia. Tidak entry/mutasi hosted. Rollback kodeke1ac7498 pada schema42; tidak ada downgrade/migrasi/restore data. Riwayat, pembayaran dan GL tetap pada mesin asal.

## Penutupan delta dari run47554863980

Runpertama head3bda5dd tetap merah dan dipertahankan. Unitgate menolak literalPlaywright pada seluruhworkflow lama; kontrak kini memisahkan unitjobtetapbrowserfree dari salesUIjobbounded eksplisit. Seluruh gerbangfullmanual/exactSHA/authorization, laranganservices/fullfallback dan selectorNOTRUN tetap;12policytest lulus lokal, termasukscopeUIpositif/financeSQLREADMEnegatif, pins/timeout/gates/noSecrets/noDeploy/noContinueOnError. ReviewSRE menerima delta, bukan menganggaprunmerahlulus.

Harness browser strictselector menemukan outer+nestedsummaryHPP; diperbaiki ke immediatechild unik/exact/open, tanpa mengubahappatau mengurangiassertion. Screenshot awal1366terang memperlihatkan P2breadcrumbTambahmasihDetail dan tanggalnativeberbeda locale, plusgapfilterP3. Rootmenutup lewatmodebreadcrumb dari editorreadyactual (bukanquery/scaffold), captionDDMMdinamis tanpaubahISO/type/name/value/POST, dan marginfilter20px. Frontend menerima sourceJS; runtimeHP/dark tetap menunggu. QA screenshot sekarang memakaiURLcanonical, denganBackflow danassertionbreadcrumb/datecaptiondinamis. Tidak ada browserMac ataumutasiBeta.

## Review visual final dan perbaikan nominal HP

Head83b87bc lulus kedua job terarah pada run47556483654:60 pemeriksaan tampilan/interaksi,108 PNG,147 hash aplikasi sesuai, Chromium158/Playwright1.56, tanpa pageerror atau request eksternal. QA independen menerima receipt terlingkup; ini tidak membuktikan writer, PostgreSQL/RLS, hosted atau CI penuh. Review UI atas21 screenshot tetap HOLD karena nominal ringkasan dan rincian Jasa/Barang terpecah pada390px di kedua tema. Hasil hijau otomatis tidak menggantikan review visual.

Delta berikutnya membentuk ringkasan nominal satu kolom di HP serta menjaga jumlah/harga/total rincian tetap satu baris, dengan scroll horizontal tabel terlokalisasi. Tidak mengubah nilai atau payload. Harness independen menambah pemeriksaan ukuran teks/sel dan containment; perlu hasil exact head serta penutupan visual ulang atas delta tersebut sebelum deploy. Breadcrumb, caption tanggal dan jarak filter dari temuan sebelumnya sudah ditutup oleh reviewer UI. Matriks awal di atas adalah histori checkpoint, bukan status final rilis.

## Koreksi navigasi jenis setelah rilis62

Rilis62 exact55e62f3 aktif pada deployment eaa3adb6-c13f-4c38-b215-3bf1389c1f48/schema0042. Pengguna menemukan Faktur Jasa menghilang ketika berada di Barang. Ini bug keputusan navigasi root, bukan masalah hak atau data. Hotfix terpisah dari baseline live menghapus filter tersebut pada helper presentasi saja. Reviewer UX menerima kontrak tautan saudara; QA perlu membuktikan ketiga pilihan konsisten pada setiap halaman dan alur Jasa→Barang→Jasa secara desktop/HP, termasuk keyboard. Kontrak unit lama yang melarang linkJasa diganti dengan aturan pilihan saudara dari permintaan user terbaru, sambil menjaga satu currentlabel, tanpa tabsemu, dan tanpa tautan lintasmodul tambahan. Tidak ada SQL/writer/migrasi. Exact tes dan rilis hotfix mengikuti receipt promosi tersendiri, tanpa menganggap bukti62 sudah menguji requirementbaru ini.
