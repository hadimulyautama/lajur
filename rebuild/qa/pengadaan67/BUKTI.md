# Bukti kandidat Penawaran dan Pemesanan Pembelian barang

Kode aplikasi diuji pada `4cb3d3b91bdfc76adb45d038c71ffad2299876c6`, manifest275berkas `fafe1042e9a146b62dc2f30d60bfc2f77697c746baa47c766e6425b472d9b21e`. Catatan ini tidak menyatakan rilis aktif. Baseline Beta78/schema0066; target0067. Satu pemilik implementasi/rilis=root, reviewer UI, QA native, dan SRE terpisah.

| Cakupan | Hasil dan batas |
|---|---|
| Unit terarah | Selektor716tes/60berkas:58berkas lulus, dua fixture successor diperbaiki; delta41tes lulus. Enam modul67 mandiri tanpa PYTHONPATH:113tes lulus. Run bertumpang tindih tidak dijumlahkan sebagai fullsuite. |
| PostgreSQL18.7/TLS/role asli |20kelompok inti dan15sisa lulus; snapshot satuan/harga/pajak sumber tetap, jurnal/stok/utang/aset tidak berubah. |
| QA tambahan independen | Empat fase guards/legacy/source/races lulus. Enam penolakan punya event/nonce eksplisit; lifecycle, replay, sumber usang, identitas aktor, EXEC42501 serviceidentity dan tiga overlap lock diperiksa.21keluarga finansial/AP/buku A/B identik, unknown0, koneksi/transaksi tertinggal0. Serviceidentity bukan bukti humanviewer. |
| Desktop1366 | Enam POST bisnis303 dengan receipt1: Penawaran, Setujui, konversi penuh, Ubah harga, Pesanan mandiri dan Hapus; Duplikat/Batal tidak menyimpan. Input salah tetap terlihat dengan label manusia. |
| HP390 | Kartu, filter nomor, detail/sumber, keyboard, label, nooverflow, Duplikat/Batal lulus;13/13respons cocok. Append halaman kedua dicatat terpisah bila tersedia, belum diklaim di bukti ini. |
| Tanpa JavaScript | Jalur kecil login/perusahaan, pilihan barang server, tambah baris dan satu Simpan303 lulus;14/14respons cocok. Bukan seluruh navigasi tanpaJS. |
| Sistem dan kompatibilitas | Reader67 pada66/flags0 health200 lulus aktual. Worker Sistem aktual dua perusahaan antrean kosong/health2 lulus,0posting finansial dan semua koneksi tutup; bukan dispatch rencana jatuh tempo baru. |
| Migrasi/pemulihan | Operator `ffd9b53fd5d8483bb58691adc3f28e5d` PASS/COMPLETED/UNFROZEN. Cadangan sumber0066 dan target0067 masing-masing direstore186tabel/4sequence, hash dump diverifikasi. Fakta lama, Systembindings dan sequence identik.60/61checks dan delta metadata exact lulus. |

Batas transport desktop: laporan strictFAIL asli dipertahankan.43respons browser cocok,4preview dibatalkan browser dan satu preview readonly origin200/deliveredfalse tanpa callback browser. Root menerima bukti fungsional secara spesifik karena enam posting diketahui dan preview tersebut receipt0/dokumen tidak ada; ini bukan48respons teramati atau fulltransportPASS. HP dan NoJS memiliki0unmatched/0mismatch. Tidak mengubah pengaman atau assertion untuk menghapus kegagalan lama.

Belum diuji: Safari/WebKit/HP fisik, seluruh peran, hosted transaksi setelah login, skala representatif, append halaman kedua pada bukti awal ini, dan collision runtime invoice stok aktif. Cabang dispatcher stok identik0066 dan teruji unit; fixture hanya memiliki invoice terbalik, sehingga tidak membuat transaksi finansial baru untuk menambah klaim. Catatan kompatibilitas0062–0064 tetap terbuka di KOMPATIBILITAS.md, bukan insiden Beta0066.

Bukti lokal privat berada di runtime `lajur-kas-bank61-runtime/pengadaan67`: `ui/FINAL-QA67.json`, `qa-extra67-{guards,legacy,source,races}.json` (di namespace extra fixture serta salinan QA), `worker67-final.stdout`, `reader67-on66-final.stdout`, dan `operator67-ffd9b53fd5d8483bb58691adc3f28e5d/readback.json`. Dump tetap di kontainer privat, tidak dipublikasikan. Receipt/hashes root mengikat sumber dan hasil aktual.

Gerbang promosi: exact targeted GitHub untuk aplikasi/reader; reader flags0/drain dan scope Beta; cadangan, migrasi dan pemulihan Beta baru; pemeriksaan antrean sebelum aktivasi; exact SHA/HTTPS/health/14flags/empat heartbeat×dua perusahaan. Sesudah0067 rollback kode minimumreader67/flags0, janganreader66 atau menimpa data aktif dari dump. Tidak ada fullCI, transaksi Beta/Kledo/Flow, atau perubahan infrastruktur.
