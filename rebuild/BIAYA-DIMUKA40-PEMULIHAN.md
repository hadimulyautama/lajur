# Pemulihan penanggung jawab Biaya Dibayar di Muka — kontrak irisan 58

Status 5 Desember 2026: review ringan selesai; belum implementasi aplikasi, migrasi, uji runtime, push atau deploy. Baseline aktif adalah PR #57, commit `c9604492a1312e89ac38ac722ad3cdff28f49034`, schema 0039, Railway `731db56d-0b6d-4e22-8f8d-c7d4ec506849` SUCCESS. Nomor schema 0040 di dokumen ini adalah rencana, belum terpasang.

Pemilik implementasi tetap root. Worktree terpisah `lajur-penanggung-jawab-prepaid58-des5`, cabang `fitur/penanggung-jawab-biaya-dimuka-des5`, dibuat dari baseline aktif. Worktree rilis 57 tetap bersih dan tidak ditimpa. Registri fitur existing tetap menjadi baseline; ini tambahan untuk Biaya Dibayar di Muka yang diminta pengguna, bukan peta Kledo baru.

## Temuan sumber yang sudah diverifikasi

Penanggung jawab sekarang sama dengan actor versi finansial. Ikatan tersebut dipakai oleh koreksi (`0039` baris 35 dan 109), worker (198), antrean (247), status (265–268), validator receipt/snapshot (307–309), dan `biaya_dimuka_web.hold`. Mengubah antrean saja akan membuat pengakuan berikutnya ditolak atau menghasilkan provenance yang tidak konsisten.

`jadwal_runner.py` memakai koneksi baru per principal, lalu memvalidasi kembali saat dispatch. Pemilihan antrean bukan otorisasi. `db.role_password` hanya menerima konfigurasi kredensial server untuk principal yang tersedia; membership admin saja belum membuktikan transport worker dapat menghubunginya.

`0001_draf.sql` melindungi perubahan pengguna, perusahaan, membership dan principal dengan authority lock 771. Lock itu tidak otomatis melindungi `ALTER ROLE` oleh admin database di luar jalur provisioning. `konteks()` sekarang juga tidak memeriksa seluruh atribut LOGIN/superuser/BYPASS; pemeriksaan target/worker tidak boleh mengandalkannya sendirian.

Mesin `balik_jurnal_berjejak` memeriksa tenant dan tanggal asal, membuat draf oleh actor pelaksana sekarang, lalu memakai `posting_draf`. Mesin tersebut dapat tetap dipakai untuk koreksi finansial terpisah; tindakan pengalihan sendiri tidak memanggilnya.

## Kontrak administratif

Pengalihan memulihkan jadwal yang masih mempunyai kejadian berikut dan penanggung jawab efektif lama sudah tidak sah. Pelaksana adalah admin aktif yang mempunyai principal sah pada perusahaan yang sama. Tidak ada jalur darurat lintas perusahaan atau penggunaan identity sebagai pelaksana.

Target adalah principal existing yang terkait dengan pengguna/admin aktif pada perusahaan itu, OID tepat, LOGIN, bukan superuser atau BYPASSRLS, serta mempunyai USAGE/CONNECT dan hak registry/due/run yang diperlukan. Server membatasi pilihan pada konfigurasi transport yang tersedia dan memeriksanya kembali ketika POST. Konfigurasi tersedia tidak sama dengan bukti password masih valid; kegagalan autentikasi tetap fail-closed tanpa fallback. Tidak membuat pengguna, role, grant atau kredensial Beta baru untuk mengisi picker.

Dokumen dihapus, jadwal selesai, owner lama masih sah, atau perusahaan tidak aktif ditahan. Tidak ada pemulihan historis yang menghidupkan kembali jadwal selesai. Jika tidak ada target sah, alasan tampil jelas; jangan menciptakan tautan pengelolaan akses yang belum ada.

Pengalihan tidak mengubah versi finansial, pembayaran, jurnal, draf, nomor, akun, nominal, tanggal, himpunan pengakuan efektif, ordinal berikut, failure receipt atau cooldown. Kejadian tertua yang tertahan tetap menjadi kejadian berikut. Pengalihan tidak membuka periode dan tidak menjamin worker langsung berhasil.

## Model yang direkomendasikan

Tambahkan fakta assignment append-only yang terikat perusahaan, akar dan versi finansial aktif. Simpan revisi/pendahulu assignment, versi finansial/basis yang diharapkan, snapshot owner lama dan baru dengan OID, actor pengalih, request, alasan dan waktu. Jangan mengikat fakta sejarah melalui FK ke role/principal yang bisa dicabut; validasi authority saat operasi. FK tenant/root/versi tetap diperlukan.

Owner efektif adalah assignment terakhir pada versi finansial aktif; bila belum ada assignment, gunakan actor versi tersebut untuk mempertahankan perilaku 39. Receipt pengakuan baru mengikat assignment/generasi yang mengotorisasi pelaksanaannya. Receipt, snapshot dan actor jurnal lama tidak ditulis ulang. Pemilik efektif dan pencatat historis harus dibedakan di UI.

Koreksi finansial berikutnya oleh owner efektif yang sah dapat membentuk versi baru dengan actor pelaksana baru tersebut; fallback owner versi baru tetap actor itu. Guard koreksi 39 harus disesuaikan melalui rantai assignment sah. Koreksi tidak boleh dipakai untuk pengalihan terselubung oleh admin lain. Jika integrasi ini belum terbukti, aksi finansial sesudah alih harus HOLD dengan alasan eksplisit; jangan menampilkan aksi yang pasti gagal di SQL.

Handoff, worker, koreksi dan pencabutan otoritas aplikasi memakai urutan lock yang konsisten: shared authority 771, lalu root 38. Recheck perusahaan, pelaksana, target exact OID, owner lama masih tidak sah, versi finansial dan generasi assignment di bawah lock. Dua pengalihan dari basis sama hanya memiliki satu pemenang.

Pratinjau mengikat versi finansial, generasi assignment, target, alasan, actor/perusahaan dan basis pengakuan/kejadian berikut. Basis UUID pengakuan saja tidak cukup: kasus A→B→A dapat mempertahankan tuple owner dan basis yang sama namun generasinya sudah berubah. Transport worker harus membawa generasi dari seleksi ke dispatch; jangan otomatis mengganti tiket lama dengan generasi terbaru.

Identitas jurnal/pengakuan kanonis tetap berbasis versi finansial dan ordinal; owner tidak ditambahkan ke kunci deterministik. Replay pengalihan dengan request dan isi tepat mengembalikan receipt lama, tanpa membuat assignment lagi atau mengembalikan owner lama. Status mutakhir tetap dibaca setelahnya. Request yang sama dengan isi/target/basis berbeda ditolak. Membership yang sudah dicabut tetap tidak boleh membaca/menulis melalui konteks lama.

## Alur UI

Dari detail berstatus Akses dijeda, buka aksi terpisah **Alihkan penanggung jawab**. Tidak ada sidebar baru. Tampilkan owner jadwal sekarang dan alasan aksesnya tidak aktif; pilih satu target yang sah dan isi alasan tanpa pilihan otomatis.

Ringkasan sebelum satu **Simpan pengalihan** menampilkan owner lama→baru, perusahaan, alasan, nilai total, beban diakui, sisa aset dan versi finansial yang tetap, serta ordinal/tanggal berikut yang tetap. Jelaskan bahwa tidak ada jurnal baru akibat pengalihan dan tidak ada bulan yang dilewati. Pengakuan jatuh tempo dapat diproses kemudian sesuai hak, akun, periode dan runner.

Batal/navigasi tidak menulis. Target/status berubah sejak preview ditolak tanpa pengalihan sebagian dan input yang masih sah dipertahankan. Hasil COMMIT tak pasti mengunci formulir, menampilkan pemeriksaan hasil dan mengizinkan retry identik; tidak ada POST otomatis atau key baru. Setelah COMMIT, detail menampilkan owner baru dan histori pengalihan dengan pelaksana, dari–ke, alasan dan waktu.

## Oracle akuntansi independen

Pembayaran 10 Januari Rp120,01 = 12.001 minor, tiga pengakuan mulai 15 Januari. Jadwal 4.000; 4.000; 4.001 minor. Bank di bawah adalah saldo kredit negatif, aset/beban adalah debit positif.

| Posisi sebelum pengalihan | Bank | Aset | Beban | Kejadian berikut |
|---|---:|---:|---:|---|
| Belum ada pengakuan | -12.001 | 12.001 | 0 | 1, 15 Januari |
| Percobaan pertama gagal | -12.001 | 12.001 | 0 | Tetap 1, 15 Januari |
| Satu pengakuan | -12.001 | 8.001 | 4.000 | 2, 15 Februari |
| Dua pengakuan | -12.001 | 4.001 | 8.000 | 3, 15 Maret |
| Selesai | -12.001 | 0 | 12.001 | Tidak ada; pengalihan HOLD |
| Dihapus secara sah | 0 | 0 | 0 | Tidak ada; pengalihan HOLD |

Seluruh angka, ID jurnal, nomor, cutoff, failure/cooldown dan basis harus identik tepat sebelum/sesudah tindakan alih. Setelah satu pengakuan, tick oleh owner baru hanya membukukan ordinal 2 sebesar 4.000; actor ordinal 1 tetap lama. Sampai 14 Januari beban 0, 15 Januari 4.000, 15 Februari 8.000 dan 15 Maret 12.001; pengalihan administratif 1 Februari tidak mengubah cutoff itu.

Koreksi finansial terpisah setelah satu pengakuan menjadi 10.001 minor menghasilkan 3.333; 3.333; 3.335, saldo bank -10.001/aset 6.668/beban 3.333. Tick berikut menghasilkan aset 3.335/beban 6.666. Hapus sesudah pengalihan, jika didukung dan periode sah, menetralkan semuanya melalui kontrak 39, bukan melalui assignment.

## QA yang harus dijalankan kemudian

- Pengalihan sah: satu receipt audit, nol delta pembayaran/draf/jurnal/GL/nomor; pencatat lama tetap.
- Membership nonaktif, admin→viewer, pengguna nonaktif, perusahaan nonaktif; koneksi existing dan baru. Pisahkan atribusi dari privilege.
- Target salah tenant, viewer/nonaktif, tanpa principal/transport, OID salah, role tidak layak atau tanpa hak runner: tolak tanpa kebocoran data atau perubahan.
- Pelaksana lama yang sudah dicabut, viewer, identity dan tenant lain tidak dapat mengalihkan.
- Stale financial version, assignment generation, target, atau basis worker; dua handoff dan A→B→A; replay sebelum/sesudah handoff berikutnya.
- Unknown COMMIT: simpan intent, baca receipt segar sebelum retry identik; bukan POST key baru.
- Worker menang lebih dahulu versus handoff menang; antrean lama setelah alih; revocation aplikasi saat operasi; tidak ada ordinal ganda.
- Failure receipt/cooldown lima menit tidak dihapus; periode tertutup tetap tertahan pada tanggal/ordinal yang sama.
- Koreksi/Hapus oleh owner efektif baru, assignment kedua dan fallback versi finansial berikut harus konsisten.
- UI 1366/390 terang/gelap, keyboard/picker, satu Simpan, Batal, input/error/race/recovery; sukses hanya setelah COMMIT.
- Backup/restore seluruh assignment dan provenance; gate sync/async, parser lama fail-closed, rollback dan compatibility reader.

Fixture positif memerlukan dua principal sah dalam tenant yang sama. Pola yang direview PostgreSQL: profil bootstrap sintetis baru dengan role A/B existing, membership admin tenant A sejak awal, OID aktual serta grants/role flags byte-exact. Fixture negatif lintas tenant memakai profil standar A/B yang berbeda perusahaan. Jangan remap fixture 39 yang dibekukan atau historinya. Belum ada provisioning atau pemulihan arsip yang dijalankan pada tahap ini.

## Kompatibilitas dan risiko tersisa

Assignment bukan peristiwa jurnal, sehingga mapper penomoran tidak perlu berubah. Rencana schema 40 memerlukan successor gate; pin katalog ditentukan dari delta nyata setelah implementasi, bukan tebakan. Reader minimum harus tetap memahami owner efektif walau tombol alih dinonaktifkan. Rollback minimum reader 40 sesudah schema 40; bila HOLD, jeda runner dan pertahankan assignment/schema/histori, jangan kembali ke reader 39.

Authority lock 771 menserialisasi perubahan otoritas aplikasi yang memakai trigger terkait. Deferred guard/recheck tidak menjamin target tetap sah tepat COMMIT terhadap ALTER ROLE/DROP-recreate oleh admin DDL di luar jalur itu. Nyatakan batas tersebut; jangan menambah lock katalog atau mengubah otoritas global. Tick baru wajib recheck exact OID/name, role flags, membership dan gate tanpa fallback. NOLOGIN tidak mematikan koneksi existing. Tidak mengklaim perlindungan seketika terhadap DDL di luar provisioning authority.

Kontrak API/generasi dispatch, perlindungan replay lama dan integrasi guard koreksi perlu review backend sebelum implementasi final. Reviewer UI visual belum menilai render baru; frontend, backend dan SRE belum ditugaskan untuk kandidat 58. Tidak ada runtime PASS 58, skala performa, Safari/HP fisik atau hosted mutation yang diklaim.

## Penugasan aktual dan slot

| Peran | Agen | Hasil tahap ini |
|---|---|---|
| Pemilik implementasi/rilis | root | Audit sumber, satu worktree kontrak; tanpa implementasi atau rollout |
| Akuntansi independen | accounting_cash_baseline | Kontrak administratif dan oracle integer diterima terlingkup |
| PostgreSQL | postgres_prepaid56 | Review model/lock/gate/transport/fixture dan batas DDL selesai |
| UX alur/interaksi | ux_header55 | Kontrak alur/ringkasan/error/retry selesai; bukan review aplikasi |
| QA independen | qa_header55 | Matriks disiapkan; belum menjalankan fixture/tes |
| UI visual/frontend/backend/SRE | Belum ditugaskan untuk 58 | Menunggu kandidat dan kebutuhan konkret; tidak dihitung aktif |

Belum mengambil slot fixture atau benchmark Mac. Pembacaan metadata chat koordinasi menunjukkan idle tanpa rincian turn; itu bukan reservasi slot atau bukti seluruh host tenang. Tahap ini hanya baca sumber dan dokumen lokal. Sebelum lab/QA runtime, koordinasikan slot melalui Jimmy; tidak ada benchmark berat bersamaan, full CI, perubahan Beta/data asli, layanan lain atau integrasi Flow.

### Penutupan review fixture QA

QA menegaskan profil positif harus dibangun dari bootstrap kosong dan migrasi exact 39, sebelum dokumen dibuat; jangan memulihkan arsip `de53fabd…` lalu meremap principal B. Segel binding dua pengguna, tenant, membership, OID/flags, hash katalog/auth, versi dan keberadaan konfigurasi transport tanpa password. Preflight runtime nanti membuktikan TLS, konteks kedua principal dan gate sebelum transaksi.

Dua profil dengan role A/B existing cukup untuk target mengambil alih sendiri, dua sesi menuju target yang sama, serta negatif lintas tenant pada profil standar terpisah. Belum membuktikan pengalih berbeda dari target setelah owner lama dicabut, atau dua target sah berbeda secara serentak. Kasus tiga pengguna adalah batas bukti fixture yang harus ditutup atau dinyatakan eksplisit; jangan memperluas grants Beta atau mengklaim tiga pengguna diuji dari dua principal. Helper QA harus membedakan role B dari tenant B.


## Checkpoint implementasi 5 Desember 2026 — kandidat, belum rilis

Arahan langsung Pak Wahid: **tuntaskan #58, lalu Penjualan Barang**. Baseline tetap #57 `c960449`, schema0039. Satu pemilik perubahan aplikasi/SQL: root; perubahan kontrak lama di atas merupakan histori review, status aktual berikut menggantikannya.

- SQL0040 sudah diimplementasikan dan dipin dari dry-DDL native PG18.7 yang di-rollback. Installer resmi berhasil pada fixture positif baru; katalog38/39 berubah sesuai pin, katalog nomor37 tetap. Gate40/39 sync identity/A/B lulus. Raw SHA `dddc7fa30f3c5778fea55c5e2473741b407efa9d1b4818647e33b54c33dc0800`.
- UI/API pengalihan terpisah dari koreksi finansial, penanggung jawab efektif untuk koreksi dan worker, HMAC/replay berbasis assignment, serta readiness flag40 sudah diimplementasikan. Reader40 menutup dispatch sebelum schema40; mematikan tombol alih tidak mengembalikan worker ke owner lama.
- 67 unit Biaya Dibayar di Muka lulus pada working tree setelah delta UX. Ini bukan exact CI, browser atau full-suite pass.
- QA independen fase1 SQL: pembayaran12.001 minor/3; ordinal1 actorA4.000; alihB satu fakta administratif tanpa delta jurnal/draf/nomor/GL; ordinal2 actorB4.000; sisa aset4.001/beban8.000/bank−12.001. Replay identik, key yang diubah, generationNULL usang dan aktor lama diuji. Auth dipulihkan byte-exact; koneksi0.
- Backend meninjau implementasi baca-saja tanpa P1/P2 pada cakupannya. PostgreSQL menutup temuan filter due38 sebelumLIMIT dan pin/installer. UX menutup konteks dokumen, back/breadcrumb, dampak administratif dan load-error; belum signoff render. UI visual belum diberi screenshot. QA fase lanjutan, browser, profil negatif dua tenant, pemulihan dan gerbang rilis masih tertunda.

Request UUID pengalihan memakai namespace khusus tindakan/tabel assignment. Ini tidak diklaim sebagai namespace global seluruh transaksi; identitas finansial dan ordinal tetap memakai mekanisme jurnal existing. Tidak ada jurnal akibat pengalihan.

Bukti privat sintetis: `lajur-prepaid40-runtime/positive/fixture/DRY40-RESULT.json`, `INSTALL40-RESULT.json`, serta `positive/qa-business40/PHASE1-RESULT.json`. Tidak ada push, perubahan Railway, migrasi Beta, transaksi nyata, atau CI penuh pada checkpoint ini. Minimum rollback setelah schema40 adalah reader40 dengan runner dijeda; reader39 tidak kompatibel dengan assignment.


### Temuan lineage sebelum pengakuan — revisi kandidat, belum rilis

Root dan reviewer backend mengonfirmasi satu gap kontrak: alih A→B sebelum pengakuan, koreksiB membentuk versi2 defaultNULL, kemudian adminA yang pulih dapat mengoreksi lagi karena pembatasan sebelumnya hanya memeriksa assignment versi aktif. Bukti SQL1–4 pada raw `dddc7fa…` tetap disimpan sesuai versi yang diuji; tidak dianggap exact final setelah perbaikan ini.

Revisi memakai helper privat `pernah_dialihkan40(company,root)` dari fakta append-only lintas versi. Setelah pernah dialihkan, seluruh Ubah/Hapus berikutnya tetap memerlukan effective owner aktif dengan user/name/OID tepat, walau jumlah pengakuan0 dan assignment versi baruNULL. Dokumen lama yang sama sekali belum pernah dialihkan mempertahankan aturan39. Status dan UI memakai flag SQL yang sama; tidak menggeser pembayaran, owner historis atau tanggal. Review PostgreSQL delta diterima;71 unit prepaid lulus sebelum pengukuran ulang pin katalog. Belum ada klaim native final.

Server fixture lama telah dihentikan sebelum browser/login/transaksiUI. Full95 raw snapshot/OID/3sequence dan dump sintetis kandidat `dddc` disimpan di `positive/frozen-dddc`; format dump terbaca, tetapi bukan bukti restore. Container lama tetap IDLE dipertahankan dan registry-nya tidak diubah. Baseline39 positif baru dibangun terpisah untuk dry-DDL, installer dan QA delta final. Tidak ada perubahan Beta, push/deploy atau CI penuh.
