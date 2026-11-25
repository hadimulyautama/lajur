-- PPN jual berdasarkan versi tenant. Tidak menerbitkan atau melaporkan Faktur Pajak.
CREATE FUNCTION lajur.hitung_ppn_faktur_jasa(t uuid,hari date,input_minor numeric,mode text,versi_id text)
RETURNS TABLE(neto numeric,pajak numeric,akun text,snapshot jsonb)
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE v lajur.versi_pajak%ROWTYPE; catalog uuid; akhir date; numerator numeric; denominator numeric;
BEGIN
    IF mode='tanpa' AND versi_id='' THEN
       RETURN QUERY SELECT input_minor,0::numeric,NULL::text,NULL::jsonb;
       RETURN;
    END IF;
    IF mode NOT IN ('termasuk','belum_termasuk') OR versi_id='' THEN
       RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih cara harga dan versi PPN jual';
    END IF;
    BEGIN
        SELECT x.pajak_id INTO STRICT catalog FROM lajur.versi_pajak x
          WHERE (x.perusahaan_id,x.id)=(t,versi_id::uuid);
    EXCEPTION WHEN no_data_found OR too_many_rows OR invalid_text_representation THEN
       RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi PPN jual tidak tersedia atau ambigu';
    END;
    PERFORM 1 FROM lajur.pajak m
      WHERE (m.perusahaan_id,m.id)=(t,catalog) AND m.aktif AND m.arah='jual' FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi harus berasal dari PPN Penjualan aktif'; END IF;
    SELECT x.* INTO STRICT v FROM lajur.versi_pajak x
      WHERE (x.perusahaan_id,x.pajak_id,x.id)=(t,catalog,versi_id::uuid);
    SELECT coalesce(v.sampai,min(n.mulai)-1) INTO akhir FROM lajur.versi_pajak n
      WHERE (n.perusahaan_id,n.pajak_id)=(t,catalog) AND n.mulai>v.mulai;
    IF v.perlakuan NOT IN ('terutang','nol') OR v.metode NOT IN ('umum','nilai_lain')
       OR v.tarif IS NULL OR v.pembilang IS NULL OR v.penyebut IS NULL
       OR hari<v.mulai OR (akhir IS NOT NULL AND hari>akhir)
       OR (v.tarif>0 AND NOT lajur.akun_pajak_sesuai(t,'jual',v.akun)) THEN
       RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi PPN tidak efektif, belum didukung, atau akun belum siap';
    END IF;
    numerator:=v.tarif*v.pembilang*1000000;
    denominator:=100000000::numeric*v.penyebut;
    IF numerator>denominator THEN
       RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Rasio efektif PPN di luar cakupan Beta';
    END IF;
    IF mode='termasuk' THEN
        pajak:=div(2*input_minor*numerator+(denominator+numerator),2*(denominator+numerator));
        neto:=input_minor-pajak;
    ELSE
        neto:=input_minor;
        pajak:=div(2*input_minor*numerator+denominator,2*denominator);
    END IF;
    akun:=CASE WHEN pajak>0 THEN v.akun ELSE NULL END;
    snapshot:=jsonb_build_object('versi_id',v.id,'pajak_id',catalog,'mulai',v.mulai,'sampai',akhir,
        'acuan',v.referensi,'pasal',v.pasal,'nominal',v.tarif,'metode',v.metode,'perlakuan',v.perlakuan,'akun_katalog',v.akun,
        'pembilang',v.pembilang,'penyebut',v.penyebut,'mode_harga',mode,'pembulatan','half_up_minor_per_item',
        'dpp_minor_pembilang',neto*v.pembilang,'dpp_minor_penyebut',v.penyebut);
    RETURN NEXT;
END $$;
REVOKE ALL ON FUNCTION lajur.hitung_ppn_faktur_jasa(uuid,date,numeric,text,text) FROM PUBLIC;

CREATE OR REPLACE FUNCTION lajur.simpan_faktur_jasa(id_faktur uuid,rev_faktur integer,kunci uuid,customer uuid,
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
   IF (SELECT count(*) FROM jsonb_object_keys(item_line))<>
          (4 + (CASE WHEN item_line ? 'mode_ppn' THEN 1 ELSE 0 END) + (CASE WHEN item_line ? 'versi_ppn' THEN 1 ELSE 0 END))
     OR coalesce(item_line->>'mode_ppn','tanpa') NOT IN ('tanpa','termasuk','belum_termasuk')
     OR (coalesce(item_line->>'mode_ppn','tanpa')='tanpa')<>(coalesce(item_line->>'versi_ppn','')='')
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

CREATE OR REPLACE FUNCTION lajur.posting_faktur_jasa(id_faktur uuid,rev_faktur integer,kunci uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid; a uuid; replay uuid; f lajur.faktur_jasa%ROWTYPE; c lajur.kontak%ROWTYPE; v lajur.produk%ROWTYPE;
        debit_code text; credit_code text; nilai numeric; total_nilai numeric:=0; frozen jsonb:='[]';
        item_line jsonb; canonical uuid:=gen_random_uuid(); jurnal_id_baru uuid; lines jsonb;
        input_data jsonb:=jsonb_build_array(rev_faktur);
        base_neto numeric; ppn_nilai numeric; ppn_code text; ppn_snapshot jsonb;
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
    IF NOT FOUND OR NOT lajur.akun_faktur_jasa(t,credit_code,'pendapatan') OR nilai<=0 OR nilai>100000000000000 THEN
      RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jasa berubah, nominal tidak sah atau akun pendapatan tidak tersedia';
    END IF;
    SELECT x.neto,x.pajak,x.akun,x.snapshot INTO STRICT base_neto,ppn_nilai,ppn_code,ppn_snapshot
        FROM lajur.hitung_ppn_faktur_jasa(t,f.tanggal,nilai,
           coalesce(item_line->>'mode_ppn','tanpa'),coalesce(item_line->>'versi_ppn','')) x;
    nilai:=base_neto+ppn_nilai;
    total_nilai:=total_nilai+nilai;
    IF base_neto<=0 OR total_nilai>100000000000000 THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai total faktur di luar batas';
    END IF;
    frozen:=frozen||jsonb_build_array(jsonb_build_object('produk',v.id,'rev',v.revisi,'sku',v.sku,'nama',v.nama,
        'satuan',v.dasar,'qty',item_line->>'qty','harga',item_line->>'harga','nilai',nilai,'pendapatan',credit_code,
        'neto',base_neto,'ppn',ppn_nilai,'akun_ppn',ppn_code,'data_ppn',ppn_snapshot));
 END LOOP;
 SELECT jsonb_build_array(jsonb_build_object('akun',debit_code,'debit',total_nilai,'kredit',0)) ||
       jsonb_agg(jsonb_build_object('akun',x.pendapatan,'debit',0,'kredit',x.nilai) ORDER BY x.pendapatan)
   INTO lines FROM (
     SELECT src.kode AS pendapatan,sum(src.nilai) AS nilai
     FROM (
        SELECT q.pendapatan AS kode,q.neto AS nilai FROM jsonb_to_recordset(frozen) AS q(pendapatan text,neto bigint)
        UNION ALL
        SELECT q.akun_ppn,q.ppn FROM jsonb_to_recordset(frozen) AS q(akun_ppn text,ppn bigint) WHERE q.ppn>0
     ) src GROUP BY src.kode
   ) x;
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
    VALUES(canonical,t,a,'Faktur jasa · '||f.nomor,lines);
 jurnal_id_baru:=lajur.posting_draf(canonical,1,f.tanggal,kunci);
 UPDATE lajur.faktur_jasa SET jurnal_id=jurnal_id_baru,nama_pelanggan=c.nama,akun_piutang=debit_code,
    total=total_nilai,item_final=frozen WHERE perusahaan_id=t AND id=id_faktur;
 INSERT INTO lajur.audit_faktur_jasa(perusahaan_id,faktur_id,permintaan_id,pengguna_id,aksi,payload,hasil_id)
    VALUES(t,id_faktur,kunci,a,'posting',input_data,jurnal_id_baru);
 RETURN jurnal_id_baru;
END $$;
