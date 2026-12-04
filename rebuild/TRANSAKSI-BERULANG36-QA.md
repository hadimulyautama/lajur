# QA Transaksi Berulang36
Baseline live47/schema35. Kandidat cabang fitur/transaksi-berulang-des4; exact SHA dan manifest ada pada receipt akhir serta PR. Status sebelum push/deploy: **KANDIDAT**, bukan fitur online.

| Cakupan | Bukti | Status/lingkungan |
|---|---|---|
| Kalender/form/worker/sharedmanual/shell | unit terarah berbasis path, checkpoint79 dan delta2 | PASS lokal, exact akhir menunggu |
| Template nolGL/posting/replay/race/tenant/ACL | CORE12 | PASS PG18.7 native sintetis |
| Collision/akun/periode/penanggungjawab/JanFebMar/koreksihasil | DELTA10 | PASS sintetis, akun/periode dipulihkan |
| Tick async terkendali |3target tepatsekali, tickulang0, stop0, koneksiakhir0 | PASS, bukan timer |
| Cancel/edit vsrun dan revoke |3kasus | PASS sintetis, membershipdipulihkan |
| QAindependen database | roleA/B READONLY/RR/TLS, receipt→manual→canonical, netJan0, snapshot100000/200000/200000, isolation | PASS independen; tidak mengulangwriter |
| Entry/Save/Ubah/Hapus/Batal browser |16kasus,1366/390/390NoJS | PASS Chromium sintetis |
| Visual/keyboarddelta | checkbox22px/pickerdisabled/Batal,390/1366 | PASS, UIvisualindependen reviewterlingkup |
| Recovery serverexception dan HTTPabort | keytetap/noautoPOST,303→abort→Back→statusGET | PASS, wrapper fault hanyaQA |
| NormalSave dan manualregression | penandabersih/newidentity, Ubah/Hapus berjejak | PASS Chromium/PG, netmanual0 |
| Scope penanda |8kasus GET-only aktor/tenant/modul/root/kind | PASS Chromium sintetis |
| Rawfinal36 rollback |86tabel/3seq identik | PASS fixture35 terpisah |
| Sealedoperator backup/restore/install/idempotent/rescue |7,507detik; old85nonregistry/3seq tetap, registry32→33,2tabelkosong, quarantine | PASS sintetis dan review24hash independen |
| Reader36 FLAGS0 sebelum/sesudahschema |health200, oldprotected401, newhidden404, noworker | PASS ASGI/PG sintetis |
| Hosted setelahlogin/timer nyata/SafariWebKitfungsional | belum ada bukti | BELUM DIUJI |
| CI penuh | hanya perintah eksplisit per-run | TIDAK DIJALANKAN |

Tidak ada transaksi nyata/Kledo/Flow/layanan lain diubah. Tidak ada infra baru. RUNNER0 wajib pada bootQA; tick dipanggil terkendali. OperatorBeta namespacebaru, cadangan tetap di DBservice, tanpa unduhdump atau restore di atas source.
Minimumrollback setelah36 reader36 UI/RUNNER0; histori36 tetap. Catatan operator: backup-summary.tables=85 labelwarisan; guard/snapshot/proof aktual86tabel. Bundle tetap frozen seperti yang direview/direhearsal.

Batas: bulanan interval1–12, bukan prepaid/otomatis membayarbank/harian/mingguan. Jadwal baru hariini/future; ritme dikunci sejak percobaanpertama. Ubah hanya kejadian belumdibukukan; Hapus jadwal menghentikan berikutnya tanpa membalikjurnal lama. Jurnalhasil dapat Ubah/Hapus melalui mesin35, pembalik berjejak dan periode sah.
