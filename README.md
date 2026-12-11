# Lajur — kandidat sumber internal

Kandidat lokal untuk review; belum disetujui untuk deployment atau data bisnis. Startup hosted sengaja menolak hingga pemeriksaan database, izin, HTTPS dan pemulihan selesai.

Dependensi Python tercantum dalam requirements.txt. Buat virtualenv terpisah dan pasang dependensi sebelum tes. Data dan akun contoh harus dibuat secara terisolasi.

## Standar perubahan

Seluruh modul mengikuti [standar kepemilikan perusahaan, otomasi dan audit](rebuild/STANDAR-OTOMASI-DAN-AUDIT.md), termasuk gerbang review di dalamnya. Transaksi dan jadwal milik perusahaan; identitas pembuat adalah fakta audit, bukan syarat kelanjutan proses otomatis. [Matriks audit penerapan](rebuild/AUDIT-KETERGANTUNGAN-PENGGUNA59.md) membedakan bukti source, runtime dan pekerjaan yang belum selesai.

Aturan fase data dummy dan rilis rutin mengikuti [keputusan pengembangan 11 Desember](rebuild/ATURAN-PENGEMBANGAN.md).
