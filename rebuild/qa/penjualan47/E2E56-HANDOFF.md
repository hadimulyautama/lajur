# QA E2E56 — siap untuk handoff fixture root, belum dijalankan

Pemilik fixture/ACL/transport: root. QA ini tidak membuat fixture, melakukan GRANT, mengganti principal, mengimpor app.main/lifespan/worker, menjalankan CI penuh, atau menyentuh Beta/data nyata. Dua izin56 yang disetujui pengguna dipasang dan dibuktikan root terlebih dahulu; API internal tetap private.

## Inventaris yang benar-benar diperiksa

- Image tersimpan `sha256:14599cc880401f83a012e90d203a507c5f5cce8b5f71bfaa5bf6b32fa32f5df8`, linux/arm64,595088829byte, entrypoint docker-entrypoint.sh/cmd postgres. Hanya `docker image inspect`; tidak ada container/proses baru.
- requirements memuat FastAPI0.115.6, uvicorn0.34.0, psycopg3.3.6; tidak mencantumkan Playwright/browser. Isi paket terpasang dalam image belum diperiksa dengan menjalankan proses.
- Runner existing `qa/penawaran/browser_pg.py` memakai Playwright1.56.0+Chromium Linux, login/CSRF/principal ASGI asli, proxy origin sintetis ketat, PostgreSQL verify-full TLS. Transport alias tervalidasi ke loopback; bukan mock identitas. Kebijakan path-nya belum mencakup seluruh route47. Jangan memperlakukannya sebagai runner47 siap pakai tanpa review root.
- `qa/penjualan_ux/run.py` hanya presentasi in-memory, memblokir posting bisnis dan browser mode pada Mac. Itu bukan jalur pembuktian finansial end-to-end.
- Helper baru `browser56_flow_helpers.py` hanya di-parse sintaks. Ia menerima page+observer root, tidak mengimpor DB/browser, membuat fixture atau mengubah jaringan. Ia menunggu fingerprint64hex dan tombol Simpan siap, menyimpan receipt key sebelum satu klik, tidak retry otomatis bila hasil tidak jelas, dan memeriksa Batal dengan bukti bisnis sebelum/sesudah.

## Handoff konkret yang diperlukan

1. Manifest SHA exact SQL/app; migrasi/registry/katalog/flags sehat; bukti dua ACL56 yang sah dan API internal tetap42501.
2. Satu fixture milik root yang masih aktif; principal A/B dan data stok/master independen untuk1366px dan390px, tanpa worker/catch-up. Kredensial sintetis hanya di memori, tidak dicetak atau ditaruh pada screenshot/login artefak.
3. Browser+origin sintetis dan transport yang telah diotorisasi, semua request eksternal ditolak. PostgreSQL koneksi principal asli dan TLS tervalidasi jika memakai harness existing; tidak memakai sesi/admin/actor override.
4. Observer root read-only per principal: event/revisi, journal dan nomor, alokasi DP/receipt/refund per item, stok/biaya, saldo akun dan hash jurnal asal. Bersihkan fixture hanya oleh root setelah bukti disimpan.
5. Halaman Pesanan dan Pengiriman sudah benar-benar memakai jalur successor56. Dua gap source ditemukan selama persiapan dan dilaporkan terpisah: guard VATshipping legacy; DPsection/CTA/summary Pesanan masih legacy45. Tunggu freeze/perbaikan owner, jangan mengakali dengan langsung memanggil API tersembunyi.

## Skenario utama melalui halaman pengguna

Gunakan satu perusahaan, gudang dan barang khusus per viewport; contoh harga/cost hanya oracle sintetis, bukan kebijakan valuasi baru.100kg×Rp1.000 neto, PPN sintetis11%, biaya persediaanRp400/kg, saldo awal100kg/Rp40.000. FIFO/average pada seed seragam memberikan angka sama; uji beda lapisan/metode tetap milik QA database root.

| Langkah terlihat | Oracle baca-saja setelah commit |
|---|---|
| Login biasa → pilih perusahaan → Pesanan baru; isi lalu Batal sebelum Simpan | Tidak ada nomor/event/jurnal/stok/dana baru. Cookie/CSRF mengikuti aplikasi asli. |
| Pesanan100kg×1.000 +PPN11% → satu Simpan | Nomor pesanan otomatis, total111.000, tanpa jurnal/piutang/stok. |
| Dari detail Pesanan → Terima DP; buka/form/pratinjau/Batal dahulu; lalu buat DP33.300 | Batal tidak menulis. Setelah Simpan: kas33.300, neto DP30.000, PPN3.300, atribusi item dan nomor/audit. Riwayat Pesanan menampilkan DP modern yang sama. |
| Dari Pesanan → Buat Pengiriman100kg; tinjau dampak → Simpan | Stok−100kg/nilai−40.000,HPP+40.000; pendapatan100.000, hak tagih bruto111.000; PPN tambahan7.700, total PPN termasuk DP11.000. DP tidak diterima dua kali. |
| Dari Pengiriman → Buat Tagihan; pastikan versi SJ exact dan100kg; gunakan inlineDP33.300 → Simpan | Reclass piutang111.000 lalu alokasiDP33.300; sisa piutang77.700. Stok/HPP/pendapatan/PPN tidak dicatat ulang; DP asli/jurnal asal tetap. |
| Buka detail → Terima Pembayaran77.700; buka/Batal dahulu; lalu Simpan | Batal tanpa tulis. Sesudahnya piutang0/kredit0; saldo kas total111.000. Nomor, akun dan item dapat ditelusuri. |
| Koreksi rekening penerimaan terakhir sebelum ada retur, tanpa mengubah jumlah | Pembalik/pengganti tertaut, kas33.300 pada rekeningDP dan77.700 pada rekening baru; piutang0. Jurnal asal, DP, pendapatan/PPN, stok/HPP tetap. |
| Retur10kg dari sumber; konfirmasi dokumen pajak sintetis → Simpan | Stok+10/nilai+4.000,HPP−4.000; pendapatan−10.000,PPN−1.100; piutang0/kredit pelanggan11.100. Uang belum dikembalikan. |
| Refund11.100 dari kredit retur; buka/Batal dahulu; lalu Simpan | Batal tanpa tulis. Kredit menjadi0; kas−11.100; tidak ada PPN, pendapatan, stok/HPP kedua. |
| Ubah rekening refund lalu Hapus refund yang salah pada fixture ini | Pembalik/pengganti/audit; penghapusan refund memulihkan kredit11.100 dan kas, tidak membatalkan retur fisik atau mengubah jurnal asal. |

Tambahan pada data contoh independen: faktur tanpa riwayat pembayaran → konfirmasi Hapus → Batal tanpa tulis → Hapus sah jika leaf/periode memungkinkan. Duplikat → form baru → Batal tanpa posting atau membawa nomor/pembayaran lama. Skenario berdependensi harus menampilkan alasan/alternatif, tidak menampilkan aksi yang dijamin gagal tanpa penjelasan.

## Pemeriksaan viewport dan hasil

Jalankan setiap alur pada1366 dan390, satu kasus terisolasi per viewport. Periksa kerangka awal, satu h1, label, fokus error, tombol/action bisa dijangkau, scroll tabel/kartu tanpa overflow dokumen, nilai dan dampak sebelum Simpan, serta link sumber/detail/historis. Versi historis tidak menawarkan mutasi; piutang dan kredit tetap terpisah walaupun saldo bersih0. Simpan satu kali; bila receipt/response tidak jelas, berhenti untuk readback key sebelum tindakan baru.

Artefak per langkah: status HTTP, request key sintetis, source SHA, screenshot form/detail, journal/stock/payment oracle per scope, pageerror dan request policy. Jangan menyalin password/cookie/DSN ke log. Cakupan tidak dinyatakan PASS sebelum langkah benar-benar dijalankan melalui entry point tersebut.
