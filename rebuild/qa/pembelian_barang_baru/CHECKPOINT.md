# Checkpoint Penawaran barang baru — 8Des2026

## Aktif dan selesai: hotfix #73

Web `77dadc2de9d6dc08a7b36d17024092a1df78c0c9`, deployment `722d893d-2205-4829-a8e1-1adfdf0f05ab` SUCCESS. DBreader `ae9a47d1cc972a4cf401ede4b9e3b41edad7f821`, deployment `a5df81d5-e578-4931-996d-16ed4f23dcb0`, skema0064. PR73/74. Dua targeted Actions47977523634/47978244345 SUCCESS; browserCI pathselector skipped, bukan browserCIyangdijalankan. FullCI tidak dijalankan.

Beta operator `5a74cbadfb0046ebafd3e7f1d13a2438` PASS/COMPLETED/UNFROZEN. Kedua cadangan/pemulihan172tabel/4sequence lulus, metadata dan fakta lama tidak berubah selain registry60→61. Cadangan dan dump tetap internal, bukan proof lost-volume/PITR. Runtime14flag1, empatengine×dua perusahaan heartbeat siap sejak aktivasi, antrean0, TLS dan HTTPShealth200. Tidak membuat transaksi bisnis hosted.

Bukti durable: runtime root `lajur-kas-bank61-runtime/hotfix64/promotion/RELEASE73-ACTIVE.json` dan tiga RESULT hotfix64-{postop-beta,web-active,workers-active}. Rollback minimum reader64 dengan flag0; jangan kembalikan reader63 atau restore di atas data aktif.

## Kandidat berikut, BELUM TAYANG

Worktree `lajur-penawaran-barang-baru-des8`, cabang `fitur/penawaran-barang-baru-des8`, basis exact77dadc2. Owner perubahan dan rilis root. Tidak push, deploy, staging Railway, migrasi65 atau perubahan Beta untuk kandidat ini. Kandidat lama691e259 tidak dipasang karena membuat register lebih dahulu dan tidak memenuhi koreksi Wahid.

Tersimpan:
- input normalizer dan total Decimal, parser form multibaris, adaptor baca/store dan render editor baru; belum ada wiring rute.
- `source65.sql` di direktori QA SAJA: prototipe additive header/versi/item/nomor/sumber, satu writer nonposting memakai requestledger existing, source versi immutable, FORCE RLS dan constrainttrigger. Bukan installer/migrasi rilis.
- `KONTRAK.md` memuat arahan terakhir: pemasokdicari; nama/jenis/merek/model/spesifikasi opsional sesuai kebutuhan; jumlah/satuan/harga; tanpa register awal; serial/lokasi pada penerimaan; akun/penyusutan bukan syarat Penawaran; data dibawa sampai pencatatan. Tidak ada kebijakan pajak/kapitalisasi yang ditebak.

Bukti kandidat:
- 15unit terarah PASS untuk normalisasi, pembulatan, tipe tanggal, bentuk form, penambahan/penghapusan baris tanpa mengubah request dan render/recovery. Perintah: `cd rebuild; <venvpython> -B -m unittest discover -s tests -p 'test_pembelian_dokumen*.py' -q`.
- Prototipe SQL final yang dipasang di clone hash `47f5df5cb364bf487b0960d81e25dad71453cb1ac233dea717424c16ed487781`. Install PASS pada PostgreSQL18.7 networknone milikroot.
- 13cek publicRPC TLS +3cek balapan/aksesprivat PASS. Duaunit model sama, Penawaran→Setujui→Pesanan exactsnapshot, penolakan tanggal di luar sumber, dua pembelian model sama, Tolak/Batal, requestberbeda ditolak, lintastenan, pembulatan0,5sen, concurrentidenticalrequest1versi dan duaPesanan1winner. Hash10tabel register/keuangan/penyusutan dan jumlah tetap, bukan sekadar hitungjurnal.
- `compile-proto-result.json` adalah kompilasi v2 sebelum constrainttrigger; bukan finalinstall proof. `install-proto-result.json`/public/races merujuk sourcefinal47f5. Gagalcompile awal (CASE) sudahrollback; clone yang sama dipakai, tidak seed ulang.
- Review backend/accounting/UX independen baca-saja: earlyFKregister dan invoiceunik satuaset terbukti; guardtanggal/pemasok sumber, receiptOID dan FKversisumber telah ditutup pada draft sebelum runtime. Review terakhir tambahan UI belum dilakukan.

Fixture tersimpan, jangan reset atau ulang transaksi:
container `044a6f4635712734eb8b71d1b921886450883a59c63e724f325d7382e72c28e4` owned/PG18.7/networknone, DB `lajur_dokumen65_proto_v1` OID42536, source `lajur_aset64_p2_after_v2` OID42519 tetap. `/tmp/qa-dokumen65/{public-proto-result,races-proto-result}.json` menyimpan request/event/dokumen yang sudahcommit. Sourcefixture64 dan Beta tidak diubah. Tidak ada runnerfixture tertinggal pada akhir proses yang terkonfirmasi.

## Berikutnya, gerbang nyata

1. Review/selesaikan editor, serverfallbacktotal dan errorfield/fokus; wiring rute daftar/detail/form/status/Ubah/Hapus/Duplikat dengan legacy tetap terbaca. Uji lewat pintu aplikasi, CSRF/role/perusahaan, HP390/desktop1366 dan respons tidak pasti. Jangan klaim renderunit atau publicRPC sebagai browserQA.
2. Penanda registry/startup65 dan successor selector/worker/adaptor harus lengkap danfailclosed. SourceQA saat ini sengaja registry64untukprototipe, BUKAN proofreadiness65. Jangan melonggarkan pin atau menambah marker65 langsung.
3. Pencatatan unit harus satu identitas perunit, replay/konkurensi tepatsekali, sambungan sumber dan atribut/serial/lokasi. Duaunit dan pembelian kedua harus dibuktikan. Mode/akun yang belum ditentukan tidak boleh ditebak atau memaksa asetdiPenawaran. Belum diimplementasikan.
4. Jalur finansial multiunit memerlukan satu faktur pemasok/utang/DP plus alokasi basis unit; legacy perolehan unik peraset/invoice tidak dapat dipanggil perunit memakai invoice rekaan atau menyalin kas/DP. Belum ada adaptor; jangan tampilkan aksi keuangan seolah tersedia dan jangan klaim alur end-to-end selesai.
5. QAexact/migrasi/rollback/pemulihan, targetedCIselector, push dan satu rolloutBeta resmi hanya setelah irisan yang dimaksud lengkap. Tidak fullCI tanpa perintah. Tidak mutasi transaksi nyata/Kledo/Flow/NPz3, layananbaru atau perubahanhak Beta.

## Delta berikutnya — batas sebagian, 8Des2026

Arahan tambahan hanya regresi, bukan perluasan scope:5ditawarkan→3dipesan→1diterima. SisaPenawaran2 dan sisaPesanan2 terpisah. FAQresmi dibaca dan dirujuk KONTRAK.md.

- Implementasi tetap hanya konversi penuh; tidak membangkitkan patch691e259.
- Celah yang diperbaiki: Pesanan bersumber sebelumnya dapat diedit turun sehingga sumber penuh terlihat sudahdipesan. Writer sekarang menahan perubahan kumpulanID/jumlah/satuan sumber; pemasok tetapterikat, harga/atributsah tetapberjejak. Parameteritem untuk meminta konversisebagian ditolak jelas, bukan diabaikan menjadi seluruhjumlah.
- Editor menyatakan batas; render dan editbaris wajib menerima recordserver terkini, sehingga jumlah/satuanreadonly serta tambah/hapusbarisnonaktif tetap setelahparse/error/retry. Penanda client tidakdipercaya. Belum ada wiringrute; controller nantinya wajib memuatulangrecord dalamprincipal yangsah dan memasukkannya ke keduaentrypoint. DBguard tetap berlaku walauUIbypass.
-18unit PASS (15existing+3regresibatasUI/pemulihan). Delta6cekpublicTLS PASS pada clone42536 yangsama; bukan mengulangtransaksilama. SourceSQL baruSHA256 `f74d49c82af5470897bec75d46b0a9baf3cae5ea590499ec691b5a36e0d8b765`. Hanya fungsiwriterprototipe diganti setelahprosrcoldexactcocok; OID/owner/ACLtetap.
- Tambahanpembacaan171tabelprior+4sequenceraw PASS terhadapsource42519;5tabeldokumenbaru danreceiptrequestexisting adalah perubahan yang disengaja. Stock jugaidentik.
- `partial-bound-result.json` menyimpanrequestyangsudahcommit. Jangan ulangSave/Setujui/konversifull/retryharness. Alurpartial5→3→1diberistatusBELUMDIDUKUNG, bukanPASSend-to-end; penerimaan1tidakdijalankan.
- Tidak ada CI,push,deploy,migrasi65,Beta/Kledowrite. Hotfix#73tetapaktif. Sisa gerbang fase baru tidakberubah dari daftar diatas.

Review independen backend untukdelta SQL menyatakan tidak ada bypass kuantitas/satuan/baris; satuP2 hilangnya lockUIsetelahparse ditutup denganargumenrecordserver wajib dan2regresibaru. Rute/browser/readiness65 tetapbelumteruji. Tidak ada pekerjaan uji berat atau proseswrite yang masihberjalan pada hasil terakhir.
