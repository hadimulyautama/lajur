-- Append-only payment anchors. Original item/payment/journal rows are never rewritten.
CREATE TABLE lajur.jangkar_item_biaya (
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,urutan smallint NOT NULL,
 akar_id uuid NOT NULL,jangkar_dokumen_id uuid NOT NULL,jangkar_urutan smallint NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,urutan),
 UNIQUE(perusahaan_id,dokumen_id,jangkar_dokumen_id,jangkar_urutan),
 FOREIGN KEY(perusahaan_id,dokumen_id,urutan) REFERENCES lajur.item_dokumen_biaya(perusahaan_id,dokumen_id,urutan),
 FOREIGN KEY(perusahaan_id,jangkar_dokumen_id,jangkar_urutan) REFERENCES lajur.item_dokumen_biaya(perusahaan_id,dokumen_id,urutan),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.posting_dokumen_biaya(perusahaan_id,id)
);
CREATE TABLE lajur.konteks_pembayaran_biaya (
 perusahaan_id uuid NOT NULL,permintaan_id uuid NOT NULL,jenis text NOT NULL CHECK(jenis IN ('bayar','balik')),
 pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),dokumen_id uuid NOT NULL,urutan smallint NOT NULL,
 akar_id uuid NOT NULL,jangkar_dokumen_id uuid NOT NULL,jangkar_urutan smallint NOT NULL,
 pembayaran_id uuid NOT NULL,jurnal_id uuid NOT NULL,payload jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,jurnal_id),
 FOREIGN KEY(perusahaan_id,dokumen_id,urutan) REFERENCES lajur.jangkar_item_biaya(perusahaan_id,dokumen_id,urutan),
 FOREIGN KEY(perusahaan_id,pembayaran_id) REFERENCES lajur.pembayaran_item_biaya(perusahaan_id,jurnal_id),
 FOREIGN KEY(jurnal_id,perusahaan_id) REFERENCES lajur.jurnal(id,perusahaan_id),
 FOREIGN KEY(perusahaan_id,akar_id) REFERENCES lajur.posting_dokumen_biaya(perusahaan_id,id)
);
ALTER TABLE lajur.jangkar_item_biaya ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.jangkar_item_biaya FORCE ROW LEVEL SECURITY;
ALTER TABLE lajur.konteks_pembayaran_biaya ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.konteks_pembayaran_biaya FORCE ROW LEVEL SECURITY;
CREATE POLICY jangkar_item_scope ON lajur.jangkar_item_biaya USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE POLICY konteks_pembayaran_scope ON lajur.konteks_pembayaran_biaya
 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
 WITH CHECK((pengguna_id,perusahaan_id) IN (SELECT * FROM lajur.konteks()));
CREATE TRIGGER jangkar_item_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.jangkar_item_biaya
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
CREATE TRIGGER konteks_pembayaran_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.konteks_pembayaran_biaya
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.jangkar_item_biaya,lajur.konteks_pembayaran_biaya FROM PUBLIC;
GRANT SELECT ON lajur.jangkar_item_biaya,lajur.konteks_pembayaran_biaya TO lajur_pilot_a,lajur_pilot_b;

-- Operator was verified by the renderer; FORCE-RLS owner alone cannot backfill all tenants.
SET LOCAL ROLE postgres;
INSERT INTO lajur.jangkar_item_biaya
 SELECT i.perusahaan_id,i.dokumen_id,i.urutan,coalesce(k.akar_id,i.dokumen_id),i.dokumen_id,i.urutan
 FROM lajur.item_dokumen_biaya i LEFT JOIN lajur.koreksi_dokumen_biaya k
 ON (k.perusahaan_id,k.pengganti_id)=(i.perusahaan_id,i.dokumen_id);
INSERT INTO lajur.konteks_pembayaran_biaya
 SELECT p.perusahaan_id,p.permintaan_id,'bayar',p.pengguna_id,p.dokumen_id,p.urutan,
 m.akar_id,m.jangkar_dokumen_id,m.jangkar_urutan,p.jurnal_id,p.jurnal_id,
 jsonb_build_object('tanggal',p.tanggal,'kas',p.akun_kas,'jumlah',p.jumlah)
 FROM lajur.pembayaran_item_biaya p JOIN lajur.jangkar_item_biaya m
 ON (m.perusahaan_id,m.dokumen_id,m.urutan)=(p.perusahaan_id,p.dokumen_id,p.urutan);
INSERT INTO lajur.konteks_pembayaran_biaya
 SELECT k.perusahaan_id,k.permintaan_id,'balik',k.pengguna_id,p.dokumen_id,p.urutan,
 m.akar_id,m.jangkar_dokumen_id,m.jangkar_urutan,p.jurnal_id,k.jurnal_id,
 jsonb_build_object('tanggal',k.tanggal,'alasan',k.alasan)
 FROM lajur.koreksi_pembayaran_item k JOIN lajur.pembayaran_item_biaya p
 ON (p.perusahaan_id,p.jurnal_id)=(k.perusahaan_id,k.pembayaran_id)
 JOIN lajur.jangkar_item_biaya m ON (m.perusahaan_id,m.dokumen_id,m.urutan)=(p.perusahaan_id,p.dokumen_id,p.urutan);
SET LOCAL ROLE lajur_pilot_owner;

CREATE FUNCTION lajur.akar_biaya(p_tenant uuid,p_doc uuid) RETURNS uuid
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT coalesce((SELECT akar_id FROM lajur.koreksi_dokumen_biaya WHERE (perusahaan_id,pengganti_id)=(p_tenant,p_doc)),p_doc)
$$;
CREATE FUNCTION lajur.kunci_request_biaya(p_tenant uuid,p_keys uuid[]) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h integer;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Perubahan memerlukan READ COMMITTED yang dapat menulis'; END IF;
 IF p_tenant IS NULL OR p_keys IS NULL OR array_length(p_keys,1) IS NULL OR array_position(p_keys,NULL) IS NOT NULL
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan tidak tersedia'; END IF;
 FOR h IN SELECT DISTINCT hashtext(p_tenant::text||'/'||x::text) n FROM unnest(p_keys) x ORDER BY n LOOP
  IF EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted
    AND objsubid=2 AND classid IN (7146072,7146081)) AND NOT EXISTS(
    SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted
    AND objsubid=2 AND classid=7146071 AND objid=((h::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')
  THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci seluruh permintaan harus diambil sebelum dokumen'; END IF;
 END LOOP;
 FOR h IN SELECT DISTINCT hashtext(p_tenant::text||'/'||x::text) n FROM unnest(p_keys) x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146071,h);
 END LOOP;
END $$;
CREATE FUNCTION lajur.cek_request_baru_biaya(p_tenant uuid,p_key uuid) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
 IF EXISTS(SELECT FROM lajur.audit_draf_dokumen_biaya WHERE (perusahaan_id,permintaan_id)=(p_tenant,p_key))
 OR EXISTS(SELECT FROM lajur.posting_dokumen_biaya WHERE (perusahaan_id,permintaan_id)=(p_tenant,p_key))
 OR EXISTS(SELECT FROM lajur.pembayaran_item_biaya WHERE (perusahaan_id,permintaan_id)=(p_tenant,p_key))
 OR EXISTS(SELECT FROM lajur.koreksi_pembayaran_item WHERE (perusahaan_id,permintaan_id)=(p_tenant,p_key))
 OR EXISTS(SELECT FROM lajur.reservasi_koreksi_dokumen_biaya WHERE (perusahaan_id,permintaan_id)=(p_tenant,p_key))
 OR EXISTS(SELECT FROM lajur.jurnal WHERE (perusahaan_id,permintaan_id)=(p_tenant,p_key))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan untuk tindakan lain'; END IF;
END $$;
CREATE FUNCTION lajur.kunci_akar_biaya(p_tenant uuid,p_root uuid,p_docs uuid[]) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE h integer; rh integer:=hashtext(p_tenant::text||'/'||p_root::text);
BEGIN
 IF p_root IS NULL OR p_docs IS NULL OR array_position(p_docs,NULL) IS NOT NULL
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas rantai biaya tidak tersedia'; END IF;
 IF NOT EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted
   AND objsubid=2 AND classid=7146081 AND objid=((rh::bigint+4294967296)%4294967296)::oid AND mode='ExclusiveLock')
   AND EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory' AND granted AND objsubid=2 AND classid=7146072)
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci akar harus mendahului dokumen'; END IF;
 PERFORM pg_advisory_xact_lock(7146081,rh);
 FOR h IN SELECT DISTINCT hashtext(p_tenant::text||'/'||x::text) n FROM unnest(p_docs) x ORDER BY n LOOP
  PERFORM pg_advisory_xact_lock(7146072,h);
 END LOOP;
END $$;
CREATE FUNCTION lajur.puncak_bayar_biaya(p_doc uuid,p_no smallint,p_day date DEFAULT NULL,p_amount bigint DEFAULT 0)
RETURNS bigint LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 WITH events AS (
 SELECT p.tanggal,p.jumlah::numeric AS n FROM lajur.pembayaran_item_biaya p
 WHERE (p.perusahaan_id,p.dokumen_id,p.urutan)=((SELECT perusahaan_id FROM lajur.konteks()),p_doc,p_no)
 UNION ALL SELECT k.tanggal,-p.jumlah::numeric FROM lajur.pembayaran_item_biaya p JOIN lajur.koreksi_pembayaran_item k
 ON (k.perusahaan_id,k.pembayaran_id)=(p.perusahaan_id,p.jurnal_id)
 WHERE (p.perusahaan_id,p.dokumen_id,p.urutan)=((SELECT perusahaan_id FROM lajur.konteks()),p_doc,p_no)
 UNION ALL SELECT p_day,p_amount::numeric WHERE p_day IS NOT NULL
 ), daily AS (SELECT tanggal,sum(n) n FROM events GROUP BY tanggal), running AS (
 SELECT sum(n) OVER(ORDER BY tanggal ROWS UNBOUNDED PRECEDING) n FROM daily)
 SELECT greatest(0,coalesce(max(n),0))::bigint FROM running
$$;
CREATE FUNCTION lajur.cek_konteks_bayar_biaya() RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE tenant uuid;
BEGIN
 SELECT perusahaan_id INTO STRICT tenant FROM lajur.konteks();
 IF EXISTS(SELECT FROM lajur.item_dokumen_biaya i LEFT JOIN lajur.jangkar_item_biaya m
 ON (m.perusahaan_id,m.dokumen_id,m.urutan)=(i.perusahaan_id,i.dokumen_id,i.urutan)
 WHERE i.perusahaan_id=tenant AND (m.dokumen_id IS NULL OR m.akar_id<>lajur.akar_biaya(tenant,i.dokumen_id)))
 OR EXISTS(SELECT FROM lajur.jangkar_item_biaya m LEFT JOIN lajur.jangkar_item_biaya a
 ON (a.perusahaan_id,a.dokumen_id,a.urutan)=(m.perusahaan_id,m.jangkar_dokumen_id,m.jangkar_urutan)
 WHERE m.perusahaan_id=tenant AND (a.dokumen_id IS NULL OR a.akar_id<>m.akar_id OR
 (a.jangkar_dokumen_id,a.jangkar_urutan)<>(a.dokumen_id,a.urutan)))
 OR EXISTS(SELECT FROM lajur.pembayaran_item_biaya p LEFT JOIN lajur.konteks_pembayaran_biaya c
 ON (c.perusahaan_id,c.permintaan_id)=(p.perusahaan_id,p.permintaan_id)
 WHERE p.perusahaan_id=tenant AND (c.jenis IS DISTINCT FROM 'bayar' OR
 (c.pengguna_id,c.jangkar_dokumen_id,c.jangkar_urutan,c.pembayaran_id,c.jurnal_id,c.payload) IS DISTINCT FROM
 (p.pengguna_id,p.dokumen_id,p.urutan,p.jurnal_id,p.jurnal_id,jsonb_build_object('tanggal',p.tanggal,'kas',p.akun_kas,'jumlah',p.jumlah))))
 OR EXISTS(SELECT FROM lajur.koreksi_pembayaran_item k LEFT JOIN lajur.konteks_pembayaran_biaya c
 ON (c.perusahaan_id,c.permintaan_id)=(k.perusahaan_id,k.permintaan_id)
 WHERE k.perusahaan_id=tenant AND (c.jenis IS DISTINCT FROM 'balik' OR
 (c.pengguna_id,c.pembayaran_id,c.jurnal_id,c.payload) IS DISTINCT FROM
 (k.pengguna_id,k.pembayaran_id,k.jurnal_id,jsonb_build_object('tanggal',k.tanggal,'alasan',k.alasan))))
 OR EXISTS(SELECT FROM lajur.konteks_pembayaran_biaya c JOIN lajur.jangkar_item_biaya m
 ON (m.perusahaan_id,m.dokumen_id,m.urutan)=(c.perusahaan_id,c.dokumen_id,c.urutan)
 WHERE c.perusahaan_id=tenant AND (NOT EXISTS(SELECT FROM lajur.pembayaran_item_biaya p WHERE (p.perusahaan_id,p.jurnal_id,p.dokumen_id,p.urutan)=(tenant,c.pembayaran_id,c.jangkar_dokumen_id,c.jangkar_urutan)) OR (c.akar_id,c.jangkar_dokumen_id,c.jangkar_urutan) IS DISTINCT FROM
 (m.akar_id,m.jangkar_dokumen_id,m.jangkar_urutan) OR
 (c.jenis='bayar' AND NOT EXISTS(SELECT FROM lajur.pembayaran_item_biaya p WHERE (p.perusahaan_id,p.jurnal_id,p.permintaan_id)=(tenant,c.jurnal_id,c.permintaan_id))) OR
 (c.jenis='balik' AND NOT EXISTS(SELECT FROM lajur.koreksi_pembayaran_item k WHERE (k.perusahaan_id,k.jurnal_id,k.permintaan_id)=(tenant,c.jurnal_id,c.permintaan_id)))))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan atau konteks pembayaran tidak lengkap; hentikan transaksi'; END IF;
 RETURN true;
END $$;
CREATE FUNCTION lajur.jaga_konteks_bayar_biaya() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN PERFORM lajur.cek_konteks_bayar_biaya(); RETURN NULL; END $$;
CREATE CONSTRAINT TRIGGER pembayaran_wajib_konteks AFTER INSERT ON lajur.pembayaran_item_biaya
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_konteks_bayar_biaya();
CREATE CONSTRAINT TRIGGER pembalik_wajib_konteks AFTER INSERT ON lajur.koreksi_pembayaran_item
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_konteks_bayar_biaya();
CREATE CONSTRAINT TRIGGER konteks_wajib_sesuai AFTER INSERT ON lajur.konteks_pembayaran_biaya
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_konteks_bayar_biaya();

ALTER FUNCTION lajur.simpan_draf_dokumen_biaya(uuid,integer,uuid,text,date,text,jsonb) RENAME TO simpan_draf_biaya_dasar;
ALTER FUNCTION lajur.posting_multibaris_biaya(uuid,integer,uuid) RENAME TO posting_biaya_dasar;
REVOKE ALL ON FUNCTION lajur.simpan_draf_biaya_dasar(uuid,integer,uuid,text,date,text,jsonb),lajur.posting_biaya_dasar(uuid,integer,uuid)
 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity;
CREATE FUNCTION lajur.simpan_draf_dokumen_biaya(p_id uuid,p_revisi integer,p_kunci uuid,p_nomor text,p_tanggal date,p_referensi text,p_item jsonb)
RETURNS integer LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE tenant uuid; root uuid; actor uuid; receipt lajur.audit_draf_dokumen_biaya%ROWTYPE;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT tenant,actor FROM lajur.konteks();
 SELECT * INTO receipt FROM lajur.audit_draf_dokumen_biaya WHERE (perusahaan_id,permintaan_id)=(tenant,p_kunci);
 IF FOUND THEN
 IF (receipt.id,receipt.pengguna_id,receipt.payload) IS DISTINCT FROM
 (p_id,actor,jsonb_build_array(p_revisi,upper(btrim(p_nomor) COLLATE "C"),p_tanggal,btrim(p_referensi),p_item))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci permintaan sudah digunakan untuk tindakan lain'; END IF;
 RETURN receipt.revisi; END IF;
 PERFORM lajur.kunci_request_biaya(tenant,ARRAY[p_kunci]);
 root:=lajur.akar_biaya(tenant,p_id);
 PERFORM lajur.kunci_akar_biaya(tenant,root,ARRAY[p_id]);
 RETURN lajur.simpan_draf_biaya_dasar(p_id,p_revisi,p_kunci,p_nomor,p_tanggal,p_referensi,p_item);
END $$;
CREATE FUNCTION lajur.posting_multibaris_biaya(p_id uuid,p_revisi integer,p_kunci uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE tenant uuid; root uuid; result uuid; posted_before boolean; actor uuid; receipt lajur.posting_dokumen_biaya%ROWTYPE;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT perusahaan_id,pengguna_id INTO STRICT tenant,actor FROM lajur.konteks();
 SELECT * INTO receipt FROM lajur.posting_dokumen_biaya WHERE (perusahaan_id,permintaan_id)=(tenant,p_kunci);
 IF FOUND THEN
 IF (receipt.id,receipt.pengguna_id,receipt.revisi) IS DISTINCT FROM (p_id,actor,p_revisi)
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci posting sudah digunakan'; END IF;
 PERFORM lajur.cek_konteks_bayar_biaya();RETURN receipt.jurnal_id; END IF;
 PERFORM lajur.kunci_request_biaya(tenant,ARRAY[p_kunci]);root:=lajur.akar_biaya(tenant,p_id);
 PERFORM lajur.kunci_akar_biaya(tenant,root,ARRAY[p_id]);
 posted_before:=EXISTS(SELECT FROM lajur.posting_dokumen_biaya WHERE (perusahaan_id,id)=(tenant,p_id));
 result:=lajur.posting_biaya_dasar(p_id,p_revisi,p_kunci);
 IF NOT posted_before THEN
 INSERT INTO lajur.jangkar_item_biaya SELECT perusahaan_id,dokumen_id,urutan,root,dokumen_id,urutan
 FROM lajur.item_dokumen_biaya WHERE (perusahaan_id,dokumen_id)=(tenant,p_id);
 END IF;
 PERFORM lajur.cek_konteks_bayar_biaya();
 RETURN result;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_draf_dokumen_biaya(uuid,integer,uuid,text,date,text,jsonb),lajur.posting_multibaris_biaya(uuid,integer,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.simpan_draf_dokumen_biaya(uuid,integer,uuid,text,date,text,jsonb),lajur.posting_multibaris_biaya(uuid,integer,uuid) TO lajur_pilot_a,lajur_pilot_b;

CREATE OR REPLACE FUNCTION lajur.bayar_item_biaya(p_id uuid,p_urutan smallint,p_kunci uuid,p_tanggal date,p_kas text,p_jumlah bigint)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE aktor uuid; tenant uuid; root uuid; result uuid; isi jsonb; docs uuid[]; minimum_date date;
 i lajur.item_dokumen_biaya%ROWTYPE;m lajur.jangkar_item_biaya%ROWTYPE;c lajur.konteks_pembayaran_biaya%ROWTYPE;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT pengguna_id,perusahaan_id INTO STRICT aktor,tenant FROM lajur.konteks();
 IF p_id IS NULL OR p_kunci IS NULL OR p_urutan IS NULL OR p_urutan NOT BETWEEN 1 AND 40 OR p_jumlah IS NULL
 OR p_jumlah NOT BETWEEN 1 AND 100000000000000 OR p_tanggal IS NULL OR NOT isfinite(p_tanggal)
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Item, tanggal atau jumlah pembayaran tidak valid'; END IF;
 isi:=jsonb_build_object('tanggal',p_tanggal,'kas',p_kas,'jumlah',p_jumlah);
 SELECT * INTO c FROM lajur.konteks_pembayaran_biaya WHERE (perusahaan_id,permintaan_id)=(tenant,p_kunci);
 IF FOUND THEN
 IF (c.jenis,c.dokumen_id,c.urutan,c.pengguna_id,c.payload) IS DISTINCT FROM ('bayar'::text,p_id,p_urutan,aktor,isi)
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci pembayaran sudah digunakan untuk tindakan lain'; END IF;
 PERFORM lajur.cek_konteks_bayar_biaya();RETURN c.jurnal_id; END IF;
 PERFORM lajur.kunci_request_biaya(tenant,ARRAY[p_kunci]);
 -- Re-read after waiting: RC snapshot must see the committed winner.
 SELECT * INTO c FROM lajur.konteks_pembayaran_biaya WHERE (perusahaan_id,permintaan_id)=(tenant,p_kunci);
 IF FOUND THEN
 IF (c.jenis,c.dokumen_id,c.urutan,c.pengguna_id,c.payload) IS DISTINCT FROM ('bayar'::text,p_id,p_urutan,aktor,isi)
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci pembayaran sudah digunakan untuk tindakan lain'; END IF;
 PERFORM lajur.cek_konteks_bayar_biaya();RETURN c.jurnal_id; END IF;
 PERFORM lajur.cek_request_baru_biaya(tenant,p_kunci);
 root:=lajur.akar_biaya(tenant,p_id);
 SELECT array_agg(DISTINCT x) INTO docs FROM (
 SELECT p_id x UNION SELECT root UNION SELECT jangkar_dokumen_id FROM lajur.jangkar_item_biaya
 WHERE (perusahaan_id,dokumen_id)=(tenant,p_id)) q;
 PERFORM lajur.kunci_akar_biaya(tenant,root,docs);PERFORM lajur.cek_konteks_bayar_biaya();
 IF EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya WHERE (perusahaan_id,asal_id)=(tenant,p_id))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi sudah diganti; buka versi terbaru untuk pembayaran baru'; END IF;
 SELECT * INTO m FROM lajur.jangkar_item_biaya WHERE (perusahaan_id,dokumen_id,urutan)=(tenant,p_id,p_urutan);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Item terutang tidak tersedia'; END IF;
 SELECT * INTO i FROM lajur.item_dokumen_biaya WHERE (perusahaan_id,dokumen_id,urutan)=(tenant,p_id,p_urutan) AND mode_bayar='terutang';
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Item terutang tidak tersedia'; END IF;
 IF p_tanggal<(SELECT tanggal FROM lajur.draf_dokumen_biaya WHERE (perusahaan_id,id)=(tenant,p_id))
 OR NOT lajur.akun_biaya_terutang_sesuai(tenant,p_kas,'kas') OR NOT lajur.akun_biaya_terutang_sesuai(tenant,i.akun_lawan,'utang')
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal atau rekening pembayaran tidak valid'; END IF;
 SELECT max(k.tanggal) INTO minimum_date FROM lajur.koreksi_pembayaran_item k JOIN lajur.pembayaran_item_biaya p
 ON (p.perusahaan_id,p.jurnal_id)=(k.perusahaan_id,k.pembayaran_id)
 WHERE (p.perusahaan_id,p.dokumen_id,p.urutan)=(tenant,m.jangkar_dokumen_id,m.jangkar_urutan);
 IF p_tanggal<minimum_date OR lajur.puncak_bayar_biaya(m.jangkar_dokumen_id,m.jangkar_urutan,p_tanggal,p_jumlah)>i.jumlah
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran melampaui sisa historis item atau mendahului pembalik terakhir'; END IF;
 result:=lajur.jurnal_biaya_terutang(tenant,aktor,p_kunci,p_tanggal,'Pembayaran biaya · versi '||p_id::text||' · item '||p_urutan,i.akun_lawan,p_kas,p_jumlah);
 INSERT INTO lajur.pembayaran_item_biaya VALUES(tenant,m.jangkar_dokumen_id,m.jangkar_urutan,result,aktor,p_kunci,p_tanggal,p_kas,p_jumlah);
 INSERT INTO lajur.konteks_pembayaran_biaya VALUES(tenant,p_kunci,'bayar',aktor,p_id,p_urutan,root,m.jangkar_dokumen_id,m.jangkar_urutan,result,result,isi);
 RETURN result;
END $$;
CREATE OR REPLACE FUNCTION lajur.balik_pembayaran_item_biaya(p_dokumen uuid,p_pembayaran uuid,p_kunci uuid,p_tanggal date,p_alasan text)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE aktor uuid;tenant uuid;root uuid;result uuid;isi jsonb;docs uuid[];account text;
 p lajur.pembayaran_item_biaya%ROWTYPE;m lajur.jangkar_item_biaya%ROWTYPE;c lajur.konteks_pembayaran_biaya%ROWTYPE;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 SELECT pengguna_id,perusahaan_id INTO STRICT aktor,tenant FROM lajur.konteks();p_alasan:=btrim(p_alasan);
 IF p_dokumen IS NULL OR p_pembayaran IS NULL OR p_kunci IS NULL OR p_tanggal IS NULL OR NOT isfinite(p_tanggal)
 OR p_alasan IS NULL OR char_length(p_alasan) NOT BETWEEN 1 AND 420 OR p_alasan~'[[:cntrl:]]'
 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi pembayaran, tanggal dan alasan koreksi'; END IF;
 isi:=jsonb_build_object('tanggal',p_tanggal,'alasan',p_alasan);
 SELECT * INTO c FROM lajur.konteks_pembayaran_biaya WHERE (perusahaan_id,permintaan_id)=(tenant,p_kunci);
 IF FOUND THEN
 IF (c.jenis,c.dokumen_id,c.pembayaran_id,c.pengguna_id,c.payload) IS DISTINCT FROM ('balik'::text,p_dokumen,p_pembayaran,aktor,isi)
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci koreksi sudah digunakan'; END IF;
 PERFORM lajur.cek_konteks_bayar_biaya();RETURN c.jurnal_id; END IF;
 PERFORM lajur.kunci_request_biaya(tenant,ARRAY[p_kunci]);
 SELECT * INTO c FROM lajur.konteks_pembayaran_biaya WHERE (perusahaan_id,permintaan_id)=(tenant,p_kunci);
 IF FOUND THEN
 IF (c.jenis,c.dokumen_id,c.pembayaran_id,c.pengguna_id,c.payload) IS DISTINCT FROM ('balik'::text,p_dokumen,p_pembayaran,aktor,isi)
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci koreksi sudah digunakan'; END IF;
 PERFORM lajur.cek_konteks_bayar_biaya();RETURN c.jurnal_id; END IF;
 PERFORM lajur.cek_request_baru_biaya(tenant,p_kunci);
 root:=lajur.akar_biaya(tenant,p_dokumen);
 SELECT array_agg(DISTINCT x) INTO docs FROM (SELECT p_dokumen x UNION SELECT root UNION SELECT jangkar_dokumen_id FROM lajur.jangkar_item_biaya WHERE (perusahaan_id,dokumen_id)=(tenant,p_dokumen)) q;
 PERFORM lajur.kunci_akar_biaya(tenant,root,docs);PERFORM lajur.cek_konteks_bayar_biaya();
 IF EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya WHERE (perusahaan_id,asal_id)=(tenant,p_dokumen))
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi sudah diganti; buka versi terbaru untuk koreksi pembayaran'; END IF;
 SELECT * INTO p FROM lajur.pembayaran_item_biaya WHERE (perusahaan_id,jurnal_id)=(tenant,p_pembayaran);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran tidak tersedia'; END IF;
 SELECT * INTO m FROM lajur.jangkar_item_biaya WHERE (perusahaan_id,dokumen_id,jangkar_dokumen_id,jangkar_urutan)=(tenant,p_dokumen,p.dokumen_id,p.urutan);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran tidak tersedia untuk versi ini'; END IF;
 SELECT akun_lawan INTO STRICT account FROM lajur.item_dokumen_biaya WHERE (perusahaan_id,dokumen_id,urutan)=(tenant,p.dokumen_id,p.urutan);
 IF EXISTS(SELECT FROM lajur.koreksi_pembayaran_item WHERE (perusahaan_id,pembayaran_id)=(tenant,p_pembayaran)) OR p_tanggal<p.tanggal
 OR NOT lajur.akun_biaya_terutang_sesuai(tenant,p.akun_kas,'kas') OR NOT lajur.akun_biaya_terutang_sesuai(tenant,account,'utang')
 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran telah dibalik, tanggal atau akun asal tidak sah'; END IF;
 result:=lajur.jurnal_biaya_terutang(tenant,aktor,p_kunci,p_tanggal,'Koreksi pembayaran · versi '||p_dokumen::text||' · item '||m.urutan,p.akun_kas,account,p.jumlah);
 INSERT INTO lajur.koreksi_pembayaran_item VALUES(tenant,p_pembayaran,result,aktor,p_kunci,p_tanggal,p_alasan);
 INSERT INTO lajur.konteks_pembayaran_biaya VALUES(tenant,p_kunci,'balik',aktor,p_dokumen,m.urutan,root,p.dokumen_id,p.urutan,p_pembayaran,result,isi);
 RETURN result;
END $$;

CREATE OR REPLACE FUNCTION lajur.ubah_dokumen_biaya(p_asal uuid,p_revisi integer,p_kunci uuid,
    p_referensi text,p_item jsonb,p_alasan text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE aktor uuid; tenant uuid; keys uuid[]; h integer; isi jsonb;
    e lajur.koreksi_dokumen_biaya%ROWTYPE; prev lajur.koreksi_dokumen_biaya%ROWTYPE;
    d lajur.draf_dokumen_biaya%ROWTYPE; p lajur.posting_dokumen_biaya%ROWTYPE;
    akar uuid; nomor_akar text; versi_baru integer; target uuid; event_id uuid; balik_draf uuid;
    balik uuid; pengganti_jurnal uuid; revisi_baru integer; baris jsonb; docs uuid[]; a record;
BEGIN
    IF current_setting('transaction_isolation')<>'read committed' OR current_setting('transaction_read_only')<>'off' THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi memerlukan transaksi READ COMMITTED yang dapat menulis';
    END IF;
    IF p_asal IS NULL OR p_kunci IS NULL OR p_revisi IS NULL OR p_revisi<1 THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas dan revisi koreksi tidak valid';
    END IF;
    p_alasan:=btrim(p_alasan); p_referensi:=btrim(p_referensi);
    IF p_alasan IS NULL OR char_length(p_alasan) NOT BETWEEN 6 AND 240 OR p_alasan~'[[:cntrl:]]'
       OR p_referensi IS NULL OR char_length(p_referensi)>160 OR p_referensi~'[[:cntrl:]]' THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi alasan koreksi dan referensi yang sah';
    END IF;
    PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
    SELECT k.pengguna_id,k.perusahaan_id INTO STRICT aktor,tenant FROM lajur.konteks() k;
    keys:=ARRAY[p_kunci,lajur.kunci_turunan_koreksi_biaya(p_kunci,'save'),
                        lajur.kunci_turunan_koreksi_biaya(p_kunci,'post'),
                        lajur.kunci_turunan_koreksi_biaya(p_kunci,'reverse')];
    IF (SELECT count(DISTINCT x) FROM unnest(keys) x)<>4 THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kunci fase koreksi tidak berbeda';
    END IF;
    -- Completed replay is checked before any new request-lock wait below.
    isi:=jsonb_build_object('revisi',p_revisi,'referensi',p_referensi,'item',p_item,'alasan',p_alasan);
    SELECT * INTO e FROM lajur.koreksi_dokumen_biaya k WHERE (k.perusahaan_id,k.permintaan_id)=(tenant,p_kunci);
    IF FOUND THEN
        IF (e.asal_id,e.pengguna_id,e.payload) IS DISTINCT FROM (p_asal,aktor,isi) THEN
            RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci koreksi sudah digunakan untuk tindakan lain';
        END IF;
        PERFORM lajur.cek_konteks_bayar_biaya();
        RETURN lajur.hasil_koreksi_dokumen_biaya(tenant,e.id);
    END IF;
    PERFORM lajur.kunci_request_biaya(tenant,keys);
    SELECT * INTO e FROM lajur.koreksi_dokumen_biaya k WHERE (k.perusahaan_id,k.permintaan_id)=(tenant,p_kunci);
    IF FOUND THEN
        IF (e.asal_id,e.pengguna_id,e.payload) IS DISTINCT FROM (p_asal,aktor,isi) THEN
            RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci koreksi sudah digunakan untuk tindakan lain';
        END IF;
        PERFORM lajur.cek_konteks_bayar_biaya();
        RETURN lajur.hasil_koreksi_dokumen_biaya(tenant,e.id);
    END IF;
    IF EXISTS(SELECT FROM lajur.reservasi_koreksi_dokumen_biaya x WHERE x.perusahaan_id=tenant AND x.permintaan_id=ANY(keys))
       OR EXISTS(SELECT FROM lajur.audit_draf_dokumen_biaya x WHERE x.perusahaan_id=tenant AND x.permintaan_id=ANY(keys))
       OR EXISTS(SELECT FROM lajur.posting_dokumen_biaya x WHERE x.perusahaan_id=tenant AND x.permintaan_id=ANY(keys))
       OR EXISTS(SELECT FROM lajur.pembayaran_item_biaya x WHERE x.perusahaan_id=tenant AND x.permintaan_id=ANY(keys))
       OR EXISTS(SELECT FROM lajur.koreksi_pembayaran_item x WHERE x.perusahaan_id=tenant AND x.permintaan_id=ANY(keys))
       OR EXISTS(SELECT FROM lajur.jurnal x WHERE x.perusahaan_id=tenant AND x.permintaan_id=ANY(keys)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci fase koreksi sudah digunakan';
    END IF;
    -- ALL request keys are held before any document lock, including nested writers.
    target:=gen_random_uuid();
    akar:=lajur.akar_biaya(tenant,p_asal);
    SELECT array_agg(DISTINCT x) INTO docs FROM (SELECT p_asal x UNION SELECT akar UNION SELECT target
      UNION SELECT jangkar_dokumen_id FROM lajur.jangkar_item_biaya WHERE (perusahaan_id,dokumen_id)=(tenant,p_asal)) q;
    PERFORM lajur.kunci_akar_biaya(tenant,akar,docs);
    PERFORM lajur.cek_konteks_bayar_biaya();
    SELECT * INTO d FROM lajur.draf_dokumen_biaya x WHERE (x.perusahaan_id,x.id)=(tenant,p_asal) FOR UPDATE;
    IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dokumen tidak tersedia'; END IF;
    SELECT * INTO p FROM lajur.posting_dokumen_biaya x WHERE (x.perusahaan_id,x.id)=(tenant,p_asal);
    IF NOT FOUND OR d.revisi<>p_revisi OR p.revisi<>p_revisi
       OR EXISTS(SELECT FROM lajur.koreksi_dokumen_biaya x WHERE (x.perusahaan_id,x.asal_id)=(tenant,p_asal)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi asal sudah berubah atau telah digantikan';
    END IF;
    IF NOT EXISTS(SELECT FROM lajur.item_dokumen_biaya x WHERE (x.perusahaan_id,x.dokumen_id)=(tenant,p_asal) AND x.mode_bayar='terutang')
 THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ubah memerlukan sedikitnya satu item terutang';
    END IF;
    IF NOT EXISTS(SELECT FROM lajur.item_dokumen_biaya i JOIN lajur.jangkar_item_biaya m
      ON (m.perusahaan_id,m.dokumen_id,m.urutan)=(i.perusahaan_id,i.dokumen_id,i.urutan)
      WHERE (i.perusahaan_id,i.dokumen_id)=(tenant,p_asal) AND i.mode_bayar='terutang'
      AND i.jumlah>coalesce((SELECT sum(x.jumlah) FILTER(WHERE k.pembayaran_id IS NULL) FROM lajur.pembayaran_item_biaya x
        LEFT JOIN lajur.koreksi_pembayaran_item k ON (k.perusahaan_id,k.pembayaran_id)=(x.perusahaan_id,x.jurnal_id)
        WHERE (x.perusahaan_id,x.dokumen_id,x.urutan)=(tenant,m.jangkar_dokumen_id,m.jangkar_urutan)),0))
    THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ubah dokumen yang seluruh utangnya lunas belum didukung; koreksi pembayaran melalui versi terbaru'; END IF;
    IF jsonb_typeof(p_item) IS DISTINCT FROM 'array' THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Format item pengganti tidak valid';
    END IF;
    IF jsonb_array_length(p_item) NOT BETWEEN 1 AND 40 OR NOT EXISTS(
        SELECT FROM jsonb_array_elements(p_item) x WHERE x->>'mode_bayar'='terutang')
       OR EXISTS(SELECT FROM jsonb_array_elements(p_item) x WHERE x->>'mode_bayar' IS NULL OR x->>'mode_bayar' NOT IN ('terutang','langsung')) THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pertahankan sedikitnya satu item terutang dan cara bayar yang sah';
    END IF;
    IF jsonb_array_length(p_item)<(SELECT count(*) FROM lajur.item_dokumen_biaya WHERE (perusahaan_id,dokumen_id)=(tenant,p_asal))
      AND EXISTS(SELECT FROM lajur.jangkar_item_biaya m JOIN lajur.pembayaran_item_biaya x
        ON (x.perusahaan_id,x.dokumen_id,x.urutan)=(m.perusahaan_id,m.jangkar_dokumen_id,m.jangkar_urutan)
        WHERE (m.perusahaan_id,m.dokumen_id)=(tenant,p_asal))
    THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Item asal dokumen berbayar dipertahankan; tambahkan item terutang di akhir'; END IF;
    IF (SELECT count(*)=1 AND bool_and(x.terbuka) FROM lajur.periode x
        WHERE x.perusahaan_id=tenant AND d.tanggal BETWEEN x.awal AND x.akhir) IS DISTINCT FROM true THEN
        RAISE EXCEPTION USING ERRCODE='P0001',MESSAGE='Periode tanggal asal tidak terbuka';
    END IF;
    SELECT * INTO prev FROM lajur.koreksi_dokumen_biaya x WHERE (x.perusahaan_id,x.pengganti_id)=(tenant,p_asal);
    IF FOUND THEN akar:=prev.akar_id; versi_baru:=prev.versi+1;
    ELSE akar:=p_asal; versi_baru:=2; END IF;
    SELECT x.nomor INTO STRICT nomor_akar FROM lajur.draf_dokumen_biaya x WHERE (x.perusahaan_id,x.id)=(tenant,akar);
    event_id:=gen_random_uuid(); balik_draf:=gen_random_uuid();
    IF EXISTS(SELECT FROM lajur.draf_dokumen_biaya x WHERE (x.perusahaan_id,x.id)=(tenant,target)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas pengganti tidak baru';
    END IF;
    SELECT jsonb_agg(jsonb_build_object('akun',b.akun,'debit',b.kredit,'kredit',b.debit) ORDER BY b.urutan)
      INTO baris FROM lajur.baris_jurnal b WHERE (b.perusahaan_id,b.jurnal_id)=(tenant,p.jurnal_id);
    INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)
      VALUES(balik_draf,tenant,aktor,'Koreksi Biaya · '||nomor_akar||' · balik '||d.nomor,baris);
    balik:=lajur.posting_draf(balik_draf,1,d.tanggal,keys[4]);
    revisi_baru:=lajur.simpan_draf_biaya_dasar(target,0,keys[2],'',d.tanggal,p_referensi,p_item);
    pengganti_jurnal:=lajur.posting_biaya_dasar(target,revisi_baru,keys[3]);
    PERFORM lajur.cek_kas_koreksi_dokumen_biaya(p_asal,target);
    -- Paid anchors retain ordinal, recipient, AP snapshot and historical capacity.
    FOR a IN SELECT i.*,m.jangkar_dokumen_id,m.jangkar_urutan FROM lajur.item_dokumen_biaya i
      JOIN lajur.jangkar_item_biaya m ON (m.perusahaan_id,m.dokumen_id,m.urutan)=(i.perusahaan_id,i.dokumen_id,i.urutan)
      WHERE (i.perusahaan_id,i.dokumen_id)=(tenant,p_asal) AND EXISTS(SELECT FROM lajur.pembayaran_item_biaya x
       WHERE (x.perusahaan_id,x.dokumen_id,x.urutan)=(tenant,m.jangkar_dokumen_id,m.jangkar_urutan)) LOOP
      IF NOT EXISTS(SELECT FROM lajur.item_dokumen_biaya n WHERE (n.perusahaan_id,n.dokumen_id,n.urutan)=(tenant,target,a.urutan)
       AND (n.penerima_id,n.akun_lawan,n.mode_bayar)=(a.penerima_id,a.akun_lawan,a.mode_bayar)
       AND n.jumlah>=lajur.puncak_bayar_biaya(a.jangkar_dokumen_id,a.jangkar_urutan))
      THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Item yang pernah dibayar harus tetap pada posisi, penerima dan akun asal; bruto tidak boleh di bawah puncak pembayaran historis'; END IF;
    END LOOP;
    INSERT INTO lajur.jangkar_item_biaya
     SELECT n.perusahaan_id,n.dokumen_id,n.urutan,akar,
       CASE WHEN EXISTS(SELECT FROM lajur.pembayaran_item_biaya x WHERE (x.perusahaan_id,x.dokumen_id,x.urutan)=(tenant,m.jangkar_dokumen_id,m.jangkar_urutan)) THEN m.jangkar_dokumen_id ELSE n.dokumen_id END,
       CASE WHEN EXISTS(SELECT FROM lajur.pembayaran_item_biaya x WHERE (x.perusahaan_id,x.dokumen_id,x.urutan)=(tenant,m.jangkar_dokumen_id,m.jangkar_urutan)) THEN m.jangkar_urutan ELSE n.urutan END
     FROM lajur.item_dokumen_biaya n LEFT JOIN lajur.jangkar_item_biaya m
      ON (m.perusahaan_id,m.dokumen_id,m.urutan)=(tenant,p_asal,n.urutan)
     WHERE (n.perusahaan_id,n.dokumen_id)=(tenant,target);

    INSERT INTO lajur.koreksi_dokumen_biaya(perusahaan_id,id,akar_id,asal_id,pengganti_id,jurnal_pembalik,
        revisi_asal,versi,tanggal,pengguna_id,permintaan_id,alasan,payload)
      VALUES(tenant,event_id,akar,p_asal,target,balik,p_revisi,versi_baru,d.tanggal,aktor,p_kunci,p_alasan,isi);
    INSERT INTO lajur.reservasi_koreksi_dokumen_biaya(perusahaan_id,permintaan_id,koreksi_id,tahap)
      VALUES(tenant,keys[1],event_id,'parent'),(tenant,keys[2],event_id,'save'),
            (tenant,keys[3],event_id,'post'),(tenant,keys[4],event_id,'reverse');
    PERFORM lajur.cek_konteks_bayar_biaya();
    RETURN lajur.hasil_koreksi_dokumen_biaya(tenant,event_id);
END $$;

-- A lineage-aware reader is mandatory after0016. Old base-table readers fail closed.
CREATE VIEW lajur.item_biaya_terbaca WITH(security_barrier=true) AS
 SELECT i.*,m.akar_id,m.jangkar_dokumen_id,m.jangkar_urutan,
 EXISTS(SELECT FROM lajur.pembayaran_item_biaya p WHERE (p.perusahaan_id,p.dokumen_id,p.urutan)=(i.perusahaan_id,m.jangkar_dokumen_id,m.jangkar_urutan)) AS pernah_dibayar,
 (WITH events AS (
 SELECT p.tanggal,p.jumlah::numeric n FROM lajur.pembayaran_item_biaya p
 WHERE (p.perusahaan_id,p.dokumen_id,p.urutan)=(i.perusahaan_id,m.jangkar_dokumen_id,m.jangkar_urutan)
 UNION ALL SELECT k.tanggal,-p.jumlah::numeric FROM lajur.pembayaran_item_biaya p JOIN lajur.koreksi_pembayaran_item k
 ON (k.perusahaan_id,k.pembayaran_id)=(p.perusahaan_id,p.jurnal_id)
 WHERE (p.perusahaan_id,p.dokumen_id,p.urutan)=(i.perusahaan_id,m.jangkar_dokumen_id,m.jangkar_urutan)
 ), daily AS (SELECT tanggal,sum(n) n FROM events GROUP BY tanggal),running AS (
 SELECT sum(n) OVER(ORDER BY tanggal ROWS UNBOUNDED PRECEDING) n FROM daily)
 SELECT greatest(0,coalesce(max(n),0))::bigint FROM running) AS minimum_bruto,
 coalesce((SELECT sum(p.jumlah) FILTER(WHERE k.pembayaran_id IS NULL) FROM lajur.pembayaran_item_biaya p LEFT JOIN lajur.koreksi_pembayaran_item k
 ON (k.perusahaan_id,k.pembayaran_id)=(p.perusahaan_id,p.jurnal_id)
 WHERE (p.perusahaan_id,p.dokumen_id,p.urutan)=(i.perusahaan_id,m.jangkar_dokumen_id,m.jangkar_urutan)),0) AS dibayar
 FROM lajur.item_dokumen_biaya i JOIN lajur.jangkar_item_biaya m
 ON (m.perusahaan_id,m.dokumen_id,m.urutan)=(i.perusahaan_id,i.dokumen_id,i.urutan)
 WHERE i.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()) AND (SELECT lajur.cek_konteks_bayar_biaya());
CREATE VIEW lajur.pembayaran_biaya_terbaca WITH(security_barrier=true) AS
 SELECT p.*,c.dokumen_id AS diminta_dokumen_id,c.urutan AS diminta_urutan,c.akar_id
 FROM lajur.pembayaran_item_biaya p JOIN lajur.konteks_pembayaran_biaya c
 ON (c.perusahaan_id,c.permintaan_id,c.jenis)=(p.perusahaan_id,p.permintaan_id,'bayar')
 WHERE p.perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()) AND (SELECT lajur.cek_konteks_bayar_biaya());
REVOKE ALL ON lajur.item_biaya_terbaca,lajur.pembayaran_biaya_terbaca FROM PUBLIC;
GRANT SELECT ON lajur.item_biaya_terbaca,lajur.pembayaran_biaya_terbaca TO lajur_pilot_a,lajur_pilot_b;
REVOKE SELECT ON lajur.item_dokumen_biaya,lajur.pembayaran_item_biaya FROM PUBLIC,lajur_pilot_a,lajur_pilot_b;
DO $columns$
DECLARE t text;cols text;
BEGIN
 FOREACH t IN ARRAY ARRAY['item_dokumen_biaya','pembayaran_item_biaya'] LOOP
  SELECT string_agg(quote_ident(attname),',') INTO cols FROM pg_attribute WHERE attrelid=('lajur.'||t)::regclass AND attnum>0 AND NOT attisdropped;
  EXECUTE format('REVOKE SELECT(%s) ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b',cols,t);
 END LOOP;
END $columns$;

REVOKE ALL ON FUNCTION lajur.cek_request_baru_biaya(uuid,uuid),lajur.akar_biaya(uuid,uuid),lajur.kunci_request_biaya(uuid,uuid[]),
 lajur.kunci_akar_biaya(uuid,uuid,uuid[]),lajur.puncak_bayar_biaya(uuid,smallint,date,bigint),
 lajur.cek_konteks_bayar_biaya(),lajur.jaga_konteks_bayar_biaya() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lajur.cek_konteks_bayar_biaya() TO lajur_pilot_a,lajur_pilot_b;

CREATE OR REPLACE FUNCTION lajur.posting_draf(p_draf uuid, p_revisi integer, p_tanggal date, p_kunci uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
    actor uuid; tenant uuid; d lajur.draf%ROWTYPE; existing lajur.jurnal%ROWTYPE;
    item record; debit_value bigint; kredit_value bigint; debit_total numeric := 0;
    kredit_total numeric := 0; period_count integer; period_open boolean;
BEGIN
    IF p_draf IS NULL OR p_revisi IS NULL OR p_tanggal IS NULL OR p_kunci IS NULL THEN
        RAISE EXCEPTION 'Permintaan posting tidak lengkap';
    END IF;
    PERFORM pg_catalog.pg_advisory_xact_lock_shared(714602983771::bigint);
    SELECT pengguna_id,perusahaan_id INTO STRICT actor,tenant FROM lajur.konteks();
    -- Completed journal replay never waits for a late request key after ROOT/DOC.
    SELECT * INTO existing FROM lajur.jurnal WHERE perusahaan_id=tenant AND permintaan_id=p_kunci;
    IF FOUND THEN
        SELECT * INTO d FROM lajur.draf WHERE id=p_draf AND perusahaan_id=tenant;
        IF NOT FOUND OR d.diarsipkan_pada IS NOT NULL THEN RAISE EXCEPTION 'Draf tidak tersedia'; END IF;
        IF existing.draf_id=p_draf AND existing.revisi_draf=p_revisi AND existing.tanggal=p_tanggal THEN RETURN existing.id; END IF;
        RAISE EXCEPTION 'Kunci permintaan sudah digunakan';
    END IF;
    PERFORM lajur.kunci_request_biaya(tenant,ARRAY[p_kunci]);
    SELECT * INTO d FROM lajur.draf WHERE id=p_draf AND perusahaan_id=tenant FOR UPDATE;
    IF NOT FOUND OR d.diarsipkan_pada IS NOT NULL THEN
        RAISE EXCEPTION 'Draf tidak tersedia';
    END IF;
    SELECT * INTO existing FROM lajur.jurnal WHERE perusahaan_id=tenant AND permintaan_id=p_kunci;
    IF FOUND THEN
        IF existing.draf_id=p_draf AND existing.revisi_draf=p_revisi AND existing.tanggal=p_tanggal THEN
            RETURN existing.id;
        END IF;
        RAISE EXCEPTION 'Kunci permintaan sudah digunakan';
    END IF;
    IF current_setting('transaction_isolation')<>'read committed' THEN
        RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Posting baru memerlukan READ COMMITTED';
    END IF;
    IF EXISTS(SELECT FROM lajur.reservasi_koreksi_dokumen_biaya x
        WHERE (x.perusahaan_id,x.permintaan_id)=(tenant,p_kunci)) THEN
        RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kunci sudah digunakan oleh koreksi dokumen Biaya';
    END IF;
    IF d.revisi <> p_revisi THEN RAISE EXCEPTION 'Revisi draf berubah'; END IF;
    IF EXISTS (SELECT 1 FROM lajur.jurnal WHERE perusahaan_id=tenant AND draf_id=p_draf) THEN
        RAISE EXCEPTION 'Draf sudah diposting dengan kunci lain';
    END IF;
    SELECT count(*),bool_and(terbuka) INTO period_count,period_open FROM lajur.periode
        WHERE perusahaan_id=tenant AND p_tanggal BETWEEN awal AND akhir;
    IF period_count <> 1 OR period_open IS DISTINCT FROM true THEN
        RAISE EXCEPTION 'Periode tidak tersedia';
    END IF;
    IF jsonb_typeof(d.baris) <> 'array' OR jsonb_array_length(d.baris) NOT BETWEEN 2 AND 50 THEN
        RAISE EXCEPTION 'Baris jurnal tidak valid';
    END IF;
    FOR item IN SELECT value,ordinality FROM jsonb_array_elements(d.baris) WITH ORDINALITY AS x(value,ordinality)
    LOOP
        IF jsonb_typeof(item.value) <> 'object'
           OR (SELECT count(*) FROM jsonb_object_keys(item.value)) <> 3
           OR NOT (item.value ?& ARRAY['akun','debit','kredit'])
           OR jsonb_typeof(item.value->'akun') <> 'string'
           OR jsonb_typeof(item.value->'debit') <> 'number'
           OR jsonb_typeof(item.value->'kredit') <> 'number'
           OR (item.value->>'debit') !~ '^[0-9]{1,15}$'
           OR (item.value->>'kredit') !~ '^[0-9]{1,15}$' THEN
            RAISE EXCEPTION 'Baris jurnal tidak valid';
        END IF;
        debit_value := (item.value->>'debit')::bigint;
        kredit_value := (item.value->>'kredit')::bigint;
        IF debit_value > 100000000000000 OR kredit_value > 100000000000000
           OR (debit_value > 0) = (kredit_value > 0)
           OR NOT EXISTS (SELECT 1 FROM lajur.rekening WHERE perusahaan_id=tenant
                          AND kode=item.value->>'akun' AND aktif
                          AND NOT EXISTS (SELECT 1 FROM lajur.rekening child WHERE child.perusahaan_id=tenant
                                          AND child.induk_kode=lajur.rekening.kode AND child.aktif)) THEN
            RAISE EXCEPTION 'Akun atau nilai jurnal tidak valid';
        END IF;
        debit_total := debit_total + debit_value;
        kredit_total := kredit_total + kredit_value;
    END LOOP;
    IF debit_total < 1 OR debit_total > 100000000000000 OR debit_total <> kredit_total THEN
        RAISE EXCEPTION 'Jurnal tidak seimbang';
    END IF;
    INSERT INTO lajur.jurnal(id,perusahaan_id,draf_id,revisi_draf,permintaan_id,tanggal,keterangan,diposting_oleh)
        VALUES (d.id,tenant,d.id,d.revisi,p_kunci,p_tanggal,d.keterangan,actor);
    INSERT INTO lajur.baris_jurnal(jurnal_id,perusahaan_id,urutan,akun,debit,kredit)
        SELECT d.id,tenant,ordinality::integer,value->>'akun',
               (value->>'debit')::bigint,(value->>'kredit')::bigint
        FROM jsonb_array_elements(d.baris) WITH ORDINALITY AS x(value,ordinality);
    INSERT INTO lajur.audit_posting(jurnal_id,perusahaan_id,pengguna_id) VALUES(d.id,tenant,actor);
    RETURN d.id;
END $$;
