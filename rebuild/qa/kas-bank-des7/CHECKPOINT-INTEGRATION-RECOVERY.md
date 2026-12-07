# Kandidat bank manual: readiness, restore, integrasi — 7 Desember 2026

Lanjutan80253cb5, **lokal sintetis; belum rilis**. Pin baseline, shared registry, numbered migrations dan app.main tetap utuh. Impor/kas fisik/BankFeed di luar scope. Tidak push/deploy/hosted write/fullCI.

## Delta readiness terisolasi

Golden59 bersih sebelum draft tetap47/47 +core PASS. Proof DDL membandingkan142oldtablehash/4sequence/globalroles/registry/ledger sebelum-sesudah: seluruhnya sama. Delta tepat6tabel,7fungsi,14FK;11FK ke tabel lama menambah22parentRItrigger: perusahaan4,rekening8,pengguna6,jurnal2,baris_jurnal2. Tambahan eksplisit pada tabel lama hanya1guard rekening. Body tujuh fungsi dibandingbyte dengan SQLdraft, seluruh fungsi/kolom/ACL/constraint lama unchanged. RLS/FORCERLS, ACL/owner/index/trigger/FK semantics dicakup. Tidak menerima wildcard tambahan.

`candidate_gate.py` hanya dalam QA composition. Ia memeriksa47queryfrozen, tepat1override terikat hashquery+expectedlama (check22), coreafter+INDEX_READY, katalog6tabel7fungsi dan tujuh kelompok metadata lengkap. Duplicate row tetap dipertahankan dengan canonical sorting, bukan dihapus. SHA manifest kandidat `7c8f135f84f9dc76db67b7b347643b7787cb8530a7aca65a78caa84669d2767c`. Ini bukan penggantian baselinepins atau kontrak rilis bersama.

Identity aktual: session_user=current_user=identity, UTF8, search_path=pg_catalog;4core roles/schemaowner/membership, binding A/B tepat2pada2perusahaan actualOID, semua humanprincipals leastprivilege; helperSystemread-only dan denial3RPC baru untuk identity/executor/System. Negativeidentity6PASS: missingB/samecompany/OIDdrift ditolak; viewer adalah izin bisnis, bukan kegagalan installation. Semua148facts dipulihkanexact setelah probe. Review independen read-only menutup gap source; bukan persetujuan deploy.

## Restore di klaster terpisah

Primary PGDATA shutdown tidak direset. Coldarchive fisik source hanya dibaca; dua salinan di container recovery terpisah lolos pg_checksums:0bad. Physical restore mempertahankan148tabel/4sequence/security/roles/actualOID. Historical matchreceipt yang sudah dibatalkan direplay: receipt sama, cancel tetap ada, tidak reaktif. Freshhumanmanual+retry diuji rollback-only; snapshot sesudahprobe identik. Tidak rewrite OIDhistori.

Checkpoint SQL juga direstore ke klaster baru denganerrorstop. Data148tabel,4sequence,definition/security/registry/ledger dan roleattributes sama secara semantik; satu currentprincipalOID berbeda. A/B kebetulan memperolehOID sama karena urutan CREATE; itu tidak membuktikan seluruh bindings benar. RPC principal yang benar-benar mismatch lulus pada physicalcopy tetapi ditolak pada logicalcopy (P0002). **Dump SQL ini belum pemulihan identitas yang usable penuh.** Jangan rewrite history/bindings sembarang untuk meloloskan tes.

Digest trigger mentah helper lama berbeda karena SQL ORDER BY mempunyai ties. Semua2109rowtrigger multiset identik, termasuk multiplicity. Rawdigests tetap dicatat; pembandingan restore/kandidat baru mengurutkan seluruh baris JSON secara kanonis. Frozen47queries tetap utuh.

## Aplikasi kandidat dan rollbackreader

FactoryQA menyalin route/middleware/exceptionhandlers baseline ke komposisi tersendiri, tanpa mutasi routerutama/gates. Strict successor dependency, Host/origin/CSRF/tenantrole/RLS/freshness tetap berlaku. POST bisnis hanya polaexact empat route rekonsiliasi dengan methodPOST; auth tetap memakaiguardexisting. Modebaca default menutup businessPOST, menyembunyikan mutationcontrols dan handler sendiri juga menolak write. Bukti/receipt/FK/guard/histori tetap dipertahankan. Jangan menjalankan factory di interpreter bersama aplikasi lain: environment/connector injeksi hanya prosesfixture tersendiri.

QA35PASS: accountentry→recon, GETjurnalcanon200/foreign404, settingsformread, hostguard, CSRF/nonASCII/stalecompany, viewer, stream stale dibuang, readrollbackhealth/history+4POSTblocked, RLS/FORCERLS/guard/RPCACL/functioncost/extraobject/coreRItrigger drift503, seluruh148table+4seq dan readiness kembali sama. Delta4PASS:PUT/deeppathditolak, signedchoice+ordinal, directhandlerreadflag. Unit41PASS, bukanfullCI.

**Batas compatibility:** tautanrekonaktual `/jurnal/{id}` +Back teruji. `/jurnal-manual`, `/jurnal-umum` dan beberapa source-domainreader masih mempunyaiguardinternalfrozen yang menolak delta baru; belum dinyatakan seluruhmodul kompatibel. Jangan globalmonkeypatch. Rekonsiliasi baseline baru +adapterreaderscoped diteruskan sesudah paketaktif.

## Browser satu jurnal ke dua bank

Browserresmi memakai komposisinyata, bukan HTMLmock: jurnal yang sudahada Rp20.000/baris2 → duastatementmasuk Rp10.000+Rp10.000, rekening1132/IDR/samesign. Preview tanpa write, konfirmasi manusia,1group2allocations, kedua bank dan jurnal `Sudah cocok`, sisa0. Fee bank−Rp5 tetap `Belum cocok`, dialokasikan0.142oldtables/4seq/ledgeridentik: **0autojurnalfee/adjustment**. Jurnalcontoh adalah canonicalcounterjournal existing dari fixture (HapusBiaya); ini proof memilih baris kanonis tertentu, bukan policyadoption untuk seluruh siklus koreksi sumber.

Pilihan awal ambigu arah diperbaiki:labelnative sekarang memuat Masuk/Keluar+signedamount+ordinal. Desktop1366table, HP390cards/nooverflow, journalGET/Back/audit2linkskejurnal sama. Screenshot ditampilkan di chat. TransportloopbackbufferASGI bukan benchmarkstream. `preview-manual-bank.html` adalah preview hasilsintetis mandiri tanpaauth/server/Beta.

## Reproduksi source-only dan gerbang lanjut

`portable_reproduction.py` dijalankan pada klasterbaru port5435: source0001–0059→47/47→draft→**manifest kandidat identik**→strictidentityready. Tidak membutuhkan goldenbackup atau dataBeta, tidak repin. `portable_demo_seed.py` menolak occupiedledger; seed dua jurnal sintetis seimbang dilakukan eksplisit lewat writerexisting SEBELUM matching, terpisah dari rekonsiliasi.

Tindaklanjut: paketgabunganaktif selesai → Jimmy memberi exactSUCCESSbaseline baru/slot → rebaseisolated+reconcilemetadata → formal nomor migrasi/registry/successorreader/rollback/drain → targetedgates+dua tenant → rilis oleh pemilikslot. Ini kandidat review, bukan klaimlive.

## Cleanup dan checkpoint

Mode browser diganti READ, rollback sesudahmatching5checksPASS: hasil cocok+fee/histori tetap terbaca, controls hilang, POST503, jurnal tetap200. Proxy18875 dan empatserverPG(physical59/logical59/golden59/portable59) sudahSTOPPED. Container `lajur-kas-bank-d7-recovery59` tetapidle/tail, networknone/tanpaport, agar seluruhtmpfsPGDATA utuh; jangan stop/resetsebelumreviewkelanjutan. Primarycontainer lama tidak diubah.

Coldcheckpoint kandidat setelahbrowser disimpanprivat0600,77352960byte, SHA256 `be9f31331a91556d95ccbc500840b585b70ec3d238354fa46f462738aa2e1d83`. Tidak diupload/dibundel. Restorefisik prosedur di atas sudahteruji; archivebaru ini belumdirestoreulang. Tidak ada operasifinansial takpasti yangperlu diulang. Lihat cleanup-recovery-result.json.

RuntimeQA memakai image lokal `lajur39-native-v3qa:v3-probe-c346fa5998c8` (imageID14599cc…), tanpaRepoDigestpublik. Handoffsource/preview/reportportabel; operator tetapmemerlukan imageQA PG18.7 yangdiotorisasi untuk mengeksekusi ulang. Tidak ada pushimage.
