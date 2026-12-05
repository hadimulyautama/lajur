# Transaksi Berulang milik perusahaan — irisan42

Baseline Beta #59:279b192ac9ff850ee35e7fec5dd356961b40409a / schema0041. Satu pemilik implementasi root; worktree terpisah lajur-berulang-perusahaan60-des5. Ini kelanjutan kontrak36, bukan mesin jurnal baru. Aturan kalender, validasi, Ubah/Hapus, cutoff dan source numbering36/37 tetap. Bagian36 yang mengikat worker pada pembuat/editor digantikan kontrak ini.

## Kepemilikan dan audit

Jadwal milik perusahaan. Sistem perusahaan41 memilih serta menjalankan ordinal tertua yang belum sukses. Pembuat/editor tidak perlu tetap aktif atau LOGIN, tidak ada pengalihan. API42 hanya menerima akar, versi, ordinal dan requestkey; nilai/baris/tanggal berasal dari template di bawah lock. Identitas Sistem/secretmap/registry41 dipakai ulang, tanpa provisioning atau password baru. Manusia tetap wajib mempunyai hak saat melakukan Simpan/Ubah/Hapus template atau koreksi jurnal manual.

Snapshot42 memuat template/versi/sumber/kalender/baris, pembuat versi historis serta actor Sistem aktual, asal otomatis, mesin42 dan waktu receipt. Receipt manusia lama tidak ditulis ulang. Hapus jadwal menghentikan masa depan, tidak membalik jurnal. Koreksi/hapus jurnal kejadian tetap melalui manual35 dan tidak membuka ulang ordinal atau mengubah template. Nomor jadwal JUB, nomor dokumen manual JU, dan nomor jurnal kanonis37 dipertahankan sebagai objek berbeda; source jurnal otomatis tetap JUB.

Satu sukses per perusahaan+akar+ordinal melintasi versi. Replay/konkurensi tidak melompati kejadian. Due-date server Asia/Jakarta, backoff gagal5menit per versi/ordinal, lock otoritas771 dan lock manual35 per perusahaan tetap. Periode tertahan tidak dipindah atau dilompati.

## UI dan operasi

Satu Simpan menyimpan template, belum mengklaim posting. Daftar/detail menyatakan status Sistem, worker stale/gangguan, alasan kegagalan dan batas coba ulang WIB, termasuk saat health stale3menit bertumpang tindih cooldown5menit. Bukti jurnal hanya receipt berhasil yang commit, bukan health cache. Audit versi tetap manusia; audit otomatis menampilkan Sistem, dasar template/versi, tanggal/ordinal, perhitungan dan waktu. Batal GET tidak menulis. Kerangka/filter tetap dikirim sebelum pembacaan data. Tidak menambah menu/pengalihan pegawai.

Kontrak42 menambah prasyarat LAJUR_POSTING_ENABLED=1 bersama feature/runner/manual agar task dimulai. Health menolak runner aktif tanpa posting. Ini kontrol proses, bukan pencabutan privilege SQL atau pembatalan transaksi berjalan: pemadaman memakai runner0 dan drain/restart. Guard manual web lama belum universal; tidak diklaim selesai dan dicatat sebagai backlog terpisah.

Selector System dipakai bersama dari jadwal_runner; BDM mempertahankan alias kompatibilitas. Cache memakai mesin existing recurring41. Gate42 mem-pin API42 serta perubahan katalog36/37, tanpa mengubah persistent CATALOG41 dan tanpa melonggarkan pin historis. Native hash/coldstart dan health global dengan semua pegawai nonaktif wajib dibuktikan.

## Oracle akuntansi independen — belum dieksekusi untuk42

Versi1 mulai31Januari bulanan akhir31Maret: Dr Beban A60.000.000minor + Dr Beban B40.000.000 / Cr Utang100.000.000 (Rp1juta). Januari sukses manusia legacy. Nonaktifkan pembuat: Februari28 ordinal2 tetap Rp1juta oleh Sistem, histori Januari identik. Admin lain ubah template untuk Maret menjadi Rp720.000+480.000/CrRp1,2juta. Total Jan–Mar debit=kredit Rp3,2juta. Retry/race Februari tidak menambah jumlah. Akhir inklusif menghentikan April.

LockedFeb menahan Feb dan Mar; tidak ada draf/jurnal parsial. Hapus template setelahJan mempertahankanRp1juta. Koreksi jurnalJanRp1juta→Rp900ribu oleh admin memberi net900ribu; ordinal1 tetap sukses, nexttemplateRp1juta. Periode sumber terkunci menolak koreksi/hapus meski tanggal pengganti terbuka. Batal/tenantlain/tindakanmanual tanpa hak tidak menulis.

## Gerbang yang harus ditutup

Unit/entry rendering ringan; nativePG actualSystemLOGIN+COMMIT deferred/immediate (bukan asumsi privilege trigger); ACL negatif System vs manualwriter/helper/DML/manusia vsAPI42; legacy receipt/creatoroff/editadmin; requestintent/staleversion/ordinal/sourcepreemption; retry/unknowncommit/raceUbah/Hapus; closedperiod/backoff/fairness; penomoranJUB; dua tenant; BDM regresi dan globalhealth/startup; browser1366/390keyboard/Batal/Ubah/Hapus; backup/restore98tabel3sequence dan reader rollback.

Installer42 harus menolak footprint parsial atau pin belum direview. Pin katalog42/36/37 telah diukur native. Installer resmi dry rollback, install, dan replay lulus pada fixture98/3 dengan97tabel non-registry utuh; kesiapan rilis tetap menunggu COMMIT Sistem, QA perilaku, browser dan pemulihan. Migrasi mengubah fungsi/registry saja, tidak menulis saldo/jurnal/template/receipt lama. Minimum rollback setelahreceipt42 ialah reader42 dengan runner0; reader41 tidak kompatibel status/audit baru. Tidak downgrade histori. Rollout:reader42flagsoff→drain→backup/restore→migrasi42→readback→aktivasi hanya sesudah due-queue lama diperiksa aman. Tidak catch-up antrean Beta lama tanpa gate; tidak fullCI.

## Koordinasi dan aturan tetap

SLOT-RELEASE59.json105fa3c8… membuktikan tidak ada QA/migrasi/worker59 aktif, client0. PGchildclone1a dihentikan, PID1/tmpfs disimpan; tiga lab lain idle. Slotberat dilepas kePadiFlow; source/review/unitringan42 boleh berjalan, fixture/restore/browser baru belum dimulai selama koordinasi slot belum selesai. Tidak menutup proses/tab pengguna.

Tiga aturan kerja sudah ada, tidak diduplikasi: STANDAR-OTOMASI-DAN-AUDIT.md bagian Ketuntasan fase dan kelanjutan (baris61/63/65): sampai tes/push/deploy/exactlive, atasi hambatan berwenang tanpa konfirmasi rutin, dan checkpoint/resume tanpa duplikasi ketika offline. FullCI hanya perintah eksplisit; persetujuan wajib platform tetap ditaati.

Status: implementasi draft lokal, BUKAN tayang atau QA database selesai. Beta #59 tidak diubah.
