# QA independen delta tanggal WIB DP86

**PASS**, khusus perubahan tanggal bisnis pada `f50d49bb3517507ba9751f4deef17bc00afd637e`.

Review statis: dua guard pada adaptor/perintah 0070 kini membandingkan tanggal terhadap `(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date`, selaras dengan bootstrap bisnis WIB. Tanggal dokumen asli, penjagaan periode dan jurnal tidak diubah. Tidak ditemukan P1/P2 pada delta yang ditinjau.

Runtime START6, database sintetis `lajur_dp70_runtime_final`, registry `611eb2aec3fb8507c195f94301559b3dcd052b437e4bac1b755385105045872f`. Identitas binary/source lengkap dan hash receipt ada di `QA86-WIB-DELTA.json`. Enam kasus final sebelumnya tidak dijalankan ulang; helper dan laporannya tetap utuh.

| Pemeriksaan | HP 390 | Desktop 1366 |
|---|---|---|
| Login → perusahaan → pesanan yang sama, tanpa seed ulang | PASS | PASS |
| Default dan batas maksimum tanggal sesuai hari WIB aktual, 09-12-2026 | PASS | PASS |
| Isian lengkap → Batal, tanpa mutasi fakta/saldo | PASS | PASS |
| Tanggal 10-12-2026 ditolak preview dan native max; Simpan nonaktif, tanpa command finansial | PASS | PASS |
| Tanggal hari ini → DP baru Rp1.234,56, klik ganda hanya satu POST/jurnal | PASS | PASS |
| Replay exact request melalui endpoint publik resmi: ACK sama/replayed true, snapshot jurnal/saldo identik | PASS | PASS |
| Ubah Rp1.235,56 lalu Hapus, tanggal asal tetap WIB | PASS | PASS |
| Net saldo kembali baseline; semua jurnal seimbang; hash jurnal sebelum tes tetap utuh | PASS | PASS |
| Tidak ada overflow halaman, page error, trafik eksternal; semua resource QA ditutup | PASS | PASS |

Bukti: `wib-delta-390-1/receipt.json` dan `wib-delta-1366-1/receipt.json`, dengan screenshot penolakan besok, dampak hari ini, dan detail setelah dihapus. Masing-masing memakai dokumen/ID baru; tidak mengulang intent atau transaksi lama. Dua DP contoh baru dihapus melalui aplikasi dengan audit/jurnal asal dipertahankan. Total enam operasi finansial baru dan dua replay tanpa penambahan jurnal.

Replay memakai sesi dan CSRF normal yang diperoleh browser dari bootstrap, hanya dalam memori; nilai credential tidak dikembalikan ke runner atau disimpan pada bukti. Seluruh koneksi tetap pada transport fixture HTTPS tertutup → Docker loopback BFF → Rust → PostgreSQL TLS verify-full, bukan Beta.

Batas: hanya Chromium; Safari/WebKit dan hosted Beta belum diuji. Browser menguji hari bisnis aktual, bukan perjalanan waktu melewati tengah malam. Oracle fixed-clock dua belas kasus/tiga zona adalah bukti SQL terpisah milik pemilik implementasi. Format visual input tanggal native mengikuti formatter browser; tanggal ISO tersimpan dan detail DD-MM-YYYY sudah cocok. Tidak ada perubahan aplikasi/SQL, CI penuh, benchmark, push/deploy atau infrastruktur oleh QA ini.
