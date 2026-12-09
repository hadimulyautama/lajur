# Lajur API — kandidat Penerimaan Barang

Status: implementasi dan QA berlangsung, **belum dirilis**. Registry68 sudah
dikalibrasi pada PostgreSQL18.7 sintetis, API/React telah dipasang di kode
dengan flag default mati. SQL adapter memakai mesin stok, biaya dan jurnal
kanonis; bukan penulis kedua. Jangan aktifkan Beta sebelum gerbang runtime,
browser dan cadangan/pemulihan formal lulus.

## Batas lapisan

- presentation/endpoints dan controllers: HTTP, DTO, galat OpenAPI.
- business/models, use_cases, services, ports: kontrak tanpa HTTP/SQL.
- persistence/repositories dan dao: principal asli, transaksi PostgreSQL.
- bootstrap: komposisi konkret, bukan posting atau penjadwal kedua.
- ../contracts/openapi/v1.json: kontrak berversi; generated TypeScript.
- ../rebuild/app/receiving_api.py: sesi/CSRF existing dan hop loopback
  bertanda tangan; tidak menulis stok/jurnal.
- migrations/0068_penerimaan_barang.sql: adapter penerimaan, bukti versi,
  stok/GRNI serta pembalik melalui canonical posting_draf/balik_jurnal.
- ../frontend/src/receiving: daftar, form satu Simpan, detail/riwayat dan
  pemulihan hasil commit yang belum pasti.

Kanal internal mengikat raw path/query/body, actor/perusahaan, principal/OID,
boot, nonce dan expiry. DTO/header browser tidak menjadi sumber hak.
Principal asli memakai TLS VerifyFull dan CA eksplisit, tanpa SET ROLE/pool
bersama. Maksimal dua koneksi, antre2s, connect3s, I/O transaksi6s dan
cleanup250ms; expiry diperiksa tepat sebelum RPC. Sukses hanya sesudah commit
ACK. Hasil tak pasti ditelusuri melalui GET request yang sama, tanpa POSTretry.

Launcher memakai allowlist, membuang PG* dan kredensial lain dari child,
menghasilkan key/boot baru, serta mengawasi proses web dan Rust di resource
existing. Web drain40s mempertahankan budget worker22s; API tetap hidup selama
drain. Flag0 mempertahankan start legacy. Docker membangun frontend dan backend
mandiri dari image versi/digest resmi.

## Bukti dan batas

Native SQL dua tenant sudah membuktikan60+40 karung dengan snapshot25kg,
master berubah20kg, replay/race/overage, pengakuan kemudian, koreksi/Hapus,
basis harga tetap, pembulatan0/1/0sen, cutoff lintas gudang dan batas AP/pajak.
Kalibrasi67→68 rollback-only:192tabel;10negative trigger proof lulus; public
readiness67/68 dengan principal asli lulus. Ini **belum** formal backup/restore.

Rust35unit, Python receiving29+assets6+rute lama21 dan React8mock-HTTP lulus
pada checkpoint yang dicatat. Unit middleware menggunakan cfg(test) no-connect;
jangan menyebutnya bukti database. Build Linuxarm64 berhasil. Native /up200,
tetapi signed SQLx GET tertahan sertifikat lab CA:TRUE sebagai leaf
(ca_used_as_leaf). TLS tidak dilonggarkan; lab baru dengan CA+leaf sah harus
dipakai. Kompatibilitas TLS Beta belum diverifikasi.

Lihat ../docs/PENERIMAAN-BARANG-CHECKPOINT.md untuk antrean gerbang dan rollback.
Tidak ada CI penuh tanpa instruksi eksplisit pengguna.
