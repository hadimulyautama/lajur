# QA UI Penjualan portabel
Paket ini mengimpor renderer checkout --repo, termasuk web._page dan _stream_page, dengan pembacaan in-memory yang dideklarasikan. Tidak mengimpor app.main atau menyalakan PostgreSQL. psycopg.connect diblokir; query di luar read fixture whitelist gagal.
Root menyalin paket ke repo privat dan memasangnya pada targeted job tersendiri. Full CI tidak diminta/dijalankan oleh paket.
## Menjalankan pada Ubuntu24.04 yang diizinkan
python -m pip install -r rebuild/requirements.txt playwright==1.56.0
CHROME_BIN=/usr/bin/google-chrome python path/to/qa-web/run.py --repo . --out "$RUNNER_TEMP/lajur-sales-ui"
CHROME_BIN dipakai bila ada; fallback Playwright bundled tersedia bila sudah terpasang. Tidak mengunduh browser sendiri.
Generate HTML saja (ringan, tidak membuka browser/server/DB):
python path/to/qa-web/run.py --repo /path/to/repo --out /new/private/output --generate-only
Direktori output wajib baru. Browser mode ditolak pada Mac.
## Cakupan
13 fixtures (including deleted-list): daftarJasa/Barang/Piutang, Jasaunpaid/partial/historical, receipt-error409, formJasa/Barang, detailBarang, empty/failure. Render sourceactual; semua data sintetis.
Chromium1366/390 terang/gelap, heading/nav-page-vs-tab, CTA, statuspembukuanvsstatusbayar, disclosure dan audittechnical, input/keyboard/Batal, overflowdokumen, kontras kontrolsekunder, receipt409 terbuka/retained/focused. Actual internal href navigated. Screenshotviewport/full terpisah supaya stickyheaderfullpage tidak disalahartikan.
POST satu-satunya yang diizinkan ialah receipt fixtureerror409 dengan nilai yang ditentukan; endpoint lokal hanya mengembalikan HTML error actualrenderer, tidak memanggil writer. POSTpreview/businessSave/Post/Hapus lainnya ditolak. Semua request eksternal diblokir.
## Batas dan artefak
REPORT.json atau FAILURE.json, FIXTURES.json dengan sourcehash+HTMLhash, fixtures/*.html, screenshots/*.png, requestlog. Bukti untuk review visual independen.
Tidak membuktikan penyimpanan/penerimaan/validasi backend/jurnal/stok/HPP/SQL/RLS/hak/timer/hosted, dan tidak mengklaim alur bisnis PASS dari fixture409. Konteks autentikasi dan pembacaan session juga fixture. Tidak mengakses Kledo/tabpengguna/Beta/secret/library.
Memori/latensi render dan performa DB tidak diukur. CSS global yang sudah ada hanya ikut dirender; root tetap soleeditor aplikasi/workflow.

## Request context fixture
Generator serial menetapkan header_navigasi._request tuple(path,method,safeGET) sebelum memanggil setiap route/renderer, agar breadcrumb dan data-navigation-path memakai konteks presentasi yang sama bentuknya dengan middleware. Untuk error409, konteks POST /penjualan/ID/terima memakai safeGET /penjualan/ID yang dideklarasikan. Ini bukan pengujian ASGI middleware atau validasi referer/autentikasi; tidak meniru side effect-nya. FIXTURES.json mencatat tuple dan navigationpath setiap HTML.
Canonical browser flow: Jasa→Barang→Kembali yang terlihat→Jasa→Barang→Tambah→Batal. Renderer formJasa harusmenampilkan h2mode Tambah Faktur Jasa; h1globaltetap Faktur Jasa dan tidak ditentukan parameterURL.
