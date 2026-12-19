# Permintaan review resmi — sambungan presentasi Laporan saja

Status **SCOPE PREPARED, NOT EXECUTED, NOT APPROVED**. Basis exact1081308f6f714f8dc7afa482610ac80d4ef99113ece; UI privatc4aee7a dapat menjadi input setelah integrator menyelaraskan. Tidak ada patch host, percobaan edit ulang, server lain, penggantian owner atau bypass asset guard.

Bukti penolakan lama: `output/lajur-ui99-integration/package/PRIOR-STATIC-REVIEW.md` menyebut auto-review menolak scope Python global /laporan/sidebar/allowlist/header/router sebelum eksekusi. Teks mentah keputusan tidak tersedia dalam handoff; jangan mengarang alasan tambahan. Perintah tampilan baru tidak diperlakukan sebagai pencabutan penolakan tersebut.

## Scope konkret yang diajukan, tanpa mengeksekusi

| Berkas | Delta maksimum yang direview | Tetap dipertahankan |
|---|---|---|
| `rebuild/app/report_catalog_web.py` baru | Satu GET /laporan, session/company guard existing, descriptor metadata guarded, fallback link | Tidak POST, writer, API laporan baru, query saldo/agregasi, perubahan role |
| `rebuild/app/main.py` | Satu registrasi router existing convention | Lifecycle/startup/worker/business middleware tidak diubah |
| `rebuild/app/frontend_assets.py` | Satu entry katalog `src/report-catalog/main.tsx` melalui helper manifest resmi dan markup helper | Validasi suffix/path/within-root/dependency/closed allowlist existing; tidak hardcode aset agar lolos |
| `rebuild/app/web.py` | Satu tautan Semua Laporan pada grup Laporan existing, dalam guard yang sama | Dua tautan lama dan seluruh pola menu lain tetap |
| `rebuild/app/header_navigasi.py` | Jika dibutuhkan untuk Kembali: safe URL **exact /laporan**, bukan wildcard semua /laporan/**; context kategori hanya pada katalog dan closed kategori sah | Origin/credential/API/export exclusions, tenant key, save uncertainty, TTL, filter/fokus/scroll guards tetap |

React katalog dan Vite entry sudah ada di108; validasi kategori diperbaiki padaUIc4aee7a. Descriptor10 laporan existing ada pada kontrak UI; Jurnal Manual bukan laporan. Neraca/Arus Kas baru ditambahkan hanya setelah caller/route/permission/report siap dalam paket gabungan, bukan link palsu atau penambahan perhitungan pada host katalog.

Catalog opening tidak memuat semua data laporan. Guard identitas/sesi existing masih diperlukan; jangan mengklaim nol seluruhDBread padahal shell memverifikasi identitas. Buktikan nol query ledger/agregasi dan nol fetch10API laporan saat membuka katalog. Hanya metadata route/label/kategori/description yang dirender, dengan escaping dan guard sah per perusahaan.

## Proses resmi

Jimmy/TimSatu mengirim scope ini ke jalur review resmi yang menangani penolakan, beserta exact diff yang akan ditinjau setelah jalurnya disahkan. Reviewer harus mengonfirmasi apakah batas presentasi ini diterima sebelum tindakan host. Jika alat kemudian mengeluarkan kartu approval, relay kartu yang asli; bila menolak lagi, berhenti dan laporkan, jangan ganti tool/pemilik/path/hostname. Tidak ada tool review non-eksekusi umum yang callable pada thread ini; menyimpan dokumen ini bukan kelulusan auto-review, bukan alasan membuat PR atau menjalankan edit yang ditolak.

Acceptance setelah sah: sidebar→katalog→laporan→Kembali mempertahankan kategori/q/fokus/scroll; HP satu kolom, desktop mudah dipindai; direct legacy URLs/filter/export tetap; session/tenant/role berubah membersihkan konteks; JS gagal tetap punya link fallback guarded; input Jurnal Manual tetap di tempat; tidak ada caller bisnis palsu. Pakai proof UI existing bila identik; tidak menambah suite kosmetik. Integrator menangani gerbang platform yang memang wajib tanpa bypass, dan satu rilis gabungan tanpa rilis parsial.

Rollback scope host kelak harus mencabut route/link/entry baru secara konsisten dengan manifest, mempertahankan legacy URLs, data dan schema75. Belum ada perubahan host untuk dibalik sekarang.
