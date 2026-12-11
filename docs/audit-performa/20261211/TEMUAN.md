# Temuan audit Lajur 11 Desember2026

## LAJ-P1-001 — validasi katalog identik dijalankan dua kali

Status: IMPLEMENTED dan VERIFIED pada fixture kecil; belum RELEASED.
Modul: pemeriksaan kesiapan bersama pada Pembelian/Aset Tetap dan konsumen terkait.
File/fungsi: rebuild/app/aset_gate62.py — ready, automatic_ready, worker_ready, health_readiness, system_catalogue.
Akar masalah: contract(c) memilih financial_startup74 melalui installed(c), yang sudah memeriksa seluruh69predicate. Konsumen lalu memanggil ready(c) sekali lagi pada koneksi yang sama.
Solusi: reuse hasil validasi yang baru selesai dalam satu pemanggilan; kontrak lama yang hanya memeriksa presence tetap divalidasi seperti sebelumnya. Tidak ada cache global, TTL, perubahan SQL, hak, transaksi atau writer.

Baseline exact3a80a5c:143query, p50komponen3401,53ms/p953534,08ms/p993594,77ms. Kandidat:72query, p501778,22ms/p951874,86ms/p991973,08ms. p95turun46,95%; queryturun49,65%. Ini40sampel keseluruhan,20pervarian pada ABBA nativePG18.7,0,5CPU/500MB, dua role asli danTLS; bukan HTTP/Railway atau bukti skala100ribu+. CPU/RAM/I/O before-after belum diukur, sehingga penghematanresource belum diklaim.

Integritas: semua69query manifest tetap dijalankan sekali; perubahan tiappredicate ditolak; tidak ada state dibagi antarrequest/koneksi; genuineA/B memiliki perusahaan berbeda; transaksi profiling READONLY.5tes baru dan82regresi terarah lulus. Writers, source/journal/stock/tax/DP/asset SQL identik dengan93; reuse bukti93 sesuaicakupan.
Risiko/sisa: p95navigasi500ms/API200ms belum tercapai. Hashing69katalog tetap mahal, asyncworker tidak berubah. EXPLAIN/BUFFERS tigaquery disimpan; JIT_details null sehingga JIT tidak dijadikan akarpenyebab atau dimatikan.ColdOS cache, HTTP/UIakhir dan skala besar belum diuji.
Rollback: kembali ke exact3a80a5c pada web saja; schema74, DB reader40907c8, jurnal danflags tetap. Tidak ada migrasi atau rollbackdata. PR/CI/deployment/runtime dicatat setelah gerbang dan rollout.

## LAJ-P1-002 — histori validasi katalog bertumpuk
Status: VERIFIED sumber dan profil; perbaikan lanjutan NOT STARTED. Tigaquery termahal memindai katalog fungsi/tabel kumulatif. EXPLAIN menunjukkan biaya nyata bahkan pada fixture kecil. Belum ada bukti untuk indeks finansial atau JIT; jangan mengubahkeduanya berdasarkan hipotesis.

## LAJ-P0-001 — lineage rilis berbeda dari main
Status: VERIFIED observasi, bukan insiden kehilangan data. PR88/90/91/92/93, main, requiredchecks dan runtime dicatat terpisah diRELEASE-LINEAGE.json. Jangan merge/rebase main secara otomatis atau mengklaimPRmerged karenaRuntimeSUCCESS.

Cakupan keseluruhan tetap OPEN diINSTRUKSI-DAN-CAKUPAN.md; irisan ini tidak menutup audit seluruhmodul.
