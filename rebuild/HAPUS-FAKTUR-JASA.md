# Hapus Faktur Jasa — kontrak irisan pertama

Live PR24/aplikasi6acb4ab, deploymentee3e95ac SUCCESS, schema0021. Baseline sebelumnya PR23/aplikasi7639d73/schema0020. Peta fungsi kanonis tetap REGISTRI-FITUR.md. Hapus hanya untuk faktur terbit leaf yang sama sekali tidak memiliki raw penerimaan sepanjang root/rantai, dalam periode asal terbuka. Draf, sebagian/lunas/pernah menerima dan perubahan tanggal bukan cakupan ini. Saldo penerimaan efektif nol tidak cukup.

Detail → kelompok Aksi faktur → Hapus → satu konfirmasi berdampak inline → Hapus. Nomor logis/versi/pelanggan/tanggal DD-MM-YYYY dan piutang/pendapatan/PPN sebelum→0 terlihat sebelum tombol. Catatan opsional. Batal/navigasi/GET tidak menyimpan. Kas/bank tidak berubah. Setelah berhasil, hilang dari daftar Penjualan, posisi dan umur piutang; riwayat penghapusan dapat dibuka dari daftar serta URL versi lama. Seluruh versi menunjukkan Dihapus dan menutup aksi operasional. Tidak menghapus faktur/jurnal fisik atau fakta historis.

## Inti bersama dan aturan modul

Inti `posting_draf` existing tetap mengendalikan debit/kredit seimbang, periode, key posting dan audit. Helper private INVOKER `balik_jurnal_berjejak` membuat draf pembalik eksak dari baris jurnal snapshot dan memanggil inti tersebut. Hapus Faktur serta Hapus Biaya memanggil helper sama; adapter Biaya hanya mengganti satu blok mekanik dari fungsi0018 yang bodyMD5-nya dibekukan. Owner/ACL/config dan seluruh aturan/replay/loop pembayaran Biaya dipertahankan. Migrasi0018/0020 historis tidak diedit.

Writer modul menentukan status, sumber leaf, kelayakan rawreceipt/periode/akun, kumpulan key sesuai kontrak modul, lock, tombstone dan efek pembaca. Hapus Faktur menyimpan satu mirror leaf, bukti audit immutable dan dua reservasi key secara atomik. ROOT/DOC serta fingerprint diperiksa setelah REQUEST; replay aktor/perusahaan/payload sama diperiksa sebelum dan sesudah REQUEST wait, sebelum guard tombstone. Penerimaan atau koreksi dari tab lama tidak dapat membangkitkan dokumen. Completed replay transaksi lama boleh mengembalikan bukti lama tanpa tulis.

Oracle neto1juta/PPN110rb: mirror DRpendapatan1juta+DRPPN110rb/CRpiutang1,11juta. Rantai bruto1,11juta→1,332juta→777rb hanya membalik leaf777rb (neto700rb/PPN77rb). Kas tetap, seluruh rantai netnol. Mirror tetap memakai snapshot saat PPN dijeda; tidak menghitung tarif master lagi. Sourceaccount yang tak dapat diposting menolak atomik.

## Reader dan rilis

Schema0021 menambah dua tabel FORCE RLS append-only; activeview membuang seluruh root terhapus dan eventview menambah mirror negatif pada akun piutang/tanggal leaf. Pembaca tidak bergantung flag tulis. Gate21 memeriksa owner/ACL/column ACL, tepat dua policytenant, privatehelper dan marker reader; gate20 baru meneruskan installed21→ready21 tanpa siklus. Reader20 lama harus gagal setelah marker21.

Rilis wajib reader21/flag `LAJUR_HAPUS_FAKTUR_ENABLED=0` → drain reader≤20 → backup internal schema20 dan restore terisolasi → migrasi21 exact → bukti sumber/laporan/ACL tetap → pulihkan penulisan → aktivasi1. Recovery setelah COMMIT21 hanya reader21/flag0 atau fix-forward, jangan kembali ke7639/reader≤20. Tidak menimpa aktivitas baru dengan backup lama tanpa rekonsiliasi. CI penuh hanya atas perintah eksplisit per run; hasil targeted/fixture bukan fullCI atau transaksi hosted.

Prinsip review fitur berikut: gunakan inti posting/pembalik bersama ketika kontraknya cocok, module hanya menambah pemicu/pemetaan/efek (misalnya piutang atau stok). Master/draf/pesanan tanpa peristiwa akuntansi tidak posting. Ekstraksi kecil dilakukan saat menyentuh duplikasi nyata, disertai regresi modul terdampak; bukan proyek refaktor besar.

## Bukti rilis

55unit lokal, targeted45784321095 exact6ac, QA independen390/1366 (duaHapus/Batal/replay/PPNpaused), guard/error403, fresh/restore54tabel3seq dan source/ledger oracle/race serta regresihelperBiaya PASS. Beta reader21flag0, drain, backup20+restoreinternal, migrasi21 dan aktivasi1/runtime55hash/HTTPS diverifikasi. Tidak ada businessPOSThosted: Savecontoh ditolak automaticreview sebelumeksekusi; tabbrowser setelahdeploy taktersambung. FullCI NOTRUN. Rincian bukti/batas dan roster aktual di CI-TERTUNDA.md; bukan klaim parity semua status.
