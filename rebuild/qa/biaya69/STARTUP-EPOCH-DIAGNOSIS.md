# Diagnosis regresi startup PR69

Exact kandidat gagal CI: f91cf280244c075a14c2f3621c4638de0dd29b02. Run47700497139 terarah PASS, Penawaran47700497186/Pemesanan47700497111 gagal pada actual verifier cold42/43. Tidak ada rerun merah atau perubahan Beta saat diagnosis.

## Pembuktian native

Satu cluster PostgreSQL18.7 arm64 baru, networknone, Unix-only dan sumber immutable dipakai untuk bootstrap resmi dan DDL4..58. Tidak ada RPC finansial; jumlah jurnal/baris/draf tetap0. Collector dan launcher ditinjau PostgreSQL independen. Collector bf8a587e07f46c0e0e11d59b84d88b3fdb7451be7d8fad5e071db5012b37bdb4; manifest267file9a59bbab50a4987aa5764556606cb70f54375a2acccaf5233201e46a00b119b8. Run20c0309bf5d4/containerb8cdb14f324fc14ea48acffaf0ce2c615310104989b1535e3b5aca18fcb3ba71 dipertahankan terpisah dari fixture transaksi b6d981b9d38c.

Actual verify dan verify_company_bridge pada42/43 menghasilkan ValueError `Registry Biaya Berulang tidak sesuai.` Footprint57=False tetapi footprint58=True: perbandingan terhadap body pra58 versi56 salah mengklasifikasikan body lama yang sah. Hash fungsi hasil kompilasi asli menunjukkan empat kelompok:

| Epoch sumber | kunci_request_biaya | posting_draf |
|---|---|---|
|42–44|4e605702698b001a2bc0913388e27dc727cc5e197d658c52851eb3d39f585b07|39a93aa62f76cf62e3c5544731dc11685494c3f5abea284c3018e021304dbea6|
|45|bbdec3cb378e8c2cbd95b45a6a0060043c2a04d4844fa3883e4fcf135928ae28|07f60225e6ff63c6fbc2a5563f3c5e63453514015894f885c8ce10f16bedea42|
|46–52|daa8a19582338b649417149a75ea256786be630261c839293c49ff5b53f582e9|74a0d85efb87754d51241fcdd9fcfc4e9ec0c818a57b1e6c76d1a9408ce2f7dd|
|53–57|fb29d45fcf5e09f4eb748f1f458598e4c163bc2fd14bc5629673e4d27eb99fe8|36f02b8a98d21a638b01951f0674921ed8c7c74df722aa22d995ebfffb679e7e|

validasi_request_stok26=55abc36ed18a6792310bb2fc2e2fe87710df0f55a69843f0c75b9cd8044bde2e dan _kunci_request_transfer25=a9832da0199133d17ebfecdd7ab7f72a2d0b5b53a484d8b4b1c162d1f0167f5e tetap42..57. Ubah17 tetapab70d184… sampai56; tidak ada dasar memperluas footprint57.

Setiap epoch menyimpan EPOCH dan BODY privat pada runtime/startup69/20c0309bf5d4/result. Probe dijalankan RR/RO, force rollback dan XID-null.47–55 memang paket parsial; raw56 belum aktivasi dua facade ACL, sehingga hasil gagal metadata pada56..58 bukan bukti runtime rilis ditolak setelah aktivasi yang sah. Jangan menyebut pengumpulan ini semua verifier PASS.

Ekspor pertama Docker cp dari tmpfs menghasilkan0berkas walau collector selesai. Lokasi53berkas asli diperiksa, lalu diekspor lewat exec read-only dengan nama/ukuran/hash/JSON tertutup; collector tidak diulang. Pointer kiniCOLLECTED_EXPORTED_VERIFIED. Launcher diperketat agar ekspor kosong tidak pernah lagi disebut COLLECTED.

## Gerbang perbaikan

Body lama harus dikenali sebagai tuple persis sesuai epoch publik yang tepat, bukan whitelist bebas lintas versi. Semua objek baru58 dan marker startup tetap menandai parsial; hash tak dikenal, campuran tuple, dan transplant body42 ke56 harus ditolak. Tidak mengubah SQL57/58, hak atau pin kontrak historis. Jika query footprint berubah, render bundle dan pin operator harus dihitung serta ditinjau ulang; rehearsal dan config lama tidak otomatis berlaku. Uji ulang hanya pemeriksaan terdampak, bukan CI penuh, lalu baru promosi ke Beta existing setelah seluruh gerbang lulus.

## Perbaikan dan bukti kandidat final

Detektor58 kini memilih satu tuple persis menggunakan sentinel fisik lengkap dengan prioritas53→46→45→42. Tahap lebih tinggi yang parsial tidak boleh turun ke tuple lama. Lima objek tabel dan21 nama fungsi eksklusif58 tetap mendeteksi instalasi parsial, termasuk overload. Fungsi57, SQL57/58 dan pin katalog tidak berubah. Source startup58 `07801a452aff6c8c75bc8e8e4158c8afba94c0f2a96b42f997591a1763daa91e` ditinjau PostgreSQL independen.

Render operator baru `45605483aa0dfedcbafdad2dc9af7c99ab71bd150496c9d28d691d8790fd6e7a` hanya mengganti dua footprint query. Reviewer membuktikan penggantian keduanya kembali menghasilkan byte SQL lama identik; pin operator diadopsi sebelum rehearsal baru, bukan memakai bukti render lama.

Rehearsal native terisolasi run `2ad6c96baedc`, operasi `d0d65c795f57439415db8468efaa6e48`, manifest326file `92c11822f1c317a2d3e7ad75ff120d66bba71eaaac8bc0ad4b339ef22ad2338c`: **PASS**, clone ditutup setelah ekspor terverifikasi. Checker independen `e46a4d53cbd95a234e21557c85bf1ad0669efeb714d7ea68ec64b923c5c4c31a` membuktikan:

- Full56 sah diterima bridge/full verifier; transaksi baca-saja XID-null sebelum/sesudah.
- Whole tuple42 pada sentinel53, campuran45/46, body tak dikenal, fungsi hilang, helper/tabel58 parsial, serta marker58 yatim ditolak. Masing-masing forced rollback memulihkan seluruh snapshot137tabel dan4sequence.
- Operator resmi melakukan backup/restore4sequence dan instalasi57+58 atomik.137→142tabel,53→55modul; delta metadata tetap `33e9d853cbe3f388a7245cd3f5d9b9b9f214900e4847fbdc34b0ccb428b5f19b`, fakta lama dan sequence identik.
- Full58 diterima startup, bridge/full, public58 dan gatePenjualan; RR/RO XID-null serta snapshot142tabel tetap sama. Tidak ada RPC finansial atau perubahan ACL permanen dari checker.

Bukti privat: `runtime/operator69/2ad6c96baedc/result/{startup-compat-before,startup-compat-after,launcher-summary,operation-finished,backup-summary}.json`. Optional57 bukan kasus terpisah checker; guard before57 dieksekusi oleh bundle installer resmi. Ini bukan bukti cloud/PITR atau transaksi hosted. Dua workflow native Penawaran/Pemesanan masih harus hijau pada SHA perbaikan yang dipush; hasil merah f91 tidak dianggap selesai oleh rehearsal ini.71 tes lokal terarah pada discovery, form/detail, bundle dan operator lulus; bukan CI penuh.

Label jatuh tempo kini menyatakan hari dari tanggal kejadian terjadwal. Contoh31Jan+7hari=7Feb meski Sistem memproses10Feb; perubahan presentasi dan tesnya tidak mengubah perhitungan SQL.

## Pemulihan gerbang migrasi hosted —7Desember

Reader431a828 dan DB060cc5d aktif dengan seluruh worker0, readerlama REMOVED. Operasi `3b5306e8644b45d89dfbeef791df6103` berhasil backup/restore137tabel–4sequence, tetapi psql melewati sisa budget74,084detik pada finalDO setelah DDL58/marker dan sebelum COMMIT. Operasi FAILED/UNFROZEN. Readback membuktikan registry tetap56/53modul,44sourcechecks lulus, definitions/ACL persis, owner/overrides kosong dan tidak ada backend migrasi tersisa. Tidak diulang.

Snapshot finansial sesudah unfreeze berbeda karena **dua Biaya manusia baru setelah unfreeze**. Audit agregat membuktikan jenis pelaku/waktu tanpa mengekspor isi transaksi. Hash12jurnal lama,24baris,12auditposting,12auditdraf dan12draf lama tetap persis. Penambahan pengguna dipertahankan; cadangan lama tidak direstore menimpanya. Bukti privat `promotion69/{RECONDETAIL69V2,AUDITROLLBACK69V2}-RESULT.json` serta penutupan `OPERATOR69V2-CLOSED-FAILED-ROLLBACK.json`.

Profil sekali pada fixture58: exact finalboolean48kondisi menghasilkan cost464.357,73/1.319node dan JIT2.944fungsi;48standalone masing-masing di bawah100.000cost. Satu pasangan ON→OFF menghasilkan1.489,70→128,87ms dengan booleanFalse yang sama, RR/RO XID-null dan rollback. Ini bukan ABBA/p95, bukan perbandingan owner-role/Beta, dan belum membuktikan seluruh74detik hosted disebabkanJIT. Bukti `profile69/5c1878d4d8e7/report.json`, SHAe895145e07b958879100b831ef8bbffe15286403c3a156666aba25c7a9e97c98.

Delta minimal operator hanya `-c jit=off` pada **environment childpsql migrasi**. Server/global/role tidak berubah; SQL/render456054, core50fab, semua kondisi/pin dan timeout90/30 tetap. Tes baru memeriksa actualcallback meneruskan SQL/deadline/options/env yang sama.21tes operator/bundle PASS. Alternatif pemecahan guard disimpan sebagai patch backlog belum diuji, tidak dicampur kandidat ini.

Rehearsal baru `b25f0fc5aa3c` pada clone networknone dengan0,5CPU/500.000.000byte PASS; workertransport12,628detik (bukan benchmark/p95). Backup/restore137tabel–4sequence, migrasi142tabel/55modul, fakta/sequence lama serta golden33e9 tetap. Manifest325file6e1c4590baf858d7e02bdfb5ad43c162e092fc8e8c5f4ce7186c2e5235d7de7d, main8b928c44bc94eafc86320e6f8792cd52e19de31b2d27275ef4875b0bc770afec. Clone ditutup setelah ekspor terverifikasi. Rehearsal ini menutup delta proses, tidak mengulang9kasusstartup atau QA finansial/UI yang tidak berubah. Promosi ulang harus memakai operasi/segel baru sesudah exactcheck; source/runtime dan pengguna tidak ditimpa.
