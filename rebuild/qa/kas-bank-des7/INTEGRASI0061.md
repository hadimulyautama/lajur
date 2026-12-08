# Integrasi Kas & Bank sesudah paket71

Status: **HOLD untuk push/deploy**, bukan kelulusan fitur baru. Pemilik integrasi dan rilis root; Tim Kas & Bank tetap pemilik implementasi fitur. Aset Tetap terpisah. Tidak ada fullCI, benchmark berat, perubahan hak atau data Beta.

## Baseline dan reservasi

Beta terverifikasi `eeb26afecb29498e1ed0118948e0d288a8a1d7ec`, schema0060, web6d2cf847 SUCCESS; staging kosong. Dokumen pascarilis32e66dc identik runtime. Empat commit existing Tim Kas & Bank hingga `96734ee79a561264e3d3925e668c6d0065540686` di-cherry-pick tanpa konflik ke worktree root `integrasi/kas-bank61-des7`; head hasil `46efdc9e255d0294159af82335d3411f9ac0fe2f`.

**0061 dicadangkan internal untuk Kas & Bank oleh koordinasi Jimmy.** Pemeriksaan lokal seluruh ref tidak menemukan history `rebuild/migrations/0061*`; tree berakhir0060. Registry Beta dibaca saja:57marker, terakhir0060_ppn_pembelian,0061 belum dipakai dan tidak ada freeze/patch. Tidak meminta pengguna memutuskan penomoran teknis. Periksa ulang registry/antrean/cabang sebelum formal push; belum ada file migrasi bernomor yang dibuat dan belum ada DDL.

Enam berkas aplikasi/SQL draft kandidat identik byte dengan Tim Kas & Bank. Main, web bersama, gate/startup0060 dan SQL0060 tetap byte-identik dengan Beta. [Bukti sumber](integration60-source-bridge.json). Tiga modul unit terkait menghasilkan35PASS pada hasil integrasi, tanpaDB/browser/fullCI: [receipt](integration60-units.json). Bukti native/browser/restore kandidat0059 tetap valid sebatas sumber dan skenario lamanya; **bukan kelulusan skema0060→0061**.

## Hasil independen sebelum keputusan pemilik

Review PostgreSQL `postgres_ppn_pembelian` dan akuntansi `akuntansi_ppn_pembelian` masing-masing selesai baca-saja dan menyatakan HOLD promosi. Mereka tidak mengubah kode atau mengulang transaksi.

### Tiga kontrol P1 yang belum tersedia

1. **Ubah/Hapus bukti bank manual.** TigaRPC hanya manual/cocok/batal. Batal menambah event pembatalan kelompok pencocokan; baris rekeningkoran sendiri immutable dan tetap masuk proyeksi aktif. Salah tanggal/nominal/duplikasi input belum dapat dikoreksi atau dikeluarkan dari daftar aktif. Implementasi perlu pengganti/pembatalan berjejak, bukan DELETE fisik atau pembalik GL. Alokasi aktif tidak boleh dipindah diam-diam; awal yang aman menahan aksi dengan alasan dan jalur pembatalan pencocokan eksplisit sampai kontrak komposit yang sah tersedia.
2. **Sumber matched dikoreksi/dihapus.** `JOURNAL_SQL/STATE_SQL` hanya amount+activeallocation. Line sumber tetap bertanda Sudah cocok setelah sumber dibalik/diganti, tanpa warning/tautan peninjauan. Pasangan lama harus tetap historis, sumber pembalik/pengganti ditampilkan dan diberi kebutuhan tinjau; tidak otomatis memindah pasangan/unmatch atau membuat penyesuaian jurnal.
3. **Nomor bukti otomatis.** UUID/requestkey/groupID dan referensi bank yang diisi pengguna belum memenuhi aturan nomor otomatis entry. Nomor bukti per perusahaan harus terpisah dari referensi eksternal. Format teknis mengikuti generator/pola aplikasi yang disepakati pemilik implementasi; tidak diminta ke pengguna.

Konfirmasi pasangan juga perlu tanggal, arah dan sisa sebelum/sesudah kedua sisi terlihat jelas. Ini pelengkap kontrol, bukan perubahan perhitungan atau kebijakan toleransi.

### Integrasi produksi yang masih diperlukan

- Successor di atas `pembelian_ppn60_startup`, delegasi `ready/async_ready` dari gate0060. Pin lama dipertahankan; tidak memakai golden0059 sebagai golden0060.
- `verify_pilot` memilih System contract baru dahulu. `role_login_gate` memiliki pemeriksaan frozen0041 langsung pada fallback humanNOLOGIN, perlu adapter terikat atau bukti kompatibilitas. Jurnal Umum/Buku Besar berantai melalui gate publik.
- Router formal dan flag tulis tersendiri; QA factory/proxy/environment injection tidak masuk produksi. Modebaca/histori tidak tergantung masterPOSTING. Flag0 setelah migrasi tetap harus memverifikasi successor dan menutup mutationhandler, bukan fallback ke reader0060.
- Footprint menangkap partialinstall independen flag, termasuk trigger/marker tanpa tabel lengkap. Readiness tidak boleh menyalin predicate QA identity-only ke seluruh human/System: semua konteks peran yang memakai chain perlu diuji dengan hak masing-masing. Helper bisnis tetap privat; registry readonly menggunakan pola resmi existing.
- Draft sekarang6tabel7fungsi14FK;11FK menambah22RItrigger pada parent lama dan1guardrekening eksplisit. Core dan System fingerprint berubah meski body lama sama. Lifecycle/nomor tambahan dapat mengubah jumlah final; bekukan source baru dahulu, lalu kalibrasi satu delta exact.
- Guardrekening menahan reparent/kategori/normal subtree berjurnal/bukti; regresi master akun wajib. Jangan mengubah writer jurnal/costing untuk menyesuaikan checker.
- Minimum rollback setelah schema baru ialah successor reader dengan tulis mati; jangan menghapus evidence/FK/trigger atau menurunkan reader0060. Cadangan baru dan restore dengan principalOID sah wajib. Physicalrestore lama usable; logicalrestore lintasklaster yang OIDmismatch bukan bukti pemulihan usable.

## Kasus tambahan sebelum promosi

- Bukti manual salah nominal/tanggal/reference: nomor otomatis, koreksi/Hapus berjejak; activeallocation ditolak aman atau ditangani atomik sesuai kontrak. Retry/Batal tidak menambah bukti atau jurnal. Histori lama tetap bisa dibaca dan tidak counteddua kali.
- Statement−100.000 dipasangkan ke jurnal sumber−100.000. Koreksi sumber menjadi−90.000 lewat mesin sumber resmi: pasangan lama tetap tertaut; pembalik/pengganti terlihat, status perlu tinjau, tidak ada relokasi alokasi atau penyesuaian bank otomatis. Angka GL berubah hanya karena sumber resmi; operasi evidence sendiri tidak posting.
- Transfer dua rekening200.000: cocok satu kaki belum menyelesaikan yang lain; membatalkan satu sisi tidak mengubah sisi lain atau GL.
- Sisa parsial/fee, periode, replay, concurrentoverallocate, lintastenant/viewer, pencabutan akun dan fallbackNOLOGIN; sumber PPN0060 memakai entrypoint resmi. Tidak ada transaksi Beta nyata.
- Freshnative0060→0061, seluruh fakta lama/4sequence/OID/ACL/functions/trigger exact, partialinstall, flag0, rollbackreader, startup/health/3worker dan halaman lama. BrowserHP/desktop actualapplication setelah wiringfinal; tidak mengklaim fixtureHTML atau constructorQA sama dengan aplikasi produksi.

## Titik lanjut dan batas kerja

Tim Kas & Bank perlu menutup tiga P1 pada kandidat existing serta menyerahkan sourcefinal/kontrak delta; root menyiapkan integrasi/readiness/operator bersama tanpa menduplikasi writer mereka. Belum ada push/deploy karena gerbang belum lulus. Slot61 tetap untuk Kas & Bank. FullCI hanya atas perintah eksplisit per-run. Baseline Beta71 dan cabang fitur asal tetap utuh.
