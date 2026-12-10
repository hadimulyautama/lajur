# Lot72 temporal / periode — plan only, tidak dijalankan

Seal 9980befa641a64e4e363319aee1c2eb94e39c92af87dad8fb739ab5dcf69f741, default fixture lajur_lot72_3a1cf21d19ea145f, genuine lajur_pilot_a. Receipt preflight READ ONLY: LOT72-TEMPORAL-PERIOD-PREFLIGHT-READONLY.json. Tidak ada browser, preview atau apply baru pada tahap ini. Root memegang slot berikut untuk browser.

## Entry point dan batas yang terbukti

`lajur.periode_jurnal_manual35(date)` adalah pembaca publik boolean. Tanggal 1 Jan, 30 Nov, 1/10/31 Des 2026 terbuka; 1 Jan 2027 false. False bisa berarti tidak ada periode, bukan bukti periode benar-benar ditutup. GenuineA tidak memiliki SELECT periode. Katalog hanya menunjukkan dua fungsi publik bernama periode/tutup yang executable: periode_jurnal_manual35 dan periode_dokumen_biaya_terbuka; keduanya pembaca. Tidak ditemukan public writer penutupan. Karena itu skenario CLOSED yang sesungguhnya BLOCKED oleh prasyarat fixture existing closed yang diketahui sah; jangan SET ROLE, GRANT, private helper, atau UPDATE periode walaupun akhirnya rollback.

## Kasus negatif yang dapat disiapkan

1. Konversi tanggal WIB besok dengan sumber fixture yang valid, `pratinjau_konversi_lot72` harus menolak 22023 'Tanggal konversi tidak boleh melewati hari ini di WIB'. Tidak digeser otomatis.
2. Sumber lot dari pembelian 10 Des dipilih untuk konversi 9 Des, snapshot rasio/qty sama. Preview harus menolak tanggal/saldo sebelum lot lahir; jangan menyebutnya tes CLOSED. Basis per-pair memblokir aktivitas stok yang lebih baru dengan P0003.
3. Jika root menyediakan existing CLOSED date via data fixture sah, gunakan tanggal tersebut di preview dan bounded apply untuk membuktikan penolakan periode pada writer kanonis. Jika hanya tanggal di luar cakupan, label OUTSIDE_PERIOD, bukan CLOSED.
4. Perubahan periode antara preview dan apply memerlukan public close writer yang belum tersedia. Tandai BELUM DIUJI; tidak membangun writer baru untuk QA.

Semua financial-call negatif nanti disimpan intent dahulu, genuineA, BEGIN + SAVEPOINT + satu public preview/apply per kasus + ROLLBACK selalu. Penolakan/SQLSTATE dicatat; jika ACK tidak diharapkan, immediate constraints kemudian rollback tetap, tidak COMMIT. Read-only facts/digest sebelum/sesudah harus identik, request status absent, child connection closed, timeout statement5s/lock4s. Tidak jalankan bersamaan dengan lifecycle browser atau writer root. Tidak retry hasil tak pasti. Script eksekusi belum dibuat atau dijalankan.

## Empat cleanup inverse yang telah lulus

Resume receipt membuktikan empat cleanup public33/72 COMMIT, proof trigger aktif, saldo/GL/journal78 kembali baseline. Kode static mirror menginisialisasi newlots=[] dan cabang inverse hanya menyalin baris berlawanan; CTE created_lots dengan [] tetap harus memasukkan allocation rows lewat aggregate count(*). Namun `new_lots` lokal tidak disimpan sebagai field publik; public detail/history tidak mengekspos event/lot-origin. ACL READ ONLY metadata membuktikan genuineA tidak dapat SELECT peristiwa_lot72 maupun lot_fisik72. Tidak ada percobaan membaca privat.

Jadi empat inverse `created_lots=0` adalah BUKTI STATIS + cleanup/constraint runtime PASS, belum readback exact. Root dapat memeriksa read-only dengan operator yang sudah sah: temukan empat correction IDs dari cleanup receipt, join peristiwa_lot72 event_kanonis ke correction ID, assert jenis inverse dan hitung lot_fisik72.sumber_event=event.id nol; cocokkan baris inverse sebagai negasi asal. Ini bukan izin membuka ACL atau memanggil helper privat. Tidak perlu transaksi baru untuk bukti ini.
