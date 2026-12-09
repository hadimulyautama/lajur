# Penerimaan Barang + pemilih satu kolom — 8 Desember2026

Pemilik implementasi/skema/rilis: root. Ini satu paket yang belum tayang.
Terakhir Beta diverifikasi #83,17e83bb96b2ca244a3b0bfd31a7f6b678396c671,
schema0067; bukan hasil readback Railway baru pada checkpoint ini. Tidak ada
push, fullCI, deploy atau transaksi Beta pada fase ini.

## Kontrak

Sumber Pemesanan tidak membuat stok/utang/jurnal. Terima fisik menyimpan jumlah
tiba/sisa, tanpa mengarang nilai0. Setelah kendali dan biaya terverifikasi,
adapter menambah stok dan nilai persediaan, kredit GRNI yang terpisah dari
utang tagihan/pajak; tagihan/PPN/retur belum termasuk. Satuan memakai snapshot
PO. Harga dasar historis tidak ditimpa. Ubah/Hapus memakai versi dan pembalik
atomik; aktivitas berikutnya dapat menahan koreksi. Frontier konservatif belum
mendukung semua koreksi berantai.

Stock/cost streams menerima typed leg; posting memakai inti bersama. Nonce
root terpisah dari jurnal anak; source/control/deferred proofs tetap berlaku.
AP/tax role spine dipakai bersama reader dan writer, termasuk histori posting
dan nilai0. Akun dengan jurnal tetap tunduk guard pindah akun existing.

React menampilkan kerangka/filter dahulu, server10/20/50/100(default20),
kartu append HP, sumber PO, tanggal/gudang/jumlah aktual, dampak inline dan
satu Simpan. Tiba fisik dibedakan dari stok buku. Unknown ACK membekukan form
dan menyimpan identitas permintaan pada sessionStorage; tidak autoPOSTretry.
SearchSelect dipakai lagi pada layar lama dengan fallback tanpaJS.

## Bukti sintetis tersimpan

- SQL68 SHA256 e82f7354c3682c0827bef13caf17af126471082d6ebc89da75ab1542e7b16c84.
- Native core60+40/replay/race/tenant dan physical→recognize→Ubah/Hapus lulus.
- FIFO pecahan0/1/0sen, tanggal lintas gudang, AP/tax dua arah, tipe kontak dan
  ancestor zero-valued source lulus; saldo jurnal/stok tidak berubah oleh
  penolakan/perubahan konfigurasi yang diuji.
- Native reader daftar/detail/riwayat/request/choices dan no-XID dua tenant
  lulus. Status fisik terbaru,choice41,history>20 dan parity semua aksi belum
  dibuktikan dalam browser. Jangan menyamakan SQL QA dengan browser/Beta.
- Source67/target68 public readiness genuine A/B lulus. Registry forward67
  hanya kompatibilitas marker, bukan izin rollback ke reader lama.
- Kalibrasi rollback-only192tabel, cored44d965… tetap, metadata target518fb292…,
  delta99297a7a…,10disable/drop trigger terdeteksi; rollback67exact lulus.
  Marker68 hanya dipasang pada clone fungsional, bukan Beta/operator formal.
- Rust35unit; receiving Python29,assets6,rute lama21; UI8mock-HTTP; build
  TypeScript/Vite lulus. Bukan fullCI.
- Linuxarm64 image6e36c7e898a2b6c3864c41c4d1cbf5558b39298dda49d8aea8bab1dbe1962723;
  binary ae1becadef0f3e8693f53d9bffda3370b9e250e78dda783a49dbb5a9b2fb267e.
  /up200 dan sharedlibs lulus. SignedGET503 berasal sertifikat lab CA:TRUE
  dipakai sebagai leaf, dikonfirmasi probe SQLx ca_used_as_leaf. Tidak
  menonaktifkan VerifyFull atau mengganti backendTLS demi meloloskan tes.
- Review QA: status API dipetakan ke enumOpenAPI. UX: filter/posisi Kembali,
  sinkronisasi pencarian dan error jumlah/harga diperbaiki. SRE:5tabel
  account-role trigger ditambahkan ke katalog; grace shutdown web40s/API8s.

Receipt lengkap berada pada runtime lokal penerimaan-po/; tidak menyalin
kredensial, key, dump atau data nyata ke repo. Hasil berhenti direkonsiliasi
sebelum resume; dokumen atau role fixture yang sukses tidak dibuat ulang.

## Gerbang berikutnya — belum selesai

1. Lab disposabel PG18.7 dengan CA+leaf sah dan ruang aktual cadangan >=512MiB;
   pertahankan lab lama. Source hanya dump sintetis owned. RoleOID baru dan
   current-binding/System security diverifikasi; histori tidak ditulis ulang.
2. Actual Rust/BFF HTTP dan browser HP/desktop/WebKit, formulir entry/Ubah/Hapus,
   request recovery/readonly/tenant, TLS negatif, cancellation/commit-loss,
   legacy picker tanpaJS dan regresi invoice langsung.
3. Sealed operator67→68, backup sumber/target + restore/quarantine, fakta lama
   dan4sequence utuh, rollback kompatibel reader68flag0. Kalibrasi rollback
   bukan pengganti gerbang tersebut.
4. Build imagefinal linuxamd64/USER65532, supervisor crash/SIGTERM/drain,
   targeted exact required checks, kemudian push dan satu rilis Beta resmi.
5. Readback commit/deployment/skema/flags/worker/HTTPS. Tidak menyimpan
   transaksi Beta. Cek dampak website ID/EN saat fitur benar-benar dirilis.

Tidak rollback kode ke #83 setelah schema68. Reader68-compatible flag0 harus
tersedia; tidak downgrade/hapus data atau memakai forwardregistry sebagai
bypass readiness. CI penuh hanya atas perintah eksplisit.

## Pembaruan9Desember — kandidat lokal, belum push/deploy
Lab baru bcdc46355ddf… PG18.7 networknone mempunyai CA terpisah dan leaf
CA:FALSE/serverAuth yang lolos nama host. Logical restore source67 dan API68
lulus; ini provisioning fixture baru, bukan klaim disaster recovery. Binding
OID baru dibuat sebelum baseline; histori tetap dan hanya audit setup Sistem
bertambah alami. Role manusia NOINHERIT sama dengan sumber, tidak ada GRANT.
Signed HTTP native A/B, VerifyFull, MAC replay/forgedcompany/invalidpaging
lulus. Launcher web+Rust UID65532 lulus; SIGTERM menghentikan web dahulu lalu
Rust dalam0,27s pada fixture idle, bukan uji drain worker aktif22s. Semua worker
fixture mati. Kesalahan HOME root pada harness diperbaiki ke defaultDockerUID=/.
Desktop1366 melalui HTTPSproxy tertutup→actualUvicorn→Rust→PG lulus login,
daftar/form, receive fisik→Ubah→Batal tanpa mutasi→recognize→Hapus.31,25kg/
Rp312.500 menghasilkan satu jurnal lalu satu pembalik; stok kembali ke sumber.
Observer stok wajib konteks A/B karena peristiwa_stok adalah view terikat
konteks, bukan hitung sebagai postgres. Receipt lama yang salah tetap disimpan;
tiga command sukses tidak diulang. Riwayat DB4versi lulus; render lengkap
riwayat, HP dan directrecognition/Ubahrecognized belum dibuktikan browser.
Review QA independen menutup source Backdirty dengan dataRouter/useBlocker,
state gagal cachedrefetch, fokus dan aria error;9tes form lulus.35tes Rust
setelah pesan profil lebih jelas lulus. Adaptor operator68 memakai backup4
beku, bukan mesin baru;25tes guard transisi lulus dan native formal belum
dijalankan. Reviewer SRE meminta SOURCE67_OBSERVED_HOLD bila ACK gagal; sudah
diterapkan, tidak ada retrySQL atau anggapan rollback hanya dari registry.
Build frontend final lulus; native Linux delta4543d81a… binary4a4cb023… lulus.
Artefak/cache lokal akan dibersihkan sesuai arahan pengguna setelah dependensi
aktif selesai; bukti, checkpoint, backup relevan dan proyek lain dijaga.

## Penutupan QA9Desember — masih kandidat, belum Beta
Sumber aplikasi5c988b381fb35d5f3735ab1fc8866828f28b443a tidak berubah oleh delta
tujuh fixture unit legacy.88tes delta lulus; absence68 eksplisit mempertahankan
guard metadata/registry dan partial68flag0 menolak fallback reader/worker/health.
96berkas kelanjutan selector sudah dijalankan; hanya tiga fixture legacy gagal,
ketiganya kini lulus. Lima berkas sebelum titik berhenti dipakai ulang sesuai
hash. Bukan fullCI. Review QA independen tidak menemukan assertion dilonggarkan.

Actual Chromium1366/390 melalui Uvicorn→BFF→Rust→PG VerifyFull lulus. HP:
terima+pengakuan satuSimpan, Ubah recognized dengan pembalik/pengganti,
BatalHapus tanpa tulis, Hapus berjejak; stok/nilai net kembali baseline.
DirtyBack ditolak sekali mempertahankan input; kelebihan jumlah409 terlihat,
Save tidak aktif; filterBack dan riwayat/tautan jurnal lulus. NoJS formulir lama
memakai native supplier/item; halaman baru memberi pesan pemulihan tanpa aksi
write palsu. Sesi tenantB menolak detailA. Append/scroll restore lintas halaman
belum dibuktikan browser ini. WebKit crash/TLSproxy sebelum HTTP aplikasi:
BELUM DIUJI, bukan kelulusan Safari atau bug aplikasi terkonfirmasi.

Operator formal b3b9ab55cb874966a5043924d30af172 lulus source67/target68,
186→192tabel,64→65marker,6tabel baru kosong dan empatrawsequence tetap;
dua backup/restore diverifikasi dan DBrestore dikarantina. Arsip sintetis
19.865.600byte SHA256c27746f145b07f5c13a15635f05899ee79a2f755c5f0d1fc4030802938220ab6
disimpan privat di runtime; bukan data untuk repo. Loginrole dipulihkan,
lease maintenance dilepas. Tidak mengulang migrasi formal ini.

TLS Beta selfsignedCAtrueleaf ditolak SQLx. Model same-key CAfalseleaf,
CA/trust dan VerifyFull tetap, lulus Python+Rust; hostname/CA salah ditolak;
rollback sertifikat lama memulihkan klien lama dengan Receiving tetap0.
Publicleaf baru0b8e8592ce1d45c59831e215567be0ffce2f6a88f50ce56e7c099338c29e3f21
disiapkan dalam DBBeta memakai key yang tetap, belum dipasang/diaktifkan.
Tidak mengekspor key, mengubah kredensial, HBA atau data bisnis.

Gerbang promosi masih wajib: exact targetedremote, buildfinalamd64, reader68
flag0 pada67, inventaris klien/scope+kapasitas, drain, backup/restore Beta,
migrasi68 dan aktivasi/resmoke exact. Setelah68 kode minimumreader68flag0;
jangan restore menimpa data aktif atau kembali ke reader83. Kartu platform
diikuti bila diwajibkan. Tidak ada fullCI atau hostedfinancialPOST.

Inventaris GitHub:0cache,123artefak,491.628.594byte, tidak ada grup duplikat exact.
Dihapus0. Bukti unik artefak16161725332/run48046474449 diarsipkan privat,
9.010.116byte SHA256e5f3cf5bb9e838ad89404c32371fcdc168804ca70cad634fc90eccf2bf77c9f8;
remote tetap dipertahankan. Tidak menghapus log/run/bukti/rollback.
Dampak WebsiteID/EN: paket hanya Beta akuntansi privat, tidak mengubah materi
publik PadiFlow/TeraFlow atau kontrak integrasi; tidak ada publikasi website.

## Pemulihan dan delta kapasitas operator — 9Desember
Web reader8b0e95d/ec0e733d dan DBreadered032b4/7066d2c6 aktif. Publicleaf
0b8e8592... sudah dibuktikan melalui handshake PostgreSQL VerifyFull, CA dan
nama host tetap serta localhost/publicHTTPShealth200. Receiving/SearchSelect0
dan empatworker0. GlobalPOSTING harus1 karena prasyarat feature health existing;
freeze kooperatif operator/drain, bukan klaim larangan RBAC absolut.
ReadPID1environ ditolak, tidak dicoba ulang/naik identitas; deployedconfig,
active replica, health dan heartbeat stabil/koneksi Sistem0 dipakai.

Percobaan operator da399... berhenti di pemeriksaan akhir gabungan OR:
backend dibunuh signal9, cgroup oom_kill1/peak499.998.720byte. Transaksi
rollback ke67. Cleanup sempat gagal ketika PG recovery. Dua fullsnapshot
berikutnya identik snapshot-before:186tabel/4rawsequence/definitions/ACL.
Ownedcleanup UNFROZEN memakai satu mutex774 dan token/out persis; tidak
mengklaim hold771/772 pada cleanup tersebut. SQL tidak diulang. Source/target
metadata pins dan bisnis tidak berubah. Bukti lama dan kegagalan tetap disimpan.

Renderer diperbaiki: registry dan setiap catalogue_checks() mendapat DO sendiri,
memakai helper shared check_condition, dalam satu BEGIN/lock772+771/COMMIT.
Seluruh before mendahului DDL; marker dan seluruh after sebelum COMMIT.
Modul backend e82... tidak berubah; SQLrender baru
8845fca4d4bf900fcdb33c7f2226c9906bc2019571eebc567b7adca91308eab0.
27unit dan review independen guard lulus; tidak melemahkan assertions.

Fixture baru cf053906... PG18.7, networknone/noports, ownedvolume, CPU0,5,
memory.max499.998.720, shared_buffers128MB/max_connections100:
- latefault di guard after60 lulus: seluruh DDL/marker/fakta/4sequence rollback;
  sampledpeak256.376.832byte, oom_kill0.
- wholeoperator647f7230... lulus17,727detik, source186→target192 dan dua restore
  serta UNFROZEN, sampledpeak457.068.544byte, memory.events max/oom/kill0.
Kernel fixture tidak menyediakan memory.peak: angka tersebut maksimum sampling
20ms, bukan puncak kernel atau benchmark Railway. Hardcap tetap sepanjang uji.
Setup awal OIDcollision dan alat ukur berhenti sebelum transaksi fault diuji;
receipt dipertahankan, tidak diberi label pengujian kandidat yang lulus.
Provisi fixture baru hanya current binding sebelumbaseline +audit alami;
bukan pemulihan data nyata/penulisan ulang histori. Tidak ada GRANT baru.

Syarat berikutnya: exact targetedremote delta, fresh scope/drain/metadata Beta,
operator baru dengan identitas baru setelah source67 sudah terbukti aman,
backup/restore sumber–target, aktivasi dan finalreadback. Operasi gagal tidak
dilanjutkan atau ditimpa. Tidak ada CI penuh, kenaikan budget atau transaksi
hosted. Catatan ini belum menyatakan fitur sudah rilis.
