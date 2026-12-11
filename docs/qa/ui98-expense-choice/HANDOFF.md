# UI98 — Penerima Biaya satu kolom

Basis `c41239856600f22ad9ebe4acb6ec78c1f8dc3fd6`; satu irisan legacy UI compatibility. Tidak ada writer, migrasi, perubahan jurnal/pembayaran, komponen React bersama, shell, build frontend atau deploy pada kandidat ini.

## Perubahan

- Penerima per item Biaya normal, Ubah, Duplikat dan Biaya Berulang memakai port legacy SearchSelect yang sama. Nama native `item[n][penerima]` dan seluruh payload tetap; kontak boleh semua tipe seperti katalog Biaya sebelumnya.
- `GET /biaya/dokumen/pilihan-penerima`: scope perusahaan aktif, feature/readiness gate, pemeriksaan konteks sebelum respons, no-store, q/page/UUID guards.20 hasil utama per halaman, urutan `lower(nama),id`, satu baris lookahead dan selected_extra terpisah sehingga pilihan lama tidak memakan slot20. Kontak nonaktif tidak disarankan sebagai pilihan baru; selected historis tetap dapat diberi label.
- Fallback native/Cari tetap tersedia tanpa JavaScript, saat bundle gagal, atau hanya sebagian pemilih berhasil mount. Details disembunyikan sesudah semua port editable saat ini mempunyai combobox aktual.
- Port dibentuk di initializer yang dipanggil lagi setelah read-only Tambah/Salin/Hapus/Periksa mengganti region, sehingga nilai, request_key, revisi dan penanda salinan tidak berubah.
- CSS containment hanya pada native fallback; popup React tidak dipotong. HTML menyiapkan `data-lajur-choice-hint="Ketik nama penerima untuk mencari."`. Forwarding hint oleh bridge adalah delta integrator terpisah; bundle lama dipakai untuk QA fungsional ini, jadi teks hint final belum diklaim lulus.

## Validasi

-7 tes unit baru PASS: batas20+retained terpisah, query bound, input tidak valid, route sebelum UUID, company mismatch/switch, feature/readiness, dan tepat satu native transport dengan marker/hint hanya penerima.
- PostgreSQL18.7/schema0074 resmi sintetis:20+20 unik, pilihan di luar80, semua tipe kontak, nonaktif hanya retained, dua tenant/RLS PASS. Seed Kontak melalui writer existing (buat aktif, lalu arsipkan); tidak memberi izin baru. Bukti exact query helper ini dipakai ulang setelah interupsi karena SQL/helper tidak berubah.
-32 catatan cek dalam receipt final,30 profil kasus berbeda (termasuk3 cek terdahulu yang dipakai ulang; dua catatan status/hasil berulang): normal/Berulang/Ubah/Duplikat desktop1366 dan HP390, native FormData hanya UUID penerima yang berubah, popup/fokus/overflow,20 per fetch+append, empty/Escape, gagal+Coba lagi, Tambah/Salin/Hapus region asli, Batal, error422 mempertahankan isian/key dan remount, tanpa JS, bundle gagal, mount sebagian, respons lama dan company409.
- Akses bisnis POST ditolak fixture; yang diizinkan hanya parser/action read-only `periksa`, `cari`, `tambah`, `salin:n`, `hapus:n`. Tidak ada Simpan/Hapus dokumen, worker, Beta atau transaksi nyata diuji.
- `git diff --check` PASS. Frontend/SearchSelect/bridge tidak berubah sehingga tidak dibuild/diulang oleh irisan ini.

## Bukti dan batas

Evidence cloud: `output/lajur-release98/qa-expense-choice/RECEIPT.json`, `MAIN-PASS.json`, `INTERRUPTED-RECEIPT.json`, `NATIVE-SMOKE.json`, screenshot `*-popup.png` dan script fixture. `RECOVERY-PREFLIGHT-FAILED.json` adalah kesalahan harness yang mencoba membaca registry migrasi dengan role tenant; PostgreSQL menolak sesuai hak. Tidak dilakukan GRANT atau pengulangan query yang ditolak. Fixture kemudian dibersihkan dan QA UI dilanjutkan dengan DTO read adapter yang eksplisit, tanpa seed ulang. Native proof exact yang sudah lulus dipakai ulang, bukan diklaim berasal dari adapter.

Pengujian UI tidak membuktikan seluruh otorisasi/session/RLS aplikasi, posting, saldo/jurnal, worker atau SLA. Native RLS hanya dibuktikan untuk helper query yang disebutkan. Parent integrator tetap memegang required checks dan keputusan rilis #98. Visible hint final pada bundle baru memerlukan satu delta integrator; tidak perlu mengulang32 cek.

Seluruh native cluster/browser/server/profil milik tugas telah dihentikan/dihapus; pengecekan akhir fixture tidak ada dan profil0. Source fixture repository serta bukti tetap dipertahankan. Tidak ada perubahan main/dist, GitHub atau Railway.

## Integrasi dan rollback

Cherry-pick commit kandidat ke basis #98, tidak mengganti main dengan branch ini. Enam file kandidat dimiliki irisan Biaya. Shared bridge hint milik root tidak disentuh. Rollback adalah revert commit kode ini; native payload dan skema/writer tidak berubah, sehingga tidak memerlukan rollback database.
