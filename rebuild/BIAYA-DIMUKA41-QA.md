# QA otomasi perusahaan — Biaya Dibayar di Muka41

Kode9024de46638caff529e0bf9dc02b259390d267e1 di atas Beta58/schema0040. QA terlingkup lulus; belum tayang pada checkpoint ini. Manifest aplikasi dan hash receipt privat tercatat pada bukti-otomasi-perusahaan41.json. Commit dokumentasi berikut mempertahankan runtime yang sama.

Jadwal BDM berjalan sebagai Sistem milik perusahaan. Pengguna manual saat ini tetap harus sah; pembuat historis dan pengalihan lama tidak ditulis ulang. Transaksi Berulang masih memakai jalur lama dan menjadi irisan berikut.

| Cakupan | Bukti |
|---|---|
| Unit final |311tes/33entrypoint selector resmi pada9024 PASS; bukan suite penuh. |
| SQL/otorisasi |SQL0041 exact: dua tenant, pembuat nonaktif/NOLOGIN, pembulatan, koreksi selesai, replay, 13denial/GUC/DML/SETROLE/core posting, periode, cooldown nyata lima menit, catch-up, dua worker dan empat interleaving Ubah/Hapus PASS. Lost ACK disimulasikan setelah COMMIT, bukan putus jaringan nyata. |
| Browser |e23d4c2:1366/390 terang/gelap, entry→pembuat off→Sistem→Ubah admin aktif→Sistem berikut→Hapus/Batal→Hapus net0 PASS. Audit koreksi dibuka melalui Dasar pengakuan, tanpa repost. |
| Delta UI |61ec05f: warning health baru tampil pada390, audit utuh; global bisnis identik, hanya POSTlogin. |
| Legacy40 |Handoff nyata A4.000→B4.000 dengan assignment→migrasi41→Sistem4.001+replay PASS. Satu versi/assignment, empat jurnal seimbang, total12.001minor. Histori manusia/roleOID/assignment dan perusahaan lain utuh. Profil dua admin satu perusahaan bukan bukti isolasi dua tenant/startup. |
| TLS/login |System kedua tenant verify-full, SAN/hostname/password/plain denial PASS; UI System401 dan sesi pembuat nonaktif401. |
| Migrasi/operator |Backup/restore95tabel+3seq+rawOID/ACL, proyeksi pengguna lama, golden metadata,98tabel sesudah41, unfreeze/observer/rescueNOOP PASS fixture. Bundel fixture tidak boleh dipakai pada Beta. |
| Pemulihan41 |Satu physicalbackup41, restore98/3/rawOID/ACL exact, stop/start child pg-start bridge1e7148 dengan PID/waktu baru, semua manusia off dan A/BNOLOGIN; AFTER==B dan SystemTLS tetap PASS. |
| Health legacy |9024 memperbaiki empat gate yang mensyaratkan LOGIN pegawai. Query strict dahulu; hanya setelah registry/interface/ACL/katalog/SHA41 exact, atom LOGIN A/B boleh berbeda. Identity/RLS/owner/capability/grant tetap. Native4gate+health200 PASS; badSHA,ACLdrift,relasi hilang,identityNOLOGIN menolak503 lalu pulih200 dengan metadata exact. |
| Review |PostgreSQL, AppSec, architecture, UI visual, UX dan QA browser melaporkan lingkup terpisah. |

SQL finansial tidak berubah setelah bukti tersebut. Delta9024 hanya pemeriksaan kesiapan empat modul; normal LOGIN memakai query semula tanpa tambahan query. Tiga berkas bridge database byte-identik dengan app dan diuji cold startup terpisah.

## Kegagalan yang dipertahankan

Mock login lama tidak mengenali SELECT beralias; diperbarui agar juga mensyaratkan manusia aktif. Tes sertifikat Mac memakai LibreSSL tanpa checkhost; kini memakai OpenSSL tersedia dan tetap memverifikasi hostname/kunci, tidak diskip. Health legacy503 merupakan cacat produk nyata yang diperbaiki9024.

Kegagalan port dinamis, selector scaffold tersembunyi, urutan mount, temporary-verifier pada final TLS dan umask direktori dipertahankan sebagai kesalahan harness. Tidak mengulang transaksi dengan hasil tidak jelas. Browser mencatat satu create, satu Ubah dan satu Hapus.

## Rilis/rollback dan batas

Promosi memerlukan remote targeted exact, reader41 dengan runnerBDM/Recurring/handoff0, drain, bridge pada volume Beta yang sama, operator backup/restore/migrasi41 bersegel pada deployment aktual, provisioning System, lalu aktivasi setelah tidak ada antrean lama yang belum diotorisasi. Reader pada schema40 wajib healthy sebelum migrasi; full health40 belum terbukti pada fixture SQL tanpa FastAPI dan menjadi gerbang nyata rollout.

Sesudah41, rollback minimum reader41+bridge dengan worker0; pertahankan actor, receipt dan histori. Tidak downgrade40 atau menimpa transaksi baru dengan backup.

Belum dibuktikan: transaksi hosted setelah login, timer daemon bulanan penuh, Safari/ponsel fisik, cooldownUI aktual, timing kerangka, kapasitas ribuan jadwal dan cloudPITR. Dispatcher TLS terkontrol, unit scheduler/fairness dan SQL konkurensi memiliki bukti terpisah. Tick async clone sengaja tidak dijalankan karena antrean legacy masih berisi.

P2 visual: panel status dapat dipadatkan; status/sisa tabel HP dapat dipermudah. Screenshot viewport membuktikan header normal, sehingga artefak full_page tidak diklaim bug.

Full CI NOT RUN; tetap memerlukan perintah eksplisit per-run. Tidak ada bypass required checks, transaksi nyata, Kledo, Flow atau layanan baru.
