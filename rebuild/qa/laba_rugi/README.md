# Oracle Laba Rugi — offline saja

Satu dataset oracle.json, bukan aplikasi/SQL/fixture PostgreSQL. Baca ../../LABA-RUGI-RANCANGAN.md.

validate_oracle.py memeriksa angka pembanding, keseimbangan jurnal dan hubungan mutasi NS. Tidak mengimpor aplikasi atau membuka DB/network. Alias perusahaan/akun bukan UUID aplikasi. Subkategori dan penanda closing bukan field sumber yang diasumsikan tersedia.

Hasil angka tidak membuktikan UI/RLS/otorisasi runtime atau memilih kebijakan closing. Validator hanya dipakai untuk perubahan oracle yang relevan, bukan mengulang QA NS.

Tambahan closing_contract_oracle.json menguji hanya 3 kelompok/9 snapshot baru sesuai kontrak pada outline. Ia tidak digabung ke oracle 13 lama atau dianggap model sumber. Penanda proposed_reporting_role hanya anotasi future-contract; tidak ada reader/writer closing yang dibuat. Angka dan review tambahan berada dalam closing_contract_evidence.json. Validator 13 lama tidak dijalankan ulang untuk tambahan ini.
