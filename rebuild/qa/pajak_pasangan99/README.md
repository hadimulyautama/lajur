# PPN standar dua arah — kandidat privat Tim Tiga

Basis resmi #99: `4a68bf6886c7cce4097dd91e615b50ed23d32c46` (tree `8d55e1ad765bb6611f744ed65bc9cf0f87a5f946`). Branch: `fitur/ppn-pasangan99-tim3`.

Status: siap review integrator; **bukan migrasi/rilis hosted yang siap dipasang**. Tidak ada push, PR publik, deploy, perubahan Beta/produksi atau CI penuh.

## Perubahan

- `/pajak/baru` menawarkan satu nama dan tarif efektif. Admin memilih dan mengonfirmasi akun Masukan/Keluaran perusahaan, masa berlaku dan rujukan. Tidak ada default tarif atau penebakan COA.
- Satu Simpan memakai satu transaksi SQL, memanggil `tambah_versi_pajak` existing dua kali. Hubungan master/versi kedua arah eksplisit, tenant-qualified, immutable dan auditable. Retry mempertahankan UUID permintaan/payload; konflik tidak menghasilkan setengah pasangan.
- Katalog membedakan berlaku sekarang/dijadwalkan. Pemilih Tagihan Pembelian memakai master Masukan dan tanggal faktur; Faktur Jasa memakai versi Keluaran yang sesuai tanggal. Pilihan lama tidak diganti diam-diam ketika tanggal berubah.
- Initial slice hanya `terutang`, DPP `umum` 1/1. Alur lanjutan satu arah/legacy dipertahankan. Tidak mengadopsi histori berdasarkan nama, kode, persentase atau nominal yang kebetulan sama.
- Konfigurasi pajak tidak membuat jurnal. Posting, pembulatan dan snapshot tetap writer existing; akun transaksi berasal dari versi yang tersimpan.
- GET form standar mempunyai scaffold field sebelum query akun. Hook controller bersama hanya menambahkan parameter tanggal pada lookup PPN Pembelian; default modul lain tidak berubah.

## Skema dan kesiapan

`schema-draft.sql` menambah dua tabel metadata dan satu wrapper, bukan counter/subsistem perhitungan. Tidak menambah nomor migrasi atau entry registry bersama. Tidak mengubah SQL migrasi lama, pin lama atau body writer akuntansi lama.

Global frozen schema74 mendeteksi delapan perubahan katalog akibat objek/FK baru. Draft successor memverifikasi delapan delta exact plus seluruh objek/ACL/RLS baru; 71 pemeriksaan lulus pada PostgreSQL18.7 dan dua tenant sintetis. Source SHA SQL juga diverifikasi. Penambahan marker percobaan milik fixture sempat membuat empat fungsi registry lama mengembalikan NULL; marker itu dibersihkan secara terverifikasi, registry lama dipertahankan. Tidak ada marker draft tersisa.

`pajak_pasangan_startup` sengaja menolak konteks `RAILWAY_*` dan membutuhkan flag fixture privat. Shared hook `financial_startup74.py` mempertahankan pin/check lama. **Integrator harus menetapkan nomor, registry dan successor contract/seal hosted yang sah, termasuk profil System41, sebelum integrasi Beta.** Jangan menyalakan flag fixture pada hosted atau melonggarkan pin untuk melewati gerbang.

## Bukti dan batas

- 97 tes terarah: 96 lulus; satu kegagalan stream error-state yang sama direproduksi pada source exact99 di memori (`test_pajak_stream...test_failed_query_keeps_form_and_table_and_retries_same_get`). Tes tidak dilemahkan. Python/JavaScript syntax lulus.
- PG: atomic rollback arah kedua, request berubah ditolak, retry/concurrent retry, dua tenant, status dua arah, akun hilang/nonaktif, stale/expired date, purchase/sale posting, saldo jurnal, snapshot lama, native HTTP CSRF/session dan tamper ACL fail-closed lulus.
- Browser: 21 pemeriksaan WebKit390/1366 lulus pada working candidate sebelum delta streaming terakhir, termasuk keyboard Simpan tenantB. Adapter memakai ASGI nyata/PG nyata, relay Set-Cookie dan emulasi303 sebagai `location.replace`. Ini **bukan bukti jaringan hosted atau exact final browser gate**.
- Delta streaming terakhir mempunyai unit scaffold/query-order/ID unik yang lulus, tetapi browser belum lulus: runner ditolak auto-review dua kali karena risiko egress ke hostname fixture mirip Railway. Tidak ada PASS receipt; tidak ada retry lanjutan/bypass.
- Profil legacy staff A/B diuji. Provision eksekutor System41 membutuhkan Unix socket yang diblokir sandbox; guard tidak diubah. Profil eksekutor, jaringan browser native, p95 representatif dan kompatibilitas modul lain belum diklaim lulus.
- Preview Kledo sebelumnya hanya dokumentasi resmi; tidak ada sesi Kledo terautentikasi pada pekerjaan ini.

## Integrasi dan rollback

Tim Satu/Jimmy satu integrator. Shared review: `financial_startup74.py`, `persediaan_form_client.py`, pemilih pembelian/penjualan. Main, sidebar, `/laporan`, backend Rust, perhitungan, query performa dan skema hosted tidak disentuh.

Urutan: review schema/kontrak → alokasikan registry/migrasi bersama → verifikasi PG18.7 System41 dan rollback pada fixture terpisah → smoke exact kandidat browser dengan runner tepercaya → regression delta modul terkait → satu keputusan go/no-go dan slot integrator. Jangan memasang SQL draft dengan aplikasi99 lama.

Rollback saat ini cukup meninggalkan branch privat, karena hosted tidak berubah. Untuk rilis kelak, rollback UI harus tetap membawa successor reader/seal yang mengakui metadata baru, mematikan writer pasangan melalui kontrol rilis sah, dan mempertahankan asosiasi/dua versi/histori. **Raw99 bukan rollback sehat setelah DDL tambahan**, karena frozen contract lama akan merah. Jangan drop tabel metadata atau menghapus versi yang telah dipakai demi rollback.

Fixture sementara: tiga klaster milik tugas diperiksa berhenti; seluruh database, kredensial, sertifikat dan profil browser di root runtime tugas sudah dibuang, keberadaan root diverifikasi nihil. Bukti nonrahasia berada di paket handoff; tidak menyentuh fixture/binary tim lain.
