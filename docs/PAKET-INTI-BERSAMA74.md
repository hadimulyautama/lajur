# Satu paket berikut: pembayaran, retur, PPN/DP

Keputusan langsung pengguna10Desember2026: tiga agenda setelah fondasi92 harus dikerjakan dan diuji sebagai SATU paket rilis, bukan promosi parsial. CI penuh hanya atas perintah eksplisit. Root satu pemilik implementasi/schema/rilis; reviewer independen tidak deploy. Kode lama/peta Kledo/hasil audit dipakai ulang; tidak memetakan ulang seluruh produk.

Fondasi92 masih dalam rollout saat keputusan dicatat: web calon28b1ab6, Railwayc6c469d2, patch5a9c92fa sudah committed. Jangan mengulang staging/apply/deploy. Tutup verifikasi fondasi dahulu. Kandidat74 ab5daae tetap lokal, belum SQL74/push/deploy. Rebase/integrasikan hanya setelah baseline92 benar-benar terverifikasi, tanpa menimpa sumber pengguna. Fitur DirectInvoice dalam kandidat masih DTO/kontrak, bukan retur siap pakai.

## Urutan internal, satu gerbang promosi

1. Pembayaran bersama: gunakan writer27 yang sudah menyatukan barang/aset. Ekstrak algoritme request/replay yang nyata dari Biaya16, Jasa19/20 dan Penjualan49; pertahankan sumber/anggaran per item, arah kas dan lockplan. Bayar langsung Biaya09 tetap atomik satu Simpan, bukan dua posting/klik. DP/alokasi/refund, pembayaran gabungan dan koreksi73 tetap memakai fakta/writer kanonis, tanpa menyalin histori.
2. Retur bersama: gunakan fondasi return69/50 dan cost29/lot72/jurnal37. Lengkapi sumber pembelian langsung, pengiriman belum ditagih serta aset melalui adaptor yang benar; sumber receipt/invoice dan pembalik salah catat tidak disamarkan. Bedakan kredit pemasok/pelanggan dari refund kas. Tipe/master/nonposting, rework/manufaktur dan transfer bukan otomatis retur dagang.
3. PPN/DP: satukan kontrak snapshot/komponen serta normalisasi consumer yang benar-benar ekuivalen; tutup gap alur dengan review akuntansi/pajak. Tidak mengubah angka sumber lama atau menghitung PPN kedua saat pembayaran/refund. Pembulatan biaya stok, unit aset dan histori69 berbeda, tidak dipaksa memakai satu allocator salah. Dokumen fiskal eksternal dinyatakan, bukan dianggap integrasi Coretax.

Tidak ada satu dari tiga bagian dipromosikan sebelum matriks cakupan dan pengaman paket final lulus. Batas status yang belum aman harus terbaca di UI serta matriks; tidak boleh menyebut seluruh PPN/DP atau retur selesai dari kelulusan satu adaptor.

## Kontrak request pembayaran yang telah direview

Helper replay privat tertutup dapat membaca enam bentuk fakta asal: expense_pay, expense_reverse, purchase_payment, service_receive, service_correct, sales_receive. Input expected dibentuk server dari konteks/argumen bertipe, tidak JSON klien langsung. Tidak ada nama fungsi/tabel bebas, GRANT helper baru, SET ROLE pengguna bisnis, tabel pembayaran ketiga, atau pemindahan histori. VOLATILE diperlukan untuk snapshot baru setelah lock.

Tuple: Biaya bayar[jenis,doc,item,actor,payload]→jurnal; Biaya pembalik[jenis,doc,payment,actor,payload]→jurnal; Pembelian[actor,payload]→payment; Jasa[faktur,actor,aksi,payload]→hasil; koreksiJasa[actor,payload]→pengganti; Penjualan[root,jenis,payload,actor,session_user,OID]→event. Guard cek_konteks_bayar_biaya tetap sebelum RETURN replay. PayloadJasa20 tetap ARRAY[tanggal,kas,amount]. Metadata historis tanpa OID tidak dipalsukan.

Nonce dan source locks tetap pada posisi asli: Biaya replay→nonce→reread→collision→akar; Pembelian replay→nonce→reread→collision→invoice; Jasa20 nonce→akar→guard→replay; koreksiJasa19 replay→ketiga nonce mentah→reread→reservasi/collision→dokumen; Penjualan replay→mutexPesanan→nonce→reread→collision→akar/periode/rekening. Jangan menulis claim request atau mengambil global exclusive lock sebelum writer yang memerlukan transaksi fresh. Koreksi73 mempunyai status cancel/revision sendiri, tidak dipaksa menjadi UUIDreplay ini. Teks/SQLSTATE lama dijaga per adaptor atau perubahan kontrak dinyatakan/dites.

## Gerbang paket final

- Satu sumber kebenaran jurnal; saldo AP/AR/DP/kredit/stok/register direkonsiliasi sampai tanggal dan per tenant.
- BiayaA111.000/B111.000, bayar30.000 padaA: koreksiA20.000 ditolak tanpa pindah alokasi keB. Mixed recipient/rekening/pajak tetap per item; bayar langsung tidak menjadi dokumen setengah jadi.
- Replay request sama konkuren tepat sekali; payload/actor/tenant lain ditolak; collision lintas modul; anak koreksi seluruhnya terkunci sebelum dokumen; gagal pengganti rollback pembalik+semua fakta; bankmatch/cutoff tidak dilemahkan.
- Retur partial/full, sebelum/sesudah bayar/DP, sumber shipping vsinvoice, tidak ada stok/HPP ganda; kredit dan refund nyata terpisah; nilai asal/unit serta sourceversion beku. Aset dua unit sama-model tetap dua identitas. Akumulasi susut/jurnal lama tidak dihapus; race worker memakai acquisition lock sama. Selisih nilai buku/kredit dan dokumen pajak tidak ditebak.
- Snapshot tarif/perlakuan efektif sumber, pembulatan terakhir tuntas, rebate/PPNDP/refund tak dihitung dua kali; batas eksternal jelas dan transaksi tidak dipaksakan ketika data sumber belum cukup.
- React/TypeScript mandiri, OpenAPI3.1, LaravelRust3lapis, satu writer; form/dampak satu Simpan, detail/Ubah/Hapus/Duplikat sesuai status, HP/desktop, error/input/recovery serta hak/currentcompany.
- Successor metadata/registry sync/async/health/System exact, migrasi+rollback kompatibel serta backup/restore pada fixture sintetis, kode rollbackminimum jelas. Semua bagian diuji bersama pada exact final sebelum push/promosi Beta yang sama melalui gerbang resmi.

Bukti100/44 fondasi digunakan hanya untuk bagian/config yang masih exact. Source fungsi73 dan atribut sudah dicapture sebelum fixtureaudit ditutup; referensi hash ada pada receipt audit/cleanup. Fixture selesai dihapus setelah bukti disimpan, tidak menghapus Beta, sourcefixture repo, bukti unik atau backup rilis. Tidak ada fullCI, transaksi nyata, integrasi PadiFlow, infrastruktur baru atau workflow lain yang disentuh dari paket ini.

Prasyarat terpisah: satu invoice campuran stok+aset memerlukan kontrak header dan pengakuan per baris; XOR65 belum mendukungnya. Jangan membuatnya diam-diam dari kata polymorphism. Pembayaran pelanggan/jasa dan saldo sumber tetap adaptor, bukan pemasok palsu. Keputusan domain yang belum terjawab dicatat spesifik dan review internal diteruskan, bukan mengarang default.


## Checkpoint implementasi setelah fondasi92 aktif

Fondasi92 terverifikasi live exact28b1ab6/Railwayc6c469d2/schema0073; dokumentasi final999d025 ada di cabang privat docs/rilis-fondasi-recovery92-des10. Kandidat ini sudah direbase lokal ke28b1ab6, tanpa push paket gabungan. Konflik hanya dua namespaceignore bukti, keduanya dipertahankan. Checkpoint sebelumrebase bf0d741 tetap lokal.

Inti replay privat74 dan bridge tersegel kini mengganti11blok pada6fungsi Biaya/Pembelian/Jasa/Penjualan. Tidak memindahkan lockplan, sumber saldo atau fakta uang. HelperUUID ini merupakan irisan legacy, BELUM cukup untuk klaim seluruh pembayaran/DP/cancellation modern menjadi satu engine; status koreksi73/tombstone tidak dipaksa menjadiUUID. Tahap integrasi harus mempertahankan hasil bertipe.

Rehearsal skema18.7 diset500MB/0,5CPU:12missing-source/phase,4replayPembelian,4collisionpayload,4scopecompany dan4shape-negative lulus; helper VOLATILE/private dan konfigurasiJasa20utuh. Ini uji skema dengan hakinstaller fixture, bukan QA role/aplikasi/financialposting/concurrency. SeluruhDDLrollback;6bodywriter,78jurnal danhashpembayaran identik. Uji tambahan COSTdrift ditolak sebelumpatchdanatributrollbacksama. Kegagalan awal GUCJasa20dipertahankan;perbaikan hanya jalurinstallerpostgresliteral yang sudah dipakai0020, tanpaGrantSET atau menghapusGUC.

Fixture998b82a2284e47a7983e8df294d49545 selesai sudahdihapussetelahsesion0/prepared0/helperrolledback danarsipprivateverified. SHAarsip055302449c537b01bff1e71d9e8a900ba22b4d2a4d4567fa25a61c9fa45b4290. Tidak adaSQL74diBeta atau kode paketini dipush. Metadata/readiness/migrasi formal dan QA posting masihpending.
