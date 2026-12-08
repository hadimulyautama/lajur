# Lajur API — kandidat Penerimaan Barang

Status: belum dirilis. Registry belum dikalibrasi (None), router ingress belum
dipasang, dan writer SQL Penerimaan belum dibuat. Jangan mengaktifkan flag
atau menyatakan stok/GRNI dapat disimpan dari kandidat ini.

## Batas lapisan

- presentation/endpoints dan controllers: HTTP, DTO, bentuk galat OpenAPI.
- business/models, use_cases, services, ports: validasi dan kontrak tanpa HTTP/SQL.
- persistence/repositories dan dao: PostgreSQL dengan principal asli dan transaksi.
- bootstrap: komposisi konkret; bukan mesin posting atau penjadwal kedua.
- ../contracts/openapi/v1.json: kontrak draft; tipe frontend dibangkitkan darinya.
- ../rebuild/app/receiving_api.py: ingress sesi/CSRF existing dan hop loopback
  bertanda tangan. Tidak memiliki writer stok/jurnal.

Kanal internal mengikat raw path/query, raw body, actor/perusahaan, principal
beserta OID, boot, nonce dan masa berlaku. Identitas DTO/header browser tidak
menggantikan identitas server. Setiap sesi database dibuka memakai principal
asli, TLS VerifyFull dan CA eksplisit. Tidak ada SET ROLE atau pool bersama.
Dua koneksi maksimum, antre2s, connect3s, transaksi/network6s dan cleanup250ms.
Expiry diperiksa lagi tepat sebelum RPC. Status sukses hanya setelah commit
ACK; kegagalan/timeout setelah COMMIT dimulai menjadi write_unknown.

SQLx masih dapat membaca PG* walau tanpa pgpass. Database.load menolak PG*
ambient; launcher wajib memakai allowlist dan tidak mewariskan variabel itu.
Launcher dan build Linux belum dibuat. Tidak mengubah konfigurasi global Mac
untuk menjalankan backend ini.

## Pengujian lokal yang tersedia

Gunakan toolchain Rust1.99 dan Cargo.lock, offline bila cache resmi lengkap:

- cargo test --offline --features channel --lib
- cargo test --offline --features runtime --lib bootstrap::tests
- cargo test --offline --features runtime --lib config::tests
- cargo check --offline --features runtime

Bootstrap tests memakai pipeline Laravel sebenarnya, tanpa socket/DB.
Registry yang belum terkalibrasi harus mengembalikan503 sebelum koneksi DB.
Itu bukti penolakan aman, bukan bukti Penerimaan sudah berfungsi.

Masih wajib: writer stok/jurnal kanonis dan pembacanya, fixture PostgreSQL
dua tenant, retry/race/cutoff, migrasi/pemulihan/rollback, pengujian TLS dan
kehilangan ACK, React Penerimaan lengkap, browser HP/desktop/WebKit,
supervisi proses dan build Linux, regresi adaptor legacy, serta gerbang
rilis exact. Tidak ada CI penuh tanpa instruksi eksplisit pengguna.
