# Kontrak irisan Transaksi Berulang36

Baseline live47:0564077/schema0035. Satu pemilik implementasi root, worktree terisolasi. Bukan Biaya Dibayar di Muka. Tidak mengulang rilis47 atau memindahkan instance reviewer lama.

## Referensi existing dan batas parity

Registri Kledo dan suplemen lokal4Desember tetap kanonis. Daftar Transaksi Berulang memuat Nomor/Referensi/Ulang Setiap/Transaksi Berikutnya/Tanggal Selesai/Total. FAQ resmi https://kledo.com/detail-faq/cara-membuat-transaksi-jurnal-umum-berulang/ menjelaskan membuat jurnal, mengatur pengulangan lalu satu Simpan. Detail cadence/anchor tidak terlihat pada form kosong akun tanpa Save; tidak dicoba menulis di Kledo. Aturan kalender di bawah merupakan kontrak Lajur yang akan dijelaskan dan diuji, bukan klaim perilaku Kledo sudah diverifikasi.

Irisan pertama bulanan, interval1–12bulan, template akun/deskripsi/debit/kredit2–50baris dan referensi yang sama dengan Jurnal Umum. Tanggal mulai hari ini atau sesudahnya untuk jadwal baru. Tanggal selesai inklusif atau tanpa tanggal selesai yang dipilih eksplisit. Harian/mingguan dan preset tahunan, tag/lampiran/impor/cetak dan amortisasi prepaid belum termasuk; UI tidak menampilkan opsi belum tersedia.

## Kalender dan perubahan

Tanggal patokan tetap tanggal awal.31Januari→akhirFebruari→31Maret, tidak bergeser permanen ke28. Tanggal selesai inklusif; sesudah kejadian terakhir tidak ada next run. Tanpa akhir tetap memiliki next date sampai Hapus; melampaui batas tanggal database berhenti dengan alasan, tidak overflow.
Sesudah ada percobaan pelaksanaan apa pun (termasuk gagal), tanggal mulai dan interval dikunci pada jadwal itu; Ubah dapat mengganti referensi/baris dan tanggal selesai untuk kejadian berikutnya. Mengganti ritme setelah berjalan belum termasuk; UI menjelaskan Hapus jadwal lalu buat jadwal baru tanpa mengubah jurnal lama. Akhir tidak boleh mendahului pelaksanaan terakhir. Sebelum percobaan pertama, perubahan tanggal/interval eksplisit diperbolehkan dan dicatat. Jika kejadian gagal masih menjadi next due, akhir tidak boleh dimundurkan sebelum kejadian itu; perbaiki penyebab atau Hapus jadwal eksplisit. Hapus menandai penghentian, bukan sukses atau pergeseran ordinal.
Hapus jadwal append-only menghentikan kejadian selanjutnya. Simpan/Ubah/Hapus memeriksa revisi, kunci request dan perusahaan. Batal/navigasi tidak menulis.

## Pelaksanaan dan reuse

Simpan jadwal hanya menyimpan template, tidak menyatakan jurnal sudah dibuat. Form/detail menjelaskan pembentukan otomatis saat jatuh tempo, dan menampilkan status/riwayat. Tidak ada langkah manual wajib untuk membuat setiap kejadian.
Runner logis di web existing, polling terbatas, tidak membuat layanan/cron/infra baru atau memblokir event loop. Flag baru0 saat reader/migrasi,1 sesudah gate siap; tidak ada jadwal actual dibuat selama QA/deploy.
Identitas worker menggunakan role perusahaan yang sudah ada, bukan superuser/schemaowner. Selector identity hanya mengembalikan ID/jadwal/prinsipal yang diperlukan; tiap eksekusi revalidasi pengguna aktif, membershipadmin dan perusahaan. Tidak berbagi koneksi/konteks antarperusahaan.
Writer36 memakai posting manual35/balik canonical yang sudah ada. Satu kejadian ditentukan akarjadwal+ordinal tetap; due-date dan versi merupakan snapshot dan mempunyai satu akar jurnal manual. Kunci/id canonical deterministik, nomor jurnal diterbitkan oleh mesin35. Pre-existing manual root/key tanpa receipt36 ditolak, tidak diadopsi.
Kesuksesan dan relasi jadwal→jurnal dicatat dalam transaksi yang sama. Kejadian yang jurnalnya diubah/dihapus kemudian tetap sudah dilaksanakan dan tidak dibuat ulang otomatis. Detail jurnal menjelaskan sumber jadwal dan bahwa koreksi jurnal tidak mengubah template masa depan.
Gunakan lock otoritas bersama771 dan urutan lock perusahaan manual35 yang sama untuk serialisasi cancel/edit/run/nomor tanpa deadlock lintas mesin. Satu pemenang per ordinal, replay key lama mengembalikan hasil lama, snapshot versi saat eksekusi tersimpan.

## Kegagalan, audit dan periode

Tidak pernah menggeser tanggal ke periode terbuka, melewati kejadian gagal atau melonggarkan akun/peran. Periode terkunci/tidak ada atau akun nonaktif memblokir kejadian itu. Jurnal/draf parsial rollback; percobaan gagal direkam terpisah sebagai audit tanpa jurnal. Retry terbatas dengan backoff sehingga jadwal gagal tidak membuat jadwal lain kelaparan.
Jadwal/versi dan riwayat pelaksanaan append-only, tenant RLS dipaksa dan role aplikasi tidak dapat DML langsung. Metadata bukan saldo; laporan selalu membaca jurnal canonical. Audit bruto bertambah saat koreksi; saldo neto yang direkonsiliasi.
Jurnal manual yang dibuat dari template boleh dikoreksi/hapus melalui mekanisme35 yang sama, dengan tautan asal. Tidak ada pembayaran/cashtransfer sesungguhnya atau konektor eksternal.

## Penerimaan sintetis

Kalender anchor31, Februari kabisat, interval12, akhir inklusif, selesai/no-next-run dan tanpa akhir; due vs future; tidak backdatejadwal baru. Save template tidak membuat jurnal, runner terkendali membentuk satu jurnal seimbang; retry/race satu kejadian satu jurnal; sourcekeycollision menolak.
Ubah template hanya kejadian berikutnya, Hapus vs worker bersamaan terurut, jurnal lama tetap; Ubah/Hapus jurnal kejadian tidak memunculkan kejadian ulang. Akun salah/periode terkunci/revoke tidak menulis jurnal/draf parsial; backoff tidak starvation; role/tenantB tetap.
Entry/Ubah/Hapus/Batal, daftar/detail/histori, kosong/loading/gagal, unknown-save recovery, HP390/desktop1366/NoJS dan fungsi sharedmanual35 diregresi terarah. Tidak menjadwalkan OS/Railway/ChatGPT atau menjalankan worker nyata pada QA; fungsi tick dipanggil terkendali di fixture saja.
Migrasi36 additive, kompatibilitas reader35/36, backup/restore dan rollback kode sesuai gate resmi. Full CI tidak dijalankan tanpa perintah. Operator memakai preflight Docker berbatas waktu (stats hanya untuk ID aktif), bukan pola lama yang macet pada nol container.

Status: kandidat implementasi belum tayang; lihat receipt/checkpoint untuk cakupan QA terkini.

## Penegasan review4Desember

Cutoff memakai tanggal server Asia/Jakarta. Hanya ordinal tertunda tertua; jurnal selalu bertanggal due-date asal, bukan tanggal tick. Satu tick paling banyak10kejadian dari jadwal berbeda, dengan batas kerja20detik dan satu koneksi perusahaan pada suatu waktu; query/lock/network dibatasi. Jadwal gagal dibackoff maksimal5menit berdasarkan audit terakhir untuk ordinal/versi yang sama sehingga jadwal lain tetap berjalan. Versi baru yang sah mereset backoff; membuka periode/mengaktifkan akun/hak membuatnya eligible lagi paling lambat setelah backoff. Tidak memajukan tanggal/ordinal.

Penanggung jawab ialah pengguna+prinsipal versi terakhir yang mengotorisasi Simpan. Pencabutan akses menjeda, tidak memilih admin lain. Admin lain dapat Ubah sebagai reotorisasi eksplisit yang terlihat di dampak/audit, bukan fallback worker.

Flag UI dan RUNNER terpisah; worker hanya hidup jika keduanya1 serta schema siap. Fixture secara eksplisit memaksa RUNNER0 meskipun flags lain diaktifkan oleh harness; tidak ada background polling pada QA. Tick dipanggil sinkron terkendali pada fixture. Shutdown menahan dispatch baru, menuntaskan/rollback pekerjaan terbatas dan mengandalkan receipt unik jika koneksi terputus. Tidak ada hook produksi yang menerima clock atau memaksa posting masa depan.

Review kontrak akuntansi/QA baca-saja selesai terlingkup, bukan bukti eksekusi DB/browser. Kalender10uji PASS; writer, worker dan UI kini diimplementasikan sebagai kandidat, belum tayang.

## Gate skema dan rollback

FK pelaksanaan36 menuju jurnal_manual35 menambah trigger RI masuk pada tabel35. Karena gate35 mem-pin trigger ini, reader36 menggunakan successor pin ketat untuk metadata35 sesudah36 (bukan mengabaikan FK). Sebelum36 tetap memerlukan pin35 asli. Sesudah migrasi, minimum rollback adalah reader36 dengan flag UI/RUNNER0; reader35 lama akan menolak metadata baru dan tidak dipakai rollback. Writer35, angka, serta ACL lama tidak diubah. Backup sebelum36 mempunyai86tabel/3sequence, sesudah36 ada88tabel dan registry32→33; seluruh85tabel lama non-registry dan3sequence harus identik.

Worker identity hanya membaca prinsipal login yang sudah diizinkan, lalu due/eksekusi dibaca pada koneksi role perusahaan/penanggung jawab sendiri. Tidak ada selector jadwal lintas perusahaan, BYPASSRLS, schemaowner login atau grant identity pada tabel jadwal.

Pelaksanaan publik membawa expected_version dan expected_ordinal dari hasil selector selain requestkey. Setelah lock, versi/ordinal yang sudah berubah ditolak tanpa memajukan kejadian lain. Retry key lama wajib cocok versi/ordinal/aktor yang sama. Dua dispatch ordinal1 dengan key berbeda tidak boleh menjalankan ordinal2.

Kunci/root canonical deterministik memasukkan perusahaan+akarjadwal+ordinal. Benturan source dicatat sebagai percobaan gagal identitas tanpa mengadopsi atau mengubah jurnal, dengan backoff/fairness yang sama. Oracle10collision+1valid wajib membuktikan jadwal sah tidak kelaparan. Setiap kejadian commit terpisah; waktu lock/statement memakai sisa budget, dan dispatch baru tidak dibuka jika sisa tidak cukup untuk koneksi/posting/commit.


## Bukti kandidat4Desember (belum rilis)
PostgreSQL18.7 native sintetis, bukan Beta: CORE12 dan DELTA10 kasus lulus. Save template nol GL; satu kejadian/replay/race; identitas lintas tenant;10collision+1valid; akun/periode gagal tanpa parsial; otorisasi ulang eksplisit; Jan31/Feb28/Mar31 dengan snapshot1000/2000/2000; koreksi lalu hapus jurnal Januari neto0, kejadian tidak dibuat ulang. Perubahan periode/akun pengujian sudah dipulihkan. Tick async dipanggil terkendali:3jadwal tepat sekali, tick ulang0, stop0, sisa koneksi0. Timer/lifespan worker tidak dinyalakan di QA.
Browser Chromium desktop1366, HP390 dan HP390NoJS:16pemeriksaan entry/Simpan/Ubah/Hapus/Batal/histori/tenant lulus; delta visual/keyboard checkbox22px, picker akhir disabled dan Batal lulus di dua ukuran. Harness awal gagal locator pra-Simpan, tidak ada transaksi diulang; receipt terpisah. Review akuntansi/QA baca-saja menemukan preview field ganda dan reotorisasi kurang jelas; diperbaiki dengan kontrol bernama tunggal, ordinalberikutnya dan identitas sebelum/sesudah serta aktor riwayat.
Batas belum ditutup saat catatan ini: race cancel/edit/run, revoke runtime, recovery browser, finalinstaller/restore, review final dan gerbang push/deploy. WebKit belum diuji. Full CI tidak dijalankan. Tidak ada transaksi hosted.


## Penutupan delta review (sebelum promosi)
Cancel/edit versus run dan revokasi membership sintetis lulus; membership dipulihkan. Rehearsal operator36 lulus7,507detik:86tabel/3sequence, restore terpisah identik dan dikarantina,85tabel non-registry lama tetap, registry32→33,2tabel baru kosong, installer idempoten, rescue/sourceunfreeze. Label backup-summary.tables=85 adalah label warisan; guard/snapshot aktual86total/85non-registry. Bundle frozen tidak diubah; review independen24hash, satu-satunya delta core expected85→86.
Reader36 FLAGS0 sehat pada schema35 dan36; minimumrollback reader36 FLAGS0, tanpa downgrade schema.
Review UIvisual PASS terlingkup; UX menemukan stale-failurecopy dan transportBack. Copy kini membedakan versi. Penanda transport hanya6identitas di sessionStorage, tanpa nominal/baris/CSRF/sessiontoken, terikat aktor/perusahaan/modul/root/kind, tanpa POSTotomatis. HTTP303committed→abort→Back→GETstatus lulus tanpa duplicate. Dua harness awal berhenti sebelum Save (readback0), satu target berikut sudahcommitted dan tidak diulang; regresi final memakai target terpisah. Exception sebelum/sesudahcommit juga lulus melalui keytetap.
NormalSave/Ubah/Hapus jadwal dan jurnal manual regresi lulus, penanda dibersihkan saat detail diketahui, jurnal manual neto0. Delapan cek scope browser GET-only lulus. Tidak ada timerQA/hook produksi. Safari/WebKitfungsional serta transaksi hosted belum diuji. Penanda tab membantu permintaan terakhir pada konteks sah; jurnal kanonis/otorisasi server tetap menentukan hasil.
