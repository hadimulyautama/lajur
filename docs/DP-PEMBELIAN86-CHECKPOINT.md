# Checkpoint DP Pembelian86 — 9 Desember 2026

BELUM RILIS. Beta tetap85 `7d11883`/0069. Tidak ada push/deploy/full CI
atau mutasi keuangan Beta pada fase86.

## Kandidat dan pemilik

Root satu pemilik. Worktree `lajur-dp-pembelian-des9`,
cabang `fitur/dp-pembelian-des9`, baseline catatan85 `f1abc46`.
Kontrak pada `DP-PEMBELIAN86-KONTRAK.md`. Akuntansi independen
`accounting_purchase85_order` review baca-saja selesai dua putaran.

Source70 calon: `c0b25005133930de1ae06b1f728a295f2ad3e04b25feb74c8bcb4b543faba991`.
Nomor0070 belum dipromosikan; periksa antrean registry sebelum rilis.
Ada enam fragmen di backend/migrations dan pureassembler
`rebuild/tools/purchasing70_source.py`. Shared financial writer65 hanya
bertambah scope barang dan lock akun7146099; jurnal/pembalik/DP/payment27
kanonis tetap dipakai. Metadata70 adalah nomor, versi dan lineage, bukan saldo.

## Bukti baru

- DDL/adaptor dan rollback awal PASS; source awal tersimpan per hash.
- 22 kelompok DDL/parser/batas/privasi/rollback PASS pada source e35bf963.
- Native PG18.7 ARM, genuine SCRAM principals a/b, TLS verify-full;
  container existing `bcdc46355ddf8e00217f743693921426985c7c358b04f174887efdb72be5d42b`.
- Klon milik fase `lajur_dp70_577685e` dari base69. Bukan database Beta.
  Source lama dan seluruh database/bukti85 tetap utuh.
- DP20 juta lewat RPC resmi berhasil, nomor UMP otomatis, detail/action terbaca.
- Enam penyimpanan berikut berhasil: terima60, invoice60, alokasi10,
  terima40, invoice40, alokasi10 (Rp juta), tanpa mengulang DP/master/PO.
- Pembayaran30 berhasil setelah alias sumber diperbaiki. Oracle:
  persediaan100, GRNI0, DP0, AP50; I1 sisa20/I2 sisa30. Semua jurnal seimbang;
  public saldo65 legacy untuk goods sama dengan helper70.
- Dua regresi alias benar-benar ditemukan melalui RPC dan diperbaiki:
  output parameter id vs sumber tagihan; record r vs alias penerimaan reader.
  Receipt kegagalan tetap disimpan; hanya langkah belum commit yang dilanjutkan.
- Dua P2 review ditutup: pembaca saldo legacy goods didispatch canonical;
  akun DP historis tidak dapat dijadikan kontrol persediaan, lock sama7146099.

Receipt aman di docs/qa/dp-pembelian86. Receipt transaksi lengkap ada dalam
container `/tmp/lajur-native68/dp86/{smoke,settlement}.json`; baca sebelum
melanjutkan. `settlement.alias-failure.json` menyimpan kegagalan asal.
Jangan jalankan ulang runner awal atau seed. ID intent ada di receipt repo.

Klon pernah dikalibrasi inkremental: source awal5e2732f → perbaikan alias
3bd42bb → c0b2500. Pemasangan source final segar/backup/restore belum lulus;
jangan menganggap patch fixture sebagai bukti operator rilis.

## Tersisa dalam fase yang sama

1. Koreksi/Hapus alokasi setelah lunas, rollback pengganti berlebih/fault,
   retry/payload reuse, cutoff, periode, race dan dua tenant serta regresi aset.
2. Frontend React form/riwayat/detail dan API OpenAPI/Rust tiga lapis belum
   tersambung; jangan klaim tombol DP barang tersedia pada Beta.
3. Pratinjau harus memperlihatkan dampak saldo dan satu Simpan; UI HP/desktop,
   Batal/tanpa mutasi, gagal/input tetap, ACK tak pasti/recovery diperlukan.
4. Metadata readiness70, source/target restore, rollback reader, operator,
   CI terarah exact dan gerbang resmi sebelum satu push/deploy Beta.
5. Verifikasi exact Railway/HTTPS dan dampak Website ID/EN. Hosted setelah login
   dan Safari belum diuji pada fase ini; tidak ada klaim lulus.

Tidak ada uji berat/benchmark, penulis kedua, integrasi, perubahan RBAC atau
kredensial global. Container original1280MiB/1CPU, tmpfs2GB, kapasitas preflight
cukup. OOM counter1 adalah histori lama85, bukan kejadian baru86.

## Lanjutan sesudah Mac pulih (9 Desember)

- Cargo runtime check API PASS, cache incremental0,57s; proses4136 lama sudah
  exited dan transport output tidak pulih. Receipt baru RUST-RUNTIME-CHECK.json.
- Domain Rust12 tes terarah PASS, frontend AdvanceForm6 tes PASS.
- CONTROLS-FIRST.json PASS:8 cutoff, replay/payload reuse, dua tenant/private
  helpers, tahan HapusDP aktif, pelunasanI1, dan fault setelahinverse rollback.
- FAULT-REMOVED.json: trigger dan fungsi simulasi benar-benar dihapus.
- CORRECTION-FIRST.json PASS: I1lunas dikoreksi alokasi10→5 (DP5/AP35),
  hapus alokasi2→DP15/AP45, hapus alokasi1→DP20/AP50, hapusDP→DP0/AP50.
  Persediaan100/GRNI0 tetap; kas hanya kembali20 saat membalikDP; hash seluruh
  jurnal lama utuh. Riwayat alokasi1 punya3versi. Jangan replay runner awal.
- Receipt container baru `/tmp/lajur-native68/dp86/{controls,correction}.json`.
- UI/API saat ini sudah ditulis: React dalam workspace Pembelian existing,
  CatatDP/Riwayat dari PO; AlokasikanDP dari invoice69; form, detail, aksi,
  paginasi10/20/50/100, pemilih satu kolom, guard Batal/ACK/unknown.
- OpenAPI3.1 dan tipe TS generated; LaravelRust tiga lapis. DAO70REGISTRY_SHA
  masih None sehingga tetap failclosed sampai kalibrasi native/restore.
- Source SQL baru09437aa15a00ad32c7334899e46054e1cc10d97430bffbc70aba18caeb5ba34c
  menambah dampak saldo server pada preview dan reader invoice langsung,
  serta membetulkan tautanPO menjadi /pembelian/dokumen/. Native clone tetapc0b2500
  sampai patch delta/fresh install; bukti finansial lama tidak sama dengan
  kelulusan runtime API/browser versi final. Jangan langsung mengaktifkan flags.

Tersisa: QA HTTP/browser realBFF→Rust→PG, race, periode, perlindungan akunDP,
regresi aset/payment, exact source70install/metadata/readiness/restore/operator,
targetedCI/push, rollout resmi serial dengan worker/reader/backup, dan smoke.
Belum ada push/deploy86/fullCI atau transaksiBeta. Koneksi sempat putus,
.claude tidak diubah (pertanyaan pengguna salahchat dan dibatalkan).

## Pemulihan hasil Simpan dan kalibrasi final (9 Desember, lanjutan)

- Source70 terbaru `06c93a6119977f5e0941f8578bbddd45e3ed5fb6a559c69c6ff986b6911012b2`.
  Entry point cancel-intent memakai nonce/lock kanonis yang sama, bukan mesin
  transaksi baru. Applied mengembalikan ACK lama; belum applied disegel sebagai
  cancelled, sehingga POST terlambat tertolak. Tidak ada pembalik otomatis.
- Review independen akuntansi delta pemulihan: tidak ada P1/P2 statis.
  Runtime race belum dibuktikan. Dua P2 UI reviewer (saldo palsu0 dan storage
  label rusak) serta guard isian dipulihkan sudah ditutup di sumber.
- TypeScript PASS; 14 tes AdvanceForm/Recovery PASS; Cargo runtime check PASS.
  Masih perlu browser independen390/1366 dan kontrak API end-to-end.
- Kalibrasi DDL segar+ROLLBACK pada clone69 sendiri PASS. Metadata target
  e30233b5e65b667fb43ff0ffaa5a9cfc0350e765a060051d17771ecd05a343d4,
  catalogue3aca4c64b56d9749bfec3917f65226274f2f5e3e80fb8344fc7c8cac8f17fefa.
  Seal SQL09072ecc39a6495d7ea07d35536151ac6c617180980495d87b555e6ae30745b8.
  197→200tables; tidak menulis fakta finansial; core canonical tetap sama.
- Pin09437 lama superseded. Native financial fixture masih c0b2500; jangan
  menganggapnya exact final dan jangan replay transaksi yang sudah tercatat.
- Operator source/target restore70 belum dijalankan. DAO registry None tetap
  failclosed sampai pemasangan final/pemulihan terbukti. Beta85 tidak diubah.
- Tidak ada push/deploy86/CI penuh/transaksi hosted. Website ID/EN belum
  terdampak karena kandidat belum tayang; periksa ulang saat promosi.

## Rehearsal pemulihan dan QA final (lanjutan9Desember)

- Kandidat sumber70 tetap06c93a6. Rehearsal pertama pada container akumulasi
  banyak lab gagal kapasitas: operator keluar137, OOMkill bertambah1. Tidak
  replay SQL. Rekonsiliasi membuktikan COMMITTED70, snapshot target restore
  identik, source197/target200/four sequences, target dikarantina dan freeze
  dilepas dengan token kepemilikan. Receipt kegagalan tetap dipertahankan.
- Fixture lokal bersih networknone dari backup sintetis69 terverifikasi
  dibuat untuk kapasitas500MiB/.5CPU, bukan layanan Railway baru. Bootstrap
  roleOID mengikuti prosedur fixture existing dan audit lama tidak berubah.
- Operatorfresh92d7caf958474434903c67c451b74027 PASS penuh27,757detik, puncak
  tersampel377655296byte (interval20ms), OOM0. Source197/target200+4sequence
  masing-masing restore cocok, semua197tabel lama tidak berubah,67marker,
  cleanupUNFROZEN. Minimumrollbackreader70flags0, tidak downgrade/overwrite.
- DAO registry kini dipin exact06c93a6. LinuxARM release API build PASS54,85s.
  ReactVite/TypeScriptbuild PASS,15tesUI dan3startup70+5startup69+10ingress+
  6operatorguardPASS. Hanya tes terarah; bukan fullCI.
- Nativefinal recovery: cancel-before-save, applied→ACK(tanpapembalik),
  race kedua arah yang benar-benar menunggu lock kanonis, payloadreuse dan
  tenantasing PASS. Periodetertutup preview/Simpantolak, intentusang dapat
  ditutup; periode dipulihkan, hashjurnal/baristetap. Seluruhnya fixture.
- Runtimebrowser terpisah dalam database lajur_dp70_runtime_final (cloneexact
  primary70) berjalan user65532, supervisor380/rust381/web382, port47269.
  KombinasiDB+app lokal1280MiB, bukan klaim runtime500MiB atau RailwaySLO.
  Semua4worker0. Readiness4PASS;startupawal gagal karena dbnamepostgres yang
  ditolakguard dan uvicornbelumtersalin, bukan transaksi/gate diperlonggar.
  Dependensilokalexistingdisalin, tidakdownload; bukti percobaantetap.
- QAindependen browser sedangberjalan390/1366, login303berhasil. Belum
  klaimselesaiCRUD/unknown/browseratauSafari/hosted. Jangan seedulang.
- Railwayreadback: Beta85masihweb960b3383/DB9133dc4eSUCCESS, stagedkosong.
  GitHubfullworkflow428957709disabled_manually, tidakadafullCIbaru.

Masihterbuka: QAindependenUIactual, deltafixjikaditemukan, tesexact+CIterarah,
push/PR86, reader70onschema69flags0, drain/cadangan/migrasiBeta/restore,
aktivasi/pulihkanworkersdanSHA/HTTPS/smoke. TidakadafinancialPOSTBeta.

## Temuan browser daftarDP dan delta pembaca final

QAindependen menemukan503padaGETdocuments; reproduksiRPCprincipalasli
SQLSTATE42702membuktikan v.referensi bertabrakan denganvariabelrowtypev.
AliasSQLdiganti latest_money dan detail_path API dicocokkan routeDPnyata.
Tidakada perubahan writer/saldo/periode/ACL, dan belum financialPOSTbrowser.
Sourcefinal `fd5d77f539d91c4332cac55b8afa99039f46ef57333808d2b4040e29587700e0`,
metadata `1460f222239e5d101b20533101b5c65ca397758278e805e59354cea1a0a5938a`,
catalog `a0e209d18c81a696786aec4d44079d22e2e101c7c93183482203031f3c053403`.
DDLrollbackcalibrationfinalPASS. Source06c93sebelumnyamasihberlakudi
fixture/runtimeyangsudahdibuka; janganubahmarkeratauulangSQLpenuhdisana.
Berikut: fresh69→final70operatorrehearsal, patchhanya2readerfunctions pada
fixtureQA denganfullsnapshot/metadataexact, binaryAPIbaru danrestartpasangan
nonrootsetelahproseslamaexit, kemudianQA melanjutkanID/dataseed yangsama.
Beta85tetapaktif; tidakpush/deploy/CIpenuh.

## Gerbang lokal final tertutup — kandidat prapush

Readerfinalfd5d77f, sourceappd3caaba. QAindependen selesai6kasus/6financial
commandsChromium390/1366. Alokasi10→8→Hapus; DPdropPOST→404→reload→
cancelnonce→restore→dropACK→lookup→Ubah/Hapus; data/GLkembaliawal,
jurnalasalutuh, tenantBditolak, keyboard/menu/heading/fokussah. Seluruh
browser/proxymilikQAditutup. TidakadaP1/P2dalamcakupan; P3danbatasada
diQA86-BROWSER-INDEPENDENT.md. TidakadaSafari/hostedwriteclaim.

55berkasunit/31ASTlocalexactPASS,15UItestsPASS. Reader70padaschema69
principalA/BTLSsebenarnya64querymetadata/masingmasingPASS,0privatemarker
select/financialwrite. Operatorfinalexact500000000(request) efektif
499998720byte,CPU.5: source197/target200/fourseq/tworestorePASS21,222s,
maxtersampel382005248byte,0OOM,cleanupUNFROZEN. RuntimeUIkombinasiDB+app
tetap1280MiB, bukanSLOhosted. Tindakanunknownlama/seedtidakdiulang.

Beta85masihaktif; berikutpush/PR/targetedexact, DBreaderprofileterpisah,
rolloutresmi70flag0/drain/cadangan/restore/migrasi/aktivasi/verifikasi.
WebsiteID/ENdibacabatas: tidakadakontenLajurpadafilekontenprodukexisting,
panduanPadiFlow/TeraFlowtidakterdampak; tidakperludeploywebsitekosong.
TemuanP2PR85legacyditahanterpisah: koreksiheaderinvoiceparsialdengan
pembulatanlama, danpreviewretryDocumentFormsetelahknownreject. DPform86
memilikiattemptrefreshdanQApass; janganklaimP2legacy85selesai.

ArahanbaruPakWahid: tigaagendasetelah86adalahSATUpaketrilis (refundsisaDP,
bayarbeberapatagihan,batch/lotKonversi), dicatatdiregistrikanonis. Jangan
mulairilisberikutatauintegrasiPadiFlowsebelum86terverifikasitayang.

## Pemulihan rollout86 — 9 Desember

Web0cc185a/8d287bb6 gagal HEALTHCHECK (HTTP503), DBreaderacb5312/8b16b630 SUCCESS; schema69 tetap, tidak ada migrasi atau aktivasi70. Staged kosong setelah penerapan patchf8bd. Akar konfigurasi: globalposting0 sedangkan fitur lama1 menuntut globalposting1. Kontrak reader-stage existing85 memakai global1, kedua flag fitur baru0, empat worker0; freeze/drain kanonis tetap wajib dan bukan klaim DBread-only sebelum operator. Health/catalogue/TLS tidak diubah.

Review akuntansi independen juga menutup dua guardtanggal70 CURRENT_DATE yang tidak konsisten dengan tanggal bisnis WIB. Delta memakai CURRENT_TIMESTAMP AT TIME ZONE Asia/Jakarta pada adaptor dan perintah, tanpa mengubah zona global atau tanggal pengguna. Kalibrasi DDLrollback sintetis lulus197→200; 12 oracle batas waktu/3zona sesi dan 9 unit reader/operator lulus. Bukti lama tetap historis; final pin dan uji delta dicatat terpisah sebelum promosi.

Paket sesudah86: refund sisaDP **barang dan aset tetap** memakai mesin bersama; bayar beberapa tagihan; pemilihan batch/lot fisik konversi. Refund nyata tetap belum didukung86 dan berbeda dari koreksi pembalik tanggal asal.

Revisi WIB final: QA independen390/1366 PASS, dua siklus DPcreate/update/delete dan exactreplay; saldo neto baseline, jurnal lama utuh, delapancommandHTTP (enam baru, dua replay) tanpa ganda. Oracle12batas waktu/3zona dan 12file unit delta PASS. Operatorexact499998720byte/.5CPU PASS source197→200, empatsequence dan fakta lama utuh, source/targetrestore PASS, UNFROZEN;21.793s, maksimum sampel389427200byte, OOM0. RuntimeSTART6 memakai binary e13bdf250cd6b4f624841a36ae626403bed7845534a290bb27ae417a7545284c, fingerprintb0daba5e3aa9a7cad41f43ff4b2e0c580e89ec437a99b47d697dc0f118ca8a94.

Diagnosishealth baca-saja pada subprocess resmi Beta: global1→200, global0→503 (dependencyfitur lama pertama, line227), dikembalikan1 dalam subprocess→200; tidak mengubah proses layanan. Tiga percobaan awal diagnosis gagal assertion/CApath dan dipertahankan sebagaiFAIL, bukan bukti pass. Konfigurasi pembetulan akan mengikuti reader-stage existing; tidak ada perubahan health/catalogue/TLS.

Safari/WebKit, browser tengahmalam dan hosted login/write belum diuji; oracleSQL memakai clocktetap untuk batas WIB. Semua browser/proxy QA ditutup. Source69reader A/B revisi PASS64kueriperrole, SSLverifyfull dan0privatemarkerSELECT. Beta belum migrasi70; baru boleh promosi setelah checks exact dan gerbang resmi.

### Pengaman restart dan pengguna lama sesudah70
Sebelum migrasi, fixture membuktikan aset_gate62.system_catalogue masih mengembalikanSystem69(3e897...) walau ready69 sudahdelegasi70 dan katalog aktual8add...; ini bukan insidenBeta. Delta2baris sesudahreadyverified memilihSYSTEM_AFTER70 melaluiFOOTPRINTpublik. Tidak menggunakanexpected_system_catalogue padajalurpublik karena markerprivat, tidakmengubahSQL/ACL/health. Reviewindependen tanpaP1/P2;21unitterarah (termasuk4baru legacy/69/70/partial) PASS. NativeSystem70-CATALOGUE-AFTER PASS:4pemeriksaanroleA/B pada69/70,2jalurstartup,0private-markerSELECTpublik/0posting/0rolechanges. Dua kegagalan awal harness terkaitownerberkasfixture danclientcertdefault saatUIDdrop, diperbaiki urutanproses tanpa perubahanizin. UI/WIB/SQL/migrasi sebelumnya tidakberubah; bukti itu tetapberlakuuntukkomponennya.

Reader8819/05a sudahditerapkan tetapi webmasihBUILDING dan70off, skema69. KandidatpengamanSistem harusmenggantikannya sebelummigrasi/aktivasi. Jangan mengulangpatch8430 atau menganggapbuildreader sebagaiaktivasiDP.
