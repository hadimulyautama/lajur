# Rilis #88 — refund pemasok, pembayaran gabungan dan lot konversi

Status: AKTIF dan diverifikasi,10 Desember 2026. Satu Beta existing accounting.
Aplikasi `865d386943936c1f9f9f509e7e0f8defe6579076`, Railway
`956da479-8d90-4c41-976f-cd317079f6f1` SUCCESS. Companion database
`be93619a4145be134b2fcfbc198eeed66b53771f`, deployment
`53945eea-71a9-4abb-bbc9-9948f89e5baf` SUCCESS. Skema 0072 / 69 marker / 212 tabel;
source72 `12cb15cffbc9618109742d7a35491b84011f7e48bbb08a735bb84839a73aa0fc`.
Tidak merilis source7c atau menjalankan operator7c; namespace superseded
terbukti runs0 dan diarsipkan utuh sebelum operasi final.

## Yang dapat digunakan

- Pembelian → Pembayaran & DP: Terima sisa DP barang/aset yang benar-benar
  dikembalikan pemasok; refund mengurangi sisa DP, bukan menghapus histori.
- Pada halaman yang sama: Bayar beberapa tagihan satu pemasok dengan satu
  rekening. Pratinjau, Ubah/Hapus berjejak, replay dan pemulihan hasil tersedia.
- Manufaktur → Konversi Produk: pilih lot A/B/campuran untuk bahan aktual.
  Biaya operasional lot dibedakan dari nilai buku FIFO/rata-rata perusahaan.
  Harga historis tidak diketahui tetapNULL; nol eksplisit tidak dianggap kosong.
  Hasil samping nol tidak membuat lot kosong. Jalur satu hasil legacy tetap berjalan.

URL: `/pembelian/penyelesaian/uangsupplier`, `/manufaktur/konversi` pada
https://lajur-beta-lajur-pg187-build-qa.up.railway.app setelah login.

## Bukti dan batas

887 unit terarah lokal final;98 tes frontend pada 9 file;buildReact/TypeScript dan
LinuxRust lulus. PR88 checks exact48471050036 dan PR89 48471089793SUCCESS.
CI penuh NOT RUN, tetap membutuhkan perintah eksplisit pengguna.

QA PostgreSQL sintetis mencakup refund barang/aset, pembayaran campuran tiga
sumber, peritem/tenant/cutoff/retry/konkurensi, koreksi/pembalik dan saldo.
Browser Chromium 390/1366 melalui UI normal telah menguji lifecycle paket;
batas read-tail desktop dan peringatan sertifikat fixture tetap tercatat pada
PAKET-PEMASOK-LOT71-QA-FINAL.md. Delta revisi formulir juga diuji submit sebelum
refetch: tidak mengirim command usang atau mengadopsi revision baru.

Source12 akhir: public29 dengan SET CONSTRAINTS ALL IMMEDIATE dalam rollback
lulus. Dua public72 apply/constraint/rollback baru untuk hasil nol dan campuran
lulus, ACK dicatat sebelum assertion dan stok/jurnal/lines kembali. Receipt gagal
harness dipertahankan; bukan diubah menjadiPASS. Metadata A/B 260 observasi dan
installer rollback source70 lulus. Rehearsal 500 MB / 0,5 CPU source200/target212 dengan
4 sequence restore PASS, UNFROZEN, tanpa OOM; peak tersampel399785984byte,21,502 detik.
Bukan metrik latensi Railway/PITR atau ukuran beban besar.

Beta: operator 785a2113a0aa409d987542f77f211533 PASS, backup/pemulihan sumber dan target
internal satu cluster dan quarantine terverifikasi. Seluruh fakta lama dan
identitas manusia/Sistem dipertahankan; tidak ada transaksi bisnis ditulis.
Antrean jadwal lama kosong sebelum empat worker dipulihkan; keempat engine
memberi heartbeat baru untuk dua perusahaan. Hash 292 file Python dan seluruh bundle
frontend cocok dengan kandidat, flags fiturbaru/worker1, health200;HTTPSlogin200
dan empat rute UI/API baru401 saat signed-out. Tidak ada patch tertunda tersisa.

Hosted setelahlogin BELUM DIUJI: kontrol browser gagal dengan native pipe unavailable.
Tidak meminta kredensial, mengambil cookie atau menggunakan otomasi lain untuk
melewati kendala itu. Uji tulis hanya fixture; tidak ada transaksiBeta/Kledo.
Safari/WebKit, skala histori besar, PITR/lost-volume dan integrasi PadiFlow belum
dibuktikan atau di luar cakupan. Pemeriksaan website ID/EN tidak menemukan materi Lajur
yang terdampak; tidak menerbitkan perubahan website atau janji integrasi.

Bukti delta final diarsipkan privat, originals retained dan byte verified:
SHA256 `a84fa7ebccb47a6963b7007a6fdb4925f8a27817b6330144594187a9335eae81`.
Receipt rollout pada direktori privat runtime `package72-release-r3`.
Tidak mengekspor dump Beta; kedua dump/pemulihan tetap di volume databaseBeta.

## Rollback

Pertahankan reader exact865d386/be93619 yang memahami source12/schema72,
matikan empat flag fitur baru bila diperlukan. Jangan kembali ke0c304f5/7c,
reader70 atau restore database lama di atas transaksi baru. Rekonsiliasi receipt
sebelum tindakan jika hasil belum pasti; jangan mengulang SQL migrasi. Catatan
rilis ini berada di cabang docs, bukan perubahan aplikasi yang perlu deploy kosong.
