# ADR-0001: Penerimaan PO dan SearchSelect satu paket

**Status:** Accepted untuk batas arsitektur; implementasi/QA/rilis belum selesai.
**Tanggal:** 8 Desember 2026.
**Pemilik implementasi dan rilis:** root. Review independen Akuntansi, QA, UX, SRE bersifat terarah; bukan penulis paralel.

## Context

Baseline Beta#83 17e83bb/schema0067. User memasukkan pemilih satu kolom ketik/filter/pilih lintas halaman ke pekerjaan Penerimaan PO yang sama. Tidak ada rilis picker tersendiri. Lima keluarga picker lama memakai API/cache/metadata berbeda; enum dan filter daftar bukan pemilih relasi. Dokumen/writer65, mesin stok dan jurnal kanonis tidak diduplikasi. Sumber aset receipt65 menolak barang; invoice barang langsung menggabungkan stok+utang sehingga tidak dapat dipakai sekadar mencatat kedatangan.

Standar8Desember wajib untuk agenda baru: React/TypeScript mandiri, REST/OpenAPI3.1, Laravel Rust/Cargo dengan presentation/endpoints+controllers, business/use_cases+services, persistence/repositories+dao. Satu database/service Beta existing, tanpa integrasi Flow atau infra baru.

## Decision

1. Frontend mempunyai sumber/dependensi/build/test sendiri. Satu SearchSelect dipakai oleh form baru serta adaptor form legacy. Hanya satu input yang terlihat untuk relasi, ID terpisah dari label; query bukan identitas transaksi. Respons lama dibuang, cache terikat actor/perusahaan/konteks, data per muat maksimal20 ditambah selected-extra yang terpisah. Tidak merender seluruh histori atau mengubah ketentuan writer.
2. Adaptor tiap keluarga legacy mempertahankan URL/kontrak lookup, metadata pilihan, event perubahan dan aturan masing-masing. Tidak mengubah enum/status/cara bayar menjadi pencarian. Pencarian NoJS yang sudah ada tetap fallback, bukan dihapus atau diklaim identik dengan UI JS.
3. Rust API baru memakai tiga lapis fisik. Controller hanya memetakan HTTP→usecase→DTO. Business bebas dari HTTP/SQL/ORM dan menggunakan kontrak repository. Persistence menjaga akses PostgreSQL asli per principal, TLS VerifyFull, transaksi dan satu writer kanonis. Tidak SET ROLE atau memberi grant ke fungsi privat.
4. FastAPI/Uvicorn menjadi ingress/kompatibilitas selama transisi, React berupa artefak statis, Rust di loopback privat proses yang sama resource-nya. Empat worker akuntansi legacy tetap satu pemilik. Tidak boleh mempercayai header actor/company mentah; kanal antarkomponen harus terautentikasi, terbatas metode/path/body/perusahaan dan diuji terhadap pemalsuan sebelum diaktifkan.
5. Cookie sesi dan CSRF existing HttpOnly. Frontend mendapat bootstrap server no-store, bukan membaca document.cookie atau menyimpan kredensial database. Validasi final sesi, perusahaan, keanggotaan, CSRF dan periode tetap server.
6. Penerimaan fisik belum terverifikasi kendalinya tidak menambah stok milik perusahaan/GL. Pengakuan kendali dengan biaya sementara terverifikasi memakai DrPersediaan/CrGRNI, tanpa PPN buku atau AP faktur. Tanggal fisik, kendali, pencatatan dan penutupan terpisah. Snapshot satuan PO digunakan, bukan master terkini.
7. Tagihan dari Penerimaan adalah kontrak berikutnya, bukan fitur baru paket ini. Jangan menerima ulang stok/nilai sumber saat menagih. Estimasi PPN PO tidak dibawa sebagai PPN final. Koreksi downstream/variance/pajak belum didukung harus tertahan eksplisit.

## Options considered

- **Reuse inti existing dengan adaptor bertipe barang — dipilih.** Menjaga satu sumber audit, pergerakan dan jurnal; perlu membuktikan jalur sumber stok baru, rekonsiliasi GRNI dan kompatibilitas reader.
- **Pakai writer invoice langsung untuk receipt — ditolak.** Mengasumsikan tagihan/tanggal yang belum ada, berisiko stok dan kewajiban ganda.
- **Frontend/mesin terpisah per modul — ditolak.** Mempertahankan UX ganda dan memperbanyak drift/penulis.
- **Rewrite seluruh Lajur — di luar cakupan.** Alur lama tetap bertahap dan kompatibel.

## Consequences and gates

Paket lebih luas dari patch83; belum boleh dinyatakan selesai sebelum frontend/API dapat diuji independen, kontrak cocok, satu alur nyata HP/desktop+PostgreSQL sintetis, replay/race/cutoff, backup/restore/migrasi/rollback dan exact targeted checks lulus. Tidak menjalankan fullCI tanpa perintah eksplisit. Toolchain MacARM tidak dapat langsung dijadikan binary Linuxamd64; build resmi/checksum/kapasitas harus dibuktikan. Default pool/TLS framework tidak diasumsikan cocok. Build berat dikoordinasikan, tidak mengganggu proyek lain.

## Action items

- [ ] SearchSelect core/test lalu adaptor keluarga legacy dan browser keyboard/HP/NoJS.
- [ ] OpenAPI dan bentuk galat, sesi/CSRF/tenant yang kompatibel.
- [ ] Adaptor receipt barang+rekonsiliasi GRNI dengan core stok/jurnal, tidak invoice baru.
- [ ] Fixture100×25;60 lalu40; ubahmaster20; snapshot tetap2500; tolak41/race; periode asli.
- [ ] Build/tes Rust dan React mandiri, kontrak, runtime supervision/rollback, rilis gabungan terverifikasi.

Bukti source-only awal di runtime: penerimaan-po/{AUDIT-PRASYARAT,AKUNTANSI-KONTRAK,QA-KONTRAK,UX-KONTRAK,ARSITEKTUR-RUNTIME}.md dan pemilih-terpadu/{AUDIT-QA,UX-KONTRAK,DAFTAR-FORM}.md. Dokumen itu rancangan/oracle, bukan kelulusan runtime.
