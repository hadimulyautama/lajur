# PPN — handoff penerus seal privat

Status: **GETTER_PATCH_TESTED_WITH_SYNTHETIC_ROWS / SUCCESSOR_NOT_SEALED / HOLD_RELEASE**. Basis exact a5a0a8aa99dfa8fa9d10b0a9c28534124decdee2. Review Tim Satu 01a269ce-5e65-7556-baf9-6f81b5f4d755 dipakai ulang. Tidak ada migrasi bernomor, marker, hosted flag atau SQL registry baru yang dipasang.

## Delta yang selesai

`financial_startup74.expected_system_catalogue` kini mendelegasikan ke getter pasangan bila footprint pasangan ada. `aset_gate62.system_catalogue` tidak lagi membaca konstanta74 langsung untuk kontrak financial. Getter pasangan hanya mengembalikan fingerprint draft sesudah seluruh71 pemeriksaan asli penerus lolos. Sync startup, delegasi72/73, jalur bank, role-login bridge dan async worker memakai sumber kontrak yang sama. Shape Boolean dan hasil katalog diperiksa secara bertipe; nilai integer1 tidak menyamar sebagaiTrue. Pin lama dan seluruh SQL/schema payload tetap byte-identik.

Fingerprint baru berasal dari proof draft yang sudah ada, bukan dihitung adaptif saat startup. Sumber Sistem mencakup trigger internal pada `pengguna`; FK aktor baru menambah metadata itu. Perubahan hash adalah perubahan katalog struktural, bukan bukti jurnal historis berubah. Fingerprint draft61bb… tetap **bukan seal final profil Sistem resmi**. Guard fixture menolak RAILWAY_* dan flag mati; tidak diubah.

## Bukti dan batas

12 kasus unit kontrak selesai:11 lulus pada run awal, satu kasus diperbaiki pemilihan entry point-nya dan lulus pada run delta. Run awal menguji startup operator yang memang membaca marker privat; assertion publik tetap ketat dan run delta memakai public getter bank. Tidak ada assertion produk dilonggarkan. Test memverifikasi semua71 check satu per satu menolak drift sync/async, partial install, pin rusak, login bridge tidak mencapai LOGIN compatibility read jika metadata rusak, serta delegasi getter. Baris hasil DB adalah sintetis; ini bukan ujiPostgreSQL, HTTP, Rust, role nyata atau browser. Bukti96/71/45/13 sebelumnya tidak diulang dan tetap memiliki cakupannya sendiri.

## Kontrak migrasi/registry yang perlu dibekukan bersama Tim Satu

1. Integrator memilih exact integration SHA dan nomor penerus dari antrean terbaru. Jangan mengasumsikan0075 tersedia. Lampirkan map registry74 terotorisasi lengkap71 marker dan manifest input sumbernya; jangan membaca registry privat dengan role aplikasi. Salinan map bukan data perusahaan.
2. Pertahankan payload dua tabel+wrapper yang SHA-nya sudah dicatat, kecuali perubahan terpisah direview. SQL baru bersifat additive terhadap histori: tidak UPDATE versi/jurnal, tidak mengubah tambah_versi_pajak, COA, tarif atau pembulatan. Identitas akun tetap eksplisit per tenant.
3. Rancang satu registry successor dengan map tertutup, equality exact dan penolakan marker hilang/asing/ganda atau SHA salah. Definisikan hash sumber dengan konvensi installer kanonis sebelum membuat bridge; buktikan tidak ada hash yang bergantung pada dirinya sendiri. Tidak mengisi placeholder dengan hash hasil observasi agar tes lulus.
4. Bridge getter74 mempertahankan signature/ACL pemanggil lama dan hanya mengenali keadaan baseline exact atau penerus exact yang lengkap. Penerus memvalidasi map secara independen; jangan successor memanggil getter74 sementara getter74 memanggil successor. Registry bukan pengganti pemeriksaan katalog, role, RLS dan readiness. Tidak mengembalikan hash74 konstan untuk sembarang successor dan tidak menerima count>=71.
5. Karena bridge mengubah definisi fungsi, fingerprint seluruh katalog yang mencakupnya dapat berubah lagi. Kalibrasi **komposisi final sekali** pada PG18.7/schema0074+profil Sistem resmi, bukan menggabungkan pin dari dua fixture. Rekam sumber/profil/owner/ACL/role/OID-binding, exact before/after serta semua check yang berubah. Seal startup sync, worker async, role-login, verifier dan reader berasal dari satu manifest final. Tidak mengganti pin74 asli; gunakan overlay successor dengan verifikasi predecessor exact.
6. Tetapkan paket rollback pembaca sebelum mengaktifkan writer baru. Paket itu tetap memahami successor dan menjalankan pemeriksaan exact; hentikan writer pasangan melalui kontrol rilis yang disetujui, sambil mempertahankan pembaca legacy. Raw99/raw101 tanpa bridge **bukan** rollback sehat yang terbukti. Jangan menganggap flag fixture saat ini sebagai fitur hosted yang boleh dinyalakan.

## Matriks gerbang terarah untuk integrator

| ID | Fixture/aksi | Hasil wajib | Status sekarang |
|---|---|---|---|
| S01 | Baseline74 resmi sebelum DDL, A/B manusia dan System41 | Semua gate existing hijau; checksum/payload historis tercatat | Belum dijalankan baru; proof staf lama terbatas |
| S02 | Pasang successor sekali via operator, ulang installer menurut kontrak | Satu marker exact; readiness sync/async/verifier sependapat | Menunggu map/nomor/seal |
| S03 | Masing-masing marker hilang/asing/SHA salah; satu objek/ACL/RLS/owner rusak | Startup/worker/reader fail closed; rollback transaksi tamper | Unit metadata sintetis saja; PG belum |
| S04 | Human admin/viewer/nonaktif, identity, A/B dan System41 | Hak lama utuh; Sistem tidak EXEC simpan pasangan; tidak ada akses lintas tenant | Belum uji role resmi |
| S05 | Rust receiving/closing_preview dan semua pengguna registry74 | Reader lama menerima hanya predecessor/penerus yang disahkan; drift ditolak | Source audit saja |
| S06 | Simpan pasangan lalu transaksi lama+baru lewat writer kanonis | Receipt, versi, akun dan jurnal tetap; tidak ada duplikat retry | Reuse proof lama; perlu delta final composition |
| S07 | Rollback aplikasi ke paket kompatibilitas setelah data baru | Reader existing sehat, writer baru berhenti sah, histori masih terbaca | Belum diuji |
| S08 | Backup sebelum/sesudah successor; restore ke dua klaster sintetis terpisah | versiPG/extension/owner/ACL/binding sah, katalog exact, jumlah+digest snapshot/jurnal/receipt cocok | Belum diuji |
| S09 | Native final UI/CSRF/date stale/Back/HP+desktop | Satu Simpan, tanggal efektif benar, tidak ada role/tenant leak | Belum ada runner final sah |

Periksa semua call site `registri_inti_keuangan74`, bukan hanya layar Pajak. Source review Tim Satu menunjukkan closing_preview.rs dan receiving.rs; inventaris call site lengkap pada exact integration SHA harus dilampirkan. Jangan ubah reader Rust menjadi menerima hash apa pun atau NULL. Cache health tidak cukup sebagai proof startup/posting.

## Backup, recovery dan preservasi

Gunakan hanya database sintetis milik pengujian. Backup mencakup schema, tabel, sequence, registry serta mapping role yang diperlukan; rahasia tidak masuk bukti/Library. Simpan versi tool/server, manifest objek, checksum arsip dan digest data per tenant. Restore ke klaster terpisah, bukan reset lab bersama atau database yang sedang dipakai. Bind role/OID harus melewati provisioner/resolver resmi dan verifier; jangan UPDATE binding mentah bila OID berbeda. Jika itu belum didukung, restore tetap BLOCKED sampai kontrak recovery disepakati. Jangan mengklaim pg_restore sukses cukup tanpa verifier dan transaksi kanonis yang sah. Jangan reset sequence/nomor untuk menutup gap rollback. Setelah bukti tersimpan, bersihkan hanya fixture sendiri dan verifikasi proses/data/berkas rahasia hilang.

## Blocker nyata dan pembagian

Tidak ada runtime PPN tersisa: cleanup terdahulu menyatakan tiga klaster milik tes berhenti dan root runtime dihapus. Profil Sistem resmi belum tersedia pada jalur sah di sini. Provisioner existing mensyaratkan socket administrasi; percobaan TLS terdahulu ditolak dan guard dipertahankan. Mandat ini tidak membuka socket/runner yang pernah ditolak, sehingga tidak mencoba provisioning mentah atau mengganti identitas. BinerPG18.7 saja bukan fixture0074/System41 yang terbukti.

Tim Tiga menyerahkan patch getter+unit+kontrak ini; Tim Satu menetapkan nomor/map/seal dan jalur fixture/recovery resmi, lalu satu kandidat gabungan diuji sesuaiS01–S09. Sesudah kontrak itu tersedia, hanya delta final composition yang perlu dijalankan, bukan mengulang seluruh bukti identik. Tidak ada perubahan atau pengujian ulang Neraca. Belum siap deploy.
