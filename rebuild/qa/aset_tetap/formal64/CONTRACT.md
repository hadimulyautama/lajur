# Hotfix dependensi pengakuan aset (successor0064)

Baseline Beta #72: `889c6b005fddc67582b1d9d47486fd36966beddd`, schema0063. Review P2: https://github.com/hadimulyautama/lajur/pull/72#discussion_r4829449287. Tidak ada insiden atau transaksi Beta yang dinyatakan terdampak.

## Kontrak yang direview independen

Register sengaja tidak menyimpan tanggal mulai penyusutan. Rencana immutable menyimpan dasar pengakuan yang sesungguhnya. Pembalik pengakuan dan pengakuan pengganti harus menahan aset yang sudah mempunyai rencana pada perusahaan yang sama, termasuk sebelum jurnal pertama, setelah penghentian, dan kejadian penyusutan nol. Penghentian bukan pembatalan rencana. Tidak ada perubahan kas, saldo, jurnal, jadwal atau histori oleh migrasi ini.

Belum ada rencana: pembalik pengakuan tetap mengikuti kontrol pembayaran/alokasi, periode dan hak lama. Pengaman tambahan tidak menahan koreksi DP atau pembayaran. Preview boleh menjadi usang; writer kanonis memeriksa ulang di bawah lock perolehan yang sama dengan aktivasi. Kedua arah race harus menghasilkan tepat satu operasi sah.

RC sudah dijaga transitif oleh request writer63. Dugaan tambahan RR ditarik setelah proof SQLSTATE22023 di source63. Tidak ada perubahan writer aktivasi dalam hotfix final. Known replay tetap sah tanpa fakta baru.

## Source dan kesiapan runtime

0062/0063 tetap byte-identik. 0064 mengganti dua fungsi (snapshot dan kontrak registry), menambah satu RPC metadata baca-saja, satu marker registry; 172 tabel dan empat sequence tetap. Owner, signature, ACL fungsi lama dan jurnal kanonis tetap. Pin katalog ditentukan dari native PG18.7, bukan union perkiraan. Partial/bare64 tidak boleh fallback; worker aktif memerlukan kontrak64 meski reader masih dapat membaca63 selama fase flags0. Health memakai cache katalog lokal per request dan snapshot RR read-only.

UI menahan tautan pembalik pengakuan dengan alasan yang bisa dibaca. Link lama langsung ke form tetap ditolak pada preview/Save dan menjaga input; tidak membuka error SQL mentah. Alokasi/pembayaran tetap memakai kontrol sumber.

## Bukti yang sudah ada (fixture, bukan Beta)

- Reproduksi public RPC TLS63: aktivasi0jurnal lalu pembalik berhasil, binding jadwal kemudian tertahan.
- Native64 final rollback: 172 tabel/4sequence kembali sama. Install AFTERv2: TLS A/B/identity ready64; reader63 menolak metadata64.
- 12 pemeriksaan public TLS64 termasuk dua arah race dengan lock sebenarnya, preview usang, replay RR, tenantB, private writer ditolak, DP/pembayaran tetap dapat dibalik.
- Observer terakhir diperbaiki: stok adalah VIEW, bukan key tabel. Kelanjutan hanya baca membuktikan stok identik dan20header/46baris/20audit sumber tetap utuh; tidak mengulang40 langkah bisnis.
- HTTP aplikasi asli dengan login/CSRF/TLS: health64 worker0/1=200; health63 worker1=503 dan worker0=200. Konflik409, input/request tetap, Batal tanpa tulis dan tenantB ditolak. Scheduler lifespan tidak dijalankan.
- 111 unit terarah lulus. Review akuntansi, database dan QA metadata independen selesai. Full CI tidak dijalankan.

Receipt privat berada di runtime `hotfix64`; probe tersimpan di direktori ini. Probe memerlukan fixture eksplisit/credential sintetis, tidak boleh diarahkan ke hosted. Jangan menyebut semua gate rilis hijau sebelum rehearsal operator, backup/restore dan exact remote checks ditutup.

## Promosi dan rollback

Satu hotfix terpisah sebelum UX Penawaran Aset dan Pembelian umum. Nomor successor64 harus direkonsiliasi terhadap registry/antrean sebelum push. Reader web dan DB yang memahami64 dipasang dengan fitur aset/bank dan empat worker0; drain reader lama. Operator memakai freeze/backup empat sequence yang sudah teruji, memvalidasi source63, migrasi atomik, verifikasi fakta, restore target terisolasi, lalu unfreeze. Tidak ada restore di atas transaksi aktif. Jika transport meragukan, baca receipt/state; jangan replay SQL.

Setelah64 committed, minimum rollback adalah reader64 dengan flags0. Reader63 bukan rollback yang sah. Jangan menghapus rencana, backfill, atau memperbaiki histori orphan otomatis. Aktivasi kembali hanya setelah gate exact serta heartbeat/read-only smoke selesai. Tidak ada transaksi Beta, Kledo/Flow, atau CI penuh dalam QA ini.

## Antrean berikut

Handoff UX Penawaran Aset `04906c2` dari Tim Laporan berikut setelah hotfix ini, sebelum implementasi Pembelian umum. Rancangan Pembelian umum `f0ca3de5` tetap terpisah; Penawaran/Pesanan tidak mencatat stok/piutang/utang/jurnal. Tidak ada sumber posting kedua.

### Penutupan lanjutan kandidat2689d98 (belum hosted)

Operator penuh612f80fc93e448549f9ad8cff8f72f72 PASS/COMPLETED/UNFROZEN pada cold-copy native. Sumber dan target172tabel/4sequence pulih identik dalam database karantina; dump5.256.500 dan5.271.831byte tetap di volume fixture. Histori sumber memuat dua jurnal penyusutan, aktor pembuat nonaktif; tidak direaktivasi. Ini same-cluster, bukan lost-volume/PITR.

Regresi sesudah satu jurnal menggunakan varian CUTOFF dengan admin yang memang aktif, bukan memberi hak baru. Target namedDB pertama ditolak guard resmi; varian kemudian dipindah secara reversibel ke nama postgres yang diwajibkan. Percobaan harness tanpa PGOPTIONS operator timeout dan dibuktikan rollback/source63 exact serta backend berhenti sebelum kelanjutan. Dengan setting child yang sama persis dengan operator (termasuk jit=off), SQL0,646detik dan penolakan pembalik lulus; bukan benchmark kausalitas JIT atau bukti performa Railway. Seluruh172tabel/4sequence tetap setelah penolakan; fixture sumber dan hasil operator sebelumnya dipertahankan.

Actual System tick64 melalui AsyncConnection TLS verify-full lulus untuk dua perusahaan, lima koneksi ditutup, antrean kosong/0 dispatch, heartbeat siap keduanya. Seluruh fakta kecuali tabel heartbeat dan empat sequence tetap. Ini bukti transport/registry64; proof jurnal bulanan72 diteruskan, tidak diklaim diuji ulang.

HTTP aplikasi final lulus login/CSRF, detail dengan alasan, form/bookmark409 mempertahankan input/request, Batal tanpa tulis, dan tenantB403/404. Belum ada visual browser delta/hosted64. Smoke hosted72 sebelumnya mencakup daftar/form kosong1366/390 dan judul/Kembali sejajar; tidak membuktikan dokumen aset terisi. Tidak ada transaksi Beta atau fullCI.

UX independent: guard/alasan inti PASS tanpaP1/P2. DuaP3 ditutup: GET bookmark/form tetap200 tetapi alasan ditampilkan sebelum input; error pengakuan pengganti menyebut belum tersedia, tidak menjanjikan alur koreksi. POST tetap409 dan input dijaga. Tidak mengklaim GET409.
