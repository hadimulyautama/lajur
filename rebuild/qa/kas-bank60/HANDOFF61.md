# Kas & Bank0061 — penutupan P1 pada exact#71

**Status: paket fitur siap diintegrasikan, belum siap deploy.** Tidak ada push, deploy, hostedDDL, data nyata, fullCI, impor, BankFeed atau kas fisik. Root integrator memiliki wiring produksi, readiness/operator, pemulihan dan slot rilis. Main/web bersama/gate/startup0060/verify_pilot/SQL0060 tetap byte-identik dengan eeb26af.

## Source dan batas kepemilikan

- Baseline exact#71: `eeb26afecb29498e1ed0118948e0d288a8a1d7ec`, skema0060. Empat commit fitur lama hingga96734ee diterapkan tanpa konflik, base lokal tahap ini `b1fde98c77e38f4fb750845b5058845c1a564252`.
- Worktree milik tim: `lajur-kas-bank-schema60-des7`, branch `audit/kas-bank-schema60-des7`. Tidak mengubah worktree integrator/primary.
- `0061` reservasi internal Jimmy. SQL final kandidat `rebuild/migrations/0061_rekonsiliasi_bank_manual.sql`, SHA256 **bae445211c261105015615ede952592bbf7348a3522bb4080f3aef661fbe3a53**. Body bisnis juga pada draft existing; file formal menambah fungsi metadata registry.
- Berkas fitur: reader/API/tampilan/router existing dan helper baca `rekonsiliasi_bank_sumber.py`. Router masih QA-only dan tidak didaftarkan main. Jangan mengaktifkan flag fixture di Beta atau membawa factory/proxy QA ke aplikasi produksi.
- Fondasi lifecycle/nomor ditahan setelah reviewer mengidentifikasi dependensi baru; diteruskan setelah Jimmy mengonfirmasi Ahmad telah diberi kabar. Draf sumber awal belum dipasang sebelum konfirmasi.

## Tiga kontrol yang ditutup

| Kontrol | Perilaku final kandidat | Bukti baru |
|---|---|---|
| Salah tanggal/nominal/referensi atau duplikasi bukti | Rincian `/kas-bank/{akun}/rekonsiliasi/bukti/{id}`. SatuRPC koreksi membuat bukti pengganti dan event hubungan secara atomik, atau membatalkan bukti dengan alasan. Asal immutable, masih dapat dibaca. Bukti pensiun tidak punya sisa aktif/pilihan matching. | lifecycle43, HTTP19, browserHP, edges15 |
| Alokasi aktif saat koreksi bukti | Tolak termasuk parsial; pengguna harus membatalkan grup secara eksplisit. Tidak memindahkan alokasi, tidak menulis pembalik GL. Replay mempertahankan ID/nomor/revisi; kegagalan menggulung bukti/event/receipt/counter. | lifecycle43, cancel-source5, semua142fakta11 |
| Sumber matched dibalik/dikoreksi/dihapus | Inverse hubungan `nomor_jurnal37.asal_jurnal` existing, ditambah relasi pengganti eksplisit bila SELECT diizinkan. Tab Bank mengikuti **alokasi aktif**, tab Jurnal mengikuti sumber langsung. Status tampilan `perlu_tinjau` terpisah `status_alokasi`. Asal→pembalik→pengganti terlihat di daftar, rincian dan audit. | source11, cancel-source5 |
| Nomor operator | `BB-YYYY-NNNNNN` bukti bank dan `RC-YYYY-NNNNNN` grup pencocokan, unik per perusahaan, berbeda dari referensi eksternal. Nomor tersimpan di bukti/group dan receipt, terlihat di daftar/detail/pilihan/audit/konfirmasi batal. Pengganti memperoleh nomor baru; pembatalan tidak mengganti nomor asal. | lifecycle43, HTTP19, browser |
| Konfirmasi matching | Tanggal, arah dan nilai kedua sisi; alokasi dan sisa sebelum/sesudah **seluruh pilihan** termasuk satu jurnal ke dua bukti. Belum tersimpan sampai konfirmasi eksplisit. | preview native dan browserdesktop |

`source.links` tidak melonggarkan ACL. Bila sumber/pengganti tidak seluruhnya dapat diverifikasi, penanda cakupan diteruskan ke daftar, detail dan pasangan audit. Hubungan pengganti NULL tidak diklaim berarti tidak ada pengganti. Koreksi dokumen tidak otomatis membalik payment anchor yang tetap berlaku.

## Penomoran/audit: pemakaian kontrak existing

Pola existing0037:145–170,0043:218–225 dan0058:282–287 ialah receipt/recheck, lock, UPSERT counter tenant/tahun, identitas immutable dalam transaksi yang sama. Kandidat mengikuti pola itu. Tidak memakai MAX+1 atau counter per rekening. Shared authority→request→account lock dan receipt/revisi existing dipakai ulang; counter row UPSERT menserialisasi lintas rekening.

Allocator `_alokasi_nomor_jurnal37` **tidak cocok untuk bukti nonposting**: ia memerlukan lajur.jurnal dan sumber kanonis serta menyimpan FK jurnal. Menggunakannya memerlukan jurnal fiktif atau mengubah kontrak lama. Audit_draf/posting/rekening juga terikat domainnya; receipt privat tidak cukup sebagai fakta pembatalan bukti yang dibaca. Karena itu ada dua tabel domain minimal `kas_bank_nomor` dan `kas_bank_bukti_peristiwa`, bukan layanan generator/audit global baru. Nomor, body, ACL dan data lama tidak diubah. Counter tidak diberikan SELECT/DML kepada runtime; helper tetap privat. Tidak ada sequence baru.

## Delta native final dan pin integrator

Baseline dibangun dari source resmi, PG **18.7/180007**, locale en_US.utf8, renderer0060SHA20398a20e987ad3bcf5d844f1ef5e25e1cf12d1d9728f0890c542c5faba9f07d. Seluruh **49/49** pemeriksaan baseline0060 lulus sebelum pemasangan0061. Ada57 marker dan142tabel. Ini bukan penerimaan baseline0059 saja.

Setelah0061:150tabel,58marker; **8tabel,11fungsi,18FK,16indeks baru**. Dari13FK ke parent lama timbul26RItrigger; ada1guardrekening eksplisit. DDL rollback dahulu lulus, kemudian pemasangan sekali; seluruh142fakta tabel dan4sequence lama tetap identik. Body/kolom/ACL/fungsi lama tidak diubah.

Hanya satu dari49query predecessor berubah, querySHA `8d9fd00593e006f10ac1b71a6304401e895d2d052f5bb3d26f92698c3bc4658f`:

- priorSystem: `cca06873da73f8f9aabbd2ecd9489b7e4033e610920c9e20c45c4b84610b80e2`
- finalSystem: `99c3108b6bbc576f8a4edb0011cb2b598b4c7100ab572bf70f7d13c07ca12766`
- coreafter: `d44d965cbaaadc1cf052131df3ec4e1445ee33a317a646f127698a3ece48a587`
- modulecatalogue: `7386c47ff58a6c0c4fabf8ac2bb0a2fb1531fdd0ee635b049ac2647487802784`

`registri_rekonsiliasi_bank61()` mengecek tepat57 predecessor sourceSHA +jumlah58, lalu mengembalikan ownSHA. Identity/A/B hanya EXEC metadata; tidak mendapat SELECT migrasi_modul. Perubahan predecessor row terbukti menghasilkanNULL. Footprint/ready produksi tetap pekerjaan integrator; **jangan menyalin predicate identity+RRRO `local_gate61` ke humanRCwriter/System**.

## Bukti yang benar-benar dijalankan

| Receipt | Hasil/scope |
|---|---|
| baseline60-result.json |49/49 exact0060; juga source59 prerequisite47/47, bukan substitusi |
| lifecycle-delta-result.json +lifecycle-contract.json | DDL rollback dan strictdelta final8tabel/11fungsi; seluruh142lama/4sequence preserved |
| lifecycle-result.json |43 native: dua tenant, nomor/retry/concurrent, alokasi parsial, pengganti/batal, rollback, lock periode, larangan lintas tenant, transfer dua kaki, fee tanpa GL, privatehelpers/registry |
| source-review-result.json |11 native: jurnal−100000 dikoreksi ke−90000 lewat RPCmanual resmi; alokasi lama tetap, warning kedua tab/filter/detail/audit, RC/link dan isolasi tenant |
| source-cancel61-result.json |5 native: batal grup terdampak menghilangkan warning aktif, alokasi grup sehat tetap, historis RC+pasangan+hubungan tetap |
| http61-result.json |19 realnative HTTP: session/principal/CSRF/Origin/company, deep links, formkoreksi/retry, readonly/viewer |
| edges61-result.json |15 account/role/period: archive+rename, pindah induk ditolak, inactivefreshwrite, periode, replay, revokecontext; metadataaudit berbeda dari GL |
| browser-integrity61-result.json |11 finalreadback: satu jurnal existing→dua bank pada rekening/arah/IDR sama; fee tidak matched; cancelHP berjejak;8jurnal16baris tetap; jendela baru manual/cocok/batal menjaga seluruh142tabel+4sequence |
| units61-result.json |13 unit terkait PASS; tidak ada fullCI |

Browser resmi Chrome benar-benar dipakai pada aplikasi kandidat melalui loopback18875: preview+confirm2×Rp75 ke jurnal existingRp150, feeRp5 tetap belumcocok; HP390×844 menampilkan kartu, filter, asal→pengganti dan form; allocatedevidence menahan koreksi; pembatalan bukti sintetis dari HP tersimpan. Lebar dokumen390 sama dengan viewport390. Screenshot tampak di chat. Proxy membufferASGI: **bukan benchmark streaming atau browser produksi**. Mockup HTML dari render aplikasi disanitasi, tanpa cookie/CSRF/key, form/tombol dinonaktifkan.

Keterlacakan harness: seed awal salah tipe nominal ditolak aman sesudah tiga jurnal lain selesai; receipt seed direadback, tidak diulang/direset. Salah APIrollback dalam konteks transaksi memicu rollback normal; lanjut lewat lifecycle_qa_continue.py setelah checkpoint ditinjau. Accountedge terakhir semula membandingkan semua sequence walau rename sah menambah audit_rekening; dipisahkan dan diuji bahwa hanya audit_rekening maju1, GL dan tiga sequence lain identik. Receipt tidak menyembunyikan continuations ini. Factory dependency unit mula-mula tidak diPYTHONPATH; perintah terkoreksi13PASS. Tidak ada operasi dengan hasil belum pasti.

## Sisa gerbang root sebelum promosi

1. Gabungkan patch fitur ini. Kalibrasi successor **di atas source60**, jangan pin/guard lama dilonggarkan. Registry final/sourceSHA harus sama, inventory8/11/18 diperiksa; footprint partial-install independen flag.
2. Root mengerjakan main/router formal, pemisahan izin baca histori/tulis, gate0060 ready+async dispatch, verify_pilot System baru dahulu dan role_login humanNOLOGIN fallback. QA factory/proxy/env tidak boleh menjadi wiring produksi.
3. Operator migration/resume/noop, backup+restore final150tabel dengan principalOID sah, dan rollback reader successor dengan tulis0. Bukti physical0059 lama bukan kelulusan restore0061. Tidak menghapus bukti/FK/trigger untuk rollback.
4. Regression alur **berisi data** NeracaSaldo6total/CSV, CetakBiaya dan PPNPembelian60 create/correct/delete/replay pada wiring final. Pelestarian142tabel pada matching lulus; belum mengklaim seluruh alur produksi ketiganya lulus setelah integrasi.
5. Root/Jimmy cek ulang registry/antrean0061 dan atur slot tunggal serta persetujuan formal. Tidak ada deploy mandiri.

Repro localowned saja: buat container baru dari imagePG18.7 yang tercatat, networknone, /candidate mountreadonly; bootstrap60.py→lifecycle_readiness61.py→lifecycle_qa.py→source_review61.py→http61_qa.py→source_cancel61_qa.py. Gunakan folder dan DBbaru; script berhenti bila receipt ada. Jangan reset/replay operasi pada lab existing. Script integrity61_final juga memerlukan browsercase dan account-edge receipts; ia verifier runini, bukan bootstrap umum.

Lab current `lajur-kas-bank61-lifecycle-qa`, id48b1a03a84b536a7301cbb3e13154e7d89a18ebbed92d35841e5cec98ea0ad88, localpostgres standardDATA, networknone/noports. Labprelifecycle `lajur-kas-bank-s60-qa` dipertahankan untuk bukti terdahulu6table, jangan dianggap final. Proxy18875 dan tab QA telah ditutup; tab/proses tim lain tidak diganggu. Snapshot/privateauth/backup/PGDATA tidak termasuk paket.
