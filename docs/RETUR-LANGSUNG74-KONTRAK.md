# Retur Tagihan Pembelian langsung — kontrak74, belum tayang

Baseline aktif90: aplikasi7b17705329c9b07f48e9ce42b33daac4699f1bc5, schema0073. Worktree terisolasi fitur/retur-tagihan-langsung-des10 dari docs987e0eb (kode sama7b). Root satu pemilik kode/skema/rilis. Mesin retur/refund69, stok/biaya29, posting37 dan lot72 digunakan kembali; tidak ada PO, penerimaan atau tagihan69 palsu untuk sumber langsung.

## Hasil review independen

Akuntansi(accounting_direct_return74), PostgreSQL(postgres_direct_return74), pajak(tax_direct_return74), UIvisual(ui_direct_return74), UXalur(ux_direct_return74), backend(backend_direct_return74) dan QA(qa_direct_return74) memberi hasil terpisah. Review sumber bukan kelulusan implementasi/browser. QA tidak memegang deploy. UI/UX/backend kembali direview bila kontraknya berubah.

- Tipe sumber DirectInvoice eksplisit. Native26 memakai akar==versi fisik pada v1; hanya pasangan sumber itu boleh sama, identitas command tetap berbeda. Pada versi berikut root/physical berbeda dan semua sumber diverifikasi server. Sourceitem diikat ke versi fisik+urutan, bukan PO fiktif.
- Header69 memakai FK registry65 yang sudah ada, dengan FK transitif nyata ke26 dan XOR dengan FK internal69. Provenance per baris juga mempunyai FK item26. Refund tetap anak retur69. Semua fakta lama/aktor tetap; satu helper header privat boleh diekstraksi dari writer69, tidak menduplikasi writer/jurnal/nomor.
- Stock value item69 tetap biaya persediaan. Kredit pemasok/legtotal boleh berbeda karena PPN Masukan, dan proof total diperluas secara eksplisit. Typed pin purchase/purchase_return/shared lot72 harus dikalibrasi ulang; jangan mewarisi sembilan pin73 tanpa bukti.
- Lock request→mutex invoice native→dokumen stok→dokumen69→master/contact→pasangan stok→rekening/periode; re-read sesudah lock. Jangan memanggil helper native lengkap lalu helper69 lengkap (inversi dengan refund).
- Retur aktif menghalangi Ubah/Hapus sumber direct di writer/proof, termasuk balapan. Retur tidak otomatis mengurangi AP, pembayaran, DP atau kas; refund nyata DrKas/CrKredit, dibatasi kredit retur tersisa. Sumber unpaid/partial/paid tetap dinilai untuk retur terpisah dari guard edit faktur.

## Alokasi nilai yang disepakati

Source26/60 asli menyimpan rasio, jumlah, biaya stok, neto, PPN, bruto, akun serta versi pajak. Tidak menghitung tarif/satuan master baru. Untuk DirectInvoice74 baru, pakai helper29 HALF_UP atas jumlah dan nilai sumber tersisa, sisaakhir dibawa seluruhnya. usedQ/cost/VAT dihitung per perusahaan, jenis sumber, dokumen, versi dan baris dari leaf aktif, exclude dokumen koreksi; bekukan pada event. Retur receipt69 lama tetap memakai algoritme kumulatifnya, tanpa perubahan histori.

- Masukan: alokasi biaya neto dan VAT masing-masing; DrKredit(cost+VAT), CrPersediaan(cost), CrPPNMasukan(VAT).
- Kapitalisasi: alokasi bruto sebagai cost/kredit, tanpa posting VAT terpisah atau memorandum VATretur baru. Pajak asli tampil pada Snapshot Faktur Asal—PPN dikapitalisasi dalam biaya.
- Tidak berpindah FIFO/AVERAGE. Actualcost29 harus cocok sourcecost teralokasi; jika berbeda, tolak tanpa akun variance rekaan atau perubahan saldo.

Oracle final Q3/N101/V11/G112minor: remainingcost34/34/33, VAT4/4/3, kredit38/38/36. Ambil1 lalu sisa2:cost34/67,VAT4/7,kredit38/74. NonrecoverableG112:37/38/37. Oracle kumulatif awal34/33/34 danVAT4/3/4 telah dikoreksi karena bukan perilaku remainingpool29. Jangan memaksa nilai stok agar cocok oracle lama.

Oracle saldo: beli100kg net100.000/VAT11.000/AP111.000, bayar30.000→AP81.000; retur20kg→stock80.000,VAT8.800,kredit22.200, AP81.000/kas−30.000tetap. Refund10.000→kredit12.200/kas−20.000; stok/VAT/APtetap.

## Batas fiskal

Pembukuan internal, bukan penerbitan/pembatalan nota Coretax atau pelaporan SPT. Status kredit_ppn source tidak membuktikan credited/uncredited Coretax; atribut fiskal eksternal belum lengkap. Referensi: https://www.pajak.go.id/id/coretaxpedia/retur-barang dan https://jdih.kemenkeu.go.id/dok/pmk-81-tahun-2024 (reviewpajak; tidak memakai PMK65/2010 yang dicabut sebagai hukum terkini).

## Alur dan acceptance

Pembelian→Tagihan→detail direct→Catat retur, tanpa isi pemasok/harga/akun produk ulang. Tanggal faktur dan stok dibedakan; retur tidak boleh mendahului tanggal pengakuan stok. Kuantitas/baris, akun kredit dan bukti/ref diisi; dampak persediaan/PPNMasukan/kredit tampil inline sebelum satu Simpan. Detail/Ubah/Hapus/Duplikat/refund pada mesin69 yang sama, Back mempertahankan sumber/filter. Kasus held punya alasan server; sisa sumber tidak disebut stok tersedia.

UnknownACK tidak autoPOST/request baru. Recovery harus mempertahankan identitas dan ringkasan scoped tenant/actor; jangan klaim isian utuh sebelum diuji. Scoped tema tombol/fakta mengikuti rekomendasi UI, tanpa redesign global. QA13Rustlulus, bukan kelulusan SQL74/browser. Uji fixture penuh diperlukan untuk partial/full, snapshot/master berubah, pajak/rounding/nilai0, shortage/variance, payment73/regresi69, isolasi, race, rollback, peran/privat, HP/desktop/light/dark dan pemulihan.

## Checkpoint awal

Fixture74 tunggal terisolasi dibuat dari arsip sintetis73 terverifikasi, bukan data Beta. Sumber213tabel/70marker, definitionsource73dipin dan dicapture baca-saja. Tiga belas unit usecasepurchasing lulus; harnesspertama belum menyalin dua fixtureJSONkompilasi, gagal tersebut dipertahankan dan diperbaiki tanpa mengubah assertion. Containerunit selesai langsung dihapus. SQL74, reader/worker/System, browser, migrasi/restore, GitHubchecks dan rilis masih BELUM LULUS/BELUM DILAKUKAN. Tidak ada fullCI, push/deploy fase74 atau transaksi Beta/Kledo. Fixture aktif dipertahankan hanya selama fase menggunakan; sesudah selesai bukti disimpan dan cleanup exact diverifikasi.


## Perluasan arahan pengguna: inti lintas modul

Pada 10 Desember pengguna secara eksplisit memasukkan Biaya dan semua fitur serupa ke audit/penerapan inti polymorphic. Inventaris dan status nyata ada di `INTI-BERSAMA74.md`. Fondasi validasi/fingerprint dan pemulihan frontend telah disatukan serta diuji terarah; ini belum berarti writer retur74 atau seluruh pembayaran selesai. Writer aktif Biaya adalah override16, bukan10/11. Jangan mengubah definisi migrasi lama untuk merilis successor.
