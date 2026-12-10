# Koreksi pembayaran tunggal — aktif pada rilis #90

Baseline Beta #88: aplikasi `865d386943936c1f9f9f509e7e0f8defe6579076`, skema0072, deployment `956da479-8d90-4c41-976f-cd317079f6f1`. Satu pemilik implementasi/rilis root; cabang terisolasi `fitur/koreksi-pembayaran-tunggal-des10`, dibuat dari `d39fc67a621236e966b2bf487da8e95dc0f28626`. Tidak mengulang rilis #88.

## Cakupan dan mesin bersama

Riwayat pembayaran Tagihan Pembelian barang langsung, penerimaan69, dan aset65 memakai receipt27 yang asli. Ubah nominal/rekening/referensi, lihat dampak inline, satu Simpan. Pemasok, tagihan/versi dan tanggal asal tetap. Child pembayaran gabungan71 hanya dapat diubah melalui parent71. Tidak memperluas stok, PPN, DP/refund, invoice, penyusutan, Pengaturan atau integrasi.

Gunakan kembali editor React, pilihan kas, dampak, exact recovery dan empat façade supplier-money71 melalui Rust tiga lapis/OpenAPI3.1. `single_payment` adalah jenis eksplisit, bukan batch palsu. Audit73 mengikat root, leaf, pembalik/pengganti, actor/principal, alasan, revisi dan request. Kedua leg memanggil core27/mesin jurnal yang sama dalam satu transaksi. Jurnal/fakta asal tidak diubah.

Komposisi naif Hapus27 kemudian Bayar27 ditolak guard request/lock dan tidak cukup untuk proof snapshot deferred. Adaptor73 memakai kemampuan current transaction yang sempit, argumen leg exact, serta proof pembalik yang mengecualikan hanya pengganti pada koreksi sama. Pembaca saldo normal tetap memakai seluruh fakta kanonis. Jalur Hapus legacy tidak dapat melewati kepemilikan73. Posting key hanya berlaku untuk update, bukan delete. Idempotensi terikat actor dan payload, bukan GUC klien.

Koreksi dan pencocokan bank memakai mutex rekening yang sama; tindakan yang selesai dahulu membuat tindakan stale ditolak. Akun kas asal, utang asal dan kas pengganti memakai validasi core27 yang sama. Periode asal harus terbuka; tanggal tidak digeser. Hanya leaf aktif dapat diubah/dihapus, histori tetap tertaut dan bernomor BPB.

## Oracle dan bukti yang tersedia

Oracle independen: tagihan Rp1.000.000, DP teralokasi Rp200.000, A Rp300.000 dari X, B Rp100.000 dari Y menyisakan Rp400.000. A menjadi Rp250.000 dari Z menghasilkan sisa Rp450.000, X +Rp300.000/Z −Rp250.000; B, DP, stok dan pajak tetap. Ubah rekening saja tidak mengubah utang.

Bukti lokal tersimpan pada `docs/qa/payment_correction73/`; raw evidence diarsipkan privat seperti paket71/72. Jangan menjumlahkan run yang tumpang tindih menjadi satu full suite.

- Final sumber73 `b2e300d9ed14e26147b02bff8231fc5073c444a301b02aa7a46699b31c6b04cf`; predecessor exact72/source12. Pin sebelumnya121667e tetap memiliki riwayat dan tidak dianggap final.
- Instalasi/backup/restore v4: 213 tabel,70 marker, sembilan pin stock writer tetap.67 pemeriksaan native per akun A/B dan consumer replay lulus; bukan bukti hosted.
- Dua koreksi/Hapus/replay/nomor jurnal serta larangan jalur legacy lulus. QA independen v2 membuktikan kedua urutan race bank, memakai SQL finansial yang tidak berubah pada delta final.
- QA negatif v3:15 langkah, termasuk tenant lain, tanggal/sumber/versi/pemasok terlarang, nominal berlebih, fingerprint/revisi stale, rollback setelah pasangan jurnal/forced constraints. Delta final hanya menambahkan pemeriksaan rekening asal.
- Final v4: rekening kas/utang asal diarsipkan dan periode tertutup menghasilkan12 penolakan preview/apply konsisten dengan detail/history; tanpa perubahan finansial. Setup rekening melalui façade Ubah Rekening resmi. Percobaan harness owner/table-UPDATE yang ditolak tetap tercatat; tidak memberi GRANT atau SET ROLE kepada pengguna bisnis.
- QA browser independen1366/390: native invoice→Ubah/Batal, koreksi B100000→90000→80000minor, Hapus berjejak, tiga ACK unik tanpa retry. Tambahan5 jurnal seimbang; stok, tenantB dan A tetap; sisa tagihan Rp30.000. Peringatan sertifikat proxy awal tetap dilaporkan.
- Default production-profile Rust build lulus setelah fixture lama selesai dibersihkan, tanpa mengubah Cargo/Dockerfile/profil produksi. Binary SHA `76cd977c60977a91966c281cf63aa03b1c7bf8b69b2267314dfeb10415b3a244`.
- Delta browser binary produksi1366/390: pratinjau SinglePayment benar, Batal tanpa command/write, return query+anchor utuh, nol proxy/page/egress errors. Proxy disposable memakai SPKI ephemeral exact; trust pengguna tidak diubah dan DB tetap verify-full.
- Build frontend dan tes komponen/use-case terarah lulus. Chromium sintetis; tidak mengklaim WebKit/Safari atau hosted setelah login.

## Penutupan gerbang dan batas bukti

1. Rehearsal formal operator LULUS: operation491650ac5912477a8a97ac98edd2413f, sumber212/target213 tabel, empat sequence, internal backup/restore keduanya lulus dan UNFROZEN. Batas500MB/0,5CPU;21,802detik, puncak tersampel409767936byte, memory.events OOM/max0. Bukan PITR atau metrik Railway. Arsip privat memuat dump sumber/target yang hash-nya diverifikasi; fixture telah dihapus.
2. Exact aplikasi7b17705329c9b07f48e9ce42b33daac4699f1bc5 dan readerDBa5d960608c81bf38af64834c4c439be1662240d5: checks48517135155/48517277940 lulus. Patch resmi reader dan aktivasi diterapkan; schema0073/70marker/213tabel serta source/target internal restore lulus. Seluruh fakta lama tetap, audit baru kosong sebelum aktivasi, antrean lama nol. Empat heartbeat Sistem baru/two tenant lulus; pemeriksaan pertama yang terlalu awal tetap disimpan sebagai gagal. Tidak ada posting manual untuk membuktikan heartbeat.
3. Web8a1a0ba4-f33b-48a8-8cee-1625dce58f0f dan DBb914e9de-6bf9-428a-8eb5-9caee6d40f53 SUCCESS.293file Python/14file bundle/flags1 cocok. Health dan login HTTPS200, rute terproteksi401. Timeout probe awal dipertahankan; probe perrute berikutnya lulus, bukan bukti p95. Browser Chrome resmi bisa diakses dan menunjukkan Silakan masuk; smoke setelah login belum diuji, tidak meminta kredensial. WebKit dan CI penuh tetap belum diuji. Lihat RILIS-90.md.

## Pembersihan

Arahan10 Desember: fixture selesai langsung dihapus, termasuk sisa run lama yang terbukti aman. Sampai checkpoint ini11 container selesai dan6 database fase lama telah dihapus, dengan bukti QA unik dipertahankan. `OLD-FIXTURE-CLEANUP-FINAL.json` memuat5 container lama; `COMPLETED-CAPACITY-REMOVED.json` memuat3 lainnya. Dua container build selesai dan runtime web/Rust73 serta database v4 juga dibersihkan setelah proof final; container bersama/source/helper yang belum jelas kepemilikan/dependensinya dilindungi. Resource yang statusnya belum jelas dicatat SKIP, bukan dihapus massal. Standar tetap dicatat di `rebuild/STANDAR-OTOMASI-DAN-AUDIT.md`.
