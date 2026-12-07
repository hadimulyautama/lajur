> Kelanjutan terbaru: [CHECKPOINT-INTEGRATION-RECOVERY.md](CHECKPOINT-INTEGRATION-RECOVERY.md) membuktikan strictcandidate readiness, restoreterpisah, wholecandidatecomposition dan browser1jurnal→2bank. Tetap belumrilis; scope/batas terdokumentasi.

> Pembaruan terbaru: blocker baseline13/47 sudah terjelaskan dan fresh47/47 PASS; API/UI matching kini teruji hanya di fixture. Lihat [CHECKPOINT-EXACT59-HTTP.md](CHECKPOINT-EXACT59-HTTP.md). Bukti lama di bawah adalah checkpoint historis; tidak berarti kandidat sudah rilis.

# Kas & Bank — irisan implementasi dan gerbang fondasi

Status7 Desember2026: kandidat baca-saja lokal, belum tayang. Paket Neraca Saldo + Cetak Biaya + PPN Tagihan Pembelian tetap milik Tim Transaksi. Kas & Bank mengikuti setelah paket itu, melalui satu slot Jimmy. Tidak menambah cakupan semua modul.

## Pemberitahuan sebelum membangun fondasi baru

Arahan Ahmad yang dibaca langsung dari history `Sentinel_69fefc315a9c819197be8d3ac82b13ed`: “kalau ada fungsional atau mesin yang harus dibangun terlebih dahulu kabari saya dulu”. **Pemberitahuan bank terpenuhi melalui continuation Jimmy; draft bank manual/alokasi/peristiwa telah dibangun terisolasi.** Kas fisik tetap tahap terpisah. Fondasi lain yang belum diberitahukan tetap dilaporkan lebih dahulu. Readiness/rute aplikasi/rilis belum dibuka karena baseline fresh schema59 memiliki13mismatch katalog; lihat CHECKPOINT-FOUNDATION.md.

Yang dapat dipakai ulang dan buktinya:

- `kas_bank.SALDO/MUTASI`, canonical `jurnal/baris_jurnal` dengan snapshot read-only, RLS principal/session, dan immutable posted ledger. Dua tenant lokal diuji; tidak membuat ledger kedua.
- `buat_rekening/ubah_rekening`: validasi, induk/kategori, lock, audit, status nonaktif. Core fixture membuktikan metadata create tidak posting, rename/nonaktif tidak mengubah jurnal, kode unik tenant, DML langsung terlarang. **Gap** reparent used account memengaruhi klasifikasi daftar; audit belum before/after/revision.
- Buku Besar `SUMMARY_SQL/DETAIL_SQL`: saldo awal/cutoff/debit/kredit/saldo berjalan, urutan deterministik tanggal–posted–journal–ordinal, source resolver, server pagination. Bukan “saldo bank” atau matching. Kandidat hanya menambahkan tautan akun ke mesin ini.
- Draf/posting kanonis dan Jurnal Manual: jumlah minor integer, seimbang, atomik, period lock, tenant/role, request replay; opening/transfer/kas keluar existing diuji lokal. Source Biaya/AR/AP punya writer/koreksi sendiri; jangan membukukan ulang pembayaran sumber.

Yang belum ditemukan di runtime rebuild exact70 (migrations0001–0059 dan route/source ditelusuri): tabel statement bank, batch impor statement, alokasi pasangan bank-jurnal, matching/unmatching journal evidence, cash count sessions, klasifikasi kas/bank stabil. Kehadiran modul ini di folder legacy tidak menjadikannya fondasi runtime aktif.

Fondasi prasyarat yang konkret:

1. **Klasifikasi dan metadata akun kas/bank.** Pilihan minimum: perketat writer existing agar used cash account tidak dapat dipindah keluar/masuk kelompok dengan dampak histori, audit before/after/revisi, tanpa duplicate account/ledger. Pilihan lebih lengkap: designation Kas/Bank stabil di akun yang sama plus metadata mata uang/bank/nomor rekening terbatas, riwayat penetapan dan aturan perubahan. Pilihan lengkap memerlukan skema/reader baru, role dan migrasi terulas. Jangan menafsirkan bank dari nama atau prefix kode. User perlu mengetahui dampak ini; tidak mengubah hosted sekarang.
2. **Evidence rekonsiliasi.** Statement batch+baris immutable, sumber/manual/import fingerprints, scope tenant+account+currency; allocation records bernominal dan versi, match/unmatch events serta actor/time/reason, concurrency/replay. Tidak mengubah saldo GL saat impor/match. Tanpa ini, status “sudah/sebagian” tidak dapat dipertanggungjawabkan. Bangun manual-entry terlebih dahulu, dengan desain allocation yang sanggup split/aggregate agar tidak perlu menebak histori kemudian.
3. **Cash count evidence terpisah.** Sesi hitung fisik/cutoff/denominasi/saksi/difference, penyesuaian opsional eksplisit melalui writer jurnal existing. Tidak mendaur ulang statement bank untuk kas fisik.

Pilihan urutan: **A (disarankan)** pakai readers/writers existing untuk irisan baca dan guard metadata dulu, kemudian evidence manual/matching, lalu impor dan kas fisik. **B** merancang semua model evidence sekaligus sebelum UI transaksi membutuhkan review lebih lama dan menahan nilai pengguna. Bank Feed/integrasi eksternal bukan prasyarat; tidak dihubungkan sekarang. Pemilihan format impor/mata uang eksternal menunggu bukti kebutuhan, bukan tebakan.

## Matriks irisan end-to-end

| Irisan | Sudah ada dan dipakai ulang | Dibangun setelah pemberitahuan bila fondasi baru | Kontrak/QA minimum dan selesai bila |
|---|---|---|---|
| R0 — kandidat independen sekarang | Daftar saldo/mutasi, Buku Besar dan Ubah akun | Tidak ada mesin/skema baru | Nama akun membuka Buku Besar akun itu; Atur akun ke record existing; status unknown eksplisit; dua pager muncul sebelum data; 10/20/50/100, kartu HP/tabel desktop. Kandidat ada; belum readiness rilis penuh |
| R1 — daftar/detail dan akun | Canonical account/ledger/source routes | Guard metadata/classification sesuai pilihan; cash/bank form layer | Daftar aktif/nonaktif, account detail/tab shell dahulu, period/account/type filters URL/Back, saldo berjalan/carry antar halaman, source+journal links. Create Kas/Bank tanpa saldo=0journal; rename hanya metadata; used account tetap dapat dibaca dan tidak dihapus; opening terpisah, date+source+equity eksplisit; idempotent retry/no partial account+opening |
| R2 — kas masuk/keluar/transfer | Draf/jurnal/manual; source Biaya/AR/AP | Typed cash transaction identity/snapshot/form hanya bila tidak dicukupi source existing | Semua field wajib/opsional/default, account eligibility, contact/ref/tags/attachments sesuai kebutuhan; preview dan satu Simpan; inflow/outflow multi-line; transfer dua account berbeda, dua kaki dalam satu txn, net total0, optional fee journal terpisah eksplisit. Detail/source, status draf/posted/reversed; correction append reversal+replacement, no overwrite. Template/source idempotence dan forbidden control-account mapping |
| R3 — statement manual dan rekonsiliasi | Canonical bank journal lines, existing lock/roles | Evidence batch/rows/allocations/version/audit | Input statement manual tanpa posting GL; pilih baris bank/jurnal, tanggal/sign/currency/account, tampil selisih; konfirmasi eksplisit match. Banyak-ke-satu/satu-ke-banyak, partial allocation dan residual; atomic amounts and claims; tidak overallocate/double claim. Suggestions hanya usulan. Pembatalan event berversi, reason, audit dan restore availability, tidak menghapus bukti |
| R4 — impor tervalidasi | R3 evidence; paging/CSV helper bila cocok | Parser+batch preview/commit+fingerprint untuk format yang disepakati | Preview tanpa write, tanggal/debit/kredit/encoding/rounding, reject malformed/conflicting rows, field-to-column mapping jelas; jumlah/balance/cutoff/source evidence; duplicatefile/overlap/retry/race idempotent. Duplicate hash tidak boleh menolak dua genuine transaksi identik tanpa identifier/sumber yang tepat; warn+review. Re-upload tidak mem-posting atau membuat evidence ganda |
| R5 — kas fisik | Canonical cash balances, journal adjustment writer | Cash count session/evidence | Kas-only, tanggal cutoff, denomination/count, total fisik vs GL, variance/reason/witness; Save count tidak posting. Adjustment explicit consent+balanced source journal, lock+replay, linked audit/correction; count evidence tidak menandai transaksi bank matched |
| R6 — laporan/ekspor/release | Existing report shell/period/pagination | Export evidence statement and allocation history | Unmatched/partial/matched/unknown filters per akun, amount/totals scope jelas, outstanding/difference report, links ke pasangan/sumber/audit; CSV scoped sesuai filter dan izin, injection-safe, bounded/server-stream. QA full-schema59 successor + reader compatibility, backuprestore/migration rehearsal bila ada schema; slot Jimmy, exact targeted gates yang disepakati dan smoke dua tenant HP/desktop |

## Status rekonsiliasi yang direncanakan

- Dua sumbu terpisah: transaksi draf/posted/reversed/void sesuai domain, dan bukti rekonsiliasi. “Posted” tidak menentukan matching.
- **Belum diverifikasi**: histori/akun belum memiliki evidence/adoption yang cukup. Tidak otomatis diubah menjadi “Belum cocok”. Ini satu-satunya penanda kandidat UI saat ini, tanpa membuat rekaman status finansial baru.
- **Belum cocok**: baris bank/buku eligible yang sumber dan kelengkapannya sudah diketahui, valid allocations0.
- **Sebagian cocok**: 0<total allocation valid<absolute signed amount; sisa terlihat. Satu dokumen dengan beberapa cash journal lines bisa sebagian walau satu line sudah penuh. Jangan melebih-lebihkan status tingkat dokumen/akun.
- **Sudah cocok**: seluruh amount baris eligible dialokasikan ke pasangan sah pada akun/tenant/currency yang sama, jumlah bertanda konsisten, tidak ada residual; bukti row IDs/batch/source+user/time dapat dibuka. Summary akun hanya agregasi atas scope/cutoff yang ditampilkan.
- **Dibatalkan** pada event match ditampilkan di audit; current row status dihitung dari alokasi aktif, bukan menghapus histori. Filter state derivatif memakai authority yang sama dengan summary/detail/CSV.
- Fee/interest/difference tidak boleh otomatis ditoleransi menjadi matched. Bila perlu pembukuan penyesuaian, user memilih akun/tanggal/alasan dan mengonfirmasi canonical balanced journal; evidence lalu menaut ke jurnal itu. Selisih masih ada=belum selesai.
- Transfer dua kaki mempunyai matching terpisah pada masing-masing akun bank; match satu sisi tidak mencocokkan sisi lain. No count kedua untuk total kas perusahaan.
- Locked period: read tetap; financial adjustment/reversal mengikuti lock existing. Kebijakan reopen/unmatch evidence pada periode rekonsiliasi terkunci memerlukan keputusan eksplisit dan event audit; jangan menyiasati financial lock lewat reconciliation screen.
- Koreksi dokumen sumber yang sudah matched harus menampilkan dampak ke evidence asal/line pembalik baru, menjaga pasangan lama sebagai histori dan menuntut review alokasi, tanpa diam-diam memindah klaim ke jurnal pengganti.

## Bukti pengujian sekarang dan batas

- Unit terarah59 PASS:9 `test_kas_bank`,50 daftar/ledger/pager/stream. Tidak fullCI.
- `fixture_core.py` menjalankan fresh PostgreSQL18.6 Homebrew, Unix socket private (tanpa listener TCP), migrasi exact0001–0003, dua tenant, role per tenant; instance berhenti dalam finally. Ini **proof reuse inti**, bukan schema59 acceptance, PostgreSQL18.7 parity atau pengganti required gates. Dua kegagalan harness sebelum hasil akhir: owner belum diberi CREATE pada database kosong fixture; shell renderer belum diarahkan ke identitas fixture. Diperbaiki hanya di harness; instance masing-masing dihentikan, tidak pernah ke hosted.
- `core-result.json` menyimpan checks aktual dan known gap reparenting. Kegagalan requirements matching belum bisa diuji positif karena mesinnya belum ada; jangan menyebut status sebagian/sudah, cancel match, impor atau cash count telah PASS.
- Preview synthetic renderer dibuka via Browser resmi Chrome360/390/1366. HP satu kolom, desktop table, tanpa page overflow; tautan44px pada HP; Tab dari nama akun ke Atur akun teruji. Temuan awal label desktop berimpitan diperbaiki dengan line break. Ini renderer/static preview, bukan browser financial form/route integration.
- Selanjutnya QA R1–R6: exact successor full schema pada PG18.7 disposable, dua tenant dengan same-code/same-description/different balances, viewer/revoked admin/foreignIDs/stale company/CSRF, GET no write, lock boundary, amount extremes/cutoff/order/running carry, error rollback/retry/unknowncommit/replay/race; source correction and matched evidence; one-many/many-one/partial/unmatch/fees/duplicate imports; HP360/390+desktop1366 light/dark/keyboard/Back/noJS/loading/error/stale responses. Proof yang belum ada tetap pending.

## Rilis terpisah sesudah paket aktif

1. Jimmy menetapkan kandidat Kas & Bank dan slot setelah paket Tim Transaksi. Rebase ke SHA SUCCESS terbaru; baca ulang source, schema, role dan flags, tanpa mengubah checkout lain.
2. Review irisan konkret, oracle/failure cases dan migrasi bila ada. Jangan campur R0 UI dengan klaim mesin R3 sudah siap. CI penuh hanya atas koordinasi/perintah yang sesuai; required targeted gates tidak dilemahkan.
3. Jika schema baru: reader kompatibel/flag0 → drain → backup internal+restore terkarantina → migrasi exact+metadata/old-row proofs → readiness → activation. Rollback minimum reader dan flag0 sesuai schema; tidak restore dump lama di atas fakta baru.
4. Deploy hanya oleh pemilik slot; readback SHA/deployment SUCCESS, signedout/role/tenant GET smoke, browser HP/desktop dan receipts. Post hosted hanya jika diotorisasi khusus. Periksa dampak dokumentasi website setelah fitur benar-benar rilis; jangan publikasikan klaim candidate sekarang.
