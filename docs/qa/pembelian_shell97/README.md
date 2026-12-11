# Pembelian P1 — kandidat Tim Tiga

Basis exact live #97: `454436269070c737bed5bf39b75b901f2fd14df6`. Cabang privat `fitur/pembelian-shell-ux-des11`; Tim Satu/Jimmy tetap integrator rilis. Tidak ada push/deploy atau perubahan schema, API, aturan bisnis maupun data Beta.

## Masalah dan perubahan

Native, Penerimaan dan Penyelesaian sebelumnya masing-masing mendefinisikan navigasi Pembelian. Bootstrap Penerimaan mengganti judul/kerangka setelah data siap; Retur hilang di Penerimaan dan Utang Pemasok hilang di Penyelesaian. Bukti live #97 dari Jimmy dipakai ulang, bukan dihitung sebagai tes kandidat.

Registry Python existing kini menjadi satu sumber URL/label/gate bagi native dan kedua shell React. Judul native dan navigasi dirender sebelum root React. React memperbarui tahap aktif, konteks, breadcrumb dan parent Kembali tanpa membongkar shell. Detail tanpa bukti menampilkan Dokumen, bukan menebak jenis.

Metadata detail memakai langganan QueryCache pasif: key existing aktor/perusahaan/dokumen, ID serta jenis summary/document sama, dan read sukses baru pada kunjungan tersebut. Tidak ada fetch tambahan atau queryFn pengganti. Invalidasi/refetch dengan observer detail asli diuji.

DP70 dan supplier-money71 tetap terpisah. DP tanpa tujuan Pembayaran & DP memakai parent Pemesanan hanya bila tersedia; konteks DP tetap tampil jika parent itu tidak tersedia. Guard shell mengikuti pending/access-loss existing pada parent, nested DP/pembayaran, dan bootstrap. Klik tertahan menampilkan serta memfokuskan pesan bahwa Kembali tidak membatalkan transaksi; guard tidak membatalkan, retry, menghapus pending atau mengirim transaksi.

## File dan konflik integrasi

Tujuh file existing: `rebuild/app/pembelian_navigasi67.py`, `receiving_web.py`, `purchasing_web.py`; `frontend/src/receiving/App.tsx`, `purchasing/App.tsx`, `advances/App.tsx`, `supplier-money/App.tsx`. Empat helper TypeScript baru di `frontend/src/purchasing/`.

Tim Tiga pemilik shell/header Pembelian/Retur. Delta advances/supplier-money hanya menghubungkan state existing ke guard presentasi; form, command, API dan perhitungan tidak berubah. Tidak menyentuh editor batch Konversi Tim Dua, Katalog PPN, `header_navigasi.py`, SCSS bersama atau navigasi global. Temuan Batal Produk dan filter stok global tetap terpisah.

## Bukti lulus

- TypeScript frontend utuh `tsc --noEmit`; build Vite lokal semua entry point. Warning deprecation Sass Bootstrap berasal dependency existing.
- 39 kasus Vitest dalam enam suite terarah: PurchaseNavigation11, PurchaseShellApp7, PaymentReturn, supplier-money App/SourceReturn, advances Recovery. Lima suite selain PurchaseShellApp menghasilkan32 PASS; suite baru7 PASS setelah koreksi adapter pembacaan fixture/nama aksesibel tes, tanpa perubahan kode produk akibat kegagalan tersebut.
- 10 kasus Node pemetaan rute/parent; 11 kasus Python registry/shell. Gate/mock identity bukan bukti autentikasi/RLS produksi.
- Aplikasi React asli + markup dari renderer server: bootstrap tertunda/ditolak, empty state, source Retur, Back/Forward dengan query daftar, model matchMedia desktop/HP, read-only capability, pending DP/pembayaran asli. Suite shell hanya mengirim GET dan mempertahankan pending record.
- HTTP sintetis tujuh path shell terdalam dan dua entry aset build; markup dua perusahaan fixture, 403 tanpa perusahaan, 404 route/gate, POST fixture405. Tidak ada DB, listener, worker atau penyimpanan bisnis.

Dari frontend dengan Node22:

```sh
node node_modules/vitest/vitest.mjs run src/purchasing/PurchaseNavigation.test.tsx src/purchasing/PurchaseShellApp.test.tsx src/purchasing/PaymentReturn.test.tsx src/supplier-money/App.test.tsx src/supplier-money/SourceReturn.test.tsx src/advances/Recovery.test.tsx --maxWorkers=1 --cache=false
node node_modules/typescript/bin/tsc --noEmit
```

Dari root repo dengan Python3.12, dependency exact, Node22 dan frontend build tersedia:

```sh
python -m unittest discover -s rebuild/qa/pembelian_shell97 -p 'test_*.py' -v
node --experimental-strip-types --test rebuild/qa/pembelian_shell97/stage.test.mjs
python rebuild/qa/pembelian_shell97/generate_shell_fixture.py --check
python rebuild/qa/pembelian_shell97/verify_http.py
```

Tidak CI penuh. Source/audit lama valid hanya dalam cakupannya; 479 registration route bukan 479 halaman teruji.

## Gerbang yang belum lulus

Browser nyata desktop/HP, pengukuran layout/keyboard lengkap, refresh/deep link HTTP+React di browser, restore scroll, benchmark representatif klik→kerangka/data/commit p50/p95/p99/maksimum belum tersedia. Model matchMedia/jsdom bukan layar HP atau bukti ≤250ms. Browser cloud sebelumnya tidak menjangkau loopback terminal; integrator perlu menyediakan jalur preview privat resmi, tanpa membuka port publik sebagai jalan pintas.

PostgreSQL18.7 dan Rust HTTP–database adalah gerbang terpisah; tes ini tidak membuktikannya. Patch presentasi tidak memerlukan migrasi/engine baru. Bukti bisnis exact #97 dapat dipakai jika konfigurasi/cakupan sama, lalu delta integrasi diperiksa integrator. Identity adapter tidak membuktikan izin server tenant/peran.

Setelah digabung: periksa delta build bersama Konversi/PPN, browser kandidat, izin sah/rute gagal, target performa profil setara; satu go/no-go dan satu slot rilis. Jangan merilis hanya berdasarkan jumlah unit test.

## Rollback dan pembersihan

Revert commit presentasi lewat integrator dan build ulang baseline; tidak ada rollback schema/data. React fixture dibersihkan afterEach, TestClient/patch context ditutup, tree pemeriksaan patch sementara dihapus. Tidak ada perusahaan/record DB sintetis persisten, port atau worker baru. Source fixture, dependency/build cache dan bukti yang masih dibutuhkan disimpan untuk integrasi.
