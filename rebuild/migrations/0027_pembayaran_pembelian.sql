-- Payment27: one invoice / one cash-bank account; cancel at the original payment date.
-- Stock and the physical event counter are deliberately untouched.
CREATE TABLE lajur.pembayaran_pembelian(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,tagihan_id uuid NOT NULL,asal_id uuid,
 jenis text NOT NULL CHECK(jenis IN('bayar','balik')),tanggal date NOT NULL CHECK(isfinite(tanggal)),
 akun_kas text NOT NULL,akun_utang text NOT NULL,jumlah bigint NOT NULL CHECK(jumlah BETWEEN 1 AND 100000000000000),
 referensi text NOT NULL CHECK(length(referensi)<=240 AND referensi=btrim(referensi) AND referensi!~'[[:cntrl:]]'),
 jurnal_id uuid NOT NULL,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 payload jsonb NOT NULL CHECK(jsonb_typeof(payload)='object'),snapshot jsonb NOT NULL CHECK(jsonb_typeof(snapshot)='object'),
 waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,jurnal_id),UNIQUE(perusahaan_id,asal_id),
 FOREIGN KEY(perusahaan_id,tagihan_id) REFERENCES lajur.pembelian_barang_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id) REFERENCES lajur.pembayaran_pembelian(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_kas) REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_utang) REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK(id=jurnal_id AND id<>permintaan_id AND id<>tagihan_id AND akun_kas<>akun_utang),
 CHECK((jenis='bayar' AND asal_id IS NULL) OR(jenis='balik' AND asal_id IS NOT NULL AND asal_id<>id))
);
CREATE INDEX pembayaran_pembelian_tagihan ON lajur.pembayaran_pembelian(perusahaan_id,tagihan_id,tanggal,id);
ALTER TABLE lajur.pembayaran_pembelian ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.pembayaran_pembelian FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lajur.pembayaran_pembelian USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.pembayaran_pembelian
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.pembayaran_pembelian FROM PUBLIC;

CREATE FUNCTION lajur._rekening_pembayaran27(p_t uuid,p_akun text,p_jenis text)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE r lajur.rekening%ROWTYPE;
BEGIN
 IF NOT lajur.akun_biaya_terutang_sesuai(p_t,p_akun,p_jenis) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih rekening kas/bank aktif atau akun utang asal yang dapat diposting';END IF;
 SELECT * INTO STRICT r FROM lajur.rekening WHERE(perusahaan_id,kode)=(p_t,p_akun);
 RETURN jsonb_build_object('kode',r.kode,'nama',r.nama,'kategori',r.kategori,'saldo_normal',r.saldo_normal,'induk',r.induk_kode);
END $$;

CREATE FUNCTION lajur._snapshot_pembayaran27(p_id uuid,p_tagihan uuid,p_hari date,p_kas text,p_jumlah bigint,p_ref text,p_asal uuid)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h lajur.pembelian_barang_stok%ROWTYPE;s lajur.pembayaran_pembelian%ROWTYPE;
 kas jsonb;utang jsonb;periods jsonb;history text;history_count bigint;paid numeric;after_paid numeric;mode text;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF p_id IS NULL OR p_tagihan IS NULL OR p_id=p_tagihan OR p_ref IS NULL OR p_ref<>btrim(p_ref)
 OR length(p_ref)>240 OR p_ref~'[[:cntrl:]]' OR p_ref~U&'[\007F-\009F]' THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau referensi pembayaran tidak sesuai';END IF;
 SELECT * INTO h FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,p_tagihan);
 IF h.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF h.jenis<>'masuk' OR EXISTS(SELECT FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,asal_id)=(t,h.id)) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Gunakan tagihan aktif; tagihan sudah dikoreksi atau dihapus';END IF;
 mode:=CASE WHEN p_asal IS NULL THEN 'bayar' ELSE 'balik' END;
 IF p_asal IS NOT NULL THEN
  SELECT * INTO s FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,id,tagihan_id)=(t,p_asal,p_tagihan);
  IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF s.jenis<>'bayar' OR s.id=p_id OR EXISTS(SELECT FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,asal_id)=(t,s.id) AND id<>p_id) THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran sudah dihapus atau bukan pembayaran yang dapat dihapus';END IF;
  p_hari:=s.tanggal;p_kas:=s.akun_kas;p_jumlah:=s.jumlah;
 END IF;
 IF p_hari IS NULL OR NOT isfinite(p_hari) OR p_hari<h.tanggal OR p_hari>'9999-12-31'::date
 OR p_jumlah IS NULL OR p_jumlah NOT BETWEEN 1 AND 100000000000000 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal pembayaran tidak boleh sebelum tagihan; isi jumlah positif maksimal batas jurnal';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka) ORDER BY id) INTO periods
 FROM lajur.periode WHERE perusahaan_id=t AND p_hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal pembayaran asal harus berada dalam tepat satu periode terbuka';END IF;
 kas:=lajur._rekening_pembayaran27(t,p_kas,'kas');utang:=lajur._rekening_pembayaran27(t,h.akun_utang,'utang');
 SELECT coalesce(sum(CASE WHEN jenis='bayar' THEN jumlah::numeric ELSE -jumlah::numeric END),0),
  encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(id,jenis,asal_id,tanggal,akun_kas,jumlah) ORDER BY tanggal,id),'[]')::text,'UTF8')),'hex'),count(*)
 INTO paid,history,history_count FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,tagihan_id)=(t,h.id) AND id<>p_id;
 IF paid<0 OR paid>h.total THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Buku pembantu pembayaran tidak sesuai tagihan';END IF;
 after_paid:=paid+CASE WHEN mode='bayar' THEN p_jumlah ELSE -p_jumlah END;
 IF after_paid<0 OR after_paid>h.total THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah pembayaran melebihi sisa utang atau sumber pembalik tidak sesuai';END IF;
 RETURN jsonb_build_object('id',p_id,'tagihan',h.id,'akar',h.akar_id,'nomor',h.nomor,'total',h.total,
  'perusahaan',t,'pengguna',a,'pemasok',h.snapshot->'pemasok','jenis',mode,'asal',p_asal,
  'tanggal',p_hari,'akun_kas',kas,'akun_utang',utang,'jumlah',p_jumlah,'referensi',p_ref,
  'dibayar_sebelum',paid,'dibayar_sesudah',after_paid,'sisa_sebelum',h.total-paid,'sisa_sesudah',h.total-after_paid,
  'periode',periods,'histori_sha256',history,'histori_jumlah',history_count);
END $$;

CREATE FUNCTION lajur.snapshot_pembayaran_pembelian(p_id uuid,p_tagihan uuid,p_hari date,p_kas text,p_jumlah bigint,p_ref text)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT lajur._snapshot_pembayaran27(p_id,p_tagihan,p_hari,p_kas,p_jumlah,p_ref,NULL)
$$;
CREATE FUNCTION lajur.snapshot_hapus_pembayaran_pembelian(p_id uuid,p_tagihan uuid,p_asal uuid,p_ref text)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT lajur._snapshot_pembayaran27(p_id,p_tagihan,NULL,NULL,NULL,p_ref,p_asal)
$$;

CREATE FUNCTION lajur._payload_pembayaran27(p_id uuid,p_tagihan uuid,p_fp text,p_hari date,p_kas text,p_jumlah bigint,p_ref text,p_asal uuid)
RETURNS jsonb LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT jsonb_build_object('id',p_id,'tagihan',p_tagihan,'fingerprint',p_fp,'tanggal',p_hari,'akun_kas',p_kas,'jumlah',p_jumlah,'referensi',p_ref,'asal',p_asal)
$$;

CREATE FUNCTION lajur._simpan_pembayaran27(p_id uuid,p_tagihan uuid,p_key uuid,p_fp text,p_hari date,p_kas text,p_jumlah bigint,p_ref text,p_asal uuid)
RETURNS uuid LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;payload jsonb;snap jsonb;receipt lajur.pembayaran_pembelian%ROWTYPE;src lajur.pembayaran_pembelian%ROWTYPE;ap text;cash text;note text;
BEGIN
 IF p_id IS NULL OR p_tagihan IS NULL OR p_key IS NULL OR p_id=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'
 OR(p_asal IS NOT NULL AND(p_hari IS NOT NULL OR p_kas IS NOT NULL OR p_jumlah IS NOT NULL)) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan atau dampak pembayaran belum lengkap';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 payload:=lajur._payload_pembayaran27(p_id,p_tagihan,p_fp,p_hari,p_kas,p_jumlah,p_ref,p_asal);
 SELECT * INTO receipt FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,payload) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request pembayaran sudah dipakai untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 PERFORM lajur.kunci_request_stok26(t,ARRAY[p_key]);
 SELECT * INTO receipt FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF(receipt.pengguna_id,receipt.payload) IS DISTINCT FROM(a,payload) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request pembayaran sudah dipakai untuk isian lain';END IF;
  RETURN receipt.id;
 END IF;
 PERFORM lajur.validasi_request_stok26(t,ARRAY[p_key]);
 PERFORM lajur.kunci_dokumen_stok26(t,ARRAY[p_id],array_remove(ARRAY[p_tagihan,p_asal],NULL));
 IF EXISTS(SELECT FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,id)=(t,p_id))
 OR EXISTS(SELECT FROM lajur.jurnal WHERE id=p_id) OR EXISTS(SELECT FROM lajur.draf WHERE id=p_id) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas pembayaran sudah digunakan';END IF;
 SELECT akun_utang INTO STRICT ap FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,p_tagihan);
 IF p_asal IS NULL THEN cash:=p_kas;
 ELSE
  SELECT * INTO src FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,id,tagihan_id)=(t,p_asal,p_tagihan);
  IF src.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;cash:=src.akun_kas;
 END IF;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t AND kode IN(ap,cash) ORDER BY kode FOR SHARE;
 snap:=lajur._snapshot_pembayaran27(p_id,p_tagihan,p_hari,p_kas,p_jumlah,p_ref,p_asal);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sisa, rekening atau periode berubah. Isian tetap; hitung dampak terbaru';END IF;
 note:=CASE WHEN p_asal IS NULL THEN 'Pembayaran pembelian · ' ELSE 'Hapus pembayaran pembelian · ' END||(snap->>'nomor')||CASE WHEN p_ref='' THEN '' ELSE ' · '||p_ref END;
 IF p_asal IS NULL THEN
  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(p_id,t,a,note,
   jsonb_build_array(jsonb_build_object('akun',ap,'debit',p_jumlah,'kredit',0),jsonb_build_object('akun',cash,'debit',0,'kredit',p_jumlah)));
  PERFORM lajur.posting_draf(p_id,1,p_hari,p_key);
 ELSE
  PERFORM lajur.balik_jurnal_berjejak(src.jurnal_id,p_id,p_key,src.tanggal,note);
 END IF;
 INSERT INTO lajur.pembayaran_pembelian(perusahaan_id,id,tagihan_id,asal_id,jenis,tanggal,akun_kas,akun_utang,jumlah,referensi,jurnal_id,permintaan_id,pengguna_id,payload,snapshot)
 VALUES(t,p_id,p_tagihan,p_asal,snap->>'jenis',(snap->>'tanggal')::date,cash,ap,(snap->>'jumlah')::bigint,p_ref,p_id,p_key,a,payload,snap);
 RETURN p_id;
END $$;

CREATE FUNCTION lajur.simpan_pembayaran_pembelian(p_id uuid,p_tagihan uuid,p_key uuid,p_fp text,p_hari date,p_kas text,p_jumlah bigint,p_ref text)
RETURNS uuid LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT lajur._simpan_pembayaran27(p_id,p_tagihan,p_key,p_fp,p_hari,p_kas,p_jumlah,p_ref,NULL)
$$;
CREATE FUNCTION lajur.simpan_hapus_pembayaran_pembelian(p_id uuid,p_tagihan uuid,p_asal uuid,p_key uuid,p_fp text,p_ref text)
RETURNS uuid LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT lajur._simpan_pembayaran27(p_id,p_tagihan,p_key,p_fp,NULL,NULL,NULL,p_ref,p_asal)
$$;

CREATE FUNCTION lajur.jaga_pembayaran_pembelian27() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h lajur.pembayaran_pembelian%ROWTYPE;s lajur.pembayaran_pembelian%ROWTYPE;snap jsonb;pay jsonb;fp text;j lajur.jurnal%ROWTYPE;lines jsonb;actual jsonb;note text;t uuid;a uuid;
BEGIN
 SELECT * INTO STRICT h FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.id);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF(h.perusahaan_id,h.pengguna_id) IS DISTINCT FROM(t,a) OR h.waktu IS DISTINCT FROM CURRENT_TIMESTAMP THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Aktor pembayaran tidak sesuai';END IF;
 snap:=lajur._snapshot_pembayaran27(h.id,h.tagihan_id,CASE WHEN h.jenis='bayar' THEN h.tanggal END,
  CASE WHEN h.jenis='bayar' THEN h.akun_kas END,CASE WHEN h.jenis='bayar' THEN h.jumlah END,h.referensi,h.asal_id);
 fp:=encode(sha256(convert_to(snap::text,'UTF8')),'hex');
 pay:=lajur._payload_pembayaran27(h.id,h.tagihan_id,fp,CASE WHEN h.jenis='bayar' THEN h.tanggal END,
  CASE WHEN h.jenis='bayar' THEN h.akun_kas END,CASE WHEN h.jenis='bayar' THEN h.jumlah END,h.referensi,h.asal_id);
 IF h.snapshot IS DISTINCT FROM snap OR h.payload IS DISTINCT FROM pay
 OR(h.jenis,h.tanggal,h.akun_utang,h.jumlah) IS DISTINCT FROM(snap->>'jenis',(snap->>'tanggal')::date,snap->'akun_utang'->>'kode',(snap->>'jumlah')::bigint) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Payload atau snapshot pembayaran tidak sesuai';END IF;
 SELECT * INTO STRICT j FROM lajur.jurnal WHERE(perusahaan_id,id)=(h.perusahaan_id,h.jurnal_id);
 note:=CASE WHEN h.jenis='bayar' THEN 'Pembayaran pembelian · ' ELSE 'Hapus pembayaran pembelian · ' END||(snap->>'nomor')||CASE WHEN h.referensi='' THEN '' ELSE ' · '||h.referensi END;
 IF(j.permintaan_id,j.diposting_oleh,j.tanggal,j.keterangan) IS DISTINCT FROM(h.permintaan_id,h.pengguna_id,h.tanggal,note) THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal pembayaran tidak sesuai receipt';END IF;
 IF h.jenis='bayar' THEN
  lines:=jsonb_build_array(jsonb_build_array(h.akun_utang,h.jumlah,0),jsonb_build_array(h.akun_kas,0,h.jumlah));
 ELSE
  SELECT * INTO STRICT s FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,id)=(h.perusahaan_id,h.asal_id);
  IF(h.tagihan_id,h.tanggal,h.akun_kas,h.akun_utang,h.jumlah) IS DISTINCT FROM(s.tagihan_id,s.tanggal,s.akun_kas,s.akun_utang,s.jumlah) OR s.jenis<>'bayar' THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber pembalik pembayaran tidak eksak';END IF;
  SELECT jsonb_agg(jsonb_build_array(akun,kredit,debit) ORDER BY urutan) INTO lines FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(h.perusahaan_id,s.jurnal_id);
 END IF;
 SELECT jsonb_agg(jsonb_build_array(akun,debit,kredit) ORDER BY urutan) INTO actual FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(h.perusahaan_id,h.jurnal_id);
 IF lines IS DISTINCT FROM actual THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Akun atau nilai jurnal pembayaran tidak eksak';END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER bukti_pembayaran AFTER INSERT ON lajur.pembayaran_pembelian
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_pembayaran_pembelian27();

-- Exact26 bridge injected below. Do not edit an earlier migration.
DO $bridge27$
DECLARE old text;decl text;replacement text;
BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT old,decl FROM pg_proc WHERE oid=to_regprocedure('lajur._snapshot_balik_pembelian26(uuid,uuid,text,bigint)');
 IF md5(old)<>'7a2cded148f729ce925c61a16af260d6' THEN RAISE EXCEPTION 'Sumber26 helper pembalik pembelian tidak sesuai';END IF;
 replacement:=$new27$
DECLARE t uuid;a uuid;s lajur.pembelian_barang_stok%ROWTYPE;periode jsonb;i lajur.item_pembelian_barang_stok%ROWTYPE;bs jsonb;items jsonb:='[]';q numeric;v numeric;meta jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT * INTO s FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(t,p_asal);
 IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 IF EXISTS(SELECT FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,tagihan_id)=(t,p_asal)) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan memiliki riwayat pembayaran. Ubah/Hapus tagihan belum didukung; alokasi pembayaran tidak dipindahkan';END IF;
 IF p_id IS NULL OR p_id=p_asal OR p_ref IS NULL OR length(p_ref)>240 OR p_ref<>btrim(p_ref) OR p_ref~'[[:cntrl:]]' OR p_ref~U&'[\007F-\009F]'
 OR s.jenis<>'masuk' OR EXISTS(SELECT FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,asal_id)=(t,p_asal) AND id<>p_id) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembelian sudah dikoreksi/dihapus atau sumber pembalik tidak sesuai';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka) ORDER BY id) INTO periode
 FROM lajur.periode WHERE perusahaan_id=t AND s.tanggal BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periode,'[]'))<>1 OR(periode->0->>'terbuka')::boolean IS DISTINCT FROM true THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal asal harus dalam tepat satu periode terbuka';END IF;
 IF EXISTS(SELECT FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,s.jurnal_id) AND NOT EXISTS(
  SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,b.akun) AND r.aktif AND NOT EXISTS(
   SELECT FROM lajur.rekening ch WHERE ch.perusahaan_id=t AND ch.induk_kode=r.kode AND ch.aktif))) THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun jurnal asal tidak aktif/dapat diposting; akun lama tidak diganti diam-diam';END IF;
 FOR i IN SELECT * FROM lajur.item_pembelian_barang_stok WHERE(perusahaan_id,dokumen_id)=(t,p_asal) ORDER BY urutan LOOP
  bs:=lajur._saldo_transfer25(t,s.gudang_id,i.produk_id,p_id,p_sebelum);
  meta:=i.snapshot;
  IF(bs->>'ordinal')::bigint IS DISTINCT FROM s.ordinal THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada aktivitas stok setelah pembelian ini; koreksi/penghapusan belum dapat dilakukan';END IF;
  IF((bs->>'jumlah')::numeric,(bs->>'nilai')::numeric) IS DISTINCT FROM((meta->>'sesudah_jumlah')::numeric,(meta->>'sesudah_nilai')::numeric) THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo stok tidak sesuai snapshot pembelian asal';END IF;
  q:=(bs->>'jumlah')::numeric-i.jumlah_dasar;v:=(bs->>'nilai')::numeric-i.nilai;
  IF q<0 OR v<0 OR(q=0 AND v<>0) THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik tidak boleh meninggalkan saldo stok tidak sah';END IF;
  items:=items||jsonb_build_array(meta||jsonb_build_object('saldo',bs,'sesudah_jumlah',q::text,'sesudah_nilai',v::text));
 END LOOP;
 RETURN(s.snapshot-ARRAY['id','pengguna','referensi','periode','item']::text[])||jsonb_build_object('id',p_id,'asal',p_asal,'akar',s.akar_id,'jenis','balik',
 'perusahaan',t,'pengguna',a,'referensi',p_ref,'periode',periode,'item',items);
END $new27$;
 IF strpos(decl,old)=0 OR length(decl)-length(replace(decl,old,''))<>length(old) THEN RAISE EXCEPTION 'Body helper26 tidak tunggal';END IF;
 EXECUTE replace(decl,old,replacement);
END $bridge27$;

DO $owner$
DECLARE f record;
BEGIN
 ALTER TABLE lajur.pembayaran_pembelian OWNER TO lajur_pilot_owner;
 FOR f IN SELECT p.oid::regprocedure sig FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
 WHERE n.nspname='lajur' AND(p.proname IN('_rekening_pembayaran27','_snapshot_pembayaran27','_payload_pembayaran27','_simpan_pembayaran27','jaga_pembayaran_pembelian27',
 'snapshot_pembayaran_pembelian','snapshot_hapus_pembayaran_pembelian','simpan_pembayaran_pembelian','simpan_hapus_pembayaran_pembelian')) LOOP
  EXECUTE format('ALTER FUNCTION %s OWNER TO lajur_pilot_owner',f.sig);
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC',f.sig);
 END LOOP;
END $owner$;
GRANT SELECT ON lajur.pembayaran_pembelian TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.snapshot_pembayaran_pembelian(uuid,uuid,date,text,bigint,text),
 lajur.snapshot_hapus_pembayaran_pembelian(uuid,uuid,uuid,text),
 lajur.simpan_pembayaran_pembelian(uuid,uuid,uuid,text,date,text,bigint,text),
 lajur.simpan_hapus_pembayaran_pembelian(uuid,uuid,uuid,uuid,text,text) TO lajur_pilot_a,lajur_pilot_b;
