# Otomasi penyusutan perusahaan — kandidat paket72

Paket pengguna72 tetap satu rilis: Kas & Bank, perataan header/tombol Kembali, dan Aset Tetap. Core0062 (`0b518db1…140f767a0`) dibekukan setelah QA kas/perolehan; successor0063 menambahkan jadwal Sistem. Belum ada rilis parsial atau perubahan Beta71.

## Keputusan pengguna

- Manusia memilih tanggal mulai dan mengaktifkan sekali. Sistem perusahaan menjalankan jadwal; pembuat nonaktif tidak menghentikannya. Aktivasi tidak mengikuti kedatangan, pembayaran atau pengakuan secara otomatis.
- Pembukuan bulan berjalan pada **tanggal20**: Februari bertanggal20Februari. Tanggal buku pertama adalah20 pertama pada/setelah tanggal mulai; mulai25Februari menghasilkan buku pertama20Maret, tanpa mengubah tanggal mulai atau mengasumsikan prorata harian.
- Hari eksekusi/pembukuan kelak dapat diubah melalui Pengaturan. Jadwal menyimpan `tanggal20_bulan_berjalan_v1` dan hari20; perubahan pengaturan mendatang tidak boleh mengubah sejarah atau jadwal aktif diam-diam.
- Aktivasi baru yang mencakup tanggal buku sebelum aktivasi ditahan. Kebijakan aktivasi retrospektif belum dipilih. Pemulihan worker pada jadwal yang sudah aktif tetap menjaga urutan dan tanggal20 aslinya.

## Kontrak transaksi

Aktivasi menyimpan rencana, konfirmasi aktivasi internal dan jadwal dalam satu transaksi. Konfirmasi tersebut adalah jejak satu tindakan aktivasi manusia, bukan persetujuan bulanan. Eksekutor bulanan harus memakai subjek Sistem yang terikat ke perusahaan, role aktual dan OID yang sah. System bukan akun staf aktif.

Identitas jurnal dan posting diturunkan dari perusahaan, aset dan periode; UUID percobaan terpisah. Seluruh kunci permintaan dikunci sebelum perolehan. Receipt finansial baru disimpan setelah jurnal kanonis, audit posting dan sumber bertipe tersedia. Retry tidak menggandakan jurnal/nomor. Kejadian nol tetap tercatat dan maju tanpa jurnal nol; pengulangan mempunyai jejak tersendiri.

Nilai garis lurus memakai selisih pembulatan kumulatif basis dikurangi residu, sehingga sisa pembulatan selesai pada kejadian terakhir. Contoh pembanding: Rp100juta, residu Rp4juta,96bulan → Rp1juta/bulan. Dua kejadian → akumulasi Rp2juta, nilai buku Rp98juta; kas, DP, utang dan stok tidak berubah. Oracle ini bukan penetapan umur atau tarif perusahaan.

Periode tertutup menahan kejadian tertua; tidak melewati ordinal atau memindahkan tanggal. Penghentian permanen menolak buku pada/setelah cutoff dan tidak menghapus histori/menghabiskan nilai buku. Pembalik tetap pada tanggal asal dan menahan posting berikut sampai jalur koreksi rencana yang sah tersedia. Tidak ada Jeda, disposal GL otomatis, pengganti estimasi, penyusutan fiskal atau saldo awal aset pada irisan ini.

## Batas pembuktian

- 29tes kalender +2delta stop equality +14transport Sistem murni lulus. Transport murni belum membuktikan jurnal aktual.
- Native kompilasi/rollback awal lulus; prototype owner administratif dan benturan alias antrean ditemukan sebelum transaksi finansial, ditahan, lalu dibuat probe revisi terpisah. Bukti lama tidak ditulis ulang.
- Probe V5: PostgreSQL18.7 native,172tabel/4sequence/60marker, SQL63 `ff89734cd36af0c3c6198e923aa8d46c9412b6ad3348bcb4779fd65a0210aee6`. Tabel/fungsi baru dimiliki `lajur_pilot_owner` NOLOGIN; RLS aktif/dipaksa. Bukti V3 TLS/antrean kosong/penolakan akses privat dua perusahaan diteruskan hanya pada bagian yang tidak berubah. Delta V4 mengkanoniskan tanggal pada identitas; V5 menambahkan satu kebijakan health untuk owner dengan session identity, tanpa akses langsung ke tabel.
- Pin metadata V5 direview independen dan readiness aktual55check lulus melalui TLS identity/A/B. Health INSERT/UPSERT lulus dengan rollback, direct SELECT identity tetap ditolak; UUID sama pada dua DateStyle dan sama dengan UUID ISO sebelumnya.
- Seed historis sintetis tersendiri lulus: lima tabel metadata/enam baris, seluruh fakta lain dan empat sequence sama. Binding/fingerprint publik cocok, antrean Sistem hanya MAIN ordinal1/tanggal20Oktober, B kosong; tidak ada dispatch/jurnal. Provenance seed tidak diklaim sebagai aktivasi UI backdated.
- Bukti worker keuangan, creator nonaktif, konkurensi, periode, UI dan pemulihan final masih harus ditutup. Metadata source62 dan marker prototype tidak dipatch untuk menerima source baru.
- Fixture historis, bila dipakai, wajib mempunyai manifest seed metadata tersendiri. Tidak diklaim sebagai aktivasi UI backdated atau persetujuan catch-up; hanya worker sah yang boleh membuat jurnal uji.

Pembaca UI merekonsiliasi header/nomor/baris kanonis dengan sumber bertipe immutable dalam snapshot baca. Tidak diberi hak SELECT tabel `audit_posting`; keberadaan dan aktor audit privat tetap diperiksa writer serta observer QA berwenang. Jangan menampilkan klaim inspeksi audit privat pada pembaca tersebut.

### Bukti worker aktual, belum Beta

QA NORMAL membuktikan dua jurnal Sistem tanggal 20 Oktober/20 November masing-masing Rp1 juta, akumulasi Rp2 juta dan nilai buku Rp98 juta. Pembuat nonaktif tidak menghentikan jadwal; restart/replay tidak menggandakan jurnal. CLOSED menunggu 303,023617 detik nyata, menjaga tanggal asli dan urutan; pembalik manual dari periode terakhir menghasilkan nilai bersih nol. CUTOFF 1 November hanya membukukan Oktober.

Closeout gabungan: `d89fa9dfba858b1d5043cf7f8404fa73b86112b7317882d4d1606fa8a17461cf`. NORMAL: `2d4771fe7601726857046e30b68ef5c714968c36caf647bb5eab1160c959286d`.

Bukti ini memakai fixture PG18.7, bukan aktivasi historis melalui UI, kebijakan backfill baru, atau hosted. Browser final dan backup/restore 172 tabel masih menjadi gerbang rilis.
