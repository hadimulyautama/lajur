> Status rilis: Beta accounting livee08664e/deploymentf87a9290 SUCCESS, schema0018, Ubah1/Hapus1. Ubah sumber sejak awal seluruhnya langsung dan Hapus dokumen multibaris draf/unpaid/partial/paid tersedia; source/jurnal/pembayaran asal tetap immutable. Kontrak dibuktikan fixture/QA independen; hosted pascamigrasi hanya metadata/baca-saja/publik, bukan transaksi setelah login. CI penuh NOTRUN; utang cakupan dan batas tetap di CI-TERTUNDA.md. Ubah sumber utang yang kemudian seluruhnya lunas tetap diblok. Sejak18COMMITTED recovery wajib reader18/e086/Hapus0 atau fix-forward, bukan≤17.

# Kontrak koreksi Biaya terposting

Bagian tahap pertama menjelaskan batas0014 ketika dibangun, bukan larangan atas perluasan0015 di bagian akhir. Peta kanonis tetap REGISTRI-FITUR.md. Kandidat sebelumnya dipertahankan, tidak dipush atau dideploy.

## Perilaku operator dan batas pertama

Daftar → detail versi terkini → Ubah → periksa dampak sebelum/sesudah dan alasan → Simpan perubahan. Tidak ada langkah wajib menyimpan draf atau membuka halaman konfirmasi tambahan. Batal dan pindah halaman tidak mengubah data. Sumber posted tidak ditulis ulang atau dihapus.

Tahap pertama hanya menerima sumber **dan pengganti** yang seluruh itemnya terutang. Sumber tidak boleh mempunyai satu pun catatan `pembayaran_item_biaya`, termasuk pembayaran yang telah dibalik. Tunai/campuran sudah mengkredit kas pada pengakuan, walaupun tabel pembayaran kosong; keduanya ditolak. Partial, lunas, pembayaran dibalik, tanggal berbeda, periode tertutup, versi lama dan akun asal yang tidak lagi dapat diposting ditolak dengan alasan serta tautan versi yang tepat. Larangan ini harus ada di PostgreSQL, bukan hanya tombol UI.

Penerima, akun beban, nominal, tag, uraian, pajak, referensi bukti dan tambahan item boleh diusulkan selama pengganti tetap seluruhnya terutang dan lolos writer. Tidak ada pemindahan pembayaran ke item lain. Batas jumlah item dan presisi rupiah existing tetap berlaku.

## Nomor, identitas, dan tanggal

- Nomor logis akar tetap berasal dari dokumen posted pertama. Setiap versi fisik mempunyai UUID dan nomor otomatis BY baru, melalui writer existing. UI menyebut nomor akar + versi; nomor catatan fisik dan jurnal tetap dapat dibuka untuk audit. Nomor akar tidak ditentukan dari browser.
- Jangan memakai suffix pada nomor asal: nomor dibatasi 64 karakter, unik per perusahaan, dan awalan BY dikhususkan penomoran otomatis (`0008`). Identitas migrasi eksternal tetap terpisah dari nomor versi.
- Tahap ini mengunci `tanggal_koreksi = tanggal_sumber = tanggal_pengganti`, pada tepat satu periode terbuka. Tanggal lain belum didukung. Alasannya: writer `0009` memakai `d.tanggal` untuk efektivitas PPN dan tanggal jurnal; jangan diam-diam mencampur tanggal pajak lama dengan tanggal buku baru.
- Konsekuensi yang wajib terlihat sebelum Simpan: **saldo/laporan berdasarkan tanggal pada periode terbuka dapat berubah retrospektif**. `waktu` audit mencatat kapan tindakan dilakukan. Ini bukan laporan yang merekonstruksi apa yang diketahui ketika laporan dahulu dibuat. Cutoff sebelum tanggal asal tetap nol; sejak tanggal asal menunjukkan hasil versi terbaru setelah koreksi.

## Model append-only yang diusulkan

Tabel lineage baru memuat perusahaan, akar, pendahulu, pengganti, jurnal pembalik, nomor versi, tanggal buku, alasan, aktor, waktu, kunci permintaan serta payload yang dinormalisasi. Semua ID dokumen/jurnal memiliki foreign key komposit dengan perusahaan ke tabel posted/jurnal; jangan memakai FK UUID global saja. Akar/pendahulu/pengganti harus berasal dari perusahaan yang sama.

Unik `(perusahaan, pendahulu)` dan `(perusahaan, pengganti)` mencegah cabang/merge; unik `(perusahaan, akar, nomor_versi)` dan `(perusahaan, permintaan)` mencegah urutan/replay ganda. Jurnal pembalik juga unik per perusahaan agar tidak dipakai untuk dua event. Cek pendahulu≠pengganti, pengganti≠akar, versi meningkat. Siklus, akar rantai dan leaf terkini diperiksa oleh routine di bawah kunci, bukan dititipkan pada constraint lokal saja. Tabel memakai FORCE RLS, SELECT tenant dan larangan UPDATE/DELETE/TRUNCATE; tidak ada INSERT langsung bagi role web.

Hubungan asal tidak disimpan melalui `salinan_dari` Duplikat: field itu hanya konteks UI. Lineage koreksi harus berasal dari transaksi PostgreSQL yang benar-benar berhasil.

## Transaksi dan kunci

Satu routine PostgreSQL harus menangani keseluruhan koreksi. Urutan rancangan:

1. Kunci otoritas bersama seperti writer existing; validasi principal dari `konteks()`.
2. Kunci seluruh parent/child request pada namespace 7146071, hash integer terurut/dedup, **sebelum** memperoleh kunci dokumen. Jangan mengambil child request baru setelah writer memegang dokumen.
3. Periksa replay identik terhadap aktor, sumber dan payload terlebih dahulu; replay yang sudah commit harus tetap mengembalikan receipt, tanpa validasi ulang katalog/leaf.
4. Kunci sumber/rantai pada namespace dokumen existing 7146072, lalu validasi posted/revisi/leaf, semua-AP/no-ever-payment, tanggal dan periode. Target UUID baru dibuat server untuk intent baru.
5. Buat baris pembalik dengan pertukaran debit/kredit **exact** dari jurnal sumber, sesuai urutan/akun snapshot, bukan menghitung pajak ulang. Posting pembalik melalui kontrak jurnal existing. Akun asal yang nonaktif/non-leaf mengakibatkan penolakan atomik; jangan remap diam-diam.
6. Simpan dan posting pengganti melalui validasi akun/kontak/PPN existing, kemudian catat lineage/audit. Ketiganya—pembalik, pengganti, lineage—commit bersama; kegagalan setelah salah satunya membatalkan semuanya, termasuk pencacah nomor dan audit bisnis.

Child key harus stabil serta berbeda untuk simpan, posting, pembalik dan event koreksi. Algoritme derivasi server dan kebijakan payload belum dikodekan; hindari ketergantungan extension UUID yang belum tersedia. Non-autocommit adalah prasyarat komposisi.

Writer pembayaran existing harus memeriksa dokumen belum digantikan **di bawah kunci dokumen yang sama**, setelah pemeriksaan replay sukses. Jika pembayaran menang lebih dahulu, koreksi menolak karena riwayat pembayaran. Jika koreksi menang, pembayaran dari tab lama ditolak. Dua koreksi pada leaf yang sama hanya boleh menghasilkan satu successor; edit berikutnya memakai leaf baru dan kunci baru.

### Namespace request dan isolasi transaksi

Review DBA memilih tabel reservasi append-only kedua: perusahaan, request_key, event_id, phase(parent/save/post/reverse). PK(perusahaan, request_key), UNIQUE(perusahaan,event_id,phase), FK komposit ke lineage, FORCE RLS serta tanpa DML runtime. Ini namespace aksi Biaya multibaris, bukan registry idempotensi global semua modul.

Routine prapenguncian menghitung empat key stabil dan memeriksa semuanya terhadap reservasi, receipt draf/posting/pembayaran/pembalik pembayaran, serta jurnal relevan sebelum operasi baru. Setelah nested writer dan lineage berhasil, insert tepat empat reservasi dalam satu statement sebelum commit. Benturan membatalkan seluruh transaksi. Reservasi belum ada ketika nested writer sendiri berjalan sehingga tidak memblokir dirinya.

Tambahkan guard reciprocal BEFORE INSERT pada audit_draf_dokumen_biaya, posting_dokumen_biaya, pembayaran_item_biaya dan koreksi_pembayaran_item untuk menolak request yang sudah dicatat reservasi. Semua request lock tetap dipegang sampai commit; writer lain yang menunggu baru boleh melanjutkan setelah dapat melihat reservasi. Replay event kembali sebelum memanggil nested writer lagi.

**READ COMMITTED wajib pada routine baru dan guard receipt tersebut.** Advisory lock tidak memperbarui snapshot REPEATABLE READ setelah menunggu. Guard harus menolak isolation lain secara eksplisit; jangan menjanjikan keamanan hanya dari pola web default. Pemeriksaan baca-saja REPEATABLE READ tetap diperbolehkan karena tidak menulis receipt. Gerbang PG mencakup penolakan RR serta race key parent/child, dua arah key lama→baru/baru→lama. Algoritme derivasi key dan normalisasi payload belum dikodekan.


## PPN dan laporan

Pembalik mengembalikan akun, dasar, PPN dan bruto jurnal asli persis. Pengganti menghitung ulang dari input dan pilihan versi efektif untuk tanggal asal; tidak memindahkan versi/tarif secara otomatis, tidak menyimpulkan hak kredit/PKP, dan tidak mengubah Faktur Pajak eksternal.

`dokumen_biaya_laporan.POSISI` saat ini mengenal pengakuan dan pembayaran/pembalik pembayaran saja. Sumber baru boleh dikecualikan dari posisi item apabila tanggal koreksi ≤ cutoff; pengganti mengikuti tanggal jurnalnya. `REKONSILIASI` tetap memasukkan GL sumber + pembalik + pengganti. Menyembunyikan sumber dari perhitungan GL saja akan merusak kontrol. Daftar memilih leaf per akar; detail setiap versi dan jurnal tetap dapat dibuka. Duplikat versi lama harus jelas menyebut versi yang dipilih, bukan diam-diam mengambil isian lain.

## Oracle dan gerbang uji

| Kasus | Hasil wajib |
|---|---|
| AP A111k+B111k, tanpa pembayaran → A20k+B111k | Balik D AP222k/K beban222k; pengganti D beban131k/K AP131k. Neto D AP91k/K beban91k. Sumber immutable. |
| A111k+B111k, bayar30k khususA → A20k+B111k | Tolak; A kekurangan10k walaupun total131k>paid30k. Fase pertama menolak seluruh riwayat pembayaran. Tidak boleh memindahkan alokasi keB atau menutupi dengan item tambahan. |
| Pembayaran sudah dibalik | Tetap ditolak; riwayat belum kosong. |
| Tunai/campuran tanpa row pembayaran | Tetap ditolak; sudah ada kredit kas pada pengakuan. |
| PPN incl/excl, masukan/beban, nominal satu sen | Pembalik exact snapshot GL, pengganti sama dengan preview; tidak ada pajak dihitung dua kali. |
| Source akun diarsip/period ditutup setelah preview | Penolakan atomik dengan input tetap; tidak remap/reopen otomatis. |
| Replay/key sama payload berbeda, stale leaf, koreksi kedua | Replay identik satu receipt; konflik dan stale ditolak; versi berikutnya hanya dari leaf. |
| Dua koreksi / koreksi beradu pembayaran | Satu hasil yang sah, tidak ada cabang atau saldo ganda; timeout/deadlock menghasilkan rollback terstruktur. |
| Gagal setelah pembalik sebelum pengganti/lineage | Hash tabel bisnis/nomor/jurnal tetap; tidak ada koreksi separuh. |
| Cutoff, laporan AP vs GL, isolasi perusahaan | Posisi item dan kontrol GL sama; tidak ada source/lineage lintas tenant. |
| Backup/restore dan rollback aplikasi | Data/rantai/nomor/audit/jurnal sama setelah restore; rollback web tetap memahami lineage. Flag berhenti menulis tidak boleh menonaktifkan pembacaan koreksi. |

Status saat desain awal: SQL0014, reader, route dan runtime belum ada. Kontrak ini kini diimplementasikan dalam prototipe lokal3d47; hash/key/payload/lineage serta tes pemilik terarah tercatat di CI-TERTUNDA.md. QA independen aktif, gerbang rilis/hosted belum selesai. CI penuh tetap hanya atas perintah Pak Wahid untuk run itu, bukan dipicu dokumen desain ini.


Peninjau independen: akuntansi (`audit_jurnal_hpp`), arsitektur (`audit_architecture`), PostgreSQL/migrasi/pemulihan (`audit_database_isolasi`) dan pajak (`audit_pajak`). Pada tahap awal mereka menilai desain/source existing. Review sourceSQL0014 aktual serta bukti pemilik kemudian dicatat di CI-TERTUNDA.md; reviewer tidak diklaim mengeksekusi runtime sendiri. QA Duplikat tetap bukti terpisah. Ubah partial/lunas belum didukung.


## Kontrak lab SRE sebelum SQL

Gunakan backup privat pg_dump18.7 fixture sintetis port15437, catat ID container/image/dumpSHA/ukuran serta migrasi0001–0013. Restore ke lab lokal kosong terpisah port15438 dengan label sintetis, image sama dan tmpfs sendiri, tanpa mount data sumber. Role/grant/RLS/TLS diverifikasi; `prinsipal.role_oid` harus direbind berdasarkan nama serta aktor/perusahaan yang tervalidasi bila restore lintas klaster. Catat OID yang memang berubah, jangan mengklaim hash raw OID sama.

Migrasi hanya melalui renderer `--sql` dan psql socket pada ID lab yang dicocokkan. **Jangan memakai --apply** di lab: helper existing memanggil SSH Railway. SQL guard database/datadir/version bukan pembeda tunggal lab/Beta; container ID/label/port/image wajib diperiksa wrapper. Tidak ada sourcefixture/layanan Beta dimigrasi dari pengujian ini.

Sesudah koreksi pertama, rollback aplikasi lama yang tidak memahami lineage dilarang. Flag off menghentikan tulis sambil tetap membaca koreksi; recovery melalui build yang memahami lineage atau fix-forward. Restore hasil harus mencocokkan data/receipt/nomor/audit/jurnal serta tenant isolation. Rencana ini sudah direview SRE, belum merupakan bukti migrasi/restore berjalan.


## Urutan rilis0014 yang masih tertahan

Ini kontrak urutan, bukan catatan deploy telah dilakukan. Gerbang kandidat sebelumnya serta tes/rilis exact tetap berlaku; CI penuh hanya bila pengguna memerintahkan run tersebut.

1. Backup dan identitas target Beta khusus harus terverifikasi; tidak memakai dump lab sebagai backup hosted. Cadangan/restore hosted0014 belum dilakukan.
2. Seluruh web yang melayani transaksi harus memakai reader yang memahami lineage, dengan flag penulisan Ubah tetap mati. Kode baru dapat membaca baseline sebelum0014; flag mati bukan alasan menggunakan reader lama setelah ada event.
3. Terapkan migrasi0014 melalui jalur resmi setelah gerbang lulus. Selain tabel/reader, migrasi ini mengganti writer pembayaran dan jurnal kanonis; uji caller dan replay exact termasuk gerbang.
4. Verifikasi checksum, readiness, HTTPS, SHA aplikasi/deployment dan reader sebelum mengaktifkan Ubah. Baru aktifkan flag tulis untuk irisan unpaid-only yang telah diuji; fixture lokal tidak menggantikan verifikasi hosted.
5. Bila perlu menghentikan fitur setelah event pertama: matikan tulis sambil mempertahankan reader sadar-lineage atau perbaiki maju. Jangan rollback aplikasi ke e462/f1 atau menghapus schema/history. Riwayat pembayaran dan jurnal sumber tetap immutable.

Tidak ada satu langkah hosted di atas yang dieksekusi dari pengembangan prototipe ini.


## Keputusan perluasan sesudah4df: campuran dahulu, partial terpisah

Reviewer mandiri: akuntansi `audit_jurnal_hpp`, arsitektur `audit_architecture`, PostgreSQL `audit_database_isolasi`. Mereka membaca baselinefeeff, tidak mengubah kode/PG atau mengklaim runtime.

Irisan0015 yang dipilih: biaya campuran yang memiliki setidaknya satu item AP, tanpa riwayat pembayaran AP apa pun. Source dan target tetap mempunyai item AP. Setiap item kas lama tetap pada posisi yang sama dengan penerima, mode, rekening dan **bruto posted** yang sama. Tidak menambah item kas atau mengubah AP menjadi kas. Nilai akun beban/PPN boleh dikoreksi bila valid dan kas bersih nol; pembalik tetap GL asal persis, pengganti divalidasi ulang. Kontrol wajib dilakukan terhadap item hasil posting dan GL kas, bukan sekadar jumlah input. Alur unpaid seluruhnya AP tetap didukung. Checksum0014 tidak diubah; perluasan harus migrasi baru. Ini keputusan desain, belum klaim0015 lulus.

Partial ditahan sampai irisan berikut membuktikan seluruh kontrak:

- Pembayaran asli tetap menunjuk dokumen/item asal; mapping immutable hanya memproyeksikan ke versi aktif. Tidak UPDATE/copy/memindahkan payment row.
- Jangan infer mapping rantai0014 dari urutan:0014 membolehkan penghapusan, perubahan susunan dan penerima. Awal cutover memakai self-anchor physical item; pewarisan hanya eksplisit mulai migrasi anchor. Item yang belum pernah dibayar boleh reanchor baru agar akun/penerima baru tidak dibayar melalui akun lama; item berhistory mempertahankan mode/penerima/AP/posisi.
- Semua pintu SQL edit, bayar dan pembalik ikut urutan lock: authority → seluruh request hash terurut → root finansial → set dokumen/anchor terurut → baca ulang current leaf/mapping/history pada READ COMMITTED. Jangan menambah root lock setelah helper lama telah memegang document lock.
- Receipt konteks baru menyimpan requested leaf/ordinal, origin anchor, aktor, payload dan jurnal. Completed replay baru maupun legacy diperiksa sebelum guard stale. Writer lama tidak boleh sekadar dipanggil dengan alias anchor karena kontrak replay/superseded berbeda.
- Batas bruto dihitung per anchor sebagai maksimum pembayaran kumulatif neto sepanjang tanggal event, setelah pembayaran dan pembalik pada hari yang sama dikelompokkan. Termasuk transaksi bertanggal kemudian. A111k/B111k dibayar30k khususA lalu A20k harus ditolak meski total131k; bayar100→balik100→bayar20 juga tidak boleh diturunkan ke80 karena peak historis100.
- Pembayaran baru bertanggal mundur juga memerlukan pemeriksaan histori calon atau pembatasan tanggal aman. Current net saja tidak cukup. Lunas masih boleh diblok pada tahap awal.
- Lifecycle anchor mencakup ordinary posting/direct Simpan dan correction posting; blind self-anchor trigger dapat bertabrakan dengan inherited mapping. Missing mapping tidak boleh diam-diam fallback self.
- Backfill di role owner FORCE RLS/session_user postgres dapat membaca nol baris; verifikasi kelengkapan per tenant melalui fase privileged yang benar-benar dibatasi. Jangan melonggarkan RLS/grant.
- Detail, histori bayar, layar pembalik, posisi AP, rekonsiliasi dan flag-off reader harus memahami anchor. Signed events diakumulasikan sekali per anchor sebelum join leaf, bukan ke seluruh mapping historis. Restore wajib mencakup mapping/receipt/history/replay/tenant/race. Reader sebelum migrasi anchor tidak aman setelah partial pertama.

Keputusan ini membatasi irisan agar tidak membuka partial dengan saldo pembayaran yang tampak kembali nol. Tidak ada data Kledo atau produksi yang dipakai.


## Penutup desain 0016 setelah review arsitektur dan PostgreSQL

Ini kontrak implementasi berikutnya; tidak memasang migrasi, membuka Ubah untuk dokumen berbayar, atau membuktikan runtime0016. Peninjau terpisah `audit_architecture` dan `audit_database_isolasi` membaca kontrak dan source aktual. Tidak mengubah checksum0014/0015.

### Lifecycle dan urutan kunci transaksi

Pilihan akhir desain adalah wrapper **kedua** pintu publik `simpan_draf_dokumen_biaya` dan `posting_multibaris_biaya`, dengan signature dan semantik receipt lama. Private base hasil rename tidak mempunyai EXEC untuk PUBLIC, staff atau identity. Wrapper melakukan otorisasi dan request-lock, kemudian ROOT finansial dan own-document sebelum private base. Direct orchestrator aktual sudah mengambil kedua request hash Simpan/Post lebih dahulu, sehingga tidak membutuhkan perubahan urutan UI atau simpan tambahan. Ubah0016 memakai private base setelah ROOT dan seluruh set hash dokumen/anchor/target terkunci terurut; UUID target harus dibuat sebelum set tersebut dihitung.

Review independen menemukan contoh siklus yang harus ditolak, bukan sekadar dianggap aman karena ROOT sama: T1 Save(kS) memegang ROOT+Doc; T2 Post(kP) memegang requestP lalu menunggu ROOT; T1 Post(kP) menunggu requestP. Guard yang baru diperiksa sesudah request-lock terlambat. Karena itu **sebelum menunggu request key**, bila backend sendiri telah memegang namespace ROOT atau dokumen, semua request hash yang diperlukan harus sudah dimiliki dengan granted ExclusiveLock. Jika belum, operasi baru menolak22023. Pemeriksaan hanya melihat PID sendiri, namespace, resource dan mode tepat pada `pg_locks`; shared lock tidak cukup. Guard ini berlaku pada Save/Post/Edit/Pay/Reverse, bukan hanya direct helper. Compound sah harus prelock semua request key sebelum ROOT. Jangan menjanjikan komposisi lintas root/bulk arbitrer.

Guard ROOT tambahan menolak ROOT baru bila document-lock sudah dipegang sebelum ROOT tersebut. Urutan keseluruhan tetap authority → semua request key → ROOT → seluruh hash document/anchor/target terurut dan dedup → revalidasi READ COMMITTED. Completed receipt identik boleh kembali sesudah autentikasi dan normalisasi/pencocokan actor+payload, sebelum validasi leaf/katalog/periode atau guard operasi baru. Replay tidak memperbaiki metadata yang hilang.

Ordinary posting baru menerbitkan SELF mapping atomik bersama posting. Replay posting hanya memvalidasi mapping yang sudah ada. Draf belum posted tidak diwajibkan memiliki mapping. Posting melalui koreksi membuat pewarisan eksplisitnya sendiri, bukan memanggil wrapper target yang akan memperoleh ROOT lain. Semua pintu publik lama harus tetap menghasilkan invariant lengkap atau menolak atomik.

### Mapping, receipt dan pembaca

Backfill baseline memakai SELF per physical item; jangan infer urutan versi lama. Mapping immutable memuat tenant, root, physical doc/item dan anchor doc/item, dengan FK komposit dan anchor unik per physical version. Item yang pernah dibayar—termasuk sudah dibalik atau bertanggal kemudian—mewarisi anchor serta mempertahankan posisi, mode, penerima dan akun AP posted. Item tanpa sejarah pembayaran dan AP baru memakai SELF baru, agar perubahan penerima/AP tidak dibayar melalui snapshot lama.

Receipt konteks dibackfill untuk **setiap** PMT dan REV lama, bukan fallback ketika ctx kosong. Discriminator bayar/balik, actor, request key, requested-version/item, anchor, root, payment/journal dan payload harus tepat satu-ke-satu dengan source lama yang immutable. Normalisasi API lama dipertahankan. Deferred INSERT constraint memeriksa kesesuaian row↔ctx tanpa mengambil lock baru saat commit. Ia tidak menuntut requested leaf masih current saat commit, karena bayar lalu koreksi dalam satu transaksi dapat sah. Backfill global diverifikasi operator migrasi terotorisasi di bawah kunci authority eksklusif, bukan owner FORCE RLS yang dapat melihat nol baris tanpa principal.

Floor nilai baru per anchor adalah maksimum kumulatif signed events sepanjang seluruh tanggal, setelah event satu hari digabung, termasuk tanggal kemudian. Pembayaran baru mengecek timeline calon serta batas tanggal terhadap reversal terakhir existing. Contoh A111k/B111k dibayar30kA: A20k ditolak meski total cukup; A50k menyisakan20kA dan111kB. Bayar100k→balik100k kemudian→bayar20k tetap memiliki peak100k, sehingga usulan80k ditolak. Dokumen seluruhnya lunas boleh tetap diblok pada irisan awal; UI harus menyatakan cakupannya.

Pembaca0016 menggunakan view owner non-BYPASS dengan FORCE RLS base, explicit tenant predicate `konteks()`, `security_barrier=true`, SELECT saja bagi staff, tanpa security_invoker. Table dan seluruh column SELECT item/payment base dicabut dari A/B/PUBLIC; tidak ada jalur inherited role. Gate lama mensyaratkan base SELECT sehingga health503; raw query lama gagal42501. Ini **bukan** jaminan semua endpoint lama503 atau tidak menulis: writer SECURITY DEFINER masih dapat menerima old POST dan wajib menjaga invariant. Marker schema tidak boleh fallback15 bila pemasangan0016 parsial.

Semua daftar/detail/eligibility/form bayar/pembalik/histori/posisi dan kontrol memakai reader sadar-anchor. Signed payment events diakumulasikan sekali per anchor lalu digabung ke leaf, tidak ke setiap versi. Histori menampilkan requested-version dari ctx; pembayaran tidak diklaim terjadi pada versi pengganti. Missing mapping atau ctx menolak, tidak menghilangkan baris lewat inner join diam-diam. Rollback14/15 sesudah anchor0016 tidak aman: penghentian tulis tetap memerlukan reader 0016.

Gerbang pembuktian berikut: contoh per-item di atas; legacy dan V2 replay; missing-map/ctx; duplicate allocation; kasus future/reversal/hari yang sama dan pembayaran mundur; dua arah race edit/pay/reverse serta compound request-lock; old reader/raw permission dan old POST; tenant/role/period; restore mapping+ctx+view+ACL. Belum satu pun hasil0015 disebut sebagai kelulusan0016.


## Implementasi0016 lokal setelah kontrak

Arah desain di atas kini memiliki source SQL/wrapper, gate, reader, UI dan tes pada cf2c373; bukan lagi desain saja untuk partial. Satu penulis root, review mandiri akuntansi/DB/BE/arsitektur/FE/UX/AppSec/SRE; reviewer tidak diklaim mengeksekusi tes pemilik. Pembentukan anchor/ctx dan pre-request guard termasuk pintu jurnal kanonis diuji terarah. SQL juga menyamakan batas jumlah item asal dengan UI pada dokumen berhistory. Completededitreceipt memeriksa completeness tanpa repair. QA browser belum selesai pada checkpoint ini.

Scope lunas tetap tegas: sumber yang seluruh utangnya sudah lunas tidak menerima Ubah pada irisan ini. Sumber parsial boleh dikoreksi hingga tepat floor pembayaran dan menjadi Lunas; pembalik dari leaf dapat membuka kembali utang. Tidak menghapus atau memindahkan pembayaran/jurnal. Tahapan/data nyata/hosted tidak disentuh.


## Penutupan QA0016 dan patch konteks4ee

Kontrak parsial diimplementasikan padaCF2 dan diuji mandiri17kelompok HP/desktop; bukan lagi rancangan saja. P2 yang ditemukan UI bukan angka ledger: layar bayar belum memperlihatkan nomor/versi/item. Patch4ee menambahkan markup escaped dan aria dari metadata berizin yang sudah tersedia, tanpa input/query/SQL baru. QA5kelompok baca-saja, FE/AppSec source dan UIpixel menutupnya; tidak ada posting ulang. Seluruh budget unik tetap2Edit/1Pay10/1Reverse30. Ledger dan pembayaran asal immutable, sisa131→121→151, floor40 setelah reversal. Detail metode bukti dan attemptharness/transport dipertahankan di laporan QA serta CI-TERTUNDA.md.

Lunas tetap batas produk tersendiri. Rollback sesudah16 wajib reader16-aware; flagoff menghentikan Ubah sambil tetap membaca. Tidak merilis, memigrasi data hosted atau melewati gerbang CI dari hasil lokal ini. Arahanpush/deploy baru ditangani melalui pemeriksaan gerbang, bukan dianggap fullCI telah diotorisasi.


## Rollout aktual

Reader81/Ubah0 terlebih dahulu terbukti sehat pada schema13. Backup internal yang benar-benar dipulihkan kemudian dicocokkan lagi dengan sumber yang dibekukan, migrasi14–16 sekali/atomik per tahap, lalu hash41tabel lama/3sequence, gate/konteks/AP/isolasi diverifikasi tanpa transaksi bisnis baru. Konfigurasi jeda dikembalikan persis semula dan Ubah1 diaktifkan melalui deployment c63d6e34 SUCCESS. Jurnal dan pembayaran asal tidak ditimpa. Setelah16, rollback readerlama tidak aman; gunakan reader81/Ubah0 atau perbaikan maju. Bukti backup adalah pra14 dalam klaster yang sama, bukan klaim restore pasca16/lintas klaster.


## Kontrak0017 allcash lokal

Sumber sejak awal seluruhnya bayar langsung, seluruh rootitemlangsung dan tanpa PAY jangkar; target tetaplangsung,1–40item. Bebaskan nominal/penerima/bank/beban/PPN/tag dan susunan dalam cabang ini saja. Tanggal/nomor/root tetap, alasan wajib untuk Ubah; exactreverse+replacement/4requestkeys/ROOT-DOC/replay/receipt/SELFanchor memakai protokol16. Capability17 diperlukan sebelum UI menawarkan; mixed/AP-lunas tidak dilonggarkan. Ringkasan memperlihatkan D/K asal dan pengganti serta perubahan saldo buku D−K per rekening, juga penerima/rekening; rekening PPN sama dengan kas tidak boleh membuat delta memakai bruto semata. Ini koreksi pembukuan tanpa transfer bank. Source serta oracle independen dan preflight lokal ada di CI-TERTUNDA.md, QA browser belum selesai dan belum rilis.

Hapus kini permintaan user terpisah: plainHapus/konfirmasi sekali, transaksi keluar dari daftar aktif dan saldo laporan, catatan opsional. Ruang unpaid/partial/paid dan histori REV harus tercakup, bukan meminta pengguna membalik manual. Kontrak mirror leaf+setiapPMT+setiapREV pada tanggal masing-masing, tanpa mengubah source/pembayaran, dijaga atomik, rootlock dan fingerprint inventori. Rencana semua childrequestkeys dihitung sebelum ROOT; sesudah ROOT inventori/leaf diperiksa ulang dan konflik ditolak sebelum tulis. Semua periode event terbuka dan akun GL asli sah. Belum implementasi atau hasil uji.
