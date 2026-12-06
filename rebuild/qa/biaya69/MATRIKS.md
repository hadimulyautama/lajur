# Matriks Biaya69 — checkpoint kandidat

Baseline kanonis tetap `rebuild/REGISTRI-FITUR.md`, `BIAYA-MULTIBARIS.md`, dan `KOREKSI-BIAYA-DESAIN.md`. Tabel ini mencatat bukti implementasi; tidak membuat peta Kledo kedua. Beta masih #68/schema0056 sampai receipt promosi menyatakan lain.

| Alur/kontrol | Implementasi kandidat | Bukti saat checkpoint | Lingkungan/batas |
|---|---|---|---|
| Satu daftar seluruh transaksi | Sekali/Berulang dari relasi asal, filter server sebelum LIMIT; tanggal, penerima, status, jumlah/dibayar/sisa | Unit reader17 PASS; runtime daftar/filter Biaya57 PASS | Fixture, bukan Beta69 |
| Tambah Biaya sekali | Satu Simpan, Bayar Nanti, opsi per item dan ringkasan inline | Biaya57 dua item111.000 tersimpan303 tepat sekali | Fixture desktop1366; regresi campuran/PPN/HP masih perlu |
| Detail dan Ubah utang yang sudah lunas | Aksi dikelompokkan, koreksi pembalik/pengganti; pembayaran/anchor tetap | QA `resume-create-r2-a1366-65dcfba8a992` PASS; akuntansi independen cocokkan raw snapshot | Dua bank, reclass akun dan A111.000→121.000; B tetap lunas, sisa10.000 hanya A |
| Duplikat/Batal | Form baru, tanpa identitas/jurnal/pembayaran/asal jadwal; Batal tidak menulis | Biaya57 BatalUbah dan Duplikat tanpa Save PASS | Membukukan hasil duplikat58 menjadi Sekali masih gerbang |
| Hapus dan pembatalan pembayaran | Konfirmasi dampak, periode sah, pembalik berjejak; pembatalan catatan bukan transfer/refund bank | Source/presentation; uji aktual delta69 belum selesai | Tidak mengubah transaksi Beta |
| Tab Biaya Berulang | Hanya daftar jadwal dan pengawasan; transaksi hasil tetap pada daftar Biaya | Source, reader13, tampilan17, form20, kalender/proyeksi7 PASS | Bayar Nanti tanpa PPN, interval bulan; bukan klaim seluruh opsi Kledo |
| Buat/Ubah/Jeda/Lanjut jadwal | NomorBB otomatis, versi, tanggal berikut, penerima/akun dan dampak | QA58C human phase303 PASS; visual empatPNG desktop terang PASS independen | Tidak mengulang Save yang sudah committed |
| Pembentukan otomatis Sistem | Satu kejadian menghasilkan Biaya dan jurnal melalui mesin kanonis | Satu controlled tick sudah committed; actor/principal/OID asli cocok binding Sistem setelah normalisasi tipe OID JSON | Receipt final replay/Hapus/rekonsiliasi masih berjalan; belum GO runtime58 |
| Tampilan HP/gelap/keyboard/pagination | SatuDOM, checkbox20px, label44px, kontrol dan riwayat berdekatan | Source/unit; computed browser final masih perlu | Tidak menyamakan desktop terang dengan HP/gelap |
| Migrasi dan pemulihan | 0057/0058;137→142 tabel, empat sequence tetap | Raw migrasi58 native compile+rollback+commit PASS; metadata diterima reviewer independen | Operator backup/restore dan golden source56/57 masih gerbang |
| Rilis | Flag baru mati secara default, reader58 kompatibel sebelum migrasi | Belum push/deploy69; Railway accounting masih #68, staging kosong pada readback | Full CI tidak diperintahkan/tidak dijalankan |

Rujukan resmi terarah (dokumen, bukan inspeksi akun): [Tambah Biaya](https://kledo.com/detail-faq/cara-menginput-biaya-operasional/), [Ubah Biaya](https://kledo.com/cara-mengubah-biaya-expense/), [FAQ Biaya/berulang](https://kledo.com/faq/kategori/biaya/). Sesi Kledo terdeteksi tetapi debugger browser resmi belum dapat terhubung saat percobaan; tidak memakai otomasi lain pada akun atau menjalankan aksi mutatif.

Belum didukung pada jadwal awal: bayar langsung otomatis, PPN per kejadian, interval selain bulan, lampiran/impor. Perbedaan sengaja sesuai keputusan pengguna: transaksi tetap satu daftar dengan penanda, sedangkan jadwal diawasi pada tab tersendiri. Hasil verifikasi akhir dan batas hosted harus diperbarui setelah QA/promosi; baris kandidat di atas bukan status tayang.
