-- Immutable conversion lifecycle. Source headers/items are never edited or deleted.
CREATE TABLE lajur.koreksi_konversi_produk(
 perusahaan_id uuid NOT NULL,id uuid NOT NULL,asal_id uuid NOT NULL,ordinal bigint NOT NULL CHECK(ordinal>0),
 jenis text NOT NULL CHECK(jenis IN('ubah','hapus')),pengganti_id uuid,jurnal_id uuid,
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 payload jsonb NOT NULL,snapshot jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,asal_id),UNIQUE(perusahaan_id,ordinal),UNIQUE(perusahaan_id,permintaan_id),
 UNIQUE(perusahaan_id,pengganti_id),UNIQUE(perusahaan_id,jurnal_id),
 FOREIGN KEY(perusahaan_id,asal_id) REFERENCES lajur.konversi_produk(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pengganti_id) REFERENCES lajur.konversi_produk(perusahaan_id,id) DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK(id<>asal_id AND id<>permintaan_id AND(jurnal_id IS NULL OR jurnal_id=id)),
 CHECK(jenis='ubah' AND pengganti_id IS NOT NULL AND pengganti_id<>id AND pengganti_id<>asal_id OR jenis='hapus' AND pengganti_id IS NULL)
);
ALTER TABLE lajur.koreksi_konversi_produk ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.koreksi_konversi_produk FORCE ROW LEVEL SECURITY;
CREATE POLICY batas_perusahaan ON lajur.koreksi_konversi_produk USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.koreksi_konversi_produk FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.koreksi_konversi_produk FROM PUBLIC,lajur_pilot_identity;
GRANT SELECT ON lajur.koreksi_konversi_produk TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur._id_koreksi_konversi33(p_id uuid,p_leg text) RETURNS uuid LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
 SELECT md5('lajur-conversion-correction33/'||p_id::text||'/'||p_leg)::uuid
$$;
-- Only balance metadata changes when the physical inverse precedes the replacement.
-- Preserve ALL money, quantities, provenance, policy, account and master metadata.
CREATE FUNCTION lajur._dampak_konversi33(p jsonb) RETURNS jsonb LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE result jsonb:=p;key text;rows jsonb;
BEGIN
 IF p IS NULL THEN RETURN NULL;END IF;
 FOREACH key IN ARRAY ARRAY['bahan','hasil_samping','semua_hasil'] LOOP
  IF jsonb_typeof(p->key)='array' THEN
   SELECT coalesce(jsonb_agg(CASE WHEN jsonb_typeof(value->'saldo')='object' THEN jsonb_set(value,'{saldo}',(value->'saldo')-ARRAY['kejadian','ordinal','terakhir']) ELSE value END ORDER BY n),'[]') INTO rows FROM jsonb_array_elements(p->key) WITH ORDINALITY x(value,n);
   result:=jsonb_set(result,ARRAY[key],rows);
  END IF;
 END LOOP;
 IF jsonb_typeof(p->'hasil'->'saldo')='object' THEN result:=jsonb_set(result,'{hasil,saldo}',(p->'hasil'->'saldo')-ARRAY['kejadian','ordinal','terakhir']);END IF;
 RETURN result;
END $$;

CREATE FUNCTION lajur._snapshot_aksi_konversi33(p_id uuid,p_asal uuid,p_jenis text,p_input jsonb,p_before bigint DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;s lajur.konversi_produk%ROWTYPE;periods jsonb;ids uuid[];pid uuid;bs jsonb;before_bs jsonb;
 impacts jsonb:='[]';q numeric;v numeric;item jsonb;cost_n bigint;plan jsonb;replacement jsonb;rid uuid;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 SELECT * INTO s FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(t,p_asal);IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 IF p_id IS NULL OR p_id=p_asal OR p_jenis NOT IN('ubah','hapus') OR p_jenis IS NULL OR jsonb_typeof(p_input) IS DISTINCT FROM 'object' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tindakan konversi tidak valid';END IF;
 IF EXISTS(SELECT FROM lajur.koreksi_konversi_produk WHERE(perusahaan_id,asal_id)=(t,p_asal) AND(p_before IS NULL OR ordinal<p_before)) THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Konversi sudah diubah atau dihapus. Buka versi terakhir dari riwayat.';END IF;
 IF p_jenis='hapus' AND p_input<>'{}' THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Hapus tidak menerima perubahan isian konversi';END IF;
 IF p_jenis='ubah' AND(NOT(p_input?&ARRAY['jumlah','satuan','bahan','biaya','samping','dasar','referensi']) OR p_input-ARRAY['jumlah','satuan','bahan','biaya','samping','dasar','referensi']::text[]<>'{}'
 OR jsonb_typeof(p_input->'bahan') IS DISTINCT FROM 'array' OR jsonb_typeof(p_input->'samping') IS DISTINCT FROM 'array') THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian Ubah Konversi tidak lengkap';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka) ORDER BY id) INTO periods FROM lajur.periode WHERE perusahaan_id=t AND s.tanggal BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periode tanggal konversi asal sudah ditutup atau tidak tersedia';END IF;
 IF EXISTS(SELECT FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,s.jurnal_id) AND NOT EXISTS(SELECT FROM lajur.rekening r WHERE(r.perusahaan_id,r.kode)=(t,b.akun) AND r.aktif AND NOT EXISTS(SELECT FROM lajur.rekening c WHERE(c.perusahaan_id,c.induk_kode)=(t,r.kode) AND c.aktif))) THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Akun jurnal asal tidak aktif atau tidak dapat diposting; tidak diganti otomatis';END IF;
 SELECT ordinal INTO cost_n FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg)=(t,'konversi',s.id,'masuk');
 IF cost_n IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber biaya konversi tidak tersedia untuk koreksi';END IF;
 plan:=lajur._rencana_balik_biaya29(t,lajur._id_biaya29(s.id,'masuk'),CASE WHEN p_before IS NULL THEN coalesce((SELECT max(ordinal)+1 FROM lajur.dokumen_biaya_stok WHERE perusahaan_id=t),1) ELSE (SELECT ordinal FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg)=(t,'konversi_balik',p_id,'balik')) END);
 SELECT array_agg(id ORDER BY id) INTO ids FROM(
 SELECT produk_id id FROM lajur.item_konversi_produk WHERE(perusahaan_id,dokumen_id)=(t,s.id)
 UNION SELECT(value->>'produk')::uuid FROM jsonb_array_elements(coalesce(p_input->'bahan','[]'))
 UNION SELECT(value->>'produk')::uuid FROM jsonb_array_elements(coalesce(p_input->'samping','[]'))
 UNION SELECT s.produk_id)x;
 FOREACH pid IN ARRAY ids LOOP
  bs:=lajur._saldo_transfer25(t,s.gudang_id,pid,p_id,p_before);
  before_bs:=lajur._saldo_transfer25(t,s.gudang_id,pid,NULL,s.ordinal);
  IF EXISTS(SELECT FROM lajur.item_konversi_produk WHERE(perusahaan_id,dokumen_id,produk_id)=(t,s.id,pid)) THEN
   IF(bs->>'ordinal')::bigint IS DISTINCT FROM s.ordinal THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada aktivitas stok setelah konversi pada bahan atau hasil. Tangani transaksi lanjutan lebih dahulu.';END IF;
  ELSIF(bs->>'ordinal')::bigint>=s.ordinal THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Barang tambahan mempunyai aktivitas setelah konversi asal; koreksi ini belum aman';END IF;
  SELECT coalesce(sum(CASE WHEN jenis='hasil' THEN jumlah_dasar ELSE -jumlah_dasar END),0),coalesce(sum(CASE WHEN jenis='hasil' THEN nilai::numeric ELSE -nilai::numeric END),0) INTO q,v FROM lajur.item_konversi_produk WHERE(perusahaan_id,dokumen_id,produk_id)=(t,s.id,pid);
  IF((bs->>'jumlah')::numeric-q,(bs->>'nilai')::numeric-v) IS DISTINCT FROM((before_bs->>'jumlah')::numeric,(before_bs->>'nilai')::numeric) THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo sumber tidak cocok dengan efek konversi asli';END IF;
  impacts:=impacts||jsonb_build_array(jsonb_build_object('produk',pid,'sku',(SELECT sku FROM lajur.produk WHERE(perusahaan_id,id)=(t,pid)),
   'nama',(SELECT nama FROM lajur.produk WHERE(perusahaan_id,id)=(t,pid)),'dasar',(SELECT dasar FROM lajur.produk WHERE(perusahaan_id,id)=(t,pid)),
   'sebelum_jumlah',bs->>'jumlah','sebelum_nilai',bs->>'nilai','sesudah_jumlah',before_bs->>'jumlah','sesudah_nilai',before_bs->>'nilai'));
 END LOOP;
 IF p_jenis='ubah' THEN
  rid:=lajur._id_koreksi_konversi33(p_id,'pengganti');
  replacement:=lajur._snapshot_konversi30(rid,s.gudang_id,s.tanggal,s.produk_id,s.revisi_formula,p_input->>'referensi',(p_input->>'jumlah')::numeric,p_input->>'satuan',p_input->'bahan',p_input->'biaya',p_input->'samping',p_input->>'dasar',s.ordinal,cost_n);
  IF((p_input->>'jumlah')::numeric,p_input->>'satuan',p_input->'bahan',p_input->'biaya',p_input->>'referensi') IS NOT DISTINCT FROM((s.payload->>'jumlah')::numeric,s.payload->>'satuan',s.payload->'bahan',s.payload->'biaya',s.payload->>'referensi') AND coalesce(s.payload->'samping','[]')=p_input->'samping' AND coalesce(s.payload->>'dasar','')=p_input->>'dasar' THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian konversi belum berubah';END IF;
 END IF;
 RETURN jsonb_build_object('id',p_id,'asal',s.id,'jenis',p_jenis,'pengguna',a,'perusahaan',t,'tanggal',s.tanggal,'nomor',s.nomor,'periode',periods,
 'sumber',s.snapshot,'dampak_hapus',impacts,'pengganti',lajur._dampak_konversi33(replacement),'input',p_input);
END $$;

CREATE FUNCTION lajur.snapshot_aksi_konversi33(p_id uuid,p_asal uuid,p_jenis text,p_input jsonb) RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;
BEGIN SELECT perusahaan_id INTO STRICT t FROM lajur.konteks();PERFORM lajur.cek_identitas_stok26(t,ARRAY[p_id],true);
 RETURN lajur._snapshot_aksi_konversi33(p_id,p_asal,p_jenis,p_input,NULL);END $$;

-- Extract only the already-locked tail. Existing public guard and lock order
-- remain in place; the correction owner acquires union request/DOC/master/pair
-- locks once before calling the private tail. No nested request-lock preflight.
DO $extract$ DECLARE d text;body text;tail text;private_body text;head text;anchor text;args text;BEGIN
 SELECT pg_get_functiondef(oid),prosrc INTO STRICT d,body FROM pg_proc WHERE oid=to_regprocedure('lajur.simpan_konversi30(uuid,uuid,text,uuid,date,uuid,integer,text,numeric,text,jsonb,jsonb,jsonb,text)');
 anchor:=E' snap:=lajur.snapshot_konversi30(';IF(length(body)-length(replace(body,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Conversion30 locked tail changed';END IF;
 tail:=substr(body,strpos(body,anchor));head:=substr(body,1,strpos(body,E'\nBEGIN\n')+length(E'\nBEGIN\n')-1);
 private_body:=head||$init$
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 body:=jsonb_build_object('id',p_id,'permintaan',p_key,'fingerprint',p_fp,'gudang',p_gudang,'tanggal',p_hari,'produk',p_produk,'revisi',p_revisi,'referensi',p_ref,'jumlah',p_jumlah,'satuan',p_satuan,'bahan',p_bahan,'biaya',p_biaya,'samping',p_samping,'dasar',p_dasar,'kontrak','konversi-multioutput30-v1');
$init$||tail;
 EXECUTE replace(replace(d,'lajur.simpan_konversi30(','lajur._catat_konversi33('),body,private_body);
 args:='p_id,p_key,p_fp,p_gudang,p_hari,p_produk,p_revisi,p_ref,p_jumlah,p_satuan,p_bahan,p_biaya,p_samping,p_dasar';
 EXECUTE replace(d,body,substr(body,1,strpos(body,anchor)-1)||' RETURN lajur._catat_konversi33('||args||E');\nEND ');
END $extract$;

CREATE FUNCTION lajur.simpan_aksi_konversi33(p_id uuid,p_asal uuid,p_key uuid,p_fp text,p_jenis text,p_input jsonb)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;known lajur.koreksi_konversi_produk%ROWTYPE;s lajur.konversi_produk%ROWTYPE;body jsonb;snap jsonb;replacement jsonb;
 rid uuid;rkey uuid;keys uuid[];ids uuid[];pid uuid;mk bigint;pair integer;n bigint;j uuid;fp text;
BEGIN
 PERFORM lajur.awal_manufaktur28();PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 IF p_id IS NULL OR p_asal IS NULL OR p_key IS NULL OR p_id=p_asal OR p_id=p_key OR p_asal=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$' OR p_jenis NOT IN('ubah','hapus') OR p_jenis IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan/dampak koreksi tidak lengkap';END IF;
 body:=jsonb_build_object('id',p_id,'asal',p_asal,'permintaan',p_key,'fingerprint',p_fp,'jenis',p_jenis,'input',p_input);
 SELECT * INTO known FROM lajur.koreksi_konversi_produk WHERE perusahaan_id=t AND(id=p_id OR permintaan_id=p_key);
 IF FOUND THEN IF(known.pengguna_id,known.payload) IS DISTINCT FROM(a,body) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan untuk isian lain';END IF;RETURN coalesce(known.pengganti_id,known.asal_id);END IF;
 rid:=CASE WHEN p_jenis='ubah' THEN lajur._id_koreksi_konversi33(p_id,'pengganti') END;rkey:=CASE WHEN p_jenis='ubah' THEN lajur._id_koreksi_konversi33(p_key,'pengganti') END;
 keys:=CASE WHEN rkey IS NULL THEN ARRAY[p_key] ELSE ARRAY[p_key,rkey] END;
 IF(SELECT count(DISTINCT x) FROM unnest(array_remove(ARRAY[p_id,p_asal,p_key,rid,rkey],NULL))x)<>(CASE WHEN p_jenis='ubah' THEN 5 ELSE 3 END) THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas koreksi harus terpisah';END IF;
 PERFORM lajur.kunci_request_stok26(t,keys);
 SELECT * INTO known FROM lajur.koreksi_konversi_produk WHERE perusahaan_id=t AND(id=p_id OR permintaan_id=p_key);
 IF FOUND THEN IF(known.pengguna_id,known.payload) IS DISTINCT FROM(a,body) THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan untuk isian lain';END IF;RETURN coalesce(known.pengganti_id,known.asal_id);END IF;
 PERFORM lajur.validasi_request_stok26(t,keys);
 SELECT * INTO s FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(t,p_asal);IF NOT FOUND THEN RAISE NO_DATA_FOUND;END IF;
 PERFORM lajur.kunci_dokumen_stok26(t,array_remove(ARRAY[p_id,rid],NULL),ARRAY[p_asal]);
 SELECT array_agg(id ORDER BY id) INTO ids FROM(SELECT produk_id id FROM lajur.item_konversi_produk WHERE(perusahaan_id,dokumen_id)=(t,p_asal)
 UNION SELECT(value->>'produk')::uuid FROM jsonb_array_elements(coalesce(p_input->'bahan','[]')) UNION SELECT(value->>'produk')::uuid FROM jsonb_array_elements(coalesce(p_input->'samping','[]')) UNION SELECT s.produk_id)x;
 FOR mk IN SELECT DISTINCT k FROM(SELECT hashtextextended(t::text||s.gudang_id::text,22)k UNION ALL SELECT hashtextextended(t::text||x::text,5) FROM unnest(ids)x)v ORDER BY k LOOP PERFORM pg_advisory_xact_lock(mk);END LOOP;
 PERFORM 1 FROM lajur.gudang WHERE(perusahaan_id,id)=(t,s.gudang_id) FOR UPDATE;
 FOREACH pid IN ARRAY ids LOOP PERFORM 1 FROM lajur.produk WHERE(perusahaan_id,id)=(t,pid) FOR UPDATE;PERFORM 1 FROM lajur.profil_persediaan WHERE(perusahaan_id,produk_id)=(t,pid) FOR UPDATE;END LOOP;
 FOR pair IN SELECT DISTINCT hashtext(t::text||'/'||s.gudang_id::text||'/'||x::text) FROM unnest(ids)x ORDER BY 1 LOOP PERFORM pg_advisory_xact_lock(7146092,pair);END LOOP;
 snap:=lajur._snapshot_aksi_konversi33(p_id,p_asal,p_jenis,p_input,NULL);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dampak atau konteks berubah. Periksa ringkasan terbaru sebelum Simpan.';END IF;
 IF s.jurnal_id IS NOT NULL THEN j:=lajur.balik_jurnal_berjejak(s.jurnal_id,p_id,p_key,s.tanggal,'Pembalik konversi · '||s.nomor);END IF;
 INSERT INTO lajur.nomor_transfer_stok AS c VALUES(t,1) ON CONFLICT(perusahaan_id) DO UPDATE SET terakhir=c.terakhir+1 RETURNING terakhir INTO n;
 INSERT INTO lajur.koreksi_konversi_produk VALUES(t,p_id,p_asal,n,p_jenis,rid,j,p_key,a,body,snap,CURRENT_TIMESTAMP);
 PERFORM lajur._catat_biaya29(t,'konversi_balik',p_id,'balik',s.tanggal,lajur._id_biaya29(s.id,'masuk'));
 IF p_jenis='ubah' THEN
  replacement:=lajur.snapshot_konversi30(rid,s.gudang_id,s.tanggal,s.produk_id,s.revisi_formula,p_input->>'referensi',(p_input->>'jumlah')::numeric,p_input->>'satuan',p_input->'bahan',p_input->'biaya',p_input->'samping',p_input->>'dasar');
  IF lajur._dampak_konversi33(replacement) IS DISTINCT FROM snap->'pengganti' THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dampak pengganti berubah setelah pembalik; seluruh koreksi dibatalkan';END IF;
  fp:=encode(sha256(convert_to(replacement::text,'UTF8')),'hex');
  PERFORM lajur._catat_konversi33(rid,rkey,fp,s.gudang_id,s.tanggal,s.produk_id,s.revisi_formula,p_input->>'referensi',(p_input->>'jumlah')::numeric,p_input->>'satuan',p_input->'bahan',p_input->'biaya',p_input->'samping',p_input->>'dasar');
 END IF;
 RETURN coalesce(rid,p_asal);
END $$;

-- Physical inverse is one event with one shared ordinal, independent of whether
-- the original journal has zero net lines. Original conversion facts are intact.
DO $views$ DECLARE old text;BEGIN
 SELECT pg_get_viewdef('lajur.dokumen_fisik_stok'::regclass,true) INTO old;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.dokumen_fisik_stok WITH(security_barrier=true) AS '||rtrim(old,E';\n ')||$v$
 UNION ALL SELECT h.perusahaan_id,h.ordinal,'konversi_balik'::text,h.id,s.tanggal FROM lajur.koreksi_konversi_produk h JOIN lajur.konversi_produk s ON(s.perusahaan_id,s.id)=(h.perusahaan_id,h.asal_id)
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())$v$;
 SELECT pg_get_viewdef('lajur.peristiwa_stok'::regclass,true) INTO old;
 EXECUTE 'CREATE OR REPLACE VIEW lajur.peristiwa_stok WITH(security_barrier=true) AS '||rtrim(old,E';\n ')||$v$
 UNION ALL SELECT h.perusahaan_id,s.gudang_id,i.produk_id,s.tanggal,i.urutan::integer,h.id,s.id,h.jurnal_id,s.nomor,1::integer,
 'konversi_balik_'||i.jenis,i.jumlah_dasar*(CASE WHEN i.jenis='bahan' THEN 1 ELSE -1 END),i.nilai::numeric*(CASE WHEN i.jenis='bahan' THEN 1 ELSE -1 END),
 i.akun_persediaan,i.snapshot,s.snapshot->'gudang',h.waktu,1::smallint,h.ordinal,'konversi'::text
 FROM lajur.koreksi_konversi_produk h JOIN lajur.konversi_produk s ON(s.perusahaan_id,s.id)=(h.perusahaan_id,h.asal_id)
 JOIN lajur.item_konversi_produk i ON(i.perusahaan_id,i.dokumen_id)=(s.perusahaan_id,s.id)
 WHERE h.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())$v$;
END $views$;
ALTER TABLE lajur.dokumen_biaya_stok DROP CONSTRAINT dokumen_biaya_stok_modul_check;
ALTER TABLE lajur.dokumen_biaya_stok ADD CONSTRAINT dokumen_biaya_stok_modul_check CHECK(modul IN('peralihan','awal','pembelian','transfer','konversi','penjualan','konversi_balik'));

-- Extend only module adapters; allocator, rounding and old branch bodies stay.
DO $bridge$ DECLARE src text;decl text;anchor text;replacement text;BEGIN
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur._generasi_biaya29(uuid,text,uuid,text,bigint)');
 anchor:=$a$ ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Modul sumber biaya belum tersedia';END IF;$a$;
 replacement:=$r$ ELSIF p_mod='konversi_balik' THEN
 IF p_leg IS DISTINCT FROM 'balik' THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Leg pembalik konversi wajib balik';END IF;
 SELECT lajur._id_biaya29(asal_id,'masuk') INTO STRICT prior FROM lajur.koreksi_konversi_produk WHERE(perusahaan_id,id)=(p_t,p_doc);
$r$||anchor;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Bridge33 generation anchor changed';END IF;EXECUTE replace(decl,anchor,replacement);
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur.jaga_dokumen_biaya29()');
 anchor:=$a$ ELSE SELECT tanggal,NULL::uuid,'masuk' INTO STRICT day,parent,leg FROM lajur.konversi_produk$a$;
 replacement:=$r$ ELSIF d.modul='konversi_balik' THEN
 SELECT s.tanggal,lajur._id_biaya29(h.asal_id,'masuk'),'balik' INTO STRICT day,parent,leg FROM lajur.koreksi_konversi_produk h JOIN lajur.konversi_produk s ON(s.perusahaan_id,s.id)=(h.perusahaan_id,h.asal_id) WHERE(h.perusahaan_id,h.id)=(d.perusahaan_id,d.dokumen_id);
$r$||anchor;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Bridge33 cost proof anchor changed';END IF;EXECUTE replace(decl,anchor,replacement);
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur.cek_identitas_stok26(uuid,uuid[],boolean)');
 anchor:=$a$   UNION ALL SELECT id FROM lajur.faktur_barang_stok WHERE perusahaan_id=p_t$a$;
 replacement:=anchor||$r$
   UNION ALL SELECT id FROM lajur.koreksi_konversi_produk WHERE perusahaan_id=p_t$r$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Bridge33 document identity anchor changed';END IF;EXECUTE replace(decl,anchor,replacement);
 SELECT prosrc,pg_get_functiondef(oid) INTO STRICT src,decl FROM pg_proc WHERE oid=to_regprocedure('lajur.cek_kunci_transfer(uuid,uuid[])');
 anchor:=$a$ IF EXISTS(SELECT FROM lajur.faktur_barang_stok$a$;
 replacement:=$r$ IF EXISTS(SELECT FROM lajur.koreksi_konversi_produk WHERE perusahaan_id=p_tenant AND permintaan_id=ANY(p_keys))
 OR EXISTS(SELECT FROM lajur.faktur_barang_stok$r$;
 IF(length(src)-length(replace(src,anchor,'')))/length(anchor)<>1 THEN RAISE EXCEPTION 'Bridge33 nonce anchor changed';END IF;EXECUTE replace(decl,anchor,replacement);
END $bridge$;

CREATE FUNCTION lajur.jaga_koreksi_konversi33() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h lajur.koreksi_konversi_produk%ROWTYPE;s lajur.konversi_produk%ROWTYPE;r lajur.konversi_produk%ROWTYPE;snap jsonb;expected jsonb;actual jsonb;
BEGIN
 SELECT * INTO STRICT h FROM lajur.koreksi_konversi_produk WHERE(perusahaan_id,id)=(NEW.perusahaan_id,NEW.id);
 SELECT * INTO STRICT s FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(h.perusahaan_id,h.asal_id);
 snap:=lajur._snapshot_aksi_konversi33(h.id,h.asal_id,h.jenis,h.payload->'input',h.ordinal);
 IF h.waktu<>CURRENT_TIMESTAMP OR h.snapshot IS DISTINCT FROM snap OR h.pengguna_id<>(SELECT pengguna_id FROM lajur.konteks())
 OR h.payload IS DISTINCT FROM jsonb_build_object('id',h.id,'asal',h.asal_id,'permintaan',h.permintaan_id,'fingerprint',encode(sha256(convert_to(snap::text,'UTF8')),'hex'),'jenis',h.jenis,'input',h.payload->'input') THEN
 RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Identitas, isian atau snapshot koreksi konversi tidak sesuai';END IF;
 IF s.jurnal_id IS NULL THEN
  IF h.jurnal_id IS NOT NULL OR EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id)=(h.perusahaan_id,h.id)) THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Konversi neto nol tidak membuat jurnal pembalik buatan';END IF;
 ELSE
  SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',kredit,'kredit',debit) ORDER BY akun) INTO expected FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(h.perusahaan_id,s.jurnal_id);
  SELECT jsonb_agg(jsonb_build_object('akun',akun,'debit',debit,'kredit',kredit) ORDER BY akun) INTO actual FROM lajur.baris_jurnal WHERE(perusahaan_id,jurnal_id)=(h.perusahaan_id,h.jurnal_id);
  IF h.jurnal_id IS DISTINCT FROM h.id OR actual IS DISTINCT FROM expected OR NOT EXISTS(SELECT FROM lajur.jurnal WHERE(perusahaan_id,id,tanggal,permintaan_id)=(h.perusahaan_id,h.id,s.tanggal,h.permintaan_id)) THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal pembalik konversi tidak sesuai sumber';END IF;
 END IF;
 IF NOT EXISTS(SELECT FROM lajur.dokumen_biaya_stok WHERE(perusahaan_id,modul,dokumen_id,leg,asal_id)=(h.perusahaan_id,'konversi_balik',h.id,'balik',lajur._id_biaya29(s.id,'masuk'))) THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pembalik sumber biaya konversi tidak lengkap';END IF;
 IF h.jenis='ubah' THEN
  SELECT * INTO STRICT r FROM lajur.konversi_produk WHERE(perusahaan_id,id)=(h.perusahaan_id,h.pengganti_id);
  IF(r.id,r.gudang_id,r.tanggal,r.produk_id,r.revisi_formula,r.permintaan_id,r.pengguna_id,r.ordinal) IS DISTINCT FROM(lajur._id_koreksi_konversi33(h.id,'pengganti'),s.gudang_id,s.tanggal,s.produk_id,s.revisi_formula,lajur._id_koreksi_konversi33(h.permintaan_id,'pengganti'),h.pengguna_id,h.ordinal+1)
  OR lajur._dampak_konversi33(r.snapshot) IS DISTINCT FROM snap->'pengganti' THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Konversi pengganti tidak sesuai koreksi';END IF;
 END IF;
 PERFORM lajur.jaga_urutan_fisik26(h.perusahaan_id,h.ordinal);PERFORM lajur._kontrol_biaya29(h.perusahaan_id);RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER bukti_koreksi_konversi AFTER INSERT ON lajur.koreksi_konversi_produk DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_koreksi_konversi33();

DO $acl$ DECLARE f record;BEGIN
 FOR f IN SELECT oid::regprocedure signature FROM pg_proc WHERE pronamespace='lajur'::regnamespace AND proname IN('_id_koreksi_konversi33','_dampak_konversi33','_snapshot_aksi_konversi33','snapshot_aksi_konversi33','_catat_konversi33','simpan_aksi_konversi33','jaga_koreksi_konversi33') LOOP
 EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_identity,lajur_pilot_a,lajur_pilot_b',f.signature);END LOOP;
END $acl$;
GRANT EXECUTE ON FUNCTION lajur.snapshot_aksi_konversi33(uuid,uuid,text,jsonb),lajur.simpan_aksi_konversi33(uuid,uuid,uuid,text,text,jsonb) TO lajur_pilot_a,lajur_pilot_b;
