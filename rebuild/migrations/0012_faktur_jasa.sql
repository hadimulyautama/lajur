-- Faktur jasa nonstok. Tidak memproses pajak, barang, atau uang di bank.
CREATE TABLE lajur.nomor_faktur_jasa (
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id), tahun smallint NOT NULL,
 terakhir bigint NOT NULL CHECK(terakhir>0), PRIMARY KEY(perusahaan_id,tahun)
);
CREATE TABLE lajur.faktur_jasa (
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id), id uuid NOT NULL,
 nomor text NOT NULL CHECK(nomor ~ '^FJ-[0-9]{4}-[1-9][0-9]*$'),
 pelanggan_id uuid NOT NULL, tanggal date NOT NULL, jatuh_tempo date NOT NULL CHECK(jatuh_tempo>=tanggal),
 referensi text NOT NULL CHECK(char_length(referensi)<=160 AND referensi !~ '[[:cntrl:]]'),
 item jsonb NOT NULL, revisi integer NOT NULL CHECK(revisi>0), jurnal_id uuid,
 nama_pelanggan text, akun_piutang text, total bigint, item_final jsonb,
 PRIMARY KEY(perusahaan_id,id), UNIQUE(perusahaan_id,nomor), UNIQUE(perusahaan_id,jurnal_id),
 FOREIGN KEY(perusahaan_id,pelanggan_id) REFERENCES lajur.kontak(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),
 FOREIGN KEY(perusahaan_id,akun_piutang) REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(CASE WHEN jurnal_id IS NULL THEN nama_pelanggan IS NULL AND akun_piutang IS NULL AND total IS NULL AND item_final IS NULL
       ELSE nama_pelanggan IS NOT NULL AND akun_piutang IS NOT NULL AND total IS NOT NULL
         AND total BETWEEN 1 AND 100000000000000 AND jsonb_typeof(item_final) IS NOT DISTINCT FROM 'array' END),
 CHECK(CASE WHEN jsonb_typeof(item)='array' THEN jsonb_array_length(item) BETWEEN 1 AND 40 ELSE false END)
);
CREATE INDEX faktur_jasa_daftar ON lajur.faktur_jasa(perusahaan_id,tanggal DESC,id);
CREATE INDEX faktur_jasa_aging ON lajur.faktur_jasa(perusahaan_id,pelanggan_id,jatuh_tempo,id) WHERE jurnal_id IS NOT NULL;
CREATE TABLE lajur.terima_faktur_jasa (
 perusahaan_id uuid NOT NULL, faktur_id uuid NOT NULL, jurnal_id uuid NOT NULL,
 tanggal date NOT NULL, akun_kas text NOT NULL, jumlah bigint NOT NULL CHECK(jumlah BETWEEN 1 AND 100000000000000),
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 PRIMARY KEY(perusahaan_id,jurnal_id),
 FOREIGN KEY(perusahaan_id,faktur_id) REFERENCES lajur.faktur_jasa(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_kas) REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id)
);
CREATE INDEX terima_faktur_jasa_tanggal ON lajur.terima_faktur_jasa(perusahaan_id,faktur_id,tanggal);
CREATE TABLE lajur.audit_faktur_jasa (
 perusahaan_id uuid NOT NULL, faktur_id uuid NOT NULL, permintaan_id uuid NOT NULL,
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id), aksi text NOT NULL CHECK(aksi IN ('draf','posting','terima')),
 payload jsonb NOT NULL, hasil_id uuid NOT NULL, waktu timestamptz NOT NULL DEFAULT transaction_timestamp(),
 PRIMARY KEY(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,faktur_id) REFERENCES lajur.faktur_jasa(perusahaan_id,id)
);
DO $scope$
DECLARE n text;
BEGIN
    FOREACH n IN ARRAY ARRAY['nomor_faktur_jasa','faktur_jasa','terima_faktur_jasa','audit_faktur_jasa'] LOOP
        EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
        EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
        EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING (perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
    END LOOP;
END $scope$;
CREATE TRIGGER terima_faktur_jasa_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.terima_faktur_jasa
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE TRIGGER audit_faktur_jasa_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.audit_faktur_jasa
    FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE FUNCTION lajur.jaga_faktur_jasa() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
  IF OLD.jurnal_id IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Faktur terposting tetap'; END IF;
  IF TG_OP='DELETE' THEN RETURN OLD; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER faktur_jasa_tetap BEFORE UPDATE OR DELETE ON lajur.faktur_jasa
    FOR EACH ROW EXECUTE FUNCTION lajur.jaga_faktur_jasa();

CREATE FUNCTION lajur.hasil_faktur_jasa(t uuid,a uuid,d uuid,k uuid,operation text,isi jsonb)
RETURNS uuid LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE receipt lajur.audit_faktur_jasa%ROWTYPE;
BEGIN
 SELECT * INTO receipt FROM lajur.audit_faktur_jasa WHERE perusahaan_id=t AND permintaan_id=k;
 IF NOT FOUND THEN RETURN NULL; END IF;
 IF (receipt.faktur_id,receipt.pengguna_id,receipt.aksi,receipt.payload) IS DISTINCT FROM (d,a,operation,isi) THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah dipakai untuk transaksi lain';
 END IF;
 RETURN receipt.hasil_id;
END $$;

CREATE FUNCTION lajur.akun_faktur_jasa(t uuid,kode_akun text,jenis_akun text) RETURNS boolean
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
  WITH RECURSIVE customers(kode) AS (
    SELECT '1200'::text UNION SELECT r.kode FROM lajur.rekening r JOIN customers c ON c.kode=r.induk_kode
    WHERE r.perusahaan_id=t AND r.kategori='aset'
  )
  SELECT EXISTS (SELECT FROM lajur.rekening r WHERE (r.perusahaan_id,r.kode)=(t,kode_akun)
    AND r.aktif AND NOT EXISTS(SELECT FROM lajur.rekening ch
        WHERE (ch.perusahaan_id,ch.induk_kode)=(t,r.kode) AND ch.aktif)
    AND CASE jenis_akun WHEN 'piutang' THEN r.kategori='aset' AND r.saldo_normal='debit' AND r.kode IN (SELECT kode FROM customers)
         WHEN 'pendapatan' THEN r.kategori='pendapatan' AND r.saldo_normal='kredit' ELSE false END)
$$;

CREATE FUNCTION lajur.simpan_faktur_jasa(id_faktur uuid,rev_faktur integer,kunci uuid,customer uuid,
    hari date,tempo date,ref text,lines jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid; a uuid; existing uuid; input_data jsonb; f lajur.faktur_jasa%ROWTYPE;
    item_line jsonb; no_seq bigint; year_seq smallint;
BEGIN
 SELECT auth.perusahaan_id,auth.pengguna_id INTO STRICT t,a FROM lajur.kunci_biaya_terutang(id_faktur,kunci) auth;
 ref:=btrim(ref);
 IF rev_faktur IS NULL OR rev_faktur NOT BETWEEN 0 AND 2147483646 OR customer IS NULL
    OR hari IS NULL OR hari NOT BETWEEN '0001-01-01'::date AND '9999-12-31'::date
    OR tempo IS NULL OR NOT isfinite(tempo) OR tempo<hari
    OR ref IS NULL OR char_length(ref)>160 OR ref~'[[:cntrl:]]'
    OR jsonb_typeof(lines) IS DISTINCT FROM 'array' OR octet_length(lines::text)>65536 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, tanggal atau isian faktur tidak valid';
 END IF;
 IF jsonb_array_length(lines) NOT BETWEEN 1 AND 40 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi 1 sampai 40 jasa';
 END IF;
 input_data:=jsonb_build_array(rev_faktur,customer,hari,tempo,ref,lines);
 existing:=lajur.hasil_faktur_jasa(t,a,id_faktur,kunci,'draf',input_data);
 IF existing IS NOT NULL THEN RETURN existing; END IF;
 IF NOT EXISTS (SELECT FROM lajur.kontak c WHERE (c.perusahaan_id,c.id)=(t,customer) AND c.aktif AND 'pelanggan'=ANY(c.tipe)) THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih pelanggan aktif perusahaan ini';
 END IF;
 FOR item_line IN SELECT value FROM jsonb_array_elements(lines) LOOP
   IF jsonb_typeof(item_line) IS DISTINCT FROM 'object' THEN
      RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Rincian jasa tidak valid';
   END IF;
   IF (SELECT count(*) FROM jsonb_object_keys(item_line))<>4
     OR NOT item_line ?& ARRAY['produk','rev','qty','harga']
     OR EXISTS (SELECT FROM jsonb_each(item_line) x WHERE jsonb_typeof(x.value)<>'string')
     OR coalesce(item_line->>'rev','') !~ '^[1-9][0-9]{0,8}$'
     OR coalesce(item_line->>'qty','') !~ '^[0-9]{1,9}([.][0-9]{1,3})?$'
     OR coalesce(item_line->>'harga','') !~ '^[0-9]{1,13}([.][0-9]{1,2})?$' THEN
      RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah, harga, atau produk pada rincian jasa tidak valid';
   END IF;
   IF NOT EXISTS (SELECT FROM lajur.produk v WHERE (v.perusahaan_id,v.id)=(t,(item_line->>'produk')::uuid)
      AND v.aktif AND v.dijual AND v.jenis='jasa' AND v.revisi=(item_line->>'rev')::int) THEN
      RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih jasa aktif yang dijual; versi produk harus cocok';
   END IF;
 END LOOP;
 IF rev_faktur=0 THEN
   year_seq:=extract(year FROM hari)::smallint;
   INSERT INTO lajur.nomor_faktur_jasa AS n VALUES(t,year_seq,1)
      ON CONFLICT(perusahaan_id,tahun) DO UPDATE SET terakhir=n.terakhir+1 RETURNING terakhir INTO no_seq;
   INSERT INTO lajur.faktur_jasa(perusahaan_id,id,nomor,pelanggan_id,tanggal,jatuh_tempo,referensi,item,revisi)
     VALUES(t,id_faktur,'FJ-'||lpad(year_seq::text,4,'0')||'-'||no_seq::text,customer,hari,tempo,ref,lines,1);
 ELSE
   SELECT * INTO f FROM lajur.faktur_jasa x WHERE (x.perusahaan_id,x.id)=(t,id_faktur) FOR UPDATE;
   IF NOT FOUND OR f.revisi<>rev_faktur OR f.jurnal_id IS NOT NULL OR extract(year FROM hari)<>extract(year FROM f.tanggal) THEN
      RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Draf sudah berubah, diposting, atau tahun nomor tidak cocok';
   END IF;
   UPDATE lajur.faktur_jasa SET pelanggan_id=customer,tanggal=hari,jatuh_tempo=tempo,referensi=ref,item=lines,revisi=rev_faktur+1
     WHERE perusahaan_id=t AND id=id_faktur;
 END IF;
 INSERT INTO lajur.audit_faktur_jasa(perusahaan_id,faktur_id,permintaan_id,pengguna_id,aksi,payload,hasil_id)
    VALUES(t,id_faktur,kunci,a,'draf',input_data,id_faktur);
 RETURN id_faktur;
END $$;

CREATE FUNCTION lajur.posting_faktur_jasa(id_faktur uuid,rev_faktur integer,kunci uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid; a uuid; replay uuid; f lajur.faktur_jasa%ROWTYPE; c lajur.kontak%ROWTYPE; v lajur.produk%ROWTYPE;
        debit_code text; credit_code text; nilai numeric; total_nilai numeric:=0; frozen jsonb:='[]';
        item_line jsonb; canonical uuid:=gen_random_uuid(); jurnal_id_baru uuid; lines jsonb;
        input_data jsonb:=jsonb_build_array(rev_faktur);
BEGIN
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur.kunci_biaya_terutang(id_faktur,kunci) k;
 replay:=lajur.hasil_faktur_jasa(t,a,id_faktur,kunci,'posting',input_data);
 IF replay IS NOT NULL THEN RETURN replay; END IF;
 SELECT * INTO f FROM lajur.faktur_jasa x WHERE (x.perusahaan_id,x.id)=(t,id_faktur) FOR UPDATE;
 IF NOT FOUND OR rev_faktur IS NULL OR f.revisi<>rev_faktur OR f.jurnal_id IS NOT NULL THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Draf sudah berubah atau tidak tersedia';
 END IF;
 SELECT * INTO c FROM lajur.kontak x WHERE (x.perusahaan_id,x.id)=(t,f.pelanggan_id) AND x.aktif
        AND 'pelanggan'=ANY(x.tipe) FOR SHARE;
 debit_code:=coalesce(nullif(c.detail->>'akun_piutang',''),'1200');
 IF NOT FOUND OR NOT lajur.akun_faktur_jasa(t,debit_code,'piutang') THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pelanggan atau akun Piutang Usaha tidak tersedia';
 END IF;
 FOR item_line IN SELECT value FROM jsonb_array_elements(f.item) WITH ORDINALITY x(value,n) ORDER BY x.n LOOP
    SELECT * INTO v FROM lajur.produk x WHERE (x.perusahaan_id,x.id)=(t,(item_line->>'produk')::uuid) AND x.revisi=(item_line->>'rev')::integer
      AND x.aktif AND x.dijual AND x.jenis='jasa' FOR SHARE;
    credit_code:=coalesce(nullif(v.akun_jual,''),'4100');
    nilai:=round((item_line->>'qty')::numeric*(item_line->>'harga')::numeric*100);
    total_nilai:=total_nilai+nilai;
    IF NOT FOUND OR NOT lajur.akun_faktur_jasa(t,credit_code,'pendapatan') OR nilai<=0 OR total_nilai>100000000000000 THEN
      RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jasa berubah, nominal tidak sah atau akun pendapatan tidak tersedia';
    END IF;
    frozen:=frozen||jsonb_build_array(jsonb_build_object('produk',v.id,'rev',v.revisi,'sku',v.sku,'nama',v.nama,
        'satuan',v.dasar,'qty',item_line->>'qty','harga',item_line->>'harga','nilai',nilai,'pendapatan',credit_code));
 END LOOP;
 SELECT jsonb_build_array(jsonb_build_object('akun',debit_code,'debit',total_nilai,'kredit',0)) ||
       jsonb_agg(jsonb_build_object('akun',x.pendapatan,'debit',0,'kredit',x.nilai) ORDER BY x.pendapatan)
   INTO lines FROM (SELECT q.pendapatan,sum(q.nilai) AS nilai FROM jsonb_to_recordset(frozen) AS q(pendapatan text,nilai bigint)
      GROUP BY q.pendapatan) x;
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
    VALUES(canonical,t,a,'Faktur jasa · '||f.nomor,lines);
 jurnal_id_baru:=lajur.posting_draf(canonical,1,f.tanggal,kunci);
 UPDATE lajur.faktur_jasa SET jurnal_id=jurnal_id_baru,nama_pelanggan=c.nama,akun_piutang=debit_code,
    total=total_nilai,item_final=frozen WHERE perusahaan_id=t AND id=id_faktur;
 INSERT INTO lajur.audit_faktur_jasa(perusahaan_id,faktur_id,permintaan_id,pengguna_id,aksi,payload,hasil_id)
    VALUES(t,id_faktur,kunci,a,'posting',input_data,jurnal_id_baru);
 RETURN jurnal_id_baru;
END $$;

CREATE FUNCTION lajur.terima_faktur_jasa(id_faktur uuid,kunci uuid,hari date,kas_code text,amount bigint)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid; a uuid; replay uuid; f lajur.faktur_jasa%ROWTYPE; total_receipts numeric; j uuid;
        input_data jsonb:=jsonb_build_array(hari,kas_code,amount);
BEGIN
 SELECT auth.perusahaan_id,auth.pengguna_id INTO STRICT t,a FROM lajur.kunci_biaya_terutang(id_faktur,kunci) auth;
 replay:=lajur.hasil_faktur_jasa(t,a,id_faktur,kunci,'terima',input_data);
 IF replay IS NOT NULL THEN RETURN replay; END IF;
 SELECT * INTO f FROM lajur.faktur_jasa x WHERE (x.perusahaan_id,x.id)=(t,id_faktur) FOR UPDATE;
 IF NOT FOUND OR f.jurnal_id IS NULL THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Faktur terposting tidak tersedia';
 END IF;
 IF hari IS NULL OR NOT isfinite(hari) OR hari<f.tanggal OR amount IS NULL OR amount NOT BETWEEN 1 AND 100000000000000
     OR NOT lajur.akun_biaya_terutang_sesuai(t,kas_code,'kas') OR NOT lajur.akun_faktur_jasa(t,f.akun_piutang,'piutang') THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal, jumlah atau rekening penerimaan tidak valid';
 END IF;
 SELECT coalesce(sum(r.jumlah),0) INTO total_receipts FROM lajur.terima_faktur_jasa r WHERE (r.perusahaan_id,r.faktur_id)=(t,id_faktur);
 IF amount+total_receipts>f.total THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penerimaan melebihi sisa piutang'; END IF;
 j:=lajur.jurnal_biaya_terutang(t,a,kunci,hari,'Penerimaan · '||f.nomor,kas_code,f.akun_piutang,amount);
 INSERT INTO lajur.terima_faktur_jasa VALUES(t,id_faktur,j,hari,kas_code,amount,a);
 INSERT INTO lajur.audit_faktur_jasa(perusahaan_id,faktur_id,permintaan_id,pengguna_id,aksi,payload,hasil_id)
    VALUES(t,id_faktur,kunci,a,'terima',input_data,j);
 RETURN j;
END $$;

REVOKE ALL ON lajur.nomor_faktur_jasa,lajur.faktur_jasa,lajur.terima_faktur_jasa,lajur.audit_faktur_jasa FROM PUBLIC;
REVOKE ALL ON FUNCTION lajur.akun_faktur_jasa(uuid,text,text),lajur.hasil_faktur_jasa(uuid,uuid,uuid,uuid,text,jsonb),
    lajur.jaga_faktur_jasa(),lajur.simpan_faktur_jasa(uuid,integer,uuid,uuid,date,date,text,jsonb),
    lajur.posting_faktur_jasa(uuid,integer,uuid),lajur.terima_faktur_jasa(uuid,uuid,date,text,bigint) FROM PUBLIC;
GRANT SELECT ON lajur.faktur_jasa,lajur.terima_faktur_jasa TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.simpan_faktur_jasa(uuid,integer,uuid,uuid,date,date,text,jsonb),
    lajur.posting_faktur_jasa(uuid,integer,uuid),lajur.terima_faktur_jasa(uuid,uuid,date,text,bigint)
    TO lajur_pilot_a,lajur_pilot_b;
