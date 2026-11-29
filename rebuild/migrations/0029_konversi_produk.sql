-- STANDARD conversion and financial provenance. No physical lot fiction or guessed co-product allocation.
CREATE TABLE lajur.kebijakan_biaya_stok(
 perusahaan_id uuid PRIMARY KEY REFERENCES lajur.perusahaan(id),id uuid NOT NULL,permintaan_id uuid NOT NULL,
 metode text NOT NULL CHECK(metode IN('FIFO','AVERAGE')),tanggal date NOT NULL CHECK(isfinite(tanggal)),
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),payload jsonb NOT NULL,snapshot jsonb NOT NULL,
 waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),CHECK(id<>permintaan_id)
);
CREATE TABLE lajur.nomor_biaya_stok(perusahaan_id uuid PRIMARY KEY REFERENCES lajur.perusahaan(id),terakhir bigint NOT NULL CHECK(terakhir>0));
CREATE TABLE lajur.dokumen_biaya_stok(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,ordinal bigint NOT NULL CHECK(ordinal>0),dokumen_id uuid NOT NULL,
 modul text NOT NULL CHECK(modul IN('peralihan','awal','pembelian','transfer','konversi')),leg text NOT NULL CHECK(leg IN('masuk','balik')),
 tanggal date NOT NULL CHECK(isfinite(tanggal)),asal_id uuid, rencana jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,ordinal),UNIQUE(perusahaan_id,modul,dokumen_id,leg),
 FOREIGN KEY(perusahaan_id) REFERENCES lajur.kebijakan_biaya_stok(perusahaan_id),
 FOREIGN KEY(perusahaan_id,asal_id) REFERENCES lajur.dokumen_biaya_stok(perusahaan_id,id)
);
CREATE TABLE lajur.sumber_biaya_stok(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,dokumen_id uuid NOT NULL,gudang_id uuid NOT NULL,produk_id uuid NOT NULL,
 jumlah numeric NOT NULL CHECK(jumlah>0 AND jumlah NOT IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) AND scale(jumlah)<=6),
 nilai numeric NOT NULL CHECK(nilai>=0 AND nilai NOT IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) AND nilai=trunc(nilai)),hari_asal date NOT NULL CHECK(isfinite(hari_asal)),
 urutan_asal bigint NOT NULL CHECK(urutan_asal>0),asal_id uuid NOT NULL,
 PRIMARY KEY(perusahaan_id,id),FOREIGN KEY(perusahaan_id,dokumen_id) REFERENCES lajur.dokumen_biaya_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,gudang_id) REFERENCES lajur.gudang(perusahaan_id,id),FOREIGN KEY(perusahaan_id,produk_id) REFERENCES lajur.produk(perusahaan_id,id)
);
CREATE INDEX sumber_biaya_pasangan ON lajur.sumber_biaya_stok(perusahaan_id,gudang_id,produk_id);
CREATE TABLE lajur.alokasi_biaya_stok(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,sumber_id uuid NOT NULL,jumlah numeric NOT NULL,
 nilai numeric NOT NULL,PRIMARY KEY(perusahaan_id,dokumen_id,sumber_id),
 FOREIGN KEY(perusahaan_id,dokumen_id) REFERENCES lajur.dokumen_biaya_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,sumber_id) REFERENCES lajur.sumber_biaya_stok(perusahaan_id,id),
 CHECK(jumlah<>0 AND jumlah NOT IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) AND scale(jumlah)<=6 AND nilai NOT IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) AND nilai=trunc(nilai) AND(jumlah>0 AND nilai>=0 OR jumlah<0 AND nilai<=0))
);
DO $rls$ DECLARE tab text;BEGIN
 FOREACH tab IN ARRAY ARRAY['kebijakan_biaya_stok','nomor_biaya_stok','dokumen_biaya_stok','sumber_biaya_stok','alokasi_biaya_stok'] LOOP
 EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',tab);
 EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',tab);
 EXECUTE format('CREATE POLICY batas_perusahaan ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',tab);
 IF tab<>'nomor_biaya_stok' THEN
 EXECUTE format('CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',tab);END IF;
 EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC',tab);
 END LOOP;
END $rls$;

CREATE FUNCTION lajur._id_biaya29(p_id uuid,p_leg text) RETURNS uuid LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur-cost29/'||p_id::text||'/'||p_leg)::uuid
$$;
CREATE FUNCTION lajur._alokasi_biaya29(p_q numeric,p_v numeric,p_take numeric) RETURNS numeric LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
BEGIN
 IF p_q IS NULL OR p_v IS NULL OR p_take IS NULL OR p_q IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR p_v IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR p_take IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR p_q<=0 OR p_take<=0 OR p_take>p_q OR scale(p_q)>6 OR scale(p_take)>6
 OR p_v<0 OR p_v<>trunc(p_v) THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah/nilai sumber biaya tidak valid';END IF;
 RETURN CASE WHEN p_take=p_q THEN p_v ELSE div(p_v*(p_take*1000000),p_q*1000000)+CASE WHEN 2*mod(p_v*(p_take*1000000),p_q*1000000)>=p_q*1000000 THEN 1 ELSE 0 END END;
END $$;

-- A physical exclusion is used only for a permitted latest-document correction preview.
CREATE FUNCTION lajur._state_biaya29(p_t uuid,p_before bigint DEFAULT NULL,p_ignore uuid DEFAULT NULL)
RETURNS jsonb LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 WITH available AS(
 SELECT s.id,s.gudang_id,s.produk_id,s.jumlah-coalesce(sum(a.jumlah),0) q,s.nilai::numeric-coalesce(sum(a.nilai),0) v,
 s.hari_asal,s.urutan_asal,s.asal_id,d.modul,d.dokumen_id
 FROM lajur.sumber_biaya_stok s JOIN lajur.dokumen_biaya_stok d ON(d.perusahaan_id,d.id)=(s.perusahaan_id,s.dokumen_id)
 LEFT JOIN(lajur.alokasi_biaya_stok a JOIN lajur.dokumen_biaya_stok ad ON(ad.perusahaan_id,ad.id)=(a.perusahaan_id,a.dokumen_id)
 AND(p_before IS NULL OR ad.ordinal<p_before) AND ad.dokumen_id IS DISTINCT FROM p_ignore)
 ON(a.perusahaan_id,a.sumber_id)=(s.perusahaan_id,s.id)
 WHERE s.perusahaan_id=p_t AND(p_before IS NULL OR d.ordinal<p_before) AND d.dokumen_id IS DISTINCT FROM p_ignore
 GROUP BY s.id,s.gudang_id,s.produk_id,s.jumlah,s.nilai,s.hari_asal,s.urutan_asal,s.asal_id,d.modul,d.dokumen_id)
 SELECT coalesce(jsonb_agg(jsonb_build_object('id',id,'gudang',gudang_id,'produk',produk_id,'jumlah',trim_scale(q)::text,
 'nilai',v::text,'hari_asal',hari_asal,'urutan_asal',urutan_asal,'asal_id',asal_id,'dokumen_asal',dokumen_id,'modul',modul,
 'label',CASE WHEN modul='peralihan' THEN 'Saldo biaya peralihan' ELSE 'Sumber finansial · '||modul END||' · '||to_char(hari_asal,'DD-MM-YYYY')) ORDER BY hari_asal,urutan_asal,asal_id,id) FILTER(WHERE q<>0 OR v<>0),'[]') FROM available
$$;

CREATE FUNCTION lajur._pakai_biaya29(p_state jsonb,p_gudang uuid,p_produk uuid,p_qty numeric,p_method text)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE r jsonb;left_qty numeric:=p_qty;q numeric;v numeric;take numeric;cost numeric;used jsonb:='[]';rest jsonb:='[]';total numeric:=0;pool_count integer:=0;
BEGIN
 IF p_method NOT IN('FIFO','AVERAGE') OR p_method IS NULL OR p_qty IS NULL OR p_qty<=0 OR p_qty IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric) OR scale(p_qty)>6 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih metode dan jumlah biaya yang sah';END IF;
 FOR r IN SELECT value FROM jsonb_array_elements(p_state) ORDER BY value->>'hari_asal',(value->>'urutan_asal')::bigint,value->>'asal_id',value->>'id' LOOP
 q:=(r->>'jumlah')::numeric;v:=(r->>'nilai')::numeric;
 IF q<=0 OR v<0 OR(q=0 AND v<>0) THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber biaya perlu direkonsiliasi';END IF;
 IF(r->>'gudang',r->>'produk')=(p_gudang::text,p_produk::text) THEN
 pool_count:=pool_count+1;take:=least(left_qty,q);
 IF take>0 THEN
 cost:=lajur._alokasi_biaya29(q,v,take);total:=total+cost;left_qty:=left_qty-take;
 used:=used||jsonb_build_array(jsonb_build_object('sumber',r->>'id','jumlah',trim_scale(take)::text,'nilai',cost,'label',r->>'label','asal',r));
 q:=q-take;v:=v-cost;
 END IF;
 END IF;
 IF q>0 THEN rest:=rest||jsonb_build_array(r||jsonb_build_object('jumlah',trim_scale(q)::text,'nilai',v));ELSIF v<>0 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber menyisakan nilai tanpa jumlah';END IF;
 END LOOP;
 IF left_qty<>0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Saldo bahan bruto tidak cukup sebelum hasil konversi masuk';END IF;
 IF p_method='AVERAGE' AND pool_count<>1 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pool rata-rata perlu direkonsiliasi';END IF;
 RETURN jsonb_build_object('sisa',rest,'alokasi',used,'nilai',total);
END $$;

-- Build a deterministic operation from an ASOF state. Incoming sources are explicit,
-- Average merges financial parents; FIFO transfers preserve original financial age.
CREATE FUNCTION lajur._rencana_biaya29(p_id uuid,p_n bigint,p_day date,p_method text,p_state jsonb,p_moves jsonb)
RETURNS jsonb LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE m jsonb;r jsonb;u jsonb;z jsonb;s jsonb;raw jsonb;state jsonb:=p_state;sources jsonb:='[]';alloc jsonb:='[]';
 idx integer:=0;idx_pool integer;cost numeric;q numeric;v numeric;sid uuid;g uuid;p uuid;origin_day date;origin_n bigint;origin_id uuid;
BEGIN
 IF p_method NOT IN('FIFO','AVERAGE') OR p_method IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Metode biaya belum dipilih';END IF;
 FOR m IN SELECT value FROM jsonb_array_elements(p_moves) LOOP
 g:=(m->>'gudang')::uuid;p:=(m->>'produk')::uuid;q:=(m->>'jumlah')::numeric;
 IF m->>'aksi' IN('pakai','pindah') THEN
 z:=lajur._pakai_biaya29(state,g,p,q,p_method);state:=z->'sisa';alloc:=alloc||(z->'alokasi');
 IF m->>'aksi'='pakai' THEN CONTINUE;END IF;
 FOR u IN SELECT value FROM jsonb_array_elements(z->'alokasi') LOOP
 idx:=idx+1;sid:=lajur._id_biaya29(p_id,idx::text);r:=u->'asal';
 raw:=jsonb_build_object('id',sid,'gudang',m->>'tujuan','produk',p,'jumlah',u->>'jumlah','nilai',u->'nilai',
 'hari_asal',r->>'hari_asal','urutan_asal',r->'urutan_asal','asal_id',r->>'asal_id');
 sources:=sources||jsonb_build_array(raw);state:=state||jsonb_build_array(raw);
 END LOOP;
 g:=(m->>'tujuan')::uuid;
 ELSIF m->>'aksi'='terima' THEN
 v:=(m->>'nilai')::numeric;PERFORM lajur._alokasi_biaya29(q,v,q);
 idx:=idx+1;sid:=lajur._id_biaya29(p_id,idx::text);
 raw:=jsonb_build_object('id',sid,'gudang',g,'produk',p,'jumlah',trim_scale(q)::text,'nilai',v,
 'hari_asal',p_day,'urutan_asal',p_n,'asal_id',sid);
 sources:=sources||jsonb_build_array(raw);state:=state||jsonb_build_array(raw);
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Aksi sumber biaya tidak dikenal';END IF;
 IF p_method='AVERAGE' THEN
 SELECT count(*),sum((value->>'jumlah')::numeric),sum((value->>'nilai')::numeric) INTO idx_pool,q,v
 FROM jsonb_array_elements(state) WHERE(value->>'gudang',value->>'produk')=(g::text,p::text);
 IF idx_pool>1 THEN
 PERFORM lajur._alokasi_biaya29(q,v,q);
 FOR r IN SELECT value FROM jsonb_array_elements(state) WHERE(value->>'gudang',value->>'produk')=(g::text,p::text) LOOP
 alloc:=alloc||jsonb_build_array(jsonb_build_object('sumber',r->>'id','jumlah',r->>'jumlah','nilai',r->'nilai'));
 END LOOP;
 SELECT coalesce(jsonb_agg(value),'[]') INTO state FROM jsonb_array_elements(state) WHERE(value->>'gudang',value->>'produk')<>(g::text,p::text);
 idx:=idx+1;sid:=lajur._id_biaya29(p_id,idx::text);
 raw:=jsonb_build_object('id',sid,'gudang',g,'produk',p,'jumlah',trim_scale(q)::text,'nilai',v,'hari_asal',p_day,'urutan_asal',p_n,'asal_id',sid);
 sources:=sources||jsonb_build_array(raw);state:=state||jsonb_build_array(raw);
 END IF;
 END IF;
 END LOOP;
 SELECT coalesce(jsonb_agg(jsonb_build_object('sumber',x.id,'jumlah',trim_scale(x.q)::text,'nilai',x.v) ORDER BY x.id),'[]') INTO alloc
 FROM(SELECT value->>'sumber' id,sum((value->>'jumlah')::numeric)q,sum((value->>'nilai')::numeric)v FROM jsonb_array_elements(alloc) GROUP BY value->>'sumber')x;
 RETURN jsonb_build_object('algoritme','remaining-halfup-lastcarry-v1','sumber',sources,'alokasi',alloc);
END $$;

CREATE FUNCTION lajur._rencana_balik_biaya29(p_t uuid,p_asal uuid,p_before bigint)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE d lajur.dokumen_biaya_stok%ROWTYPE;alloc jsonb;
BEGIN
 SELECT * INTO STRICT d FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,id)=(p_t,p_asal);
 -- A source may be rolled into its own Average pool; only outside net use blocks inverse.
 IF EXISTS(SELECT FROM lajur.sumber_biaya_stok s JOIN lajur.alokasi_biaya_stok a ON(a.perusahaan_id,a.sumber_id)=(s.perusahaan_id,s.id)
 JOIN lajur.dokumen_biaya_stok ad ON(ad.perusahaan_id,ad.id)=(a.perusahaan_id,a.dokumen_id)
 WHERE(s.perusahaan_id,s.dokumen_id)=(p_t,p_asal) AND ad.id<>p_asal AND ad.ordinal<p_before
 GROUP BY s.id HAVING sum(a.jumlah)<>0 OR sum(a.nilai)<>0) THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber biaya sudah digunakan oleh transaksi lain; balik transaksi lanjutan terlebih dahulu';END IF;
 WITH actions AS(
 SELECT sumber_id id,-jumlah q,-nilai::numeric v FROM lajur.alokasi_biaya_stok WHERE(perusahaan_id,dokumen_id)=(p_t,p_asal)
 UNION ALL SELECT id,jumlah,nilai FROM lajur.sumber_biaya_stok WHERE(perusahaan_id,dokumen_id)=(p_t,p_asal))
 SELECT coalesce(jsonb_agg(jsonb_build_object('sumber',id,'jumlah',trim_scale(q)::text,'nilai',v) ORDER BY id),'[]') INTO alloc
 FROM(SELECT id,sum(q)q,sum(v)v FROM actions GROUP BY id HAVING sum(q)<>0 OR sum(v)<>0)x;
 RETURN jsonb_build_object('algoritme','remaining-halfup-lastcarry-v1','sumber','[]'::jsonb,'alokasi',alloc);
END $$;

CREATE FUNCTION lajur._generasi_biaya29(p_t uuid,p_mod text,p_doc uuid,p_leg text,p_n bigint)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE method text;d date;prior uuid;state jsonb;moves jsonb;h record;ident uuid;
BEGIN
 SELECT metode INTO STRICT method FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=p_t;
 ident:=lajur._id_biaya29(p_doc,p_leg);state:=lajur._state_biaya29(p_t,p_n);
 IF p_mod='peralihan' THEN
 SELECT tanggal,snapshot INTO d,moves FROM lajur.kebijakan_biaya_stok WHERE(perusahaan_id,id)=(p_t,p_doc);
 SELECT coalesce(jsonb_agg(jsonb_build_object('aksi','terima','gudang',value->>'gudang','produk',value->>'produk','jumlah',value->>'jumlah','nilai',value->'nilai') ORDER BY value->>'gudang',value->>'produk'),'[]') INTO moves FROM jsonb_array_elements(moves->'saldo');
 ELSIF p_mod='transfer' THEN
 SELECT * INTO STRICT h FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(p_t,p_doc);d:=h.tanggal;
 IF h.asal_id IS NOT NULL THEN prior:=lajur._id_biaya29(h.asal_id,'masuk');
 ELSE moves:=jsonb_build_array(jsonb_build_object('aksi','pindah','gudang',h.gudang_asal_id,'tujuan',h.gudang_tujuan_id,'produk',h.produk_id,'jumlah',h.jumlah_dasar::text));END IF;
 ELSIF p_mod='pembelian' THEN
 SELECT * INTO STRICT h FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(p_t,p_doc);d:=h.tanggal;
 IF h.jenis='balik' THEN prior:=lajur._id_biaya29(h.asal_id,'masuk');
 ELSE SELECT jsonb_agg(jsonb_build_object('aksi','terima','gudang',h.gudang_id,'produk',i.produk_id,'jumlah',i.jumlah_dasar::text,'nilai',i.nilai) ORDER BY i.urutan) INTO moves FROM lajur.item_pembelian_barang_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(p_t,p_doc);END IF;
 ELSIF p_mod='awal' THEN
 SELECT * INTO STRICT h FROM lajur.saldo_awal_stok WHERE(perusahaan_id,id)=(p_t,p_doc);d:=h.tanggal;
 IF p_leg='balik' THEN prior:=lajur._id_biaya29(h.asal_id,'masuk');
 ELSE SELECT jsonb_agg(jsonb_build_object('aksi','terima','gudang',h.gudang_id,'produk',i.produk_id,'jumlah',i.jumlah_dasar::text,'nilai',i.nilai) ORDER BY i.urutan) INTO moves FROM lajur.item_saldo_awal_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(p_t,p_doc);END IF;
 ELSIF p_mod='konversi' THEN
 SELECT * INTO STRICT h FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(p_t,p_doc);d:=h.tanggal;
 SELECT jsonb_agg(move ORDER BY rank,product) INTO moves FROM(
 SELECT 0 rank,i.produk_id::text product,jsonb_build_object('aksi','pakai','gudang',h.gudang_id,'produk',i.produk_id,'jumlah',i.jumlah_dasar::text)move FROM lajur.item_konversi_produk i WHERE(i.perusahaan_id,i.dokumen_id,i.jenis)=(p_t,p_doc,'bahan')
 UNION ALL SELECT 1,i.produk_id::text,jsonb_build_object('aksi','terima','gudang',h.gudang_id,'produk',i.produk_id,'jumlah',i.jumlah_dasar::text,'nilai',i.nilai) FROM lajur.item_konversi_produk i WHERE(i.perusahaan_id,i.dokumen_id,i.jenis)=(p_t,p_doc,'hasil'))v;
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Modul sumber biaya belum tersedia';END IF;
 IF prior IS NOT NULL THEN RETURN lajur._rencana_balik_biaya29(p_t,prior,p_n);END IF;
 IF moves IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Item sumber biaya belum lengkap';END IF;
 RETURN lajur._rencana_biaya29(ident,p_n,d,method,state,moves);
END $$;

CREATE FUNCTION lajur._catat_biaya29(p_t uuid,p_mod text,p_doc uuid,p_leg text,p_day date,p_asal uuid DEFAULT NULL)
RETURNS uuid LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE ident uuid:=lajur._id_biaya29(p_doc,p_leg);n bigint;plan jsonb;r jsonb;
BEGIN
 IF NOT EXISTS(SELECT FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=p_t) THEN RETURN NULL;END IF;
 IF EXISTS(SELECT FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,id)=(p_t,ident)) THEN RETURN ident;END IF;
 INSERT INTO lajur.nomor_biaya_stok VALUES(p_t,1) ON CONFLICT(perusahaan_id) DO UPDATE SET terakhir=lajur.nomor_biaya_stok.terakhir+1 RETURNING terakhir INTO n;
 plan:=lajur._generasi_biaya29(p_t,p_mod,p_doc,p_leg,n);
 INSERT INTO lajur.dokumen_biaya_stok VALUES(p_t,ident,n,p_doc,p_mod,p_leg,p_day,p_asal,plan);
 FOR r IN SELECT value FROM jsonb_array_elements(plan->'sumber') LOOP
 INSERT INTO lajur.sumber_biaya_stok VALUES(p_t,(r->>'id')::uuid,ident,(r->>'gudang')::uuid,(r->>'produk')::uuid,(r->>'jumlah')::numeric,
 (r->>'nilai')::numeric,(r->>'hari_asal')::date,(r->>'urutan_asal')::bigint,(r->>'asal_id')::uuid);END LOOP;
 FOR r IN SELECT value FROM jsonb_array_elements(plan->'alokasi') LOOP
 INSERT INTO lajur.alokasi_biaya_stok VALUES(p_t,ident,(r->>'sumber')::uuid,(r->>'jumlah')::numeric,(r->>'nilai')::numeric);END LOOP;
 RETURN ident;
END $$;

-- Unlike payments, every new physical event observes the cutover and preserves old replay semantics.
CREATE FUNCTION lajur._batas_biaya29(p_t uuid,p_day date,p_source uuid,p_mod text,p_before bigint DEFAULT NULL)
RETURNS void LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE k lajur.kebijakan_biaya_stok%ROWTYPE;
BEGIN
 SELECT * INTO k FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=p_t;IF k.id IS NULL THEN RETURN;END IF;
 -- Historical deferred proofs remain valid below the frozen physical frontier.
 IF p_before IS NOT NULL AND p_before<=(k.snapshot->>'ordinal_fisik')::bigint THEN RETURN;END IF;
 IF p_day<k.tanggal THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal mendahului aktivasi sumber biaya persediaan';END IF;
 IF p_source IS NOT NULL AND NOT EXISTS(SELECT FROM lajur.dokumen_biaya_stok WHERE perusahaan_id=p_t AND modul=p_mod AND dokumen_id=p_source AND leg='masuk') THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Transaksi ini menjadi saldo biaya peralihan; koreksi/hapus histori sebelum aktivasi belum tersedia';END IF;
END $$;

CREATE FUNCTION lajur._kutip_transfer_biaya29(p_t uuid,p_gudang uuid,p_produk uuid,p_q numeric,p_ignore uuid,p_before bigint,p_default numeric)
RETURNS numeric LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE k lajur.kebijakan_biaya_stok%ROWTYPE;n bigint;z jsonb;
BEGIN
 SELECT * INTO k FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=p_t;IF k.id IS NULL THEN RETURN p_default;END IF;
 IF p_before IS NOT NULL AND p_before<=(k.snapshot->>'ordinal_fisik')::bigint THEN RETURN p_default;END IF;
 IF p_before IS NOT NULL THEN SELECT d.ordinal INTO n FROM lajur.dokumen_biaya_stok d JOIN lajur.transfer_stok h ON(h.perusahaan_id,h.id)=(d.perusahaan_id,d.dokumen_id)
 WHERE d.perusahaan_id=p_t AND d.modul='transfer' AND h.ordinal=p_before;END IF;
 z:=lajur._pakai_biaya29(lajur._state_biaya29(p_t,n,p_ignore),p_gudang,p_produk,p_q,k.metode);
 RETURN(z->>'nilai')::numeric;
END $$;

CREATE FUNCTION lajur._kontrol_biaya29(p_t uuid) RETURNS void LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
BEGIN
 IF EXISTS(WITH cost AS(SELECT(value->>'gudang')::uuid g,(value->>'produk')::uuid p,sum((value->>'jumlah')::numeric)q,sum((value->>'nilai')::numeric)v
 FROM jsonb_array_elements(lajur._state_biaya29(p_t)) GROUP BY 1,2),stock AS(SELECT gudang_id g,produk_id p,sum(perubahan_jumlah)q,sum(perubahan_nilai)v
 FROM lajur.peristiwa_stok WHERE perusahaan_id=p_t GROUP BY 1,2)
 SELECT FROM stock FULL JOIN cost USING(g,p) WHERE(coalesce(stock.q,0),coalesce(stock.v,0)) IS DISTINCT FROM(coalesce(cost.q,0),coalesce(cost.v,0)))
 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber biaya tidak sesuai jumlah/nilai ledger stok';END IF;
 IF EXISTS(SELECT FROM jsonb_array_elements(lajur._state_biaya29(p_t)) WHERE(value->>'jumlah')::numeric<=0 OR(value->>'nilai')::numeric<0) THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber biaya negatif atau nilai tanpa jumlah';END IF;
END $$;

CREATE FUNCTION lajur.jaga_dokumen_biaya29() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE d lajur.dokumen_biaya_stok%ROWTYPE;plan jsonb;actual jsonb;saved jsonb;day date;parent uuid;leg text;row_expected jsonb;match_count integer;
BEGIN
 IF TG_TABLE_NAME='dokumen_biaya_stok' THEN SELECT * INTO STRICT d FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.id);
 ELSE SELECT * INTO STRICT d FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.dokumen_id);END IF;
 -- The immutable header's mandatory full proof closes the entire actual set.
 -- A child inserted afterwards must match one expected row exactly; its immediate
 -- PK then prevents adding a second copy. This also closes empty/old plans and
 -- selective SET CONSTRAINTS timing, without trusting a session/GUC proof cache.
 IF TG_TABLE_NAME='sumber_biaya_stok' THEN
 SELECT count(*),min(value::text)::jsonb INTO match_count,row_expected FROM jsonb_array_elements(d.rencana->'sumber') WHERE value->>'id'=NEW.id::text;
 actual:=jsonb_build_object('id',NEW.id,'gudang',NEW.gudang_id,'produk',NEW.produk_id,'jumlah',trim_scale(NEW.jumlah)::text,'nilai',NEW.nilai,
 'hari_asal',NEW.hari_asal,'urutan_asal',NEW.urutan_asal,'asal_id',NEW.asal_id);
 IF match_count<>1 OR actual IS DISTINCT FROM row_expected THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Baris sumber biaya tidak sama dengan rencana immutable dokumen';END IF;
 RETURN NULL;
 ELSIF TG_TABLE_NAME='alokasi_biaya_stok' THEN
 SELECT count(*),min(value::text)::jsonb INTO match_count,row_expected FROM jsonb_array_elements(d.rencana->'alokasi') WHERE value->>'sumber'=NEW.sumber_id::text;
 actual:=jsonb_build_object('sumber',NEW.sumber_id,'jumlah',trim_scale(NEW.jumlah)::text,'nilai',NEW.nilai);
 IF match_count<>1 OR actual IS DISTINCT FROM row_expected THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Baris alokasi biaya tidak sama dengan rencana immutable dokumen';END IF;
 RETURN NULL;
 END IF;
 IF d.modul='peralihan' THEN
 SELECT tanggal,NULL::uuid,'masuk' INTO STRICT day,parent,leg FROM lajur.kebijakan_biaya_stok WHERE(perusahaan_id,id)=(d.perusahaan_id,d.dokumen_id);
 ELSIF d.modul='awal' THEN
 SELECT tanggal,CASE WHEN d.leg='balik' THEN lajur._id_biaya29(asal_id,'masuk') ELSE NULL END,d.leg INTO STRICT day,parent,leg FROM lajur.saldo_awal_stok WHERE(perusahaan_id,id)=(d.perusahaan_id,d.dokumen_id);
 IF d.leg='balik' AND parent IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Opening asal tidak mempunyai leg pembalik';END IF;
 ELSIF d.modul='transfer' THEN
 SELECT tanggal,CASE WHEN asal_id IS NULL THEN NULL ELSE lajur._id_biaya29(asal_id,'masuk') END,CASE WHEN asal_id IS NULL THEN 'masuk' ELSE 'balik' END INTO STRICT day,parent,leg FROM lajur.transfer_stok WHERE(perusahaan_id,id)=(d.perusahaan_id,d.dokumen_id);
 ELSIF d.modul='pembelian' THEN
 SELECT tanggal,CASE WHEN jenis='balik' THEN lajur._id_biaya29(asal_id,'masuk') ELSE NULL END,CASE WHEN jenis='balik' THEN 'balik' ELSE 'masuk' END INTO STRICT day,parent,leg FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id)=(d.perusahaan_id,d.dokumen_id);
 ELSE SELECT tanggal,NULL::uuid,'masuk' INTO STRICT day,parent,leg FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(d.perusahaan_id,d.dokumen_id);
 END IF;
 IF(d.id,d.tanggal,d.asal_id,d.leg) IS DISTINCT FROM(lajur._id_biaya29(d.dokumen_id,leg),day,parent,leg) THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas/tanggal/parent sumber biaya tidak sesuai dokumen fisik';END IF;
 plan:=lajur._generasi_biaya29(d.perusahaan_id,d.modul,d.dokumen_id,d.leg,d.ordinal);
 SELECT jsonb_build_object('algoritme','remaining-halfup-lastcarry-v1','sumber',(SELECT coalesce(jsonb_agg(jsonb_build_object('id',s.id,'gudang',s.gudang_id,'produk',s.produk_id,'jumlah',trim_scale(s.jumlah)::text,'nilai',s.nilai,
 'hari_asal',s.hari_asal,'urutan_asal',s.urutan_asal,'asal_id',s.asal_id) ORDER BY s.id),'[]') FROM lajur.sumber_biaya_stok s WHERE(s.perusahaan_id,s.dokumen_id)=(d.perusahaan_id,d.id)),
 'alokasi',(SELECT coalesce(jsonb_agg(jsonb_build_object('sumber',a.sumber_id,'jumlah',trim_scale(a.jumlah)::text,'nilai',a.nilai) ORDER BY a.sumber_id),'[]') FROM lajur.alokasi_biaya_stok a WHERE(a.perusahaan_id,a.dokumen_id)=(d.perusahaan_id,d.id))) INTO actual;
 -- Source IDs are content-independent deterministic operation children; compare in ID order.
 SELECT plan||jsonb_build_object('sumber',coalesce(jsonb_agg(value ORDER BY value->>'id'),'[]')) INTO plan FROM jsonb_array_elements(plan->'sumber');
 SELECT d.rencana||jsonb_build_object('sumber',coalesce(jsonb_agg(value ORDER BY value->>'id'),'[]')) INTO saved FROM jsonb_array_elements(d.rencana->'sumber');
 IF actual IS DISTINCT FROM plan OR saved IS DISTINCT FROM plan THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti sumber/alokasi biaya tidak sesuai rencana kanonis';END IF;
 IF (SELECT terakhir FROM lajur.nomor_biaya_stok WHERE perusahaan_id=d.perusahaan_id) IS DISTINCT FROM(SELECT max(ordinal) FROM lajur.dokumen_biaya_stok WHERE perusahaan_id=d.perusahaan_id)
 OR EXISTS(SELECT FROM generate_series(1,(SELECT max(ordinal) FROM lajur.dokumen_biaya_stok WHERE perusahaan_id=d.perusahaan_id)) n WHERE NOT EXISTS(SELECT FROM lajur.dokumen_biaya_stok WHERE perusahaan_id=d.perusahaan_id AND ordinal=n)) THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Urutan biaya tidak lengkap';END IF;
 PERFORM lajur._kontrol_biaya29(d.perusahaan_id);RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER bukti_biaya AFTER INSERT ON lajur.dokumen_biaya_stok DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_dokumen_biaya29();
CREATE CONSTRAINT TRIGGER bukti_sumber_biaya AFTER INSERT ON lajur.sumber_biaya_stok DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_dokumen_biaya29();
CREATE CONSTRAINT TRIGGER bukti_alokasi_biaya AFTER INSERT ON lajur.alokasi_biaya_stok DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_dokumen_biaya29();

CREATE FUNCTION lajur._snapshot_kebijakan_biaya29(p_id uuid,p_method text,p_day date,p_proof boolean)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;balances jsonb;display_rows jsonb;controls jsonb;frontier bigint;openings jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF p_id IS NULL OR p_method IS NULL OR p_method NOT IN('FIFO','AVERAGE') OR p_day IS DISTINCT FROM(CURRENT_TIMESTAMP AT TIME ZONE 'Asia/Jakarta')::date THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih FIFO atau rata-rata dan tanggal aktivasi hari ini';END IF;
 IF NOT p_proof AND EXISTS(SELECT FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Metode sudah diaktifkan; perubahan kebijakan belum tersedia';END IF;
 IF EXISTS(SELECT FROM lajur.peristiwa_stok WHERE perusahaan_id=t AND tanggal>p_day) THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Ada aktivitas stok setelah tanggal aktivasi';END IF;
 IF EXISTS(SELECT FROM lajur.peristiwa_stok WHERE perusahaan_id=t GROUP BY gudang_id,produk_id HAVING sum(perubahan_jumlah)<0 OR sum(perubahan_nilai)<0 OR(sum(perubahan_jumlah)=0 AND sum(perubahan_nilai)<>0)
 OR scale(sum(perubahan_jumlah))>6 OR sum(perubahan_nilai)<>trunc(sum(perubahan_nilai))) THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Saldo jumlah/nilai perlu diperiksa di Kartu Stok sebelum aktivasi';END IF;
 SELECT coalesce(max(ordinal),0) INTO frontier FROM lajur.dokumen_fisik_stok WHERE perusahaan_id=t;
 SELECT coalesce(jsonb_agg(id ORDER BY id),'[]') INTO openings FROM lajur.saldo_awal_stok WHERE perusahaan_id=t;
 WITH totals AS(SELECT gudang_id,produk_id,sum(perubahan_jumlah)q,sum(perubahan_nilai)v FROM lajur.peristiwa_stok WHERE perusahaan_id=t GROUP BY gudang_id,produk_id HAVING sum(perubahan_jumlah)>0)
 SELECT coalesce(jsonb_agg(jsonb_build_object('gudang',s.gudang_id,'produk',s.produk_id,'jumlah',trim_scale(s.q)::text,'nilai',s.v::text,'akun',f.akun_persediaan) ORDER BY s.gudang_id,s.produk_id),'[]'),
 coalesce(jsonb_agg(jsonb_build_object('gudang',jsonb_build_object('id',g.id,'kode',g.kode,'nama',g.nama),'produk',jsonb_build_object('id',p.id,'sku',p.sku,'nama',p.nama),'jumlah',trim_scale(s.q)::text,'nilai',s.v::text) ORDER BY s.gudang_id,s.produk_id),'[]') INTO balances,display_rows
 FROM totals s JOIN lajur.gudang g ON(g.perusahaan_id,g.id)=(t,s.gudang_id) JOIN lajur.produk p ON(p.perusahaan_id,p.id)=(t,s.produk_id)
 JOIN lajur.profil_persediaan f ON(f.perusahaan_id,f.produk_id)=(t,s.produk_id);
 WITH accounts AS(SELECT akun_persediaan kode FROM lajur.profil_persediaan WHERE perusahaan_id=t UNION SELECT akun_persediaan FROM lajur.peristiwa_stok WHERE perusahaan_id=t),
 stock AS(SELECT akun_persediaan kode,sum(perubahan_nilai)v FROM lajur.peristiwa_stok WHERE perusahaan_id=t GROUP BY akun_persediaan),
 gl AS(SELECT b.akun kode,sum(b.debit::numeric-b.kredit::numeric)v FROM lajur.baris_jurnal b JOIN lajur.jurnal j ON(j.perusahaan_id,j.id)=(b.perusahaan_id,b.jurnal_id) WHERE b.perusahaan_id=t AND j.tanggal<=p_day GROUP BY b.akun)
 SELECT coalesce(jsonb_agg(jsonb_build_object('akun',a.kode,'nama',r.nama,'stok',coalesce(s.v,0)::text,'gl',coalesce(g.v,0)::text,'selisih',(coalesce(g.v,0)-coalesce(s.v,0))::text) ORDER BY a.kode),'[]') INTO controls
 FROM accounts a JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(t,a.kode) LEFT JOIN stock s ON s.kode=a.kode LEFT JOIN gl g ON g.kode=a.kode;
 RETURN jsonb_build_object('id',p_id,'perusahaan',t,'pengguna',a,'metode',p_method,'tanggal',p_day,'cakupan','produk-gudang','algoritme','remaining-halfup-lastcarry-v1',
 'ordinal_fisik',frontier,'opening_ids',openings,'saldo',balances,'pasangan',display_rows,'kontrol',controls);
END $$;

CREATE FUNCTION lajur.snapshot_kebijakan_biaya29(p_id uuid,p_method text,p_day date)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT lajur._snapshot_kebijakan_biaya29(p_id,p_method,p_day,false)
$$;

CREATE FUNCTION lajur.jaga_kebijakan_biaya29() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE want jsonb;d lajur.dokumen_biaya_stok%ROWTYPE;BEGIN
 want:=lajur._snapshot_kebijakan_biaya29(NEW.id,NEW.metode,NEW.tanggal,true);
 IF NEW.waktu<>CURRENT_TIMESTAMP OR NEW.snapshot IS DISTINCT FROM want OR NEW.pengguna_id<>(SELECT pengguna_id FROM lajur.konteks())
 OR NEW.payload IS DISTINCT FROM jsonb_build_object('id',NEW.id,'permintaan',NEW.permintaan_id,'fingerprint',encode(sha256(convert_to(want::text,'UTF8')),'hex'),'metode',NEW.metode,'tanggal',NEW.tanggal)
 OR NEW.tanggal IS DISTINCT FROM(NEW.waktu AT TIME ZONE 'Asia/Jakarta')::date THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Bukti aktivasi metode/frontier biaya tidak sesuai';END IF;
 SELECT * INTO STRICT d FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg)=(NEW.perusahaan_id,'peralihan',NEW.id,'masuk');
 IF d.ordinal<>1 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Peralihan harus menjadi sumber biaya pertama';END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER bukti_kebijakan_biaya AFTER INSERT ON lajur.kebijakan_biaya_stok DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_kebijakan_biaya29();

CREATE FUNCTION lajur.simpan_kebijakan_biaya29(p_id uuid,p_key uuid,p_fp text,p_method text,p_day date)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;body jsonb;known lajur.kebijakan_biaya_stok%ROWTYPE;snap jsonb;
BEGIN
 PERFORM lajur.awal_manufaktur28();PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 body:=jsonb_build_object('id',p_id,'permintaan',p_key,'fingerprint',p_fp,'metode',p_method,'tanggal',p_day);
 SELECT * INTO known FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t AND(id=p_id OR permintaan_id=p_key);
 IF known.id IS NOT NULL THEN IF(known.id,known.permintaan_id,known.pengguna_id,known.payload) IS DISTINCT FROM(p_id,p_key,a,body) THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas aktivasi sudah digunakan';END IF;RETURN known.id;END IF;
 IF p_id IS NULL OR p_key IS NULL OR p_id=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas/fingerprint aktivasi tidak sah';END IF;
 PERFORM pg_advisory_xact_lock(7146094,hashtext(t::text));
 -- Writer stock shared policy locks are taken before their request/pair locks.
 SELECT * INTO known FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;
 IF known.id IS NOT NULL THEN
 IF(known.id,known.permintaan_id,known.pengguna_id,known.payload) IS NOT DISTINCT FROM(p_id,p_key,a,body) THEN RETURN known.id;END IF;
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Metode sudah diaktifkan oleh permintaan lain';END IF;
 PERFORM pg_advisory_xact_lock(7146071,hashtext(t::text||'/'||p_key::text));
 PERFORM lajur.validasi_request_stok26(t,ARRAY[p_key]);PERFORM lajur.cek_identitas_stok26(t,ARRAY[p_id],true);
 snap:=lajur.snapshot_kebijakan_biaya29(p_id,p_method,p_day);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo atau konteks berubah; periksa dampak aktivasi terbaru';END IF;
 INSERT INTO lajur.kebijakan_biaya_stok VALUES(t,p_id,p_key,p_method,p_day,a,body,snap,CURRENT_TIMESTAMP);
 PERFORM lajur._catat_biaya29(t,'peralihan',p_id,'masuk',p_day);
 RETURN p_id;
END $$;

CREATE FUNCTION lajur.ikuti_biaya_stok29() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE k lajur.kebijakan_biaya_stok%ROWTYPE;mod text;source uuid;leg text:='masuk';
BEGIN
 SELECT * INTO k FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=NEW.perusahaan_id;IF k.id IS NULL THEN RETURN NULL;END IF;
 IF TG_TABLE_NAME='saldo_awal_stok' THEN
 -- Baseline openings listed in the activation snapshot are historical, never replayed into sources.
 IF k.snapshot->'opening_ids' ? NEW.id::text THEN RETURN NULL;END IF;
 PERFORM lajur._batas_biaya29(NEW.perusahaan_id,NEW.tanggal,NEW.asal_id,'awal');
 IF NEW.asal_id IS NOT NULL THEN PERFORM lajur._catat_biaya29(NEW.perusahaan_id,'awal',NEW.id,'balik',NEW.tanggal,lajur._id_biaya29(NEW.asal_id,'masuk'));END IF;
 PERFORM lajur._catat_biaya29(NEW.perusahaan_id,'awal',NEW.id,'masuk',NEW.tanggal);
 ELSIF TG_TABLE_NAME='pembelian_barang_stok' THEN
 IF NEW.ordinal<=(k.snapshot->>'ordinal_fisik')::bigint THEN RETURN NULL;END IF;
 IF NEW.jenis='balik' THEN source:=NEW.asal_id;leg:='balik';END IF;
 PERFORM lajur._batas_biaya29(NEW.perusahaan_id,NEW.tanggal,source,'pembelian');
 PERFORM lajur._catat_biaya29(NEW.perusahaan_id,'pembelian',NEW.id,leg,NEW.tanggal,CASE WHEN source IS NULL THEN NULL ELSE lajur._id_biaya29(source,'masuk') END);
 ELSE
 IF NEW.ordinal<=(k.snapshot->>'ordinal_fisik')::bigint THEN RETURN NULL;END IF;
 IF NEW.asal_id IS NOT NULL THEN source:=NEW.asal_id;leg:='balik';END IF;
 PERFORM lajur._batas_biaya29(NEW.perusahaan_id,NEW.tanggal,source,'transfer');
 PERFORM lajur._catat_biaya29(NEW.perusahaan_id,'transfer',NEW.id,leg,NEW.tanggal,CASE WHEN source IS NULL THEN NULL ELSE lajur._id_biaya29(source,'masuk') END);
 END IF;
 RETURN NULL;
END $$;
CREATE TRIGGER biaya_transfer AFTER INSERT ON lajur.transfer_stok FOR EACH ROW EXECUTE FUNCTION lajur.ikuti_biaya_stok29();
CREATE CONSTRAINT TRIGGER biaya_opening AFTER INSERT ON lajur.saldo_awal_stok DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.ikuti_biaya_stok29();
CREATE CONSTRAINT TRIGGER biaya_pembelian AFTER INSERT ON lajur.pembelian_barang_stok DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.ikuti_biaya_stok29();

CREATE TABLE lajur.nomor_konversi_produk(perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),tahun smallint NOT NULL CHECK(tahun BETWEEN 1 AND 9999),terakhir bigint NOT NULL CHECK(terakhir>0),PRIMARY KEY(perusahaan_id,tahun));
CREATE TABLE lajur.konversi_produk(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,nomor text NOT NULL CHECK(nomor~'^KP-[0-9]{4}-[1-9][0-9]*$'),ordinal bigint NOT NULL CHECK(ordinal>0),
 tanggal date NOT NULL CHECK(isfinite(tanggal)),gudang_id uuid NOT NULL,produk_id uuid NOT NULL,revisi_formula integer NOT NULL CHECK(revisi_formula>0),
 referensi text NOT NULL CHECK(referensi=btrim(referensi) AND length(referensi)<=240 AND referensi!~'[[:cntrl:]]'),
 snapshot jsonb NOT NULL,payload jsonb NOT NULL,jurnal_id uuid,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,ordinal),UNIQUE(perusahaan_id,nomor),UNIQUE(perusahaan_id,jurnal_id),
 FOREIGN KEY(perusahaan_id,gudang_id) REFERENCES lajur.gudang(perusahaan_id,id),FOREIGN KEY(perusahaan_id,produk_id) REFERENCES lajur.produk_manufaktur(perusahaan_id,produk_id),
 FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),CHECK(id<>permintaan_id AND(jurnal_id IS NULL OR jurnal_id=id))
);
CREATE INDEX konversi_produk_daftar ON lajur.konversi_produk(perusahaan_id,tanggal DESC,ordinal DESC);
CREATE TABLE lajur.item_konversi_produk(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,urutan smallint NOT NULL CHECK(urutan BETWEEN 1 AND 21),
 jenis text NOT NULL CHECK(jenis IN('bahan','hasil')),produk_id uuid NOT NULL,jumlah_dasar numeric NOT NULL CHECK(jumlah_dasar>0 AND jumlah_dasar<=1000000000 AND scale(jumlah_dasar)<=6),
 nilai bigint NOT NULL CHECK(nilai BETWEEN 0 AND 100000000000000),akun_persediaan text NOT NULL,snapshot jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,urutan),FOREIGN KEY(perusahaan_id,dokumen_id) REFERENCES lajur.konversi_produk(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,produk_id) REFERENCES lajur.profil_persediaan(perusahaan_id,produk_id),FOREIGN KEY(perusahaan_id,akun_persediaan) REFERENCES lajur.rekening(perusahaan_id,kode),
 CHECK(jenis='bahan' AND urutan<=20 OR jenis='hasil' AND urutan=21)
);
DO $rls$ DECLARE tab text;BEGIN
 FOREACH tab IN ARRAY ARRAY['konversi_produk','item_konversi_produk','nomor_konversi_produk'] LOOP
 EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',tab);EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',tab);
 EXECUTE format('CREATE POLICY batas_perusahaan ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',tab);
 IF tab<>'nomor_konversi_produk' THEN EXECUTE format('CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',tab);END IF;
 EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC',tab);END LOOP;
END $rls$;

CREATE FUNCTION lajur._snapshot_konversi29(p_id uuid,p_gudang uuid,p_hari date,p_produk uuid,p_revisi integer,p_ref text,p_jumlah numeric,p_satuan text,p_bahan jsonb,p_biaya jsonb,p_before bigint,p_cost_before bigint)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;k lajur.kebijakan_biaya_stok%ROWTYPE;f lajur.produk_manufaktur%ROWTYPE;g lajur.gudang%ROWTYPE;
 raw jsonb;item jsonb;meta jsonb;out_meta jsonb;actual jsonb:='[]';rincian jsonb:='[]';line_no integer:=0;grouped jsonb;bahan jsonb:='[]';costs jsonb:='[]';
 state jsonb;used jsonb;bs jsonb;out_bs jsonb;periods jsonb;lines jsonb;qty numeric;qb numeric;output_q numeric;self_q numeric;self_v numeric;v numeric;total numeric:=0;expense numeric:=0;account lajur.rekening%ROWTYPE;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF p_id IS NULL OR p_gudang IS NULL OR p_produk IS NULL OR p_revisi IS NULL OR p_ref IS NULL OR p_ref<>btrim(p_ref) OR length(p_ref)>240 OR p_ref~'[[:cntrl:]]'
 OR p_hari IS NULL OR NOT isfinite(p_hari) OR p_hari<'0001-01-01' OR p_hari>'9999-12-31' OR p_jumlah IS NULL OR p_jumlah IN('NaN'::numeric,'Infinity'::numeric,'-Infinity'::numeric)
 OR p_jumlah<=0 OR p_jumlah>1000000000 OR scale(p_jumlah)>6 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa gudang, formula, jumlah hasil, tanggal dan referensi';END IF;
 SELECT * INTO k FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=t;
 IF k.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih dan aktifkan metode biaya di Pengaturan sebelum konversi';END IF;
 PERFORM lajur._batas_biaya29(t,p_hari,NULL,'konversi');
 SELECT * INTO f FROM lajur.produk_manufaktur WHERE(perusahaan_id,produk_id)=(t,p_produk);
 IF f.revisi IS DISTINCT FROM p_revisi THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Formula berubah; pilih versi terbaru dan periksa bahan aktual';END IF;
 IF jsonb_array_length(f.snapshot->'hasil_samping')<>0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Konversi dengan hasil samping belum didukung; aturan alokasi nilainya belum ditetapkan';END IF;
 SELECT * INTO g FROM lajur.gudang WHERE(perusahaan_id,id)=(t,p_gudang) AND aktif;IF g.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih gudang aktif milik perusahaan';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka) ORDER BY id) INTO periods FROM lajur.periode WHERE perusahaan_id=t AND p_hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal harus dalam tepat satu periode terbuka';END IF;
 IF jsonb_typeof(p_bahan) IS DISTINCT FROM 'array' OR jsonb_array_length(p_bahan) NOT BETWEEN 1 AND 20
 OR jsonb_typeof(p_biaya) IS DISTINCT FROM 'array' OR jsonb_array_length(p_biaya)>20 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa baris bahan aktual dan biaya produksi';END IF;
 out_meta:=lajur.snapshot_barang_stok26(t,p_produk,p_satuan);output_q:=lajur.konversi_jumlah_stok26(p_jumlah,(out_meta->>'rasio_satuan')::numeric,(out_meta->>'rasio_dasar')::numeric);
 FOR raw IN SELECT value FROM jsonb_array_elements(p_bahan) LOOP
 line_no:=line_no+1;
 IF jsonb_typeof(raw) IS DISTINCT FROM 'object' OR NOT(raw?&ARRAY['produk','satuan','jumlah']) OR raw-ARRAY['produk','satuan','jumlah']::text[]<>'{}'
 OR jsonb_typeof(raw->'jumlah') IS DISTINCT FROM 'string' OR raw->>'jumlah'!~'^[0-9]{1,10}([.][0-9]{1,6})?$' THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa barang bahan aktual; jumlah maksimal enam desimal';END IF;
 qty:=(raw->>'jumlah')::numeric;IF qty>1000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah bahan melebihi batas';END IF;
 IF qty=0 THEN
 -- A zero optional component has no accounting event, but still validates its unit.
 meta:=lajur.baris_manufaktur28(t,(raw->>'produk')::uuid,raw->>'satuan','0',p_produk,p_revisi,false);
 ELSE
 meta:=lajur.snapshot_barang_stok26(t,(raw->>'produk')::uuid,raw->>'satuan');
 qb:=lajur.konversi_jumlah_stok26(qty,(meta->>'rasio_satuan')::numeric,(meta->>'rasio_dasar')::numeric);
 actual:=actual||jsonb_build_array(meta||jsonb_build_object('jumlah_dasar',trim_scale(qb)::text));
 END IF;
 IF qty=0 THEN qb:=0;END IF;
 rincian:=rincian||jsonb_build_array(meta||jsonb_build_object('urutan',line_no,'jumlah',trim_scale(qty)::text,'jumlah_dasar',trim_scale(qb)::text));
 END LOOP;
 IF jsonb_array_length(actual)=0 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Konversi memerlukan paling sedikit satu bahan dengan jumlah positif';END IF;
 state:=lajur._state_biaya29(t,p_cost_before);
 FOR meta IN SELECT min(value::text)::jsonb||jsonb_build_object('satuan',value->>'dasar','rasio_satuan','1','rasio_dasar','1','jumlah',trim_scale(sum((value->>'jumlah_dasar')::numeric))::text,'jumlah_dasar',trim_scale(sum((value->>'jumlah_dasar')::numeric))::text)
 FROM jsonb_array_elements(actual) GROUP BY value->>'produk',value->>'dasar' ORDER BY value->>'produk' LOOP
 meta:=meta||jsonb_build_object('nama_satuan',(SELECT nama FROM lajur.satuan WHERE(perusahaan_id,kode)=(t,meta->>'dasar')));
 qty:=(meta->>'jumlah_dasar')::numeric;IF qty>1000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Total bahan per barang melebihi batas';END IF;
 bs:=lajur._saldo_transfer25(t,p_gudang,(meta->>'produk')::uuid,p_id,p_before);
 IF(bs->>'terakhir')::date>p_hari THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Ada aktivitas stok lebih baru; periksa tanggal konversi';END IF;
 IF(bs->>'jumlah')::numeric<qty THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE=format('Stok %s · %s di gudang %s tidak cukup: bahan bruto %s %s, saldo %s %s. Hasil konversi belum menambah bahan.',meta->>'sku',meta->>'nama',g.kode,replace(trim_scale(qty)::text,'.',','),meta->>'dasar',replace(bs->>'jumlah','.',','),meta->>'dasar');END IF;
 IF((bs->>'jumlah')::numeric,(bs->>'nilai')::numeric) IS DISTINCT FROM(
 (SELECT coalesce(sum((value->>'jumlah')::numeric),0) FROM jsonb_array_elements(state) WHERE(value->>'gudang',value->>'produk')=(p_gudang::text,meta->>'produk')),
 (SELECT coalesce(sum((value->>'nilai')::numeric),0) FROM jsonb_array_elements(state) WHERE(value->>'gudang',value->>'produk')=(p_gudang::text,meta->>'produk'))) THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Dasar biaya tidak cocok dengan ledger stok; periksa rekonsiliasi sebelum konversi';END IF;
 used:=lajur._pakai_biaya29(state,p_gudang,(meta->>'produk')::uuid,qty,k.metode);state:=used->'sisa';v:=(used->>'nilai')::numeric;total:=total+v;
 bahan:=bahan||jsonb_build_array(meta||jsonb_build_object('nilai',v,'saldo',bs,'sesudah_jumlah',trim_scale((bs->>'jumlah')::numeric-qty)::text,'sesudah_nilai',((bs->>'nilai')::numeric-v)::text,'sumber',used->'alokasi'));
 END LOOP;
 FOR raw IN SELECT value FROM jsonb_array_elements(p_biaya) LOOP
 IF jsonb_typeof(raw) IS DISTINCT FROM 'object' OR NOT(raw?&ARRAY['akun','nilai']) OR raw-ARRAY['akun','nilai']::text[]<>'{}' OR jsonb_typeof(raw->'nilai') IS DISTINCT FROM 'number' OR raw->>'nilai'!~'^[0-9]{1,15}$' THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Konfirmasikan biaya produksi aktual dalam nilai minor yang sah';END IF;
 v:=(raw->>'nilai')::numeric;expense:=expense+v;
 SELECT * INTO account FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,raw->>'akun') AND aktif AND kategori='beban' AND saldo_normal='debit'
 AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(t,raw->>'akun') AND c.aktif);
 IF account.kode IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun biaya produksi aktif yang dapat diposting';END IF;
 costs:=costs||jsonb_build_array(jsonb_build_object('akun',account.kode,'nama',account.nama,'nilai',v));END LOOP;
 IF expense+total>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai hasil konversi melebihi batas jurnal';END IF;
 out_bs:=lajur._saldo_transfer25(t,p_gudang,p_produk,p_id,p_before);
 IF(out_bs->>'terakhir')::date>p_hari THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Ada aktivitas hasil yang lebih baru; periksa tanggal konversi';END IF;
 WITH rawlines AS(SELECT out_meta->>'akun_persediaan' kode,total+expense signed UNION ALL SELECT value->>'akun_persediaan',-(value->>'nilai')::numeric FROM jsonb_array_elements(bahan)
 UNION ALL SELECT value->>'akun',-(value->>'nilai')::numeric FROM jsonb_array_elements(costs)),grouped AS(SELECT kode,sum(signed)v FROM rawlines GROUP BY kode HAVING sum(signed)<>0)
 SELECT coalesce(jsonb_agg(jsonb_build_object('akun',grouped.kode,'nama',r.nama,'debit',greatest(grouped.v,0),'kredit',greatest(-grouped.v,0)) ORDER BY grouped.kode),'[]') INTO lines FROM grouped JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(t,grouped.kode);
 SELECT coalesce(sum((value->>'jumlah_dasar')::numeric),0),coalesce(sum((value->>'nilai')::numeric),0) INTO self_q,self_v FROM jsonb_array_elements(bahan) WHERE value->>'produk'=p_produk::text;
 RETURN jsonb_build_object('id',p_id,'perusahaan',t,'pengguna',a,'tanggal',p_hari,'referensi',p_ref,'metode',k.metode,'kebijakan',k.id,'algoritme','remaining-halfup-lastcarry-v1','periode',periods,
 'gudang',jsonb_build_object('id',g.id,'kode',g.kode,'nama',g.nama,'revisi',g.revisi,'lokasi_fisik',g.lokasi_fisik),
 'formula',jsonb_build_object('produk',p_produk,'sku',f.snapshot->'produk'->>'sku','nama',f.snapshot->'produk'->>'nama','revisi',p_revisi,'snapshot',f.snapshot),
 'rincian_bahan',rincian,'bahan',bahan,'hasil',out_meta||jsonb_build_object('jumlah',trim_scale(p_jumlah)::text,'jumlah_dasar',trim_scale(output_q)::text,'nilai',total+expense,'saldo',out_bs,'sesudah_jumlah',trim_scale((out_bs->>'jumlah')::numeric-self_q+output_q)::text,'sesudah_nilai',((out_bs->>'nilai')::numeric-self_v+total+expense)::text),
 'biaya',costs,'total_bahan',total,'total_biaya',expense,'total_hasil',total+expense,'jurnal',lines);
END $$;
CREATE FUNCTION lajur.snapshot_konversi29(p_id uuid,p_gudang uuid,p_hari date,p_produk uuid,p_revisi integer,p_ref text,p_jumlah numeric,p_satuan text,p_bahan jsonb,p_biaya jsonb)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
 SELECT lajur._snapshot_konversi29(p_id,p_gudang,p_hari,p_produk,p_revisi,p_ref,p_jumlah,p_satuan,p_bahan,p_biaya,NULL,NULL)
$$;

CREATE FUNCTION lajur.simpan_konversi29(p_id uuid,p_key uuid,p_fp text,p_gudang uuid,p_hari date,p_produk uuid,p_revisi integer,p_ref text,p_jumlah numeric,p_satuan text,p_bahan jsonb,p_biaya jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;body jsonb;known lajur.konversi_produk%ROWTYPE;ids uuid[];mk bigint;h integer;pid uuid;snap jsonb;lines jsonb;item jsonb;
 j uuid;n bigint;num bigint;year smallint;idx smallint:=0;
BEGIN
 PERFORM lajur.awal_manufaktur28();PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 body:=jsonb_build_object('id',p_id,'permintaan',p_key,'fingerprint',p_fp,'gudang',p_gudang,'tanggal',p_hari,'produk',p_produk,'revisi',p_revisi,'referensi',p_ref,'jumlah',p_jumlah,'satuan',p_satuan,'bahan',p_bahan,'biaya',p_biaya);
 SELECT * INTO known FROM lajur.konversi_produk WHERE perusahaan_id=t AND(id=p_id OR permintaan_id=p_key);
 IF known.id IS NOT NULL THEN IF(known.id,known.permintaan_id,known.pengguna_id,known.payload) IS DISTINCT FROM(p_id,p_key,a,body) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas konversi sudah digunakan dengan isian berbeda';END IF;RETURN known.id;END IF;
 IF p_id IS NULL OR p_key IS NULL OR p_id=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas/fingerprint konversi tidak valid';END IF;
 PERFORM lajur.kunci_request_stok26(t,ARRAY[p_key]);
 SELECT * INTO known FROM lajur.konversi_produk WHERE perusahaan_id=t AND(id=p_id OR permintaan_id=p_key);
 IF known.id IS NOT NULL THEN IF(known.id,known.permintaan_id,known.pengguna_id,known.payload) IS NOT DISTINCT FROM(p_id,p_key,a,body) THEN RETURN known.id;END IF;
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan';END IF;
 PERFORM lajur.validasi_request_stok26(t,ARRAY[p_key]);PERFORM lajur.kunci_dokumen_stok26(t,ARRAY[p_id],ARRAY[]::uuid[]);
 SELECT array_agg(DISTINCT id ORDER BY id) INTO ids FROM(SELECT p_produk id UNION ALL SELECT(value->>'produk')::uuid FROM jsonb_array_elements(p_bahan))v;
 FOR mk IN SELECT DISTINCT k FROM(SELECT hashtextextended(t::text||p_gudang::text,22) k UNION ALL SELECT hashtextextended(t::text||x::text,5) FROM unnest(ids)x)v ORDER BY k LOOP PERFORM pg_advisory_xact_lock(mk);END LOOP;
 PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,p_gudang) FOR UPDATE;
 FOREACH pid IN ARRAY ids LOOP
 PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(t,pid) FOR UPDATE;
 PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,pid) FOR UPDATE;
 END LOOP;
 FOR h IN SELECT DISTINCT hashtext(t::text||'/'||p_gudang::text||'/'||x::text) FROM unnest(ids)x ORDER BY 1 LOOP PERFORM pg_advisory_xact_lock(7146092,h);END LOOP;
 snap:=lajur.snapshot_konversi29(p_id,p_gudang,p_hari,p_produk,p_revisi,p_ref,p_jumlah,p_satuan,p_bahan,p_biaya);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Formula, stok atau konteks berubah; periksa dampak terbaru';END IF;
 SELECT coalesce(jsonb_agg(value-'nama' ORDER BY value->>'akun'),'[]') INTO lines FROM jsonb_array_elements(snap->'jurnal');
 IF jsonb_array_length(lines)>0 THEN
 INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris) VALUES(p_id,t,a,'Konversi produk · '||(snap->'hasil'->>'nama'),lines);
 j:=lajur.posting_draf(p_id,1,p_hari,p_key);
 END IF;
 INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1) ON CONFLICT(perusahaan_id) DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO n;
 IF snap IS DISTINCT FROM lajur._snapshot_konversi29(p_id,p_gudang,p_hari,p_produk,p_revisi,p_ref,p_jumlah,p_satuan,p_bahan,p_biaya,n,NULL) THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Urutan stok berubah sebelum konversi dicatat';END IF;
 year:=extract(year FROM p_hari)::smallint;
 INSERT INTO lajur.nomor_konversi_produk AS c VALUES(t,year,1) ON CONFLICT(perusahaan_id,tahun) DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO num;
 INSERT INTO lajur.konversi_produk VALUES(t,p_id,'KP-'||lpad(year::text,4,'0')||'-'||num::text,n,p_hari,p_gudang,p_produk,p_revisi,p_ref,snap,body,j,p_key,a,CURRENT_TIMESTAMP);
 FOR item IN SELECT value FROM jsonb_array_elements(snap->'bahan') LOOP idx:=idx+1;
 INSERT INTO lajur.item_konversi_produk VALUES(t,p_id,idx,'bahan',(item->>'produk')::uuid,(item->>'jumlah_dasar')::numeric,(item->>'nilai')::bigint,item->>'akun_persediaan',item);END LOOP;
 item:=snap->'hasil';INSERT INTO lajur.item_konversi_produk VALUES(t,p_id,21,'hasil',p_produk,(item->>'jumlah_dasar')::numeric,(item->>'nilai')::bigint,item->>'akun_persediaan',item);
 PERFORM lajur._catat_biaya29(t,'konversi',p_id,'masuk',p_hari);
 RETURN p_id;
END $$;

-- Extend the stock stream without changing old event fields/identities.
DO $views$ DECLARE old text;BEGIN
 SELECT pg_get_viewdef('lajur.dokumen_fisik_stok'::regclass,true) INTO old;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.dokumen_fisik_stok WITH(security_barrier=true) AS '||rtrim(old,E';\n ')||$v$
 UNION ALL SELECT h.perusahaan_id,h.ordinal,'konversi'::text,h.id,h.tanggal FROM lajur.konversi_produk h
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())$v$;
 SELECT pg_get_viewdef('lajur.peristiwa_stok'::regclass,true) INTO old;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.peristiwa_stok WITH(security_barrier=true) AS '||rtrim(old,E';\n ')||$v$
 UNION ALL SELECT h.perusahaan_id,h.gudang_id,i.produk_id,h.tanggal,i.urutan::integer,h.id,h.id,h.jurnal_id,h.nomor,1::integer,
 'konversi_'||i.jenis,i.jumlah_dasar*(CASE WHEN i.jenis='bahan' THEN -1 ELSE 1 END),i.nilai::numeric*(CASE WHEN i.jenis='bahan' THEN -1 ELSE 1 END),
 i.akun_persediaan,i.snapshot,h.snapshot->'gudang',h.waktu,1::smallint,h.ordinal,'konversi'::text
 FROM lajur.konversi_produk h JOIN lajur.item_konversi_produk i ON(i.perusahaan_id,i.dokumen_id)=(h.perusahaan_id,h.id)
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())$v$;
END $views$;

CREATE FUNCTION lajur.jaga_konversi29() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h lajur.konversi_produk%ROWTYPE;cost_n bigint;snap jsonb;expected jsonb;actual jsonb;jlines jsonb;req uuid;
BEGIN
 SELECT * INTO STRICT h FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(NEW.perusahaan_id,(to_jsonb(NEW)->>CASE WHEN TG_TABLE_NAME='konversi_produk' THEN 'id' ELSE 'dokumen_id' END)::uuid);
 SELECT ordinal INTO STRICT cost_n FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg)=(h.perusahaan_id,'konversi',h.id,'masuk');
 snap:=lajur._snapshot_konversi29(h.id,h.gudang_id,h.tanggal,h.produk_id,h.revisi_formula,h.referensi,(h.payload->>'jumlah')::numeric,h.payload->>'satuan',h.payload->'bahan',h.payload->'biaya',h.ordinal,cost_n);
 IF h.waktu<>CURRENT_TIMESTAMP OR h.snapshot IS DISTINCT FROM snap OR h.pengguna_id<>(SELECT pengguna_id FROM lajur.konteks()) OR h.payload->>'fingerprint' IS DISTINCT FROM encode(sha256(convert_to(snap::text,'UTF8')),'hex')
 OR h.payload IS DISTINCT FROM jsonb_build_object('id',h.id,'permintaan',h.permintaan_id,'fingerprint',h.payload->>'fingerprint','gudang',h.gudang_id,'tanggal',h.tanggal,'produk',h.produk_id,'revisi',h.revisi_formula,'referensi',h.referensi,'jumlah',(h.payload->>'jumlah')::numeric,'satuan',h.payload->>'satuan','bahan',h.payload->'bahan','biaya',h.payload->'biaya') THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Snapshot/identitas konversi tidak sesuai';END IF;
 SELECT jsonb_agg(jsonb_build_object('urutan',n,'jenis','bahan','produk',value->>'produk','jumlah',value->>'jumlah_dasar','nilai',(value->>'nilai')::bigint,'akun',value->>'akun_persediaan','snapshot',value) ORDER BY n) INTO expected FROM jsonb_array_elements(snap->'bahan') WITH ORDINALITY r(value,n);
 expected:=expected||jsonb_build_array(jsonb_build_object('urutan',21,'jenis','hasil','produk',h.produk_id,'jumlah',snap->'hasil'->>'jumlah_dasar','nilai',(snap->'hasil'->>'nilai')::bigint,'akun',snap->'hasil'->>'akun_persediaan','snapshot',snap->'hasil'));
 SELECT jsonb_agg(jsonb_build_object('urutan',urutan,'jenis',jenis,'produk',produk_id,'jumlah',trim_scale(jumlah_dasar)::text,'nilai',nilai,'akun',akun_persediaan,'snapshot',snapshot) ORDER BY urutan) INTO actual FROM lajur.item_konversi_produk WHERE(perusahaan_id,dokumen_id)=(h.perusahaan_id,h.id);
 IF expected IS DISTINCT FROM actual THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Item konversi tidak sesuai snapshot';END IF;
 IF jsonb_array_length(snap->'jurnal')=0 THEN
 IF h.jurnal_id IS NOT NULL OR EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id)=(h.perusahaan_id,h.id)) THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Konversi neto nol tidak membuat jurnal buatan';END IF;
 ELSE
 SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',debit,'kredit',kredit) ORDER BY akun) INTO jlines FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(h.perusahaan_id,h.jurnal_id);
 SELECT jsonb_agg(value-'nama' ORDER BY value->>'akun') INTO expected FROM jsonb_array_elements(snap->'jurnal');
 IF h.jurnal_id IS DISTINCT FROM h.id OR jlines IS DISTINCT FROM expected OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id,tanggal)=(h.perusahaan_id,h.id,h.tanggal)) THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal konversi tidak sesuai dampak persediaan/biaya';END IF;
 END IF;
 IF split_part(h.nomor,'-',2)::integer<>extract(year FROM h.tanggal)::integer
 OR(SELECT terakhir FROM lajur.nomor_konversi_produk WHERE(perusahaan_id,tahun)=(h.perusahaan_id,extract(year FROM h.tanggal)::smallint))
 IS DISTINCT FROM(SELECT max(split_part(nomor,'-',3)::bigint) FROM lajur.konversi_produk WHERE perusahaan_id=h.perusahaan_id AND extract(year FROM tanggal)=extract(year FROM h.tanggal))
 OR(SELECT count(*) FROM lajur.konversi_produk WHERE perusahaan_id=h.perusahaan_id AND extract(year FROM tanggal)=extract(year FROM h.tanggal))
 IS DISTINCT FROM(SELECT max(split_part(nomor,'-',3)::bigint) FROM lajur.konversi_produk WHERE perusahaan_id=h.perusahaan_id AND extract(year FROM tanggal)=extract(year FROM h.tanggal)) THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nomor konversi tidak sesuai tahun atau urutan tanpa celah';END IF;
 PERFORM lajur.jaga_urutan_fisik26(h.perusahaan_id,h.ordinal);PERFORM lajur._kontrol_biaya29(h.perusahaan_id);RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER bukti_konversi AFTER INSERT ON lajur.konversi_produk DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_konversi29();
CREATE CONSTRAINT TRIGGER bukti_item_konversi AFTER INSERT ON lajur.item_konversi_produk DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_konversi29();

-- Narrow pinned bridges preserve the old payload/replay and domain rules.
DO $bridge$ DECLARE src text;decl text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur._kunci_request_transfer25(uuid,uuid[])');
 IF (length(src)-length(replace(src,$anchor$ FOR h IN SELECT DISTINCT hashtext(p_t::text||'/'||x::text) k FROM unnest(p_keys)x ORDER BY k LOOP$anchor$,'')))/length($anchor$ FOR h IN SELECT DISTINCT hashtext(p_t::text||'/'||x::text) k FROM unnest(p_keys)x ORDER BY k LOOP$anchor$)<>1 THEN RAISE EXCEPTION 'Bridge29 anchor changed: _kunci_request_transfer25';END IF;
 EXECUTE replace(decl,$anchor$ FOR h IN SELECT DISTINCT hashtext(p_t::text||'/'||x::text) k FROM unnest(p_keys)x ORDER BY k LOOP$anchor$,$replacement$ PERFORM pg_advisory_xact_lock_shared(7146094,hashtext(p_t::text));
 FOR h IN SELECT DISTINCT hashtext(p_t::text||'/'||x::text) k FROM unnest(p_keys)x ORDER BY k LOOP$replacement$);
END $bridge$;
DO $bridge$ DECLARE src text;decl text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur.simpan_saldo_awal(uuid,uuid,uuid,text,uuid,date,text,text,jsonb)');
 IF (length(src)-length(replace(src,$anchor$ FOR h IN SELECT DISTINCT hashtext(t::text||'/'||x::text)n FROM unnest(keys)x ORDER BY n LOOP$anchor$,'')))/length($anchor$ FOR h IN SELECT DISTINCT hashtext(t::text||'/'||x::text)n FROM unnest(keys)x ORDER BY n LOOP$anchor$)<>1 THEN RAISE EXCEPTION 'Bridge29 anchor changed: simpan_saldo_awal';END IF;
 EXECUTE replace(decl,$anchor$ FOR h IN SELECT DISTINCT hashtext(t::text||'/'||x::text)n FROM unnest(keys)x ORDER BY n LOOP$anchor$,$replacement$ PERFORM pg_advisory_xact_lock_shared(7146094,hashtext(t::text));
 FOR h IN SELECT DISTINCT hashtext(t::text||'/'||x::text)n FROM unnest(keys)x ORDER BY n LOOP$replacement$);
END $bridge$;
DO $bridge$ DECLARE src text;decl text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur.snapshot_saldo_awal(uuid,uuid,uuid,date,text,text,jsonb)');
 IF (length(src)-length(replace(src,$anchor$ PERFORM lajur.cek_identitas_stok26(t,ARRAY[p_id],true);$anchor$,'')))/length($anchor$ PERFORM lajur.cek_identitas_stok26(t,ARRAY[p_id],true);$anchor$)<>1 THEN RAISE EXCEPTION 'Bridge29 anchor changed: snapshot_saldo_awal';END IF;
 EXECUTE replace(decl,$anchor$ PERFORM lajur.cek_identitas_stok26(t,ARRAY[p_id],true);$anchor$,$replacement$ PERFORM lajur._batas_biaya29(t,p_hari,p_asal,'awal');
 PERFORM lajur.cek_identitas_stok26(t,ARRAY[p_id],true);$replacement$);
END $bridge$;
DO $bridge$ DECLARE src text;decl text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur._snapshot_transfer25(uuid,uuid,uuid,uuid,uuid,date,text,text,numeric,uuid,bigint,boolean)');
 IF (length(src)-length(replace(src,$anchor$ PERFORM lajur._validasi_jumlah_transfer25(p_mode,p_jumlah,p_asal IS NOT NULL);$anchor$,'')))/length($anchor$ PERFORM lajur._validasi_jumlah_transfer25(p_mode,p_jumlah,p_asal IS NOT NULL);$anchor$)<>1 THEN RAISE EXCEPTION 'Bridge29 anchor changed: _snapshot_transfer25';END IF;
 EXECUTE replace(decl,$anchor$ PERFORM lajur._validasi_jumlah_transfer25(p_mode,p_jumlah,p_asal IS NOT NULL);$anchor$,$replacement$ PERFORM lajur._batas_biaya29(t,p_hari,p_asal,'transfer',p_sebelum);
 PERFORM lajur._validasi_jumlah_transfer25(p_mode,p_jumlah,p_asal IS NOT NULL);$replacement$);
END $bridge$;
DO $bridge$ DECLARE src text;decl text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur._snapshot_transfer25(uuid,uuid,uuid,uuid,uuid,date,text,text,numeric,uuid,bigint,boolean)');
 IF (length(src)-length(replace(src,$anchor$  gs:=jsonb_build_object('id',g.id$anchor$,'')))/length($anchor$  gs:=jsonb_build_object('id',g.id$anchor$)<>1 THEN RAISE EXCEPTION 'Bridge29 anchor changed: _snapshot_transfer25';END IF;
 EXECUTE replace(decl,$anchor$  gs:=jsonb_build_object('id',g.id$anchor$,$replacement$  v:=lajur._kutip_transfer_biaya29(t,p_dari,p_produk,q,p_abaikan,p_sebelum,v);
  gs:=jsonb_build_object('id',g.id$replacement$);
END $bridge$;
DO $bridge$ DECLARE src text;decl text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur._snapshot_pembelian26(uuid,uuid,uuid,date,date,date,text,text,text,jsonb,uuid,bigint)');
 IF (length(src)-length(replace(src,$anchor$ SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();$anchor$,'')))/length($anchor$ SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();$anchor$)<>1 THEN RAISE EXCEPTION 'Bridge29 anchor changed: _snapshot_pembelian26';END IF;
 EXECUTE replace(decl,$anchor$ SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();$anchor$,$replacement$ SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 PERFORM lajur._batas_biaya29(t,p_hari,NULL,'pembelian',p_sebelum);$replacement$);
END $bridge$;
DO $bridge$ DECLARE src text;decl text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur._snapshot_balik_pembelian26(uuid,uuid,text,bigint)');
 IF (length(src)-length(replace(src,$anchor$ IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;$anchor$,'')))/length($anchor$ IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;$anchor$)<>1 THEN RAISE EXCEPTION 'Bridge29 anchor changed: _snapshot_balik_pembelian26';END IF;
 EXECUTE replace(decl,$anchor$ IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;$anchor$,$replacement$ IF s.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 PERFORM lajur._batas_biaya29(t,s.tanggal,p_asal,'pembelian',p_sebelum);$replacement$);
END $bridge$;
DO $bridge$ DECLARE src text;decl text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur.cek_identitas_stok26(uuid,uuid[],boolean)');
 IF (length(src)-length(replace(src,$anchor$   UNION ALL SELECT id FROM lajur.koreksi_pembelian_barang_stok WHERE perusahaan_id=p_t$anchor$,'')))/length($anchor$   UNION ALL SELECT id FROM lajur.koreksi_pembelian_barang_stok WHERE perusahaan_id=p_t$anchor$)<>1 THEN RAISE EXCEPTION 'Bridge29 anchor changed: cek_identitas_stok26';END IF;
 EXECUTE replace(decl,$anchor$   UNION ALL SELECT id FROM lajur.koreksi_pembelian_barang_stok WHERE perusahaan_id=p_t$anchor$,$replacement$   UNION ALL SELECT id FROM lajur.koreksi_pembelian_barang_stok WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.konversi_produk WHERE perusahaan_id=p_t
   UNION ALL SELECT id FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=p_t$replacement$);
END $bridge$;
DO $bridge$ DECLARE src text;decl text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur.cek_kunci_transfer(uuid,uuid[])');
 IF (length(src)-length(replace(src,$anchor$ IF EXISTS(SELECT FROM lajur.transfer_stok$anchor$,'')))/length($anchor$ IF EXISTS(SELECT FROM lajur.transfer_stok$anchor$)<>1 THEN RAISE EXCEPTION 'Bridge29 anchor changed: cek_kunci_transfer';END IF;
 EXECUTE replace(decl,$anchor$ IF EXISTS(SELECT FROM lajur.transfer_stok$anchor$,$replacement$ IF EXISTS(SELECT FROM lajur.konversi_produk WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.kebijakan_biaya_stok WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.transfer_stok$replacement$);
END $bridge$;

DO $bridge$ DECLARE src text;decl text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur._snapshot_transfer25(uuid,uuid,uuid,uuid,uuid,date,text,text,numeric,uuid,bigint,boolean)');
 IF(length(src)-length(replace(src,$anchor$CASE WHEN p_asal IS NULL THEN 'PROPORSI_SALDO_HALF_UP_SEN_1' ELSE 'INVERSE_NILAI_ASLI' END$anchor$,'')))/length($anchor$CASE WHEN p_asal IS NULL THEN 'PROPORSI_SALDO_HALF_UP_SEN_1' ELSE 'INVERSE_NILAI_ASLI' END$anchor$)<>1 THEN RAISE EXCEPTION 'Bridge29 allocation-label anchor changed';END IF;
 EXECUTE replace(decl,$anchor$CASE WHEN p_asal IS NULL THEN 'PROPORSI_SALDO_HALF_UP_SEN_1' ELSE 'INVERSE_NILAI_ASLI' END$anchor$,$replacement$CASE WHEN p_asal IS NOT NULL THEN 'INVERSE_NILAI_ASLI'
 WHEN EXISTS(SELECT FROM lajur.kebijakan_biaya_stok policy_cost29 WHERE policy_cost29.perusahaan_id=t AND(p_sebelum IS NULL OR p_sebelum>(policy_cost29.snapshot->>'ordinal_fisik')::bigint)) THEN
 (SELECT CASE WHEN policy_cost29.metode='FIFO' THEN 'FIFO_SUMBER_ASAL_REMAINING_HALF_UP_SEN_1' ELSE 'AVERAGE_GUDANG_REMAINING_HALF_UP_SEN_1' END FROM lajur.kebijakan_biaya_stok policy_cost29 WHERE policy_cost29.perusahaan_id=t)
 ELSE 'PROPORSI_SALDO_HALF_UP_SEN_1' END$replacement$);
END $bridge$;

-- Only public API wrappers are callable. Helpers and direct DML remain closed.
DO $acl$ DECLARE f record;BEGIN
 FOR f IN SELECT oid::regprocedure signature FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname LIKE '%29' LOOP
 EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b',f.signature);END LOOP;
END $acl$;
GRANT SELECT ON lajur.kebijakan_biaya_stok,lajur.dokumen_biaya_stok,lajur.sumber_biaya_stok,lajur.alokasi_biaya_stok,lajur.konversi_produk,lajur.item_konversi_produk TO lajur_pilot_a,lajur_pilot_b;
GRANT EXECUTE ON FUNCTION lajur.snapshot_kebijakan_biaya29(uuid,text,date),lajur.simpan_kebijakan_biaya29(uuid,uuid,text,text,date),
 lajur.snapshot_konversi29(uuid,uuid,date,uuid,integer,text,numeric,text,jsonb,jsonb),
 lajur.simpan_konversi29(uuid,uuid,text,uuid,date,uuid,integer,text,numeric,text,jsonb,jsonb) TO lajur_pilot_a,lajur_pilot_b;
