# Lot72 — cakupan runtime seluruh sumber kanonis

Status: **RENCANA, BELUM DIJALANKAN**. Disiapkan 10 Desember 2026 untuk review
root sebelum memperluas fixture yang sama. Tidak ada koneksi DB, fixture baru,
GRANT, pergantian identitas, CI, atau perubahan SQL dari pekerjaan ini.

Root melaporkan runtime exact setelah rename lulus: purchase A/B masing-masing
5 kg, create B2 dengan book FIFO 12000/op 13000, replay, koreksi B→A dengan book
tetap, delete/replay, dan penolakan public33 Ubah/Hapus atas source milik72.
Itu bukti parsial yang harus dirujuk lewat receipt root; bukan hasil penulis
rencana ini, bukan bukti seluruh hook, dan tidak perlu dijalankan ulang untuk
membangun setup. Seal SQL6c milik root tetap dibekukan.

Rencana ini menambah cakupan sumber pada
`LOT72-RUNTIME-REVIEW-PLAN.md`; tidak mengganti R1–R10 atau mengulang test yang
sudah dibuktikan. Jangan menganggap receipt katalog/parser sebagai posting.

## Persiapan dan disiplin eksekusi

1. Root membaca `LOT72-FIXTURE-CURRENT.json`, receipt sumber/posting terakhir,
   versi source terpasang dan jurnal/stock IDs yang sukses. Hanya fixture
   sintetis lot72 yang masih sah, native PG18, TLS verify-full, jaringan none.
2. Gunakan principal aplikasi tenant A/B yang telah diprovisikan resmi. Constructor
   `lot72_client.Client` memang melakukan I/O dan membaca auth privat ke memori;
   jangan memanggilnya saat hanya menyusun atau mengimpor rencana. Jangan memakai
   default `native_client.Client` yang menunjuk fixture financial71 lama.
3. Pilih ID kasus/SKU/gudang terpisah. Catat intent/request key sebelum satu
   panggilan Simpan. Jika respons tidak jelas, baca receipt/key; jangan ulang
   transaksi sukses atau reseed. Tiap write melalui public application entry
   dalam transaksi baru READ COMMITTED. Oracle privat hanya baca oleh observer
   root yang sudah berwenang, bukan writer alternatif.
4. Inventaris ACL/signature/marker exact dahulu. Jalur yang tidak tersedia
   ditandai BLOCKED, bukan diperbaiki dengan GRANT atau pemanggilan owner/internal.
   Gunakan tenant FIFO/AVERAGE fixture yang memang sudah memiliki kebijakan itu;
   jangan mengubah metode saat saldo nonnol untuk memudahkan contoh.
5. Existing historical source harus benar-benar terdapat dalam backup fixture
   sebelum frontier. Jika tidak ada, tandai precondition kurang; jangan memalsukan
   ordinal/tanggal atau menyisipkan canonical rows untuk memperoleh PASS.

## Helper existing yang dapat digunakan kembali

| Sumber | Bagian yang dipakai | Batas penggunaan |
| --- | --- | --- |
| `lot72_client.py` | client role/TLS resmi, manifest, read72/command72 | Client ini basis runtime; tidak diinisialisasi oleh rencana ini. |
| `seed_lot72_sources.py`, `exercise_lot72_create.py`, `exercise_lot72_correction.py` | pola intent, saved IDs dan recovery/readback | Sudah dipakai root; jangan menjalankan ulang sebagai setup. |
| `seed_mixed71_sources_v4.py` | builder PO65, receipt68, invoice69 dan `write_once` | Ekstrak builder setelah review; seluruh script memakai manifest financial71 dan one-shot sumber lain, bukan runner lot72. |
| `rebuild/qa/pengiriman/core_pg.py` | nested `opening`, `order_preview/order_save`, `raw_for`, `preview/call_save`, stock/version oracle dan bounded wait | **Jangan jalankan setup utuh:** ada GRANT historis di setup. Ambil builder saja ke client resmi, tanpa menyalin perubahan izin. |
| `rebuild/app/transfer.py` | parameter urutan public snapshot/store transfer dan koreksinya | Tidak ditemukan runner transfer PG khusus pada pencarian terbatas; jangan menyebut mock `test_transfer.py` bukti PG. |
| `rebuild/qa/penjualan47/browser56_flow_helpers.py` | `FlowEvidence.save_once`, cancel tanpa mutasi, uncertain-POST stop | Tidak mengatur DB/ACL. Handoff root wajib; host synthetic-only. |
| `rebuild/qa/penjualan47/browser56_actual_flow.py`, `browser56_unpaid_delete_flow.py` | urutan detail/tagihan/retur dan oracle stok/jurnal melalui aplikasi | Rebind ke fixture/current reader, bukan menjalankan model/angka lama sebagai hasil72. |
| `rebuild/qa/dp86/browser/setup86.py` | contoh receipt/invoice public68/69 | Builder historis; bukan izin setup/reset atau menjalankan seluruh script. |

`QA-JALUR-RESMI-TANPA-GRANT.md` adalah catatan HOLD historis entry56, bukan
status akses fixture saat ini. Kontrak SQL56 actual adalah
`permintaan_penjualan56(text,jsonb)`; periksa installed ACL exact. Jangan
memanggil `simpan_retur47` atau fungsi internal47 langsung sebagai pengganti.

## Inventaris binding typed dan entry point

Semua payload di bawah adalah bentuk, bukan data usaha. Gunakan ID sintetis
yang disimpan manifest dan akun fixture sah. Writer menghitung book cost sendiri.

| Modul/kaki | Tabel header dan baris yang harus cocok | Public entry / raw minimum yang telah dibaca |
| --- | --- | --- |
| opening / masuk, balik | `saldo_awal_stok.id/akar_id/asal_id/versi/tanggal`; `item_saldo_awal_stok.urutan,produk_id,jumlah_dasar,nilai,jumlah_input,satuan_input,rasio_satuan,rasio_dasar,snapshot`. `stock_ordinal=0`, `effective_order=versi*2-1` masuk, `versi*2-2` balik. | `snapshot_saldo_awal(uuid,uuid,uuid,date,text,text,jsonb)` → `simpan_saldo_awal(uuid,uuid,uuid,text,uuid,date,text,text,jsonb)`. Item `{produk,satuan,jumlah,nilai}`. Root ID, original ID nullable, key distinct. |
| purchase / masuk, balik | `pembelian_barang_stok.id/jenis/ordinal`; item typed snapshot, key `purchase:<urutan>` | Sudah lulus root. Gunakan receipt existing, bukan seed ulang. |
| receiving / masuk, balik | `leg_penerimaan_barang68.id/jenis/asal_id/versi_id/ordinal/tanggal`; versi berstatus `diakui`; **raw** `item_penerimaan_barang68` keyed `baris_pesanan`, bukan aggregate `item_leg_penerimaan68`. Inverse mengambil raw revisi original. | `pratinjau_penerimaan_barang68(jsonb)` → `simpan_penerimaan_barang68(jsonb)`. Envelope company/request/event/receipt/revision/order/order_revision/action/reason/fingerprint/input. Input `{warehouse_id,received_on,delivery_number,reference,items:[{order_item_id,quantity}],recognition:{control_on,grni_account,evidence,costs:[{order_item_id,unit_cost_minor}]}}`. Source PO65/line/revision dari reader68 resmi. |
| transfer / pindah, batal | `transfer_stok.id/jenis/asal_id/ordinal,tanggal,produk_id,gudang_asal_id,gudang_tujuan_id,jumlah_dasar,nilai`; keys `transfer:1/2` | `snapshot_transfer_sebagian(uuid,uuid,uuid,uuid,date,text,text,numeric)` → `simpan_transfer_sebagian(uuid,uuid,text,uuid,uuid,uuid,date,text,text,numeric)`; correction `snapshot_koreksi_transfer(uuid,uuid,text,numeric,text)` → `simpan_koreksi_transfer(uuid,uuid,uuid,text,text,numeric,text)`. Mode/qty dari adapter actual, jangan menebak enum baru. |
| conversion / masuk, balik | `konversi_produk.id/ordinal`; inverse `koreksi_konversi_produk.id/asal_id/ordinal`; raw material key `material:<ordinal>` dan output `output:<urutan>`. Book material tetap grouped SKU, raw book NULL bila tidak teralokasi sah. | Public30/33 legacy dan public72 tercantum rencana R1–R10. Jangan mengulang kasus sukses root. Tambah hanya zero/unknown/history/race di bawah. |
| sale31 / keluar | `faktur_barang_stok.id/ordinal/gudang_id/tanggal`; `item_faktur_barang_stok.urutan,produk_id,jumlah_dasar,hpp,rasio_satuan,rasio_dasar,snapshot`; key `sale31:<urutan>` | `snapshot_faktur_barang31(uuid,uuid,uuid,date,date,text,text,jsonb)` → `simpan_faktur_barang31(uuid,uuid,text,uuid,uuid,date,date,text,text,jsonb)`. Tepat satu item `{produk,satuan,jumlah,harga,pendapatan}`; jumlah≤6 desimal, harga≤2 desimal, HPP bukan input. |
| shipment / keluar, balik | `versi_pengiriman46.id/asal_id/item_id/produk_id/gudang_id/tanggal/jumlah_dasar/hpp/ordinal_keluar/ordinal_balik`; inverse source adalah versi original, key `shipment:<item_id>` | `pratinjau_pengiriman46(uuid,integer,uuid,integer,text,jsonb)` → `simpan_pengiriman46(uuid,integer,uuid,integer,uuid,text,jsonb,text)`. Raw fixture existing: `{tanggal,jatuh_tempo,gudang,item,jumlah,akun_belum_tagih,akun_pendapatan,referensi,serah_terima:'ya'}`; cocokkan schema tax sidecar/current adapter sebelum eksekusi. |
| sale physical51 / keluar, balik | `gerakan_penjualan47.peristiwa_id/kaki/ordinal/asal_dokumen_biaya_id/snapshot`; parent `peristiwa_penjualan47`; key `physical51:<raw-item-id>` dari **snapshot gerakan**, bukan item revisi monetary terbaru | Dispatcher56 operasi `pratinjau_tagihan47` `{akar,revisi,raw}` → `simpan_tagihan47` tambah `{key,fp}`; koreksi `{akar,revisi,raw,alasan}`; Hapus `{akar,revisi,alasan}` (write tambah key/fp). Raw builder current Tagihan wajib digunakan, tidak direka ulang dari31. |
| sales_return / retur, retur_balik | `gerakan_penjualan47` + snapshot immutable; `item_retur_penjualan47.sumber_penyerahan_id,dokumen_biaya_asal_id,tagihan_peristiwa_id/legacy_faktur31_id`; origin `sumber_penyerahan47` typed bukan tebakan batch | Dispatcher56 operasi `pratinjau_retur47` `{tagihan,akar,raw}` → `simpan_retur47` tambah `{key,fp}`. Raw `{tanggal,alasan,akun_kredit,item:[{sumber,jumlah,gudang,kondisi:'layak_jual'}],referensi_pajak,tanggal_pajak,dokumen_pajak_sah}`. Koreksi retur `{tagihan,akar,revisi,aksi,raw}` tambah key/fp saat write. |
| purchase_return / posting, balik | `dokumen_penyelesaian69.jenis='return'`; `leg_penyelesaian69.id/versi_id/asal_id/jenis/ordinal_stok/tanggal`; `item_penyelesaian69.baris_pesanan/urutan/produk_id/gudang_id/jumlah_dasar/nilai_minor/snapshot`; key `purchase_return:<baris_pesanan>` | `pratinjau_penyelesaian_pembelian69(jsonb)` → `simpan_penyelesaian_pembelian69(jsonb)`. Envelope `{company_id,request_id,event_id,document_id,revision,kind:'return',action,source,reason,input,fingerprint}`; source reader `{kind:'invoice',document_id,version_id,revision}`. Input `{kind:'return',returned_on,vendor_credit_account,reference,items:[{order_item_id,quantity}]}`; delete input JSON null. |

Pada tiap envelope sumber, simpan `module,canonical_leg_id,kind,document_id,date,
stock_ordinal,source_hash` dan setiap raw key/ratio/snapshot/source-original ID.
Resolver private bukan entry aplikasi. Periksa dengan observer read-only setelah
writer resmi; jangan membuka GRANT/private facade untuk membuat test lewat.

## Urutan kasus terbatas, oracle wajib

| ID | Kasus sintetis baru | Hasil yang harus dibuktikan |
| --- | --- | --- |
| S01 | Opening baru, lalu koreksi saat canonical guard mengizinkan | Satu lot incoming per raw item; pembalik memulihkan allocation original tepat, replacement terpisah. Seluruh opening ordinal0 tetap diurutkan effective_order. Tidak ada gap/parity palsu karena prefix ordinal0 memasukkan versi yang belum dimirror. |
| S02 | Transfer sebagian dari dua lot, lalu koreksi/balik pada branch tanpa descendants | Lot IDs tetap sama di tujuan; qty/nilai perusahaan dan GL tidak berubah. Biaya operasional proporsional dan final residual habis; inverse exact gudang+lot+sign. Transfer lanjut dari tujuan mempertahankan genealogy; balik asal setelah descendant aktif ditolak atomik bila canonical/lot dependency melarang. |
| S03 | Receipt dengan dua raw PO rows SKU sama; 100 karung×25 kg, terima60 lalu master diganti20 dan terima40 | Raw rows tidak digabung jadi satu lot: key order_item_id/urutan/ratio immutable; qty1500+1000, bukan1500+800. Aggregate raw qty/book sama dengan item_leg68. Receipt fisik belum diakui tidak membuat stock/lot; recognition membuat sekali. Invoice69 setelahnya **0 stock/lot baru**. Tolak41 dan race dua penerimaan sisa40 tanpa doubleclaim. |
| S04 | Sale31 normal dan replay dengan key sama | Satu outgoing mirror; pengurangan qty/HPP sesuai canonical, per-lot FIFO fisik tidak mengganti metode book. Replay sama ID/tanpa mutasi. Stok kurang/perusahaan lain ditolak tanpa aux/canonical/journal write. |
| S05 | Shipment46 60 lalu40; koreksi/Hapus pada source terpisah yang belum punya dependent invoice/return | Setiap typed leg keluar/balik satu mirror; versi replacement kedua kaki memakai original raw snapshot untuk inverse. Sisa order tepat, DP tidak ikut berubah. Tagihan dari shipment **tidak mengurangi stok atau lot kedua kali**. |
| S06 | Physical51 tagihan direct lalu koreksi qty dan Hapus sah pada source terpisah | Gerakan snapshot physical benar yang dimirror; koreksi monetary-only tidak mengarang outgoing; inverse source_fisik tertaut dan replacement tepat. Bandingkan direct dengan from-shipment agar origin stock event tidak dihitung ganda. |
| S07 | Sales return tracked single-lot atau seluruh remaining multi-lot | Actual canonical HPP dipertahankan. Origin linkage exact dapat mengembalikan lot yang memang terbukti; refund/kredit bukan gerakan kedua. Retur balik exact atau penolakan descendant tetap atomic. |
| S08 | Sales return parsial multi-lot; berikutnya return sisa; source prefrontier terpisah | Partial yang tidak menentukan lot membuat **lot retur baru** dari event nyata, book actual/op NULL, `unknown_mapping`+qty. Tidak memilih origin lot sembarang. Return berikut tidak doubleclaim physical origin atau memulihkan lot tertentu setelah mapping unknown. Prefrontier tidak mendapat harga/batch historis fiktif. |
| S09 | Purchase-return69 create lalu Ubah/Hapus pada branch sah | Satu outgoing source typed; inverse membaca item revisi original, replacement current. Kredit pemasok≠refund; invoice/refund ordinal_stok NULL menghasilkan **0 peristiwa_lot72**. Jika canonical cost≠credit dan writer fail-closed, seluruh state tetap; jangan ubah harga/PPN untuk memaksa lolos. |
| S10 | Positive qty dengan operational0, lalu transfer dan konsumsi lanjut; small residual | NULL tidak disamakan dengan0. Gunakan source/nilai nol yang sah, bukan edit tabel. Contoh source0.000003 unit/op1 minor: tiga consume0.000001 membawa residual final tepat; pada zero op sumber setiap leg0 tetap sah. Tidak ada negative residual atau nilai muncul sendiri. |
| S11 | Historical inverse original proven prefrontier/opening baseline, tanggal sah sebelum activation | `historical_inverse`, asal_id aux NULL dan provenance original actual. Negative hanya activation-unidentified basis; positive compensation book actual/op NULL. Raw conversion book tak teralokasi tetap unidentified book/op NULL, tidak membagi SKU cost secara fiktif. Tidak menolak hanya karena activationdate; canonical period/per-pair latest-date/lot-birth guards tetap berlaku. Tanpa source prefrontier sah: BLOCKED, jangan seed ordinal palsu. |
| S12 | Error setelah official writer return sebelum COMMIT; deferred immediate pada completed call terpisah | Seluruh canonical/aux/nonce/policy/queue rollback pada error. Callback normal vs `SET CONSTRAINTS ALL IMMEDIATE` setelah call lengkap menghasilkan sama; current tx queue habis, bukan drain tx lain. R8/R9 existing boleh dirujuk jika exact/source sudah tercakup. |

Jangan mencampur seluruh lifecycle pada satu SKU: descendants dari S02/S05 dapat
secara sah menahan inverse dan merusak isolasi oracle yang lain. Prioritas run
awal S01/S02/S03/S04/S05/S09, lalu risiko compatibility S06/S07/S08/S11, terakhir
edge S10/S12 dan concurrency. Root dapat membatasi satu branch per kasus.

## Race lama/baru dengan lock yang benar-benar berbeda

Gunakan dua koneksi principal sah, gudangG1/G2 dan SKU input/output yang
seluruhnya disjoint dalam perusahaan yang sama. Satu pasangan shared SKU tidak
menguji inversion company-lock/counter karena sudah terserialisasi lebih awal.

1. A: native30 lama menyelesaikan call dan menahan transaksi singkat sebelum
   COMMIT. B: new72 pada G2/SKU2 mulai. Observer mengambil wait graph read-only.
   B harus menunggu auxcompany tanpa memegang counter-row yang diperlukan A.
   Lepas A melalui barrier; B commit atau stale-preview yang dijelaskan.
2. Balik urutan: new72 A memegang transaksi; native30 B pada disjoint pair.
   Capture BEFORE STATEMENT `nomor_transfer_stok` company gate sebelum counter.
3. Tambah satu pasangan native33 inverse+replacement vs72 dan satu transfer
   lama vs72 jika belum dibuktikan. Union canonical locks + aux company urut
   konsisten; deferred callback tidak mengambil counter dalam urutan terbalik.

Bedakan relation ROW EXCLUSIVE dari counter row/transaction wait; rekam
`pg_blocking_pids`, wait_event dan lock graph, bukan sekadar durasi sukses.
Tidak memakai identity switch, GRANT, disabled trigger atau sleep panjang.
Fail pada40P01/timeout tak terjelaskan/overlap tidak terbukti. Catat ordinary
stale response sebagai statusnya sendiri, bukan PASS posting transaksi kedua.

## Bukti akhir dan syarat penghentian

Untuk setiap kasus, receipt berisi source seal/manifest, case/tenant/principal
label (tanpa auth), request/tx/outcome, ID canonical leg/version/aux/lot,
raw-source snapshot hash, journal/stock before–after dan SQLSTATE. Tiap commit:

- Qty aux per gudang/SKU sama dengan seluruh stock canonical, bukan hanya pair
  yang kebetulan di form. Nilai book/GL tetap canonical; operational terpisah.
- Exact inverse tetap menjaga jurnal asli, date, actor dan audit; snapshot master
  baru tidak mengubah original ratio. Unknown op cost tetap NULL secara eksplisit.
- Queue current tx kosong, source hash cocok, tidak ada duplicate event/key/claim,
  tenantB tidak berubah. Source ACL private tetap ditolak tanpa mencoba GRANT.
- Tulis pre/post intent untuk recovery; unresolved POST menghentikan kasus,
  bukan retry otomatis. Jangan reset fixture existing untuk mendapat state bersih.

Belum dibuktikan oleh dokumen ini: seluruh S01–S12/race baru, HTTP/browser sumber
yang belum diserahkan root, source/grant runtime exact terkini dan rollout.
Root menentukan runner/slot dan promosi setelah meninjau rencana; tidak ada
entry executable otomatis atau fixture baru yang dibuka oleh file ini.
