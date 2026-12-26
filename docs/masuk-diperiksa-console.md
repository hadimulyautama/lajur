# Masuk ke Lajur diperiksa Console

Orang masuk di halaman Lajur seperti biasa, dengan email dan kata sandi. Server
Lajur bertanya ke Console: kata sandinya benar? orang ini masih boleh masuk ke
Lajur? Perusahaan, peran, dan transaksi tetap milik Lajur. Akun dihubungkan
pemilik di Console → Akun aplikasi → Lajur.

| Keadaan | Yang berlaku |
| --- | --- |
| Sandinya sudah di Console | Console |
| Console belum punya sandinya | Sandi Lajur; kalau benar, langsung didaftarkan |
| Aksesnya dicabut atau dilepas | Ditolak; sesi berjalan berhenti paling lama 5 menit |
| Sandinya diganti di PadiFlow atau TeraFlow | Sandi baru; sesi lama berhenti paling lama 5 menit |
| Belum pernah dihubungkan | Sandi Lajur seperti dulu |
| Console tidak terjangkau | Login baru ditunda; sesi berjalan diteruskan |

Berbeda dari PadiFlow dan TeraFlow, login tidak jatuh ke sandi lama saat Console
mati. Lajur tidak punya catatan sandi mana yang terbaru, jadi sandi yang sudah
diganti atau akses yang sudah dicabut bisa hidup kembali.

Tidak ada perubahan database. Akses Console ikut di dalam token sesi
(`…-c<pengguna>v<versi>`); yang disimpan tetap sidik seluruh token.

## Memasang

`LAJUR_CONSOLE_URL` dan `LAJUR_CONSOLE_SECRET` (minimal 32 karakter) di Lajur;
`CONSOLE_LAJUR_ORIGIN` dan `CONSOLE_LAJUR_CLIENT_SECRET` dengan kunci yang sama
di Console. Bila Lajur punya lebih dari satu perusahaan berpengguna,
`LAJUR_CONSOLE_COMPANY` memilih UUID yang dihubungkan.

Mengosongkan `LAJUR_CONSOLE_SECRET` mengembalikan pemeriksaan lama. Sebelum itu,
nonaktifkan di Lajur akun yang aksesnya sudah dicabut di Console.
