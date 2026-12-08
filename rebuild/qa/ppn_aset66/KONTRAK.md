# PPN per item Pembelian Aset66

Baseline aktif #77 b05b90a/skema0065; satu owner integrasi/schema/rilis. UI ditulis frontend pada file yang ditetapkan; root backend/SQL. Review pajak, akuntansi dan UX terpisah. Belum tayang.

Reuse kalkulator netral dari0060: katalog perusahaan/arahbeli, versi efektif tanggal faktur terbaru, metodeumum terutang/nol, pembulatan HALF_UP perbaris. Tidak hardcode tarif atau statusPKP; nilai_lain/fasilitas/khusus ditahan sebagaimana0060, tidak fallback. Kontrol/item snapshot dipakai pada pratinjau, Simpan dan detail; metode tidak menulis ulang harga satuan.

Parent invoice.jumlah=bruto. Unit mapping.basis dan child event.jumlah=biaya aset. Masukan:Drasetneto+DrPPN/Crutangbruto; kapitalisasi:Drasetbruto/Crutang. Parent tidak menambah jurnal. Jalur payment27 dan DP65 tetap memakai bruto; reader Utang Pemasok memakai GLkanonis. Tarif/akun/bukti tersimpan. Pembalik memakai jurnal asal; riwayat settlement/rencana tetap menahan koreksi pengakuan.

Privatecontext66 bergabung dengan context65 tenant/backend/xact/doc/perolehan/aksi dan dibersihkan sebelumcommit. Scopeclient ppn_aset66 tanpa context tidak membuka child. Writer dan snapshot existing diubah minimum, bukan disalin sebagai mesin kedua. Alokasi neto/VAT kumulatif proporsional kuantitas, sisa dituntaskan padaunitakhir; PPNunit0sah, costunit0ditolak.

Batas awal berpajak: tanggal faktur=pengakuan, penerimaan/penguasaan bolehlebihawal; tanggal asli tidak digeser. TanpaPPN dan dokumen lama mempertahankan kontrak/fingerprint65. Konfirmasi eksplisit PPN belum dibukukan termasukatasDP/termin; bukan penetapan kelayakan kredit atau dukungan FakturPajakDP. Biaya/bunga, penerimaansebagian, refund dan integrasi tidak masuk faseini.

QA: noVAT65 unchanged; incl/excl/masukan/cap/mixed/tarifnol;12%fixturecontoh bukan kebijakanHMU;100jtneto→112jtAP→DP20→92→bayar30→62→balik92.2unitcost50jtmasukan/56jtcap.4unitnet20sen,VAT2sen→VAT[1,0,1,0]. Snapshotkatalogberubah/arsip, unsupportedlatest, cutoff/lockedperiod, duatenant/roles, retry/concurrency, rollback atomik/restore, unitbook/depreciationbasis, actualUIHP/desktop. FullCI hanya perintah eksplisit.

Sumberreview: PMK131/2024 https://jdih.kemenkeu.go.id/dok/pmk-131-tahun-2024/summary ; IAS16 https://www.ifrs.org/issued-standards/list-of-standards/ias-16-property-plant-and-equipment/ ; DJP https://stats.pajak.go.id/index.php/id/artikel/cara-membuat-faktur-pajak-uang-muka-dan-pelunasan-di-coretax-djp . Tidak ada kebijakan tarif usaha yang ditetapkan oleh fixture.
