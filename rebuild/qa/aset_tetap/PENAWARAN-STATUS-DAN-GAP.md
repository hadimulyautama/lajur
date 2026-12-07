# Checkpoint penawaran pemasok dan keterlacakan — kandidat terisolasi, belum deploy

7 Desember 2026 Asia/Jakarta. Lanjutan exact `cf4fbeb6582096a316aed51ad9c7a9de24e180ac`; tetap basis kode #70 `7635d1d2f5673ec767269c6361afdff87936382d`. Branch `fitur/aset-nonstok-kandidat`, tanpa rebase, fetch, push, deploy, shared writer/registry/wiring atau database hosted. Paket gabungan tetap milik Tim Transaksi. Dokumen ini checkpoint terbaru; dua IMPLEMENTASI-*-HANDOFF.md sebelumnya merupakan riwayat irisan terdahulu, bukan bukti deploy/Finance approval.

**Irisan nonposting satu aset/satu pemasok IDR siap review kandidat. Full Aset Tetap belum selesai; belum siap integrasi produksi/deploy.** Tidak membuat implementasi pembayaran/perolehan kedua.

## Implementasi dan peta klik/status

| Pintu/aksi | Perilaku aktual | Status/relasi |
|---|---|---|
| Pembelian Aset Tetap → Penawaran pemasok aset | `/penawaran-aset`, daftar dokumen supplier, bukan sales quotation | Nonposting |
| Catat penawaran pemasok | Master aset dan supplier kanonis; nomor/tanggal, masa berlaku opsional, uraian, nilai dokumen, bukti | Draf; header immutable |
| Setujui dokumen penawaran | Tindakan eksplisit admin yang sah pada tenant, alasan/bukti, revisi | Draf → Disetujui; bukan approval Finance |
| Buat pesanan dari penawaran | Tanggal/nomor pesanan eksplisit; quote disetujui dan valid pada tanggal dokumen | Disetujui → Dipesan, source edge ke perolehan existing |
| Buka pesanan, DP dan tagihan terkait | Identitas perolehan yang sama, bukan copy | `/pembelian-aset/{id}` |
| Buka dokumen dan riwayat penawaran | Tautan balik sumber immutable | `/penawaran-aset/{id}` |
| Tutup administratif | Append audit alasan/revisi; final, tidak reopen | Draf/Disetujui/Dipesan → Ditutup; source edge tetap |
| Batalkan penawaran | Hanya sebelum terbentuk pesanan; alasan wajib | Draf/Disetujui → Dibatalkan; final |
| Pembelian Aset Tetap → Pembelian aset baru → Pembelian langsung | Tetap jalur existing; tanpa quote/order wajib atau tanggal pesanan rekaan | Jenis langsung, source quote kosong |
| DP → pengakuan invoice → alokasi → angsuran | Menggunakan adapter/perolehan/journal yang telah diuji pada cf4fbeb | Bukan aksi status penawaran |

Tutup administratif di sini adalah **penutupan dokumen penawaran**, bukan status batal/tutup finansial pesanan atau pelunasan. Pesanan/perolehan tetap ada; DP/AP/GL tidak tersentuh. Tidak ada aksi yang menghapus data. Persetujuan dokumen tidak menyatakan persetujuan kebijakan akuntansi, bukti kontrol atau kontrak supplier aktual.

## Bentuk data dan validasi yang nyata

- Tiga tabel kandidat nonposting: `penawaran_aset_kandidat`, `audit_penawaran_aset_kandidat`, `asal_pesanan_aset_kandidat`; satu SECURITY DEFINER writer baru `simpan_penawaran_aset_kandidat`. Tidak ada numbered migration/installer produksi.
- Header UUID tenant/quote/asset/supplier; nomor1–120 karakter, unik `(tenant,supplier,lower(trim(nomor)))`; tanggal dokumen eksplisit finite dan tidak future; berlaku sampai nullable dan tidak sebelum tanggal; uraian1–1000; nilai exact bigint minor1–100000000000000; IDR saja. Nilai dokumen **tidak diteruskan otomatis** menjadi pokok invoice/kapitalisasi; pajak belum ditentukan, bukan bebas PPN.
- Satu aset per quote, quantity/line model belum ada. Multiple quotes supplier boleh membandingkan aset sama; conversion menggunakan unique asset-perolehan existing, jadi hanya satu pembelian yang terbentuk. Unique quote→perolehan dan perolehan→quote; source menyimpan revisi persetujuan tepat sebelum konversi.
- Semua header/event/edge immutable, forced tenant RLS, owner nonlogin/nonsuper/nobypass, runtime SELECT + EXECUTE tanpa directDML. Kunci quote/revisi mengatur setujui/tutup/konversi; caller baru READ COMMITTED. Receipt replay same actor/key/payload, konflik ditolak; konversi+edge+audit satu transaksi. Bila acquisition gagal, tidak ada order/edge/status yatim.
- Konversi memanggil **`buat_perolehan_nonstok_kandidat` existing**. Tidak memanggil posting_draf atau membuat invoice/DP/AP. Event buat perolehan dan audit konversi dua receipt dari satu maksud komersial, bukan dua jurnal.
- Gate default-off parent isolated-synthetic + flags penawaran read/write, exact catalog digest `d626fcc32f4587dc6fab6728d893ab8a6d4a97ed02ea9e47ecb05238f9ed0cc3`, indeks/policies/triggers/function source/owner/ACL. Gate parent cf4fbeb tidak berubah.
- UI unknown result mempertahankan request/event/source/isian, menyajikan receipt dan retry yang sama. Create setelah commit dengan DB read berikutnya gagal tetap dapat menampilkan isian; tidak membuat request baru atau query source lagi untuk fallback.
- List belum memiliki paging/filter; picker maksimum100; belum workflow multi-line/multi-currency/quotation comparison/attachment upload. Ini irisan kandidat, bukan cakupan Kledo lengkap.

## Bukti yang dijalankan, bukan asumsi

**23 tes baru PASS (14 PostgreSQL +9 HTTP) dalam3.912s**, log `penawaran-tests-final.log`. **10 regresi HTTP nonstok PASS dalam2.283s**, log `nonstok-http-quote-regression.log`. Ledger SQL/adapter/gate, main/web/migrations dibandingkan dengan cf4fbeb: byte/diff tidak berubah. Tidak mengulang suite PG20, register17, desain16 atau pure review30 tanpa perubahan. Tidak full CI.

Cakupan baru: quote→approve→order tanpa posting/invoice/start; close sebelum konversi; close sesudah DP tetap source dan keuangan utuh; cancel sesudah order ditolak; request retry/conflict; nomorquote supplier duplicate case/trim; dua konversi bersaing satu hasil; close-vs-convert satu hasil; failed convert karena asset already-acquired rollback atomik; dua tenant dan foreign supplier/asset/source ditolak; expiry/date/future/FX/extra-start invalid; DML/stale revision/RR ditolak; direct tidak mengada-ada quote/order; accountingperiod tutup membolehkan nonposting tetapi memblokir DP; HTTP auth/CSRF/company/viewer/tenant, flags/catalog/PUBLIC ACL drift, XSS, unsupported refund/delete/start route, kehilangan respons sesudah commit dan outage follow-up create.

Keterlacakan fiskal/financial yang boleh dibuktikan hanya skenario sintetis cf4fbeb: quote→order(ID sama)→DP20→arrivalFeb→explicit recognition100→allocation20→payment30+50. Query mengecek5 eventfinancial,5 distinct canonical journal,1 sourceedge, DP0/AP0/aset100/kas100; startNULL. **Nomor invoice supplier yang sama pada pesanan lain ditolak; seluruh jurnal percobaan kedua rollback, header invoice tetapNULL.** Ini bukan pengakuan otomatis berdasarkan quote atau logistics.

Browser actualform: entryPembelian→Penawaran→Catat QUO-BROWSER-100 (expiry kosong)→Setujui→PO-BROWSER-100→detail perolehan→Tutup administratif beralasan. Status/audit1–4 dan linksource/order tetap ada; noinvoice/nofinancial/startblank. `NONPOSTING_LEDGER_UNCHANGED True` dan `HISTORICAL_JOURNALS_UNCHANGED True` pada shutdown. Linkbalik inline dua baris awalnya tidak terklik di tengah box; diperbaiki display:inline-block dan klik actual berhasil pada smoke final `--seed-quote`. Smoke final jelas terlabel `SEEDED_QUOTE_SQL_NOT_UI`; tidak diklaim klik-create. Console0error/warn; viewport320 outer/main320, title membungkus. Toolbar shell existing tetap terlalu sempit pada320 seperti checkpoint lalu; tidak mengubah shared shell atau mengklaim mobile sempurna. Server kedua stop, temporaryclusters dibersihkan; SIGINT KeyboardInterrupt terjadi setelah finally+assert, bukan kegagalan oracle.

## BAST/penguasaan berbeda dari kedatangan logistik

| Fakta/sumber | Makna kandidat | Tidak boleh disimpulkan |
|---|---|---|
| Penawaran disetujui / pesanan | Dokumen komersial nonposting | Belum membuktikan kontrol, utang, aset atau pajak |
| `tanggal_tiba` register | Fakta kedatangan fisik logistik | Bukan bukti BAST diterima atau kontrol secara hukum; tidak otomatis kapitalisasi |
| BAST/serah terima diterima dan dapat dilacak | Diperlukan kontrak evidence terpisah yang disahkan Finance/owner | Tidak disamakan dengan arrival date atau sourcequote |
| Aksi pengakuan eksplisit | Memerlukan sumber invoice dan bukti kontrol sah menurut kontrak Finance | Bukan posting yang dipicu otomatis oleh BAST/logistics |
| Tanggal mulai penyusutan buku | Setter eksplisit berwenang, terpisah dari semua kejadian diatas | Tidak diisi/disarankan dari tiba, BAST, DP atau lunas; tidak menyalin fiskal |

**Batas aktual:** `akui.bukti` cf4fbeb masih string referensi pada fixture, bukan FK acceptance BAST/attachment tervalidasi. Guard arrival+invoice synthetic tidak membuktikan legal control. Sebelum integrasi writer, owner/Finance perlu kontrak bukti dengan id tenant, source asset/supplier/invoice, jenis/nomor/versi atau digestdokumen, tanggal serah terima/kontrol yang sah, status penerimaan yang eksplisit, pelaku berwenang dan jejak audit immutable. Perubahan evidence tidak boleh otomatis memposting, mengubah tanggal tiba, atau memulai penyusutan. UI dokumen penawaran tidak menggantikan kontrak ini. Kapitalisasi/CIP, pajak, biaya/bunga dan invoice-before-arrival ambigu tetap ditahan; tidak menebak kebijakan HMU.

## Matriks koreksi/refund/dokumen yang tersisa

| Skenario | Status kandidat / batas | Gerbang berikut |
|---|---|---|
| Salah isi quote sebelum order | Header tidak diedit; batal atau tutup beralasan tersedia; buat dokumen baru eksplisit | Typed replaces/supersedes relation belum ada, jangan dianggap fullrevision |
| Quote expired / tidak dipilih | Tutup/batal administratif; final; konversi tanggal di luar validity ditolak | Multi-supplier comparison belum ada |
| Salah order / supplier / asset sesudah convert | Tidak edit/delete source atau financial ID | Audited PO correction/cancellation contract owner; jangan tutupquote sebagai shortcut |
| Order batal dengan DP belum terpakai | Tutupquote tidak mengubah DP; **refund bank belum didukung** | Refund receipt tanggalbank/rekening/source advance dan bukti, canonical ledger owner |
| DP sudah dialokasikan lalu order batal | Tidak hapus/negative payment atau otomatis reverse chain | Dependency/correction/refund contract dan periode Finance |
| Koreksi posting DP/allocation/payment | cf4fbeb punya exact inverse tanggalasal/openperiod dan dependencies | Itu pembalik kesalahan, **bukan refund kas aktual** pada tanggal lain |
| Invoice duplicate vendor/tenant | Unik caseinsensitive; secondattempt seluruh transaksi rollback | Cross-module identity/import historical collision belum terbukti |
| Invoice nominal salah | cf4fbeb dependency inverses lalu explicit replacement same invoice | Supplier/date identity change belum tersedia |
| Periodeasal sudah tutup | Newfinancial/reversal held; nonposting tidak mengubah angka | Finance menentukan audited closedperiod correction; jangan geser tanggal |
| Barang dikembalikan / release setelah kapitalisasi | Tidak didukung | Return/credit note/disposal/sourceGL reconciliation owner |
| Partial receipt/multiasset/multiinvoice/terms | Belum didukung irisan singleasset/singleinvoice | Source line model dan liability mapping bersama |
| Actual bank refund/credit note/fx/tax/fees/CIP | Belum didukung; tidak menganggap jumlah0/bebasPPN | Finance + canonical Purchasing/KasBank contract |
| Opening/history/NBV/fiskal/depreciation/permanentstop | Belum diimplementasikan tahap ini; no pause | Review dan fixtures terpisah, bukan replayhistory asli |

## Blocker integrasi konkret — jangan diabaikan

1. **Nonce lintas jalur belum global:** writer quote menolak key yang sudah ada di nonstok, namun writer perolehan/posting cf4fbeb belum menolak key yang sudah ada pada auditquote. Jadi quoteapproval key dapat dipakai lagi pada jalur nonstok. Shared locknamespace tidak sama dengan shared identity uniqueness. Bukti staticreview; bukan klaim financial corruption/duplikasi kas yang terjadi. Tidak mengubah financialwriter/registry sambil owner sedang rilis; wajib harmonisasi dua arah, nested-conversion intent dan tes lintasmodul pada basis baru. Kandidat bukan productionready karena batas ini.
2. BAST acceptance contract, Finance capitalization/charges/tax/period correction tetap terbuka. Approval quote bukan approval Finance.
3. Full currentledger0059/penomoran0037/deferredcommit/registry/worker dan latestBeta belum diuji. Jangan rebase/wiring saat rangkaian Tim Transaksi aktif; tunggu exactbase terverifikasi.

Reviewer membaca tanpa mengubah file/run ulang tes: tidak menemukan blocker tambahan transisi/atomicity; menegaskan tiga batas diatas dan tidak memberi Finance/deploy approval. Nextgate owner tetap seri: exactbasebaru→kontraknonce/evidence/Finance→formal migration/registry/wiring→targetedentrytests→slotrelease→read-onlyBeta smoke. Tidak CI penuh dan tidak transaksi nyata.

## Reproduksi/handoff

Pada checkout disposable sendiri dengan dependencies cf4fbeb, tambah SQL nonposting via `seed_penawaran` (tidak hosted). Python3.11 + requirements rebuild + httpx, Postgres.app18.7. Semua database fixture Unixsocket TCPdisabled, ownernonsuper dan tenantroles, stop/cleanup finally.

```
PYTHONPATH=rebuild <python> -m unittest discover -s rebuild/qa/aset_tetap -p 'test_penawaran*.py' -v
PYTHONPATH=rebuild <python> -m unittest discover -s rebuild/qa/aset_tetap -p 'test_nonstok_http.py' -v
PYTHONPATH=rebuild <python> -u rebuild/qa/aset_tetap/nonstok_browser.py --penawaran
# --penawaran --seed-quote hanya untuk smoke sumber baca-saja terlabel SQLseed
```

Formal main/sidebar/provisioning belum diterapkan. Future owner menambah quote router tepat sekali selain dua router sebelumnya dan optionalfeaturegates setelah seluruh kontrak siap. Rollback local source inverse patch tersedia; tidak menghapus source/audit/GL atau melakukan refund/reversal otomatis. Librarypackage selectedsource/patch/log/manifest akan menjadi handoff durable; exactcommit tercatat pada manifest, bukan hanya pathlokal.
