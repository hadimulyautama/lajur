# Koreksi rumus kapasitas — belum ada GO clone

Koreksi root setelah sesi browser: rumus frozen helper adalah `free >= max(512 MiB, 5*database_bytes +256 MiB)`, rujukan `rebuild/tools/maintenance/operator_core.py:311` dan `maintenance_core.py:368`. Rumus512MiB+5×DB dalam rencana awal di bawah keliru dan kesimpulan kekurangan63,86MiB DICABUT. Angka pengukuran awal tetap disimpan sebagai bukti historis, bukan kapasitas terkini.

Dengan angka lama DB32.552.639B dan free665.227.264B, estimasi free sesudahclone632.674.625B dibanding batasmax536.870.912B memiliki margin95.803.713B (~91,37MiB). Ini belum mengukur overhead dump/restore/WAL nyata atau perubahan volume setelah browser. Wajib preflight ulang dengan helper/rumus yang sama dan GO root sebelum dump/create/config periode. Tidak ada clone atau perubahan periode yang dijalankan. Saat ini parent browser QA masih aktifrev1 akibat UPDATE409; diagnosis root didahulukan.

Bukti koreksi terpisah: LOT72-CLOSED-CLONE-CAPACITY-CORRECTION.json.

---

# Rencana awal tersimpan (bagian rumus kapasitas telah disupersede di atas)

# Periode tertutup — rencana fixture turunan, HOLD

Sumber exact default72/schema9980 di container541 yang sama. Tidak ada dump/create/UPDATE periode yang dijalankan. Bukti preflight: LOT72-CLOSED-CLONE-PLAN.json.

## Kapasitas

Ukuran DB32.552.639 byte. PGDATA volume1GiB, free665.227.264 byte. Setelah tambahan satu DB minimal32.552.639 byte, free optimistis632.674.625 byte. Gerbang512MiB +5×ukuranDB =699.634.107 byte; kurang66.959.482 byte (~63,86MiB), belum WAL/temp/metadata. Host arsip85,9GB bebas, tetapi itu tidak menambah ruang volumePGDATA. Karena gate gagal, jangan dump/clone/config periode. Jangan hapus fixture/file lain atau memperbesar infrastruktur diam-diam. Perlu kapasitas tambahan melalui pembersihan fixture yang sudah selesai dan memang disetujui oleh pemiliknya, lalu preflight ulang; tidak ada tindakan pembersihan yang diminta/dijalankan di sini.

## Prosedur setelah kapasitas dan setup tepat diotorisasi

1. Pin container541 networknone, sourceDBexact dan module9980, targetDBbaru unik `lajur_lot72_closed_9980_<suffix>` belum ada. Jangan mengubah current manifest/runtime sumber. Rekonsiliasi slot; jangan template-clone sumber, jangan putus koneksi pengguna atau root.
2. Operator postgres yang sudah sah membuka transaksi REPEATABLE READ READ ONLY pada sumber, mencatat table/schema/ACL/roleOID/module, fakta dan digest ledger/lot/register/periode serta pg_export_snapshot. `pg_dump -Fc --snapshot=<id>` memakai snapshot yang sama, langsung disimpan600 pada folder arsip privat existing di host. SHA256/size dan pg_restore --list dicatat. Exporter ditutup sesudah dump; tidak ada dump produksi/kredensial/globalroles.
3. `createdb --template=template0 <target>` lalu pg_restore --exit-on-error di target saja, tanpa --clean/--create lintasDB, tanpa --no-acl atau grant baru. Roles/OID cluster yang sama dipertahankan. Tidak ada migrasi ulang. Cocokkan digest/sourcepin/ACL/role/principal mappings target dengan snapshot. Verifikasi TLS hostname dan verify-full dari genuineA; buat manifest target tersendiri, bukan mengganti LOT72-FIXTURE-CURRENT.json.
4. Sebelum mengunci: genuineA public72 preview tanggal10Des pada salah satu empat sumber QA yang masih utuh harus lulus, public periode_jurnal_manual35(date)=true; simpan fingerprint dan request/document/eventIDs pada receipt unik. Bukan apply positif/COMMIT finansial.
5. Hanya setelah otorisasi setup khusus: postgres pada TARGET menyeleksi tepat satu baris periode milikCompanyA yang mencakup tanggal10Des, merekam ID/digest awal. Transaksi UPDATE satuID+company+terbuka=true→false, assert rowcount1 dan tidak ada perubahan lain, COMMIT konfigurasi fixture target. Tidak mematikan trigger, tidak mengubah role/ACL, tidak memanggil helperprivat. Tabelperiode FORCE RLS; triggerkunci_otoritas tetap enabled, mengunci advisory globalotoritas yang ada sehingga setup harus serial singkat. SQL tidak boleh dijalankan di sourceDB.
6. genuineA publicreader period=false kemudian preview dan apply72 (fingerprint sebelum perubahan) harus menolak periode/fingerprint stale tanpa posting. Setiap attempt BEGIN→satu publiccall→ROLLBACK selalu, termasuk jika ACK tak terduga. READ ONLY facts sebelum/sesudah di target harus sama (kecuali satu konfigurasi periode yang sengaja berbeda dari snapshotawal); request status absent. Source facts/module/periode/digest tetap sama pada snapshot yang disepakati; tidak ada uji HTTP/hosted dari ini.
7. Tutup semua koneksi khusus target. Target disposable dapat ditahan sebagai bukti atau dihapus oleh pemilik fixture lewat cleanup terpisah yang sah setelah memastikan nol koneksi; tidak menggunakan FORCE/terminate. Arsip/bukti dipertahankan sesuai rencana.

## Status

PLAN ONLY / HOLD kapasitas. Perubahanperiode belum diotorisasi untuk dijalankan dan tidak dijalankan. Tidak ada CI, browser, Beta, grant, role baru, private function, transaksi finansial atau data usaha yang disentuh.
