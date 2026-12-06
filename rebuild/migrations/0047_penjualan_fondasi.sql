-- Sales lifecycle foundation only. No business writer, stock event, balance,
-- journal engine, legacy backfill or automatic posting is installed here.
-- Install47..51 atomically behind the reviewed reader/maintenance gate. Writer51
-- must install deferred proofs for typed detail, source/version identity, tax,
-- aggregate allocation caps and journal legs before any writer is activated.
-- Money is integer minor units (sen); physical quantities have <=6 decimals.

CREATE TABLE lajur.nomor_penjualan47(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),
 jenis text NOT NULL CHECK(jenis IN('tagihan','penerimaan','uang_muka','alokasi','retur','refund')),
 tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),terakhir bigint NOT NULL CHECK(terakhir>0),
 PRIMARY KEY(perusahaan_id,jenis,tahun));
CREATE TABLE lajur.akar_penjualan47(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('tagihan','penerimaan','uang_muka','alokasi','retur','refund')),
 tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),urutan bigint CHECK(urutan>0),nomor text NOT NULL,legacy_faktur31_id uuid,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,id,jenis),UNIQUE(perusahaan_id,jenis,tahun,urutan),UNIQUE(perusahaan_id,nomor),
 UNIQUE(perusahaan_id,legacy_faktur31_id),
 FOREIGN KEY(perusahaan_id,legacy_faktur31_id)REFERENCES lajur.faktur_barang_stok(perusahaan_id,id),
 CHECK((legacy_faktur31_id IS NULL AND urutan IS NOT NULL)OR(legacy_faktur31_id IS NOT NULL AND jenis='tagihan'AND id=legacy_faktur31_id AND urutan IS NULL)),
 CHECK(legacy_faktur31_id IS NOT NULL OR nomor=(CASE jenis WHEN'tagihan'THEN'TB'WHEN'penerimaan'THEN'TPB'WHEN'uang_muka'THEN'DPB'WHEN'alokasi'THEN'ADP'WHEN'retur'THEN'RPB'ELSE'RFP'END)
  ||'-'||lpad(tahun::text,4,'0')||'-'||lpad(urutan::text,greatest(6,length(urutan::text)),'0')));
CREATE TABLE lajur.peristiwa_penjualan47(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,akar_id uuid NOT NULL,jenis text NOT NULL,
 ordinal bigint GENERATED ALWAYS AS IDENTITY UNIQUE,
 revisi integer NOT NULL CHECK(revisi>0),basis_revisi integer NOT NULL CHECK(basis_revisi>=0),asal_id uuid,
 aksi text NOT NULL CHECK(aksi IN('buat','ubah','hapus','balik')),
 tanggal date NOT NULL CHECK(tanggal BETWEEN DATE'0001-01-01'AND DATE'9999-12-31'),
 pengguna_id uuid NOT NULL,prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,permintaan_id uuid NOT NULL,
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),fingerprint text NOT NULL CHECK(fingerprint~'^[0-9a-f]{64}$'),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,id,jenis),UNIQUE(perusahaan_id,akar_id,revisi),
 UNIQUE(perusahaan_id,akar_id,jenis,revisi,id),UNIQUE(perusahaan_id,asal_id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,akar_id,jenis)REFERENCES lajur.akar_penjualan47(perusahaan_id,id,jenis),
 FOREIGN KEY(perusahaan_id,akar_id,jenis,basis_revisi,asal_id)REFERENCES lajur.peristiwa_penjualan47(perusahaan_id,akar_id,jenis,revisi,id),
 FOREIGN KEY(pengguna_id,perusahaan_id)REFERENCES lajur.keanggotaan(pengguna_id,perusahaan_id),
 CHECK(basis_revisi=revisi-1),CHECK((revisi=1)=(asal_id IS NULL)),CHECK(aksi<>'buat'OR revisi=1),
 CHECK(id<>akar_id AND id<>permintaan_id AND permintaan_id<>akar_id AND id IS DISTINCT FROM asal_id));
CREATE INDEX peristiwa_penjualan47_daftar ON lajur.peristiwa_penjualan47(perusahaan_id,jenis,tanggal DESC,akar_id,revisi DESC);
CREATE TABLE lajur.kaki_jurnal_penjualan47(
 perusahaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,kaki text NOT NULL CHECK(kaki~'^[a-z][a-z0-9_]{0,31}$'),
 permintaan_id uuid NOT NULL,jurnal_id uuid NOT NULL,asal_jurnal_id uuid,
 PRIMARY KEY(perusahaan_id,peristiwa_id,kaki),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,jurnal_id),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.peristiwa_penjualan47(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 FOREIGN KEY(asal_jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),CHECK(jurnal_id IS DISTINCT FROM asal_jurnal_id));

CREATE TABLE lajur.tagihan_barang47(
 perusahaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,jenis text NOT NULL DEFAULT'tagihan'CHECK(jenis='tagihan'),
 mode text NOT NULL CHECK(mode IN('langsung','dari_pengiriman')),pelanggan_id uuid NOT NULL,pesanan_id uuid,
 jatuh_tempo date NOT NULL CHECK(jatuh_tempo BETWEEN DATE'0001-01-01'AND DATE'9999-12-31'),
 akun_piutang text NOT NULL,neto_minor bigint NOT NULL CHECK(neto_minor BETWEEN 0 AND 100000000000000),
 ppn_minor bigint NOT NULL CHECK(ppn_minor BETWEEN 0 AND 100000000000000),total_minor bigint NOT NULL CHECK(total_minor BETWEEN 0 AND 100000000000000),
 harga_termasuk_pajak boolean NOT NULL,referensi text NOT NULL CHECK(referensi=btrim(referensi)AND length(referensi)<=240 AND referensi!~'[[:cntrl:]]'),
 PRIMARY KEY(perusahaan_id,peristiwa_id),FOREIGN KEY(perusahaan_id,peristiwa_id,jenis)REFERENCES lajur.peristiwa_penjualan47(perusahaan_id,id,jenis),
 FOREIGN KEY(perusahaan_id,pelanggan_id)REFERENCES lajur.kontak(perusahaan_id,id),FOREIGN KEY(perusahaan_id,pesanan_id)REFERENCES lajur.pemesanan44(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_piutang)REFERENCES lajur.rekening(perusahaan_id,kode),CHECK(total_minor=neto_minor+ppn_minor),
 CHECK(mode<>'dari_pengiriman'OR pesanan_id IS NOT NULL));
CREATE TABLE lajur.item_tagihan_barang47(
 perusahaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,id uuid NOT NULL,urutan integer NOT NULL CHECK(urutan BETWEEN 1 AND 40),
 produk_id uuid NOT NULL,gudang_id uuid NOT NULL,satuan text NOT NULL,
 rasio_satuan numeric NOT NULL CHECK(rasio_satuan>0 AND rasio_satuan<=1000000000 AND scale(rasio_satuan)<=6),
 rasio_dasar numeric NOT NULL CHECK(rasio_dasar>0 AND rasio_dasar<=1000000000 AND scale(rasio_dasar)<=6),
 jumlah numeric NOT NULL CHECK(jumlah>0 AND jumlah<=1000000000 AND scale(jumlah)<=6),
 jumlah_dasar numeric NOT NULL CHECK(jumlah_dasar>0 AND jumlah_dasar<=1000000000 AND scale(jumlah_dasar)<=6),
 harga numeric NOT NULL CHECK(harga>=0 AND harga<=9999999999999.99 AND scale(harga)<=2),
 diskon_jenis text NOT NULL CHECK(diskon_jenis IN('persen','nominal')),diskon numeric NOT NULL CHECK(diskon>=0 AND diskon<=9999999999999.99 AND scale(diskon)<=2),
 sumber_penyerahan_id uuid,neto_sumber_minor bigint NOT NULL CHECK(neto_sumber_minor BETWEEN 0 AND 100000000000000),
 penyesuaian_neto_minor bigint NOT NULL CHECK(penyesuaian_neto_minor BETWEEN -100000000000000 AND 100000000000000),
 neto_minor bigint NOT NULL CHECK(neto_minor BETWEEN 0 AND 100000000000000),dpp_minor bigint NOT NULL CHECK(dpp_minor BETWEEN 0 AND 100000000000000),
 ppn_minor bigint NOT NULL CHECK(ppn_minor BETWEEN 0 AND 100000000000000),total_minor bigint NOT NULL CHECK(total_minor BETWEEN 0 AND 100000000000000),
 hpp_minor bigint NOT NULL CHECK(hpp_minor BETWEEN 0 AND 100000000000000),
 akun_pendapatan text NOT NULL,akun_persediaan text NOT NULL,akun_hpp text NOT NULL,akun_belum_tagih text,akun_ppn text,
 pajak_id uuid,versi_pajak_id uuid,perlakuan_pajak text NOT NULL CHECK(perlakuan_pajak IN('tanpa_pajak','terutang','nol','dibebaskan','tidak_dipungut','bukan_objek','belum_ditetapkan')),
 tanggal_pajak date CHECK(tanggal_pajak BETWEEN DATE'0001-01-01'AND DATE'9999-12-31'),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,peristiwa_id,id),UNIQUE(perusahaan_id,peristiwa_id,urutan),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.tagihan_barang47(perusahaan_id,peristiwa_id),
 FOREIGN KEY(perusahaan_id,produk_id)REFERENCES lajur.produk(perusahaan_id,id),FOREIGN KEY(perusahaan_id,gudang_id)REFERENCES lajur.gudang(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,satuan)REFERENCES lajur.satuan(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_pendapatan)REFERENCES lajur.rekening(perusahaan_id,kode),FOREIGN KEY(perusahaan_id,akun_persediaan)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_hpp)REFERENCES lajur.rekening(perusahaan_id,kode),FOREIGN KEY(perusahaan_id,akun_belum_tagih)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_ppn)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,pajak_id,versi_pajak_id)REFERENCES lajur.versi_pajak(perusahaan_id,pajak_id,id),
 CHECK((pajak_id IS NULL)=(versi_pajak_id IS NULL)),CHECK((perlakuan_pajak='tanpa_pajak')=(versi_pajak_id IS NULL)),
 CHECK(versi_pajak_id IS NULL OR tanggal_pajak IS NOT NULL),CHECK(ppn_minor=0 OR akun_ppn IS NOT NULL),
 CHECK(total_minor=neto_minor+ppn_minor),CHECK(diskon_jenis<>'persen'OR diskon<=100),
 CHECK((sumber_penyerahan_id IS NULL AND penyesuaian_neto_minor=0 AND neto_sumber_minor=0)
  OR(sumber_penyerahan_id IS NOT NULL AND neto_minor=neto_sumber_minor+penyesuaian_neto_minor AND akun_belum_tagih IS NOT NULL)));

-- Lazy identities only: references never suppress, replace or repost legacy rows.
CREATE TABLE lajur.sasaran_piutang47(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,pelanggan_id uuid NOT NULL,
 legacy_faktur31_id uuid,tagihan_akar_id uuid,tagihan_jenis text NOT NULL DEFAULT'tagihan'CHECK(tagihan_jenis='tagihan'),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,legacy_faktur31_id),UNIQUE(perusahaan_id,tagihan_akar_id),
 FOREIGN KEY(perusahaan_id,pelanggan_id)REFERENCES lajur.kontak(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,legacy_faktur31_id)REFERENCES lajur.faktur_barang_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,legacy_faktur31_id)REFERENCES lajur.akar_penjualan47(perusahaan_id,legacy_faktur31_id),
 FOREIGN KEY(perusahaan_id,tagihan_akar_id,tagihan_jenis)REFERENCES lajur.akar_penjualan47(perusahaan_id,id,jenis),
 CHECK(num_nonnulls(legacy_faktur31_id,tagihan_akar_id)=1));
CREATE TABLE lajur.penerimaan_penjualan47(
 perusahaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,jenis text NOT NULL DEFAULT'penerimaan'CHECK(jenis IN('penerimaan','uang_muka')),
 tujuan text NOT NULL CHECK(tujuan IN('tagihan','uang_muka')),pelanggan_id uuid NOT NULL,sasaran_piutang_id uuid,pesanan_id uuid,
 akun_kas text NOT NULL,akun_uang_muka text,akun_clearing_ppn text,
 neto_minor bigint NOT NULL CHECK(neto_minor BETWEEN 0 AND 100000000000000),ppn_minor bigint NOT NULL CHECK(ppn_minor BETWEEN 0 AND 100000000000000),
 total_minor bigint NOT NULL CHECK(total_minor BETWEEN 0 AND 100000000000000),
 referensi text NOT NULL CHECK(referensi=btrim(referensi)AND length(referensi)<=240 AND referensi!~'[[:cntrl:]]'),
 PRIMARY KEY(perusahaan_id,peristiwa_id),FOREIGN KEY(perusahaan_id,peristiwa_id,jenis)REFERENCES lajur.peristiwa_penjualan47(perusahaan_id,id,jenis),
 FOREIGN KEY(perusahaan_id,pelanggan_id)REFERENCES lajur.kontak(perusahaan_id,id),FOREIGN KEY(perusahaan_id,sasaran_piutang_id)REFERENCES lajur.sasaran_piutang47(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pesanan_id)REFERENCES lajur.pemesanan44(perusahaan_id,id),FOREIGN KEY(perusahaan_id,akun_kas)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_uang_muka)REFERENCES lajur.rekening(perusahaan_id,kode),FOREIGN KEY(perusahaan_id,akun_clearing_ppn)REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK((tujuan='uang_muka')=(jenis='uang_muka')),
 CHECK(total_minor=neto_minor+ppn_minor),CHECK((tujuan='tagihan'AND sasaran_piutang_id IS NOT NULL)
  OR(tujuan='uang_muka'AND sasaran_piutang_id IS NULL AND pesanan_id IS NOT NULL AND akun_uang_muka IS NOT NULL)),
 CHECK(akun_kas IS DISTINCT FROM akun_uang_muka));
CREATE TABLE lajur.sumber_dana47(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,pelanggan_id uuid NOT NULL,pesanan_id uuid NOT NULL,
 legacy_dp45_id uuid,penerimaan_akar_id uuid,penerimaan_jenis text NOT NULL DEFAULT'uang_muka'CHECK(penerimaan_jenis='uang_muka'),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,legacy_dp45_id),UNIQUE(perusahaan_id,penerimaan_akar_id),
 FOREIGN KEY(perusahaan_id,pelanggan_id)REFERENCES lajur.kontak(perusahaan_id,id),FOREIGN KEY(perusahaan_id,pesanan_id)REFERENCES lajur.pemesanan44(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,legacy_dp45_id)REFERENCES lajur.dp_pemesanan45(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,penerimaan_akar_id,penerimaan_jenis)REFERENCES lajur.akar_penjualan47(perusahaan_id,id,jenis),
 CHECK(num_nonnulls(legacy_dp45_id,penerimaan_akar_id)=1));
CREATE TABLE lajur.sumber_penyerahan47(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,produk_id uuid NOT NULL,gudang_id uuid NOT NULL,
 legacy_pengiriman46_id uuid,legacy_faktur31_id uuid,legacy_item31_urutan smallint,tagihan_peristiwa_id uuid,tagihan_item_id uuid,
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,legacy_pengiriman46_id),UNIQUE(perusahaan_id,legacy_faktur31_id,legacy_item31_urutan),
 UNIQUE(perusahaan_id,tagihan_peristiwa_id,tagihan_item_id),
 FOREIGN KEY(perusahaan_id,produk_id)REFERENCES lajur.produk(perusahaan_id,id),FOREIGN KEY(perusahaan_id,gudang_id)REFERENCES lajur.gudang(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,legacy_pengiriman46_id)REFERENCES lajur.versi_pengiriman46(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,legacy_faktur31_id,legacy_item31_urutan)REFERENCES lajur.item_faktur_barang_stok(perusahaan_id,dokumen_id,urutan),
 FOREIGN KEY(perusahaan_id,tagihan_peristiwa_id,tagihan_item_id)REFERENCES lajur.item_tagihan_barang47(perusahaan_id,peristiwa_id,id),
 CHECK(num_nonnulls(legacy_pengiriman46_id,legacy_faktur31_id,tagihan_peristiwa_id)=1),
 CHECK((legacy_faktur31_id IS NULL)=(legacy_item31_urutan IS NULL)),CHECK((tagihan_peristiwa_id IS NULL)=(tagihan_item_id IS NULL)));
ALTER TABLE lajur.item_tagihan_barang47 ADD FOREIGN KEY(perusahaan_id,sumber_penyerahan_id)REFERENCES lajur.sumber_penyerahan47(perusahaan_id,id);
CREATE INDEX sumber_penyerahan47_pasangan ON lajur.sumber_penyerahan47(perusahaan_id,gudang_id,produk_id);

CREATE TABLE lajur.alokasi_dp_penjualan47(
 perusahaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,jenis text NOT NULL DEFAULT'alokasi'CHECK(jenis='alokasi'),
 sumber_dana_id uuid NOT NULL,dp45_versi_id uuid,dp47_peristiwa_id uuid,sasaran_piutang_id uuid NOT NULL,
 tagihan_peristiwa_id uuid,legacy_faktur31_id uuid,
 neto_minor bigint NOT NULL CHECK(neto_minor BETWEEN 0 AND 100000000000000),ppn_minor bigint NOT NULL CHECK(ppn_minor BETWEEN 0 AND 100000000000000),
 total_minor bigint NOT NULL CHECK(total_minor BETWEEN 0 AND 100000000000000),
 PRIMARY KEY(perusahaan_id,peristiwa_id),FOREIGN KEY(perusahaan_id,peristiwa_id,jenis)REFERENCES lajur.peristiwa_penjualan47(perusahaan_id,id,jenis),
 FOREIGN KEY(perusahaan_id,sumber_dana_id)REFERENCES lajur.sumber_dana47(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,dp45_versi_id)REFERENCES lajur.versi_dp_pemesanan45(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,dp47_peristiwa_id)REFERENCES lajur.penerimaan_penjualan47(perusahaan_id,peristiwa_id),
 FOREIGN KEY(perusahaan_id,sasaran_piutang_id)REFERENCES lajur.sasaran_piutang47(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,tagihan_peristiwa_id)REFERENCES lajur.tagihan_barang47(perusahaan_id,peristiwa_id),
 FOREIGN KEY(perusahaan_id,legacy_faktur31_id)REFERENCES lajur.faktur_barang_stok(perusahaan_id,id),
 CHECK(num_nonnulls(dp45_versi_id,dp47_peristiwa_id)=1),CHECK(num_nonnulls(tagihan_peristiwa_id,legacy_faktur31_id)=1),CHECK(total_minor=neto_minor+ppn_minor));
CREATE INDEX alokasi_dp_penjualan47_sumber ON lajur.alokasi_dp_penjualan47(perusahaan_id,sumber_dana_id,peristiwa_id);
CREATE INDEX alokasi_dp_penjualan47_sasaran ON lajur.alokasi_dp_penjualan47(perusahaan_id,sasaran_piutang_id,peristiwa_id);

CREATE TABLE lajur.retur_penjualan47(
 perusahaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,jenis text NOT NULL DEFAULT'retur'CHECK(jenis='retur'),
 pelanggan_id uuid NOT NULL,sasaran_piutang_id uuid,akun_piutang text,akun_kredit_pelanggan text,
 neto_minor bigint NOT NULL CHECK(neto_minor BETWEEN 0 AND 100000000000000),ppn_minor bigint NOT NULL CHECK(ppn_minor BETWEEN 0 AND 100000000000000),
 total_minor bigint NOT NULL CHECK(total_minor BETWEEN 0 AND 100000000000000),hpp_minor bigint NOT NULL CHECK(hpp_minor BETWEEN 0 AND 100000000000000),
 kurang_piutang_minor bigint NOT NULL CHECK(kurang_piutang_minor BETWEEN 0 AND 100000000000000),
 kredit_pelanggan_minor bigint NOT NULL CHECK(kredit_pelanggan_minor BETWEEN 0 AND 100000000000000),
 referensi text NOT NULL CHECK(referensi=btrim(referensi)AND length(referensi)<=240 AND referensi!~'[[:cntrl:]]'),
 PRIMARY KEY(perusahaan_id,peristiwa_id),FOREIGN KEY(perusahaan_id,peristiwa_id,jenis)REFERENCES lajur.peristiwa_penjualan47(perusahaan_id,id,jenis),
 FOREIGN KEY(perusahaan_id,pelanggan_id)REFERENCES lajur.kontak(perusahaan_id,id),FOREIGN KEY(perusahaan_id,sasaran_piutang_id)REFERENCES lajur.sasaran_piutang47(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_piutang)REFERENCES lajur.rekening(perusahaan_id,kode),FOREIGN KEY(perusahaan_id,akun_kredit_pelanggan)REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(total_minor=neto_minor+ppn_minor AND total_minor=kurang_piutang_minor+kredit_pelanggan_minor),
 CHECK(kurang_piutang_minor=0 OR(sasaran_piutang_id IS NOT NULL AND akun_piutang IS NOT NULL)),
 CHECK(kredit_pelanggan_minor=0 OR akun_kredit_pelanggan IS NOT NULL));
CREATE TABLE lajur.item_retur_penjualan47(
 perusahaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,id uuid NOT NULL,urutan integer NOT NULL CHECK(urutan BETWEEN 1 AND 40),
 sumber_penyerahan_id uuid NOT NULL,gudang_tujuan_id uuid NOT NULL,produk_id uuid NOT NULL,satuan text NOT NULL,
 jumlah numeric NOT NULL CHECK(jumlah>0 AND jumlah<=1000000000 AND scale(jumlah)<=6),
 rasio_satuan numeric NOT NULL CHECK(rasio_satuan>0 AND rasio_satuan<=1000000000 AND scale(rasio_satuan)<=6),
 rasio_dasar numeric NOT NULL CHECK(rasio_dasar>0 AND rasio_dasar<=1000000000 AND scale(rasio_dasar)<=6),
 jumlah_dasar numeric NOT NULL CHECK(jumlah_dasar>0 AND jumlah_dasar<=1000000000 AND scale(jumlah_dasar)<=6),
 neto_minor bigint NOT NULL CHECK(neto_minor BETWEEN 0 AND 100000000000000),dpp_minor bigint NOT NULL CHECK(dpp_minor BETWEEN 0 AND 100000000000000),
 ppn_minor bigint NOT NULL CHECK(ppn_minor BETWEEN 0 AND 100000000000000),total_minor bigint NOT NULL CHECK(total_minor BETWEEN 0 AND 100000000000000),
 hpp_minor bigint NOT NULL CHECK(hpp_minor BETWEEN 0 AND 100000000000000),
 kurang_piutang_minor bigint NOT NULL CHECK(kurang_piutang_minor BETWEEN 0 AND 100000000000000),
 kredit_pelanggan_minor bigint NOT NULL CHECK(kredit_pelanggan_minor BETWEEN 0 AND 100000000000000),dokumen_biaya_asal_id uuid NOT NULL,
 tagihan_peristiwa_id uuid,tagihan_item_id uuid,legacy_faktur31_id uuid,legacy_item31_urutan smallint,
 kondisi text NOT NULL CHECK(kondisi='layak_jual'),akun_pendapatan text NOT NULL,akun_persediaan text NOT NULL,akun_hpp text NOT NULL,akun_ppn text,
 pajak_id uuid,versi_pajak_id uuid,snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,peristiwa_id,id),UNIQUE(perusahaan_id,peristiwa_id,urutan),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.retur_penjualan47(perusahaan_id,peristiwa_id),
 FOREIGN KEY(perusahaan_id,sumber_penyerahan_id)REFERENCES lajur.sumber_penyerahan47(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,gudang_tujuan_id)REFERENCES lajur.gudang(perusahaan_id,id),FOREIGN KEY(perusahaan_id,produk_id)REFERENCES lajur.produk(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,satuan)REFERENCES lajur.satuan(perusahaan_id,kode),FOREIGN KEY(perusahaan_id,dokumen_biaya_asal_id)REFERENCES lajur.dokumen_biaya_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,tagihan_peristiwa_id,tagihan_item_id)REFERENCES lajur.item_tagihan_barang47(perusahaan_id,peristiwa_id,id),
 FOREIGN KEY(perusahaan_id,legacy_faktur31_id,legacy_item31_urutan)REFERENCES lajur.item_faktur_barang_stok(perusahaan_id,dokumen_id,urutan),
 FOREIGN KEY(perusahaan_id,akun_pendapatan)REFERENCES lajur.rekening(perusahaan_id,kode),FOREIGN KEY(perusahaan_id,akun_persediaan)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_hpp)REFERENCES lajur.rekening(perusahaan_id,kode),FOREIGN KEY(perusahaan_id,akun_ppn)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,pajak_id,versi_pajak_id)REFERENCES lajur.versi_pajak(perusahaan_id,pajak_id,id),
 CHECK((pajak_id IS NULL)=(versi_pajak_id IS NULL)),CHECK((tagihan_peristiwa_id IS NULL)=(tagihan_item_id IS NULL)),
 CHECK((legacy_faktur31_id IS NULL)=(legacy_item31_urutan IS NULL)),CHECK(num_nonnulls(tagihan_peristiwa_id,legacy_faktur31_id)<=1),
 CHECK(total_minor=neto_minor+ppn_minor AND total_minor=kurang_piutang_minor+kredit_pelanggan_minor),CHECK(ppn_minor=0 OR akun_ppn IS NOT NULL));
CREATE INDEX item_retur_penjualan47_sumber ON lajur.item_retur_penjualan47(perusahaan_id,sumber_penyerahan_id,peristiwa_id);
CREATE TABLE lajur.refund_penjualan47(
 perusahaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,jenis text NOT NULL DEFAULT'refund'CHECK(jenis='refund'),
 pelanggan_id uuid NOT NULL,sumber_dana_id uuid,dp45_versi_id uuid,dp47_peristiwa_id uuid,retur_peristiwa_id uuid,
 akun_kas text NOT NULL,akun_kewajiban text NOT NULL,akun_ppn text,akun_clearing_ppn text,
 neto_minor bigint NOT NULL CHECK(neto_minor BETWEEN 0 AND 100000000000000),ppn_minor bigint NOT NULL CHECK(ppn_minor BETWEEN 0 AND 100000000000000),
 total_minor bigint NOT NULL CHECK(total_minor BETWEEN 0 AND 100000000000000),
 bruto_tercakup_minor bigint NOT NULL DEFAULT 0 CHECK(bruto_tercakup_minor>=0 AND bruto_tercakup_minor<=total_minor),
 ppn_tercakup_minor bigint NOT NULL DEFAULT 0 CHECK(ppn_tercakup_minor>=0 AND ppn_tercakup_minor<=ppn_minor AND ppn_tercakup_minor<=bruto_tercakup_minor),
 referensi text NOT NULL CHECK(referensi=btrim(referensi)AND length(referensi)<=240 AND referensi!~'[[:cntrl:]]'),
 PRIMARY KEY(perusahaan_id,peristiwa_id),FOREIGN KEY(perusahaan_id,peristiwa_id,jenis)REFERENCES lajur.peristiwa_penjualan47(perusahaan_id,id,jenis),
 FOREIGN KEY(perusahaan_id,pelanggan_id)REFERENCES lajur.kontak(perusahaan_id,id),FOREIGN KEY(perusahaan_id,sumber_dana_id)REFERENCES lajur.sumber_dana47(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,dp45_versi_id)REFERENCES lajur.versi_dp_pemesanan45(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,dp47_peristiwa_id)REFERENCES lajur.penerimaan_penjualan47(perusahaan_id,peristiwa_id),
 FOREIGN KEY(perusahaan_id,retur_peristiwa_id)REFERENCES lajur.retur_penjualan47(perusahaan_id,peristiwa_id),
 FOREIGN KEY(perusahaan_id,akun_kas)REFERENCES lajur.rekening(perusahaan_id,kode),FOREIGN KEY(perusahaan_id,akun_kewajiban)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_ppn)REFERENCES lajur.rekening(perusahaan_id,kode),FOREIGN KEY(perusahaan_id,akun_clearing_ppn)REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK((sumber_dana_id IS NOT NULL AND retur_peristiwa_id IS NULL AND num_nonnulls(dp45_versi_id,dp47_peristiwa_id)=1)
  OR(sumber_dana_id IS NULL AND retur_peristiwa_id IS NOT NULL AND dp45_versi_id IS NULL AND dp47_peristiwa_id IS NULL)),
 CHECK(total_minor=neto_minor+ppn_minor),CHECK(akun_kas<>akun_kewajiban));

-- Cash attribution is separate from financial DP application. Each receipt's
-- detail pins an order item or an invoice item, including legacy31's integer item.
CREATE TABLE lajur.atribusi_penerimaan47(
 perusahaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,id uuid NOT NULL,
 pesanan_id uuid,pesanan_revisi integer,pesanan_item_id uuid,tagihan_peristiwa_id uuid,tagihan_item_id uuid,
 legacy_faktur31_id uuid,legacy_item31_urutan smallint,
 neto_minor bigint NOT NULL CHECK(neto_minor BETWEEN 0 AND 100000000000000),ppn_minor bigint NOT NULL CHECK(ppn_minor BETWEEN 0 AND 100000000000000),
 total_minor bigint NOT NULL CHECK(total_minor BETWEEN 0 AND 100000000000000),snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,peristiwa_id,id),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.penerimaan_penjualan47(perusahaan_id,peristiwa_id),
 FOREIGN KEY(perusahaan_id,pesanan_id,pesanan_revisi,pesanan_item_id)REFERENCES lajur.item_pemesanan44(perusahaan_id,akar_id,revisi,id),
 FOREIGN KEY(perusahaan_id,tagihan_peristiwa_id,tagihan_item_id)REFERENCES lajur.item_tagihan_barang47(perusahaan_id,peristiwa_id,id),
 FOREIGN KEY(perusahaan_id,legacy_faktur31_id,legacy_item31_urutan)REFERENCES lajur.item_faktur_barang_stok(perusahaan_id,dokumen_id,urutan),
 CHECK((pesanan_id IS NULL AND pesanan_revisi IS NULL AND pesanan_item_id IS NULL)OR(pesanan_id IS NOT NULL AND pesanan_revisi IS NOT NULL AND pesanan_item_id IS NOT NULL)),
 CHECK((tagihan_peristiwa_id IS NULL)=(tagihan_item_id IS NULL)),CHECK((legacy_faktur31_id IS NULL)=(legacy_item31_urutan IS NULL)),
 CHECK(num_nonnulls(pesanan_id,tagihan_peristiwa_id,legacy_faktur31_id)=1),CHECK(total_minor=neto_minor+ppn_minor));
CREATE UNIQUE INDEX atribusi_penerimaan47_order ON lajur.atribusi_penerimaan47(perusahaan_id,peristiwa_id,pesanan_id,pesanan_revisi,pesanan_item_id)WHERE pesanan_id IS NOT NULL;
CREATE UNIQUE INDEX atribusi_penerimaan47_tagihan ON lajur.atribusi_penerimaan47(perusahaan_id,peristiwa_id,tagihan_peristiwa_id,tagihan_item_id)WHERE tagihan_peristiwa_id IS NOT NULL;
CREATE UNIQUE INDEX atribusi_penerimaan47_legacy ON lajur.atribusi_penerimaan47(perusahaan_id,peristiwa_id,legacy_faktur31_id,legacy_item31_urutan)WHERE legacy_faktur31_id IS NOT NULL;

CREATE TABLE lajur.atribusi_pajak_dp47(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,peristiwa_id uuid NOT NULL,sumber_dana_id uuid NOT NULL,
 dp45_versi_id uuid,dp47_peristiwa_id uuid,atribusi_penerimaan_id uuid,
 pesanan_id uuid NOT NULL,pesanan_revisi integer NOT NULL,pesanan_item_id uuid NOT NULL,
 pajak_id uuid,versi_pajak_id uuid,perlakuan_pajak text NOT NULL CHECK(perlakuan_pajak IN('tanpa_pajak','terutang','nol','dibebaskan','tidak_dipungut','bukan_objek','belum_ditetapkan')),
 tanggal_pajak date NOT NULL CHECK(tanggal_pajak BETWEEN DATE'0001-01-01'AND DATE'9999-12-31'),
 neto_minor bigint NOT NULL CHECK(neto_minor BETWEEN 0 AND 100000000000000),dpp_minor bigint NOT NULL CHECK(dpp_minor BETWEEN 0 AND 100000000000000),
 ppn_minor bigint NOT NULL CHECK(ppn_minor BETWEEN 0 AND 100000000000000),total_minor bigint NOT NULL CHECK(total_minor BETWEEN 0 AND 100000000000000),
 akun_ppn text,akun_uang_muka text NOT NULL,akun_clearing_ppn text,
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,peristiwa_id,sumber_dana_id,pesanan_id,pesanan_revisi,pesanan_item_id),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.peristiwa_penjualan47(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,sumber_dana_id)REFERENCES lajur.sumber_dana47(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,dp45_versi_id)REFERENCES lajur.versi_dp_pemesanan45(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,dp47_peristiwa_id)REFERENCES lajur.penerimaan_penjualan47(perusahaan_id,peristiwa_id),
 FOREIGN KEY(perusahaan_id,dp47_peristiwa_id,atribusi_penerimaan_id)REFERENCES lajur.atribusi_penerimaan47(perusahaan_id,peristiwa_id,id),
 FOREIGN KEY(perusahaan_id,pesanan_id,pesanan_revisi,pesanan_item_id)REFERENCES lajur.item_pemesanan44(perusahaan_id,akar_id,revisi,id),
 FOREIGN KEY(perusahaan_id,pajak_id,versi_pajak_id)REFERENCES lajur.versi_pajak(perusahaan_id,pajak_id,id),
 FOREIGN KEY(perusahaan_id,akun_ppn)REFERENCES lajur.rekening(perusahaan_id,kode),FOREIGN KEY(perusahaan_id,akun_uang_muka)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_clearing_ppn)REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(num_nonnulls(dp45_versi_id,dp47_peristiwa_id)=1),CHECK((dp47_peristiwa_id IS NULL)=(atribusi_penerimaan_id IS NULL)),
 CHECK((pajak_id IS NULL)=(versi_pajak_id IS NULL)),CHECK((perlakuan_pajak='tanpa_pajak')=(versi_pajak_id IS NULL)),
 CHECK(ppn_minor=0 OR akun_ppn IS NOT NULL),CHECK(total_minor=neto_minor+ppn_minor));
-- Financial application is pinned per paid item, independently of DP tax
-- attribution/coverage. Legacy45 unknown item attribution is not inferred here.
CREATE TABLE lajur.atribusi_alokasi_dp47(
 perusahaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,id uuid NOT NULL,
 tagihan_peristiwa_id uuid,tagihan_item_id uuid,legacy_faktur31_id uuid,legacy_item31_urutan smallint,
 pesanan_id uuid,pesanan_revisi integer,pesanan_item_id uuid,atribusi_pajak_dp_id uuid,
 neto_minor bigint NOT NULL CHECK(neto_minor BETWEEN 0 AND 100000000000000),ppn_minor bigint NOT NULL CHECK(ppn_minor BETWEEN 0 AND 100000000000000),
 total_minor bigint NOT NULL CHECK(total_minor BETWEEN 0 AND 100000000000000),snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,peristiwa_id,id),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.alokasi_dp_penjualan47(perusahaan_id,peristiwa_id),
 FOREIGN KEY(perusahaan_id,tagihan_peristiwa_id,tagihan_item_id)REFERENCES lajur.item_tagihan_barang47(perusahaan_id,peristiwa_id,id),
 FOREIGN KEY(perusahaan_id,legacy_faktur31_id,legacy_item31_urutan)REFERENCES lajur.item_faktur_barang_stok(perusahaan_id,dokumen_id,urutan),
 FOREIGN KEY(perusahaan_id,pesanan_id,pesanan_revisi,pesanan_item_id)REFERENCES lajur.item_pemesanan44(perusahaan_id,akar_id,revisi,id),
 FOREIGN KEY(perusahaan_id,atribusi_pajak_dp_id)REFERENCES lajur.atribusi_pajak_dp47(perusahaan_id,id),
 CHECK((tagihan_peristiwa_id IS NULL)=(tagihan_item_id IS NULL)),CHECK((legacy_faktur31_id IS NULL)=(legacy_item31_urutan IS NULL)),
 CHECK(num_nonnulls(tagihan_peristiwa_id,legacy_faktur31_id)=1),
 CHECK((pesanan_id IS NULL AND pesanan_revisi IS NULL AND pesanan_item_id IS NULL)OR(pesanan_id IS NOT NULL AND pesanan_revisi IS NOT NULL AND pesanan_item_id IS NOT NULL)),
 CHECK(total_minor=neto_minor+ppn_minor));
CREATE UNIQUE INDEX atribusi_alokasi_dp47_tagihan ON lajur.atribusi_alokasi_dp47(perusahaan_id,peristiwa_id,tagihan_peristiwa_id,tagihan_item_id)WHERE tagihan_peristiwa_id IS NOT NULL;
CREATE UNIQUE INDEX atribusi_alokasi_dp47_legacy ON lajur.atribusi_alokasi_dp47(perusahaan_id,peristiwa_id,legacy_faktur31_id,legacy_item31_urutan)WHERE legacy_faktur31_id IS NOT NULL;

-- A Pengiriman46 sidecar inherits its immutable source actor/request/date.
-- No artificial sales event or second shipment number is introduced. Proof51
-- must tie the sidecar to the same valid source transaction, never a later preview.
CREATE TABLE lajur.cakupan_pajak_penyerahan47(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,peristiwa_id uuid,atribusi_pajak_dp_id uuid NOT NULL,
 sumber_penyerahan_id uuid NOT NULL,pengiriman46_versi_id uuid,tagihan_peristiwa_id uuid,tagihan_item_id uuid,
 neto_minor bigint NOT NULL CHECK(neto_minor BETWEEN 0 AND 100000000000000),ppn_minor bigint NOT NULL CHECK(ppn_minor BETWEEN 0 AND 100000000000000),
 total_minor bigint NOT NULL CHECK(total_minor BETWEEN 0 AND 100000000000000),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,peristiwa_id,atribusi_pajak_dp_id,sumber_penyerahan_id),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.peristiwa_penjualan47(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,atribusi_pajak_dp_id)REFERENCES lajur.atribusi_pajak_dp47(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,sumber_penyerahan_id)REFERENCES lajur.sumber_penyerahan47(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pengiriman46_versi_id)REFERENCES lajur.versi_pengiriman46(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,tagihan_peristiwa_id,tagihan_item_id)REFERENCES lajur.item_tagihan_barang47(perusahaan_id,peristiwa_id,id),
 CHECK(num_nonnulls(pengiriman46_versi_id,tagihan_peristiwa_id)=1),CHECK((tagihan_peristiwa_id IS NULL)=(tagihan_item_id IS NULL)),
 CHECK(peristiwa_id IS NOT NULL OR pengiriman46_versi_id IS NOT NULL),
 CHECK(tagihan_peristiwa_id IS NULL OR(peristiwa_id IS NOT NULL AND peristiwa_id=tagihan_peristiwa_id)),
 CHECK(total_minor=neto_minor+ppn_minor));
CREATE UNIQUE INDEX cakupan_pajak_penyerahan47_sj ON lajur.cakupan_pajak_penyerahan47(perusahaan_id,pengiriman46_versi_id,atribusi_pajak_dp_id)WHERE pengiriman46_versi_id IS NOT NULL;
CREATE INDEX cakupan_pajak_penyerahan47_dp ON lajur.cakupan_pajak_penyerahan47(perusahaan_id,atribusi_pajak_dp_id,peristiwa_id);

-- Physical ordinals are facts only when goods actually move. Monetary-only
-- corrections retain their physical lineage instead of manufacturing movements.
CREATE TABLE lajur.gerakan_penjualan47(
 perusahaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,kaki text NOT NULL CHECK(kaki IN('keluar','balik','retur','retur_balik')),
 ordinal bigint NOT NULL CHECK(ordinal>0),asal_dokumen_biaya_id uuid,
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,peristiwa_id,kaki),UNIQUE(perusahaan_id,ordinal),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.peristiwa_penjualan47(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_dokumen_biaya_id)REFERENCES lajur.dokumen_biaya_stok(perusahaan_id,id),
 CHECK((kaki IN('balik','retur_balik'))=(asal_dokumen_biaya_id IS NOT NULL)));
CREATE TABLE lajur.reservasi_penjualan47(
 perusahaan_id uuid NOT NULL,permintaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,kaki text NOT NULL,
 PRIMARY KEY(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,peristiwa_id,kaki),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.peristiwa_penjualan47(perusahaan_id,id),
 CHECK(kaki~'^[a-z][a-z0-9_]{0,31}$'));

-- A refund consumes one named credit/advance item; a different item's credit
-- cannot silently fund it, even when the customer/header total is sufficient.
CREATE TABLE lajur.atribusi_refund_penjualan47(
 perusahaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,id uuid NOT NULL,
 retur_peristiwa_id uuid,retur_item_id uuid,atribusi_pajak_dp_id uuid,legacy_dp45_versi_id uuid,
 neto_minor bigint NOT NULL CHECK(neto_minor BETWEEN 0 AND 100000000000000),
 ppn_minor bigint NOT NULL CHECK(ppn_minor BETWEEN 0 AND 100000000000000),
 bruto_tercakup_minor bigint NOT NULL CHECK(bruto_tercakup_minor>=0 AND bruto_tercakup_minor<=total_minor),
 ppn_tercakup_minor bigint NOT NULL CHECK(ppn_tercakup_minor>=0 AND ppn_tercakup_minor<=ppn_minor AND ppn_tercakup_minor<=bruto_tercakup_minor),
 total_minor bigint NOT NULL CHECK(total_minor>0 AND total_minor<=100000000000000),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,peristiwa_id,id),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.refund_penjualan47(perusahaan_id,peristiwa_id),
 FOREIGN KEY(perusahaan_id,retur_peristiwa_id,retur_item_id)REFERENCES lajur.item_retur_penjualan47(perusahaan_id,peristiwa_id,id),
 FOREIGN KEY(perusahaan_id,atribusi_pajak_dp_id)REFERENCES lajur.atribusi_pajak_dp47(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,legacy_dp45_versi_id)REFERENCES lajur.versi_dp_pemesanan45(perusahaan_id,id),
 CHECK((retur_peristiwa_id IS NULL)=(retur_item_id IS NULL)),
 CHECK(num_nonnulls(retur_peristiwa_id,atribusi_pajak_dp_id,legacy_dp45_versi_id)=1),
 CHECK(total_minor=neto_minor+ppn_minor));
CREATE UNIQUE INDEX atribusi_refund47_retur ON lajur.atribusi_refund_penjualan47(perusahaan_id,peristiwa_id,retur_peristiwa_id,retur_item_id)WHERE retur_peristiwa_id IS NOT NULL;
CREATE UNIQUE INDEX atribusi_refund47_pajak_dp ON lajur.atribusi_refund_penjualan47(perusahaan_id,peristiwa_id,atribusi_pajak_dp_id)WHERE atribusi_pajak_dp_id IS NOT NULL;
CREATE UNIQUE INDEX atribusi_refund47_legacy ON lajur.atribusi_refund_penjualan47(perusahaan_id,peristiwa_id,legacy_dp45_versi_id)WHERE legacy_dp45_versi_id IS NOT NULL;
CREATE INDEX atribusi_refund47_kredit_sumber ON lajur.atribusi_refund_penjualan47(perusahaan_id,retur_peristiwa_id,retur_item_id,peristiwa_id)WHERE retur_peristiwa_id IS NOT NULL;

-- The same covered DP portion cannot settle one shipment's invoice and also
-- fund a refund. Usage is typed to an allocation/refund item, never a JSON-only
-- VAT pool shared silently across shipments.
CREATE TABLE lajur.pemakaian_cakupan_dp47(
 perusahaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,id uuid NOT NULL,cakupan_id uuid NOT NULL,
 alokasi_atribusi_id uuid,refund_atribusi_id uuid,
 neto_minor bigint NOT NULL CHECK(neto_minor BETWEEN 0 AND 100000000000000),
 ppn_minor bigint NOT NULL CHECK(ppn_minor BETWEEN 0 AND 100000000000000),
 total_minor bigint NOT NULL CHECK(total_minor>0 AND total_minor<=100000000000000),
 snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 PRIMARY KEY(perusahaan_id,peristiwa_id,id),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.peristiwa_penjualan47(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,cakupan_id)REFERENCES lajur.cakupan_pajak_penyerahan47(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,peristiwa_id,alokasi_atribusi_id)REFERENCES lajur.atribusi_alokasi_dp47(perusahaan_id,peristiwa_id,id),
 FOREIGN KEY(perusahaan_id,peristiwa_id,refund_atribusi_id)REFERENCES lajur.atribusi_refund_penjualan47(perusahaan_id,peristiwa_id,id),
 CHECK(num_nonnulls(alokasi_atribusi_id,refund_atribusi_id)=1),CHECK(total_minor=neto_minor+ppn_minor));
CREATE UNIQUE INDEX pemakaian_cakupan47_alokasi ON lajur.pemakaian_cakupan_dp47(perusahaan_id,peristiwa_id,cakupan_id,alokasi_atribusi_id)WHERE alokasi_atribusi_id IS NOT NULL;
CREATE UNIQUE INDEX pemakaian_cakupan47_refund ON lajur.pemakaian_cakupan_dp47(perusahaan_id,peristiwa_id,cakupan_id,refund_atribusi_id)WHERE refund_atribusi_id IS NOT NULL;
CREATE INDEX pemakaian_cakupan47_sumber ON lajur.pemakaian_cakupan_dp47(perusahaan_id,cakupan_id,peristiwa_id);

-- Typed composition records the children created by the same one-Save invoice
-- operation. Historical versions include those children, never unrelated later
-- payments. This relation does not itself post or allocate anything.
CREATE TABLE lajur.komposisi_penjualan47(
 perusahaan_id uuid NOT NULL,induk_id uuid NOT NULL,anak_id uuid NOT NULL,
 jenis_induk text NOT NULL DEFAULT'tagihan'CHECK(jenis_induk='tagihan'),
 jenis_anak text NOT NULL DEFAULT'alokasi'CHECK(jenis_anak='alokasi'),
 urutan integer NOT NULL CHECK(urutan BETWEEN 1 AND 40),
 PRIMARY KEY(perusahaan_id,anak_id),UNIQUE(perusahaan_id,induk_id,urutan),
 FOREIGN KEY(perusahaan_id,induk_id,jenis_induk)REFERENCES lajur.peristiwa_penjualan47(perusahaan_id,id,jenis),
 FOREIGN KEY(perusahaan_id,anak_id,jenis_anak)REFERENCES lajur.peristiwa_penjualan47(perusahaan_id,id,jenis),CHECK(induk_id<>anak_id));

-- Exact schema47 membership of this list is pinned by the package startup gate.
DO $scope47$ DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['nomor_penjualan47','akar_penjualan47','peristiwa_penjualan47','kaki_jurnal_penjualan47',
 'tagihan_barang47','item_tagihan_barang47','sasaran_piutang47','penerimaan_penjualan47','sumber_dana47','sumber_penyerahan47',
 'alokasi_dp_penjualan47','retur_penjualan47','item_retur_penjualan47','refund_penjualan47','atribusi_penerimaan47','atribusi_pajak_dp47','atribusi_alokasi_dp47','cakupan_pajak_penyerahan47','gerakan_penjualan47','reservasi_penjualan47','atribusi_refund_penjualan47','pemakaian_cakupan_dp47','komposisi_penjualan47']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor',n);
  IF n<>'nomor_penjualan47'THEN
   EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
   EXECUTE format('GRANT SELECT ON lajur.%I TO lajur_pilot_a,lajur_pilot_b',n);
  END IF;
 END LOOP;
END $scope47$;

-- Private numbering adapter: preview never calls it. Issuance rolls back with
-- its owning event; the final proof checks root kind/year/counter/number.
CREATE FUNCTION lajur._nomor_penjualan47(p_t uuid,p_jenis text,p_tanggal date)
RETURNS TABLE(tahun integer,urutan bigint,nomor text)LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE tenant uuid;seq bigint;yr integer;prefix text;BEGIN
 SELECT perusahaan_id INTO STRICT tenant FROM lajur._konteks_pemesanan44();
 IF tenant IS DISTINCT FROM p_t OR p_tanggal IS NULL OR p_tanggal NOT BETWEEN DATE'0001-01-01'AND DATE'9999-12-31'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Perusahaan atau tanggal nomor Penjualan tidak sah';END IF;
 prefix:=CASE p_jenis WHEN'tagihan'THEN'TB'WHEN'penerimaan'THEN'TPB'WHEN'uang_muka'THEN'DPB'WHEN'alokasi'THEN'ADP'WHEN'retur'THEN'RPB'WHEN'refund'THEN'RFP'END;
 IF prefix IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jenis nomor Penjualan tidak sah';END IF;
 yr:=extract(year FROM p_tanggal)::integer;
 INSERT INTO lajur.nomor_penjualan47 AS c VALUES(p_t,p_jenis,yr,1)ON CONFLICT ON CONSTRAINT nomor_penjualan47_pkey DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO seq;
 RETURN QUERY SELECT yr,seq,prefix||'-'||lpad(yr::text,4,'0')||'-'||lpad(seq::text,greatest(6,length(seq::text)),'0');
END $$;
REVOKE ALL ON FUNCTION lajur._nomor_penjualan47(uuid,text,date)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
CREATE FUNCTION lajur.registri_penjualan47()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0047_penjualan_fondasi'
$$;
REVOKE ALL ON FUNCTION lajur.registri_penjualan47()FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.registri_penjualan47()TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;

-- Private integration adapters. Domain writers own business meaning; these
-- helpers share the existing request locks and canonical posting/reversal core.
CREATE FUNCTION lajur._kunci_pesanan47(t uuid,p_ids uuid[])RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE id_order uuid;tenant uuid;BEGIN
 SELECT perusahaan_id INTO STRICT tenant FROM lajur._konteks_pemesanan44();
 IF tenant IS DISTINCT FROM t OR p_ids IS NULL OR array_position(p_ids,NULL)IS NOT NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas perusahaan atau pesanan tidak sah';END IF;
 -- This namespace and order precede all nonce and stock-document locks in45/46.
 FOR id_order IN SELECT DISTINCT x FROM unnest(p_ids)x ORDER BY x LOOP
  PERFORM pg_advisory_xact_lock(hashtextextended('lajur/pemesanan44/'||t::text||id_order::text,0));
 END LOOP;
END $$;
CREATE FUNCTION lajur._kunci_daftar_penjualan47(t uuid,p_keys uuid[])RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE tenant uuid;h integer;BEGIN
 SELECT perusahaan_id INTO STRICT tenant FROM lajur._konteks_pemesanan44();
 IF tenant IS DISTINCT FROM t OR p_keys IS NULL OR cardinality(p_keys)NOT BETWEEN 1 AND 500 OR array_position(p_keys,NULL)IS NOT NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci gabungan Penjualan tidak sah';END IF;
 -- Shared7146071 namespace, sorted across ALL parent/child requests at once.
 -- Do not call legacy validation here: after waiting an exact replay may already
 -- have committed, and must return its authorized receipt before validation.
 FOR h IN SELECT DISTINCT hashtext(t::text||'/'||x::text)n FROM unnest(p_keys)x ORDER BY n LOOP
  IF EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND objsubid=2 AND classid IN(7146072,7146081,7146101))
  AND NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted AND objsubid=2 AND classid=7146071
   AND objid=((h::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci seluruh permintaan harus diambil sebelum dokumen';END IF;
 END LOOP;
 FOR h IN SELECT DISTINCT hashtext(t::text||'/'||x::text)n FROM unnest(p_keys)x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146071,h);
 END LOOP;
END $$;
CREATE FUNCTION lajur._kunci_penjualan47(t uuid,p_key uuid,p_kaki text)RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur/penjualan47/'||t::text||'/'||p_key::text||'/'||p_kaki)::uuid
$$;
CREATE FUNCTION lajur._kunci_operasi_penjualan47(t uuid,p_key uuid,p_kaki text[])RETURNS jsonb
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE tenant uuid;k text;child uuid;keys uuid[];result jsonb;h integer;BEGIN
 SELECT perusahaan_id INTO STRICT tenant FROM lajur._konteks_pemesanan44();
 IF tenant IS DISTINCT FROM t OR p_key IS NULL OR p_kaki IS NULL OR array_position(p_kaki,NULL)IS NOT NULL
 OR cardinality(p_kaki)>160 OR cardinality(p_kaki)<>(SELECT count(DISTINCT x)FROM unnest(p_kaki)x) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan Penjualan tidak sah';END IF;
 keys:=ARRAY[p_key];result:=jsonb_build_object('induk',p_key);
 FOREACH k IN ARRAY p_kaki LOOP
  IF k!~'^[a-z][a-z0-9_]{0,31}$'OR k='induk'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kaki permintaan Penjualan tidak sah';END IF;
  child:=lajur._kunci_penjualan47(t,p_key,k);keys:=array_append(keys,child);
  result:=result||jsonb_build_object(k,child);
 END LOOP;
 IF cardinality(keys)<>(SELECT count(DISTINCT x)FROM unnest(keys)x)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci permintaan Penjualan bertabrakan';END IF;
 -- Compound invoice+DP operations prelock their complete nonce set using
 -- the same helper before any document/stock lock. Replay is checked after wait.
 PERFORM lajur._kunci_daftar_penjualan47(t,keys);
 RETURN result;
END $$;
CREATE FUNCTION lajur._validasi_kunci_penjualan47(t uuid,p_map jsonb)RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE keys uuid[];tenant uuid;BEGIN
 SELECT perusahaan_id INTO STRICT tenant FROM lajur._konteks_pemesanan44();
 IF tenant IS DISTINCT FROM t OR jsonb_typeof(p_map)IS DISTINCT FROM'object'OR NOT(p_map?'induk')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci permintaan Penjualan tidak lengkap';END IF;
 SELECT array_agg(value::uuid ORDER BY value)INTO keys FROM jsonb_each_text(p_map);
 PERFORM lajur.validasi_request_stok26(t,keys);
 IF EXISTS(SELECT FROM lajur.jurnal WHERE perusahaan_id=t AND permintaan_id=ANY(keys))
 OR EXISTS(SELECT FROM lajur.peristiwa_penjualan47 WHERE perusahaan_id=t AND permintaan_id=ANY(keys))
 OR EXISTS(SELECT FROM lajur.kaki_jurnal_penjualan47 WHERE perusahaan_id=t AND permintaan_id=ANY(keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah dipakai; periksa hasil permintaan yang sama sebelum mencoba lagi';END IF;
END $$;
CREATE FUNCTION lajur._kunci_akar_penjualan47(t uuid,p_ids uuid[])RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE id_root uuid;tenant uuid;BEGIN
 SELECT perusahaan_id INTO STRICT tenant FROM lajur._konteks_pemesanan44();
 IF tenant IS DISTINCT FROM t OR p_ids IS NULL OR array_position(p_ids,NULL)IS NOT NULL THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas dokumen Penjualan tidak sah';END IF;
 FOR id_root IN SELECT DISTINCT x FROM unnest(p_ids)x ORDER BY x LOOP
  PERFORM pg_advisory_xact_lock(7146101,hashtext(t::text||'/'||id_root::text));
 END LOOP;
END $$;
CREATE FUNCTION lajur._baris_penjualan47(p_baris jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE r jsonb;dr numeric;cr numeric;result jsonb;BEGIN
 IF jsonb_typeof(p_baris)IS DISTINCT FROM'array'OR jsonb_array_length(p_baris)>320 THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti jurnal Penjualan tidak lengkap';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(p_baris)LOOP
  IF jsonb_typeof(r)IS DISTINCT FROM'object'OR NOT(r?&ARRAY['akun','debit','kredit'])
  OR r-ARRAY['akun','debit','kredit','nama']::text[]<>'{}'::jsonb
  OR jsonb_typeof(r->'akun')IS DISTINCT FROM'string'OR length(btrim(r->>'akun'))NOT BETWEEN 1 AND 24
  OR(r->>'akun')IS DISTINCT FROM btrim(r->>'akun')OR(r->>'akun')~'[[:cntrl:]]'
  OR jsonb_typeof(r->'debit')IS DISTINCT FROM'number'OR jsonb_typeof(r->'kredit')IS DISTINCT FROM'number'THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bentuk baris jurnal Penjualan tidak sah';END IF;
  dr:=(r->>'debit')::numeric;cr:=(r->>'kredit')::numeric;
  IF dr<>trunc(dr)OR cr<>trunc(cr)OR dr<0 OR cr<0 OR dr>100000000000000 OR cr>100000000000000 OR(dr>0 AND cr>0)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nilai baris jurnal Penjualan tidak sah';END IF;
 END LOOP;
 WITH amounts AS(SELECT value->>'akun'akun,sum((value->>'debit')::numeric-(value->>'kredit')::numeric)nilai
  FROM jsonb_array_elements(p_baris)GROUP BY value->>'akun')
 SELECT coalesce(jsonb_agg(jsonb_build_object('akun',akun,'debit',greatest(nilai,0),'kredit',greatest(-nilai,0))ORDER BY akun),'[]'::jsonb)
 INTO result FROM amounts WHERE nilai<>0;
 IF jsonb_array_length(result)>50 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Dampak transaksi memakai lebih dari 50 akun pada satu jurnal. Periksa pemetaan akun sebelum Simpan';END IF;
 IF(SELECT coalesce(sum((value->>'debit')::numeric-(value->>'kredit')::numeric),0)FROM jsonb_array_elements(result))<>0
 OR(SELECT coalesce(sum((value->>'debit')::numeric),0)FROM jsonb_array_elements(result))>100000000000000 THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal Penjualan tidak seimbang atau melebihi batas';END IF;
 RETURN result;
END $$;
CREATE FUNCTION lajur._posting_kaki_penjualan47(t uuid,p_event uuid,p_kaki text,p_day date,p_baris jsonb,p_key uuid,p_asal uuid DEFAULT NULL)RETURNS uuid
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE tenant uuid;actor uuid;role_id oid;e lajur.peristiwa_penjualan47%ROWTYPE;lines jsonb;inverse jsonb;j uuid;nom text;BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT tenant,actor,role_id FROM lajur._konteks_pemesanan44();
 SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id)=(t,p_event);
 IF tenant IS DISTINCT FROM t OR(e.pengguna_id,e.prinsipal,e.prinsipal_oid)IS DISTINCT FROM(actor,session_user::name,role_id)
 OR p_kaki IS NULL OR p_kaki!~'^[a-z][a-z0-9_]{0,31}$'OR p_key IS NULL OR p_day IS DISTINCT FROM e.tanggal THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Aktor, tanggal atau kaki jurnal Penjualan tidak sesuai peristiwa';END IF;
 lines:=lajur._baris_penjualan47(p_baris);
 IF lines='[]'::jsonb THEN
  IF p_asal IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal sumber tidak dapat dibalik dengan jurnal nol';END IF;
  RETURN NULL;
 END IF;
 SELECT nomor INTO STRICT nom FROM lajur.akar_penjualan47 WHERE(perusahaan_id,id)=(t,e.akar_id);
 IF p_asal IS NOT NULL THEN
  SELECT lajur._baris_penjualan47(jsonb_agg(jsonb_build_object('akun',akun,'debit',kredit,'kredit',debit)ORDER BY urutan))
   INTO inverse FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,p_asal);
  IF inverse IS DISTINCT FROM lines THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik Penjualan tidak sesuai jurnal asal';END IF;
  j:=lajur.balik_jurnal_berjejak(p_asal,gen_random_uuid(),p_key,p_day,'Koreksi/Hapus Penjualan · '||nom);
 ELSE
  j:=gen_random_uuid();INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
   VALUES(j,t,actor,'Penjualan · '||nom,lines);
  j:=lajur.posting_draf(j,1,p_day,p_key);
 END IF;
 INSERT INTO lajur.kaki_jurnal_penjualan47(perusahaan_id,peristiwa_id,kaki,permintaan_id,jurnal_id,asal_jurnal_id)
 VALUES(t,p_event,p_kaki,p_key,j,p_asal);
 RETURN j;
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_pesanan47(uuid,uuid[]),lajur._kunci_daftar_penjualan47(uuid,uuid[]),lajur._kunci_penjualan47(uuid,uuid,text),
 lajur._kunci_operasi_penjualan47(uuid,uuid,text[]),lajur._validasi_kunci_penjualan47(uuid,jsonb),lajur._kunci_akar_penjualan47(uuid,uuid[]),
 lajur._baris_penjualan47(jsonb),lajur._posting_kaki_penjualan47(uuid,uuid,text,date,jsonb,uuid,uuid)
 FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Stable identity for the one legacy31 item. This never invents a payment
-- attribution; it only names the same item for corrections and bounded reads.
CREATE FUNCTION lajur._item_lama_penjualan47(t uuid,p_doc uuid,p_item integer)RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur/item31/'||t::text||'/'||p_doc::text||'/'||p_item::text)::uuid
$$;
REVOKE ALL ON FUNCTION lajur._item_lama_penjualan47(uuid,uuid,integer)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
CREATE INDEX penerimaan_penjualan47_sasaran ON lajur.penerimaan_penjualan47(perusahaan_id,sasaran_piutang_id,peristiwa_id)WHERE sasaran_piutang_id IS NOT NULL;
CREATE INDEX retur_penjualan47_sasaran ON lajur.retur_penjualan47(perusahaan_id,sasaran_piutang_id,peristiwa_id)WHERE sasaran_piutang_id IS NOT NULL;
CREATE INDEX refund_penjualan47_retur ON lajur.refund_penjualan47(perusahaan_id,retur_peristiwa_id,peristiwa_id)WHERE retur_peristiwa_id IS NOT NULL;

CREATE FUNCTION lajur._reservasi_penjualan47(t uuid,p_event uuid,p_map jsonb)RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;r record;tenant uuid;actor uuid;role_id oid;BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT tenant,actor,role_id FROM lajur._konteks_pemesanan44();
 SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id)=(t,p_event);
 IF tenant IS DISTINCT FROM t OR(e.pengguna_id,e.prinsipal,e.prinsipal_oid)IS DISTINCT FROM(actor,session_user::name,role_id)
 OR jsonb_typeof(p_map)IS DISTINCT FROM'object'OR(p_map->>'induk')::uuid IS DISTINCT FROM e.permintaan_id THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Reservasi permintaan Penjualan tidak sesuai peristiwa';END IF;
 FOR r IN SELECT key,value FROM jsonb_each_text(p_map)LOOP
  IF r.key!~'^[a-z][a-z0-9_]{0,31}$'OR(r.key<>'induk'AND r.value::uuid IS DISTINCT FROM lajur._kunci_penjualan47(t,e.permintaan_id,r.key))THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kunci anak Penjualan tidak sesuai induknya';END IF;
  INSERT INTO lajur.reservasi_penjualan47 VALUES(t,r.value::uuid,p_event,r.key);
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur._reservasi_penjualan47(uuid,uuid,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;

-- Exact rupiah-input -> integer sen. Do not pass scaled JSON numeric text such
-- as1520.0 directly to bigint, or round fractional sen into a valid posting.
CREATE FUNCTION lajur._minor_uang_penjualan47(p text)RETURNS bigint
LANGUAGE plpgsql IMMUTABLE STRICT SET search_path=pg_catalog AS $$
DECLARE n numeric;BEGIN
 IF p!~'^[0-9]{1,16}([.][0-9]{1,2})?$'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nominal harus berupa rupiah dengan maksimal dua desimal';END IF;
 n:=p::numeric*100;
 IF n<>trunc(n)OR n<0 OR n>100000000000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nominal harus tepat dalam satuan sen dan dalam batas jurnal';END IF;
 RETURN n::bigint;
END $$;
REVOKE ALL ON FUNCTION lajur._minor_uang_penjualan47(text)FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor;
