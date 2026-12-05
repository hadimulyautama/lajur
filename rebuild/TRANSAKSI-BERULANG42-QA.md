# Bukti Transaksi Berulang milik perusahaan — schema0042

Status kandidat: **QA terarah lulus; menunggu penutupan lab dan promosi**. Kode yang diuji `89f93732cd1413cbc147729ca42c7342916aefa6`; baseline Beta #59 `279b192`/0041. Commit dokumentasi berikut mempertahankan manifest155 source yang sama. Kelulusan fixture bukan bukti deploy. Receipt dan SHA256 terstruktur: [bukti-berulang-perusahaan42.json](bukti-berulang-perusahaan42.json).

## Perilaku yang dihasilkan

Jadwal milik perusahaan dijalankan Sistem melalui API42, sealed map dan TLS41 existing. Tidak bergantung pada pembuat tetap aktif dan tidak membutuhkan pengalihan. Hak tindakan manual mengikuti pengguna saat ini. Mesin jurnal manual35 dan posting kanonis tetap dipakai; nomor peristiwa JUB tersimpan melalui wrapper37. Pelaksana Sistem, pembuat/editor manusia, dokumen/versi, ordinal, tanggal, perhitungan dan waktu tetap dapat ditelusuri. Endpoint personal36/clone37 ditutup. Tidak membuat tabel, role, password atau mesin jurnal kedua.

Startup memerlukan POSTING+manual+feature+runner yang konsisten; health menolak runneraktif/postingmati. UI menampilkan Sistem/perusahaan, alasan periode/akun dan cooldown WIB bersamaan dengan kesehatan worker. Hapus jadwal menghentikan kejadian berikutnya dan mempertahankan jurnal lama; Ubah/Hapus jurnal yang sudah terbentuk tetap melalui Jurnal Manual berjejak. Ini bukan kill-switch SQL universal bagi semua modul.

## Matriks bukti exact

| Lingkungan / lingkup | Hasil dan batas |
|---|---|
| 69 unit lokal terarah | PASS0fail/error/skip: memori, kalender/form/runner, kontrak42, otomasi41, lifecycle BDM, entry rendering/startup. Bukan database/browser/full CI. Source155 cocok manifest. |
| Native PG18.7 / System TLS | COMMIT deferred dan SETALLIMMEDIATE lulus dengan JUB seimbang; hipotesis AFTER-triggerprivilege tertutup tanpa grant tambahan. Replay key sama tidak menulis ulang. |
| Otoritas dan kegagalan | 22 penolakan: dua tenant, manual/API/DML/SETROLE, konteks dan ordinal/versi; sumber manual yang sudah diambil tidak diadopsi. Akun gagal tidak menghasilkan jurnal parsial. |
| Konkurensi | 7 skenario: dua worker key sama/berbeda, lostACK sintetis sesudah COMMIT teramati, dan empat urutan Ubah/Hapus manusia vs worker. Bukan injeksi gangguan jaringan. |
| Legacy | ManusiaC Rp1.000.000 → Cnonaktif/NOLOGIN → Sistem Rp1.000.000 → adminAubah → Sistem Rp1.200.000. Total Rp3.200.000; fakta/receipt lama utuh, key manusia lama tidak diadopsi. |
| Periode/cooldown | Gagal tanpa jurnal; tunggu deadline nyata5menit, catchup ordinaltertua satu JUB, replay raw98tabel/3sequence identik. UI HP baca sebelum deadline tanpa mutasi. |
| Regresi jurnal hasil Sistem | Rp1.000.000 → manusiaA Ubah Dr540.000+360.000/Cr900.000 → Hapus neto0. Empat JUB berjejak; receipt asal, root UI dan tenantB utuh. Ordinal1 tidak terbuka kembali; akhir inklusif dan nextnull terbukti. |
| Chromium1366/390 | Simpan/Ubah/Hapus/Batal tiap perangkat lewat entry aplikasi; setiap businessPOST tepat sekali303, audit Sistem/manusia dan tenant lulus. Tema terang/gelap dibaca. Harness HP dipulihkan memakai baseline yang diverifikasi, Save tidak diulang. |
| Installer resmi42 | Dryrollback/install/idempotentreplay lulus, rawSQL`fbfb04…`, renderedSQL`e065c961…`; 97tabel non-registry/3sequence identik, registry38→39 dan CATALOG41 tetap. |
| Rehearsal operator native terpisah | Backup/restore98tabel, rawOID/ACL, drain System TLS, freshreadonly, dua System ditolak dari DBrestorekarantina; migrasi dan UNFROZEN lulus. SIGKILL milik sendiri pulih, token asing tidak melepasfreeze. NOOP rescue tidak mengubah apa pun. |
| Capability dan restart | 27 fault metadata ditolak lalu rollback; inactiveNOLOGIN diterima. Signature mendeteksi perubahan connectionlimit walau tuple role/OID/aktor/perusahaan tetap. Cold bridge1e pada42/allhumanoff lulus, raw98/3 dan signature identik. |
| SRE health/cacheobserver akhir | ActualHTTPS200/allhumanoff/source89 lulus; cache0→4 (BDM2+JUB2), raw96bisnis/registry/3sequence/metadata/signature tetap. AppSec menerima sumberff2 dan receiptb05. Cache dipanaskan eksplisit lewat helperidentitas, worker0; bukan bukti heartbeat daemon. Aktivasi Beta harus membuktikan worker nyata tersendiri. |
| Beta source41 baca-saja | Target87a3/bridge1e,98tabel/registry38, sumber dan leastprivilege siap, antrean aktif BDM0/JUB0. Namespace42 belum ada; tidak ada penulisan finansial. |

## Review independen dan kepemilikan

Root satu pemilik implementasi/rilis. `accounting_recurring42` menerima oracle, actualSQL dan addendum koreksi jurnal; `postgres_prepaid56` menjalankan SQL native dan manual-output addendum; `qa_browser_company59` menjalankan entry/edit/delete/cancel HP/desktop. `sre_company41_operator` satu penulis operator/rehearsal, terpisah dari QA browser dan pemilik deploy. `appsec_recurring42_operator` meninjau sumber dan receipt27caps; delta checker akhir diterima sumber/evidencenya; receipt offlinea6 lama tidak diklaim sebagai uji negatif runtimeff2. `ui_visual_recurring42` menilai9gambar, tanpa P0/P1. Review architecture/UX source sebelumnya selesai dan temuan POSTING/cooldown ditutup. AppSec lama `appsec_recovery58` hanya bukti sumber, bukan instance yang dipindah.

Frontend/backend tidak ditugaskan sebagai agent terpisah pada irisan42; implementasi oleh root dan peninjauan domain/arsitektur/QA di atas. Finance/HPP, pajak dan ahli stack tidak ditugaskan ulang karena rumus biaya/pajak dan stack tidak berubah. Jangan menyebut peran yang tidak berjalan sebagai aktif.

## Temuan UI dan batas yang tetap jujur

P2listHP: status panjang membuat baris tinggi dan kolom memerlukan scrollhorizontal; P3desktop: nomor/tanggal terbungkus. Keduanya backlog terpisah; konfirmasiHapusHP, form/fokus/dampak dan audit terlihat jelas pada bukti. Rasio kontras, keyboard menyeluruh, Safari/perangkat fisik dan waktu kerangka belum diukur. Tidak mengklaim parity penuh.

Systemdispatch diuji lewat TLS dan SQL nyata pada fixture, bukan timerdaemon tanpa pengawasan, transisi tengah malam atau transaksi Beta. Koreksi manual saat periode sumber terkunci/lintas periode tidak diulang42; kontrak source tetap. Regresi BDM membuktikan fakta/readiness bersama tetap, bukan mengulang seluruh kasus finansial BDM. Kesalahan harness, receipt HOLD lama dan log gagal disimpan dengan penjelasan; tidak dianggap kegagalan aplikasi yang masih terbuka atau dihapus dari bukti.

## Promosi dan rollback

FullCI **NOT RUN**, hanya atas perintah eksplisit per-run. Workflow penuh428957709 disabled_manually, targeted430403605 PR-only aktif; branchbase protectedfalse dengan requiredchecks kosong pada readback. Tidak ada skip/bypass. Remotecheck harus exact head final sesudah push/PR; hasil dicatat pada receipt promosi.

Rilis hanya Beta accounting existing: reader42UI0/dua worker0, drain readerlama, backup/pemulihan resmi, migrasi42, observer97nonregistry+3sequence/metadata; lalu aktivasi, heartbeat worker nyata, dan observer pascaaktivasi yang hanya mengizinkan cache health berubah (96tabel bisnis lain tetap). Jangan mengasumsikan cache BDM sudah ada; activeCompany×{prepaid41,recurring41} boleh diisi/disegarkan, key lain harus rawidentik. Queue dibaca ulang sebelum aktivasi; tidak catchup antrean nyata lama tanpa gerbang aman. Sealed map existing tidak dirotasi dan DBsourcebridge1e dipertahankan hanya sesudah bukti kompatibilitas.

Rollback minimum reader42 dengan dua worker0; tidak downgrade schema/history ke41 atau restore di atas source. Respons migrasi tidak pasti harus diperiksa melalui intent, registry, snapshot dan lease sebelum tindakan baru. Final SHA/Railway/runtime/flags/HTTPS/worker disimpan pada receipt rilis, bukan diasumsikan dari fixture.

Tiga aturan kerja tetap sudah ada di STANDAR-OTOMASI-DAN-AUDIT.md bagian Ketuntasan fase dan kelanjutan (61/63/65); tidak digandakan. Lab a3 idle, browser/app fixture ditutup. Clone rehearsal milik SRE sampai signoff/lease dikembalikan; jangan reset TMPFS atau menyentuh tab/proses pengguna. Tidak ada CI penuh, transaksi asli, Kledo, Flow atau infrastruktur baru.
