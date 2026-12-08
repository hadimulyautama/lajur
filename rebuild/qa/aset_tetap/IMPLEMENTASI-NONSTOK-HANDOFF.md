# Kandidat integrasi DP dan utang aset nonstok — tahap 1

7 Desember 2026, Asia/Jakarta. **Kandidat sintetis siap review integrasi tahap 1; belum siap deploy Aset Tetap lengkap.** Base kode #70 `7635d1d2f5673ec767269c6361afdff87936382d`, parent register `a230aef8e7853a85c8bdc213c1bfd7bcebd500bd`, branch terisolasi `fitur/aset-nonstok-kandidat`. Exact commit kandidat dicatat pada manifest paket. Belum push, wiring shared main/sidebar, migrasi/config hosted, atau deploy. Tidak mengasumsikan #70 masih Beta aktual.

Dokumen ini memperbarui checkpoint IMPLEMENTASI-REGISTER-HANDOFF.md: Jimmy telah menerima a230aef8 dan mengizinkan kandidat DP/AP sintetis. Kegagalan kanal pengiriman lama bukan blocker pekerjaan ini; hasil dilaporkan di chat Tim Laporan.

## Hasil nyata

- Halaman khusus `/pembelian-aset`: daftar, dokumen pesanan nonposting atau jalur langsung tanpa tanggal/pesanan rekaan; memilih sumber aset register dan pemasok master kanonis. Satu aset, satu pemasok, satu invoice pokok, IDR.
- Detail memisahkan fakta tiba, DP tersedia, pokok aset diakui, sisa utang, kas keluar neto, invoice dan status penyusutan. Sebelum pengakuan: **Belum diakui**, bukan utang0 rekaan.
- DP, pengakuan eksplisit, alokasi sumber DP tertentu, angsuran fleksibel dan pembalik memiliki form tanggal/bukti eksplisit, pratinjau baca-saja, snapshot fingerprint dan langkah catat. DP source ditampilkan melalui bukti/tanggal/sisa, bukan UUID yang harus diketik. Rekening kas memakai picker master existing.
- Register terkait memiliki tautan balik, tanpa menyalin saldo atau membuat ledger kedua. Mulai penyusutan tetap NULL; penerimaan, DP, invoice, pembayaran, pembalik dan retry tidak menetapkan jadwal buku/fiskal. Tidak ada Jeda/Lanjut, setter mulai, posting penyusutan, atau baris nol.

## Kontrak kejadian dan jurnal sintetis

| Kejadian | Syarat tahap1 | Debit | Kredit |
|---|---|---|---|
| Pesanan / penerimaan logistik | Fakta dokumen/arrival eksplisit | Tidak posting | Tidak posting |
| DP pemasok20 | Kas master dan bukti pembayaran | Uang muka20 | Kas20 |
| Pengakuan pokok100 | Kejadian eksplisit, bukti diterima/dikuasai, invoice setelah/bersamaan tiba | Aset100 | Utang100 |
| Alokasi20 | Sumber DP aktif, sisaDP dan AP mencukupi | Utang20 | Uang muka20 |
| Angsuran30 lalu50 | Pengakuan aktif, tanggal tidak mendahului pengakuan, sisaAP mencukupi | Utang30/50 | Kas30/50 |
| Koreksi | Pembalik eksak tanggal sumber di periode terbuka; dependensi dibalik eksplisit dahulu | Balik kaki asal | Balik kaki asal |

Oracle akhir dalam rupiah: DP0, aset100, AP0, kas keluar100. Contoh runtime/UI memakai jutaan rupiah; DB minor100 per rupiah, bukan float. Jumlah adalah **pokok terpisah**, tidak otomatis gross invoice. Profil/account mapping fixture bukan persetujuan akuntansi/fiskal HMU. Lingkup `fixture_pokok_terpisah` tidak berarti bebas PPN. Unknown tax, bunga/biaya nonnol/unknown, invoice sebelum tiba, mata uang lain, field jadwal buku/fiskal ditolak.

## Reuse, bukan duplikasi kas

- Canonical `posting_draf` satu-satunya penulis GL; canonical `balik_jurnal_berjejak` membalik kaki asli. SQL kandidat tidak membuat mesin kas/stok/HPP sendiri.
- Supplier `lajur.kontak`, account `lajur.rekening`, period `lajur.periode`, auth/session/CSRF/company/principal/shell dan picker `pembelian_bayar.choices` existing digunakan ulang.
- Fixture memuat exact migrations0001/0002/0003,0004 dan exact function validator0007/reversal0021 dari base70. **Ini bukan pengujian seluruh ledger schema0059.** Canonical0016 READ COMMITTED dan0037 penomoran/deferred trigger serta registry/nonce lintas modul harus dipadankan saat integrasi. Jangan menyalin hasil fixture sebagai bukti kompatibel seluruh Beta70.
- Writer pembayaran pembelian stok existing mensyaratkan source stok; tidak dipaksakan ke aset. Tiga tabel kandidat nonstok +5 fungsi merupakan usulan kontrak untuk owner Pembelian, bukan shared purchasing API yang telah disetujui. Formal migration/provisioning/nonce/source registry tetap milik integrasi bersama.
- Tidak mengubah `main.py`, `web.py`, `db.py`, migrations bernomor, worker, legacy `lajur/`, file checkout tim lain atau transaksi nyata.

## Guard yang dibuktikan

Forced tenant RLS, owner NOLOGIN/NOSUPERUSER/NOBYPASSRLS, runtime tanpa directDML, audit/event append-only, exact field allowlist, positive minor range, supplier/account/period/source checks. Request+perolehan lock menserialisasi alokasi dan pembayaran; sourceDP dan AP diuji bersama. Immutable receipt same actor/payload/key replay, key reuse berbeda ditolak, business proof duplicate/new nonce ditolak. Preview tidak menulis; snapshot diulang di dalam transaksi setelah source/master/account/period locks.

Posting **baru** wajib READ COMMITTED; receipt replay lebih dahulu sehingga old receipt dapat dibaca tanpa posting ulang. Review menemukan RR stale snapshot dapat mengabaikan saldo jika hanya row lock; telah ditutup dan dibuktikan test19. Two concurrent identical DP request hanya satu jurnal kas. Pembalik tidak menghapus/mengubah jurnal; DP terpakai tak dapat dibalik sampai alokasi sumbernya dibalik. Invoice identity/date setelah pengakuan tidak dapat diubah; pengakuan ulang untuk koreksi nominal hanya setelah seluruh dependensi dibalik, tetap invoice yang sama. Periode asal tutup ditahan, tidak digeser diam-diam.

Gate tiga flag default-off dan wajib isolated-synthetic; memeriksa owner/RLS/direct-DML/PUBLIC execute dan catalog fingerprint termasuk indeks invoiceunik. Expected `e2ce566f28c4bf38418b6c7c048f6376b59ee397eb06aff30d86aa6db5d56aad`. Ini pin fixture canonical dependencies, **sengaja tidak menjadi pin produksi**; schema aktual yang berbeda gagal tertutup. Jangan mengganti expected hanya supaya deployment lolos.

## Bukti pengujian

- `test_nonstok_pg.py`:20 PASS, real PostgreSQL18.7 disposable Unix socket, TCP disabled; oracle exactGL, sourceDP sekali, overpay, retry/business proof, competing allocation/payment, same-key parallelDP, stale snapshot, RR/Serializable posting rejection, correction dependencies/exact inverse/original preserved, closed period, two tenant/foreign source, SQL DML denied, wrong account/FX/book/fiscal fields held.
- `test_nonstok_http.py`:10 PASS, FastAPI TestClient canonical session/principal/CSRF+HTTPS synthetic origin; dedicated entry, fullchain, preview read-only, journalactual, blankstart, defaultoff/readwriteoff, staleform/retry, auth/viewer/company/tenant, catalog index/PUBLIC ACL drift, response loss aftercommit and create-document same-request recovery.
- Final nonstok **30 PASS in4.955s**. Affected register regression **17 PASS in2.246s**. Log lengkap disertakan dalam paket. Tidak mengulang16design atau30pure contract tests unchanged; tidak fullCI.
- Browser aktual: tambah informasi→pesanan→DP20Jan→tibaFeb→akui100Feb→alokasi20→bayar30Feb→bayar50Mar melalui form/pratinjau/catat. Detail akhir DP0/AP0/aset100/kas100 dan start belumditetapkan. Canonical DPjournal1400/1101 ditinjau. Desktop; detail320 dan daftar390 outerWidth sama viewport, console error/warn0. **Toolbar shell existing320 membuat nama perusahaan membungkus sangat sempit**: keterbatasan visual shared shell, belum diperbaiki di file tim lain. Tidak mengklaim mobile sempurna.
- Log shutdown browser pertama mencetak saldo0 keliru karena fungsi tenant dipanggil dari control connection tanpa konteks; **bukan oracle keuangan yang sah**. UI terlihat benar dan tesGL tetap benar. Reporter diperbaiki menjadi roletenant dan dicakup test01. Smoke final `--seed-oracle` diberi label **SEEDED_ORACLE_SQL_NOT_UI**, data disiapkan melalui SQLfixture, lalu halaman final/register/backlink diperiksa baca-saja. Reporter akhir menghasilkan DP0/AP0/aset100/kas100/startNULL dan `HISTORICAL_JOURNALS_UNCHANGED True`. Jangan mengklaim seed final sebagai klik form.
- Dua jurnal historis sintetis canonical tetap byte-identik. Tidak membuktikan migrasi opening/NBV atau data asli. Uvicorn SIGINT mencetak KeyboardInterrupt setelah finally; oracle+assert+clustercleanup terekam sebelum exit130. Tidak ada server fixture yang sengaja ditinggal.

## Reproduksi aman

Pada checkout disposable base70, terapkan forward.patch paket; **jangan pada repo utama/hosted**. Python3.11 dengan `rebuild/requirements.txt` dan `httpx` untuk TestClient; Postgres.app18 binary pada path di register_fixture.py. Bukti dijalankan dengan PG18.7. Venv bukan isi paket, dependency install bukan langkah deploy. Bila platform berbeda, adaptasi path PG hanya dalam salinan fixture.

```
PYTHONPATH=rebuild <python> -m unittest discover -s rebuild/qa/aset_tetap -p 'test_nonstok*.py' -v
PYTHONPATH=rebuild <python> -m unittest discover -s rebuild/qa/aset_tetap -p 'test_register_pg_http.py' -v
PYTHONPATH=rebuild <python> -u rebuild/qa/aset_tetap/nonstok_browser.py
# atau --seed-oracle untuk smoke baca-saja final yang jelas terlabel SQL seed
```

Fixture membuat clusterbaru /private/tmp/ar-pg-* Unixsocket miliknya, roles/master/ledger sintetis, session a/b, lalu stop+cleanup dalam finally. Tidak menerima URL/credential hosted dan tidak mengubah db.py. Browser harness hanya loopback QA proxy; tidak memverifikasi TLS/login/worker production. Gunakan URL yang dicetak, jangan URLport lama.

## Handoff integrasi dan rollback

1. Jimmy/Pembelian review signature dan ownership source advance/AP/settlement, reuse canonical request locks/nonce lintas modul, sourcejournal numbering. Sepakati mapping aset/CIP, AP/DP, koreksi dan ledger registry. Candidate source tidak boleh diberi nomor LAMA diam-diam.
2. Verifikasi exact Beta/repo/Railway terbaru lalu rebase/reconcile di worktree integrasi owner; base70 di sini bukan targetrelease yang dijamin aktual. Tidak cherry-pick buta ke filebersama. Hunk register hanya guarded backlink; filebaru aset terpisah.
3. Formal migration baru, provisioning leastprivilege, registry/catalog contract, numbering adapter dan actualmain startup/worker tests pada exactbase. Terapkan local disposable dahulu; **SQLcandidate bukan installer produksi**. Wajib uji duplicate nonce dari modul lain, deferred numbering commit dan startup defaultoff. Jangan mengubah migration lama.
4. Shared `main.py`: import/include register router dan nonstok router tepatsekali; shared sidebar gated Register`/aset-tetap` dan PembelianAset`/pembelian-aset`. Hunks ini **belum diterapkan**. Kandidatflag isolated tidak boleh disulap menjadi fiturproduksi sebelum gerbangdiatas.
5. Tes terarah pada exact integration SHA + browser alur; rilis serial oleh owner slot resmi, kemudian loginBeta read-only smoke. Tidak membuat transaksi nyata untuk smoke.
6. Rollback kode sebeluminstall: reverse.patch paket pada exactcandidate selectedfiles. Setelah ada data/posting: owner menutup jalur/gates dan mengembalikan wiring melalui rilis terkontrol, **jangan DROP/TRUNCATE/delete/reverse financial automatically**. Jurnal/audit tetap. Candidate rollback.patch hanya untuk checkout disposable, bukan rollbackdatabase.

## Keputusan Finance yang masih nyata

Jimmy/Finance perlu menetapkan bukti diterima/dikuasai yang sah dan kapan pengakuan boleh; pokok yang dapat dikapitalisasi dan akun aset vs konstruksi/instalasi; pemetaan pajak, bunga, biaya/pihakpembayaran; serta koreksi jika periodeasal tutup. Stage1 menahan kasus ini, tidak menebak kebijakan atau basisfiskal. Opsi buku tidak menetapkan jadwalfiskal, sesuai arahan terpisah PMK72/2023; implementasi fiskal belumada.

Penyusutan startmanual, metode/period/entry, stoppermanen sah/audit, opening/NBV/provenance, perpindahan/pelepasan, fullquotation→order→receipt→invoice, multiasset/multiinvoice, pencarian/paging daftarPembelian, lebih100sourcepicker, FX, refund/return/interest/tax/CIP dan migrasihistoris **belum diimplementasikan kandidat ini**. Register information alone bukan master/SaldoAwal finansial. Cakupan lengkap tetap backlog yang disepakati, tidak dianggap selesai karena oracle tahap1 lulus.
