# Tim Tiga — callback fixture bersama #110

Status: kandidat privat callback QA; **belum dijalankan di native/HTTP, bukan siap rilis**.
Target integrator: `6bdfb045853ba9decac1b99f57216adbba2a2ed4` (#110).
Patch dibuat di cabang privat `laporan110/tim3-shared-callback`, parent `1d6ae7e8d4578ddfa7fe2d515b870160341cf83f`; checkout ini bukan checkout exact #110. Delta hanya menambah tiga berkas di `rebuild/qa/reports108/`. Producer dan harness exact #110 diverifikasi baca melalui GitHub resmi, bukan disalin/diubah.

## Sumber terverifikasi

- Contract v0: `libfile_fde3_f-1f6c1c72f26481918e89044ae8ad03dd_97f143682cdc8191895645f28a6c24f3`.
- Receipt v0: `libfile_fde3_f-a805eae1fee8819199d13fbd1974bf5b_97f143682cdc8191895645f28a6c24f3`.
- Git commit target: `6bdfb045853ba9decac1b99f57216adbba2a2ed4`, tree `02f389885221c5300dfc5f263a3ef5b2cb682f4f`.
- `rebuild/app/cash_historical_projection.py`: blob `fcfadb7633b8c704738a82df13fb61ad4b1aa081`.
- `rebuild/qa/period-control-next108/cash_native.py`: blob `d1cb5f719d77ec68c4415573979c7b807d24c956`.
- Receipt adalah aktual milik fixture sintetis Tim Satu Desember **2025**, sudah dibersihkan menurut kontrak; callback belum membuktikan eksekusi baru. Jangan pakai UUID lama untuk fixture baru atau membuat seed tandingan. Runner harus menyerahkan receipt aktual yang dibuatnya sendiri bila identitas fixture berubah.

## Kontrak callback

Berkas `shared_fixture_caller.py` menyediakan tepat dua fungsi publik yang diminta:

1. `verify_schema75_readonly(connect_staff_rr, receipt_header)`.
2. `verify_projection_component(connect_staff_rr, source_receipt)`.

`connect_staff_rr(role_name)` adalah factory milik integrator, mengembalikan context manager atas koneksi staf asli `lajur_pilot_a` atau `lajur_pilot_b`. Sebelum yield, koneksi sudah berada di satu transaksi **REPEATABLE READ READ ONLY** dengan session_user=current_user=role, satu actor/tenant yang sah, tanpa superuser/bypass RLS dan ledger FORCE RLS. Factory mengelola transaksi/lifetime. Callback tidak membuat koneksi, mengganti role, membuka/menutup transaksi, seed atau fixture. Seluruh baseline, source projection, pagination dan retry per staf memakai objek koneksi yang sama. Pemeriksaan A/B berlangsung pada transaksi staf masing-masing, bukan menukar principal dalam transaksi.

Invocation hanya dalam runner owned resmi: LAJUR_NATIVE_SCOPE=OWNED_ACTIONS_SOCKET_ONLY, GITHUB_RUN_ID numerik, CANDIDATE_SHA SHA40 milik build runner, nonroot dan tidak di Railway. Guard ini sama ruang operasinya dengan harness existing; tidak mengaktifkan flag hosting atau menyediakan jalur runner baru. SHA aktual runner dan SHA kontrak dicatat terpisah karena patch ini akan menghasilkan kandidat penerus.

`receipt_header` boleh receipt lengkap, minimal field `id`, `status`, `company_id`, `other_company_id`, `book_period`, `minor_per_oracle_unit`. `source_receipt` harus lengkap dengan source_pages/reversal_pages dan identitas posting aktual.

## Penempatan oleh integrator

- **Tahap normal75**: sesudah bootstrap/qualified schema75 yang sah, sebelum pemasangan pending fragment mengubah fingerprint katalog. Panggil callback normal75 dari fixture resmi yang sama. Ia menjalankan `arus_kas_provenance.read()` beserta gate schema75 dan readiness asli, serta Neraca pada snapshot yang sama. Kegagalan gate harus diteruskan; tidak ditangkap sebagai alasan pindah ke jalur komponen.
- **Tahap projection komponen**: setelah Tim Satu memasang pending fragment sesuai harness existing dan memiliki receipt normal aktual. Panggil callback komponen. Setelah pembalik resmi, panggil lagi dengan receipt yang mencakup reversal aktual, sebelum cleanup. Callback menentukan tahap dari himpunan journal_id aktual; stage ambigu/stale/tambahan di luar receipt ditolak.
- Jalur komponen sengaja eksplisit dan **belum tersegel**: raw cash reader -> provenance `_load/compose` -> producer Tim Satu `_produce` -> boundary `adapt`. Ini sama dengan protokol komponen exact #110. Ia tidak memanggil endpoint normal, tidak menyediakan fallback readiness, dan bukan bukti seal/System/caller successor atau HTTP.
- Pakai callback lewat importlib dari path QA bila perlu; folder ini bukan package aplikasi. Tidak perlu mengubah callback, producer, grant atau host untuk mengimpor.
- Jangan menyalin snapshot fingerprint receipt lama ke baseline baru agar hash lulus. `_produce` harus menghasilkan halaman aktual yang cocok dengan receipt runner, termasuk semua scope/fingerprint, dan dua pembacaan ulang stabil pada satu snapshot.

## Oracle parsial yang boleh diassert

Skala satu unit oracle = 100.000 minor. Awal 1.000; normal kas 910, operasi −120, unknown +30, arus bersih −90. Sesudah reversal resmi kas 1.030, operasi 0, unknown +30, arus bersih +30. Cocokkan source71 event/document, pembelian sumber, origin/predecessor dan alokasi pembalik terhadap receipt aktual.

Unknown +30 wajib tetap `unmapped`, classification_complete=false, requires_review=true. Tidak menyimpulkan pendanaan dari akun/memo/nominal. Angka ini **bukan** oracle penuh kas1.080/aset760. Semua hasil callback sukses tetap `status=DRAFT`, `coverage=PARTIAL`, release_ready=false, combined_successor_http_ready=false. Salah jumlah/identitas/akses/hash atau readiness melempar assertion/error dan menghentikan proof; jangan menangkapnya menjadi PASS.

## Bukti dan batas

Preflight offline 16 pemeriksaan lulus pada receipt resmi v0. Ini hanya bentuk kontrak/stage dan pemeriksaan negatif; tanpa socket, koneksi, producer, ledger adaptasi, seed atau native callback. 51 model boundary lama tidak diulang. `OFFLINE-PREFLIGHT.txt` disertakan di paket, bukan dianggap native evidence.

Callback memeriksa A tidak dapat meminta B dan sebaliknya, source A tidak muncul di cash B, retry mempertahankan halaman/fingerprint, dan Neraca/jumlah baris/jurnal pada snapshot tetap. **RR/RO census bukan pembuktian global tidak ada writer lain**, dan bukan pembuktian exactly-one reversal: runner Tim Satu tetap memiliki pemeriksaan luar snapshot mengenai satu jurnal pembalik seimbang, no duplicate writer, ACL/OID, rollback, recovery, final seal dan HTTP. Bukti normal5/reversal4/caller1/ACL2 sebelumnya tetap milik Tim Satu dan tidak dilabeli ulang sebagai callback ini.

Tidak ada perubahan produk, perhitungan, writer, host/sidebar, schema/grant/registry, Beta, role atau CI penuh. Tidak membuat fixture sementara sehingga tidak ada fixture/DB proses baru yang perlu dibersihkan. Artefak receipt sintetis tetap disimpan sebagai bukti berizin.

## Integrasi dan rollback

Integrator dapat menerapkan patch tiga file ini pada target exact #110 atau kandidat penerus yang diverifikasi. Jangan cherry-pick seluruh histori/worktree Tim Tiga. Bila ada tabrakan file QA, hentikan dan tinjau delta. Rollback menghapus/merevert tiga file QA ini saja; tidak ada migrasi/rekalkulasi/data rollback. Runner tetap pemilik adapter context-manager dan urutan pemasangan; callback tidak mengedit harness bersama.
