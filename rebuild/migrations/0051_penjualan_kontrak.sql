-- PHYSICAL ADAPTER ONLY. Root appends independent deferred proofs before any
-- activation. No public writer grants, final marker or second costing engine.
CREATE FUNCTION lajur._vektor_tagihan_fisik47(t uuid,p_event uuid)RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT coalesce(jsonb_agg(i.snapshot||jsonb_build_object('id',i.id,'urutan',i.urutan,'produk',i.produk_id,'gudang_id',i.gudang_id,
  'jumlah',trim_scale(i.jumlah)::text,'jumlah_dasar',trim_scale(i.jumlah_dasar)::text,'hpp_minor',i.hpp_minor,
  'akun_persediaan',i.akun_persediaan,'akun_hpp',i.akun_hpp)ORDER BY i.urutan),'[]')
 FROM lajur.item_tagihan_barang47 i WHERE(i.perusahaan_id,i.peristiwa_id)=(t,p_event)
$$;
CREATE FUNCTION lajur._vektor_retur_fisik47(t uuid,p_event uuid)RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT coalesce(jsonb_agg(i.snapshot||jsonb_build_object('id',i.id,'urutan',i.urutan,'produk',i.produk_id,'gudang_id',i.gudang_tujuan_id,
  'jumlah',trim_scale(i.jumlah)::text,'jumlah_dasar',trim_scale(i.jumlah_dasar)::text,'hpp_minor',i.hpp_minor,
  'akun_persediaan',i.akun_persediaan,'akun_hpp',i.akun_hpp,'sumber_penyerahan_id',i.sumber_penyerahan_id,
  'dokumen_biaya_asal_id',i.dokumen_biaya_asal_id)ORDER BY i.urutan),'[]')
 FROM lajur.item_retur_penjualan47 i WHERE(i.perusahaan_id,i.peristiwa_id)=(t,p_event)
$$;

-- Resolve an exact ACTUAL outgoing document, not a monetary version's items.
CREATE FUNCTION lajur._dokumen_tagihan_fisik47(t uuid,p_doc uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE g lajur.gerakan_penjualan47%ROWTYPE;e lajur.peristiwa_penjualan47%ROWTYPE;h lajur.faktur_barang_stok%ROWTYPE;
 c lajur.dokumen_biaya_stok%ROWTYPE;items jsonb;BEGIN
 SELECT * INTO g FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,p_doc,'keluar');
 IF FOUND THEN
  SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id)=(t,p_doc);
  SELECT * INTO STRICT c FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg)=(t,'tagihan47',p_doc,'masuk');
  RETURN jsonb_build_object('dokumen_id',p_doc,'akar_id',e.akar_id,'item',g.snapshot->'item','tanggal',e.tanggal,
   'stock_before',g.ordinal,'cost_before',c.ordinal,'dokumen_biaya_id',c.id,'modul','tagihan47','snapshot',g.snapshot);
 END IF;
 SELECT * INTO h FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(t,p_doc);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen fisik tagihan tidak tersedia di perusahaan ini';END IF;
 SELECT * INTO c FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg)=(t,'penjualan',p_doc,'masuk');
 -- Pre-costing legacy history stays readable; mutation rejects missing provenance.
 SELECT jsonb_agg(i.snapshot||jsonb_build_object('id',lajur._item_lama_penjualan47(t,p_doc,i.urutan),'urutan',i.urutan,
  'produk',i.produk_id,'gudang_id',h.gudang_id,'jumlah',trim_scale(i.jumlah)::text,'jumlah_dasar',trim_scale(i.jumlah_dasar)::text,
  'hpp_minor',i.hpp,'akun_persediaan',i.akun_persediaan,'akun_hpp',i.akun_hpp)ORDER BY i.urutan)INTO items
 FROM lajur.item_faktur_barang_stok i WHERE(i.perusahaan_id,i.dokumen_id)=(t,p_doc);
 RETURN jsonb_build_object('dokumen_id',p_doc,'akar_id',p_doc,'item',items,'tanggal',h.tanggal,'stock_before',h.ordinal,
  'cost_before',c.ordinal,'dokumen_biaya_id',c.id,'modul','penjualan','snapshot',h.snapshot);
END $$;
CREATE FUNCTION lajur._fisik_tagihan47(t uuid,p_akar uuid,p_event_before bigint DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE g lajur.gerakan_penjualan47%ROWTYPE;legacy uuid;BEGIN
 SELECT m.* INTO g FROM lajur.gerakan_penjualan47 m JOIN lajur.peristiwa_penjualan47 e
 ON(e.perusahaan_id,e.id)=(m.perusahaan_id,m.peristiwa_id)
 WHERE(e.perusahaan_id,e.akar_id,e.jenis)=(t,p_akar,'tagihan')AND m.kaki IN('keluar','balik')
 AND(p_event_before IS NULL OR e.ordinal<p_event_before)ORDER BY e.ordinal DESC,m.ordinal DESC LIMIT 1;
 IF FOUND THEN
  IF g.kaki='balik'THEN RETURN NULL;END IF;
  RETURN lajur._dokumen_tagihan_fisik47(t,g.peristiwa_id);
 END IF;
 SELECT id INTO legacy FROM lajur.faktur_barang_stok WHERE(perusahaan_id,id)=(t,p_akar);
 IF FOUND THEN RETURN lajur._dokumen_tagihan_fisik47(t,legacy);END IF;
 RETURN NULL;
END $$;
CREATE FUNCTION lajur._asal_fisik_tagihan47(t uuid,p_akar uuid)RETURNS uuid
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT(lajur._fisik_tagihan47(t,p_akar)->>'dokumen_id')::uuid
$$;
CREATE FUNCTION lajur._dasar_koreksi_tagihan_fisik47(t uuid,p_source uuid,p_aksi text)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE basis jsonb;r record;bs jsonb;state jsonb;rq numeric;rv numeric;n bigint;BEGIN
 IF p_aksi IS NULL OR p_aksi NOT IN('ubah','hapus')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tindakan koreksi fisik tidak sah';END IF;
 basis:=lajur._dokumen_tagihan_fisik47(t,p_source);
 IF basis->>'dokumen_biaya_id'IS NULL OR jsonb_array_length(coalesce(basis->'item','[]'))=0 THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Histori sumber biaya fisik belum mendukung koreksi ini';END IF;
 PERFORM lajur._batas_biaya29(t,(basis->>'tanggal')::date,p_source,basis->>'modul');
 SELECT coalesce(max(ordinal),0)+1 INTO n FROM lajur.dokumen_biaya_stok WHERE perusahaan_id=t;
 PERFORM lajur._rencana_balik_biaya29(t,(basis->>'dokumen_biaya_id')::uuid,n);
 state:=lajur._state_biaya29(t,(basis->>'cost_before')::bigint);
 FOR r IN SELECT(value->>'gudang_id')::uuid gudang,(value->>'produk')::uuid produk,
  sum((value->>'jumlah_dasar')::numeric)jumlah,sum((value->>'hpp_minor')::numeric)nilai
  FROM jsonb_array_elements(basis->'item')GROUP BY 1,2 ORDER BY 1,2 LOOP
  bs:=lajur._saldo_transfer25(t,r.gudang,r.produk,NULL,NULL);
  IF(bs->>'ordinal')::bigint IS DISTINCT FROM(basis->>'stock_before')::bigint THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada aktivitas stok lanjutan pada barang sumber; koreksi fisik ditahan';END IF;
  SELECT coalesce(sum((value->>'jumlah')::numeric),0),coalesce(sum((value->>'nilai')::numeric),0)INTO rq,rv
   FROM jsonb_array_elements(state)WHERE(value->>'gudang',value->>'produk')=(r.gudang::text,r.produk::text);
  IF(rq,rv)IS DISTINCT FROM((bs->>'jumlah')::numeric+r.jumlah,(bs->>'nilai')::numeric+r.nilai)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Batas biaya asal tidak cocok dengan saldo setelah pembalik fisik';END IF;
 END LOOP;
 RETURN basis;
END $$;
CREATE FUNCTION lajur._catat_tagihan_fisik47(t uuid,p_event uuid)RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;detail lajur.tagihan_barang47%ROWTYPE;items jsonb;i jsonb;identity jsonb;n bigint;j uuid;discard uuid;sid uuid;BEGIN
 SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id)=(t,p_event);
 SELECT * INTO STRICT detail FROM lajur.tagihan_barang47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event);
 IF e.jenis<>'tagihan'OR e.aksi NOT IN('buat','ubah')OR detail.mode<>'langsung'
 OR EXISTS(SELECT FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,p_event,'keluar'))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pengeluaran fisik tagihan tidak sesuai peristiwa';END IF;
 items:=lajur._vektor_tagihan_fisik47(t,p_event);
 IF jsonb_array_length(items)=0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Barang pengeluaran tagihan tidak lengkap';END IF;
 SELECT jurnal_id INTO j FROM lajur.kaki_jurnal_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,p_event,'catat');
 INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1)ON CONFLICT(perusahaan_id)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO n;
 INSERT INTO lajur.gerakan_penjualan47 VALUES(t,p_event,'keluar',n,NULL,jsonb_build_object('dokumen_id',p_event,'akar_id',e.akar_id,
  'tanggal',e.tanggal,'jurnal_id',j,'item',items,'gudang',e.snapshot->'gudang'));
 discard:=lajur._catat_biaya29(t,'tagihan47',p_event,'masuk',e.tanggal);
 FOR i IN SELECT value FROM jsonb_array_elements(items)LOOP
  sid:=md5('lajur/penyerahan47/'||t::text||'/'||p_event::text||'/'||(i->>'id'))::uuid;
  identity:=lajur._identitas_tagihan_fisik50(t,p_event,(i->>'id')::uuid);
  INSERT INTO lajur.sumber_penyerahan47(perusahaan_id,id,produk_id,gudang_id,tagihan_peristiwa_id,tagihan_item_id,snapshot)
  VALUES(t,sid,(i->>'produk')::uuid,(i->>'gudang_id')::uuid,p_event,(i->>'id')::uuid,identity);
 END LOOP;
END $$;
CREATE FUNCTION lajur._catat_koreksi_tagihan_fisik47(t uuid,p_event uuid,p_source uuid,p_aksi text)RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;basis jsonb;n bigint;j uuid;discard uuid;BEGIN
 SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id)=(t,p_event);
 IF e.jenis<>'tagihan'OR e.aksi IS DISTINCT FROM p_aksi OR p_aksi NOT IN('ubah','hapus')
 OR lajur._asal_fisik_tagihan47(t,e.akar_id)IS DISTINCT FROM p_source
 OR EXISTS(SELECT FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber pembalik fisik tagihan tidak sesuai peristiwa';END IF;
 basis:=lajur._dasar_koreksi_tagihan_fisik47(t,p_source,p_aksi);
 SELECT jurnal_id INTO j FROM lajur.kaki_jurnal_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event)AND asal_jurnal_id IS NOT NULL ORDER BY kaki LIMIT 1;
 INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1)ON CONFLICT(perusahaan_id)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO n;
 INSERT INTO lajur.gerakan_penjualan47 VALUES(t,p_event,'balik',n,(basis->>'dokumen_biaya_id')::uuid,
  jsonb_build_object('dokumen_id',p_event,'akar_id',e.akar_id,'sumber_fisik',p_source,'tanggal',e.tanggal,'jurnal_id',j,
   'item',basis->'item','gudang',basis->'snapshot'->'gudang'));
 discard:=lajur._catat_biaya29(t,'tagihan47_balik',p_event,'balik',e.tanggal,(basis->>'dokumen_biaya_id')::uuid);
 IF p_aksi='ubah'THEN PERFORM lajur._catat_tagihan_fisik47(t,p_event);END IF;
END $$;
CREATE FUNCTION lajur._catat_retur_fisik47(t uuid,p_event uuid)RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;items jsonb;n bigint;j uuid;discard uuid;BEGIN
 SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id)=(t,p_event);
 IF e.jenis<>'retur'OR e.aksi NOT IN('buat','ubah')OR NOT EXISTS(SELECT FROM lajur.retur_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event))
 OR EXISTS(SELECT FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,p_event,'retur'))
 OR EXISTS(SELECT FROM lajur.item_retur_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event)AND kondisi<>'layak_jual')THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Penerimaan fisik retur tidak sesuai peristiwa';END IF;
 items:=lajur._vektor_retur_fisik47(t,p_event);
 IF jsonb_array_length(items)=0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Barang retur tidak lengkap';END IF;
 PERFORM lajur._batas_biaya29(t,e.tanggal,NULL,'retur47');
 SELECT jurnal_id INTO j FROM lajur.kaki_jurnal_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,p_event,'catat');
 INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1)ON CONFLICT(perusahaan_id)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO n;
 INSERT INTO lajur.gerakan_penjualan47 VALUES(t,p_event,'retur',n,NULL,jsonb_build_object('dokumen_id',p_event,'akar_id',e.akar_id,
  'tanggal',e.tanggal,'jurnal_id',j,'item',items,'gudang',e.snapshot->'gudang'));
 discard:=lajur._catat_biaya29(t,'retur47',p_event,'masuk',e.tanggal);
END $$;
CREATE FUNCTION lajur._catat_balik_retur_fisik47(t uuid,p_event uuid,p_source uuid)RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE e lajur.peristiwa_penjualan47%ROWTYPE;old lajur.gerakan_penjualan47%ROWTYPE;parent lajur.dokumen_biaya_stok%ROWTYPE;n bigint;j uuid;discard uuid;r record;bs jsonb;BEGIN
 SELECT * INTO STRICT e FROM lajur.peristiwa_penjualan47 WHERE(perusahaan_id,id)=(t,p_event);
 SELECT * INTO STRICT old FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,p_source,'retur');
 SELECT * INTO STRICT parent FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg)=(t,'retur47',p_source,'masuk');
 IF e.jenis<>'retur'OR e.aksi NOT IN('ubah','hapus','balik')OR e.akar_id IS DISTINCT FROM(old.snapshot->>'akar_id')::uuid
 OR EXISTS(SELECT FROM lajur.gerakan_penjualan47 WHERE(perusahaan_id,peristiwa_id,kaki)=(t,p_event,'retur_balik'))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik fisik retur tidak sesuai peristiwa';END IF;
 PERFORM lajur._batas_biaya29(t,e.tanggal,p_source,'retur47');
 FOR r IN SELECT DISTINCT(value->>'gudang_id')::uuid gudang,(value->>'produk')::uuid produk FROM jsonb_array_elements(old.snapshot->'item')LOOP
  bs:=lajur._saldo_transfer25(t,r.gudang,r.produk,NULL,NULL);
  IF(bs->>'ordinal')::bigint IS DISTINCT FROM old.ordinal THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada aktivitas stok setelah retur; pembalik fisik ditahan';END IF;
 END LOOP;
 SELECT coalesce(max(ordinal),0)+1 INTO n FROM lajur.dokumen_biaya_stok WHERE perusahaan_id=t;
 PERFORM lajur._rencana_balik_biaya29(t,parent.id,n);
 SELECT jurnal_id INTO j FROM lajur.kaki_jurnal_penjualan47 WHERE(perusahaan_id,peristiwa_id)=(t,p_event)AND asal_jurnal_id IS NOT NULL ORDER BY kaki LIMIT 1;
 INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1)ON CONFLICT(perusahaan_id)DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO n;
 INSERT INTO lajur.gerakan_penjualan47 VALUES(t,p_event,'retur_balik',n,parent.id,jsonb_build_object('dokumen_id',p_event,'akar_id',e.akar_id,
  'sumber_fisik',p_source,'tanggal',e.tanggal,'jurnal_id',j,'item',old.snapshot->'item','gudang',old.snapshot->'gudang'));
 discard:=lajur._catat_biaya29(t,'retur47_balik',p_event,'balik',e.tanggal,parent.id);
END $$;

-- Append to the existing security-barrier streams; retain all legacy facts.
DO $physical51$ DECLARE old text;BEGIN
 SELECT pg_get_viewdef('lajur.dokumen_fisik_stok'::regclass,true)INTO old;
 IF strpos(old,'gerakan_penjualan47')<>0 THEN RAISE EXCEPTION 'Physical51 already present';END IF;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.dokumen_fisik_stok WITH(security_barrier=true)AS '||rtrim(old,E';\n ')||$v$
 UNION ALL SELECT g.perusahaan_id,g.ordinal,CASE g.kaki WHEN'keluar'THEN'tagihan47'WHEN'balik'THEN'tagihan47_balik'WHEN'retur'THEN'retur47'ELSE'retur47_balik'END,
 g.peristiwa_id,e.tanggal FROM lajur.gerakan_penjualan47 g JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(g.perusahaan_id,g.peristiwa_id)
 WHERE g.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())$v$;
 SELECT pg_get_viewdef('lajur.peristiwa_stok'::regclass,true)INTO old;
 IF strpos(old,'gerakan_penjualan47')<>0 THEN RAISE EXCEPTION 'Stock51 already present';END IF;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.peristiwa_stok WITH(security_barrier=true)AS '||rtrim(old,E';\n ')||$v$
 UNION ALL SELECT g.perusahaan_id,(i->>'gudang_id')::uuid,(i->>'produk')::uuid,e.tanggal,e.revisi,e.id,e.akar_id,(g.snapshot->>'jurnal_id')::uuid,a.nomor,
 (i->>'urutan')::integer,CASE g.kaki WHEN'keluar'THEN'penjualan_keluar'WHEN'balik'THEN'penjualan_balik'WHEN'retur'THEN'retur_masuk'ELSE'retur_balik'END,
 (CASE WHEN g.kaki IN('keluar','retur_balik')THEN -1 ELSE 1 END)*(i->>'jumlah_dasar')::numeric,
 (CASE WHEN g.kaki IN('keluar','retur_balik')THEN -1 ELSE 1 END)*(i->>'hpp_minor')::numeric,
 i->>'akun_persediaan',i,g.snapshot->'gudang',e.waktu,1::smallint,g.ordinal,
 CASE g.kaki WHEN'keluar'THEN'tagihan47'WHEN'balik'THEN'tagihan47_balik'WHEN'retur'THEN'retur47'ELSE'retur47_balik'END
 FROM lajur.gerakan_penjualan47 g JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(g.perusahaan_id,g.peristiwa_id)
 JOIN lajur.akar_penjualan47 a ON(a.perusahaan_id,a.id)=(e.perusahaan_id,e.akar_id)
 CROSS JOIN LATERAL jsonb_array_elements(g.snapshot->'item')i
 WHERE g.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())$v$;
END $physical51$;
ALTER TABLE lajur.dokumen_biaya_stok DROP CONSTRAINT dokumen_biaya_stok_modul_check;
ALTER TABLE lajur.dokumen_biaya_stok ADD CONSTRAINT dokumen_biaya_stok_modul_check CHECK(modul IN('peralihan','awal','pembelian','transfer','konversi','penjualan','konversi_balik','pengiriman','pengiriman_balik','tagihan47','tagihan47_balik','retur47','retur47_balik'));
DO $cost51$ DECLARE src text;def text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur._generasi_biaya29(uuid,text,uuid,text,bigint)');
 anchor:=$a$ ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Modul sumber biaya belum tersedia';END IF;$a$;
 replacement:=$r$ ELSIF p_mod IN('tagihan47','tagihan47_balik','retur47','retur47_balik')THEN
 SELECT g.*,e.tanggal INTO STRICT h FROM lajur.gerakan_penjualan47 g JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(g.perusahaan_id,g.peristiwa_id)
 WHERE(g.perusahaan_id,g.peristiwa_id,g.kaki)=(p_t,p_doc,CASE p_mod WHEN'tagihan47'THEN'keluar'WHEN'tagihan47_balik'THEN'balik'WHEN'retur47'THEN'retur'ELSE'retur_balik'END);
 d:=h.tanggal;
 IF p_mod IN('tagihan47_balik','retur47_balik')THEN
  IF p_leg<>'balik'OR h.asal_dokumen_biaya_id IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Leg pembalik fisik Penjualan tidak sah';END IF;
  prior:=h.asal_dokumen_biaya_id;
 ELSE
  IF p_leg<>'masuk'OR h.asal_dokumen_biaya_id IS NOT NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Leg fisik Penjualan tidak sah';END IF;
  SELECT jsonb_agg(jsonb_build_object('aksi',CASE WHEN p_mod='tagihan47'THEN'pakai'ELSE'terima'END,'gudang',value->>'gudang_id','produk',value->>'produk',
   'jumlah',value->>'jumlah_dasar','nilai',value->'hpp_minor')ORDER BY(value->>'urutan')::integer)INTO moves FROM jsonb_array_elements(h.snapshot->'item');
 END IF;
$r$||anchor;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 OR strpos(src,'p_mod=''pengiriman''')=0 OR strpos(src,'p_mod=''penjualan''')=0 THEN
  RAISE EXCEPTION 'Cost51 generator baseline changed';END IF;EXECUTE replace(def,anchor,replacement);
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.jaga_dokumen_biaya29()');
 anchor:=$a$ ELSE SELECT tanggal,NULL::uuid,'masuk' INTO STRICT day,parent,leg FROM lajur.konversi_produk$a$;
 replacement:=$r$ ELSIF d.modul IN('tagihan47','tagihan47_balik','retur47','retur47_balik')THEN
 SELECT e.tanggal,g.asal_dokumen_biaya_id,CASE WHEN g.kaki IN('balik','retur_balik')THEN'balik'ELSE'masuk'END INTO STRICT day,parent,leg
 FROM lajur.gerakan_penjualan47 g JOIN lajur.peristiwa_penjualan47 e ON(e.perusahaan_id,e.id)=(g.perusahaan_id,g.peristiwa_id)
 WHERE(g.perusahaan_id,g.peristiwa_id,g.kaki)=(d.perusahaan_id,d.dokumen_id,CASE d.modul WHEN'tagihan47'THEN'keluar'WHEN'tagihan47_balik'THEN'balik'WHEN'retur47'THEN'retur'ELSE'retur_balik'END);
$r$||anchor;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Cost51 proof baseline changed';END IF;EXECUTE replace(def,anchor,replacement);
 SELECT prosrc,pg_get_functiondef(oid)INTO STRICT src,def FROM pg_proc WHERE oid=to_regprocedure('lajur.cek_identitas_stok26(uuid,uuid[],boolean)');
 anchor:=$a$   UNION ALL SELECT id FROM lajur.versi_pengiriman46 WHERE perusahaan_id=p_t$a$;
 replacement:=anchor||$r$
   UNION ALL SELECT id FROM lajur.peristiwa_penjualan47 WHERE perusahaan_id=p_t$r$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Cost51 identity baseline changed';END IF;EXECUTE replace(def,anchor,replacement);
END $cost51$;
DO $private51$ DECLARE r record;BEGIN
 FOR r IN SELECT oid::regprocedure sig FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname IN('_vektor_tagihan_fisik47','_vektor_retur_fisik47',
 '_dokumen_tagihan_fisik47','_fisik_tagihan47','_asal_fisik_tagihan47','_dasar_koreksi_tagihan_fisik47','_catat_tagihan_fisik47',
 '_catat_koreksi_tagihan_fisik47','_catat_retur_fisik47','_catat_balik_retur_fisik47')LOOP
  EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b,lajur_automation_executor',r.sig);
 END LOOP;
END $private51$;
