# Tim Tiga — navigasi Persediaan dan Lihat Stok

Status: kandidat teruji untuk integrasi gabungan; belum push/deploy.
Baseline: Beta #96, `92f07444a5463cfc00d613507aeb13663aebf90c`.
Railway readback 11 Desember 2026: web deployment `736f7a13-5ddf-4b8f-882a-e714d20fd24b`, SUCCESS, exact SHA tersebut.
Branch: `fitur/persediaan-nav-stok-des11`.

## Delta dan batas kepemilikan

Satu file produk: `rebuild/app/persediaan_web.py`.

- Header Persediaan mempertahankan Gudang, Barang Persediaan, Saldo Awal, Transfer Gudang, Kartu Stok pada kelima tujuan. Halaman aktif tetap `aria-current="page"`; tujuan lain tetap tautan halaman penuh.
- Barang Persediaan memiliki aksi Lihat Stok per barang. GET native menuju `/persediaan/kartu-stok` dengan `barang=<UUID produk>` membuka filter existing, pilihan Semua gudang, dan saldo per gudang dari laporan existing. Tidak menghitung/menjumlahkan stok di daftar master.
- Aksi memakai sel `data-mobile-actions="1"` existing, terpisah dari tautan kartu detail; tidak ada nested anchor/form. Label aksesibel menyebut nama barang; data label di-escape. Arsip tetap dapat membuka histori melalui aksi yang sama.
- Kolom/colspan kosong dan scaffold mengikuti jumlah kolom aktual. Streaming #96 tetap; tidak menambah kotak loading atau permintaan agregasi.
- Tidak mengubah Konversi, Katalog PPN, Pembelian, shared navigation/mobile helper, API, skema, registry atau mesin stok. Tidak menambah migrasi/fitur perhitungan.

## Temuan header bersama dan penanganan terbatas

Uji browser menemukan shared `header_navigasi.py` memiliki sanitizer yang membuang `barang`, dan pemulihan Back dapat mengganti href pintasan ke path yang pernah dikunjungi. Link awal pernah terbuka benar, lalu setelah histori tertentu kehilangan filter. Ini terverifikasi dengan URL dan pilihan Barang pada desktop/HP.

Kandidat memakai form GET biasa, seperti filter GET existing. Klik maupun Enter mempertahankan query eksplisit tanpa menambah handler atau mengubah file bersama. Header bersama tidak diperbaiki dalam irisan ini. Back/Forward browser serta refresh diuji ulang setelah perbaikan. Form GET tidak merekam asal/filter/scroll pada custom anchor-history header; pemulihan konteks lewat tombol Kembali header belum diklaim. Kelima tujuan Persediaan tetap menyediakan jalur ke daftar. Perbaikan umum preservasi query header dapat ditinjau terpisah oleh satu pemilik bila diperlukan; bukan prasyarat kandidat ini.

## Izin dan integritas

Tidak ada perubahan otorisasi. Semua tujuan memakai session/gate Persediaan dan batas perusahaan yang sudah ada. `_page` mensyaratkan keanggotaan admin aktif pada perusahaan aktif, `_principal` mengikat actor/company, dan laporan memvalidasi UUID produk melalui query profil dalam konteks tersebut. Tidak ditemukan izin finer-grained khusus Gudang yang dilewati filter nav lama: filter lama hanya `tab == 'gudang'`.

Targeted test mempertahankan 403 sebelum membuka koneksi perusahaan bila admin/prinsipal tidak tersedia, 422 untuk UUID malformed, dan 404 sebelum menghitung laporan bila profil tidak terlihat dalam konteks perusahaan. Ini test adapter Python atas gate existing, bukan pembuktian RLS PostgreSQL baru. Tidak ada SQL, jurnal, tenant/peran, histori, kuantitas atau saldo yang dimutasi oleh delta.

## Bukti QA final

Review source independen `/root/review_policy`: tidak menemukan blocker izin/tenant/mutasi/HTML; reviewer mencatat batas custom header Back di atas. Reviewer tidak menjalankan fixture atau tes.

24 targeted tests lulus, tanpa full CI:

```sh
python -m unittest discover -s rebuild/tests -p test_persediaan_nav96.py -v
python -m unittest discover -s rebuild/tests -p test_persediaan.py -v
python -m unittest discover -s rebuild/tests -p test_master_cards70.py -v
git diff --check
```

Runtime lokal: Python 3.11.5, FastAPI 0.115.6, psycopg 3.3.6, uvicorn 0.34.0.

Official Browser control / Chrome 2, kandidat lokal sintetis:

| Jalur | Desktop | HP 390×844 | Bukti |
|---|---|---|---|
| Kelima tujuan nav, kembali ke Gudang | Lulus | Lulus | Lima item, satu aktif, tujuan URL benar, tanpa alert |
| Daftar barang → Lihat Stok | Lulus | Lulus | Query barang tetap, opsi Barang terpilih |
| Enter pada aksi; tab ke kontrol berikut | Lulus | Lulus | GET benar; urutan fokus native; target aksi HP 44px |
| Refresh, Back/Forward setelah pintasan | Lulus | Lulus | UUID/filter tetap pada Kartu Stok; daftar dapat dibuka lagi |
| Filter Gudang B setelah pintasan | Lulus pada route/render adapter | Lulus | URL mempertahankan barang; hanya kuantitas B tampil |
| Kuantitas per gudang | Lulus | Lulus | Contoh sintetis A 12,5 kg, B 7 kg; bukan data perusahaan |
| Overflow halaman | Tidak ditemukan | Tidak ditemukan | Ukuran aktual dari browser; tabel desktop/kartu HP |
| Hak akses | Gate source dan targeted test | Sama | Tidak menguji akun nonadmin nyata di Beta |
| Deep link | Parser target + refresh GET terfilter lulus | Sama | Rute/query existing, tidak ada rute baru |

Screenshot desktop, aksi HP, dan dua kartu saldo gudang sintetis ditampilkan di chat tim. Fixture untuk reproduksi ada di folder ini. Fixture mengganti batas session/database dan keluaran stock engine dengan adapter in-memory; tidak membuktikan matematika stok, RLS atau performa PostgreSQL. Tidak ada database/fixture hosted yang dibuat. Beta dan Kledo tidak ditulis.

## Pengukuran lokal setara

`performance.json` menyimpan 80 sampel final dan definisi/metode; 20 navigasi GET selesai per versi/profil. Baseline/candidate memakai source #96/delta dengan fixture/data/load/cache setara, browser hangat, sequential load tanpa throttling. Desktop diukur pada tab yang sama 1456×845; HP keduanya diverifikasi 390×844. Initial exploratory samples dengan mismatch viewport/early-document sampling dibuang. Percentile nearest-rank dari sampel dibulatkan 0,1 ms.

| Profil/versi | Klik → kerangka p50/p95/p99/max (ms) | Klik → data p50/p95/p99/max (ms) |
|---|---|---|
| Desktop #96 | 23,1 / 26,6 / 29,6 / 29,6 | 23,1 / 26,6 / 29,6 / 29,6 |
| Desktop kandidat | 23,5 / 25,2 / 28,9 / 28,9 | 23,5 / 25,3 / 28,9 / 28,9 |
| HP #96 | 23,9 / 27,7 / 28,6 / 28,6 | 23,9 / 27,7 / 28,6 / 28,6 |
| HP kandidat | 27,8 / 30,8 / 31,0 / 31,0 | 27,8 / 30,8 / 31,1 / 31,1 |

Maksimum lokal di bawah 250 ms. Ini proxy rendering fixture tanpa DB, **bukan acceptance latensi Beta / list API p95 200 ms**. Tidak ada operasi Simpan sehingga commit latency tidak berlaku. Tidak ada klaim percepatan dari selisih kecil ini.

## Reproduksi aman dan integrasi

Dari `rebuild`, jalankan fixture hanya pada loopback:

```sh
LAJUR_QA_NAV_TIMING=1 python -m uvicorn qa.persediaan_nav96.fixture:app --host 127.0.0.1 --port 8796
```

Buka `/persediaan/barang`. Fixture menolak metode selain GET/HEAD dan tidak membuka database. Hentikan setelah QA. Semua proses lokal milik QA ini sudah dihentikan dan port diperiksa tertutup pada akhir handoff; tab sementara ditutup. File fixture/receipt dipertahankan sebagai bukti reproduksi, bukan data aplikasi.

Integrator menerapkan commit/patch di kandidat gabungan exact #96 bersama irisan Tim Satu dan Tim Dua, memeriksa konflik, menjalankan targeted checks di atas dan smoke lintas irisan terkait. File produk Tim Tiga hanya `persediaan_web.py`; tidak perlu kepemilikan file bersama. Satu keputusan go/no-go, satu slot rilis; jika salah satu irisan gagal, kandidat gabungan ditahan. Uji live/role dan performa DB belum dilakukan oleh Tim Tiga. Setelah rilis gabungan, integrator memverifikasi versi live dan alur barang→stok terfilter secara baca-saja.

Rollback sumber melalui integrator: revert commit Tim Tiga pada kandidat gabungan atau restore artefak rilis sebelumnya sesuai prosedur gabungan. Tidak ada migrasi/data untuk di-rollback dan jangan membatalkan transaksi apa pun.
