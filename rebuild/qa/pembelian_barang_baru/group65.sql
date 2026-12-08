-- EXPERIMENTAL / HOLD: settlement branches superseded by REUSE-PEMBELIAN.md.
-- Preserve for refactoring; not an approved installer or release candidate.
-- Grouped asset-purchase source. Not installed independently of successor65.
CREATE TABLE lajur.penerimaan_pembelian65(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi>0),id uuid NOT NULL,
 versi_dokumen uuid NOT NULL,revisi_dokumen integer NOT NULL,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 aksi text NOT NULL CHECK(aksi IN('catat','ubah','batal')),status text NOT NULL CHECK(status IN('diterima','dibatalkan')),
 tanggal date NOT NULL,tanggal_penguasaan date NOT NULL,nomor_bukti text NOT NULL,referensi text NOT NULL,
 payload jsonb NOT NULL,snapshot jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,dokumen_id,revisi,versi_dokumen,revisi_dokumen),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi_dokumen,versi_dokumen)REFERENCES lajur.versi_dokumen_pembelian65(perusahaan_id,dokumen_id,revisi,id),
 CHECK(tanggal BETWEEN '0001-01-01'::date AND '9999-12-31'::date AND tanggal_penguasaan>=tanggal),
 CHECK((aksi='batal')=(status='dibatalkan'))
);
CREATE TABLE lajur.unit_penerimaan_pembelian65(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,revisi integer NOT NULL,id uuid NOT NULL,
 urutan integer NOT NULL CHECK(urutan BETWEEN 1 AND 200),versi_dokumen uuid NOT NULL,revisi_dokumen integer NOT NULL,item_id uuid NOT NULL,
 jumlah numeric NOT NULL CHECK(jumlah>0 AND jumlah<=1000000000 AND scale(jumlah)<=6),serial text NOT NULL,lokasi text NOT NULL,snapshot jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi,id),UNIQUE(perusahaan_id,dokumen_id,revisi,urutan),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi,versi_dokumen,revisi_dokumen)REFERENCES lajur.penerimaan_pembelian65(perusahaan_id,dokumen_id,revisi,versi_dokumen,revisi_dokumen),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi_dokumen,versi_dokumen)REFERENCES lajur.versi_dokumen_pembelian65(perusahaan_id,dokumen_id,revisi,id),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi_dokumen,item_id)REFERENCES lajur.item_dokumen_pembelian65(perusahaan_id,dokumen_id,revisi,id)
);

CREATE TABLE lajur.invoice_pembelian_aset65(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,pemasok_id uuid NOT NULL,nomor text NOT NULL,tanggal date NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id),
 FOREIGN KEY(perusahaan_id,dokumen_id)REFERENCES lajur.dokumen_pembelian65(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pemasok_id)REFERENCES lajur.kontak(perusahaan_id,id),
 CHECK(length(btrim(nomor))BETWEEN 1 AND 120 AND nomor!~'[[:cntrl:]]'),
 CHECK(tanggal BETWEEN '0001-01-01'::date AND '9999-12-31'::date)
);
CREATE UNIQUE INDEX invoice_grup_unik65 ON lajur.invoice_pembelian_aset65(perusahaan_id,pemasok_id,lower(nomor));
CREATE TABLE lajur.peristiwa_pembelian_aset65(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,id uuid NOT NULL,permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 jenis text NOT NULL CHECK(jenis IN('dp','akui','alokasi','balik')),asal_id uuid,dp_id uuid,tanggal date NOT NULL,
 jumlah bigint NOT NULL CHECK(jumlah>0 AND jumlah<=100000000000000),bisnis text NOT NULL CHECK(length(bisnis)BETWEEN 1 AND 240),
 jurnal_id uuid,payload jsonb NOT NULL,snapshot jsonb NOT NULL,waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),UNIQUE(perusahaan_id,asal_id),UNIQUE(perusahaan_id,jenis,bisnis),
 FOREIGN KEY(perusahaan_id,dokumen_id)REFERENCES lajur.dokumen_pembelian65(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.peristiwa_pembelian_aset65(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,dp_id)REFERENCES lajur.peristiwa_pembelian_aset65(perusahaan_id,id),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK((jenis='balik')=(asal_id IS NOT NULL)),CHECK((jenis='alokasi')=(dp_id IS NOT NULL)),CHECK(id<>permintaan_id),
 CHECK((jenis='akui'AND jurnal_id IS NULL)OR(jenis<>'akui'AND jurnal_id=id)OR(jenis='balik'AND jurnal_id IS NULL))
);
CREATE TABLE lajur.identitas_unit_pembelian65(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,unit_id uuid NOT NULL,revisi_penerimaan integer NOT NULL,aset_id uuid NOT NULL,perolehan_id uuid NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,unit_id),UNIQUE(perusahaan_id,aset_id),UNIQUE(perusahaan_id,perolehan_id),
 FOREIGN KEY(perusahaan_id,dokumen_id,revisi_penerimaan,unit_id)REFERENCES lajur.unit_penerimaan_pembelian65(perusahaan_id,dokumen_id,revisi,id),
 FOREIGN KEY(perusahaan_id,aset_id)REFERENCES lajur.aset_register(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,perolehan_id)REFERENCES lajur.perolehan_nonstok_kandidat(perusahaan_id,id)
);
CREATE TABLE lajur.pengakuan_unit_pembelian65(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,peristiwa_id uuid NOT NULL,unit_id uuid NOT NULL,pengakuan_anak uuid NOT NULL,
 basis bigint NOT NULL CHECK(basis>0 AND basis<=100000000000000),
 PRIMARY KEY(perusahaan_id,peristiwa_id,unit_id),UNIQUE(perusahaan_id,pengakuan_anak),
 FOREIGN KEY(perusahaan_id,peristiwa_id)REFERENCES lajur.peristiwa_pembelian_aset65(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,dokumen_id,unit_id)REFERENCES lajur.identitas_unit_pembelian65(perusahaan_id,dokumen_id,unit_id),
 FOREIGN KEY(perusahaan_id,pengakuan_anak)REFERENCES lajur.event_nonstok_kandidat(perusahaan_id,id)
);
CREATE TABLE lajur.konteks_pembelian_anak65(
 perusahaan_id uuid NOT NULL,backend integer NOT NULL,transaksi bigint NOT NULL,dokumen_id uuid NOT NULL,perolehan_id uuid NOT NULL,
 aksi text NOT NULL CHECK(aksi IN('akui','balik')),PRIMARY KEY(perusahaan_id,backend,transaksi,perolehan_id)
);
DO $scope65$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['penerimaan_pembelian65','unit_penerimaan_pembelian65','invoice_pembelian_aset65','peristiwa_pembelian_aset65','identitas_unit_pembelian65','pengakuan_unit_pembelian65','konteks_pembelian_anak65']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant_scope ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks())) WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
  IF n<>'konteks_pembelian_anak65'THEN
   EXECUTE format('CREATE TRIGGER riwayat_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
   EXECUTE format('GRANT SELECT ON lajur.%I TO lajur_pilot_a,lajur_pilot_b',n);
  END IF;
 END LOOP;
END $scope65$;

CREATE INDEX peristiwa_pembelian_dokumen65 ON lajur.peristiwa_pembelian_aset65(perusahaan_id,dokumen_id,waktu,id);
CREATE INDEX kejadian_perolehan65 ON lajur.event_nonstok_kandidat(perusahaan_id,perolehan_id,waktu,id);

CREATE FUNCTION lajur._kunci_invoice_aset65(t uuid,pemasok uuid,nomor text)RETURNS void
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$BEGIN
 PERFORM pg_advisory_xact_lock(hashtextextended('aset/invoice65/'||t::text||'/'||pemasok::text||'/'||lower(btrim(nomor)),0));
END $$;
REVOKE ALL ON FUNCTION lajur._kunci_invoice_aset65(uuid,uuid,text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.jaga_invoice_aset65()RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE grup uuid;
BEGIN
 IF NEW.nomor_tagihan IS NULL THEN RETURN NULL;END IF;
 PERFORM lajur._kunci_invoice_aset65(NEW.perusahaan_id,NEW.pemasok_id,NEW.nomor_tagihan);
 SELECT dokumen_id INTO grup FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,perolehan_id)=(NEW.perusahaan_id,NEW.id);
 IF grup IS NULL THEN
  IF EXISTS(SELECT FROM lajur.invoice_pembelian_aset65 WHERE(perusahaan_id,pemasok_id,lower(nomor))=(NEW.perusahaan_id,NEW.pemasok_id,lower(NEW.nomor_tagihan)))
  OR EXISTS(SELECT FROM lajur.perolehan_nonstok_kandidat WHERE(perusahaan_id,pemasok_id,lower(nomor_tagihan))=(NEW.perusahaan_id,NEW.pemasok_id,lower(NEW.nomor_tagihan))AND id<>NEW.id)THEN
   RAISE EXCEPTION USING ERRCODE='23505',MESSAGE='Nomor tagihan pemasok sudah dipakai pembelian lain';END IF;
 ELSE
  IF NOT EXISTS(SELECT FROM lajur.invoice_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,pemasok_id,lower(nomor),tanggal)=(NEW.perusahaan_id,grup,NEW.pemasok_id,lower(NEW.nomor_tagihan),NEW.tanggal_tagihan))
  OR EXISTS(SELECT FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.pemasok_id,lower(h.nomor_tagihan))=(NEW.perusahaan_id,NEW.pemasok_id,lower(NEW.nomor_tagihan))
   AND NOT EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 u WHERE(u.perusahaan_id,u.perolehan_id,u.dokumen_id)=(h.perusahaan_id,h.id,grup)))THEN
   RAISE EXCEPTION USING ERRCODE='23505',MESSAGE='Kepemilikan invoice grup dan unit tidak sesuai';END IF;
 END IF;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION lajur.jaga_invoice_aset65()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
-- The reviewed source renderer replaces the predecessor unique index atomically
-- with this serialized ownership constraint. This file is not a standalone migration.
DROP INDEX lajur.nomor_invoice_nonstok_kandidat;
CREATE INDEX nomor_invoice_nonstok_kandidat ON lajur.perolehan_nonstok_kandidat(perusahaan_id,pemasok_id,lower(nomor_tagihan))WHERE nomor_tagihan IS NOT NULL;
CREATE CONSTRAINT TRIGGER pemilik_invoice65 AFTER INSERT OR UPDATE ON lajur.perolehan_nonstok_kandidat DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION lajur.jaga_invoice_aset65();

CREATE FUNCTION lajur.simpan_penerimaan_pembelian65(p_doc uuid,p_event uuid,p_key uuid,p_doc_rev integer,p_rev integer,p_aksi text,p_raw jsonb)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;old lajur.penerimaan_pembelian65%ROWTYPE;known lajur.penerimaan_pembelian65%ROWTYPE;
 body jsonb;isi jsonb;units jsonb:='[]';item jsonb;u jsonb;k text;keys uuid[]:='{}';id_unit uuid;q numeric;jumlah numeric;hari date;kontrol date;state text;n integer:=0;fresh boolean;
BEGIN
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_doc IS NULL OR p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_doc=p_key OR p_doc=p_event OR p_doc_rev IS NULL OR p_doc_rev<1 OR p_rev IS NULL OR p_rev NOT BETWEEN 0 AND 2147483646
 OR p_aksi IS NULL OR p_aksi NOT IN('catat','ubah','batal')OR jsonb_typeof(p_raw)IS DISTINCT FROM'object'OR octet_length(p_raw::text)>262144 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, revisi atau isian penerimaan tidak sesuai';END IF;
 body:=jsonb_build_object('dokumen',p_doc,'event',p_event,'revisi_dokumen',p_doc_rev,'basis_revisi',p_rev,'aksi',p_aksi,'isian',p_raw,'kontrak',65);
 fresh:=lajur.klaim_request_aset_kandidat(p_key,'penerimaan',body,p_event);
 SELECT * INTO known FROM lajur.penerimaan_pembelian65 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF fresh OR(known.id,known.dokumen_id,known.pengguna_id,known.payload)IS DISTINCT FROM(p_event,p_doc,a,body)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request penerimaan dipakai isian lain';END IF;
  RETURN p_event;
 END IF;
 IF NOT fresh THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request sudah dipakai jalur lain';END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||p_doc::text,0));
 SELECT * INTO STRICT v FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)ORDER BY revisi DESC LIMIT 1;
 IF v.revisi<>p_doc_rev OR v.status<>'disetujui'OR NOT EXISTS(SELECT FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_doc)AND jenis IN('pesanan','pembelian'))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembelian berubah atau belum disetujui; buka dokumen terbaru';END IF;
 SELECT * INTO old FROM lajur.penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)ORDER BY revisi DESC LIMIT 1;
 IF coalesce(old.revisi,0)<>p_rev
 OR(p_aksi='catat'AND NOT(p_rev=0 OR old.status='dibatalkan'))
 OR(p_aksi IN('ubah','batal')AND(p_rev=0 OR old.status IS DISTINCT FROM'diterima'))
 OR EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penerimaan berubah atau sudah menjadi sumber aset; koreksi harus berjejak';END IF;
 IF p_aksi='batal'THEN
  IF NOT(p_raw?'alasan')OR p_raw-'alasan'<>'{}'::jsonb OR jsonb_typeof(p_raw->'alasan')<>'string'OR length(btrim(p_raw->>'alasan'))NOT BETWEEN 1 AND 240 OR(p_raw->>'alasan')~'[[:cntrl:]]'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Alasan pembatalan penerimaan wajib';END IF;
  isi:=old.snapshot->'isian';state:='dibatalkan';
 ELSE
  IF NOT(p_raw?&ARRAY['tanggal','tanggal_penguasaan','nomor_bukti','referensi','penguasaan','unit'])OR p_raw-ARRAY['tanggal','tanggal_penguasaan','nomor_bukti','referensi','penguasaan','unit']::text[]<>'{}'::jsonb
  OR jsonb_typeof(p_raw->'unit')IS DISTINCT FROM'array'OR jsonb_array_length(p_raw->'unit')NOT BETWEEN 1 AND 200 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Lengkapi tanggal, bukti dan rincian unit penerimaan';END IF;
  FOREACH k IN ARRAY ARRAY['tanggal','tanggal_penguasaan','nomor_bukti','referensi','penguasaan']LOOP
   IF jsonb_typeof(p_raw->k)IS DISTINCT FROM'string'OR length(p_raw->>k)>240 OR(p_raw->>k)~'[[:cntrl:]]'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom penerimaan harus berupa teks yang sah';END IF;
  END LOOP;
  IF p_raw->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p_raw->>'tanggal_penguasaan'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p_raw->>'penguasaan'<>'terverifikasi'OR length(btrim(p_raw->>'nomor_bukti'))NOT BETWEEN 1 AND 120 THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi tanggal dan nomor bukti serta konfirmasi penguasaan';END IF;
  hari:=(p_raw->>'tanggal')::date;kontrol:=(p_raw->>'tanggal_penguasaan')::date;
  IF NOT isfinite(hari)OR NOT isfinite(kontrol)OR hari<v.tanggal OR kontrol<hari OR kontrol>CURRENT_DATE THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa tanggal penerimaan dan penguasaan; tidak digeser otomatis';END IF;
  FOR u IN SELECT value FROM jsonb_array_elements(p_raw->'unit')LOOP
   IF jsonb_typeof(u)IS DISTINCT FROM'object'OR NOT(u?&ARRAY['id','item','jumlah','serial','lokasi'])OR u-ARRAY['id','item','jumlah','serial','lokasi']::text[]<>'{}'::jsonb
   OR EXISTS(SELECT FROM jsonb_each(u)x WHERE jsonb_typeof(x.value)<>'string')OR u->>'jumlah'!~'^[0-9]{1,16}([.][0-9]{1,6})?$'
   OR length(u->>'serial')>160 OR length(u->>'lokasi')>240 OR(u->>'serial')~'[[:cntrl:]]'OR(u->>'lokasi')~'[[:cntrl:]]'THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa identitas, jumlah, serial atau lokasi unit';END IF;
   id_unit:=(u->>'id')::uuid;q:=(u->>'jumlah')::numeric;
   IF id_unit=ANY(keys)OR q<=0 OR q>1000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah unit harus positif dan identitas tidak berulang';END IF;
   SELECT value INTO item FROM jsonb_array_elements(v.snapshot->'isian'->'item')WHERE value->>'id'=(u->>'item')::uuid::text;
   IF item IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Unit harus berasal dari baris Pembelian perusahaan ini';END IF;
   keys:=array_append(keys,id_unit);units:=units||jsonb_build_array(u||jsonb_build_object('id',id_unit,'item',(u->>'item')::uuid,'jumlah',trim_scale(q)::text,'serial',btrim(u->>'serial'),'lokasi',btrim(u->>'lokasi')));
  END LOOP;
  isi:=p_raw||jsonb_build_object('unit',units,'nomor_bukti',btrim(p_raw->>'nomor_bukti'),'referensi',btrim(p_raw->>'referensi'));state:='diterima';
 END IF;
 FOR item IN SELECT value FROM jsonb_array_elements(v.snapshot->'isian'->'item')LOOP
  SELECT coalesce(sum((value->>'jumlah')::numeric),0)INTO jumlah FROM jsonb_array_elements(isi->'unit')WHERE value->>'item'=item->>'id';
  IF jumlah<>(item->>'jumlah')::numeric THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Penerimaan sebagian belum tersedia; jumlah unit setiap baris harus tepat seluruh Pesanan, tidak dibulatkan';END IF;
 END LOOP;
 INSERT INTO lajur.penerimaan_pembelian65(perusahaan_id,dokumen_id,revisi,id,versi_dokumen,revisi_dokumen,permintaan_id,pengguna_id,aksi,status,tanggal,tanggal_penguasaan,nomor_bukti,referensi,payload,snapshot)
 VALUES(t,p_doc,p_rev+1,p_event,v.id,v.revisi,p_key,a,p_aksi,state,(isi->>'tanggal')::date,(isi->>'tanggal_penguasaan')::date,isi->>'nomor_bukti',isi->>'referensi',body,
  jsonb_build_object('isian',isi,'sumber',v.snapshot,'versi_dokumen',v.id,'revisi_dokumen',v.revisi,'nilai_buku','belum_diakui','kontrak',65));
 FOR u IN SELECT value FROM jsonb_array_elements(isi->'unit')LOOP
  n:=n+1;SELECT value INTO STRICT item FROM jsonb_array_elements(v.snapshot->'isian'->'item')WHERE value->>'id'=u->>'item';
  INSERT INTO lajur.unit_penerimaan_pembelian65 VALUES(t,p_doc,p_rev+1,(u->>'id')::uuid,n,v.id,v.revisi,(u->>'item')::uuid,(u->>'jumlah')::numeric,u->>'serial',u->>'lokasi',jsonb_build_object('sumber',item,'isian',u));
 END LOOP;
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_penerimaan_pembelian65(uuid,uuid,uuid,integer,integer,text,jsonb)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.simpan_penerimaan_pembelian65(uuid,uuid,uuid,integer,integer,text,jsonb)TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur._saldo_pembelian_aset65(t uuid,p_doc uuid)RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$SELECT lajur._saldo_pengadaan65('dokumen',t,p_doc)$$;
REVOKE ALL ON FUNCTION lajur._saldo_pembelian_aset65(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._pembayaran_grup_pembelian65(p_doc uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)
RETURNS TABLE(tanggal date,kas text,jumlah bigint,referensi text,asal uuid)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE t uuid;k text;expected text[];BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_nonstok_kandidat();
 IF NOT EXISTS(SELECT FROM lajur.tagihan_pembelian65 WHERE(perusahaan_id,id,jenis)=(t,p_doc,'aset'))THEN RAISE NO_DATA_FOUND;END IF;
 IF p_aksi='bayar'THEN expected:=ARRAY['tanggal','jumlah','akun_kas','bukti'];
 ELSIF p_aksi='balik'AND EXISTS(SELECT FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,tagihan_id,id,jenis)=(t,p_doc,p_asal,'bayar'))THEN expected:=ARRAY['bukti'];
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tindakan bukan pembayaran Pembelian';END IF;
 IF p_event IS NULL OR p_event=p_doc OR jsonb_typeof(p_data)IS DISTINCT FROM'object'
 OR(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(expected)x)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian pembayaran tidak sesuai';END IF;
 FOREACH k IN ARRAY expected LOOP
  IF jsonb_typeof(p_data->k)IS DISTINCT FROM'string'OR length(p_data->>k)>240 OR(p_data->>k)~'[[:cntrl:]]'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian pembayaran harus berupa teks yang sah';END IF;
 END LOOP;
 IF p_aksi='bayar'THEN
  IF p_asal IS NOT NULL OR p_data->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR p_data->>'jumlah'!~'^[1-9][0-9]{0,14}$'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal dan jumlah pembayaran harus sah';END IF;
  tanggal:=(p_data->>'tanggal')::date;kas:=p_data->>'akun_kas';jumlah:=(p_data->>'jumlah')::bigint;
 END IF;
 referensi:=btrim(p_data->>'bukti');IF referensi=''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Referensi pembayaran wajib';END IF;
 asal:=p_asal;RETURN NEXT;
END $$;
REVOKE ALL ON FUNCTION lajur._pembayaran_grup_pembelian65(uuid,uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_keuangan_pembelian65(p_doc uuid,p_event uuid,p_aksi text,p_data jsonb,p_asal uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;r lajur.penerimaan_pembelian65%ROWTYPE;src lajur.peristiwa_pembelian_aset65%ROWTYPE;dp lajur.peristiwa_pembelian_aset65%ROWTYPE;
 balance jsonb;allowed text[];k text;hari date;invoice_day date;n bigint;debit text;credit text;business text;periods jsonb;proof jsonb;unit_basis jsonb:='[]';items jsonb;item jsonb;price jsonb;u record;
 line_total bigint;line_used bigint;unit_value bigint;total bigint:=0;last_unit uuid;source_qty numeric;cash text;ap text;advance text;recognized jsonb;
BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_aksi IN('dp','alokasi')OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,id)=(t,p_doc,p_asal)AND jenis IN('dp','alokasi')))THEN
  RETURN lajur._snapshot_uang_muka_pengadaan65('dokumen',p_doc,p_event,p_aksi,p_data,p_asal);
 END IF;
 IF p_aksi='bayar'OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,tagihan_id,id)=(t,p_doc,p_asal)))THEN
  SELECT * INTO STRICT u FROM lajur._pembayaran_grup_pembelian65(p_doc,p_event,p_aksi,p_data,p_asal);
  RETURN lajur._snapshot_pembayaran27(p_event,p_doc,u.tanggal,u.kas,u.jumlah,u.referensi,u.asal);
 END IF;
 SELECT * INTO v FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)ORDER BY revisi DESC LIMIT 1;
 IF v.id IS NULL OR v.status<>'disetujui'OR NOT EXISTS(SELECT FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_doc)AND jenis IN('pesanan','pembelian'))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembelian belum disetujui atau sudah berubah';END IF;
 IF p_event IS NULL OR p_event=p_doc OR p_aksi IS NULL OR p_aksi NOT IN('akui','balik')OR jsonb_typeof(p_data)IS DISTINCT FROM'object'OR octet_length(p_data::text)>262144 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tindakan atau isian keuangan Pembelian tidak sesuai';END IF;
 allowed:=CASE p_aksi WHEN'dp'THEN ARRAY['tanggal','jumlah','akun_dp','akun_kas','bukti']WHEN'bayar'THEN ARRAY['tanggal','jumlah','akun_kas','bukti']
 WHEN'alokasi'THEN ARRAY['tanggal','jumlah','dp_sumber','bukti']WHEN'akui'THEN ARRAY['tanggal','tanggal_tagihan','nomor_tagihan','penerimaan','scope_pajak','biaya','bunga','akun_utang','akun_dp','item','bukti']ELSE ARRAY['bukti']END;
 IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(allowed)x)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom keuangan tidak sesuai';END IF;
 FOREACH k IN ARRAY allowed LOOP
  IF k='item'THEN CONTINUE;END IF;
  IF jsonb_typeof(p_data->k)IS DISTINCT FROM'string'OR length(p_data->>k)>240 OR(p_data->>k)~'[[:cntrl:]]'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian keuangan harus berupa teks yang sah';END IF;
 END LOOP;
 business:=btrim(p_data->>'bukti');IF business=''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Referensi bukti kejadian wajib';END IF;
 balance:=lajur._saldo_pembelian_aset65(t,p_doc);
 IF(balance->>'dp')::numeric<0 OR(balance->>'utang')::numeric<0 OR(balance->>'akui_aktif')::integer>1 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo Pembelian tidak dapat direkonsiliasi';END IF;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,v.pemasok_id)AND aktif AND'pemasok'=ANY(tipe);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok tidak aktif';END IF;
 IF p_aksi='balik'THEN
  SELECT * INTO src FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,id)=(t,p_doc,p_asal);
  IF src.id IS NULL OR src.jenis='balik'OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,asal_id)=(t,src.id))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber tidak tersedia atau sudah dibalik';END IF;
  hari:=src.tanggal;n:=src.jumlah;
  IF src.jenis='dp'AND EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 x WHERE(x.perusahaan_id,x.dp_id,x.jenis)=(t,src.id,'alokasi')AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(t,x.id)))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP masih dialokasikan; balik alokasi terlebih dahulu';END IF;
  IF src.jenis='akui'THEN
   IF(balance->>'histori_bayar')::bigint>0 OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 x WHERE(x.perusahaan_id,x.dokumen_id,x.jenis)=(t,p_doc,'alokasi'))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan memiliki riwayat pembayaran atau alokasi DP; koreksi pengakuan setelah settlement belum didukung';END IF;
   IF EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 u JOIN lajur.rencana_susut_aset_kandidat p ON(p.perusahaan_id,p.aset_id)=(u.perusahaan_id,u.aset_id)WHERE(u.perusahaan_id,u.dokumen_id)=(t,p_doc))THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pengakuan menjadi dasar rencana penyusutan; penghentian tidak membatalkan rencana';END IF;
  ELSE debit:=src.snapshot->>'kredit';credit:=src.snapshot->>'debit';END IF;
 ELSE
  IF p_asal IS NOT NULL OR p_data->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal kejadian wajib diisi secara eksplisit';END IF;
  hari:=(p_data->>'tanggal')::date;
  IF p_aksi<>'akui'THEN
   IF p_data->>'jumlah'!~'^[1-9][0-9]{0,14}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nominal harus positif dalam nilai minor';END IF;
   n:=(p_data->>'jumlah')::bigint;
  END IF;
 END IF;
 IF NOT isfinite(hari)OR hari>CURRENT_DATE OR hari<v.tanggal THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal kejadian tidak sah atau mendahului Pembelian';END IF;
 SELECT jsonb_agg(jsonb_build_object('id',id,'awal',awal,'akhir',akhir,'terbuka',terbuka)ORDER BY id)INTO periods FROM lajur.periode WHERE perusahaan_id=t AND hari BETWEEN awal AND akhir;
 IF jsonb_array_length(coalesce(periods,'[]'))<>1 OR(periods->0->>'terbuka')::boolean IS DISTINCT FROM true THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tanggal sumber harus dalam tepat satu periode terbuka; tidak digeser';END IF;
 IF p_aksi='akui'THEN
  IF(balance->>'akui_aktif')::integer<>0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembelian sudah memiliki pengakuan aktif';END IF;
  SELECT * INTO r FROM lajur.penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)ORDER BY revisi DESC LIMIT 1;
  IF r.id IS NULL OR r.id<>(p_data->>'penerimaan')::uuid OR r.status<>'diterima'OR r.versi_dokumen<>v.id OR hari<r.tanggal_penguasaan THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Butuh penerimaan penuh dan penguasaan terverifikasi pada versi Pembelian yang sama';END IF;
  IF p_data->>'scope_pajak'<>'tanpa_ppn_biaya_bunga'OR p_data->>'biaya'<>'0'OR p_data->>'bunga'<>'0'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='PPN, biaya atau bunga aset belum dipetakan; bukan dianggap bebas pajak';END IF;
  IF p_data->>'tanggal_tagihan'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'OR length(btrim(p_data->>'nomor_tagihan'))NOT BETWEEN 1 AND 120 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nomor dan tanggal tagihan pemasok wajib';END IF;
  invoice_day:=(p_data->>'tanggal_tagihan')::date;
  IF invoice_day<r.tanggal OR hari<invoice_day THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan sebelum penerimaan atau pengakuan sebelum tagihan belum didukung';END IF;
  IF EXISTS(SELECT FROM lajur.invoice_pembelian_aset65 x WHERE(x.perusahaan_id,x.dokumen_id)=(t,p_doc)AND(x.pemasok_id,x.nomor,x.tanggal)IS DISTINCT FROM(v.pemasok_id,btrim(p_data->>'nomor_tagihan'),invoice_day))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas invoice historis tidak ditulis ulang; gunakan koreksi yang sah';END IF;
  ap:=p_data->>'akun_utang';advance:=p_data->>'akun_dp';
  IF NOT lajur.akun_biaya_terutang_sesuai(t,ap,'utang')OR NOT lajur._akun_aset_nonkas62(t,advance)OR ap=advance THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih akun utang dan uang muka yang berbeda dan sah';END IF;
  IF jsonb_typeof(p_data->'item')IS DISTINCT FROM'array'OR jsonb_array_length(p_data->'item')<>jsonb_array_length(v.snapshot->'isian'->'item')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Harga aktual dan akun harus mencakup seluruh baris Pembelian';END IF;
  IF EXISTS(SELECT FROM jsonb_array_elements(p_data->'item')x GROUP BY x->>'id'HAVING count(*)>1)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas baris harga aktual berulang';END IF;
  FOR item IN SELECT value FROM jsonb_array_elements(v.snapshot->'isian'->'item')LOOP
   SELECT value INTO price FROM jsonb_array_elements(p_data->'item')WHERE value->>'id'=item->>'id';
   IF price IS NULL OR jsonb_typeof(price)<>'object'OR NOT(price?&ARRAY['id','harga','akun_aset'])OR price-ARRAY['id','harga','akun_aset']::text[]<>'{}'::jsonb
   OR EXISTS(SELECT FROM jsonb_each(price)x WHERE jsonb_typeof(x.value)<>'string')OR price->>'harga'!~'^[0-9]{1,16}([.][0-9]{1,2})?$'
   OR(price->>'harga')::numeric>9999999999999.99 OR NOT lajur._akun_aset_nonkas62(t,price->>'akun_aset')OR price->>'akun_aset'=ANY(ARRAY[ap,advance])THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Periksa harga tagihan dan akun aset pada setiap baris';END IF;
   line_total:=round((item->>'jumlah')::numeric*(price->>'harga')::numeric*100);line_used:=0;
   SELECT id INTO STRICT last_unit FROM lajur.unit_penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,revisi,item_id)=(t,p_doc,r.revisi,(item->>'id')::uuid)ORDER BY urutan DESC LIMIT 1;
   FOR u IN SELECT * FROM lajur.unit_penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,revisi,item_id)=(t,p_doc,r.revisi,(item->>'id')::uuid)ORDER BY urutan LOOP
    unit_value:=CASE WHEN u.id=last_unit THEN line_total-line_used ELSE round(u.jumlah*(price->>'harga')::numeric*100)END;
    IF unit_value<=0 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Basis unit harus positif; nilai nol tidak dinaikkan otomatis';END IF;
    line_used:=line_used+unit_value;
    unit_basis:=unit_basis||jsonb_build_array(jsonb_build_object('unit',u.id,'item',u.item_id,'jumlah',trim_scale(u.jumlah)::text,'basis',unit_value,'akun_aset',price->>'akun_aset','akun_dp',advance,'akun_utang',ap,'sumber',u.snapshot,'revisi_penerimaan',r.revisi));
   END LOOP;
   IF line_used<>line_total THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi basis unit tidak sama dengan tagihan';END IF;
   total:=total+line_total;
  END LOOP;
  n:=total;proof:=to_jsonb(r);debit:=NULL;credit:=ap;
 END IF;
 IF n IS NULL OR n<=0 OR n>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nilai kejadian di luar batas jurnal';END IF;
 IF cash IS NOT NULL AND NOT lajur.akun_biaya_terutang_sesuai(t,cash,'kas')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih rekening Kas atau Bank yang aktif';END IF;
 RETURN jsonb_build_object('perusahaan',t,'aktor',a,'dokumen',p_doc,'versi_dokumen',v.id,'revisi_dokumen',v.revisi,'sumber',v.snapshot,'event',p_event,'aksi',p_aksi,'data',p_data,'asal',p_asal,
 'tanggal',hari,'jumlah',n,'bisnis',business,'debit',debit,'kredit',credit,'saldo',balance,'penerimaan',proof,'basis_unit',unit_basis,'sumber_dp',to_jsonb(dp),'sumber_pembalik',to_jsonb(src),'periode',periods,'kontrak',65);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_keuangan_pembelian65(uuid,uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_keuangan_pembelian65(uuid,uuid,text,jsonb,uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$BEGIN
 PERFORM lajur._kontrak_aset62();RETURN lajur._snapshot_keuangan_pembelian65($1,$2,$3,$4,$5);
END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_keuangan_pembelian65(uuid,uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.pratinjau_keuangan_pembelian65(uuid,uuid,text,jsonb,uuid)TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur._kunci_anak_pembelian65(p_key uuid,p_unit uuid,p_slot text)RETURNS uuid
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$SELECT md5('lajur/pembelian65/key/'||p_key::text||'/'||p_unit::text||'/'||p_slot)::uuid$$;
REVOKE ALL ON FUNCTION lajur._kunci_anak_pembelian65(uuid,uuid,text)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.simpan_keuangan_pembelian65(p_doc uuid,p_event uuid,p_key uuid,p_aksi text,p_data jsonb,p_asal uuid,p_fp text)RETURNS uuid
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;v lajur.versi_dokumen_pembelian65%ROWTYPE;r lajur.penerimaan_pembelian65%ROWTYPE;known lajur.peristiwa_pembelian_aset65%ROWTYPE;src lajur.peristiwa_pembelian_aset65%ROWTYPE;
 snap jsonb;body jsonb;keys uuid[];u record;b jsonb;k text;asset uuid;acquisition uuid;proof_id uuid;child_event uuid;child_key uuid;child_data jsonb;child_snap jsonb;child_fp text;
 existing lajur.identitas_unit_pembelian65%ROWTYPE;profile lajur.profil_akun_aset62%ROWTYPE;meta_only boolean;fresh boolean;actual_sum bigint:=0;back_count integer:=0;ds jsonb;event_kind text;
BEGIN
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_nonstok_kandidat();
 IF p_aksi IN('dp','alokasi')OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,id)=(t,p_doc,p_asal)AND jenis IN('dp','alokasi')))THEN
  RETURN lajur._simpan_uang_muka_pengadaan65('dokumen',p_doc,p_event,p_key,p_aksi,p_data,p_asal,p_fp);
 END IF;
 IF p_aksi='bayar'OR(p_aksi='balik'AND EXISTS(SELECT FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,tagihan_id,id)=(t,p_doc,p_asal)))THEN
  SELECT * INTO STRICT u FROM lajur._pembayaran_grup_pembelian65(p_doc,p_event,p_aksi,p_data,p_asal);
  RETURN lajur._simpan_pembayaran27(p_event,p_doc,p_key,p_fp,u.tanggal,u.kas,u.jumlah,u.referensi,u.asal);
 END IF;
 IF p_doc IS NULL OR p_event IS NULL OR p_key IS NULL OR p_event=p_key OR p_doc=p_key OR p_doc=p_event OR p_aksi IS NULL OR p_aksi NOT IN('akui','balik')
 OR p_fp IS NULL OR(p_fp<>''AND p_fp!~'^[0-9a-f]{64}$')THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan keuangan tidak sesuai';END IF;
 body:=jsonb_build_object('dokumen',p_doc,'event',p_event,'aksi',p_aksi,'isian',p_data,'asal',p_asal,'fingerprint',p_fp,'kontrak',65);
 keys:=ARRAY[p_key];
 IF p_aksi='akui'THEN
  FOR u IN SELECT x.id FROM lajur.unit_penerimaan_pembelian65 x JOIN lajur.penerimaan_pembelian65 z ON(z.perusahaan_id,z.dokumen_id,z.revisi)=(x.perusahaan_id,x.dokumen_id,x.revisi)
   WHERE(x.perusahaan_id,x.dokumen_id,z.id)=(t,p_doc,(p_data->>'penerimaan')::uuid)ORDER BY x.urutan LOOP
   FOREACH k IN ARRAY ARRAY['register','tiba','akun','perolehan','bukti','review','uang']LOOP keys:=array_append(keys,lajur._kunci_anak_pembelian65(p_key,u.id,k));END LOOP;
  END LOOP;
 ELSIF p_aksi='balik'THEN
  SELECT * INTO src FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,dokumen_id,id)=(t,p_doc,p_asal);
  IF src.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
  IF src.jenis='akui'THEN
   FOR u IN SELECT unit_id FROM lajur.pengakuan_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,peristiwa_id)=(t,p_doc,src.id)ORDER BY unit_id LOOP
    keys:=array_append(keys,lajur._kunci_anak_pembelian65(p_key,u.unit_id,'balik'));
   END LOOP;
  END IF;
 END IF;
 IF cardinality(keys)<>(SELECT count(DISTINCT x)FROM unnest(keys)x)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan anak berulang';END IF;
 -- Effective62/63 request contract: all7146071 keys precede documents and AST numbers.
 PERFORM lajur._kunci_request_aset62(t,keys);
 IF p_aksi='balik'AND src.jenis<>'akui'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Sumber bukan pengakuan';END IF;
 meta_only:=true;fresh:=lajur.klaim_request_aset_kandidat(p_key,'perolehan',body,p_event);
 SELECT * INTO known FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF fresh OR(known.id,known.dokumen_id,known.pengguna_id,known.payload)IS DISTINCT FROM(p_event,p_doc,a,body)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request keuangan dipakai isian lain';END IF;
  RETURN p_event;
 END IF;
 IF NOT fresh THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request dipakai jalur lain';END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('lajur/dokumen-pembelian65/'||t::text||'/'||p_doc::text,0));
 SELECT * INTO STRICT v FROM lajur.versi_dokumen_pembelian65 WHERE(perusahaan_id,dokumen_id)=(t,p_doc)ORDER BY revisi DESC LIMIT 1;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,v.pemasok_id)FOR SHARE;
 snap:=lajur._snapshot_keuangan_pembelian65(p_doc,p_event,p_aksi,p_data,p_asal);
 IF p_fp<>''AND p_fp<>encode(sha256(convert_to(snap::text,'UTF8')),'hex')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Dampak keuangan berubah; periksa ulang isian yang tetap tersimpan';END IF;
 IF EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,jenis,bisnis)=(t,p_aksi,snap->>'bisnis'))THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti kejadian keuangan sudah dipakai';END IF;
 IF p_aksi='akui'THEN
  SELECT * INTO STRICT r FROM lajur.penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,id)=(t,p_doc,(p_data->>'penerimaan')::uuid);
  PERFORM lajur._kunci_invoice_aset65(t,v.pemasok_id,p_data->>'nomor_tagihan');
  IF EXISTS(SELECT FROM lajur.perolehan_nonstok_kandidat h WHERE(h.perusahaan_id,h.pemasok_id,lower(h.nomor_tagihan))=(t,v.pemasok_id,lower(btrim(p_data->>'nomor_tagihan')))
   AND NOT EXISTS(SELECT FROM lajur.identitas_unit_pembelian65 x WHERE(x.perusahaan_id,x.perolehan_id,x.dokumen_id)=(t,h.id,p_doc)))THEN RAISE EXCEPTION USING ERRCODE='23505',MESSAGE='Invoice pemasok telah dimiliki Pembelian lain';END IF;
  INSERT INTO lajur.invoice_pembelian_aset65 VALUES(t,p_doc,v.pemasok_id,btrim(p_data->>'nomor_tagihan'),(p_data->>'tanggal_tagihan')::date)ON CONFLICT(perusahaan_id,dokumen_id)DO NOTHING;
  FOR b IN SELECT value FROM jsonb_array_elements(snap->'basis_unit')LOOP
   SELECT * INTO STRICT u FROM lajur.unit_penerimaan_pembelian65 WHERE(perusahaan_id,dokumen_id,revisi,id)=(t,p_doc,r.revisi,(b->>'unit')::uuid);
   SELECT * INTO existing FROM lajur.identitas_unit_pembelian65 WHERE(perusahaan_id,dokumen_id,unit_id)=(t,p_doc,u.id);
   asset:=coalesce(existing.aset_id,md5('lajur/pembelian65/asset/'||t::text||'/'||p_doc::text||'/'||u.id::text)::uuid);
   acquisition:=coalesce(existing.perolehan_id,md5('lajur/pembelian65/acquisition/'||asset::text)::uuid);
   proof_id:=md5('lajur/pembelian65/proof/'||asset::text||'/'||r.id::text)::uuid;
   IF existing.aset_id IS NULL THEN
    PERFORM lajur.simpan_aset_register62(asset,0,lajur._kunci_anak_pembelian65(p_key,u.id,'register'),'tambah',jsonb_build_object('nomor','','nama',u.snapshot->'sumber'->>'nama','kategori',u.snapshot->'sumber'->>'jenis','catatan','Dari Pembelian '||p_doc::text,'mode','belum_ditentukan'));
    PERFORM lajur.simpan_aset_register62(asset,1,lajur._kunci_anak_pembelian65(p_key,u.id,'tiba'),'catat_tiba',jsonb_build_object('tanggal',r.tanggal::text));
    PERFORM lajur.simpan_profil_akun_aset62(asset,lajur._kunci_anak_pembelian65(p_key,u.id,'akun'),0,jsonb_build_object('akun_aset',b->>'akun_aset','akun_dp',b->>'akun_dp','akun_utang',b->>'akun_utang','akun_beban',NULL,'akun_akumulasi',NULL,'referensi','Pembelian '||p_doc::text));
    PERFORM lajur.buat_perolehan_aset62(acquisition,lajur._kunci_anak_pembelian65(p_key,u.id,'perolehan'),asset,v.pemasok_id,
     CASE WHEN(SELECT jenis FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_doc))='pembelian'THEN'langsung'ELSE'pesanan'END,
     CASE WHEN(SELECT jenis FROM lajur.dokumen_pembelian65 WHERE(perusahaan_id,id)=(t,p_doc))='pembelian'THEN NULL ELSE v.tanggal END,
     'Pembelian '||p_doc::text,'IDR');
    INSERT INTO lajur.identitas_unit_pembelian65 VALUES(t,p_doc,u.id,r.revisi,asset,acquisition);
    child_data:=jsonb_build_object('jenis','bast','nomor',r.nomor_bukti,'digest',encode(sha256(convert_to(jsonb_build_object('penerimaan',r.id,'snapshot',r.snapshot,'unit',u.id)::text,'UTF8')),'hex'),
     'tanggal_serah_terima',r.tanggal::text,'tanggal_diterima',r.tanggal::text,'referensi','Turunan data penerimaan '||r.id::text,'mengganti','');
    PERFORM lajur.simpan_penerimaan_aset62(acquisition,proof_id,md5('lajur/pembelian65/proof-record/'||proof_id::text)::uuid,lajur._kunci_anak_pembelian65(p_key,u.id,'bukti'),0,'catat',child_data);
    PERFORM lajur.simpan_penerimaan_aset62(acquisition,proof_id,md5('lajur/pembelian65/proof-review/'||proof_id::text)::uuid,lajur._kunci_anak_pembelian65(p_key,u.id,'review'),1,'terima',
     jsonb_build_object('penguasaan','terverifikasi','tanggal_penguasaan',r.tanggal_penguasaan::text,'referensi_review','Pengakuan berdasar review penerimaan '||r.id::text));
   ELSE
    SELECT * INTO STRICT profile FROM lajur.profil_akun_aset62 WHERE(perusahaan_id,aset_id)=(t,asset)ORDER BY revisi DESC LIMIT 1;
    IF(profile.akun_aset,profile.akun_dp,profile.akun_utang)IS DISTINCT FROM(b->>'akun_aset',b->>'akun_dp',b->>'akun_utang')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan akun unit historis berubah; koreksi akun memerlukan jalur berjejak';END IF;
   END IF;
   INSERT INTO lajur.konteks_pembelian_anak65 VALUES(t,pg_backend_pid(),txid_current(),p_doc,acquisition,'akui');
   child_event:=md5('lajur/pembelian65/recognition/'||p_event::text||'/'||u.id::text)::uuid;child_key:=lajur._kunci_anak_pembelian65(p_key,u.id,'uang');
   child_data:=jsonb_build_object('tanggal',p_data->>'tanggal','jumlah',b->>'basis','nomor_tagihan',btrim(p_data->>'nomor_tagihan'),'tanggal_tagihan',p_data->>'tanggal_tagihan',
    'bukti','Alokasi unit '||child_event::text,'scope_pajak','tanpa_ppn_biaya_bunga','bunga','0','biaya','0','penerimaan_id',proof_id);
   child_snap:=lajur.snapshot_perolehan_aset62(acquisition,child_event,'akui',child_data,NULL);child_fp:=encode(sha256(convert_to(child_snap::text,'UTF8')),'hex');
   PERFORM lajur.simpan_perolehan_aset62(acquisition,child_event,child_key,'akui',child_data,NULL,child_fp);
   DELETE FROM lajur.konteks_pembelian_anak65 WHERE(perusahaan_id,backend,transaksi,perolehan_id)=(t,pg_backend_pid(),txid_current(),acquisition);
   INSERT INTO lajur.pengakuan_unit_pembelian65 VALUES(t,p_doc,p_event,u.id,child_event,(b->>'basis')::bigint);
   actual_sum:=actual_sum+(b->>'basis')::bigint;
  END LOOP;
  IF actual_sum<>(snap->>'jumlah')::bigint THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jumlah pengakuan unit berbeda dari invoice induk';END IF;
 ELSIF meta_only THEN
  FOR u IN SELECT x.unit_id,x.pengakuan_anak,i.perolehan_id FROM lajur.pengakuan_unit_pembelian65 x JOIN lajur.identitas_unit_pembelian65 i ON(i.perusahaan_id,i.dokumen_id,i.unit_id)=(x.perusahaan_id,x.dokumen_id,x.unit_id)
   WHERE(x.perusahaan_id,x.dokumen_id,x.peristiwa_id)=(t,p_doc,p_asal)ORDER BY x.unit_id LOOP
   INSERT INTO lajur.konteks_pembelian_anak65 VALUES(t,pg_backend_pid(),txid_current(),p_doc,u.perolehan_id,'balik');
   child_event:=md5('lajur/pembelian65/reverse/'||p_event::text||'/'||u.unit_id::text)::uuid;child_key:=lajur._kunci_anak_pembelian65(p_key,u.unit_id,'balik');child_data:=jsonb_build_object('bukti','Pembalik alokasi unit '||child_event::text);
   child_snap:=lajur.snapshot_perolehan_aset62(u.perolehan_id,child_event,'balik',child_data,u.pengakuan_anak);child_fp:=encode(sha256(convert_to(child_snap::text,'UTF8')),'hex');
   PERFORM lajur.simpan_perolehan_aset62(u.perolehan_id,child_event,child_key,'balik',child_data,u.pengakuan_anak,child_fp);
   DELETE FROM lajur.konteks_pembelian_anak65 WHERE(perusahaan_id,backend,transaksi,perolehan_id)=(t,pg_backend_pid(),txid_current(),u.perolehan_id);
   back_count:=back_count+1;
  END LOOP;
  IF back_count=0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pengakuan anak sumber tidak ditemukan';END IF;
 END IF;
 INSERT INTO lajur.peristiwa_pembelian_aset65(perusahaan_id,dokumen_id,id,permintaan_id,pengguna_id,jenis,asal_id,dp_id,tanggal,jumlah,bisnis,jurnal_id,payload,snapshot)
 VALUES(t,p_doc,p_event,p_key,a,p_aksi,p_asal,CASE WHEN p_aksi='alokasi'THEN(p_data->>'dp_sumber')::uuid END,(snap->>'tanggal')::date,(snap->>'jumlah')::bigint,snap->>'bisnis',CASE WHEN NOT meta_only THEN p_event END,body,snap);
 RETURN p_event;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_keuangan_pembelian65(uuid,uuid,uuid,text,jsonb,uuid,text)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.simpan_keuangan_pembelian65(uuid,uuid,uuid,text,jsonb,uuid,text)TO lajur_pilot_a,lajur_pilot_b;
