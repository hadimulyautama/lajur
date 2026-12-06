-- Delivered goods with control and an unconditional right to payment on the same
-- date. Not dispatch, tax, invoicing, DP allocation or a second posting engine.
CREATE TABLE lajur.nomor_pengiriman46(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),
 terakhir bigint NOT NULL CHECK(terakhir>0),PRIMARY KEY(perusahaan_id,tahun));
CREATE TABLE lajur.pengiriman46(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,pesanan_id uuid NOT NULL,sumber_id uuid NOT NULL,item_id uuid NOT NULL,gudang_id uuid NOT NULL,
 tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),urutan bigint NOT NULL CHECK(urutan>0),nomor text NOT NULL,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,tahun,urutan),UNIQUE(perusahaan_id,nomor),
 FOREIGN KEY(perusahaan_id,pesanan_id)REFERENCES lajur.pemesanan44(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,sumber_id)REFERENCES lajur.versi_pemesanan44(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,gudang_id)REFERENCES lajur.gudang(perusahaan_id,id));
CREATE TABLE lajur.versi_pengiriman46(
 perusahaan_id uuid NOT NULL,akar_id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi>0),id uuid NOT NULL,asal_id uuid,
 pesanan_id uuid NOT NULL,sumber_id uuid NOT NULL,basis_order integer NOT NULL CHECK(basis_order>0),item_id uuid NOT NULL,gudang_id uuid NOT NULL,produk_id uuid NOT NULL,
 tanggal date NOT NULL CHECK(tanggal BETWEEN '0001-01-01'::date AND '9999-12-31'::date),jatuh_tempo date NOT NULL CHECK(jatuh_tempo>=tanggal AND jatuh_tempo<='9999-12-31'::date),
 aksi text NOT NULL CHECK(aksi IN('buat','ubah','hapus')),satuan text NOT NULL,rasio_satuan numeric NOT NULL CHECK(rasio_satuan>0),rasio_dasar numeric NOT NULL CHECK(rasio_dasar>0),
 jumlah numeric NOT NULL CHECK(jumlah>=0 AND jumlah<=1000000000 AND scale(jumlah)<=6),jumlah_dasar numeric NOT NULL CHECK(jumlah_dasar>=0 AND jumlah_dasar<=1000000000 AND scale(jumlah_dasar)<=6),
 nilai bigint NOT NULL CHECK(nilai BETWEEN 0 AND 100000000000000),hpp bigint NOT NULL CHECK(hpp BETWEEN 0 AND 100000000000000),referensi text NOT NULL CHECK(length(referensi)<=160 AND referensi=btrim(referensi)),
 akun_belum_tagih text NOT NULL,akun_pendapatan text NOT NULL,akun_persediaan text NOT NULL,akun_hpp text NOT NULL,
 ordinal_keluar bigint CHECK(ordinal_keluar>0),ordinal_balik bigint CHECK(ordinal_balik>0),jurnal_id uuid,pembalik_id uuid,
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,akar_id,revisi),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,asal_id),
 UNIQUE(perusahaan_id,jurnal_id),UNIQUE(perusahaan_id,pembalik_id),UNIQUE(perusahaan_id,ordinal_keluar),UNIQUE(perusahaan_id,ordinal_balik),
 FOREIGN KEY(perusahaan_id,akar_id)REFERENCES lajur.pengiriman46(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.versi_pengiriman46(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,sumber_id)REFERENCES lajur.versi_pemesanan44(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pesanan_id,basis_order,item_id)REFERENCES lajur.item_pemesanan44(perusahaan_id,akar_id,revisi,id),
 FOREIGN KEY(perusahaan_id,gudang_id)REFERENCES lajur.gudang(perusahaan_id,id),FOREIGN KEY(perusahaan_id,produk_id)REFERENCES lajur.produk(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,satuan)REFERENCES lajur.satuan(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_belum_tagih)REFERENCES lajur.rekening(perusahaan_id,kode),FOREIGN KEY(perusahaan_id,akun_pendapatan)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_persediaan)REFERENCES lajur.rekening(perusahaan_id,kode),FOREIGN KEY(perusahaan_id,akun_hpp)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),FOREIGN KEY(pembalik_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK((aksi='buat')=(revisi=1)),CHECK((aksi='buat')=(asal_id IS NULL)),CHECK((aksi='buat')=(ordinal_balik IS NULL)),CHECK((aksi='buat')=(pembalik_id IS NULL)),
 CHECK((aksi='hapus')=(ordinal_keluar IS NULL)),CHECK((aksi='hapus')=(jurnal_id IS NULL)),
 CHECK((aksi='hapus' AND jumlah=0 AND jumlah_dasar=0 AND nilai=0 AND hpp=0)OR(aksi<>'hapus'AND jumlah>0 AND jumlah_dasar>0 AND nilai>0)),
 CHECK(ordinal_keluar IS DISTINCT FROM ordinal_balik),CHECK(jurnal_id IS DISTINCT FROM pembalik_id),CHECK(ordinal_balik IS NULL OR ordinal_keluar IS NULL OR ordinal_keluar=ordinal_balik+1));
CREATE INDEX pengiriman_pesanan46 ON lajur.versi_pengiriman46(perusahaan_id,pesanan_id,item_id,akar_id,revisi DESC);
CREATE TABLE lajur.reservasi_pengiriman46(
 perusahaan_id uuid NOT NULL,permintaan_id uuid NOT NULL,peristiwa_id uuid NOT NULL,kaki text NOT NULL CHECK(kaki IN('induk','catat','balik','ganti')),jurnal_id uuid,
 PRIMARY KEY(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,peristiwa_id,kaki),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.versi_pengiriman46(perusahaan_id,id),FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK((kaki='induk')=(jurnal_id IS NULL)));
DO $scope$ DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['nomor_pengiriman46','pengiriman46','versi_pengiriman46','reservasi_pengiriman46']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor',n);
 END LOOP;
 FOREACH n IN ARRAY ARRAY['pengiriman46','versi_pengiriman46','reservasi_pengiriman46']LOOP
  EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  EXECUTE format('GRANT SELECT ON lajur.%I TO lajur_pilot_a,lajur_pilot_b',n);
 END LOOP;
END $scope$;

CREATE FUNCTION lajur._isian_pengiriman46(p jsonb)RETURNS jsonb LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE k text;d date;e date;q numeric;g uuid;i uuid;
BEGIN
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['tanggal','jatuh_tempo','gudang','item','jumlah','akun_belum_tagih','akun_pendapatan','referensi','serah_terima'])
 OR p-ARRAY['tanggal','jatuh_tempo','gudang','item','jumlah','akun_belum_tagih','akun_pendapatan','referensi','serah_terima']::text[]<>'{}'::jsonb OR octet_length(p::text)>4096 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa kelengkapan isian Pengiriman';END IF;
 FOREACH k IN ARRAY ARRAY['tanggal','jatuh_tempo','gudang','item','jumlah','akun_belum_tagih','akun_pendapatan','referensi','serah_terima']LOOP
  IF jsonb_typeof(p->k)IS DISTINCT FROM'string'OR(p->>k)~'[[:cntrl:]]'OR(p->>k)~U&'[\007F-\009F]'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom Pengiriman harus berupa teks sah';END IF;
 END LOOP;
 IF p->>'serah_terima'<>'ya'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengiriman ini hanya untuk barang yang sudah diterima pelanggan, kendali telah berpindah dan hak tagih tanpa syarat timbul pada tanggal yang sama';END IF;
 IF p->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p->>'jatuh_tempo'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p->>'jumlah'!~'^[0-9]{1,10}([.][0-9]{1,6})?$'
 OR length(p->>'referensi')>160 OR length(btrim(p->>'akun_belum_tagih'))NOT BETWEEN 1 AND 24 OR length(btrim(p->>'akun_pendapatan'))NOT BETWEEN 1 AND 24 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tanggal, jatuh tempo, jumlah, rekening dan referensi';END IF;
 d:=(p->>'tanggal')::date;e:=(p->>'jatuh_tempo')::date;q:=(p->>'jumlah')::numeric;g:=(p->>'gudang')::uuid;i:=(p->>'item')::uuid;
 IF d NOT BETWEEN '0001-01-01'::date AND '9999-12-31'::date OR e<d OR e>'9999-12-31'::date OR q<=0 OR q>1000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah harus positif; jatuh tempo wajib pada atau setelah tanggal penyerahan';END IF;
 RETURN p||jsonb_build_object('tanggal',to_char(d,'YYYY-MM-DD'),'jatuh_tempo',to_char(e,'YYYY-MM-DD'),'jumlah',trim_scale(q)::text,'gudang',g,'item',i,'akun_belum_tagih',btrim(p->>'akun_belum_tagih'),'akun_pendapatan',btrim(p->>'akun_pendapatan'),'referensi',btrim(p->>'referensi'));
END $$;

CREATE FUNCTION lajur._pemenuhan_pengiriman46(t uuid,p_order uuid,p_item uuid DEFAULT NULL,p_kecuali uuid DEFAULT NULL,p_before bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('jumlah',coalesce(sum(v.jumlah),0)::text,'jumlah_dasar',coalesce(sum(v.jumlah_dasar),0)::text,'nilai',coalesce(sum(v.nilai::numeric),0))
 FROM lajur.versi_pengiriman46 v WHERE(v.perusahaan_id,v.pesanan_id)=(t,p_order)AND(p_item IS NULL OR v.item_id=p_item)AND v.id IS DISTINCT FROM p_kecuali
 AND(p_before IS NULL OR coalesce(v.ordinal_balik,v.ordinal_keluar)<p_before)
 AND NOT EXISTS(SELECT FROM lajur.versi_pengiriman46 n WHERE(n.perusahaan_id,n.akar_id)=(v.perusahaan_id,v.akar_id)AND n.revisi>v.revisi AND n.id IS DISTINCT FROM p_kecuali AND(p_before IS NULL OR coalesce(n.ordinal_balik,n.ordinal_keluar)<p_before))
$$;
CREATE FUNCTION lajur._jaga_pesanan_pengiriman46(t uuid,p_order uuid,snap jsonb,aksi text)RETURNS void LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE original jsonb;
BEGIN
 SELECT q.snapshot->'isian'INTO original FROM lajur.pengiriman46 h JOIN lajur.versi_pemesanan44 q ON(q.perusahaan_id,q.id)=(h.perusahaan_id,h.sumber_id)
 WHERE(h.perusahaan_id,h.pesanan_id)=(t,p_order)ORDER BY h.tahun,h.urutan LIMIT 1;
 IF NOT FOUND THEN RETURN;END IF;
 -- Freeze the whole source version in this first delivery contract. Even a
 -- nominally harmless revision must not mint a fresh fulfilment allowance.
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan memiliki riwayat Pengiriman. Ubah dan Hapus pesanan ditahan; koreksi dari detail Pengiriman yang memenuhi syarat';
END $$;
CREATE FUNCTION lajur._kunci_pengiriman46(t uuid,p uuid,k text)RETURNS uuid LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur/pengiriman46/'||t::text||'/'||p::text||'/'||k)::uuid
$$;

CREATE FUNCTION lajur._snapshot_pengiriman46(t uuid,p_order uuid,p_order_revisi integer,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb,p_kecuali uuid DEFAULT NULL,p_before bigint DEFAULT NULL,p_cost_before bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE q lajur.versi_pemesanan44%ROWTYPE;s lajur.versi_pengiriman46%ROWTYPE;g lajur.gudang%ROWTYPE;k lajur.kebijakan_biaya_stok%ROWTYPE;
 isi jsonb;raw_item jsonb;source_item jsonb;master jsonb;meta jsonb;periods jsonb;filled jsonb;whole jsonb;bs jsonb;state jsonb;used jsonb;
 lines jsonb:='[]';inverse jsonb:='[]';account jsonb;ordered numeric;requested numeric;qb numeric;previous_q numeric:=0;previous_v numeric:=0;remaining_q numeric;remaining_v numeric;v numeric:=0;cost numeric:=0;rq numeric;rv numeric;dp numeric;ar_total numeric;nom text;hari date;source_cost_n bigint;
BEGIN
 IF p_order IS NULL OR p_akar IS NULL OR p_order=p_akar OR p_order_revisi IS NULL OR p_order_revisi<1 OR p_revisi IS NULL OR p_revisi NOT BETWEEN 0 AND 2147483646
 OR p_aksi IS NULL OR p_aksi NOT IN('buat','ubah','hapus')OR(p_aksi='buat')IS DISTINCT FROM(p_revisi=0)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau tindakan Pengiriman tidak sah';END IF;
 isi:=lajur._isian_pengiriman46(p_raw);hari:=(isi->>'tanggal')::date;requested:=(isi->>'jumlah')::numeric;
 SELECT * INTO q FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,akar_id,revisi)=(t,p_order,p_order_revisi);
 IF NOT FOUND OR q.status='dihapus'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan pesanan aktif milik perusahaan';END IF;
 IF hari<q.tanggal THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal penyerahan tidak boleh sebelum tanggal pesanan sumber';END IF;
 IF NOT lajur._tanpa_pajak_dp45(q.snapshot)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pengiriman untuk pesanan dengan instruksi pajak belum didukung';END IF;
 SELECT value INTO raw_item FROM jsonb_array_elements(q.snapshot->'isian'->'item')WHERE value->>'id'=isi->>'item';
 SELECT value INTO source_item FROM jsonb_array_elements(q.snapshot->'item')WHERE value->>'id'=isi->>'item';
 IF raw_item IS NULL OR source_item IS NULL OR(source_item->>'neto_minor')::numeric<=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih satu item pesanan dengan nilai neto positif';END IF;
 master:=source_item->'master';ordered:=(raw_item->>'jumlah')::numeric;
 SELECT * INTO s FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,akar_id)=(t,p_akar)AND id IS DISTINCT FROM p_kecuali ORDER BY revisi DESC LIMIT 1;
 IF coalesce(s.revisi,0)<>p_revisi OR s.aksi='hapus'OR(s.id IS NOT NULL AND s.pesanan_id<>p_order)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengiriman berubah atau sudah dihapus';END IF;
 IF s.id IS NOT NULL THEN
  IF(hari,(isi->>'gudang')::uuid,(isi->>'item')::uuid)IS DISTINCT FROM(s.tanggal,s.gudang_id,s.item_id)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal, gudang dan item sumber tetap mengikuti Pengiriman asal';END IF;
  IF p_aksi='hapus'AND isi IS DISTINCT FROM s.snapshot->'isian'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Isian berbeda dari Pengiriman yang akan dihapus';END IF;
  previous_q:=s.jumlah;previous_v:=s.nilai;
 END IF;
 SELECT * INTO k FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;
 IF k.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Aktifkan metode biaya persediaan di Pengaturan sebelum Pengiriman';END IF;
 PERFORM lajur._batas_biaya29(t,hari,CASE WHEN s.id IS NOT NULL THEN s.id END,'pengiriman',p_before);
 SELECT * INTO g FROM lajur.gudang WHERE(perusahaan_id,id)=(t,(isi->>'gudang')::uuid)AND aktif;
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih gudang aktif milik perusahaan';END IF;
 meta:=lajur.snapshot_barang_stok26(t,(raw_item->>'produk')::uuid,raw_item->>'satuan');
 IF meta->>'dasar'IS DISTINCT FROM master->>'dasar'OR meta->>'produk'IS DISTINCT FROM master->>'produk'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas atau satuan dasar barang berubah dari pesanan';END IF;
 -- Eligibility/accounts are current; the commercial unit's physical meaning is frozen by the order.
 meta:=meta||jsonb_build_object('rasio_satuan',master->>'rasio_satuan','rasio_dasar',master->>'rasio_dasar','master_pesanan',master);
 qb:=lajur.konversi_jumlah_stok26(requested,(master->>'rasio_satuan')::numeric,(master->>'rasio_dasar')::numeric);
 IF NOT lajur.akun_faktur_jasa(t,isi->>'akun_belum_tagih','piutang')OR NOT lajur.akun_faktur_jasa(t,isi->>'akun_pendapatan','pendapatan')
 OR EXISTS(SELECT FROM lajur.profil_persediaan WHERE perusahaan_id=t AND akun_persediaan=isi->>'akun_belum_tagih')OR EXISTS(SELECT FROM lajur.peristiwa_stok WHERE perusahaan_id=t AND akun_persediaan=isi->>'akun_belum_tagih')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih piutang belum ditagih aktif pada kelompok1200, terpisah dari persediaan, serta pendapatan aktif';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods FROM lajur.periode WHERE perusahaan_id=t AND hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal penyerahan asal harus berada dalam tepat satu periode terbuka';END IF;
 bs:=lajur._saldo_transfer25(t,g.id,(raw_item->>'produk')::uuid,NULL,p_before);
 IF(bs->>'terakhir')::date>hari OR(s.id IS NOT NULL AND(bs->>'ordinal')::bigint IS DISTINCT FROM s.ordinal_keluar)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada aktivitas stok lanjutan; tangani transaksi berikut terlebih dahulu';END IF;
 state:=lajur._state_biaya29(t,p_cost_before);
 SELECT coalesce(sum((value->>'jumlah')::numeric),0),coalesce(sum((value->>'nilai')::numeric),0)INTO rq,rv FROM jsonb_array_elements(state)WHERE(value->>'gudang',value->>'produk')=(g.id::text,raw_item->>'produk');
 IF(rq,rv)IS DISTINCT FROM((bs->>'jumlah')::numeric,(bs->>'nilai')::numeric)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber biaya tidak cocok dengan ledger stok';END IF;
 IF s.id IS NOT NULL THEN
  PERFORM lajur._rencana_balik_biaya29(t,lajur._id_biaya29(s.id,'masuk'),coalesce(p_cost_before,(SELECT coalesce(max(ordinal),0)+1 FROM lajur.dokumen_biaya_stok WHERE perusahaan_id=t)));
  -- A correction version owns both an inverse and a replacement. Ignoring its
  -- document ID would also discard the previous inverse on the next correction.
  -- The leaf guard above freezes this pair: its source-outgoing ASOF state is
  -- exactly the state restored by the new inverse, including earlier inverses.
  SELECT d.ordinal INTO STRICT source_cost_n FROM lajur.dokumen_biaya_stok d WHERE(d.perusahaan_id,d.modul,d.dokumen_id,d.leg)=(t,'pengiriman',s.id,'masuk');
  state:=lajur._state_biaya29(t,source_cost_n);rq:=rq+s.jumlah_dasar;rv:=rv+s.hpp;
  IF(rq,rv)IS DISTINCT FROM((SELECT coalesce(sum((value->>'jumlah')::numeric),0)FROM jsonb_array_elements(state)WHERE(value->>'gudang',value->>'produk')=(g.id::text,raw_item->>'produk')),(SELECT coalesce(sum((value->>'nilai')::numeric),0)FROM jsonb_array_elements(state)WHERE(value->>'gudang',value->>'produk')=(g.id::text,raw_item->>'produk')))THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber biaya sebelum pengeluaran tidak cocok dengan saldo pembalik';END IF;
  IF EXISTS(SELECT FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,s.jurnal_id)AND NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,b.akun)AND r.aktif AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(t,r.kode)AND c.aktif)))THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun jurnal asal tidak aktif atau bukan akun posting';END IF;
  SELECT jsonb_agg(jsonb_build_object('akun',b.akun,'nama',r.nama,'debit',b.kredit,'kredit',b.debit)ORDER BY b.akun)INTO inverse FROM lajur.baris_jurnal b JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)WHERE(b.perusahaan_id,b.jurnal_id)=(t,s.jurnal_id);
 END IF;
 filled:=lajur._pemenuhan_pengiriman46(t,p_order,(isi->>'item')::uuid,p_kecuali,p_before);
 remaining_q:=ordered-(filled->>'jumlah')::numeric+previous_q;remaining_v:=(source_item->>'neto_minor')::numeric-(filled->>'nilai')::numeric+previous_v;
 IF remaining_q<0 OR remaining_v<0 OR requested>remaining_q THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah melebihi sisa pesanan yang belum diserahkan';END IF;
 IF p_aksi<>'hapus'THEN
  v:=lajur._alokasi_biaya29(remaining_q,remaining_v,requested);
  IF v<=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai penyerahan harus positif pada tahap ini';END IF;
  IF requested<remaining_q AND v>=remaining_v THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pembulatan akan menghabiskan nilai sebelum jumlah pesanan selesai. Kirim seluruh sisa atau periksa nilai pesanan sebelum ada Pengiriman';END IF;
  IF qb>rq THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Stok gudang tidak cukup untuk jumlah yang diserahkan';END IF;
  used:=lajur._pakai_biaya29(state,g.id,(raw_item->>'produk')::uuid,qb,k.metode);cost:=(used->>'nilai')::numeric;
  IF v+cost>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Gabungan nilai penyerahan dan HPP melebihi batas jurnal';END IF;
  WITH rawlines AS(SELECT isi->>'akun_belum_tagih'kode,v signed UNION ALL SELECT isi->>'akun_pendapatan',-v UNION ALL SELECT meta->>'akun_hpp',cost UNION ALL SELECT meta->>'akun_persediaan',-cost),grouped AS(SELECT kode,sum(signed)signed FROM rawlines GROUP BY kode HAVING sum(signed)<>0)
  SELECT jsonb_agg(jsonb_build_object('akun',x.kode,'nama',r.nama,'debit',greatest(x.signed,0),'kredit',greatest(-x.signed,0))ORDER BY x.kode)INTO lines FROM grouped x JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(t,x.kode);
 ELSE requested:=0;qb:=0;END IF;
 whole:=lajur._pemenuhan_pengiriman46(t,p_order,NULL,p_kecuali,p_before);ar_total:=(whole->>'nilai')::numeric-previous_v+v;
 dp:=lajur._saldo_dp_pemesanan45(t,p_order);SELECT nomor INTO STRICT nom FROM lajur.pemesanan44 WHERE(perusahaan_id,id)=(t,p_order);
 RETURN jsonb_build_object('versi_kontrak',46,'isian',isi,'pesanan',jsonb_build_object('id',p_order,'sumber_id',q.id,'nomor',nom,'revisi',q.revisi,'pelanggan',q.snapshot->'pelanggan','isian',q.snapshot->'isian','total_minor',q.total_minor),
 'item',meta||jsonb_build_object('id',isi->>'item','dipesan',ordered::text,'sudah_dikirim',filled->>'jumlah','sisa_sebelum',(ordered-(filled->>'jumlah')::numeric)::text,'jumlah',trim_scale(requested)::text,'jumlah_dasar',trim_scale(qb)::text,'sisa_sesudah',(remaining_q-requested)::text,
 'stok_sebelum',bs,'stok_setelah_pembalik',jsonb_build_object('jumlah',rq::text,'nilai',rv::text),'stok_sesudah',jsonb_build_object('jumlah',(rq-qb)::text,'nilai',(rv-cost)::text),'nilai',v,'hpp',cost,'pendapatan',isi->>'akun_pendapatan','akun_belum_tagih',isi->>'akun_belum_tagih','sumber',coalesce(used->'alokasi','[]')),
 'gudang',jsonb_build_object('id',g.id,'kode',g.kode,'nama',g.nama,'revisi',g.revisi,'lokasi_fisik',g.lokasi_fisik),'tanggal',hari,'jatuh_tempo',isi->>'jatuh_tempo','metode',k.metode,'kebijakan',k.id,'periode',periods,
 'jurnal_baru',lines,'jurnal_balik',inverse,'jurnal',inverse||lines,'total',v,'total_hpp',cost,'dp_minor',dp,'belum_ditagih_minor',ar_total,'neto_setelah_dp_minor',ar_total-dp,
 'position',jsonb_build_object('belum_ditagih_minor',ar_total,'dp_minor',dp,'neto_minor',ar_total-dp),
 'sebelum',jsonb_build_object('belum_ditagih_minor',(whole->>'nilai')::numeric,'dp_minor',dp,'neto_minor',(whole->>'nilai')::numeric-dp),
 'sumber_sebelumnya',CASE WHEN s.id IS NOT NULL THEN jsonb_build_object('id',s.id,'jumlah',s.jumlah::text,'jumlah_dasar',s.jumlah_dasar::text,'nilai',s.nilai,'hpp',s.hpp)ELSE NULL END,
 'pemenuhan_sebelum',filled,'pemenuhan_order_sebelum',whole,'cakupan','diterima-kendali-dan-hak-tagih-tanpa-syarat-bersamaan');
END $$;

CREATE FUNCTION lajur.pratinjau_pengiriman46(p_order uuid,p_order_revisi integer,p_akar uuid,p_revisi integer,p_aksi text,p_raw jsonb)RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;snap jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 IF NOT EXISTS(SELECT FROM lajur.versi_pemesanan44 q WHERE(q.perusahaan_id,q.akar_id,q.revisi)=(t,p_order,p_order_revisi)AND NOT EXISTS(SELECT FROM lajur.versi_pemesanan44 n WHERE(n.perusahaan_id,n.akar_id)=(t,p_order)AND n.revisi>q.revisi))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan berubah; buka versi terbaru';END IF;
 snap:=lajur._snapshot_pengiriman46(t,p_order,p_order_revisi,p_akar,p_revisi,p_aksi,p_raw);
 RETURN jsonb_build_object('snapshot',snap,'fingerprint',encode(sha256(convert_to(snap::text,'UTF8')),'hex'));
END $$;

CREATE FUNCTION lajur.simpan_pengiriman46(p_order uuid,p_order_revisi integer,p_akar uuid,p_revisi integer,p_key uuid,p_aksi text,p_raw jsonb,p_fp text)RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;isi jsonb;body jsonb;snap jsonb;known lajur.versi_pengiriman46%ROWTYPE;s lajur.versi_pengiriman46%ROWTYPE;q lajur.versi_pemesanan44%ROWTYPE;
 event uuid:=gen_random_uuid();kcat uuid;kbal uuid;kganti uuid;keys uuid[];mk bigint;seq bigint;yr integer;nom text;nk bigint;nb bigint;posted uuid;mirror uuid;lines jsonb;note text;pid uuid;
BEGIN
 PERFORM lajur.awal_manufaktur28();SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();
 PERFORM pg_advisory_xact_lock_shared(7146094,hashtext(t::text));
 IF p_key IS NULL OR p_key IN(p_order,p_akar)OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau ringkasan Pengiriman tidak sah';END IF;
 isi:=lajur._isian_pengiriman46(p_raw);body:=jsonb_build_object('pesanan',p_order,'basis_order',p_order_revisi,'akar',p_akar,'basis_revisi',p_revisi,'aksi',p_aksi,'isian',isi,'fingerprint',p_fp);
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/pemesanan44/'||t::text||p_order::text,0));
 SELECT * INTO known FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN IF(known.akar_id,known.payload,known.pengguna_id,known.prinsipal,known.prinsipal_oid)IS DISTINCT FROM(p_akar,body,a,session_user::name,role_id)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan Pengiriman dipakai untuk tindakan atau isian lain';END IF;RETURN known.id;END IF;
 kcat:=lajur._kunci_pengiriman46(t,p_key,'catat');kbal:=lajur._kunci_pengiriman46(t,p_key,'balik');kganti:=lajur._kunci_pengiriman46(t,p_key,'ganti');
 keys:=CASE p_aksi WHEN'buat'THEN ARRAY[p_key,kcat]WHEN'ubah'THEN ARRAY[p_key,kbal,kganti]WHEN'hapus'THEN ARRAY[p_key,kbal]END;
 IF keys IS NULL OR cardinality(keys)<>(SELECT count(DISTINCT x)FROM unnest(keys)x)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci Pengiriman tidak sah';END IF;
 -- Root order is already locked. The generic stock entry guard forbids that
 -- lock ordering, so retain the shared nonce hook and stock validation directly.
 PERFORM lajur.kunci_request_biaya(t,keys);PERFORM lajur.validasi_request_stok26(t,keys);
 IF EXISTS(SELECT FROM lajur.jurnal WHERE perusahaan_id=t AND permintaan_id=ANY(keys))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci Pengiriman sudah menjadi jurnal lain';END IF;
 SELECT * INTO q FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,akar_id)=(t,p_order)ORDER BY revisi DESC LIMIT 1;
 IF q.revisi IS DISTINCT FROM p_order_revisi OR q.status='dihapus'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan berubah; buka versi terbaru';END IF;
 SELECT * INTO s FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,akar_id)=(t,p_akar)ORDER BY revisi DESC LIMIT 1;
 SELECT produk_id INTO pid FROM lajur.item_pemesanan44 WHERE(perusahaan_id,akar_id,revisi,id)=(t,p_order,p_order_revisi,(isi->>'item')::uuid);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih item dari versi pesanan sumber yang sah';END IF;
 PERFORM lajur.kunci_dokumen_stok26(t,ARRAY[event],array_remove(ARRAY[s.id],NULL));
 FOR mk IN SELECT DISTINCT key FROM(SELECT hashtextextended(t::text||(isi->>'gudang'),22)key UNION ALL SELECT hashtextextended(t::text||pid::text,5))locks ORDER BY key LOOP PERFORM pg_advisory_xact_lock(mk);END LOOP;
 PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,(isi->>'gudang')::uuid)FOR UPDATE;PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(t,pid)FOR UPDATE;PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,pid)FOR UPDATE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t AND(isi->>'tanggal')::date BETWEEN awal AND akhir ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND(kode IN(isi->>'akun_belum_tagih',isi->>'akun_pendapatan')OR kode IN(SELECT akun_persediaan FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,pid))OR kode IN(SELECT akun_hpp FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,pid))OR kode IN(SELECT akun FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,s.jurnal_id)))ORDER BY kode FOR SHARE;
 PERFORM pg_advisory_xact_lock(7146092,hashtext(t::text||'/'||(isi->>'gudang')||'/'||pid::text));
 snap:=lajur._snapshot_pengiriman46(t,p_order,p_order_revisi,p_akar,p_revisi,p_aksi,isi);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pesanan, pemenuhan, stok atau dampak berubah; isian tetap, hitung kembali';END IF;
 IF p_aksi='buat'THEN
  yr:=extract(year FROM(isi->>'tanggal')::date)::integer;INSERT INTO lajur.nomor_pengiriman46 AS c VALUES(t,yr,1)ON CONFLICT(perusahaan_id,tahun)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO seq;
  nom:='SJ-'||lpad(yr::text,4,'0')||'-'||lpad(seq::text,greatest(6,length(seq::text)),'0');INSERT INTO lajur.pengiriman46 VALUES(t,p_akar,p_order,q.id,(isi->>'item')::uuid,(isi->>'gudang')::uuid,yr,seq,nom);
 ELSE SELECT nomor INTO STRICT nom FROM lajur.pengiriman46 WHERE(perusahaan_id,id)=(t,p_akar);END IF;
 note:='Penyerahan pelanggan · '||nom;
 IF p_aksi<>'buat'THEN mirror:=lajur.balik_jurnal_berjejak(s.jurnal_id,gen_random_uuid(),kbal,s.tanggal,'Koreksi/Hapus '||note);INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1)ON CONFLICT(perusahaan_id)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO nb;END IF;
 IF p_aksi<>'hapus'THEN
  SELECT jsonb_agg(value-'nama'ORDER BY value->>'akun')INTO lines FROM jsonb_array_elements(snap->'jurnal_baru');
  posted:=gen_random_uuid();INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(posted,t,a,note,lines);posted:=lajur.posting_draf(posted,1,(isi->>'tanggal')::date,CASE WHEN p_aksi='buat'THEN kcat ELSE kganti END);
  INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1)ON CONFLICT(perusahaan_id)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO nk;
 END IF;
 INSERT INTO lajur.versi_pengiriman46(perusahaan_id,akar_id,revisi,id,asal_id,pesanan_id,sumber_id,basis_order,item_id,gudang_id,produk_id,tanggal,jatuh_tempo,aksi,satuan,rasio_satuan,rasio_dasar,jumlah,jumlah_dasar,nilai,hpp,referensi,akun_belum_tagih,akun_pendapatan,akun_persediaan,akun_hpp,ordinal_keluar,ordinal_balik,jurnal_id,pembalik_id,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,payload,snapshot)
 VALUES(t,p_akar,p_revisi+1,event,s.id,p_order,q.id,q.revisi,(isi->>'item')::uuid,(isi->>'gudang')::uuid,pid,(isi->>'tanggal')::date,(isi->>'jatuh_tempo')::date,p_aksi,snap->'item'->>'satuan',(snap->'item'->>'rasio_satuan')::numeric,(snap->'item'->>'rasio_dasar')::numeric,
 (snap->'item'->>'jumlah')::numeric,(snap->'item'->>'jumlah_dasar')::numeric,(snap->>'total')::bigint,(snap->>'total_hpp')::bigint,isi->>'referensi',isi->>'akun_belum_tagih',isi->>'akun_pendapatan',snap->'item'->>'akun_persediaan',snap->'item'->>'akun_hpp',nk,nb,posted,mirror,p_key,a,session_user,role_id,body,snap);
 IF nb IS NOT NULL THEN PERFORM lajur._catat_biaya29(t,'pengiriman_balik',event,'balik',(isi->>'tanggal')::date,lajur._id_biaya29(s.id,'masuk'));END IF;
 IF nk IS NOT NULL THEN PERFORM lajur._catat_biaya29(t,'pengiriman',event,'masuk',(isi->>'tanggal')::date);END IF;
 INSERT INTO lajur.reservasi_pengiriman46 VALUES(t,p_key,event,'induk',NULL);
 IF posted IS NOT NULL THEN INSERT INTO lajur.reservasi_pengiriman46 VALUES(t,CASE WHEN p_aksi='buat'THEN kcat ELSE kganti END,event,CASE WHEN p_aksi='buat'THEN'catat'ELSE'ganti'END,posted);END IF;
 IF mirror IS NOT NULL THEN INSERT INTO lajur.reservasi_pengiriman46 VALUES(t,kbal,event,'balik',mirror);END IF;
 RETURN event;
END $$;

CREATE FUNCTION lajur.jaga_pengiriman46()RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;h lajur.pengiriman46%ROWTYPE;s lajur.versi_pengiriman46%ROWTYPE;q lajur.versi_pemesanan44%ROWTYPE;expected jsonb;wanted jsonb;actual jsonb;leg record;j lajur.jurnal%ROWTYPE;cn bigint;children integer;
BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_pemesanan44();SELECT * INTO STRICT h FROM lajur.pengiriman46 WHERE(perusahaan_id,id)=(t,NEW.akar_id);SELECT * INTO STRICT q FROM lajur.versi_pemesanan44 WHERE(perusahaan_id,id)=(t,NEW.sumber_id);
 IF(NEW.perusahaan_id,NEW.pengguna_id,NEW.prinsipal,NEW.prinsipal_oid,NEW.waktu)IS DISTINCT FROM(t,a,session_user::name,role_id,CURRENT_TIMESTAMP)
 OR(h.pesanan_id,h.item_id,h.gudang_id)IS DISTINCT FROM(NEW.pesanan_id,NEW.item_id,NEW.gudang_id)OR(q.akar_id,q.revisi)IS DISTINCT FROM(NEW.pesanan_id,NEW.basis_order)
 OR(NEW.payload->>'pesanan',NEW.payload->>'akar',NEW.payload->>'aksi',(NEW.payload->>'basis_revisi')::integer,(NEW.payload->>'basis_order')::integer)IS DISTINCT FROM(NEW.pesanan_id::text,NEW.akar_id::text,NEW.aksi,NEW.revisi-1,NEW.basis_order)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas, sumber atau aktor Pengiriman tidak sesuai';END IF;
 IF NEW.revisi=1 THEN IF h.sumber_id<>NEW.sumber_id OR h.tahun<>extract(year FROM NEW.tanggal)::integer THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber awal atau tahun nomor Pengiriman tidak sesuai';END IF;
 ELSE SELECT * INTO STRICT s FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,akar_id,revisi)=(t,NEW.akar_id,NEW.revisi-1);IF NEW.asal_id IS DISTINCT FROM s.id OR s.aksi='hapus'THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Rantai koreksi Pengiriman tidak sesuai';END IF;END IF;
 SELECT d.ordinal INTO STRICT cn FROM lajur.dokumen_biaya_stok d WHERE(d.perusahaan_id,d.modul,d.dokumen_id,d.leg)=(t,CASE WHEN NEW.ordinal_balik IS NULL THEN'pengiriman'ELSE'pengiriman_balik'END,NEW.id,CASE WHEN NEW.ordinal_balik IS NULL THEN'masuk'ELSE'balik'END);
 expected:=lajur._snapshot_pengiriman46(t,NEW.pesanan_id,NEW.basis_order,NEW.akar_id,NEW.revisi-1,NEW.aksi,NEW.payload->'isian',NEW.id,coalesce(NEW.ordinal_balik,NEW.ordinal_keluar),cn);
 IF NEW.snapshot IS DISTINCT FROM expected OR NEW.payload->>'fingerprint'IS DISTINCT FROM encode(sha256(convert_to(expected::text,'UTF8')),'hex')
 OR(NEW.tanggal,NEW.jatuh_tempo,NEW.item_id,NEW.gudang_id,NEW.produk_id,NEW.satuan,NEW.rasio_satuan,NEW.rasio_dasar,NEW.jumlah,NEW.jumlah_dasar,NEW.nilai,NEW.hpp,NEW.referensi,NEW.akun_belum_tagih,NEW.akun_pendapatan,NEW.akun_persediaan,NEW.akun_hpp)
 IS DISTINCT FROM((expected->>'tanggal')::date,(expected->>'jatuh_tempo')::date,(expected->'item'->>'id')::uuid,(expected->'gudang'->>'id')::uuid,(expected->'item'->>'produk')::uuid,expected->'item'->>'satuan',(expected->'item'->>'rasio_satuan')::numeric,(expected->'item'->>'rasio_dasar')::numeric,(expected->'item'->>'jumlah')::numeric,(expected->'item'->>'jumlah_dasar')::numeric,(expected->>'total')::bigint,(expected->>'total_hpp')::bigint,expected->'isian'->>'referensi',expected->'isian'->>'akun_belum_tagih',expected->'isian'->>'akun_pendapatan',expected->'item'->>'akun_persediaan',expected->'item'->>'akun_hpp')
 OR h.nomor<>'SJ-'||lpad(h.tahun::text,4,'0')||'-'||lpad(h.urutan::text,greatest(6,length(h.urutan::text)),'0')OR NOT EXISTS(SELECT FROM lajur.nomor_pengiriman46 WHERE(perusahaan_id,tahun)=(t,h.tahun)AND terakhir>=h.urutan)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot atau nomor Pengiriman tidak sesuai';END IF;
 SELECT count(*)INTO children FROM lajur.reservasi_pengiriman46 WHERE(perusahaan_id,peristiwa_id)=(t,NEW.id);
 IF children<>(CASE NEW.aksi WHEN'ubah'THEN 3 ELSE 2 END) OR NOT EXISTS(SELECT FROM lajur.reservasi_pengiriman46 WHERE(perusahaan_id,peristiwa_id,kaki,permintaan_id)=(t,NEW.id,'induk',NEW.permintaan_id))THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Reservasi Pengiriman tidak lengkap';END IF;
 FOR leg IN SELECT * FROM lajur.reservasi_pengiriman46 WHERE(perusahaan_id,peristiwa_id)=(t,NEW.id)AND kaki<>'induk'LOOP
  IF leg.permintaan_id<>lajur._kunci_pengiriman46(t,NEW.permintaan_id,leg.kaki)OR leg.jurnal_id IS DISTINCT FROM(CASE WHEN leg.kaki='balik'THEN NEW.pembalik_id ELSE NEW.jurnal_id END)
  OR(leg.kaki='catat')IS DISTINCT FROM(NEW.aksi='buat')OR(leg.kaki='ganti'AND NEW.aksi<>'ubah')THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kaki jurnal Pengiriman tidak sesuai';END IF;
  SELECT * INTO STRICT j FROM lajur.jurnal WHERE(perusahaan_id,id)=(t,leg.jurnal_id);
  IF(j.permintaan_id,j.diposting_oleh,j.tanggal)IS DISTINCT FROM(leg.permintaan_id,a,NEW.tanggal)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Tanggal atau aktor jurnal Pengiriman tidak sesuai';END IF;
  IF leg.kaki='balik'THEN SELECT jsonb_agg(jsonb_build_array(akun,kredit,debit)ORDER BY akun)INTO wanted FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,s.jurnal_id);
  ELSE SELECT jsonb_agg(jsonb_build_array(value->>'akun',(value->>'debit')::numeric,(value->>'kredit')::numeric)ORDER BY value->>'akun')INTO wanted FROM jsonb_array_elements(expected->'jurnal_baru');END IF;
  SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit)ORDER BY akun)INTO actual FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(t,j.id);
  IF actual IS DISTINCT FROM wanted THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Baris jurnal Pengiriman tidak sesuai';END IF;
 END LOOP;
 IF NEW.ordinal_balik IS NOT NULL THEN PERFORM lajur.jaga_urutan_fisik26(t,NEW.ordinal_balik);END IF;
 IF NEW.ordinal_keluar IS NOT NULL THEN PERFORM lajur.jaga_urutan_fisik26(t,NEW.ordinal_keluar);END IF;
 PERFORM lajur._kontrol_biaya29(t);RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER bukti_pengiriman46 AFTER INSERT ON lajur.versi_pengiriman46 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_pengiriman46();

CREATE FUNCTION lajur.registri_pengiriman46()RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$ SELECT sha256 FROM lajur.migrasi_modul WHERE versi='0046_pengiriman' $$;
DO $acl$ DECLARE p record;BEGIN
 FOR p IN SELECT oid::regprocedure sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname IN('_isian_pengiriman46','_pemenuhan_pengiriman46','_jaga_pesanan_pengiriman46','_kunci_pengiriman46','_snapshot_pengiriman46','pratinjau_pengiriman46','simpan_pengiriman46','jaga_pengiriman46','registri_pengiriman46')LOOP
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor',p.sig);
 END LOOP;
END $acl$;
GRANT EXECUTE ON FUNCTION lajur.pratinjau_pengiriman46(uuid,integer,uuid,integer,text,jsonb),lajur.simpan_pengiriman46(uuid,integer,uuid,integer,uuid,text,jsonb,text)TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.registri_pengiriman46()TO lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b;

-- Append physical legs to the existing tenant-barrier streams. The inverse uses
-- the immutable previous quantity/cost; it is never a new receipt at a new price.
DO $physical46$ DECLARE old text;BEGIN
 SELECT pg_get_viewdef('lajur.dokumen_fisik_stok'::regclass,true)INTO old;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.dokumen_fisik_stok WITH(security_barrier=true)AS '||rtrim(old,E';\n ')||$v$
 UNION ALL SELECT perusahaan_id,ordinal_keluar,'pengiriman'::text,id,tanggal FROM lajur.versi_pengiriman46 WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND ordinal_keluar IS NOT NULL
 UNION ALL SELECT perusahaan_id,ordinal_balik,'pengiriman_balik'::text,id,tanggal FROM lajur.versi_pengiriman46 WHERE perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND ordinal_balik IS NOT NULL$v$;
 SELECT pg_get_viewdef('lajur.peristiwa_stok'::regclass,true)INTO old;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.peristiwa_stok WITH(security_barrier=true)AS '||rtrim(old,E';\n ')||$v$
 UNION ALL SELECT v.perusahaan_id,v.gudang_id,v.produk_id,v.tanggal,v.revisi,v.id,v.akar_id,v.jurnal_id,h.nomor,1::integer,
 'pengiriman_keluar'::text,-v.jumlah_dasar,-v.hpp::numeric,v.akun_persediaan,v.snapshot->'item',v.snapshot->'gudang',v.waktu,1::smallint,v.ordinal_keluar,'pengiriman'::text
 FROM lajur.versi_pengiriman46 v JOIN lajur.pengiriman46 h ON(h.perusahaan_id,h.id)=(v.perusahaan_id,v.akar_id)
 WHERE v.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND v.ordinal_keluar IS NOT NULL
 UNION ALL SELECT v.perusahaan_id,s.gudang_id,s.produk_id,v.tanggal,v.revisi,v.id,v.akar_id,v.pembalik_id,h.nomor,1::integer,
 'pengiriman_balik'::text,s.jumlah_dasar,s.hpp::numeric,s.akun_persediaan,s.snapshot->'item',s.snapshot->'gudang',v.waktu,1::smallint,v.ordinal_balik,'pengiriman_balik'::text
 FROM lajur.versi_pengiriman46 v JOIN lajur.versi_pengiriman46 s ON(s.perusahaan_id,s.id)=(v.perusahaan_id,v.asal_id)JOIN lajur.pengiriman46 h ON(h.perusahaan_id,h.id)=(v.perusahaan_id,v.akar_id)
 WHERE v.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())AND v.ordinal_balik IS NOT NULL$v$;
END $physical46$;
ALTER TABLE lajur.dokumen_biaya_stok DROP CONSTRAINT dokumen_biaya_stok_modul_check;
ALTER TABLE lajur.dokumen_biaya_stok ADD CONSTRAINT dokumen_biaya_stok_modul_check CHECK(modul IN('peralihan','awal','pembelian','transfer','konversi','penjualan','konversi_balik','pengiriman','pengiriman_balik'));
DO $cost46$ DECLARE src text;def text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur._generasi_biaya29(uuid,text,uuid,text,bigint)');
 anchor:=$a$ ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Modul sumber biaya belum tersedia';END IF;$a$;
 replacement:=$r$ ELSIF p_mod='pengiriman' THEN
 SELECT * INTO STRICT h FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(p_t,p_doc);d:=h.tanggal;
 IF p_leg<>'masuk'OR h.ordinal_keluar IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Leg Pengiriman keluar tidak sah';END IF;
 moves:=jsonb_build_array(jsonb_build_object('aksi','pakai','gudang',h.gudang_id,'produk',h.produk_id,'jumlah',h.jumlah_dasar::text));
 ELSIF p_mod='pengiriman_balik' THEN
 SELECT * INTO STRICT h FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(p_t,p_doc);d:=h.tanggal;
 IF p_leg<>'balik'OR h.ordinal_balik IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Leg pembalik Pengiriman tidak sah';END IF;
 prior:=lajur._id_biaya29(h.asal_id,'masuk');
$r$||anchor;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 OR strpos(src,'p_mod=''penjualan''')=0 OR strpos(src,'p_mod=''konversi_balik''')=0 THEN RAISE EXCEPTION 'Baseline generator biaya46 berubah';END IF;EXECUTE replace(def,anchor,replacement);
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.jaga_dokumen_biaya29()');
 anchor:=$a$ ELSE SELECT tanggal,NULL::uuid,'masuk' INTO STRICT day,parent,leg FROM lajur.konversi_produk$a$;
 replacement:=$r$ ELSIF d.modul='pengiriman' THEN
 SELECT tanggal,NULL::uuid,'masuk'INTO STRICT day,parent,leg FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(d.perusahaan_id,d.dokumen_id)AND ordinal_keluar IS NOT NULL;
 ELSIF d.modul='pengiriman_balik' THEN
 SELECT tanggal,lajur._id_biaya29(asal_id,'masuk'),'balik'INTO STRICT day,parent,leg FROM lajur.versi_pengiriman46 WHERE(perusahaan_id,id)=(d.perusahaan_id,d.dokumen_id)AND ordinal_balik IS NOT NULL;
$r$||anchor;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Baseline proof biaya46 berubah';END IF;EXECUTE replace(def,anchor,replacement);
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.cek_identitas_stok26(uuid,uuid[],boolean)');
 anchor:=$a$   UNION ALL SELECT id FROM lajur.koreksi_konversi_produk WHERE perusahaan_id=p_t$a$;
 replacement:=anchor||$r$
   UNION ALL SELECT id FROM lajur.versi_pengiriman46 WHERE perusahaan_id=p_t$r$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Baseline identitas fisik46 berubah';END IF;EXECUTE replace(def,anchor,replacement);
END $cost46$;

DO $preview_order46$ DECLARE src text;def text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.pratinjau_pemesanan44(uuid,integer,jsonb,uuid)');
 IF md5(src)<>'196c3f51cc8a2dc0f7b50187c6920625'THEN RAISE EXCEPTION 'Baseline preview_order46 berubah';END IF;
 anchor:=$anchor46$ PERFORM lajur._jaga_pesanan_dp45(t,p_akar,snap,'ubah');$anchor46$;
 replacement:=$replacement46$ PERFORM lajur._jaga_pesanan_dp45(t,p_akar,snap,'ubah');
 PERFORM lajur._jaga_pesanan_pengiriman46(t,p_akar,snap,'ubah');$replacement46$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor preview_order46 berubah';END IF;
 EXECUTE replace(def,anchor,replacement);
END $preview_order46$;

DO $save_order46$ DECLARE src text;def text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.simpan_pemesanan44(uuid,integer,uuid,text,text,jsonb,text,uuid)');
 IF md5(src)<>'be27d54f53020d12f7306959e5c895c2'THEN RAISE EXCEPTION 'Baseline save_order46 berubah';END IF;
 anchor:=$anchor46$ PERFORM lajur._jaga_pesanan_dp45(t,p_akar,snap,p_aksi);$anchor46$;
 replacement:=$replacement46$ PERFORM lajur._jaga_pesanan_dp45(t,p_akar,snap,p_aksi);
 PERFORM lajur._jaga_pesanan_pengiriman46(t,p_akar,snap,p_aksi);$replacement46$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor save_order46 berubah';END IF;
 EXECUTE replace(def,anchor,replacement);
END $save_order46$;

DO $proof_order46$ DECLARE src text;def text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.jaga_pemesanan44()');
 IF md5(src)<>'1e7f70f7d04fb151fc81a204a591bd94'THEN RAISE EXCEPTION 'Baseline proof_order46 berubah';END IF;
 anchor:=$anchor46$ PERFORM lajur._jaga_pesanan_dp45(t,NEW.akar_id,NEW.snapshot,NEW.aksi);$anchor46$;
 replacement:=$replacement46$ PERFORM lajur._jaga_pesanan_dp45(t,NEW.akar_id,NEW.snapshot,NEW.aksi);
 PERFORM lajur._jaga_pesanan_pengiriman46(t,NEW.akar_id,NEW.snapshot,NEW.aksi);$replacement46$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor proof_order46 berubah';END IF;
 EXECUTE replace(def,anchor,replacement);
END $proof_order46$;

DO $request_guard46$ DECLARE src text;def text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.kunci_request_biaya(uuid,uuid[])');
 IF md5(src)<>'d6e289e6492957edecc1a98e713971fa'THEN RAISE EXCEPTION 'Baseline request_guard46 berubah';END IF;
 anchor:=$anchor46$ IF EXISTS(SELECT FROM lajur.reservasi_dp_pemesanan45 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh DP Pemesanan';END IF;$anchor46$;
 replacement:=$replacement46$ IF EXISTS(SELECT FROM lajur.reservasi_dp_pemesanan45 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh DP Pemesanan';END IF;
 IF EXISTS(SELECT FROM lajur.reservasi_pengiriman46 WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh Pengiriman';END IF;$replacement46$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor request_guard46 berubah';END IF;
 EXECUTE replace(def,anchor,replacement);
END $request_guard46$;

DO $posting_guard46$ DECLARE src text;def text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.posting_draf(uuid,integer,date,uuid)');
 IF md5(src)<>'7819f4fc534a0f907b5a391db489e5d6'THEN RAISE EXCEPTION 'Baseline posting_guard46 berubah';END IF;
 anchor:=$anchor46$EXISTS(SELECT FROM lajur.reservasi_dp_pemesanan45 WHERE perusahaan_id=t AND permintaan_id=p_kunci)$anchor46$;
 replacement:=$replacement46$(EXISTS(SELECT FROM lajur.reservasi_dp_pemesanan45 WHERE perusahaan_id=t AND permintaan_id=p_kunci) OR EXISTS(SELECT FROM lajur.reservasi_pengiriman46 WHERE perusahaan_id=t AND permintaan_id=p_kunci))$replacement46$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Anchor posting_guard46 berubah';END IF;
 EXECUTE replace(def,anchor,replacement);
END $posting_guard46$;

DO $number_source46$ DECLARE src text;def text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur._sumber_nomor_jurnal37(uuid,uuid)');
 IF md5(src)<>'ad8ea5537a3ceaf1a77304604d37a137'THEN RAISE EXCEPTION 'Baseline number_source46 berubah';END IF;
 anchor:=$anchor46$ SELECT 'DPJ'::text mesin,d.id peristiwa_id,CASE WHEN d.aksi='terima'THEN'catat'ELSE'ganti'END kaki$anchor46$;
 replacement:=$replacement46$ SELECT 'SJ'::text mesin,v.id peristiwa_id,CASE WHEN v.aksi='buat'THEN'catat'ELSE'ganti'END kaki,s.jurnal_id asal_jurnal FROM lajur.versi_pengiriman46 v LEFT JOIN lajur.versi_pengiriman46 s ON(s.perusahaan_id,s.id)=(v.perusahaan_id,v.asal_id)WHERE(v.perusahaan_id,v.jurnal_id)=(p_perusahaan,p_jurnal)
 UNION ALL
 SELECT 'SJ'::text mesin,v.id peristiwa_id,CASE WHEN v.aksi='hapus'THEN'hapus'ELSE'balik'END kaki,s.jurnal_id asal_jurnal FROM lajur.versi_pengiriman46 v JOIN lajur.versi_pengiriman46 s ON(s.perusahaan_id,s.id)=(v.perusahaan_id,v.asal_id)WHERE(v.perusahaan_id,v.pembalik_id)=(p_perusahaan,p_jurnal)
 UNION ALL
 SELECT 'DPJ'::text mesin,d.id peristiwa_id,CASE WHEN d.aksi='terima'THEN'catat'ELSE'ganti'END kaki$replacement46$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>2 THEN RAISE EXCEPTION 'Anchor number_source46 berubah';END IF;
 EXECUTE replace(def,anchor,replacement);
END $number_source46$;
