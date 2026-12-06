# Penawaran Penjualan — skema0043 / PR64

Status checkpoint: #64 sudah tayang dan terverifikasi pada 06-12-2026. Web `6813b7f`, skema0043, deployment `d74069e9-4be9-4258-9bce-8197b426f429`; bridge database `dfe39e8`, deployment `11474c87-605a-40aa-becb-5ac55da266de`. Registry Kledo tetap [REGISTRI-FITUR.md](REGISTRI-FITUR.md); dokumen ini mencatat implementasi dan bukti fase Penawaran, bukan peta fitur kedua.

## Perilaku dan batas

Penjualan mempunyai kelompok Penawaran dan Tagihan ketika Penawaran diaktifkan. Faktur Jasa/Barang tetap pilihan di dalam Tagihan; Umur Piutang tetap laporan. Pemesanan, Pengiriman dan Overview belum dinyatakan tersedia.

Penawaran menyimpan pelanggan, tanggal, jatuh tempo opsional, termin, referensi, harga termasuk PPN, pesan dan1–40baris produk. Setiap baris mempunyai identitas stabil, produk/revisi, deskripsi, jumlah maksimal6desimal, satuan, harga dan diskon maksimal2desimal serta versi PPN opsional. Produk tidak harus mempunyai stok/profil persediaan untuk ditawarkan. Perhitungan memakai helper PPN bertanggal yang sudah ada; perlakuan yang didukung adalah terutang/nol dengan metode umum/nilai lain. Tidak ada tarif baru yang ditetapkan oleh modul.

Satu Simpan membuat dokumen bernomor `PN-YYYY-NNNNNN`. Nomor tidak dialokasikan saat membuka atau membatalkan formulir. Draf adalah status komersial awal, tanpa langkah posting berikutnya yang diwajibkan. Terkirim adalah penandaan manual, bukan pengiriman email. Ubah menambah versi; Hapus mengeluarkan dokumen dari daftar aktif dan mempertahankan fakta/audit. Riwayat versi dapat dibuka baca-saja. Penawaran dan seluruh aksinya tidak membentuk jurnal, piutang, kas/bank, HPP atau gerakan stok. Uang muka tetap peristiwa tersendiri.

Belum termasuk lampiran, biaya transaksi, email/cetak dokumen khusus, Duplikat Penawaran, hubungan ke Pemesanan/Pengiriman/Tagihan, dan parity seluruh field Kledo. Jangan menganggap status diterima sebagai pengakuan pendapatan atau pengurangan stok.

## Mesin yang dipakai bersama

- Konteks otorisasi manusia/perusahaan dan guard transaksi segar memakai fungsi yang sudah ada; PPN memakai helper13.
- Shell streaming, navigasi, tanggal DMY dan pagination10/20/50/100 memakai komponen existing. Pencarian dibatasi; respons perusahaan usang ditahan.
- Inti pemeliharaan di `tools/maintenance_core.py` identik dengan core rilis42 yang telah direhearsal, SHA256 `50fab6f978d98b6c12dc4ec64fad1d96d81437b45c1cfce302bca71d1e57fb14`. Modul43 hanya memberi callback transisi dan kontrak targetnya.
- Mesin jurnal tidak dipanggil karena Penawaran bukan peristiwa akuntansi. Tidak ada jurnal alternatif.

## Bukti yang sudah tersedia

| Lingkup | Bukti | Batas |
| --- | --- | --- |
| Input |10uji batas/normalisasi;2regresi alias indeks | Unit, tanpa DB |
| Parser/HTTP |19kasus router/CSRF/perusahaan/render;3histori baca-saja | Session/DB boundary dimock; bukan bukti PostgreSQL |
| SQL inti |25kasus pada nativePG18.7, run47566830364/`14481f0` | Belum UI/installer pada run ini |
| Rollback/restore |31kasus pada run47567564255/`f0a7876`; rollback98tabel, restore102tabel/229baris serta tenant/metadata identik | Dump tetap di container sintetis; bukan PITR atau volume hilang |
| Operator native |Rehearsal SIGTERM sesudah backup sebelum SQL → FAILED/UNFROZEN/source42tetap; operasi baru normal → backup98/restore karantina/installer resmi43/102tabel/97lama/3sequence tetap | Run47570025986/`e6be17b` keseluruhan FAIL pada browser; keberhasilan native dipisahkan |
| Reader43 |Pin lengkap, identity/A/B sync dan async; perubahan ACL menutup gate dan rollback memulihkannya | Fixture, bukan aktivasi Beta |
| Pembacaan DB nyata |Run47571700220/`bdbda21` READ43 PASS: daftar/detail/versi/histori/receipt/pilihan/filter/dua tenant | Browser run keseluruhan masih FAIL pada adapter redirect |
| Review independen |Akuntansi, PostgreSQL, AppSec, UX, UI, frontend dan SRE terpisah sesuai scope | Review sumber tidak disebut kelulusan browser |

Riwayat run gagal tetap dipertahankan:47566470485 keliru mewajibkan standalonegate30 yang telah digantikan rantai31→42;47570025986 menemukan seam SQL baca;47571064908 menemukan kurung/kondisi filter referensi;47571700220 mencapai Simpan303 tetapi adapter browser melepas redirect ke domain sintetis. Perbaikan mengikuti bukti; tidak mererun run merah tanpa perubahan dan tidak melemahkan assertion.

## Gerbang rilis

SQL43 SHA256 `f811ca26743cc793922675a5f8c9dd0ca3ddaa4f1a1d6c6c28a8fb88a08157a0`; katalog43 `9774917ed624012649a8f1ca44ae109fcab38bedcd526b362c902fa9fc38fda2`; render installer `af97a3e887031b504297bf7c0434611eee97329b4f48e00614c29b3b2161fa18`. Hanya dua pin katalog lama berubah akibat FK masuk; semua pemeriksaan lain tetap diwarisi. Reader43 dibutuhkan sebelum migrasi; rollback setelah43 tetap reader43 dengan fitur mati, tanpa menurunkan skema/histori.

Target hanya Beta accounting existing. Preflight baca-saja42 lulus:98tabel/39marker, dua binding Sistem sah, antrean kedua otomasi nol, kapasitas memenuhi. Itu bukan izin mengubah transaksi. Rollout menunggu QA browser terisolasi dan review hasil exact terakhir, kemudian reader43/worker0, drain, backup/pemulihan, migrasi bersegel, verifikasi, aktivasi dan runtime/HTTPS exact. Tidak memakai `--apply` langsung untuk melewati backup/drain. Persetujuan wajib platform tetap ditaati.

Full CI tidak dijalankan; hanya atas perintah eksplisit per-run. Lihat [CI-TERTUNDA.md](CI-TERTUNDA.md). Tidak ada transaksi Beta nyata, integrasi Flow, Kledo tulis, data produksi atau layanan duplikat dalam QA ini. Hasil hosted setelah login, Safari/perangkat fisik, skala besar dan perilaku daemon produksi tidak diwarisi dari fixture.

## Tambahan gerbang kompatibilitas restart

Run47574986345/`163e86a` tetap FAIL: Chromium belum mencapai CONNECT karena aturan DNS fixture turut memblokir127.0.0.1. Koreksi hanya mengecualikan alamat proxy exact; origin lain tetap tidak dapat diresolusikan. Keberhasilan browser belum diklaim.

Review independen SRE menemukan kontrak startup DB41 juga menghitung trigger FK masuk ke pengguna. Sesudah43 digest berubah menjadi `8bae277e629921778f555080a68fdb4c2a8e042aa67303d1b1162423e14543aa`, sehingga bridge DB lama akan menahan restart. Pembaca startup43 yang kompatibel menerima digest itu hanya sesudah footprint lengkap, registry43 dan katalog43 exact terbukti; kondisi tanpa43 tetap memerlukan digest41 lama. Registry41, hak dan binding Sistem tetap diperiksa. Fungsi43 privat yang yatim juga menutup startup. Uji unit5kasus lulus; cold-start native42/43 dan penolakan parsial masih gerbang wajib. Migrasi Beta ditahan sampai bridge kompatibel teruji, terpasang dan runtime terverifikasi. Rollback pasca43 harus mempertahankan bridge DB dan reader web yang memahami43.

Native `548697a` /47576938614: cold-start socket42 dan43 PASS, transaksi verifier baca-saja, pemulihan konfigurasi/TLS/volume exact, seluruh baris/sequence/metadata/binding tetap. Marker parsial dan fungsi privat yatim42 ditolak; marker hilang dan perubahan ACL43 ditolak, lalu rollback memulihkan verifier. Installer resmi dan interupsi SIGTERM tetap lulus secara terpisah. Review PostgreSQL/SRE menerima bridge sumber serta bukti native; pemasangan bridge DB kompatibel SUCCESS, hash runtime, TLS/skema42 dan penghentian deployment DB lama tetap gerbang sebelum migrasi.

Pada run yang sama seluruh4kombinasi1366/390 terang/gelap menyelesaikan alur Simpan/Ubah/histori/Batal/Hapus dengan303 aktual,20cek flow/layout dan120respons berkorelasi tanpa mismatch. Keseluruhan run tetap FAIL karena214percobaan koneksi global yang ditolak proxy belum diklasifikasikan; tidak ada request konteks halaman di luar origin atau proxy yang meneruskan koneksi tersebut. Jangan mengubah kegagalan itu menjadi PASS tanpa bukti klasifikasi. Reviewer UX menutup banner usang; reviewer UI menilai12PNG dan meminta nowrap per nominal pada ringkasan HP. Perbaikan nominal dan konsistensi judul Tambah/Ubah disiapkan untuk pemeriksaan delta berikutnya; ini belum hasil Beta.

Diagnostik `5f553a8` /47578173682 menemukan GET yang sebelumnya tidak dikenal: `clients2.google.com` path `/time/1/current`, muncul sebelum konteks aplikasi dibuat. Enam upaya proxy terlihat pada fase tanpa konteks dan tanpa HTTP aplikasi. Tujuh authority CONNECT lainnya cocok exact dengan signature layanan Chromium; Autofill/Optimization Guide/update baru terlihat sesudah konteks, sehingga tidak diklaim seluruhnya pre-context atau attribution exactChrome158NetLog. Seluruh upaya tetap403 tanpa DNS/forward. Classifier hanya boleh membedakan delapan signature method/authority/path yang terbukti; endpoint baru, request luar dari konteks aplikasi, WebSocket, atau error tetap fatal. Source primer: [Chromium Autofill](https://chromium.googlesource.com/chromium/src.git/+/b9ff62bb6ff2143fc168dff0e3392e4335de1b8a/components/autofill/core/browser/crowdsourcing/autofill_crowdsourcing_manager.cc), [Optimization Guide](https://chromium.googlesource.com/chromium/src/+/refs/heads/lkgr/components/optimization_guide/core/optimization_guide_features.cc), [pembaruan Chrome](https://support.google.com/chrome/a/answer/6350036). Job diagnostik tetap FAIL; pemeriksaan final menunggu classifier teruji dan review SRE.

UI reviewer memeriksa delta390terang/gelap5f553a8: nominal PPN tetap satu baris, totalRp350,00 konsisten, judulTambahPenawaran tetap setelah validasi, bannerusang hilang. Tidak ada P1/P2 visual baru pada delta; review12PNG548 tetap berlaku untuk bagian lain. Tidak ada perubahan perhitungan, SQL atau aturan aksi.

## Penutupan rilis aktual

Dua job exact6813b7f SUCCESS: [units47579159673](https://github.com/hadimulyautama/lajur/actions/runs/47579159673) dan [native/browser47579159662](https://github.com/hadimulyautama/lajur/actions/runs/47579159662). Hasil akhir46kasus inti,20pemeriksaan browser,120status berkorelasi tanpa mismatch,96tabel nonquote/nonauth identik, serta restore102tabel/274baris.209upaya layanan Chromium tetap403 tanpa DNS/forward dan nol unknown; bukan klaim nol aktivitas jaringan browser. Seluruh koneksi dan fixture dibersihkan.

Rollout pertama bridge dari cabang web gagal CREATE_CONTAINER karena root railway.json memilih Dockerfile web. Database lama tetap online; belum ada migrasi. Perbaikan terisolasi `release/postgres-quote43-des6`/dfe39e8 hanya mengganti root railway.json dengan bytes konfigurasi PG existing (juga identik bridge lama1e). Semua berkas lain identik681. MCP kini menolak railwayConfigFile yang deprecated; tidak memakai API tersembunyi untuk mengulangnya. Jangan arahkan layanan DB pada root konfigurasi web.

Web reader43/worker0 terverifikasi157berkas, DB bridge kompatibel199berkas, deployment lama berhenti, startup/TLS/skema42 dan dua binding Sistem sah. Operasi tunggal `c15a2da0d67f494895dff74dd126ffd4` menggunakan core50fab/renderaf97 yang sama, target deployment DB11474c87 dan binding Beta aktual. Backup/pemulihan98tabel/3sequence lulus; migrasi43 menambah tepat4tabel kosong,97tabel nonregistry lama dan3sequence tetap, lalu UNFROZEN. Backup dan restore karantina tetap privat di volume DB, tidak diekspor atau ditimpa ke sumber.

Setelah aktivasi, web681/157berkas/skema43/health200 serta ketiga flag Penawaran dan runner1 terverifikasi. Kedua Sistem memakai TLS verify-full, registry41/42 cocok dan antrean kosong tanpa verifier menjalankan tick/dispatch. Observer102tabel membuktikan hanya cache kesehatan yang berubah; seluruh definisi/ACL/registry/sequence/locale serta binding dan keamanan tetap. Empat heartbeat aktual melewati waktu baseline saat worker masih0. Verifier tidak menulis cache kesehatan. HTTPS health/login200 dan rute Penawaran signed-out401 lulus.

Sesi Chrome Beta yang sah memverifikasi daftar kosong → Tambah → kerangka sebelum data → pilihan formulir → Batal → daftar tetap kosong. Navigasi Tagihan/Jasa/Barang tetap tersedia. Tidak ada hosted POST/Simpan/Ubah/Hapus, pengubahan transaksi nyata, Kledo tulis, CI penuh atau integrasi. Safari/perangkat fisik/skala besar belum diuji. Rilis ini tidak mencakup Pemesanan/Pengiriman/Overview/Duplikat Penawaran. Rollback setelah43 wajib mempertahankan bridge DB dan web yang memahami43, tanpa menurunkan skema atau menimpa data baru.
