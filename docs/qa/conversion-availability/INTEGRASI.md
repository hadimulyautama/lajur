# Tim Satu — stok siap dikonversi

Basis: #96 `92f07444a5463cfc00d613507aeb13663aebf90c`. Cabang `fitur/stok-siap-konversi-des11`.

Disetujui Ahmad melalui koordinasi Jimmy 11 Desember. Satu paket bersama Katalog PPN dan konsistensi tab, bukan rilis mandiri.

## Batas bersama untuk integrator

- Kontrak baru terpisah `contracts/openapi/conversion-availability-v1.json`. Endpoint GET `/api/v1/inventory/lot-conversions/availability` dan `/available-lots`. Bootstrap, signed ingress dan DAO transaksi/koneksi existing dipakai ulang.
- Penambahan RPC baca pada `backend/src/persistence/dao/receiving.rs` adalah satu titik bersama. Tim Satu tidak mengubah transaksi, anggaran koneksi, autentikasi atau SQL writer. Reconcile delta ini sebelum gabung.
- SQL baca baru berada di `backend/migrations/pending_conversion_availability.sql`: Installer resmi kini `rebuild/tools/conversion_availability_bundle.py`, dengan source SHA dan registry pin tertutup. Tidak memasang ke Beta, tidak mengubah registry existing, tidak menyisipkan fungsi bernama `%lot72` yang akan mengubah seal writer. Reader baru sudah terkalibrasi native pada fixture; Skema kanonis tetap 0074: 71 baris migrasi disegel oleh registry kanonis. Ekstensi baca v1 didaftarkan melalui fungsi registry tersendiri, tanpa marker modul tambahan yang akan membatalkan seal lama.
- Tidak menyentuh shell, tab bersama, SearchSelect, PPN, aturan Average, writer stok/jurnal, Pengaturan, atau integrasi PadiFlow.
- Rollback kode tidak boleh mengaktifkan reader baru pada skema tanpa kontraknya. Fungsi baca bersifat tambahan, tanpa tabel/penulisan bisnis; jalur lama tetap tersedia. Pembatalan migrasi hanya melepas facade baru setelah konsumen berhenti, bukan restore transaksi.

## Semantik

Satu pembacaan repeatable-read untuk seluruh bahan formula. Per SKU unik: validasi profil/unit, saldo ledger dan lot bertanggal, batas periode/aktivasi/backdate serta konsistensi costing memakai helper kanonis. Bukan jumlah lot halaman pertama, bukan stok lintas gudang/perusahaan, bukan reservasi. Unknown biaya batch tetap unknown.

Stok siap ditampilkan dalam satuan dasar. Dipakai dan Sisa menggabungkan semua baris SKU yang sama dengan aritmetika enam desimal. Jumlah belum sah tidak dianggap nol. Tanggal/gudang/formula/tenant yang berubah membuang tampilan lama; hasil lama tidak boleh menimpa konteks baru. Simpan tetap memeriksa ulang di bawah lock.

Cakupan Tambah saja; koreksi mempertahankan reader koreksi yang mengecualikan pemakaian asal, bukan kapasitas Tambah. Hasil aktual dan hasil samping tidak dijadikan acuan kapasitas bahan.

## Gerbang delta

Histori sebelum/sesudah tanggal; periode tertutup; nol vs gagal vs belum dipilih; >20 lot; SKU berulang; satuan enam desimal; stok berubah antara baca/pratinjau/Simpan; dua tenant dan peran; HP390/desktop1366; stale response; Batal tanpa tulis; bukti waktu klik→data. Target aspiratif 250 ms, API rutin p95 200 ms. Tidak full CI, tidak tulis Beta. Bukti #96 dipakai ulang hanya untuk area tetap. Simpan bukti sebelum cleanup fixture selesai.

Status: irisan diimplementasikan dan QA terarah lulus; lihat RESULT.md/PROOFS.json. Sudah digabung dengan Persediaan dan Katalog PPN pada cabang `rilis/stok-ppn-persediaan-des11`. Push/deploy menunggu QA gabungan dan targeted checks.
