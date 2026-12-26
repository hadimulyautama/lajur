# Batas projection historis dan adaptor murni — Tim Tiga

Status **DRAFT BOUNDARY ONLY, NOT CONNECTED**. Parent `b7ae62ef4046597690b2b11172c10d976dd9b217`, semantik sumber exact #108. Ini implementasi privat empat berkas baru: modul batas, unit terarah, kontrak DTO, dan handoff. Tidak mengubah shared hooks, host, SQL/RPC, skema, grant, writer atau data Beta. Tidak ada transport, koneksi DB, seed baru atau fixture tandingan.

## Kode yang dapat ditinjau

`plan(baseline)` membuat batch deterministik dari IDs jurnal yang masih belum terpetakan. `adapt(baseline, pages)` memvalidasi seluruh jawaban, lalu menghasilkan alokasi kategori dan rekonsiliasi. Bagian baseline yang sudah terverifikasi atau transfer internal tidak diminta ulang. Konflik bukti baseline tidak bisa diputihkan oleh projection.

Producer historis belum dimiliki, direview atau dipasang. Hanya caller resmi kelak boleh memasok hasil producer yang telah diverifikasi dalam snapshot yang sama. Jangan menerima page JSON dari browser sebagai bukti. Fingerprint hanya mengikat konsistensi tenant, periode, ledger, kelompok kas, baseline, versi kontrak dan evidence; ia bukan autentikasi atau bukti snapshot DB nyata. Result selalu berstatus `DRAFT_BOUNDARY_ONLY_NOT_CONNECTED`, sekalipun seluruh data model terpetakan.

Kontrak `PROJECTION-BOUNDARY-v1.json` adalah draft internal DTO, bukan endpoint/OpenAPI atau slot migrasi yang dialokasikan. Nilai uang menggunakan string minor kanonis, tanpa float, exponent, pembulatan atau boolean. Hash batch bukan nomor transaksi, counter atau receipt posting.

## Hitungan yang boleh dipertahankan

| Kondisi | Hasil |
|---|---|
| Ledger kas sah, sumber belum tersedia | Saldo awal + seluruh mutasi = saldo akhir; mutasi tetap belum terpetakan |
| Batch lengkap barang 200 + aset 100, kas 300 | Operasi −200 dan Investasi −100; setiap bagian dihitung sekali |
| Jumlah alokasi lengkap tetapi satu tujuan tidak eksplisit | Bagian yang terbukti dihitung; bagian lain tetap belum terpetakan |
| Cakupan alokasi tidak lengkap atau jumlah tidak cocok | Seluruh jurnal belum terpetakan; tidak menebak fee atau mengambil residual |
| DP pada engine65 dengan sumber goods/fixed_asset eksplisit | Mengikuti sumber ekonomi, bukan nama storage |
| DP legacy tanpa tujuan eksplisit | Belum terpetakan; marker kosong tidak menjadi bukti buatan adaptor |
| Refund barang/aset | Mengikuti snapshot historis sumber pemilik kaki kas, bukan semua refund menjadi Operasi |
| Pembalik dengan anchor asli sah, termasuk di luar periode | Arah gross dibalik, tujuan/alokasi historis tetap; anchor tidak dihitung ulang |
| Original, pembalik dan pengganti berada dalam periode | Seluruh posted cash leg dihitung sekali; tidak latest-only atau menghapus histori |
| Pendanaan manual tanpa tujuan eksplisit | Belum terpetakan; subtotal Pendanaan nol berarti belum ada bagian terverifikasi, bukan tidak ada pendanaan |
| Halaman hilang/ganda, tenant/snapshot berbeda | `BoundaryError`; tidak ada hasil projection parsial yang dipromosikan |

Keadaan unavailable atau record hilang bukan nol aktivitas. Bila caller tetap menampilkan rekonsiliasi setelah error, ia hanya boleh memakai baseline tenant/snapshot saat ini yang masih sah. Setelah sesi/perusahaan berubah, hasil lama harus dibersihkan. Jangan memakai klasifikasi cached dari tenant atau periode sebelumnya.

## Hubungan koreksi dan versi

Setiap kaki kas mengikat owner event/revision dan alokasi immutable. Mode latest ditolak. Pembalik memerlukan anchor asli, revision maju, identity kaki dan alokasi baru, arah kas berlawanan, serta tujuan/jumlah/fingerprint alokasi yang sama dengan asal. Bila asal juga berada dalam rentang, seluruh identitas, tanggal, cash leg dan snapshot harus cocok.

Anchor di luar periode hanya bukti asal; tidak masuk total arus lagi. Pengganti membawa event/revision dan hubungan asalnya. Semua kaki posted tetap berada pada baseline. Snapshot fingerprint pada record adalah composite evidence per kaki; tidak diasumsikan identik antara pembalik dan pengganti dari satu event.

Hasil mengikat seluruh evidence, termasuk fingerprint sumber, bukan hanya nominal/kategori. Urutan halaman, alokasi dan ukuran batch tidak mengubah hasil ekonomi atau fingerprint evidence. Duplicate/alias record, cash leg atau allocation identity yang dipakai dua jurnal menahan claim terkait, sehingga adapter71 dan underlying leg71 tidak dihitung ganda.

## Varian penerimaan tanpa tujuan +30

Kriteria baru Jimmy digunakan sebagai **satu varian model DTO** pada harness unit yang sama. Subtotal oracle Desember yang sudah diberikan dipertahankan sebagai input baseline: Operasi +80, Investasi −100, Pendanaan +100. Penerimaan bank +30 tanpa tujuan ekonomi tetap belum terpetakan. Dengan kas awal 1.000, hasil model menjadi kas akhir 1.110 dan arus total +110; `classification_complete=false` dan `requires_review=true`.

Ini tidak menguji ulang 26 cek oracle utama, tidak membuktikan receipt/posting Desember, tidak membuat jurnal kredit penampung nyata, dan tidak mengubah oracle tanpa tambahan. Subtotal pendanaan +100 pada unit adalah baseline yang diberikan kontrak, bukan hasil adaptor menebak pendanaan manual. Semua unknown ditandai perlu review; ambang materialitas tidak dibuat sendiri.

## Bukti yang benar-benar dijalankan

41 unit baru murni lulus pada run awal. Review kode kemudian memperketat identity anchor dan fingerprint evidence; 9 kasus baru ditambahkan dan hanya 19 kasus delta/terdampak dijalankan (9 baru + 10 lineage/determinisme yang terdampak). Semuanya lulus. Tambahan +30 diuji sebagai satu kasus baru; setelah flag incomplete/review ditambahkan, hanya kasus itu yang diperiksa ulang.

Total 51 kasus unik. Body 41 kasus awal tetap identik. Receipt menyimpan hash source/test dan batas bukti. Tidak mengulang 37 model provenance, 16 PG core, 12 model reader, 26 oracle Desember atau suite kosmetik. Tidak ada bukti baru DB, role75, HTTP, browser, transport, native projection atau metrik SLA. Impor alat pembuat dokumen sempat kekurangan PYTHONPATH dan berhenti sebelum penulisan dokumen; dependensi lokal diperbaiki tanpa instalasi atau uji ulang.

## Gerbang menuju Tim Satu melalui Jimmy

1. Tetapkan ownership, DTO dan arti setiap field projection historis resmi sebelum SQL/RPC dibuat. Tidak ada pseudo RPC atau raw SELECT untuk membuat mock tampak native.
2. Ikat producer pada IDs receipt/posting Desember yang sama dan source version pemilik kaki kas. Jangan membuat seed tim masing-masing atau memakai detail dokumen terbaru untuk histori.
3. Buktikan sesi, tenant, peran, readiness75/successor dan satu RR/RO lintas halaman, termasuk stale/partial source. Fingerprint yang diberikan unit tidak membuktikan enforcement tersebut.
4. Bila reader RPC kelak disetujui, integrator mengurus registry, seal dan rollback; tidak memberi SELECT ke tabel privat. Pendanaan manual yang memang tidak menyimpan tujuan membutuhkan kontrak evidence tersendiri.
5. Host `/laporan` dan shared hooks tetap tidak disentuh. Semua irisan tetap satu paket; tidak ada rilis parsial atau deploy oleh Tim Tiga.

Rollback privat cukup revert empat berkas baru; tidak ada data atau skema untuk dibalik. Tidak ada fixture, proses DB atau rahasia baru yang perlu dibersihkan. Source, model dan bukti sengaja disimpan. Kontrak ini belum siap dihubungkan ke host atau dinyatakan kelulusan runtime.
