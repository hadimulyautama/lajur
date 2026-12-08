# Implementasi register operasional — handoff terisolasi, belum deploy

7 Desember2026 Asia/Jakarta. Lanjutan `e44a11714617712253c9cfef1b9576fbb1fb9b83`, basis kode #70 `7635d1d2f5673ec767269c6361afdff87936382d`.

**Siap untuk review integrasi irisan register operasional. Aset Tetap lengkap BELUM siap integrasi/rilis.** Kontrak DP/AP nonstok/settlement dan keputusan Finance belum diterima. Jangan mengubah status ini menjadi 'Finance approved' atau 'fitur penuh siap'. Perintah Ahmad untuk lanjut implementasi tidak ditafsirkan sebagai pemilihan framework atau persetujuan kontrak owner yang masih kosong.

## Yang diimplementasikan, bukan mockup

- `rebuild/app/aset_register.py`: strict allowlist/tipe isian, UUID/revisi, parser tanggal bersama, thin DB adapter, pencarian/filter/paging10/20/50/100(default20), total seluruh hasil independen dari halaman, read detail/history, status penerimaan dan penyusutan independen.
- `rebuild/app/aset_register_web.py`: FastAPI GET/POST, canonical `web._session`, `_principal`, `_check_company`, `_csrf`, shell/identity Lajur dan komponen tanggal existing. Entry `/aset-tetap`→Tambah informasi→Detail→Catat kedatangan→Catat kesiapan; metadata edit berjejak. Kartu ponsel dan tabel desktop.
- `rebuild/app/aset_register_gate.py`: dua flags default-off, ACL/RLS/owner nonlogin/non-superuser check, PUBLIC execute rejection, pinned catalog digest `5135996296ea3d96cbeb40b464fdf1b70f8b2a4b86e88b098edcf8ac74e9be52` mencakup columns/constraints/policies/triggers/function bodies. Schema drift ditolak503 sebelum data dibaca/ditulis.
- `candidate/aset_register.sql`: SQL kandidat di luar `rebuild/migrations`, diterapkan hanya pada cluster disposable. Register metadata/revisi dan audit append-only, forced RLS tenant, SECURITY DEFINER writer milik owner NOLOGIN non-superuser, authority shared lock + context ulang, request/asset serialization, same-request same-payload same-actor replay, conflict/stale revision rejection.

Tanggal tiba/siap harus fakta eksplisit, kosong saat form dibuka. Ready tidak boleh sebelum tiba, kedua fakta tidak dapat ditimpa lewat entry biasa; koreksi berjejak belum diimplementasikan. Future factual dates ditolak terhadap `CURRENT_DATE` sesi DB; owner perlu memastikan zona tanggal DB mengikuti kontrak kalender perusahaan saat integrasi. Tanggal mulai di tabel selaluNULL dengan CHECK; writer menolak field start termasuk bypass SQL. Dengan/Tanpa menyimpan pilihan informasi, tidak menetapkan policy finansial, schedule atau jurnal.

Tidak ada callback ke ledger/purchasing/stock/scheduler. Tidak ada writer DP/utang/payment/kapitalisasi/opening/depreciation/disposal, tidak ada draft 'financial engine kedua'. Sisa utang ditampilkan **Belum terhubung ke sumber Pembelian**, bukan saldo0 rekaan. Nilai buku belum dikapitalisasi, tanpa nominal buku yang diinfer dari informasi register. Entitas baru ini adalah informasi rencana perolehan; bukan impor aset historis atau pengakuan opening.

## Garis kontrak yang belum dapat dibangun

Dokumen komersial quotation/order serta DP/AP/settlement tetap di bawah owner Pembelian menurut rancangan. Saya tidak membuat writer quotation/order atau finance asset paralel sambil ownership belum disepakati. Irisan ini tidak menggantikan halaman Pembelian Aset Tetap lengkap dalam mockup.

Jimmy/Finance perlu menjawab F1–F6 pada REVIEW-FINANCE-DAN-INTEGRASI.md: framework, kedua urutan invoice/receipt dan clearing, kapitalisasi/commissioning, pokok vs bunga/fee/pajak/accrual/payee, setter start eksplisit dan exception readiness, koreksi periode tutup, opening/provenance. Cross-module financial nonce/locks/registry dan canonical nonstock AP/advance/settlement source contract harus disepakati sebelum menambahkan financial adapter. Nonfinancial register memakai namespace request sendiri; jangan menganggapnya telah mengintegrasikan nonce keuangan.

## Koordinasi aktual

Instruksi langsung user terbaru: koordinasikan dengan Jimmy lalu implementasikan hingga siap integrasi. Percobaan yang tidak mengeksekusi pengiriman:
- `automations.notify_parent`:404 Action not found, sebelum action invocation.
- `codex_app.send_message_to_thread`, target koordinator `6afcafd8-41f8-8191-88e3-99910c6dd00e`, host durable: **thread not found**. Read metadata target berhasil tetapi send tidak; tidak diklaim pesan terkirim.
- Browser fallback membuka URL percakapan yang sama di IAB: halaman logged-out/Not Found, bukan percakapan Jimmy. Tidak mengisi composer, tidak mengirim ke percakapan baru, tidak meminta login untuk jalur opsional ini. Tab ditutup.

Primary `Lajur • Webapp Akuntansi (Lanjutan)` `6b064425-0b50-83ec-9200-e6dca37390b1` terakhir terbaca aktif menutup paket gabungan. Tidak mengulang pengiriman yang pernah ditolak turn aktif. Tidak mengganggu rangkaian itu. Hasil task ini otomatis diteruskan ke parent; mohon Jimmy mengirim continuation ke Tim Laporan yang sama dengan owner/kontrak/keputusan tertulis. Scope tidak perlu diulang oleh Ahmad.

## Verifikasi yang benar-benar dijalankan

`PYTHONPATH=rebuild <python-dengan-dependensi-rebuild> -m unittest discover -s rebuild/qa/aset_tetap -p 'test_register_pg_http.py' -v`

**17 tes targeted PostgreSQL/HTTP PASS final.** PostgreSQL18.7(Postgres.app), private Unix socket di direktori fixture baru, `listen_addresses=''`, owner nonsuperuser NOLOGIN, runtime tenant roles NOSUPERUSER/NOBYPASSRLS. Tidak memakai hosted credential/host. Canonical migrations0001/0002/0003 dari basis sendiri untuk session/principal/account/ledger; tidak mengaplikasikan seluruh migrations atau worker production.

Cakupan: actual route/forms; default blank start; arrival/readiness/retry no start; Tanpa; strict extra/duplicate fields and SQL start injection; malformed/future/stale/change date; same-key replay vs conflict; two tenants/absent context RLS; direct DML/audit mutation denied; CSRF/company switch/no-session/viewer/revocation; two real concurrent identical writes exactly once; paging10/20/50/100 +23 full filtered total; read/write flags default-off and retained fields; XSS escaping; response lost after commit→status receipt→same-request retry no duplicate; queued writer waits authority lock then rejects revoked membership; RLS/CHECK/catalog drift rejection; unsupported financial actions denied; canonical historical ledger identical.

Dua jurnal sintetis historis dibuat melalui canonical posting hanya ketika seed; hak seed write kemudian dicabut. Fingerprint sebelum/sesudah mencakup seluruh isi `draf,jurnal,baris_jurnal,audit_posting,rekening,periode`, bukan sekadar count. Tidak membuktikan impor/migrasi histori aset sebenarnya; file legacy `lajur/` tetap byte-identik.

Percobaan awal menemukan dua kesalahan fixture (query sebelum SET TRANSACTION dan missing synthetic HTTPS origin config), lalu diperbaiki tanpa mengganti guard runtime. Sesudah penambahan catalog gate, fault injection salah mengenai transaksi read serta tes drift menunggu DDL lock sendiri; kedua setup diperbaiki. Hanya query menunggu di satu cluster `ar-pg-*` milik task dibatalkan setelah kontrol user/socket diverifikasi. Log percobaan gagal tetap ada di output; tidak menutupi kegagalan sebagai PASS. Final17 PASS di `register-pg-http.log`.

16 tes desain dan30 tes review kontrak sebelumnya tidak diulang: tidak ada perubahan pada model tersebut. Tidak menggabungkan angka menjadi klaim full runtime suite. Tidak full CI.

### Alur browser aktual

Harness `register_browser.py` memakai router runtime yang sama, canonical session/CSRF/principal dan DB baru sendiri. Fixture session selector hanya untuk a/b sintetis. Loopback-only QA proxy memeriksa client/host/origin lokal lalu mengadaptasi Host/Origin ke HTTPS sintetis yang diharapkan guard existing. **Ini tidak membuktikan produksi TLS/login/reverse proxy**, dan bukan perubahan di file web/db asli. TestClient HTTP suite memakai origin HTTPS sintetis tanpa patch guard.

Browser entry `/__fixture__/a`→`/aset-tetap`→Tambah→Mesin Pengering Sintetis→Simpan→Catat tiba10-02-2026→Catat siap15-02-2026 berhasil, detail tetap Belum Dimulai/start belum ditetapkan/no entries, riwayat revisi1/2/3. Form date kosong saat dibuka. Filter Siap mengembalikan aset tersebut. TenantB kosong dan URL detail A ditolak404. Aset Tanpa Penyusutan disimpan dan tetap no entries. Desktop serta kartu mobile390 diperiksa; viewport320 body/main scrollWidth320 tanpa overflow. Console error0. Setelah catalog guard/perbaikan judul, entry baru dan simpan diperiksa lagi; sukses, start tetap kosong. Semua tab uji ditutup, viewport dipulihkan.

Dua sesi browser fixture selesai dengan `CANONICAL_LEDGER_UNCHANGED True`; keduanya dihentikan dan cluster sementara dibersihkan. Uvicorn SIGINT dapat mencetak KeyboardInterrupt setelah finally; log ledger fingerprint telah terekam sebelum cleanup. Tidak ada server background yang sengaja ditinggal.

## Wiring yang disiapkan untuk owner — belum diterapkan

1. Rebase terhadap SHA Beta gabungan yang kelak dibuktikan aktif. Review delta #70→aktual sebelum wiring. Commit ini hanya menambah file aset sendiri.
2. Review SQL kandidat, namespace/nonce dan formal registry/install/ACL/gate; pilih nomor migration setelah owner menentukan. **Jangan menjalankan candidate SQL pada hosted.** Tambahkan migration/provisioning produksi hanya lewat gerbang owner yang disepakati, tanpa mengubah migration lama. Roles runtime menerima SELECT dua tabel dan EXECUTE fungsi saja, tanpa direct DML. Owner SQL nonsuperuser NOLOGIN/NOBYPASSRLS wajib.
3. `rebuild/app/main.py`: tambah `from .aset_register_web import router as aset_register_router`; `app.include_router(aset_register_router)` tepat sekali. Router internal default-off; fixture hanya include kandidat, main.py asli tidak diedit.
4. `rebuild/app/web.py` sidebar: link Register Aset Tetap `/aset-tetap` dikondisikan gate.enabled(). Jangan mengubah kartu mobile atau PPN tim lain. Full Pembelian Aset Tetap link menunggu actual owner adapter; jangan arahkan ke stock invoice dengan nama aset.
5. Feature/read-write flags hanya diaktifkan pada rilis yang telah disepakati setelah formal startup/catalog/ACL tests pada exact target. Saat ini konfigurasi bersama tidak disentuh. Rollback operasional: kembalikan dua flags off dan router/sidebar hunks melalui pemilik rilis, simpan seluruh audit/data; tidak DROP/TRUNCATE atau menghapus jurnal lama.
6. Jalankan targeted entry/PG/browser + actual main startup/feature registry pada basis aktual, kemudian review pemilik dan slot resmi. Main startup #70 + all workers, hosted migration/provisioning, actual Beta login/user flow **belum diverifikasi untuk kandidat ini**.

Status akhir: register/facts kandidat siap direview, full Aset Tetap menunggu owner/Finance dan jalur koordinasi. No push/deploy/standalone NS release. NS hanya smoke baca-saja setelah paket gabungan live.
