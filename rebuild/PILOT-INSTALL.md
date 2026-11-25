# Pemasangan Lajur accounting — kandidat, belum diterapkan

> Catatan 25 November 2026: instruksi pemasangan/rollback awal di bawah bersifat historis. Setelah 0011/0013 dan transaksi pembalik/PPN tersimpan, jangan kembali ke web sebelum rilis tersebut. Gunakan versi yang memahami koreksi dan snapshot pajak, penonaktifan fitur tulis, atau perbaikan maju; mengganti web tidak membalik transaksi. Health runtime rebuild saat ini `/health`. Pemulihan lintas klaster dan data nyata tetap memerlukan verifikasi terpisah.
Gunakan hanya project 5518c07b-e1c9-4876-ae5c-89ac304ca476, environment accounting d88245f4-e0cc-4040-83ea-4ea6406ff50b, service PostgreSQL 83038144-9a2f-47f7-9644-7346cea62ea6 dan volume 47a0f73c-dd74-48fa-ad5c-c04c4a37b5a3. Periksa ulang identitas deployment dan mount melalui Railway sebelum tindakan. Launcher menolak volume dan cluster yang tidak cocok, tidak menginisialisasi PGDATA, dan default socket-only.

Pemasangan sintetis eksplisit mengisi database postgres yang sudah ada, bukan membuat database. Ia menolak target dengan skema, role, objek, atau sesi yang tidak cocok; role, migrasi dan seed berada dalam satu transaksi. Migrasi jurnal memeriksa checksum dan dapat dipanggil ulang. Installer sendiri sengaja menolak target yang telah berisi Lajur; jangan mengulang instalasi untuk mencoba memulihkan kegagalan. Setelah instalasi pertama gunakan LAJUR_PILOT_ACTION=verify-existing untuk setiap deploy berikut: proses socket melakukan pemeriksaan baca-saja atas checksum migrasi, owner, role, binding, hak dan RLS, lalu mulai TLS tanpa memasang ulang atau mengubah data. Perubahan aksi perlu diterapkan sebelum mengandalkan mulai ulang; bila masih install-synthetic dan proses diulang, startup tertahan. Hanya dua perusahaan dan pengguna contoh dibuat. Akun awal dipilih masing-masing perusahaan melalui UI.

Mode private-tls butuh sertifikat yang cocok dengan RAILWAY_PRIVATE_DOMAIN, kunci privat, dan CA. Nilai disediakan operator melalui variabel Railway yang terlindungi; jangan menaruh nilai atau key di repository atau log. HBA hanya menerima TLS SCRAM untuk tiga role pilot, tanpa akses superuser melalui TCP; web wajib verify-full. Launcher belum boleh diterapkan sampai CI launcher yang sama lulus dan cara provisioning sertifikat dan nilai rahasia tersedia.

Web memakai rebuild/Dockerfile, health /health dan variabel LAJUR_PUBLIC_HOST, LAJUR_CSRF_SECRET, LAJUR_DB_HOST, LAJUR_DB_NAME, LAJUR_DB_USER, LAJUR_DB_PASSWORD, LAJUR_DB_CA_PEM, LAJUR_DB_SERVICE_ID, LAJUR_ROLE_PASSWORDS_JSON dan LAJUR_POSTING_ENABLED. Kode akun dan laporan tetap tertutup jika flag posting mati. Rilis perlu smoke login, akun, draf, posting, buku besar, tenant dan Viewer pada URL Beta setelah koneksi aman terverifikasi.

Pemulihan konfigurasi: kembalikan source web Beta sebelumnya (088b0d346d8c2dfdd551c505a33cfe513b17fce2) dan health /ready; jika diperlukan kembalikan source PostgreSQL ke image stock dan start command socket-only yang tersimpan di konfigurasi deployment terdahulu. Volume tetap sama, tidak dihapus dan tidak di-reset. Ini mengembalikan aplikasi dan listener, bukan menghapus atau memulihkan isi database. Salinan dan uji pemulihan data contoh yang telah digunakan belum disediakan oleh perubahan ini.

CI menguji install, penghentian dan mulai ulang verify-existing pada volume sintetis yang sama, serta membuktikan draf tetap ada. Ini bukan bukti pemulihan backup atau deployment Railway.

Railway mendukung sealed variables melalui menu Variables > tiga titik > Seal. Connector set_variables yang tersedia hanya menyetel nilai; tidak menyediakan operasi Seal. Jangan menganggap nilai sudah tersegel. CA, kunci server dan pasangan rahasia harus dipasok melalui jalur operator yang sah; jangan menempelkan nilai ke log, repository atau chat. Referensi antarservice dan nilai tersimpan-tersegel harus diuji pada scope tersebut sebelum cutover.

## Persiapan nilai tersegel (belum digunakan)

`rebuild/tools/stage_config.py` membentuk satu patch variabel untuk dua service yang dipin. Nilai kunci, kata sandi dan CSRF dikirim melalui stdin CLI dengan `isSealed: true`; sertifikat dan host privat diperiksa. Tidak ada nilai yang ditulis ke repository atau stdout. Kata sandi dua penguji harus berasal dari penyimpan rahasia yang sah melalui file descriptor, bukan argumen, log atau chat.

Utilitas menuntut status Railway yang segar dari orchestrator tepercaya melalui file descriptor, termasuk nama domain privat yang sudah dibaca dari platform, deployment dan volume exact, dan tidak ada staged/pending work. get-status biasa belum memasok privateDomain atau observedAt; orchestrator harus melengkapinya dari sumber Railway yang berwenang. Tidak boleh mengarang nilai ini. CLI tidak menyediakan compare-and-swap pada patch; periksa ulang seluruh staged changes sesudah utilitas jalan sebelum menerapkan. Utilitas hanya men-stage variabel, bukan source image, migrasi, atau deployment; source dan healthcheck harus masuk patch yang sama melalui jalur resmi setelah review.

Setelah instalasi pertama dan verifikasi layanan, siapkan perubahan kedua yang mengganti LAJUR_PILOT_ACTION menjadi verify-existing dan menghapus lima variabel LAJUR_PILOT_*PASSWORD dari service database, dengan tetap menyimpan referensi runtime web yang diperlukan. Uji restart dengan konfigurasi baru sebelum menyerahkan pilot. Nilai sealed tidak bisa dibaca kembali, sehingga akses tester harus disiapkan di penyimpan rahasia sebelum staging; jangan tampilkan di chat.

## Tahapan cutover yang harus selesai sebelum eksekusi

CLI utilitas gabungan untuk staging dinonaktifkan: menerima variabel kedua layanan sekaligus dapat me-redeploy web lama sebelum database siap. Urutan yang diperlukan adalah patch pertama khusus source dan konfigurasi PostgreSQL exact termasuk rahasia sealed; baca balik patch sebelum persetujuan, lalu setelah PostgreSQL sukses dan listener/role diverifikasi, ganti action ke verify-existing dan hapus lima password bootstrap dari service database. Patch kedua baru mengubah source, healthcheck dan variabel web untuk URL Beta yang sama. Jangan menerima patch bercampur atau menerapkan variabel kepada source lama.

Hasil staging CLI harus menyebut environmentId accounting yang dipin, bukan hanya status staged. Status dari file descriptor saja belum membuktikan asalnya; orkestrator produksi harus mengisi status tersebut langsung dari konektor Railway berizin dan memeriksa pending work sesaat sebelum staging. Sampai orkestrator ini dan pengiriman rahasia tester dari penyimpanan sah siap, perintah stage tidak dapat dijalankan.

## Orkestrator database yang menggunakan pembacaan aktual

`rebuild/tools/orchestrate_release.py` memanggil `railway mcp` menggunakan sesi CLI yang sudah terautentikasi, membaca get-status dan get-staged-changes untuk project/environment yang dipin, serta membaca hostname privat melalui `railway run`. Program menolak pending work, target, deployment, mount atau hostname yang berbeda. Program tidak login dan tidak menerapkan deployment.

Orkestrator hanya men-stage service PostgreSQL: source exact, Dockerfile, start command, dan variabel tersegel dalam satu patch. Web tidak disentuh pada tahap ini. Kunci operator dan dua kata sandi penguji dibaca dengan prompt tersembunyi, tidak dicetak; kunci operator harus sudah disimpan aman agar role web dapat disiapkan kemudian. Receipt publik ditulis ke file descriptor yang sudah dibuka, berisi certificate publik dan MAC yang mengikat environment, service, volume, commit, host dan patch. Tidak ada kunci atau password di receipt.

Setelah staging, orkestrator membaca ulang perubahan dan menolak resource atau path yang tidak diizinkan. Railway CLI tidak memiliki compare-and-swap pada patch: pembacaan ulang dan review resmi sebelum penerapan tetap wajib, dan error setelah staging dapat meninggalkan patch tertunda. Tidak ada program ini yang menerima deployment. Jika source image tidak berpindah dengan benar, staged diff lain muncul, atau format Railway berbeda, hentikan dan jangan terapkan.

Tahap sesudah database berhasil: terapkan perubahan action verify-existing dan hapus lima rahasia bootstrap pada service database; verifikasi restart yang sukses pada volume sama. Baru setelah itu gunakan receipt yang terverifikasi dan kunci operator untuk menyusun patch web melalui `build_web_patch`; helper tersebut hanya menyusun patch dan tidak men-stage atau men-deploy. Untuk rilis perlu pemeriksaan HTTPS, login, akun, draf, posting dan buku besar di URL Beta yang sama.

## Satu kali penyiapan patch database oleh operator

Gunakan checkout bersih yang sudah berada pada SHA PR yang ditinjau dan Railway CLI yang sudah terautentikasi; tidak perlu login ulang. Nilai SHA di bawah harus diganti dengan SHA exact yang telah ditinjau. Receipt berisi sertifikat publik dan MAC, bukan kata sandi atau kunci privat. Simpan di lokasi sementara di luar repository:

```sh
test "$(git rev-parse HEAD)" = "<SHA_YANG_DITINJAU>" || exit 1
umask 077
receipt_path="$(mktemp "${TMPDIR:-/tmp}/lajur-public-receipt.XXXXXXXX")" || exit 1
python3 -B rebuild/tools/orchestrate_release.py --commit "<SHA_YANG_DITINJAU>" --receipt-fd 3 3>"$receipt_path"
```

Orkestrator membaca status Railway aktual, membuka terminal pengendali dan meminta kunci operator serta dua kata sandi penguji tanpa echo. Tanpa terminal pengendali atau jika getpass meminta fallback ke input yang mungkin terlihat, proses berhenti tanpa staging. Kunci operator harus disimpan di penyimpan rahasia sah sebelum pelaksanaan; jangan simpan di receipt atau chat. Orkestrator men-stage patch database saja, tidak menerima atau menerapkan deployment. Error setelah permintaan staging dapat meninggalkan patch; periksa pending work sebelum mencoba lagi.

Sesudah staging, bandingkan patch exact yang ditampilkan Railway: hanya service PostgreSQL existing, source dan commit yang ditinjau, Dockerfile dan start command database, serta nama variabel yang diharapkan; tidak ada perubahan volume, domain atau web. Setelah penerapan database berhasil, periksa instalasi dan koneksi lalu stage action verify-existing dan penghapusan lima password bootstrap, restart dan verifikasi database. Baru setelah itu siapkan patch web dengan `build_web_patch` dan receipt yang MAC-nya valid. Helper web hanya membentuk patch; staging dan smoke HTTPS/HP/desktop masih langkah terpisah.

### Kontak pada volume accounting yang sudah terpasang

Dari checkout bersih SHA fitur Kontak, jalankan `python3 -B rebuild/tools/migrasi_kontak.py --sql` untuk membaca SQL persis. SHA-256 SQL 0004 dicatat di `lajur.migrasi_modul`. Tiga checksum instalasi inti tetap dapat diperiksa oleh image database yang sedang berjalan.

1. Jimmy mencocokkan project, environment, service database dan volume melalui Railway. Target volume adalah `47a0f73c-dd74-48fa-ad5c-c04c4a37b5a3` di `/var/lib/postgresql`. Catat UUID deployment database yang aktif. Verifikasi snapshot/backup privat pramigrasi yang dapat dipulihkan, dengan retensi sesuai kebijakan pemilik. Batalkan bila target, akses operator, atau pemulihan belum terverifikasi.
2. Dari checkout tersebut, jalankan `python3 -B rebuild/tools/migrasi_kontak.py --apply "$ACTIVE_DB_DEPLOYMENT_UUID"` dengan CLI Railway terautentikasi dan akses SSH ke service database. Perintah mengunci project/accounting/service, memeriksa deployment, volume dan mount di dalam container, lalu menjalankan SQL melalui socket sebagai postgres. Satu transaksi memeriksa versi 18.7, direktori dan checksum inti, beralih ke pemilik skema, memasang tabel, kebijakan RLS, indeks dan fungsi khusus kontak/grup, lalu memeriksa hak. Pengulangan dengan checksum sama memverifikasi pemasangan. Kegagalan sebelum commit membatalkan transaksi. Image, jaringan, password dan proses database tidak perlu diganti.
3. Pada service web Lajur yang sama, pasang SHA fitur dengan `LAJUR_KONTAK_ENABLED=1`. Health memeriksa grant dan RLS sebelum menerima traffic. Buka /kontak sebagai Admin A, simpan kontak contoh, buka dari sesi baru, pastikan Admin B tidak melihatnya. Arsipkan lalu aktifkan ulang dan cocokkan jumlah jurnal.
4. Rollback aplikasi ke `7bc45cf51d57333a66f74f4103c2a6b19a989e86` di URL yang sama. Tabel tambahan dan kontak yang sudah disimpan tetap ada; versi web lama dan verifier database lama tetap mengenali instalasi inti. Untuk pemulihan data, restore backup ke target terisolasi dan periksa sebelum mengambil keputusan memulihkan volume aktif. Uji CI memulihkan arsip kustom sebelum dan sesudah migrasi ke basis sementara dalam klaster CI yang sama agar OID role tetap cocok.

### Rilis Produk dan Satuan pada Beta accounting

Kontak sudah terpasang pada Beta, dengan web `84a82e8dd6ce8e411273a856c93f443787600812`. Untuk rilis berikut, jalankan hanya migrasi tambahan `0005_produk` dan deploy web pada service yang sama. Pemilik rilis adalah Jimmy. `LAJUR_PRODUK_ENABLED` aktif hanya untuk nilai `1`; nilai bawaan mematikan rute dan menu Produk.

1. **Cocokkan source dan target.** Pakai checkout bersih pada SHA PR Produk/Satuan yang lulus CI. Dari Railway, cocokkan project `5518c07b-e1c9-4876-ae5c-89ac304ca476`, environment accounting `d88245f4-e0cc-4040-83ea-4ea6406ff50b`, service database `83038144-9a2f-47f7-9644-7346cea62ea6` dan UUID volume `47a0f73c-dd74-48fa-ad5c-c04c4a37b5a3` pada `/var/lib/postgresql`. Ambil UUID deployment database aktif sebagai `ACTIVE_DB_DEPLOYMENT_UUID`. Pastikan ada backup privat pramigrasi yang dapat dipulihkan, catat identitas dan waktunya, dan pisahkan perubahan tertunda lain.
2. **Tinjau dan terapkan SQL.** Tinjau hasil perintah pertama. Perintah kedua memerlukan Railway CLI terautentikasi dengan akses SSH yang sah. Jalankan dari root checkout.

   ```sh
   python3 -B rebuild/tools/migrasi_produk.py --sql
   python3 -B rebuild/tools/migrasi_produk.py --apply "${ACTIVE_DB_DEPLOYMENT_UUID:?Isi dengan UUID deployment DB aktif yang sudah diverifikasi}"
   ```

   Runner memeriksa kembali identitas deployment, nama dan mount volume, lalu memakai socket PostgreSQL. Satu transaksi memeriksa versi 18.7, PGDATA, tiga checksum inti dan checksum Kontak. Migrasi memakai kunci transaksi, memasang tabel, indeks, fungsi serta kebijakan akses dan mencatat checksum `0005_produk` di `lajur.migrasi_modul`. Jika terputus atau waktu tunggu lock habis, periksa hasilnya dan ulangi perintah yang sama pada deployment serta SHA yang sama. Checksum berbeda atau target tak cocok menghentikan rilis. Memperbarui image DB atau menjalankan ulang installer awal tidak diperlukan.
3. **Aktifkan web.** Pilih service `lajur-beta` (`f5691230-a590-4b31-aa3a-374a4d10633c`) di accounting. Terapkan SHA PR tersebut bersama `LAJUR_PRODUK_ENABLED=1`; pertahankan konfigurasi TLS, role, Kontak dan fitur jurnal. `railway.json` memilih `rebuild/Dockerfile` dan `/health`. Ketika flag aktif, health memeriksa tabel, RLS dan hak pembaca/penulis modul. Hentikan cutover bila health gagal.
4. **Terima pada URL Beta yang sama.** Masuk sebagai Admin A menggunakan data contoh. Buka `/produk` dari ponsel dan desktop, buat barang dengan satuan dasar kg dan kemasan 25 kg untuk SKU itu, lalu buka kembali dari sesi baru. Uji jasa, harga kosong dan nol, arsip/aktifkan, serta penolakan kg ke liter. Beralih ke B, pastikan produk A tidak terlihat dan form lama A ditolak. Periksa jumlah jurnal dan nilai buku sebelum/sesudah. Data yang diuji hanya master dan audit.
5. **Rollback aplikasi.** Matikan flag Produk atau kembalikan web ke SHA Kontak di atas dan periksa `/health`, `/kontak` dan alur jurnal. Biarkan tabel 0005 serta katalog yang sudah tersimpan di volume. Pemulihan snapshot pramigrasi akan menghilangkan perubahan sesudah titik backup, termasuk transaksi lain. Gunakan target terisolasi untuk memeriksa backup terlebih dahulu.

Gerbang recovery pada workflow `Jurnal Lajur` menjalankan `sh rebuild/tests/katalog_restore.sh produk` setelah migrasi Kontak di PostgreSQL 18.7 sementara. Skrip memakai `pg_dump -Fc` dan `pg_restore --exit-on-error --single-transaction`. Arsip sebelum migrasi harus memulihkan Kontak dan jurnal tanpa tabel Produk. Arsip sesudah migrasi harus memulihkan produk, satuan, konversi, audit, isolasi A/B serta angka jurnal yang sama. Skrip memulihkan salinan ke database lain dalam klaster fixture yang sama agar ikatan `lajur.prinsipal.role_oid` tetap valid. Pemulihan pada klaster lain juga memerlukan verifikasi identitas role sebelum dipakai aplikasi.

**Cakupan akses untuk review AppSec dan SRE**

| Kondisi | GET daftar, detail atau form Produk/Satuan | POST simpan, arsip/aktifkan, tambah satuan |
|---|---|---|
| Flag mati | Menu tersembunyi, rute mengembalikan 404 | Form tertutup (404) |
| Flag aktif, sesi Admin dan keanggotaan perusahaan aktif | Daftar dan detail terbatas pada perusahaan aktif | Perlu origin, CSRF dan perusahaan form yang sesuai. Fungsi PostgreSQL mengikat pengguna/perusahaan dan mencatat audit. |
| Viewer, keanggotaan dicabut, atau perusahaan belum dipilih | Akses ditolak (403) sebelum data ditampilkan | Ditolak sebelum mutasi |
| Tanpa sesi, sesi kedaluwarsa atau pengguna nonaktif | Wajib login lagi (401) | Form dengan format valid memerlukan login (401) |
| Form dari A setelah berpindah ke B | Kunjungan baru memakai scope B | Ditolak sebagai konflik perusahaan (409). Tidak ada perubahan di A maupun B. |
| Role `lajur_pilot_identity` saja | Hanya memeriksa metadata untuk health dan identitas sesi | Tidak mendapat SELECT tabel katalog atau EXECUTE fungsi mutasi |

Halaman mengambil paling banyak 50 entri per halaman dan 200 saran per daftar satuan/akun. Kode valid di luar daftar saran tetap dapat diketik. Server menerima POST URL-encoded hingga 64 KiB, maksimal 96 field dan 20 rasio per SKU. Rasio memakai bilangan desimal positif hingga enam angka di belakang koma; harga hingga dua. Aplikasi tetap memakai FastAPI/Uvicorn, Psycopg dan PostgreSQL 18.7 dengan TLS privat. Dengan flag mati, health tetap memakai pemeriksaan inti dan modul lain yang aktif. Dengan flag aktif tetapi 0005 atau hak modul belum siap, `/health` wajib 503. Setelah instalasi terverifikasi, harapkan HTTP 200 dan buktikan baca/tulis lewat sesi Admin terpisah dari pemeriksaan health.

### Rilis katalog PPN 0006

Rilis pendahulunya adalah web Produk/Satuan `189d18300a65d0819d3f0b6dc32349117c3b2bc1`, deployment `d7bbe052-b78a-4d9f-b8b4-47e769bcc69a`. Migrasi 0005, health Beta dan pengalihan `/produk` ke login sudah terverifikasi. Flag `LAJUR_PAJAK_ENABLED` membuka katalog hanya untuk nilai `1`. Migrasi 0006 dan aktivasi web menjadi dua langkah terpisah milik Jimmy.

1. Dari checkout bersih SHA PR yang lulus, periksa hasil gerbang PostgreSQL 18.7 untuk migrasi awal, pengulangan, penolakan target salah, penulisan serentak dan pemulihan sebelum/sesudah. Untuk melihat perintah yang akan dijalankan, gunakan `python3 -B rebuild/tools/migrasi_pajak.py --sql`.
2. Cocokkan ulang project, environment `accounting`, service PostgreSQL dan UUID volume di bagian Produk/Satuan di atas. Catat UUID deployment database aktif. Pastikan tersedia backup privat pramigrasi dengan titik pemulihan dan prosedur yang telah diverifikasi. Hentikan jika target atau backup belum cocok. Pasang modul secara transaksional lewat socket pada deployment tersebut dari checkout yang sama.

   ```sh
   python3 -B rebuild/tools/migrasi_pajak.py --apply "${ACTIVE_DB_DEPLOYMENT_UUID:?Isi UUID deployment database aktif yang sudah diverifikasi}"
   ```

3. Setelah commit, skrip menulis `LAJUR_MIGRATION_0006_PAJAK_OK`. Cocokkan baris `0006_pajak` di `lajur.migrasi_modul` dengan SHA-256 `rebuild/migrations/0006_pajak.sql`. Pengulangan pada SHA yang sama harus memeriksa postkondisi dan mempertahankan isi katalog. Jika koneksi putus setelah commit, baca marker dan verifikasi ulang sebelum menerapkan web. Hentikan jika checksum, batas peran, atau health tidak sesuai.
4. Pada web `lajur-beta` yang sama, pilih SHA PR yang lulus dan set `LAJUR_PAJAK_ENABLED=1`. Pertahankan flag sebelumnya dan konfigurasi PostgreSQL privat. Periksa `/health`. Uji `/pajak` lewat desktop/ponsel dengan Admin dan data contoh. Simpan dan buka versi di A, uji penolakan tanggal bentrok, pindah ke B, dan pastikan data A terisolasi dan kiriman form lama ditolak. Periksa audit sesuai pelaku dan pastikan jurnal, stok dan dokumen transaksi tidak berubah. Health hijau sendiri belum membuktikan alur ini.
5. Jika smoke gagal, matikan flag atau kembalikan web ke `189d18300a65d0819d3f0b6dc32349117c3b2bc1` pada URL yang sama. Periksa `/health`, Produk, Kontak dan jurnal. Biarkan tabel serta audit 0006 di tempatnya. Jika diperlukan pemulihan data, periksa backup terlebih dahulu pada target terisolasi. Penggantian volume dari backup juga akan menghilangkan penulisan modul lain setelah titik pemulihan dan membutuhkan keputusan terpisah.

Gerbang pemulihan menggunakan `sh rebuild/tests/katalog_restore.sh pajak` setelah tahap `produk` di CI. Tolok ukurnya adalah arsip kustom sebelum/sesudah yang benar-benar dipulihkan, kecocokan katalog berversi dan audit, isolasi dua role sesudah restore, serta catatan buku/Kontak/Produk yang tetap utuh. Database pemulihan CI berada di klaster sintetis yang sama agar pengikatan role berdasarkan OID tetap sah. Prosedur lintas klaster perlu memverifikasi ulang pengikatan tersebut.

**Kontrak HTTP dan hak basis data 0006**

| Rute | Syarat dan dampak |
|---|---|
| `GET /pajak`, `/pajak/baru`, `/pajak/{id}` | Flag aktif, sesi sah dan keanggotaan Admin aktif. Kerangka tampil sebelum pencarian data. Daftar dan riwayat menampilkan sampai 40 baris per halaman. Akun yang disarankan dibatasi 40 per arah. Buka halaman dan coba lagi hanya membaca. |
| `POST /pajak/{id}/versi` | Origin, CSRF, perusahaan form dan revisi harus cocok. Fungsi khusus role perusahaan menambahkan satu versi dan satu audit secara atomik. Konfirmasi eksplisit dan tanggal mendatang menurut `Asia/Jakarta` diperlukan untuk mengganti versi terdahulu yang masih terbuka. |
| `POST /pajak/{id}/status` | Pengamanan sama. Arsip atau aktivasi kembali mengubah status induk. Riwayat versi tetap utuh. |

Kedua POST menerima `application/x-www-form-urlencoded` hingga 16 KiB dan 18 field unik. Role sesi hanya memeriksa metadata untuk health. Role perusahaan hanya dapat membaca katalog dalam cakupannya dan menjalankan fungsi penulis khusus. Versi ini memakai stack FastAPI, Psycopg dan PostgreSQL 18.7 yang telah dipakai Produk. GiST memakai dukungan tipe rentang bawaan PostgreSQL. Tidak diperlukan ekstensi baru atau sambungan ke layanan pajak.

### Rilis Biaya Terutang 0007

Dasar rilis adalah katalog PPN `6d1dacb5497f01db857cd91a79250c90c984ce81`, deployment web `1a548328-0968-4cfb-bf4b-f873ab116dfe`. Jimmy memasang perubahan pada layanan Lajur yang sama di `accounting` setelah CI commit rilis lulus.

1. Cocokkan project, environment, layanan database, deployment database aktif, volume dan versi PostgreSQL 18.7 dengan inventaris pada awal runbook. Periksa backup yang dapat dipulihkan. Gunakan checksum migrasi dari checkout commit yang akan dipasang. Migrasi 0001–0006 harus sudah cocok.
2. Biarkan flag fitur mati. Periksa SQL dan jalankan operator lewat jalur database yang sama dengan migrasi Kontak/Produk/PPN.

   ```sh
   python3 -B rebuild/tools/migrasi_biaya_terutang.py --sql
   python3 -B rebuild/tools/migrasi_biaya_terutang.py --apply "${ACTIVE_DB_DEPLOYMENT_UUID:?Isi UUID deployment database aktif yang sudah diverifikasi}"
   ```

3. Cocokkan marker `LAJUR_MIGRATION_0007_BIAYA_TERUTANG_OK` sesudah commit dan checksum berkas SQL dengan baris `0007_biaya_terutang` di `lajur.migrasi_modul`. Pemasangan ulang pada SHA yang sama memeriksa struktur dan hak. Pemasangan sendiri harus menghasilkan nol dokumen dan nol jurnal.
4. Pasang SHA web yang lulus pada `lajur-beta` dengan `LAJUR_BIAYA_TERUTANG_ENABLED=1`. Pertahankan pengaturan TLS, Kontak, dan posting yang sudah dipakai. Periksa `/health` dan rute sesi. Pada dua perusahaan contoh uji simpan, posting, pembayaran sebagian dan lunas, riwayat per tanggal, serta isolasi. Buka tautan jurnal di setiap dokumen. Uji koreksi dengan dokumen contoh lain yang belum dibayar.
5. Jika pemeriksaan gagal, matikan flag Biaya Terutang atau kembalikan web ke SHA PPN di atas. Dokumen, audit dan jurnal yang sudah commit tetap tersimpan; mengganti versi web tidak membalik transaksi. Dapatkan status permintaan asli sebelum mengulang posting atau pembayaran. Pemulihan data membutuhkan backup dan rekonsiliasi tersendiri.

CI menjalankan `sh rebuild/tests/katalog_restore.sh biaya_terutang` dalam urutan migrasi yang sama. CI memulihkan arsip sebelum dan sesudah pengujian ke dua database terpisah di klaster sekali pakai yang sama, membandingkan baris lama serta dokumen, jurnal dan audit yang baru, kemudian membaca laporan historis melalui peran perusahaan pada hasil restore. Dalam pemulihan lintas klaster, ikatan OID peran dan identitas perusahaan tetap perlu dibuktikan.
