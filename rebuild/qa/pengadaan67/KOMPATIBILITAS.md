# Batas reader67

Sumber rilis ini adalah Beta78/schema0066, target schema0067. Pra-migrasi yang wajib dibuktikan ialah reader67 pada66 dengan flag pemeliharaan mati; rollback pascamigrasi minimumreader67/flag0. Bukan downgrade atau promosi dari0062–0064.

Review #78 discussion_r4840047422 tetap TERBUKA pada5750b3f dan kandidat ini: `aset_register._journal_matches` menyisipkan relasi `pengakuan_unit_pembelian65`/`peristiwa_pembelian_aset65` pada SQL validasi PPN meski skema0062–0064 belum memilikinya. CASE runtime tidak menghindari resolusi nama relasi oleh PostgreSQL. Beta0066 tidak mengalami kekurangan relasi ini; belum ada bukti insiden hosted.

Perbaikan kompatibilitas historis dipisahkan dari irisan Penawaran/Pemesanan barang. Jangan menyatakan GET Aset Tetap nonkosong pada0062–0064 didukung/teruji oleh kandidat67. Kasus regresi yang perlu ditutup pada patch terpisah: GET daftar dan detail nonkosong pada0062/0063/0064; di0066+ satu aset kena PPN dan satu aset legacy, rekonsiliasi nilai buku sama. Tidak perlu downgrade Beta atau menulis data usaha untuk membuktikannya.
