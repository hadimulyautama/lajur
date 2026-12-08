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
