# Biaya Dibayar di Muka 38 — kontrak implementasi

Baseline: Beta 55, commit 01c70e47ff9f544d8775c5c07da7a2f00822fa5d, schema0037. Pemilik implementasi root. Fitur belum tayang. Review akuntansi, finance dan PostgreSQL terpisah selesai baca-saja; bukan bukti database atau browser lulus.

## Satu alur utuh

Pembayaran sekali membuat Dr aset dibayar di muka/Cr kas-bank serta jadwal finite bulanan dalam transaksi yang sama. Pengakuan berikutnya Dr beban/Cr aset, tanpa menyentuh kas lagi. Gunakan inti posting_draf dan balik_jurnal_berjejak; bukan jurnal manual yang dapat dikoreksi terpisah. Tidak mengubah modul Biaya biasa atau meniru penghentian Transaksi Berulang yang meninggalkan aset.

Form satu halaman: nomor otomatis, uraian/referensi, tanggal bayar, rekening pembayaran, nilai, akun aset, akun beban, tanggal pengakuan pertama, jumlah bulan. Ringkasan sebelum satu Simpan menjelaskan kas keluar sekali, nilai aset, beban per bulan dan tanggal terakhir. Detail memuat pengakuan aktual, saldo aset, kejadian berikut, alasan tertahan, versi dan tautan jurnal. Kalender/forecast bukan jurnal aktual. Kerangka dan filter tampil sebelum data. Ponsel memakai shell55.

## Angka dan kalender

- Jumlah bulan 1–120. Nilai sen integer pada batas inti jurnal; total sen minimal jumlah bulan agar tidak menghasilkan jurnal nol.
- Tanggal pertama tidak sebelum tanggal bayar. Anchor tanggal asli, bukan berantai dari hasil clamp:31Jan→28/29Feb→31Mar;30Apr→30Mei.
- Floor total/N pada N−1 kejadian, seluruh residu pada kejadian terakhir. Rp100,01/3 menjadi Rp33,33;Rp33,33;Rp33,35. Total pengakuan persis pembayaran, saldo terakhir nol, berikutnya NULL.
- Kasus asuransi Rp12 juta/12 bulan: pembayaran Dr aset12jt/Cr bank12jt; pengakuan1jt per bulan. Setelah Januari aset11jt/beban1jt; setelah12 kejadian aset0/beban12jt.
- Tanggal tertua yang gagal/terkunci tetap ditahan, tidak melompat ke bulan berikut atau mengganti tanggal. Penulisan memeriksa ulang hak/akun/periode. Tidak ada PPN/FX/prorata pada irisan awal.

## Koreksi dan penghapusan

Sebelum pengakuan pertama, Ubah/Hapus finansial melalui pembalik pembayaran asal dan pengganti atomik, dengan cutoff tanggal asal tetap sah. Nomor sumber/versi/audit tidak ditimpa. Hapus salah pencatatan bukan refund uang di bank. Setelah pengakuan pertama, perubahan finansial ditahan dengan alasan jelas hingga kontrak koreksi saldo terpadu tersedia; jangan menawarkan Stop yang menghilangkan jadwal dan menyisakan aset. Anchor tidak boleh diubah untuk melompati kejadian gagal, walaupun belum ada pengakuan berhasil.

## Integritas dan promosi

Schema38 menyimpan versi dan kejadian append-only, FORCE RLS, actor/principal/OID, request/revisi serta provenance jurnal. Nomor sumber/peristiwa prepaid harus eksplisit pada successor numbering; tidak mengklasifikasikan sebagai JU/JUB/LAMA. Composite tenant FK, pemeriksaan COMMIT, lock satu akar antara tick/Ubah/Hapus, retry dan crash harus terbukti. Gate38 sync/async dan health mengikuti footprint walau flag mati. Hitung delta katalog sebenarnya, jangan menebak seluruh hash lama berubah.

Rilis tidak boleh hanya menampilkan pembayaran tanpa pengakuan/pemulihan. Uji sintetis meliputi pembayaran, saldo, pengakuan, sisa pembulatan, periode terkunci/retry, worker terputus/COMMIT tak diketahui, dua tick, tick vs koreksi, DML/role/tenant/OID, backup/restore dan UI desktop/HP. Jurnal kanonis satu sumber saldo; posting manual lain pada akun aset muncul sebagai selisih rekonsiliasi, tidak diadopsi.

Promosi lewat satu Beta accounting: reader38 flag mati, drain yang perlu, cadangan/pemulihan, installer exact38, readback/health dan aktivasi setelah tes lulus. Rollback minimum reader38 bila source mapper37 berubah; tidak downgrade schema atau histori. CI penuh hanya atas perintah eksplisit. Tidak ada Kledo tulis, data nyata, Flow atau layanan baru.

## Checkpoint pengujian lokal 5 Desember 2026

SQL exact 8aaa0e5b6f2724f175bb134cc37732f7cbbdd8a79fb9373fdbb6d927991a3593 lulus QA independen pada PostgreSQL 18.7 native sintetis. Bukti berada di lajur-prepaid38-runtime/qa-core38/SIGNOFF.md dan receipt per kasus: 12 bulan, residu sen, kalender, failed-oldest/cooldown nyata, replay, race tick/koreksi, COMMIT tanpa acknowledgment, deferred rollback, pencabutan akses dan tenant. Ini bukan uji Beta.

Pemrosesan menggunakan identitas admin yang menyimpan versi pembayaran. Jika aksesnya dicabut, jadwal berhenti aman dengan status akses dijeda. Pengalihan penanggung jawab setelah pengakuan dimulai belum tersedia; perlu irisan pemulihan tersendiri, bukan perubahan finansial atau pelonggaran hak. Pengakuan otomatis dan UI masih menunggu bukti orkestrasi/browser pada checkpoint ini.

Delta akuntansi/UX: dampak Ubah memperlihatkan rekening/aset/beban/jadwal asal dan pengganti serta perubahan neto kas tercatat. Hapus tidak mensyaratkan akun beban aktif karena akun itu tidak dibalik. Jadwal yang sudah pernah dicoba mengunci tanggal pertama dan jumlah bulan sejak pratinjau. Tanpa JavaScript, Hitung dampak tetap hanya baca dan membawa fingerprint/ringkasan untuk Simpan eksplisit.

## Gerbang akhir kandidat

QA UI independen14kelompok pada898f765 lulus melalui entry point sidebar pada Chromium1366/390 terang/gelap;4POST finansial unik, Batal/pratinjau tanpa write, Ubah/Hapus future dan recovery. Satu tick terkontrol hanya root UI menambah pengakuan1jt dan menutup semua koneksi; akar CORE lain identik. Full daemon/Safari/hosted bukan cakupan teruji. UI/UX dan akuntansi memberi hasil masing-masing. Delta teks pembalik setelah QA adalah aset→kas; label BDM/ABDM eksplisit, dan shutdown memberi sinyal kedua worker sebelum menunggu pada satu budget.

Rehearsal operator38-v2: backup/restore37 karantina, migrasi38, unfreeze dan rescue tanpa mutasi ulang lulus. Bundle v1 ditolak batas ukuran sebelum namespace/DB disentuh; v2 memakai panjang encoded exact per-envelope plus hash/target tetap. Restore hasil QA38:93tabel/3sequence beserta metadata identik dan gate3role; bukan data Beta. Bukti privat lokal di lajur-prepaid38-runtime/operator38-v2/sealed/fixture-run dan qa38-recovery2. Rilis Beta belum dilakukan saat checkpoint ini.
