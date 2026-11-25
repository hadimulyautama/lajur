# Pemulihan login/sesi dan navigasi

Pembanding rilis pertama: aa5811c7. Irisan ini tidak mengubah skema, role, otoritas perusahaan, writer jurnal, atau konfigurasi Railway.

- Browser yang secara eksplisit menerima text/html mendapat halaman pemulihan untuk 401/403/409/422. Status HTTP dan header exception dipertahankan. Accept kosong, wildcard, JSON yang lebih diutamakan, atau HTML q=0 tetap memakai JSON. Renderer pemulihan tidak membaca database atau menampilkan payload, password maupun rincian perusahaan lama.
- Login salah tetap berada di formulir yang sama, mempertahankan email ter-escape, mengosongkan password dan mengganti token/cookie CSRF bersama. Login yang sah tetap mengikuti pemilihan perusahaan dan sesi sebelumnya.
- Body login dibatasi dari seluruh chunk ke16.384 byte sebelum decoding/parser/hash. Hanya URL-encoded dengan tiga nama field unik setelah decoding yang diterima. Counter percobaan tetap commit saat ditolak. Percobaan lebih dari lima tidak memanggil PBKDF lagi; email tak dikenal tetap memakai dummy hash pada percobaan yang diizinkan. Lock global login dan timeout query merupakan batas reliabilitas yang belum diubah.
- Pemulihan transaksi tidak mengirim ulang POST atau menyimpan otomatis. Pengguna diarahkan memeriksa status dokumen sebelum mengirim ulang; aplikasi tidak menjanjikan pemulihan isian yang belum tersimpan.
- Penanda menu hanya memberi aria-current pada tautan yang sudah diotorisasi server; ia muncul sebelum query halaman. Tabel yang benar-benar meluap mendapat petunjuk gulir dan fokus keyboard, dihitung ulang saat resize atau detail dibuka.
- GET /keluar hanya konfirmasi dan tidak mengubah sesi/cookie/database. Batal menuju perusahaan aktif atau pemilih bila belum memilih perusahaan. POST /logout lama tetap memeriksa sesi, CSRF dan Origin, lalu menghapus sesi peminta saja.

Gerbang: uji pure parser chunk/batas/duplikat, negosiasi dan non-echo; PostgreSQL penghitung yang commit dan sesi tanpa perusahaan; browser390/1366 untuk login salah→benar, pemulihan, navigasi, Batal dan logout. QA independen memeriksa source frozen; QA sintetis harus lulus sebelum push; CI exact harus hijau sebelum deploy ke web Beta existing. Tanpa kredensial hosted yang sah, transaksi setelah login hosted tetap belum diuji.
