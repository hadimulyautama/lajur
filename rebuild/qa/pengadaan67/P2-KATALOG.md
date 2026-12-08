# Koreksi akses Pembelian dan katalog tanpa JavaScript

Baseline live aplikasi `7d2c13ae1e09cbfd6f3f84eabe26904c16d74450` (#82), reader DB `4958dee6455e4f2522af66f4b030243b316d344b`, schema0067. Kode aplikasi diuji pada `4f6627096942fc0bee5afb3971059d7b0e74b004`, manifest275 `0a9eefa6e728884ba246cdff929880d178a3d097689e2e2a5abbd0dc16f81a61`. Head promosi boleh merupakan child dokumentasi dengan manifest aplikasi identik; SHA/PR/run/deployment aktual dicatat pada receipt promosi.

## Perubahan

- Review PR80 `discussion_r4841592132`: saat fitur aset mati tetapi persediaan/produk aktif, `/pembelian` memakai guard sesi Tagihan yang sudah ada dan mengarah ke `/pembelian/tagihan`. Tidak membuka form/POST komersial yang dinonaktifkan atau memperluas hak.
- Review PR80 `discussion_r4841592152`: Cari, sebelumnya dan berikutnya mempunyai fallback POST **baca-saja** tanpa JavaScript. Metadata query/halaman terpisah dari payload kanonis. Satu halaman tetap20 hasil; pilihan tersimpan di luar jendela menjadi ekstra, tanpa menghilangkan hasil20/40.
- Enter tanpa JavaScript adalah Cari, bukan Simpan. Cari melewati validasi HTML bisnis agar tanggal/nilai yang belum lengkap tidak menghalangi pencarian; Simpan eksplisit tetap memvalidasi melalui writer yang sama.
- Input, nonce dan event tetap. Kegagalan baca katalog menawarkan Cari ulang, bukan pesan Simpan belum pasti. Tanggal pajak tidak diganti ke tanggal hari ini bila input tanggal salah.
- Render editor POST memakai konteks GET yang diketahui server; Cari berulang tidak membuat tombol Kembali menuju UUID detail yang belum tersimpan. Penjaga Simpan, konteks filter dengan JavaScript dan Batal ke tab asal tetap berlaku.

## Bukti sintetis

108 tes `test_pengadaan67*.py` serta20 tes header terarah lulus. Selektor CI memasukkan test_pengadaan67_p2.py; tidak ada perubahan workflow atau jalur CI penuh.

QA independen menambah master fixture baru melalui4 API publik dengan role A/B asli dan TLS:126 commit teramati,0 hasil tak pasti. Semua26 keluarga dokumen/finansial dan semua master lama identik sesudah seed. Tidak ada penulisan ke Beta.

Alur HTTP aplikasi sebenarnya: Cari/Gunakan pemasok41, produk41 dan pajak41; sebelum Simpan26 fingerprint A/B dan receipt0 tetap. Satu Penawaran baru tersimpan303 dengan receipt1:50kg, netRp20.000, estimasi PPN sintetis Rp2.400, totalRp22.400. Metadata lookup tidak masuk snapshot. DetailA200/B404;21 keluarga finansial tetap identik dan tenantB seluruh26 tetap. Tarif12% hanya fixture, bukan keputusan pajak usaha. Receipt lokal `p2/http-4f66270/report.json`, SHA256 `d37bac618592e7767a5275439f118d5e8f3deed508afe07970bcb8b59c1255ef`.

Chromium1366/390: enam fase JS, tanpaJS dan fitur aset mati lulus, strict transport/semua koneksi tertutup/snapshot sebelum–sesudah identik. Tiga katalog41 diuji20→20→1, pilihan ekstra, input tetap, Enter native, Batal, HeaderBack dari edit dan filter dengan JS. Satu fase awal berhenti sebelum POST komersial karena bug oracle boolean HTML open; receipt lama tetap STOP dan tidak diubah menjadi PASS. Oracle diperbaiki, bukan pengaman aplikasi. Delta Enter JS390 lulus: tepat satu GET katalog, nol POST Cari/Simpan, snapshot identik dan strict transport13/13. Tujuh fase ditutup; enam fase utama31/31 per NoJS,37/37 perJS dan12/12 per flagoff. Bukti gabungan lokal `p2/QA-FINAL.json`.

## Rilis, rollback dan batas

Belum push/deploy pada saat catatan dibekukan; promosi tetap menunggu targeted exact dan gerbang resmi. Tidak ada perubahan SQL, writer DB, migrasi, flag, resource atau saldo. Reuse bukti pemulihan schema0067 yang sudah lulus, tidak memigrasikan/memulihkan ulang. Rollback hanya sumber web ke7d2c13a; DB tetap minimum reader67, bukan downgrade66.

Full CI **NOT RUN**, menunggu perintah eksplisit. Workflow lama428957709 tetap disabled_manually; workflow suite penuh hanya workflow_dispatch. Tidak ada bypass required checks.

Batas: fixture bukan Beta. Belum hosted POST, Safari/WebKit, HP fisik atau benchmark skala representatif. TanpaJavaScript, Batal tetap ke tab tepat dan HeaderBack mempunyai GET aman; pemulihan filter/posisi melalui sessionStorage memerlukan JavaScript. Tidak mengklaim semua alur tanpaJS sama dengan JS.

Dampak Website ID/EN: patch internal autentikasi/presentasi Pembelian, tanpa perubahan API publik, konten atau klaim Website; tidak mengubah/deploy aplikasi lain. Fase lama diselesaikan tanpa retrofit arsitektur. Agenda baru Penerimaan dari Pemesanan harus mengikuti standar HMU baru sejak desain dan tetap memakai satu penulis stok/jurnal yang sah.

Remote targeted run48087950354 pada2158ca2 menemukan fixture test_pembelian_web.Scaffold yang belum menyatakan fitur aset aktif tetapi meminta seluruh tab tampil. Fixture diperjelas dengan dua flag aktif; seluruh assertion kerangka sebelum query tetap utuh. Kode aplikasi/manifest tidak berubah, bukti flag0 aktual tetap lulus; run merah tidak dinyatakan lulus dan targeted exact head baru tetap wajib.
