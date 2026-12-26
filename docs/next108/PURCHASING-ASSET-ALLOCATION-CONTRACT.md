# Kontrak integrator — alokasi renovasi pada aset induk yang sama

Status: rancangan implementasi privat, belum writer atau bukti native. Basis1308f6f/schema75. Tim Satu pemilik port/sumber Pembelian bersama; Tim Dua pemilik rencana dan kejadian penyesuaian. Persediaan dan register aset existing tidak diduplikasi.

## Masalah yang harus ditutup

`perolehan_nonstok_kandidat` dan `identitas_unit_pembelian65` membatasi `(perusahaan_id,aset_id)` unik. Memasukkan renovasi sebagai perolehan kedua dari aset yang sama akan melanggar identitas tersebut; membuat aset bayangan akan merusak maksud pengguna. Jurnal manual berlabel renovasi juga bukan bukti alokasi modal yang sah.

## Satu sumber dokumen Pembelian

Pertahankan tagihan, DP, pembayaran, PPN, saldo utang dan koreksi milik mesin Pembelian existing. Target baris nonstok harus bertipe:

- `new_asset`: identitas unit/register dibuat sekali pada pengakuan, seperti kontrak65/66 sekarang.
- `existing_asset_improvement`: alokasi modal merujuk register induk perusahaan yang sama; tidak membuat perolehan atau identitas unit baru. Bagian yang belum siap tetap dalam pembangunan; siap pakai dibuktikan dengan event berjejak terpisah.

Tipe target harus persisten pada versi/baris sumber kanonis, bukan dipilih ulang oleh frontend saat membaca jurnal. Ini bukan penerapan perubahan di Beta atau izin menafsirkan transaksi lama dari narasi.

## Bukti alokasi yang dipakai Aset

Binding minimum: company_id, parent_id, owner_document_id, owner_event/version_id, revision, line, allocation_id, source journal_id, account/capital basis, source_fingerprint, tax_fingerprint dan scope. Harga modal berasal dari hasil mesin PPN existing; tidak menyamakan bruto dengan nilai aset atau menganggap PPN nol jika fakta tidak tersedia. Batas `available_minor` harus berkurang atas alokasi lain yang sudah committed dan tidak boleh melampaui debit modal sumber. Server memeriksa ulang binding setelah lock.

`capitalized source`: revisi Aset hanya mengakui tambahan basis dari debit modal sumber, tanpa jurnal kapitalisasi kedua. `approved capital reclass`: sumber dalam pembangunan yang benar direklasifikasi sekali melalui jurnal kanonis, tanpa utang/kas/PPN kedua. Status kesiapan boleh ditambah berjejak; tidak mengubah binding finansial historis.

## Port bersama yang perlu diselesaikan

- `_sumber_buku_penyesuaian_aset(parent,journal,line)`: baca bukti dari baris sumber bertipe dan target induk, eligible/live/remaining, tanpa menebak dari akun/memo saja.
- `_validasi_sumber_penyesuaian_aset(parent,bindings)`: batch maksimal50; binding finansial immutable dipisahkan dari readiness dan koreksi. Tidak menerima bukti dari browser sebagai otoritas.
- `_kunci_shared_penyesuaian_aset`: global maintenance shared dahulu; request namespace existing; period/acquisition/parent/source/accounts dengan urutan konsisten; ulangi konteks/otorisasi setelah menunggu.
- `_posting_shared_penyesuaian_aset` dan `_selesai_shared_penyesuaian_aset`: draft/posting/nomor/jurnal/audit/nonce kanonis. AT/SUSUT existing. Tidak ada writer perolehan/utang/kas/PPN kedua.
- Sumber Pembelian yang sudah dialokasikan tidak boleh dikoreksi/diretur hingga dependensinya diselesaikan melalui koreksi berjejak yang sah. Lock harus sama dengan jalur penyesuaian agar balapan tidak lolos.

## Gerbang delta yang diperlukan

Satu tagihan renovasi, target induk tetap sama, satu debit modal/utang, pembayaran sekali; satu reclass hanya jika memang diperlukan. Alokasi parsial/berulang tidak melebihi sumber. Retry dan konkurensi tidak menambah register/jurnal/utang. Sumber bertipe salah, tenant lain, snapshot stale, periode tertutup serta pembalikan sumber yang terikat ditolak atomik. Histori dan rollback kompatibel dipertahankan.

Gunakan receipt Desember yang sama untuk membuktikan renovasi300/pembayaran100/penyusutan40 secara native sesudah port siap. Receipt910/1030 yang sudah tersedia tetap PARTIAL sampai itu benar-benar terposting. Tidak membuat seed, mock bukti finansial atau tes oracle baru sebagai pengganti.
