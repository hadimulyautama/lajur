# Lajur #98 — UI/UX lintas modul

Kandidat kode: `39bd4b4242ec1be395344ae49a39484cfdac6da6`; basis runtime #97: `454436269070c737bed5bf39b75b901f2fd14df6`, skema 0074. Dokumen ini adalah bukti kandidat, bukan bukti deployment berhasil.

Perubahan menyelaraskan navigasi/parent/Kembali, tab Pembelian, tampilan layar yang sudah ada, harga/identitas Produk, kondisi kosong/gagal, pemulihan isian, dan pemilih batch Konversi. Penerima Biaya menjadi satu cari/pilih dengan fallback tanpa JavaScript; lookup lama menggunakan 20 hasil utama dan metadata pilihan tersimpan terpisah. Penolakan Hapus DP tampil sebagai konfirmasi lokal dengan alasan dan Batal. Label pilihan native yang panjang tidak lagi memperlebar formulir ponsel.

## Bukti dan batas cakupan

Inventaris kanonis memuat 249 templat/varian (Tim Satu 29, Tim Dua 98, Tim Tiga 122). Matriks mencatat bukti subset desktop/HP untuk setiap entri, dengan alias dan guard terpisah. Jumlah pembukaan/profil tidak dihitung sebagai jumlah layar unik. `all_states_complete=false`: tidak seluruh kombinasi status, hak, data, atau perangkat fisik diuji.

Bukti utama yang baru: produksi TypeScript/Vite build; 53 tes frontend terkait; 9 tes kontrak lookup dan 159 tes modul terkait; 7 tes kontrak penerima; QA WebKit nyata desktop/ponsel untuk matriks dan delta. Bukti provider yang identik dipakai ulang dengan batas source/config/cakupan yang tercatat. Berkas `EVIDENCE-MANIFEST.json` mengikat bukti yang disertakan dengan SHA256; bukti akar lain yang sudah dicatat tetap berada pada direktori QA modul sebelumnya.

Sebagian besar pemeriksaan UI memakai rute/renderer/React produk yang sebenarnya dengan identity/read adapter sintetis; itu bukan bukti RLS, otorisasi, saldo, jurnal, posting, atau latency Railway. Bukti PostgreSQL18.7/native Rust dan akuntansi yang lama hanya dipakai ulang pada sumber/config/cakupan yang tidak berubah. Lookup penerima baru mempunyai bukti baca/RLS dua tenant tersendiri. Sisa tahap UI setelah native fixture terhenti memakai DTO baca sintetis, dengan batas itu dinyatakan pada receipt. Tidak ada penulisan transaksi Beta untuk QA.

WebKit mobile/touch adalah pengujian engine pada cloud, bukan Safari/iPhone fisik dengan keyboard sistem operasi. Semua asal/tanggal lot yang tidak diketahui tetap tidak diketahui. Pemilih lot mempunyai dua tahap: pilih hasil, lalu Tambah lot; perubahan kebutuhan bahan mengubah Dipakai/Sisa, sementara jumlah alokasi lot menentukan validasi kecocokan total.

## Integritas dan pemulihan

Tidak ada perubahan backend Rust, OpenAPI, migrasi, workflow, `main.py`, `db.py`, atau writer kanonis yang diperiksa. AST helper domain berubah hanya pada fungsi pembaca pilihan; filter kelayakan dan query pilihan tersimpan tetap. Pemeriksaan perusahaan sebelum/ketika respons serta otorisasi manual tetap berlaku. Guard GET DP tidak mengubah eligibility atau perintah simpan.

Skema tetap 0074. Rollback adalah mengembalikan branch/commit sumber melalui prosedur Railway resmi ke exact #97 di atas, tanpa restore database, menghapus histori, atau menimpa transaksi baru. Tidak ada flag, izin, atau sumber layanan lain yang diubah untuk paket ini.

Fixture runtime sintetis selesai sudah dibersihkan menurut receipt masing-masing; kode/generator fixture dan bukti pengujian dipertahankan. Gagal menjalankan tes dari direktori repo pada upaya awal tidak memuat konfigurasi jsdom; itu diperbaiki pada perintah (cwd frontend), tanpa perubahan produk untuk membuat tes lulus. Probe CSS awal yang tidak bertahan pada render bersih ditolak dan diganti dengan perbaikan native yang lulus render awal.

## Gerbang promosi

CI penuh tidak dijalankan dan tidak diotorisasi. Pemeriksaan PR otomatis yang terarah tetap harus lulus pada release SHA. Deployment SUCCESS, commit runtime, health/HTTPS, dan smoke yang diizinkan diverifikasi terpisah setelah satu rollout. Jangan menyatakan RELEASED dari berkas kandidat ini. Audit P0/P1 menyeluruh, Tutup Buku, laporan baru, dan optimasi backend berikutnya berada di luar #98.
