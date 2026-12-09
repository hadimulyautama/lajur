# Checkpoint Penerimaan PO + pemilih terpadu — 8 Desember 2026

Status **BELUM SELESAI / BELUM TAYANG**. Pemilik root, baseline Beta #83
17e83bb96b2ca244a3b0bfd31a7f6b678396c671 / skema0067.
Tidak ada push, PR baru, migrasi, aktivasi flag atau deploy fase ini.
Arahan user memasukkan perbaikan Pilih+Cari ke paket Penerimaan PO yang sama;
tidak merilis picker sebagai paket terpisah.

## Yang telah diterapkan lokal

- React SearchSelect satu input; label dan ID dipisahkan, ketikan membatalkan
  ID lama dan menahan Simpan sampai hasil dipilih. Escape memulihkan pilihan
  tanpa menimpa harga/satuan yang diedit. Enter memilih tanpa Save implisit.
- Debounce/IME, abort/respons usang, window20+retained selection terpisah,
  append/dedup, retry halaman gagal tanpa membuang hasil lama.
- Scope actor/perusahaan/konteks, akses berubah menghapus ID dan menahan Save
  sambil tetap membolehkan Tab keluar.
- Adaptor untuk lima keluarga legacy (enam sumber JS): Pembelian67,
  PembelianAset, Persediaan (dipakai modul turunannya), Penawaran/Pemesanan,
  TagihanBarang, dan Formula Manufaktur. Callback metadata/versi/satuan
  dipertahankan; ini belum bukti tiap rute runtime.
- Pemilih dependen mengikuti nilai native yang berubah; catatan lokasi/akun
  tetap terlihat; clone/fokus dan state Back BFCache dipertahankan. Pemilih
  pajak yang disembunyikan setelah Tanpa PPN tidak menahan validasi.
- Transport asset ber-manifest whitelist, markup hanya bila flag+artefak
  lengkap; native fallback tetap tersedia. Build Docker belum diubah.

## Bukti dan batas

- 26 tes frontend inti/bridge/form render Pembelian nyata lulus lokal.
- 95 regresi Python terarah (8 modul tes) lulus; bukan CI penuh.
- TypeScript + Vite build lulus. Peringatan deprecation Sass berasal dari
  functions Bootstrap yang dipin, bukan kegagalan build.
- Chromium1366/390 presentasi form+shell sebenarnya lulus: satu kolom,
  pilihan20/20/1 hingga pemasok41, native ID, keyboard, query/Escape,
  metadata produk, tidak overflow. Fallback NoJS390 hanya visual.
  HTTP katalog/preview di browser ini mock sintetis tanpa DB atau Save.
  Bukan bukti hak akses/server PostgreSQL/Beta.
- Diagnostik mobile awal FAIL karena fixture awal tidak menyertakan CSS shell
  box-sizing. Root cause dibuktikan pada textarea; fixture kemudian memakai
  web._page asli. Tidak mengubah CSS aplikasi untuk menyamarkan masalah.
- Review independen UX dan QA menemukan serta menutup secara statis isu
  akun dependen berbeda dengan payload, trap Tab, BFCache dan clone fokus.
  Mereka tidak menjalankan browser/DB; hasil eksekusi di atas milik root.
- Receipt lokal runtime: pemilih-terpadu/BROWSER-PRESENTASI-SHELL.json.
  Audit awal: pemilih-terpadu/{DAFTAR-FORM,AUDIT-QA,UX-KONTRAK}.md.

## Gerbang berikut

1. Lengkapi label/error aksesibilitas dan QA setiap adaptor pada halaman nyata
   dengan metadata dan payload, HP/desktop/WebKit. Pencarian global Biaya/
   FakturJasa dan pemilih native lain dari inventaris belum diklaim selesai.
2. Penerimaan PO: REST/OpenAPI3.1 + React dan Laravel Rust3lapis, auth/CSRF
   kompatibel, satu writer stok/jurnal, GRNI terpisah AP/PPN, snapshot satuan.
   Scaffold belum merupakan implementasi penerimaan.
3. PostgreSQL sintetis60+40 dari100karung×25kg (master berubah20), retry/race,
   koreksi/hapus berjejak, cutoff, dua tenant; regresi invoice langsung.
4. Build Linux/supervisi satu resource existing, registry kompatibilitas,
   migrasi/backup/restore/rollback, targeted checks exact, push+deploy resmi.
   Jangan CI penuh tanpa perintah; jangan menulis transaksi Beta/usaha nyata.
5. Dampak website: belum ada publikasi/fitur aktif; periksa lagi saat rilis.
   Perubahan internal pemilih tidak mengubah klaim website ID/EN saat ini.

## Delta backend/API pada checkpoint berikutnya

Backend Laravel Rust sekarang mempunyai tiga lapis fisik, kontrak baca/
pratinjau/command bertipe dan ingress sesi/CSRF. OpenAPI3.1 serta generated
TypeScript tersedia. Ini implementasi kanal/API lokal, bukan writer stok:
registry tetap None/fail-closed, router belum dipasang, tidak ada migrasi68
dan React Penerimaan masih scaffold.

Bukti tambahan root, tanpa database dan tanpa transaksi:
- 18 tes HTTP ingress lulus: CSRF/origin, company/body binding, raw query/body,
  respons usang setelah ganti perusahaan/cabut hak, respons rusak/bertingkat/
  terlalu besar, command uncertain vs preview, tanpa POST retry.
- 7 tes pipeline Laravel HTTP lulus: health, autentikasi, query/DTO, raw encoded
  target, replay nonce dan batas body. Baca sah503 karena registry belum siap.
- 1 tes config credential-key unik lulus; cargo check runtime lulus.
- 24 tes core/channel Rust dan 6 tes producer Python sebelumnya tetap bukti
  terpisah; tidak diklaim sebagai QA PostgreSQL atau full CI.
- OpenAPI types berhasil dibangkitkan ulang setelah kontrak415 diselaraskan.

Kegagalan yang ditemukan lalu diperbaiki: fixture awal memakai Host yang tidak
sesuai kontrak existing; status503 sempat dilabel conflict; absolute URI pada
test framework harus diambil path_and_query mentah untuk binding origin-form.
Review QA menutup respons baca usang dan RecursionError. Review SRE menutup
expiry sebelum RPC, deadline I/O transaksi dan penolakan ambientPG* secara
statis. Deadline/cancellation/TLS/commit-ACK loss belum diuji dengan database.

Belum push atau deploy. Pekerjaan penerimaan stok/GRNI, UI lengkap, QA gabungan
dan gerbang migrasi/pemulihan/runtime tetap harus dikerjakan; tidak ada klaim
terhalang koneksi Mac atau persetujuan deploy pada checkpoint ini.


## Pembaruan8Des — menggantikan status scaffold di atas

Adapter SQL68, typed reader, metadata native dan React Penerimaan kini sudah
diimplementasi serta dihubungkan di kode(default flag0). Detail bukti dan
gerbang belum selesai ada pada PENERIMAAN-BARANG-CHECKPOINT.md. Paket tetap
satu rilis Penerimaan+SearchSelect; belum push/deploy. Native signed HTTP masih
perlu lab CA+leaf sah; jangan menganggap build/unit sebagai kelulusan Beta.
