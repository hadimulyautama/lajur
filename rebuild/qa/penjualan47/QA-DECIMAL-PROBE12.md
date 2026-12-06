# QA independen — delta nominal uang probe12

Source immutable `probe12-source`, manifest `PROBE12-SOURCE-MANIFEST.json` SHA256 `4e449e211f53155ccfb2c2491ff7546fb1862730483482cc6efdc4bc49136874`. SQL47 `7d03dc005715b0ced60d312ae65c332262db173ff907d864667e85b5c25a0b64`, SQL49 `01143ed66a56e173804bb5eac11d07fa7a34910a9299fd8ea26cdef22322dbe5`, SQL55 `71dd82b70f8537f3abcf7811d00e5605f26ddbdd726a13e0b17aa957484fe8d6`.

Lingkungan dan pembatasan sama dengan QA probe11: native PG18.7 ARM64, container milik QA sendiri, network none, Unix socket, tanpa port, shared_buffers32MB/max_connections20. GRANT API terbatas hanya fixture, tidak ada perubahan ACL bisnis/CI penuh/Beta/transaksi nyata.

## Perbaikan P1 refund desimal: PASS delta

Receipt `lajur-penjualan-utuh-runtime/qa47/651a72f87bef`: `attempt.json`, `report.json`, `stdout.log`, `stderr.log`. Sembilan checkpoint PASS (termasuk kesiapan fixture). Hash runtime fungsi lengkap disimpan pada report.

- Faktur100 + pajak sintetis11 =111, penerimaan111, retur0,2 menghasilkan kredit22,20.
- Refund7 dan15,20 keduanya commit; kredit menjadi0; atribut typed700 dan1520sen, PPN refund0. Ini menutup bug22P02 pada probe11.
- Refund hanya memindahkan kas1131/kredit pelanggan2302. Saldo GL1300/5100/PPN2131 tetap; saldo PPN sumber net−880sen tidak dicatat dua kali.
- Hash seluruh `peristiwa_stok`, `dokumen_biaya_stok`, `sumber_biaya_stok`, `alokasi_biaya_stok`, `gerakan_penjualan47`, `sumber_penyerahan47`, `item_retur_penjualan47` identik sebelum/sesudah refund. Seluruh row jurnal awal beserta barisnya identik.
- Ubah rekening dan Hapus refund7 setelah refund15,20 tetap mempertahankan semua bukti asal; Hapus mengembalikan kredit700sen.
- Penerimaan100,01 tercatat10001sen. Refund0,01 tercatat1sen.
- Penerimaan/refund0,001 ditolak22023 tanpa perubahan row bisnis, tidak dibulatkan diam-diam.

## P1 baru pada refund DP: FAIL source

Receipt `lajur-penjualan-utuh-runtime/qa47/c3b704543be9`: empat checkpoint PASS sebelum gagal (fixture, pesanan tidak posting, pecahan sen ditolak, DP10,01 commit1001sen). Hash runtime fungsi lengkap tersimpan.

Reproduksi:
1. Buat pesanan mandiri satu barang senilai100,01, tanpa PPN. Tidak ada jurnal/perubahan stok akibat pesanan.
2. Catat DP10,01 dengan alokasi10,01 ke item pesanan. Header dan atribusi berhasil1001sen; stok/lapisan biaya tetap.
3. Pilih sumber dana dan versi DP tersebut, pratinjau refund0,01.
4. Gagal SQLSTATE42702: `column reference "a.perusahaan_id" is ambiguous`.

Lokasi `_dana_penjualan49`, line27 runtime, SQL49 sekitar377–384. Record PL/pgSQL `a lajur.atribusi_pajak_dp47%ROWTYPE` berbenturan alias SQL `a` pada agregasi `alokasi_dp_penjualan47`/`refund_penjualan47`. Kegagalan ada pada fungsi bisnis, bukan setup fixture; tidak perlu pengiriman untuk mereproduksi. Root dan backend telah menerima temuan; QA tidak mengubah SQL bisnis.

Belum terbukti: refundDP0,01 setelah perbaikan, replay refundDP, alokasi DP desimal, komposisi PPN/carry/inline, dependensi pengiriman/cutoff, browser, ACL/startup dan gerbang paket.

Kedua fixture dihapus dan ketidakhadirannya terverifikasi (`fixture_removed` dan `cleanup_verified_absent` true). Lima belas kasus hijau probe11 yang tak terdampak tidak diulang. Status ini bukan persetujuan rilis seluruh paket Penjualan.

## Successor13 — P1 benturan variabel ditutup pada jalur refund DP

Source `probe13-source` dengan manifest `PROBE13-SOURCE-MANIFEST.json` SHA256 `59e5c4e03babc8921fd3a83da1ed57db48d07afd032877adce474084d716d7f1`; hanya SQL49 berubah menjadi `c9dc7eca03a8b6fdb09ab58d75c2e6e260280647d68dcf42eda2b3f466f5754a`. Record PL/pgSQL di `_dana_penjualan49` bernama `dp_part`, bukan alias tabel `a`. Tidak memakai `variable_conflict`, tidak mengubah ACL bisnis.

Receipt `lajur-penjualan-utuh-runtime/qa47/1b3ceecbf52a`: empat checkpoint PASS (fixture + tiga delta). Setup perlu membuat pesanan dan DP baru; sembilan checkpoint VAT probe12 serta lima belas checkpoint probe11 tidak diulang.

- Pesanan100,01→DP10,01→refund0,01 berhasil: refund1sen.
- Replay memberi ID event sama dan tidak mengubah digest bisnis.
- Kas bersih1000sen dan kewajiban−1000sen; hash stok/lapisan biaya serta seluruh baris jurnal DP asal identik.
- Pratinjau refund10,00 menyatakan tersedia1000sen, tanpa menyimpan transaksi kedua.
- Refund10,01 ditolakP0003, tanpa perubahan row bisnis. Jadi dana terpakai1sen tidak dapat dipakai ulang.
- Container fixture dihapus dan ketidakhadirannya terverifikasi; hash runtime fungsi lengkap pada report.

Kegagalan42702 pada jalur ini sudah ditutup runtime. Alokasi DP melalui Pengiriman/Tagihan, komposisi PPN/inline/carry, cutoff/dependensi pengiriman serta browser tetap belum diputuskan dari laporan ini. Bukti gagal probe12 dipertahankan sebagai jejak sebelum perbaikan.
