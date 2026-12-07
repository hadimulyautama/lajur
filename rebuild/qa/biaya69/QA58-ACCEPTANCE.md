# QA58 Biaya Berulang — persiapan independen, belum eksekusi

PemilikQA `qa_penjualan_utuh`. SourceSQL58 yang diperiksa persis SHA`f278695defeda4bc1709715d104321b901d3baad37381e7090dd340f0ca927fc`. Tidak menjalankan fixture/DB/worker/browser/tes, tidak memasang migrasi atau hak baru. Nativecompile/rollback58 adalah bukti root; bukan pelaksanaan QA ini. Sourceapp/gate/router dan factory58 final masih menunggu handoff. Jangan memakai copyR2/schema57 untuk mengklaim58 siap.

## Kontrak yang terbaca dan batasnya

- Jadwal dimiliki perusahaan; pembuat manusia tetap audit historis. `simpan_biaya_berulang58` hanya konteksmanusia, `jalankan_biaya_berulang58`/queue hanya Sistemperusahaan. UI manusia tidak boleh memakai System/owner atau memanggil tick sebagai fallback. Metadata saja tidak membuktikan Systemauth tersedia.
- Cakupan58:1–40item, **BayarNanti tanpaPPN**, interval1–120bulan. Mulai jadwalbaru harus≥hariDBAsia/Jakarta, bukan tanggal seedbackup. Tanggalakhir atau tanpaakhir dipilih eksplisit. Tempoitem relatif terhadap tanggal masing-masing kejadian.
- Savejadwal menambah nomorBB/version/audit, bukan draftBiaya/jurnal/kas/stok. Kejadian berhasil memakai dua writerBiaya yang sudah ada dalam satu transaksi, nomorBiayaBY baru dan relasiasal; debitbeban/kreditAP, bukan pembayaran kas. Sharednamespace empathelper berubah secara terpin; fungsiSistem tidak mendapat execute langsung writerBiaya.
- Identitasdoc/save/post deterministik dari perusahaan+akar+ordinal, tidak berubah karena attempt/templateversion. Attemptkey sukses yang sama direplay; payload/actor/versi/ordinal yang berubah pada key itu ditolak. Attemptkey baru untuk ordinalsukses tidak boleh menciptakan kejadian kedua; boleh conflict/no-progress sesuai receipt resmi, bukan dianggap harus replay otomatis.
- Gagal bisnis yang dikenal meninggalkan satu attemptgagal dan tidak ada nomorBY/draft/jurnal/anchorsparsial. Retry key gagal yang sama tetap mengembalikan receiptgagal. Attemptbaru sameversion tertahan5menit; jangan memundurkanwaktu/mengedit riwayat untuk meloloskan tes. Recovery immediate dapat memakai perubahan template sah/versionbaru yang diakui pengguna (terapkan_tertunda), bila memang kontrakroot menetapkannya; jangan mengklaim uji expiry5menit dari kasusitu.
- Jeda/lanjut/Hapusjadwal adalah versi berjejak; tidak menghapus Biaya atau jurnal yang sudah berhasil. Hapusberarti hentikanpengulangan. Ubah/Hapus Biayahasil tidak membatalkan ordinalsukses atau membuat jadwal mengeksekusinya lagi. Tidak melewati kejadiantertunda/gagal dengan memindahkalender/tanggalakhir diam-diam.
- Statusjadwal Aktif terpisah dari heartbeatworker dan keberhasilan kejadian. Heartbeat stale/absent tidak boleh tampil sebagai sudahberjalan; daftar/detail/riwayat menampilkan perbedaan belumjatuh/gagal/selesai/dijeda/dihentikan.

Prasyarat yang harus diserahkan root: install58/pin/catalogue/ACL exact yang direview, factorygenuine Systempercompany resmi dan credentialpurpose yang sah, serta routeform/detail/status58 final. Inventarisrole pada baselinephysical hanya owner/identity/A/B/automationexecutor; belum bukti Systemrolepercompany siap. Jangan menambahrole/grant atau SETROLE lewat QA. Semua daemon tetap0; hanya satu `tick` terkontrol setelahGOkhusus.

## Oracle angka dan perlindungan fixture

FIRST57 root`53abc1aa-5934-4ef9-8fc5-4c2391ed8954`/latest`212131ce-e6e9-4e79-886e-7dc1e6840935` **tidak disentuh**. Sebeluminstall/run58 root mencatat hashes dokumenversi/anchors/payments/jurnal dan APsisaRp10.000 itu. Snapshotini harus tetap sesudah seluruhQA58; jangan reset/reseed atau menjalankan pembayaran/ubah/hapus padanya.

Primarytemplate baru:dua item Rp111.000; akunA5600, B5500; supplier sah existingbolehsama; tempoA14hari/B30hari, tagberbeda. Perkejadian:Dr5600=Rp111.000,Dr5500=Rp111.000,Cr2100=Rp222.000; cash/PPN/pendapatan/stok/HPP tidak berubah. Semuaoracle integer sen(11.100.000+11.100.000=22.200.000) dan strictintegral bila readerDecimal/string; tidak round/truncate.

NomorjadwalBB berbeda dari nomorBiayaBY dan nomorjurnal. Pilih tanggal dari DBbusinessday dan catat before/after agar percobaan dekat pergantian hari tidak salahoracle. Baselinefresh sebelum setiap blok; jangan memfit saldoawal dari saldoakhir dikurangi hasil harapan. Source/factory/appmanifest dan requestkey dicatat sebelum klik, receipt/HTTP sebelum tahaplanjut. StopPOSTtakpasti, cekreceipt/genuineexistingdoc, jangan klikSaveulang atau menggantikey begitu saja.

## Matriks kasus sesudah GOroot

| Kelompok | Langkah dan bukti wajib | Status |
|---|---|---|
| Futuretemplate | Biaya→BiayaBerulang→Tambah; dua item, mulaiH+1/akhirjelas. Batal no-write; Savejadwal sekali hanya nomorBB/version. Ledger dan seluruhcanonicalBiaya/stok unchanged, queuefuture tidak mengeksekusi. | PREPARED |
| Today + singleSystemdue | JadwalbaruH, akhirH untuksatuperiode; Save tidak posting. Satu tickSystemgenuine→satu dokumenBY/satu jurnal berimbang/dua itemAP sesuaioracle, snapshotversi/periode/perhitungan/pelaksanaSystem dan actorhistoris sesuai. Ordinal1, nextNULL/statusselesai. | PREPARED; Systemfactory pending |
| Retryberhasil | Exactsuccesskey+payload tetap receipt sama, nol nomor/doc/jurnalbaru. Attemptbaru/ordinal1 tidak menambah hasil; keylama denganversi/ordinal/targetbaru ditolak. Ukur rowcount/hash, bukan hanya respon. | PREPARED |
| Jeda/lanjut/stop | JadwalH lain: Jeda→tick tidak membentukBiaya; Lanjut→kejadiantertua sekali; Stop versi/audit tetap, tick tidak berjalan, outputlama tetap. Ubah/statusBatal no-write. Stopjadwal tidak boleh membalikjurnalBiayahasil. | PREPARED |
| Edittemplate | Sebelumhasil, ubahduaakun/nominal previewdanSavejadwal; tidakGL. Sesudahhasil, mulai/intervaltetap; perubahanitem hanya kejadianbelumberhasil, snapshotoldimmutable; expirysebelumhasil/gagal tidak melompatiordinal. | PREPARED |
| Creatorinactive | Rootfixturecontroller mencabut hak/nonaktif pembuat manusia hanya dokumenQA58; Sistem sah tetapmembentuk due berikutnyayangdiizinkan tanpaassignment. UI manual akun nonaktif ditolak. Auditmakerlamautuh/postingSystem jelas. Tidakmengubah userFIRST57 atau datahosted. | PREPARED; controller khusus perluGO |
| CompanyB/access | GenuineB tidakmembaca/mengubah/rootA; identity tidaksave/run; humanA tidakrunSystem; SystemA tidaksavejadwalmanusia/aksesB. UI companyswitch menolakresponsusang. Fakta/digestBtetap saatA berjalan. | PREPARED |
| Closedperiod/failure | Root membuatfixtureperiode terkunci untukjadwalQAbaru; tick mencatatgagalalasanperiode, tanpa nomorBY/draft/GL/stockparsial. Receiptgagalsamekeytetap; immediatefreshattemptmenunggu_ulang. Buka kembali lewatcontroller sah dan prosedurretryyangdisetujui; ordinal tidaklompat. | PREPARED |
| Globalnoncecrossengine | Dua arah untukschedulekey/attemptkey dan normalBiaya/manualjurnal/stock/transfer/Sales/DP yang benar-benar dipetakan namespace. Firstvalidevent tetap, second ditolak; wrongpayloadkeytidakditerima; no partialcounter/journal. Gunakan dokumenQAbaru, bukan FIRST57/Saleslama. | PREPARED; nativeowner koordinasi |
| Concurrentticks | Dua koneksiSystemgenuine, keyberbeda ordinalsama; satuhasil canonical. Samekeyparallel exactsatu receipt/jurnal. JadwalstatusEdit/Stop balapan tick dapat urut serial yang sah; tidak hasilganda/skipordinal, tidakmengarangharusStopselalu menang. | PREPARED |
| Fault/rollback | Faultdipostingnested yangdisetujui padafixture→dua writer rollback bersama; attemptgagalhanya untukbusinesserror dikenal. Errortransport takpasti periksa key sebelumretry; asli journal/seq/facts tetap. | PREPARED; faultscope perluGO |
| Form/preview | Envelopefieldstrict/duplicatekey/revisi stale, 0.001 ditolak,0.01 diterima,1–40items,1–120bulan, tahunbatas/tempooverflow, pajak/cashinjection ditolak. Tambah/salin/hapusbaris tidakSavejadwal; explicitendchoice, tiga tanggalpreview dan dampakAP sesuai. | PREPARED; routebelumfrozen |
| Desktop390/dark |1366 dan390, terang/gelap: daftar/form/detail/history/actions melalui linknyata; scaffold/filter sebelumdata,empty/error/retry,labels/focus/Enter,tidakoverflow. Screenshotstate sama tidak repost. Bedakan pause/stopjadwal vsHapusBiayahasil. | PREPARED |
| Worker/UIhealth | Heartbeat absent/stale/transport/konfigurasi/metadata/siap masing-masing jujur; Active!=workerhealthy!=eventsuccess. Jumlahseluruhkejadian bukan menghitunghalamanhistory; history10/20/50/100 lewatserverpage+1. | PREPARED |

Tidak menjalankan ulang tesunitform/source/tampilan yang sudahdilaporkan backend. Pada saat review, modulform/tampilan/runner tersedia tetapi router/readmodel58 belumterlihat, sehingga tidak menyimpulkan aksiUI atau Savejadwal sudahterhubung. Nativecompile/rollback dan PGmetadatareview root tetap bukti terpisah dari QAfinansial/browser58. Satu clone milikroot dipakai setelahhandoff, tanpa containerbaru/seed/GRANT/CIpenuh/Beta.
