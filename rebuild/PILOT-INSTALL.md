# Pemasangan Lajur accounting — kandidat, belum diterapkan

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

## Preflight read-only dan kode diagnostik

Dari checkout commit diagnostik yang telah diverifikasi, jalankan `python3 -B rebuild/tools/orchestrate_release.py --preflight`. Perintah ini membaca status dan pending work Railway aktual, membaca hostname privat, dan membuat sertifikat sintetis di memori. Tidak meminta input rahasia, tidak memanggil `environment edit`, dan tidak melakukan deploy.

Pada tahap pemasangan, kegagalan mengeluarkan kode tetap `DIAG_STAGE` dan `CATEGORY` tanpa nilai, panjang input, payload atau stderr Railway. Kategori input membedakan KEY_INVALID, TESTER_INVALID dan DUPLICATE; tahap lain membedakan HOST_RECHECK, STATUS_RECHECK, TLS, CLI_STAGE, READBACK dan RECEIPT; timeout ditandai TIMEOUT. Respons CLI yang timeout dapat saja sudah menciptakan patch, sehingga wajib memeriksa pending work sebelum tindakan apa pun.

Pemeriksaan ini tidak membuktikan pemasangan, kesiapan database live atau HTTPS. Preflight tidak membuat receipt. Source deployment/database yang sedang dipin tetap tidak diubah sampai langkah berikut diperiksa dan disetujui secara resmi.

## Identitas helper dan source dipisahkan

Source database tetap commit `9887c3f5d34557765192982db7c800fccc259bdd` pada `refs/remotes/origin/rebuild/jurnal-inti`. Helper diagnostik adalah SHA exact yang direview di `refs/remotes/origin/support/lajur-readonly-diagnostic`. SHA helper dan source berbeda; jangan menggunakan SHA helper sebagai source deployment.

Dari checkout lama yang bersih dan masih pada source 9887, operator dapat mengekstrak hanya kedua berkas helper ke direktori sementara. Ganti `<SHA_HELPER_YANG_DITINJAU>` dengan SHA exact yang diserahkan pada review; tidak perlu checkout ulang atau mengubah source database:

```sh
git fetch origin refs/heads/rebuild/jurnal-inti:refs/remotes/origin/rebuild/jurnal-inti refs/heads/support/lajur-readonly-diagnostic:refs/remotes/origin/support/lajur-readonly-diagnostic &&
test "$(git rev-parse HEAD)" = 9887c3f5d34557765192982db7c800fccc259bdd &&
umask 077 &&
helper_dir="$(mktemp -d "${TMPDIR:-/tmp}/lajur-helper.XXXXXXXX")" &&
git show <SHA_HELPER_YANG_DITINJAU>:rebuild/tools/orchestrate_release.py > "$helper_dir/orchestrate_release.py" &&
git show <SHA_HELPER_YANG_DITINJAU>:rebuild/tools/stage_config.py > "$helper_dir/stage_config.py" &&
receipt_path="$(mktemp "${TMPDIR:-/tmp}/lajur-public-receipt.XXXXXXXX")" &&
printf 'Receipt publik: %s\\n' "$receipt_path" &&
python3 -B "$helper_dir/orchestrate_release.py" --checkout "$PWD" --helper-commit <SHA_HELPER_YANG_DITINJAU> --commit 9887c3f5d34557765192982db7c800fccc259bdd --receipt-fd 3 3>"$receipt_path"
```

Receipt dibuat di luar repository dengan izin pemilik saja dan tidak berisi password atau kunci privat. Simpan untuk tahap berikut. Program memeriksa isi kedua berkas helper terhadap objek Git pada SHA helper dan memastikan masing-masing SHA terjangkau dari ref yang benar. Eksekusi staging memerlukan jalur persetujuan platform yang sesuai; perintah tidak menerima atau menerapkan deployment. Jangan jalankan perintah staging sampai review selesai.
