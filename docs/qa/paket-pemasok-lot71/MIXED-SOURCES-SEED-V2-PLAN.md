# Seed mixed71 V2 — prepared, belum dieksekusi

V1 `seed_mixed71_sources.py` dan `MIXED-SOURCES-SEED.json` dipertahankan utuh. V1 berhenti sebelum satu write pun, pada pembacaan tabel periode; V2 wajib membuktikan `intents=[]`, tanpa IDs, lalu baseline99 dan digest jurnal/baris persis V1 sebelum langkah apa pun.

Perubahan V2 hanya preflight:

- Tidak membaca tabel periode atau kebijakan biaya, tidak menentukan metode biaya. Validasi periode/prasyarat tetap milik preview/writer resmi26/68/69.
- Pemasok dibaca melalui public71; gudang/GRNI melalui public68; AP melalui public69.
- Pembacaan produk/profil yang sudah dipakai aplikasi hanya dilakukan setelah `has_table_privilege` membuktikan SELECT existing untuk produk, profil dan rekening. Bila tidak sah, STOP dengan prasyarat pembaca publik yang diperlukan. Reader68/69 saat ini tidak mengembalikan revisi master produk beserta profil penuh, sehingga tidak ada fallback privat atau tebakan revisi.
- Target tetap functional541/database lama `lajur_supplier71_http_bcf0c53f266d`, e073/source2ff,99 jurnal; tidak mengikuti DB72 baru secara otomatis. Bila manifest bergeser, STOP agar root merekonsiliasi target.

Writer, jumlah dan invariants tetap rancanganV1: satu PO nonposting baru; satu direct_goods Rp10.000; satu receipt68 Rp10.000; satu invoice69 Rp10.000, tanpa PPN. Expected99→102 jurnal, +2 base unit/+Rp20.000 stok, tidak ada stok ganda pada invoice. ID/intent tersimpan sebelum call, readback resmi, tidak ada retry otomatis; source lama dan DP aset tetap.

Root harus mereview V2 dahulu. Setelah diberi giliran dan otorisasi terpisah, perintahnya `PYTHONPATH=tests/supplier_money71 <PY> tests/supplier_money71/seed_mixed71_sources_v2.py --execute-reviewed`. Belum dijalankan pada tahap persiapan ini. Receipt eksekusi baru adalah `MIXED-SOURCES-SEED-V2.json`; berkas itu sengaja belum dibuat agar tidak disalahartikan sebagai hasil run. `MIXED-SOURCES-SEED-V2-PREPARED.json` hanya bukti statis/hashes.
