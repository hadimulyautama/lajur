# Konversi lot — frontend terisolasi

`LotAllocationEditor` dan `CostImpact` tidak memiliki router, API posting, atau
otoritas menghitung biaya penulisan. `LotOption` dan tiga field alokasi memakai
tipe generated `lot-conversion-generated.ts`.

## Aplikasi dan adaptor API

`App.tsx`, `api.ts`, dan `main.tsx` menambahkan formulir mandiri, daftar, detail,
riwayat, Ubah/Hapus dan pemulihan exact. Entry mount adalah
`lajur-lot-conversion`, dengan Data Router basename `/manufaktur/konversi`.
`useDocumentGuard` membutuhkan Data Router tersebut. Root integrator memiliki
shell, menu, Vite dan aktivasi runtime; folder ini tidak mengubahnya.

- Semua baca/pratinjau/apply/cancel menggunakan kontrak
  `/api/v1/inventory/lot-conversions`. Tidak memakai API legacy untuk posting.
- Formula menyediakan produk, versi, rasio bahan dan daftar hasil samping.
  Acuan jumlah yang `null` tetap kosong. Identitas hasil samping terisi dari
  formula, tetapi jumlah aktual dan nilai pembukuannya tetap harus diisi;
  tidak ada tebakan rendemen atau nilai nol. Baris sumber tidak dihapus diam-diam.
- Referensi opsional, maksimal 240 karakter. Isi referensi dikirim sebagaimana
  diketik, termasuk kosong atau spasi; tidak dinormalisasi diam-diam.
- Pratinjau otomatis tidak menyimpan. Simpan ditahan untuk sumber/versi usang,
  pilihan lot tidak sah, pratinjau tertinggal, blocker server, atau akses berubah.
- Ubah mempertahankan ID dokumen, revisi sumber dan tanggal asal. Metadata seed
  hanya dari `Detail.editor_lots: Lot[][]`. Pilihan tambahan memakai
  `/documents/{id}/lots?document_revision=...`, terpisah dari saldo create `/lots`.
  Tidak ada fallback saldo/provenance buatan bila metadata server kurang.
- Hapus mengirim `input: null` dengan alasan dan fingerprint. Jurnal asal,
  jurnal pembalik server dan jurnal pengganti dipisahkan. Antarmuka tidak
  menghitung pembalik dari jurnal asal atau menulis jurnal sendiri.
- Apply menyimpan body exact di `sessionStorage` sebelum POST. Respons tak pasti
  menahan transaksi baru; pemeriksaan otomatis hanya GET. Retry/cancel POST
  memerlukan klik eksplisit dan memakai identitas/body yang sama. ACK harus cocok
  dengan dokumen/event/revisi; catatan baru dibersihkan setelah hasil diketahui.
- Aksi detail mengikuti `actions` server dan kemampuan pengguna. Tautan detail
  berasal dari `Summary.detail_path`; dokumen lama tetap menuju detail native.
  Filter dan ukuran/halaman daftar disimpan di URL. HP menggunakan append
  terbatas, identitas stabil, dan tombol muat sebagai fallback observer.

Bootstrap awal wajib memakai UUID perusahaan yang sudah disediakan shell pada
`data-company-id`. Entry menangkap hint itu sekali; GET pertama mengirim
`X-Lajur-Company` tanpa actor/Session/CSRF tiruan. Actor, kemampuan dan CSRF hanya
berasal dari respons sesi terautentikasi. Respons harus cocok dengan perusahaan
yang ditangkap; hint hilang/tidak sah tidak mengirim request. Integrasi
shell/backend tetap harus membuktikan sesi resminya; HTTP mock tidak membuktikan
autentikasi runtime.

## Integrasi editor

- Pasok `scope` pengguna/perusahaan dan `source` produk/gudang. Loader menerima
  keduanya sebagai konteks serta `AbortSignal` dari `SearchSelect`.
- `value` dikontrol caller. `source` pada setiap pilihan adalah snapshot tampilan
  lot beserta `context_key = lotContextKey(context)`, bukan payload penulisan.
  Payload API hanya mengambil `lot_id`, `revision`, `quantity_base` dari pilihan.
- Perubahan konteks mempertahankan isian lama sebagai tidak sah. Editor tidak
  menghapusnya diam-diam. Pengguna dapat menghapusnya secara eksplisit.
- Gunakan `onValidityChange.valid` untuk menjaga aksi Simpan induk. Invalid input
  dipertahankan utuh; total belum sah dilaporkan `null`. Tidak ada konversi float.
- Ketika server melaporkan perubahan akses, isian dipertahankan, validitas menjadi
  false dan pemilih tidak dapat dilanjutkan sebelum halaman dibuka kembali.
- `readOnly` menyembunyikan pemilih/aksi hapus dan mempertahankan informasi lot.
- `readScope` membedakan cache pilihan create dari dokumen/revisi koreksi;
  identitas tampilan sumber tetap actor/perusahaan/produk/gudang.

Saldo dan biaya merupakan snapshot baca. Penulis kanonis wajib memeriksa kembali
saldo, versi, periode, perusahaan, role dan idempotensi di bawah transaksi/lock.

## Integrasi dampak biaya

`CostImpactData` adalah view model. Caller memetakannya dari pratinjau server;
komponen tidak menaksir biaya dari pilihan lot atau harga browser. Pastikan
`book_total_minor` memakai total pembukuan pratinjau yang benar, termasuk dasar
biaya proses sesuai kontrak server, dan bukan semata-mata biaya bahan. Selisih
dua dasar biaya hanya informasi dan tidak menghasilkan jurnal. Nilai `null`
berarti belum dinilai; string `"0"` berarti nol yang diketahui.

`pending` menandai pratinjau lama yang masih terlihat, bukan hasil siap Simpan.
Caller menjaga versi respons dan validitas Simpan untuk keseluruhan formulir.

## Bukti terarah, 10 Desember 2026 UTC

- `qa/rtl-latest.json`: 45 lulus, gabungan App 25 + komponen 20 pada 07:08;
  mencakup Ubah/Hapus dan scope pemilih koreksi. Durasi 9,04 detik.
- `qa/app-api-latest.json`: App 28 + API 4 lulus pada 07:12, setelah delta
  navigasi detail/filter, referensi opsional dan perlindungan hasil samping.
  Durasi 8,16 detik.
- `qa/app-final-delta.json`: empat uji relevan lulus pada 07:14 (dua baru untuk
  bootstrap/status malformed, dua regresi tabel jurnal Ubah/Hapus); 26 kasus
  lain sengaja tidak diulang. Durasi 2,11 detik.
- `qa/mobile-append-delta.json`: satu uji baru lulus pada 07:16, append HP dengan
  baris lintas halaman yang berulang dan dua bulan. Hasil tiga identitas unik,
  satu judul per bulan, tetap meminta jendela server 20. Durasi 1,19 detik.
- Total kasus unik yang mempunyai bukti adalah 55, bukan klaim satu run 55 pada
  source final. Semua pengujian App/API memakai HTTP mock, bukan server/DB nyata.
- Node 22.23.2, `tsc --noEmit` seluruh frontend lulus setelah delta terakhir.
- Tidak menjalankan CI penuh, benchmark, browser native, penulisan Beta, ataupun
  tes penulis PostgreSQL. HP 390/desktop, fokus nyata, dan integrasi alur masih
  menjadi gerbang integrator/QA independen.
- Tidak membuat commit/push/deploy dari subagen ini. Uji transaksi atomik,
  race/lock, cutoff, asal lot dan rekonsiliasi nyata tetap tanggung jawab writer
  kanonis dan QA PostgreSQL integrator.

## Checkpoint akhir subagen

10 Desember 2026 07:16 UTC; tidak ada proses tes yang masih berjalan.

- `App.tsx` SHA256:
  `5edf3a1923fed87f834aa5c54baadf1df9bfe0cbbddd2728f353ffabdb94ce8a`.
- `api.ts` SHA256:
  `54198d6d10420353c6b1d9c986e0444f544151f3acff469d71fe3c1fa64cd7c7`.
- Semua perubahan subagen berada di folder baru ini. App, API, entry, komponen,
  styles, tes dan receipt siap direview integrator. Tidak ada perubahan shared
  router, legacy, generated API, backend, runtime, database, commit atau rilis.
- Gerbang tersisa: kontrak dan autentikasi HTTP nyata, reader koreksi pada data
  sintetis, penulis/rollback, browser 390/desktop dan hak/perusahaan pada exact
  kandidat integrasi. Hasil mock tidak membuktikan gate tersebut.

## Delta tampilan tanggal asal lot

Tanggal dokumen dan pengakuan stok, termasuk deskripsi pemilih lot, ditampilkan
`DD-MM-YYYY` melalui pembacaan tanggal kalender tanpa membuat instant UTC/local.
Nilai ISO dan `null` di metadata pilihan, payload dan pemulihan tidak diubah.
Tanggal kalender tidak sah diberi label eksplisit, tidak dinormalisasi ke bulan
berikutnya. Tanggal yang tidak diketahui tetap dinyatakan belum diketahui.

`qa/origin-date-delta.json`: dua tes baru lulus, 20 tes komponen lain sengaja tidak
diulang. Test dijalankan dengan `TZ=America/Los_Angeles` untuk membuktikan tanggal
10 Desember tidak mundur ke 9 Desember; durasi 1,08 detik. `tsc --noEmit` lulus.
Ini menambah dua kasus unik pada checkpoint sebelumnya (57 kasus dengan bukti
bertahap), tanpa klaim suite final lengkap atau browser nyata.

`LotAllocationEditor.tsx` SHA256 setelah delta:
`fa5f0df7054f2e9aff720cfdfb6f50eab42b5a8e57abbbfbb4ecce27ba7962e6`.

## Delta P1 bootstrap perusahaan awal

Root menemukan HTTP 409 nyata karena GET pertama sebelumnya tidak memakai
hint perusahaan pada shell. `main.tsx` kini meneruskan UUID tersebut ke
`LotConversionBootstrap`; `api.readBootstrap` membuat request baca dengan hint
perusahaan saja, tanpa membuat Session palsu atau melonggarkan guard backend.
HTTP failure memakai `ApiError`/status/pesan yang sama; perubahan perusahaan
menahan hidrasi. Hint dikunci untuk satu view, pembacaan tertunda dibatalkan
bila konteks berubah dan respons lama tidak memuat workspace. Pemanggil
`LotConversionApplication` dengan Session sah tetap didukung.

`qa/bootstrap-company-delta.json`: 10 tes HTTP mock lulus, durasi 1,20 detik;
`tsc --noEmit` lulus. Tidak mengulang suite lama, melakukan POST, mengubah
shared API/backend/SQL, atau build/runtime dari subagen ini. Root perlu rebuild
frontend lalu melanjutkan QA browser nyata yang sempat dihentikan.

Fingerprint source setelah delta:

- `App.tsx`: `eff2babef11134bfe4f90a52ac32c8a94a9c79fe5661c4c44fbb322aecfe734a`
- `api.ts`: `7052bddec34fc5a742f649dc299122848bc182a504d0f5a398018ab8057ab617`
- `main.tsx`: `c34178660042eddab5dd3a90d3ccd0c5995284a4532531ba71ee21e5d5fdea09`

## Diagnostik pemilih setelah Batal — tanpa perubahan UI

Run browser `qa-independent-lot72-one-parent-final-9980` berhenti sebelum apply:
form kedua menampilkan pilihan formula kosong dan tidak merekam GET formula
kedua. Ini membuktikan gejala, bukan penyebab state/cache atau transport.
QA independen kemudian mengulang hanya alur baca Batal → form baru → gudang →
formula dan berhasil mendapatkan GET 200 dengan lima pilihan pada source/runtime
yang sama; tidak ada apply/cancel dan baseline 78 jurnal tetap utuh.

`picker-reuse.test.tsx` menambahkan dua tes pure unit dengan QueryClient sama,
`gcTime: 0` dan kondisi online terkontrol: Batal/unmount sampai cache terkumpul
lalu form baru, serta penggantian instance formulir langsung pada scope sama.
Keduanya membuktikan loader formula dipanggil kembali dan respons baru tampil.
Receipt `qa/picker-reuse-diagnostic.json`: dua tes lulus, 1,36 detik; `tsc` lulus.

Tidak ada perubahan App/API/main, shared SearchSelect, runtime atau database.
Tes ini tidak membuktikan penyebab kegagalan browser awal atau menyingkirkan
gangguan sementara yang belum terekam; tidak ada klaim P1 produk sudah direpro.
