# Checkpoint DP Pembelian86 — 9 Desember 2026

BELUM RILIS. Beta tetap85 `7d11883`/0069. Tidak ada push/deploy/full CI
atau mutasi keuangan Beta pada fase86.

## Kandidat dan pemilik

Root satu pemilik. Worktree `lajur-dp-pembelian-des9`,
cabang `fitur/dp-pembelian-des9`, baseline catatan85 `f1abc46`.
Kontrak pada `DP-PEMBELIAN86-KONTRAK.md`. Akuntansi independen
`accounting_purchase85_order` review baca-saja selesai dua putaran.

Source70 calon: `c0b25005133930de1ae06b1f728a295f2ad3e04b25feb74c8bcb4b543faba991`.
Nomor0070 belum dipromosikan; periksa antrean registry sebelum rilis.
Ada enam fragmen di backend/migrations dan pureassembler
`rebuild/tools/purchasing70_source.py`. Shared financial writer65 hanya
bertambah scope barang dan lock akun7146099; jurnal/pembalik/DP/payment27
kanonis tetap dipakai. Metadata70 adalah nomor, versi dan lineage, bukan saldo.

## Bukti baru

- DDL/adaptor dan rollback awal PASS; source awal tersimpan per hash.
- 22 kelompok DDL/parser/batas/privasi/rollback PASS pada source e35bf963.
- Native PG18.7 ARM, genuine SCRAM principals a/b, TLS verify-full;
  container existing `bcdc46355ddf8e00217f743693921426985c7c358b04f174887efdb72be5d42b`.
- Klon milik fase `lajur_dp70_577685e` dari base69. Bukan database Beta.
  Source lama dan seluruh database/bukti85 tetap utuh.
- DP20 juta lewat RPC resmi berhasil, nomor UMP otomatis, detail/action terbaca.
- Enam penyimpanan berikut berhasil: terima60, invoice60, alokasi10,
  terima40, invoice40, alokasi10 (Rp juta), tanpa mengulang DP/master/PO.
- Pembayaran30 berhasil setelah alias sumber diperbaiki. Oracle:
  persediaan100, GRNI0, DP0, AP50; I1 sisa20/I2 sisa30. Semua jurnal seimbang;
  public saldo65 legacy untuk goods sama dengan helper70.
- Dua regresi alias benar-benar ditemukan melalui RPC dan diperbaiki:
  output parameter id vs sumber tagihan; record r vs alias penerimaan reader.
  Receipt kegagalan tetap disimpan; hanya langkah belum commit yang dilanjutkan.
- Dua P2 review ditutup: pembaca saldo legacy goods didispatch canonical;
  akun DP historis tidak dapat dijadikan kontrol persediaan, lock sama7146099.

Receipt aman di docs/qa/dp-pembelian86. Receipt transaksi lengkap ada dalam
container `/tmp/lajur-native68/dp86/{smoke,settlement}.json`; baca sebelum
melanjutkan. `settlement.alias-failure.json` menyimpan kegagalan asal.
Jangan jalankan ulang runner awal atau seed. ID intent ada di receipt repo.

Klon pernah dikalibrasi inkremental: source awal5e2732f → perbaikan alias
3bd42bb → c0b2500. Pemasangan source final segar/backup/restore belum lulus;
jangan menganggap patch fixture sebagai bukti operator rilis.

## Tersisa dalam fase yang sama

1. Koreksi/Hapus alokasi setelah lunas, rollback pengganti berlebih/fault,
   retry/payload reuse, cutoff, periode, race dan dua tenant serta regresi aset.
2. Frontend React form/riwayat/detail dan API OpenAPI/Rust tiga lapis belum
   tersambung; jangan klaim tombol DP barang tersedia pada Beta.
3. Pratinjau harus memperlihatkan dampak saldo dan satu Simpan; UI HP/desktop,
   Batal/tanpa mutasi, gagal/input tetap, ACK tak pasti/recovery diperlukan.
4. Metadata readiness70, source/target restore, rollback reader, operator,
   CI terarah exact dan gerbang resmi sebelum satu push/deploy Beta.
5. Verifikasi exact Railway/HTTPS dan dampak Website ID/EN. Hosted setelah login
   dan Safari belum diuji pada fase ini; tidak ada klaim lulus.

Tidak ada uji berat/benchmark, penulis kedua, integrasi, perubahan RBAC atau
kredensial global. Container original1280MiB/1CPU, tmpfs2GB, kapasitas preflight
cukup. OOM counter1 adalah histori lama85, bukan kejadian baru86.
