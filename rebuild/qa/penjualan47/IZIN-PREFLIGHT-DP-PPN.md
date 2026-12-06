> SUPERSEDED: permintaan GRANT sebelumnya tidak diteruskan. Arahan terbaru: fungsi tetap privat, tanpa perubahan hak. Tidak ada pertanyaan izin aktif. Lihat QA-JALUR-RESMI-TANPA-GRANT.md untuk bukti dan syarat rilis.

# Izin yang diperlukan untuk preflight DP dan PPN

Status: **BELUM DIIZINKAN; BELUM DIJALANKAN**. Review persetujuan otomatis menolak perintah sebelum proses dibuat karena fungsi baru harus tetap privat sampai gerbang akhir. Tidak ada perubahan izin yang diterapkan oleh perintah tersebut.

## Lingkup permintaan

Satu PostgreSQL 18.7 sementara, dibuat khusus pengujian dengan Docker `--network none`, tanpa port dan tanpa data nyata. Sumber memakai salinan lokal beku `lajur-penjualan-utuh-runtime/probe13-source` (manifest `PROBE13-SOURCE-MANIFEST.json`). Akun A dan B adalah prinsipal sintetis yang dibuat dalam fixture ini.

Izin sementara yang diperlukan adalah EXECUTE untuk **lima fungsi** berikut kepada `lajur_pilot_a` dan `lajur_pilot_b` **di fixture tersebut saja**:

- `lajur.pratinjau_dp_penjualan47(uuid,integer,uuid,integer,text,jsonb)`
- `lajur.simpan_dp_penjualan47(uuid,integer,uuid,integer,uuid,text,jsonb,text)`
- `lajur.pratinjau_tagihan47(uuid,integer,jsonb)`
- `lajur.simpan_tagihan47(uuid,integer,uuid,jsonb,text)`
- `lajur.posisi_tagihan47(uuid,integer,date)`

Fungsi Pengiriman existing sudah memiliki hak fixture dari baseline46. Pembaca/penulis menggunakan prinsipal A/B dan RLS perusahaan yang sesungguhnya; tes tidak mengganti pemeriksaan hak dengan mode owner atau memalsukan konteks perusahaan. Fixture dan seluruh hak sementaranya dihapus setelah tes, termasuk ketika tes gagal.

Permintaan ini **tidak mengubah ACL source migrasi kandidat maupun Beta**, tidak mengaktifkan writer Beta, tidak mengakses database yang sudah ada, dan tidak menjalankan CI penuh. Pemberian izin permanen untuk rilis tetap menunggu gerbang rilis tersendiri.

## Hasil yang harus dibuktikan

1. FIFO dan rata-rata: pesanan5kg netoRp100.000, DP brutoRp33.300, Pengiriman brutoRp111.000, Tagihan dengan alokasi DP satu Simpan → piutangRp77.700; PPNRp11.000 sekali; uang muka nol; HPPRp55.000 FIFO/Rp65.000 rata-rata.
2. Carry sen: DP Rp0,06 (neto5sen/PPN1sen); dua penyerahan neto3sen dan2sen menghasilkan bruto4sen dan2sen, tanpa tambahan PPN negatif atau ganda.
3. Tagihan dari Pengiriman tidak menambah gerakan stok/HPP lagi. Pengiriman ulang permintaan mengembalikan hasil yang sama.
4. Versi historis Tagihan memuat anak alokasi DP yang dibuat atomik dalam Simpan yang sama.
5. Seluruh jurnal seimbang, saldo per perusahaan tepat, dan fixture terhapus pada akhir operasi.

Hasil sebelumnya tetap terpisah: native core/probe11, refund ber-PPN/probe12 dan refund DP/successor13 sudah mempunyai receipt masing-masing. Preflight di atas belum dianggap lulus.
