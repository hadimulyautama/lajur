# Penawaran barang baru → Pesanan → pencatatan aset

Baseline terverifikasi: Beta hotfix #73 `77dadc2de9d6dc08a7b36d17024092a1df78c0c9`, reader DB `ae9a47d1cc972a4cf401ede4b9e3b41edad7f821`, skema0064. Deployment web722d893d-2205-4829-a8e1-1adfdf0f05ab.

Arahan Wahid 8Des2026 menggantikan kontrak satu-aset dan kandidat UI691e259. Bukan perubahan kosmetik atau penggunaan ulang dialog register. Peta fitur kanonis tetap REGISTRI-FITUR.md; catatan ini delta spesifik, bukan peta Kledo kedua.

## Data dan urutan

Cari Pemasok → isi Penawaran satu halaman → satu Simpan. Nomor internal otomatis; nomor pemasok/referensi opsional dan terpisah. Nama barang, jumlah, satuan dan harga diisi langsung. Jenis, merek/model, spesifikasi/deskripsi boleh kosong bila belum diketahui. Referensi Produk opsional; bukan identitas register dan tidak memaksa profil persediaan. Tidak ada Cari/Pilih/Buat Aset sebagai prasyarat.

Penawaran menyimpan header dan baris miliknya sendiri. Persetujuan mengikat versi. Buat Pesanan menyalin snapshot versi/item sumber tanpa entri ulang; perubahan sumber berikutnya tidak mengubah Pesanan. Ubah/Hapus/Duplikat serta status dan audit jelas. Hapus dokumen nonposting tidak menghapus fakta historis.

Register, lokasi dan serial perunit baru pada penerimaan/pencatatan. Dua mesin model sama adalah dua identitas bila memang dicatat sebagai dua aset. Pembelian berikutnya memakai identitas baru, bukan aset lama. Akun/konfigurasi penyusutan bukan syarat Penawaran; nilai yang belum ditentukan tidak ditebak. Aksi keuangan ditahan sampai pemetaan yang diperlukan sah. Aktivasi penyusutan tetap tindakan tersendiri.

## Integritas dan batas

Penawaran/Pesanan sendiri menghasilkan0register/0jurnal/0utang/0stok/0jadwal. Tolak atau Batal sebelum transaksi keuangan juga0. Nomor/receipt hanya lahir saat Simpan sukses, Batal/pindah0write. Salah data menunjukkan baris/field dan mempertahankan seluruh input. Respons hilang diperiksa lewat receipt dan retry identik; tidak otomatis membuat request baru.

Jumlah maksimal6desimal dan harga2desimal mengikuti konvensi komersial existing; total peritem HALF_UP ke minor. Ini bukan penetapan perlakuan PPN, kapitalisasi atau tanggal pengakuan. Kuantitas komersial (misalnya1paket) tidak otomatis sama dengan jumlah register; pecahan/paket tidak boleh dipecah diam-diam.

Tidak memecah invoice pemasok menjadi nomor rekaan. Legacy satu-aset memakai unique invoice perperusahaan/pemasok. Adaptor finansial multiunit harus mempunyai satu sumber invoice/utang/DP dan alokasi basis perunit yang jumlahnya tepat. Jangan memanggil writer finansial legacy perunit dengan kas/DP yang disalin. Belum ada adaptor tersebut pada checkpoint ini; jangan menampilkan aksi seolah tersedia.

Semua relasi tenant-komposit, FORCE RLS, writer resmi dengan actor saat ini, request sebelum kunci dokumen, revisi/sumber diperiksa di bawah lock, histori immutable. Detail/tindakan legacy tetap terbaca tanpa backfill. Penanda registry/startup baru wajib mempertahankan worker dan kontrak0064; jangan melonggarkan hash/pin untuk memasang skema tambahan.

## Gerbang penerimaan — belum diklaim lulus runtime

1. Register kosong; Penawaran2mesin model sama ×Rp50juta. Simpan/Setujui/Pesan membawa atribut dan total100juta,0register/GL/jadwal.
2. Tolak/Batal Penawaran dan Duplikat→Batal:0register/GL/jadwal dan tidak ada dokumen baru dari Batal.
3. Dua pembelian terpisah model sama tetap punya sumber dan kemudian identitas unit yang berbeda.
4. Snapshot sumber immutable, edit/revisi usang, replay respons hilang, balapan Setujui/Pesan dan klik ganda tidak menggandakan dokumen.
5. Penerimaan/pencatatan2unit menghasilkan2identitas tepat sekali; kelebihan/konkurensi ditolak, tidak membuat aset lain diam-diam.
6. Invoice100juta/DP20juta/alokasi20juta/cicilan30juta tetap utang50juta dan kas keluar50juta pada adaptor kelak; jangan klaim ini selesai dari tes nonposting.
7. Perusahaan/peran/CSRF, dua tenant dan legacy tetap; HP390/desktop1366, nama panjang, nominal besar, inputinvalid, lookup pemasok gagal/responsusang, Batal/Kembali dan posisi daftar.
8. Migrasi/restore exact, predecessor/successor readiness dan worker0064, rollback kode kompatibel; targetedchecks, bukanCIpenuh.

Review independen backend_quote75_contract, accounting_quote75_contract, ux_quote75_contract selesai baca-saja exact77dadc2. Temuan pokok sama: FK awal ke register dan invoice satuaset adalah dependency nyata. Tidak ada runtime kandidat revisi, migrasi, push atau deploy dalam checkpoint ini.

## Kasus regresi pemesanan dan penerimaan sebagian

Referensi terarah yang telah dibaca8Des2026: FAQresmi Kledo https://kledo.com/detail-faq/arti-status-transaksi-penawaran-pembelian/ menerangkan Dipesan Sebagian saat5ditawarkan tetapi3diteruskan kePesanan. Ini verifikasi celah spesifik pada peta existing, bukan pemetaan ulang.

Oracle lanjutan: Penawaran5 → Pesanan3 → penerimaan1. Sisa Penawaran=5−3=2; sisa Pesanan=3−1=2. Nilai yang kebetulan sama harus tetap memakai sumber/relasi perbaris berbeda. Penerimaan tidak boleh mengubah jumlah yang telah dipesan dari Penawaran, dan jumlah dipesan tidak boleh dianggap jumlah diterima. Penawaran sendiri0register/jurnal, retry0duplikat.

**Status kandidat ini: pemesanan/penerimaan sebagian BELUM DIDUKUNG.** Oracle5→3→1 belum dieksekusi ujung-ke-ujung. Konversi saat ini hanya seluruh jumlah setiap baris. UI editor menyatakan batas tersebut; perubahan ID/jumlah/satuan pada Pesanan bersumber ditahan olehwriter. Harga/atribut yang sah tetap bisa dikoreksi berjejak. Input3tidak boleh dibulatkan atau diam-diam disalin sebagai5, dan penolakan tidak boleh menandai sumber selesai.

Bukti delta `partial-bound-result.json`: permintaan konversi3dari5ditolak denganP0003 dan penjelasan sebagian belumtersedia; seluruh fakta tabel tetap; source5tetap belummemilikiPesanan setelah penolakan. Konversi penuh5secara eksplisit tetapberhasil, lalu upayaedit5→3ditolak tanpa write; retryfull sama0duplikat. Tidak ada upayapenerimaan1karena fitur itu belumtersedia. `old-facts-parity.json` membandingkan171tabel lama (selainreceiptrequestdokumenbaru) dan4sequence raw dengansourcefixture; termasukstok/register/GL/penyusutan identik.

Dukungan sebagian kelak memerlukan pencatatan alokasi source perbaris, jumlah terpesan dan jumlah diterima terpisah, kontrol konkurensi dan pembatalan. Jangan memperluas kontrak tersebut hanya dengan mengurangi jumlah pada formulir atau mengganti label status.

## Koreksi waktu pendaftaran dan Pembelian langsung, 8 Desember

Arahan terbaru Wahid menggantikan rencana membuat register saat penerimaan saja. Register aktual muncul **hanya saat pengakuan Pembelian yang sah**, otomatis dari dokumen sumber. Sebelumnya boleh ada rincian unit dan bukti penerimaan, tetapi bukan aset terdaftar. Tidak ada langkah wajib Tambah Aset; jalur manual tetap independen untuk saldo awal/aset di luar Pembelian Lajur.

Dua pintu memakai header/baris/mesin yang sama: Pembelian langsung tanpa Penawaran (`jenis=pembelian`) dan Pesanan dari versi Penawaran (`jenis=pesanan`). Tidak ada Cari Aset pada kedua formulir atau langkah penerusnya. Unit rencana memakai ID sendiri, bukan reuse Produk atau register. Pengakuan menghasilkan identitas aktual tepat sekali per unit, dengan sumber dua arah, dalam transaksi yang sama dengan jurnal.

Rancangan reuse yang direview akuntansi: satu invoice induk/asli, beberapa basis/pengakuan unit lewat mesin62. Induk pengakuan hanya orkestrasi/receipt dan tidak menambah GL kedua; total jurnal anak harus tepat total invoice. DP sebelum aset ada, alokasi, dan pembayaran tetap di induk, masing-masing satu jurnal kanonis. Tidak menyalin kas/DP per unit. Constraint kepemilikan invoice grup harus menjaga keunikan terhadap legacy dan grup dengan lock yang sama; jangan membuat suffix nomor invoice.

Saldo utang grup berasal dari pengakuan anak aktif dikurangi settlement induk aktif. Jalur keuangan/pembalik anak mandiri ditahan writer; pembalik grup memeriksa seluruh settlement dan rencana/entry anak, termasuk rencana sebelum jurnal pertama (hotfix64). Penyusutan tetap per unit setelah siap dan aktivasi manual, memakai sumber pengakuan anak yang sah. Belum ada implementasi atau kelulusan bridge ini pada checkpoint47103b9.
