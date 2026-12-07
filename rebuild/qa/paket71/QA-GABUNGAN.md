# Paket Neraca Saldo, Cetak Biaya dan PPN Pembelian

Catatan QA sebelum promosi. Paket kini aktif; lihat [rilis71](../../PAKET71-RILIS.md) untuk exact deployment dan hasil hosted. Tim Transaksi/root satu pemilik integrasi dan deployment. Runtime aplikasi dibekukan pada703de89, tiga berkas operator ditambahkan pada5127ab3 tanpa mengubah runtime. Reader DBd24c861 hanya memilih konfigurasi PostgreSQL yang byte-identik dengan reader sebelumnya. Tidak ada integrasi, transaksi nyata, atau CI penuh.

| Cakupan | Bukti teruji |
|---|---|
| Neraca Saldo | 113unit/17kelompok handoff; pada schema0060, dua snapshot RRRO A/B membuktikan semua baris dan enam total cocok agregasi jurnal independen. HTTP A1366/A390gelap/B1366: filter, paging10/20, CSV penuh, total, tanggal dan perusahaan salah422; signedout401. |
| Cetak Biaya | 18unit khusus + regresi relevan; lima dokumen actualapp,15pembayaran+1pembalik, UbahV2, Hapus dengan pembayaran, Draf dan40item. Lima konteks360/390/1366 terang/gelap, tombol Cetak native dan PDF aktual. GET tidak mengubah142tabel/4sequence. |
| PPN Tagihan Pembelian | 68unit, backend/Python/SQL genuineA/B, rounding/version/arsip, replay/race, periode, unit0,4sak×25, FIFO/rata-rata. UI390 Simpan372kstok+11kMasukan=383kutang; Ubah361k+22k=383k; Duplikat/Batal tanpa write; arsip pajak milik QA lalu Hapus membalik PPN positif dan stok/GL kembali baseline. |
| Guard konfigurasi | Reader0060 pada schema0059: VAT0 health200, VAT1 health503, kembali0 health200. Schema0060: VAT1 health200, pembelian dimatikan503, kembaliaktif200. Tiga worker hanya dimatikan di fixture untuk menghindari catch-up. |
| Unit gabungan |62file unit dipilih berdasarkan delta aplikasi pada703de89 lulus; termasuk12unit operator dengan sumber final. PostgreSQL/browser/restore dikerjakan terpisah, bukan fullCI. |
| Migrasi/pemulihan | Review PostgreSQL independen dan actual operator pada satu fixture owned network-none lulus COMPLETED/UNFROZEN.142tabel/4sequence, registry56→57; semua fakta lama, sequence dan binding Sistem identik. Backup4.716.635byte, restore terkarantina/5role takdapatCONNECT. |

Oracle UI adalah rupiah; data dan tarif semata-mata sintetis. Koreksi pembelian tetap menahan setiap histori pembayaran, termasuk pembayaran dibalik. PPN baru hanya untuk tanggal sebenarnya penerimaan=faktur; bila berbeda, input dipertahankan dan tidak ada posting. Ini batas kemampuan sementara, bukan ketentuan pajak atau persetujuan menggeser tanggal. Alur penerimaan dan penagihan terpisah masih gap.

Migrasi0060 SHA1420b1c54064729cd54fc8878f8e57020ecf833d87664816db60f84704a3e1fb; render resmi20398a20e987ad3bcf5d844f1ef5e25e1cf12d1d9728f0890c542c5faba9f07d; golden metadataa39d117132252a445da7f943298631169f1b7f464da7652bf0a82747ad1b3917. Operator memakai core/backup tersegel existing; tujuh fungsi diganti, enam baru, helper tetap privat.

Dua pengecualian instrumentasi ditutup dengan bukti additive, bukan menghapus STOP asli: satu auto-preview Duplikat diblokir guard lease fixture sebelum ASGI (bukan Simpan); seluruh mutasi303/readback terikat dan tidak diulang. Satu label viewport pada uji signedoutNS salah, sementara sebelas correlationID/URL/status cocok. Tidak mengklaim preview yang diblokir selesai atau label viewport lama benar.

Batas lain: browser Chromium sintetis dan PDFKit, bukan hostedafterlogin/SafariWebKit/printer fisik; buffering proxy tidak membuktikan latensi atau paint kerangka. Balapan saat mencetak, legacy snapshot yang takada di fixture dan pencabutan pengguna di tengah cetak tidak diuji ulang; auth/principal/stream guard existing dipakai. Rehearsal restore same-cluster, bukan PITR/lost-volume. Tidak mengklaim SLO Railway dari satu operasi lokal6,003detik.

Gerbang berikut: pemeriksaan GitHub terarah exact, reader0060/flag0, drain, backup baru/restore dan migrasi Beta, aktivasi serta SHA/HTTPS. Rollback sesudah0060 minimal reader0060 dengan VAT baru0; tidak downgrade0059 atau restore dump lama di atas transaksi baru. Paket belum disebut tayang sebelum verifikasi ketiga fitur.
