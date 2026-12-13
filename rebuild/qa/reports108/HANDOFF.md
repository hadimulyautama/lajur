# Tim Tiga — reader laporan privat setelah108

Status: **PRIVATE_READER_DELTA_PROVED / INTEGRATION_BLOCKED / NO_PARTIAL_RELEASE**. Basis exact1081308f6f714f8dc7afa482610ac80d4ef99113ece. Worktree/cabang laporan terpisah dari UIc4aee7a. Tidak mengaktifkan host/sidebar/rute atau mengubah backend existing, writer, skema, role dan dataBeta.

## Neraca

Bawa kandidat38dd58d3f44bcfdb6191effb5f12bf952eda3d50. Lima berkas (view, test lama, fixturecorelama, seed, README) byte-identik. AST reader asli utuh; satu helper murni `effective_cutoff(requested,now)` ditambahkan untuk clamp ke hariAsia/Jakarta. Pemanggil resmi kelak wajib memakainya, bukan mempercayai cutoff browser. Query tidak menghitung dari satu halaman akun closingpreview. Formulaekuitas = akunekuitas kanonis + saldo nominal kumulatif, bukan menambah labaL/R periode pilihan. Proof17unit/core23/native5 lama direuse dalam batasnya; tidak diulang. Oracle2090=30+2060 sebelum/sesudah penutup sintetis tetap berlaku; belum ada identitas penutup universal di108, sehingga classificationUNRESOLVED, revisionNone dan operatingprofit terverifikasiNone dipertahankan.

108 sudah schema75 dengan PPΝsealed. Reader ini tidak memasang pin74, tidak menyatakan corefixture1–3 sebagai proofschema75. Sambungan kelak harus melalui guard startup/role75 existing dan sesi/tenant yang sah. Tidak menyusun writer/finalisasi Tutup Buku ganda dengan TimSatu.

## Arus Kas

Reader baru `arus_kas.py`: transaksi eksplisitREPEATABLE READ READ ONLY, satu prinsipal/tenant, FORCE RLS dan role nonsuper/nonbypass, canonical posted ledger. Kelompok1100 aset dan keturunannya viainduk_kode, bukan prefix/nama; inactivehistori tetap. Set akun danledger difingerprint pada snapshot sama. Opening<S, closing<=cutoff. Setiap jurnal harus balance dan punya>=2baris.

Hanya jurnal yang **seluruh barisnya kas** dan balanced boleh disebut transfer murni, lalu dipisahkan dari inflow/outflow. Jurnalcampuran yang memiliki fee tetap gross100masuk/105keluar, bukan otomatis strip100. Tidak ada posting fee/penyesuaian. Mutasi lain tetap `UNMAPPED`, `classification_complete=false`; hasil ini **belum Laporan Arus Kas langsung lengkap operasi/investasi/pendanaan**. Template preview menampilkan keterbatasan itu dan rekonsiliasi saldo, tanpa link/rute palsu.

Prasyarat fungsional yang harus dikabarkan/diselaraskan Jimmy sebelum dibangun: kontrak pemetaan sumber dan alokasiCFO/CFI/CFF; batas setara-kas khusus bila dibutuhkan. Akun saat ini hanya kategori umum, resolver sumber bukan klasifikasi arus kas. Readernet/unmapped ini memakai fondasi existing; mesin pemetaan baru tidak dibuat. Saran minimum: closed registry evidence sumber/versi/arah + aturanallocations yang ditinjau, hasilunknown eksplisit, tidak berdasarkan memo atau nomorakun spekulatif. Kebutuhan metadata/schema bila ada harus diputuskan bersama integrator sebelum implementasi.

## Bukti baru, tanpa mengulang bukti identik

PG18.7core1–3 lewatTLSverify-full, dua tenant sintetis:16 check unik (termasuk satu setuptransport); SQL baru membuktikan opening1000/net−70/closing930, transfer100/100 terpisah, descendant9901 tetap kas, inactivehistori, tenantcross ditolak, autocommitditolak, snapshot tidak melihat commit sesudahnya, penutupnonkas mengubahfingerprint tanpa mengubahkas, mixedfee tidakdinet, retry/census/zonasesi stabil. Initial11pass berhenti karena aliasfixture`expense` tidakada. Klaster berhenti dandibersihkan; aliasdiganti`recurring`, hanya remainingdelta5+setup dijalankan padafixturebaru. Tidak melonggarkan assertion atau mengubah query agar lulus.

12 kasus model/cutoff baru lulus: duplikatjournal, fakepuretransfer, ledgerunbalanced, rootmissing, tenantmismatch, selisihsaldo, WΙBmidnight, futureclamp, timestampnaive/futureonly ditolak. Runner pertama salah lokasioutput sebelum kasusberjalan, diperbaiki lalu12kasusberjalansekali. Ini uji keuangan yang memang diizinkan, bukan suite kosmetik/CI penuh. PreviewHTML menggunakan DTO sintetis dan fingerprint visual sintetis, bukan dataBeta atau proofnativeUI.

## Selisih seed/periode yang harus diselesaikan

Seed bersama menaruh jurnal`opening` pada1Jan2026. Kontrak TimSatu menetapkan range1–31Jan dan opening<S. Karena itu angkaopening1000/net−70 native baru benar untuk **2–31Jan**, bukan klaim1–31Jan. Untuk1–31Jan: opening0, masuk pembukaan1000 ikutmutasi, net930, ending930. Jangan menggeser tanggal, mengecualikan jurnal dari memo, atau menyatakan oracle bulanan lulus. Integrator perlu menetapkan rentang resmi atau fixture pembukaan sebelumS dengan otorisasi seed bersama. Neraca per31Jan tidak terkena selisih ini.

## Gerbang dan handoff

Belum ada callerHTTP/Rust/UIlive, bukti role75/System41, nativeHP/desktop, export atau metrikp95. Tidak membuat fakeAPI/route untuk melewati penolakan/laporan. Katalog dan UI berada checkpointseparate tetapi hanya boleh dirilis bersama seluruh paket terbaru: Laporan, Neraca, ArusKas lengkap, TutupBukupenuh, Persediaan danPenyesuaianAset. TimSatu soleintegrator/deployer. Perhitungan baru, jurnal, stok, locks dan aset tetap harus melewati deltaQA wajib; kosmetik tidak diberi suite tambahan.

Rollback privat: tinggalkan/revert reader+template/helper baru; tidak ada migrasi/data untuk dibalik. Bila kelakdisambung, rollback harus mencakup caller/manifest kompatibel schema75, tidak mengembalikan raw101 ke databasebaru. Semua klasterdansecret temporary miliktes berhenti/rootdihapus; source, QA dan bukti sengaja disimpan. Fixture timlain tidakdisentuh.

## Pembaruan kontrak Desember bersama dari Tim Satu

Sesudah checkpointreader1a3fe08, Jimmy memberi kontrak privat draft110/5367064 dengan oracleDesember. Diterima tanpa mengulang26cek. Artefak lokal SHARED-ORACLE-DEC dan RESULT dibaca read-only/hashdicatat padaSHARED-DEC-REUSE.json: status**VERIFIED_ORACLE_ONLY**, native_integration=false, business_operations_executed=false, fixture_created=false.11cekPostgreSQL yang tersedia bernamaNATIVE-RANGE-RESULT untuk rangeperiode; ini bukan bukti bahwa jurnal seluruhoracle telahdiposting. Jangan mempromosikan oracle angka menjadi bukti postedapplication.

Oracle bersama: openingkas1000, asetbruto600/akum100, ekuitas1500; endingkas1080, stok120, asetnet760, A1960=L280+E1680, laba80; CFO+80/CFI−100/CFF+100. Ini kontrakDesember yang dipakai ke depan; proofJan2–31 tetap bukti reader lama dalam batasnya, bukan oracleintegrasi Desember. Reader saldoawal tetap<S. Integrator harus memberikan receipt/IDs postedfixture yang sama serta openingsebelumS, bukan membuat fixturetimmasing-masing. Tidak menafsirkan fieldcash_flow padaoracle sebagaiaturanproduk atau membangun klasifikasi dari alias sintetis.

GitHub lookup5367064 memberi404karena private/referencebelumtersedia; tidakdicobalagi. Local source TimSatu saatdibaca7c51a74547cad78024c3bd2130b204cc734ee6de; bukan readbackexact5367064. Buktianggota oraclediverifikasi dari berkas yang dicatat hash, bukan klaim semua kode110 telahdibaca/diintegrasikan. Jangan menimpa checkoutTimSatu. Mohon handoff resmi calon110+postingreceipt untuk delta reader75/HTTP/cutoff selanjutnya. Tidak ada perubahankodeproduk tambahan pada langkahreuse ini.
