-- Candidate70: advance/allocation adapters only. Shared65 is the financial
-- writer; posting37/reversal and payment27 remain canonical. No marker/grants.
SET LOCAL ROLE postgres;
DO $before70$ BEGIN
 IF lajur.registri_penyelesaian69()IS DISTINCT FROM'de71c6008c7a9871942a7b24d936aae60c2bdc2a12b24a891c828e8b2a8f59aa'
 OR EXISTS(SELECT FROM lajur.migrasi_modul WHERE versi LIKE'0070%')
 OR to_regclass('lajur.dokumen_uang_muka70')IS NOT NULL THEN
  RAISE EXCEPTION 'Exact69 and absent70 required';END IF;
END $before70$;
SET LOCAL ROLE lajur_pilot_owner;

CREATE TABLE lajur.nomor_uang_muka70(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),jenis text NOT NULL CHECK(jenis IN('advance','allocation')),
 tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),terakhir bigint NOT NULL CHECK(terakhir>0),
 PRIMARY KEY(perusahaan_id,jenis,tahun)
);
CREATE TABLE lajur.dokumen_uang_muka70(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),id uuid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('advance','allocation')),pesanan_id uuid NOT NULL,
 pesanan_revisi integer NOT NULL CHECK(pesanan_revisi BETWEEN 1 AND 1000000),pesanan_versi uuid NOT NULL,
 tahun integer NOT NULL CHECK(tahun BETWEEN 1 AND 9999),urutan bigint NOT NULL CHECK(urutan>0),nomor text NOT NULL,
 PRIMARY KEY(perusahaan_id,id),UNIQUE(perusahaan_id,id,jenis),UNIQUE(perusahaan_id,nomor),
 UNIQUE(perusahaan_id,jenis,tahun,urutan),
 FOREIGN KEY(perusahaan_id,pesanan_id,pesanan_revisi,pesanan_versi)
 REFERENCES lajur.versi_dokumen_pembelian65(perusahaan_id,dokumen_id,revisi,id),
 CHECK(nomor~'^(UMP|ADP)-[0-9]{4}-[0-9]{6,}$')
);
CREATE TABLE lajur.versi_uang_muka70(
 perusahaan_id uuid NOT NULL,dokumen_id uuid NOT NULL,jenis text NOT NULL,
 revisi integer NOT NULL CHECK(revisi BETWEEN 1 AND 1000000),id uuid NOT NULL,asal_id uuid,
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 aksi text NOT NULL CHECK(aksi IN('create','update','delete')),status text NOT NULL CHECK(status IN('aktif','dihapus')),
 tanggal date NOT NULL,jumlah bigint NOT NULL CHECK(jumlah BETWEEN 1 AND 100000000000000),referensi text NOT NULL,
 dp_dokumen uuid,dp_revisi integer,dp_versi uuid,
 tagihan_id uuid,tagihan_revisi integer,tagihan_versi uuid,
 posting_event uuid,pembalik_event uuid,payload jsonb NOT NULL,snapshot jsonb NOT NULL,
 PRIMARY KEY(perusahaan_id,dokumen_id,revisi),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),
 UNIQUE(perusahaan_id,dokumen_id,revisi,id),UNIQUE(perusahaan_id,posting_event),UNIQUE(perusahaan_id,pembalik_event),
 FOREIGN KEY(perusahaan_id,dokumen_id,jenis)REFERENCES lajur.dokumen_uang_muka70(perusahaan_id,id,jenis),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.versi_uang_muka70(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,dp_dokumen,dp_revisi,dp_versi)
 REFERENCES lajur.versi_uang_muka70(perusahaan_id,dokumen_id,revisi,id),
 FOREIGN KEY(perusahaan_id,tagihan_id,tagihan_revisi,tagihan_versi)
 REFERENCES lajur.versi_penyelesaian69(perusahaan_id,dokumen_id,revisi,id),
 FOREIGN KEY(perusahaan_id,posting_event)REFERENCES lajur.peristiwa_pembelian_aset65(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pembalik_event)REFERENCES lajur.peristiwa_pembelian_aset65(perusahaan_id,id),
 CHECK((aksi='create')=(revisi=1)),CHECK((revisi=1)=(asal_id IS NULL)),CHECK((aksi='delete')=(status='dihapus')),
 CHECK((aksi='create'AND posting_event IS NOT NULL AND pembalik_event IS NULL)
 OR(aksi='update'AND posting_event IS NOT NULL AND pembalik_event IS NOT NULL)
 OR(aksi='delete'AND posting_event IS NULL AND pembalik_event IS NOT NULL)),
 CHECK((jenis='advance'AND num_nonnulls(dp_dokumen,dp_revisi,dp_versi,tagihan_id,tagihan_revisi,tagihan_versi)=0)
 OR(jenis='allocation'AND num_nonnulls(dp_dokumen,dp_revisi,dp_versi,tagihan_id,tagihan_revisi,tagihan_versi)=6)),
 CHECK(length(referensi)BETWEEN 1 AND 240 AND referensi=btrim(referensi)),
 CHECK(jsonb_typeof(payload)='object'AND jsonb_typeof(snapshot)='object')
);
CREATE INDEX sumber_uang_muka70 ON lajur.dokumen_uang_muka70(perusahaan_id,pesanan_id,jenis,id);
CREATE INDEX daftar_uang_muka70 ON lajur.versi_uang_muka70(perusahaan_id,tanggal DESC,dokumen_id,revisi DESC);
CREATE INDEX tagihan_uang_muka70 ON lajur.versi_uang_muka70(perusahaan_id,tagihan_id,posting_event)WHERE tagihan_id IS NOT NULL;
DO $tables70$DECLARE n text;BEGIN
 FOREACH n IN ARRAY ARRAY['nomor_uang_muka70','dokumen_uang_muka70','versi_uang_muka70']LOOP
  EXECUTE format('ALTER TABLE lajur.%I ENABLE ROW LEVEL SECURITY',n);
  EXECUTE format('ALTER TABLE lajur.%I FORCE ROW LEVEL SECURITY',n);
  EXECUTE format('CREATE POLICY tenant ON lajur.%I USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))',n);
  EXECUTE format('REVOKE ALL ON lajur.%I FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',n);
  IF n<>'nomor_uang_muka70'THEN
   EXECUTE format('CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.%I FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku()',n);
  END IF;
 END LOOP;
END $tables70$;

-- These two helpers are the sole allocation read definition for source65,
-- payment27, summary69, the AP projection and the advance reader.
CREATE FUNCTION lajur._alokasi_tagihan70(t uuid,doc uuid,cutoff date DEFAULT NULL,p_kecuali uuid DEFAULT NULL)
RETURNS TABLE(jumlah bigint,histori text,jumlah_histori bigint)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE n numeric;BEGIN
 SELECT coalesce(sum(CASE WHEN e.id IS DISTINCT FROM p_kecuali AND NOT EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 b
  WHERE(b.perusahaan_id,b.asal_id)=(e.perusahaan_id,e.id)AND(cutoff IS NULL OR b.tanggal<=cutoff))
  THEN e.jumlah::numeric ELSE 0::numeric END),0),
  encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(e.id,e.dp_id,e.jumlah,e.tanggal,
   (SELECT jsonb_agg(jsonb_build_array(b.id,b.jumlah,b.tanggal)ORDER BY b.id)FROM lajur.peristiwa_pembelian_aset65 b
    WHERE(b.perusahaan_id,b.asal_id)=(e.perusahaan_id,e.id)AND(cutoff IS NULL OR b.tanggal<=cutoff)))ORDER BY e.id),'[]')::text,'UTF8')),'hex'),count(*)
 INTO n,histori,jumlah_histori
 FROM lajur.versi_uang_muka70 v JOIN lajur.peristiwa_pembelian_aset65 e ON(e.perusahaan_id,e.id)=(v.perusahaan_id,v.posting_event)
 WHERE(v.perusahaan_id,v.tagihan_id)=(t,doc)AND v.jenis='allocation'AND e.jenis='alokasi'
 AND(cutoff IS NULL OR e.tanggal<=cutoff);
 IF n<0 OR n>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo alokasi tagihan tidak sah';END IF;
 jumlah:=n::bigint;RETURN NEXT;
END $$;
REVOKE ALL ON FUNCTION lajur._alokasi_tagihan70(uuid,uuid,date,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._sisa_dp_event70(t uuid,dp uuid,p_kecuali uuid DEFAULT NULL)
RETURNS TABLE(jumlah bigint,terpakai bigint,sisa bigint,histori text)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE e lajur.peristiwa_pembelian_aset65%ROWTYPE;n numeric;BEGIN
 SELECT *INTO STRICT e FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,id,jenis)=(t,dp,'dp');
 IF EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(t,e.id))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP sumber sudah dibalik';END IF;
 SELECT coalesce(sum(a.jumlah::numeric)FILTER(WHERE a.id IS DISTINCT FROM p_kecuali AND NOT EXISTS(
  SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(a.perusahaan_id,a.id))),0),
 encode(sha256(convert_to(coalesce(jsonb_agg(to_jsonb(a)ORDER BY a.id),'[]')::text,'UTF8')),'hex')
 INTO n,histori FROM lajur.peristiwa_pembelian_aset65 a WHERE(a.perusahaan_id,a.dp_id,a.jenis)=(t,dp,'alokasi');
 IF n<0 OR n>e.jumlah THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Pemakaian DP tidak dapat direkonsiliasi';END IF;
 jumlah:=e.jumlah;terpakai:=n::bigint;sisa:=jumlah-terpakai;RETURN NEXT;
END $$;
REVOKE ALL ON FUNCTION lajur._sisa_dp_event70(uuid,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._sumber_invoice_uang70(t uuid,doc uuid,p_versi uuid DEFAULT NULL,p_kecuali uuid DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE h lajur.dokumen_penyelesaian69%ROWTYPE;v lajur.versi_penyelesaian69%ROWTYPE;
 receipt lajur.penerimaan_barang68%ROWTYPE;allocation record;paid numeric;history text;
BEGIN
 SELECT *INTO STRICT h FROM lajur.dokumen_penyelesaian69 WHERE(perusahaan_id,id,jenis)=(t,doc,'invoice');
 SELECT *INTO STRICT v FROM lajur.versi_penyelesaian69 WHERE(perusahaan_id,dokumen_id)=(t,doc)ORDER BY revisi DESC LIMIT 1;
 IF v.status<>'aktif'OR(p_versi IS NOT NULL AND v.id<>p_versi)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Tagihan tujuan berubah atau dihapus';END IF;
 SELECT *INTO STRICT receipt FROM lajur.penerimaan_barang68 WHERE(perusahaan_id,id)=(t,h.penerimaan_id);
 SELECT *INTO STRICT allocation FROM lajur._alokasi_tagihan70(t,doc,NULL,p_kecuali);
 SELECT coalesce(sum(CASE z.jenis WHEN'bayar'THEN z.jumlah::numeric ELSE-z.jumlah::numeric END),0),
  encode(sha256(convert_to(coalesce(jsonb_agg(to_jsonb(z)ORDER BY z.id),'[]')::text,'UTF8')),'hex')
 INTO paid,history FROM lajur.pembayaran_pembelian z WHERE(z.perusahaan_id,z.tagihan_id)=(t,doc);
 IF paid<0 OR paid+allocation.jumlah>v.total_minor THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Utang tagihan tidak dapat direkonsiliasi';END IF;
 RETURN jsonb_build_object('document_id',doc,'event_id',v.id,'revision',v.revisi,'number',h.nomor,'date',v.tanggal,
  'order_id',receipt.pesanan_id,'order_version_id',receipt.versi_pesanan,'order_revision',receipt.revisi_pesanan,
  'supplier_id',h.pemasok_id,'gross_minor',v.total_minor::text,'paid_minor',paid::bigint::text,
  'allocated_minor',allocation.jumlah::text,'remaining_minor',(v.total_minor-paid-allocation.jumlah)::bigint::text,
  'allocation_history',allocation.histori,'payment_history',history,'payable_account',v.akun);
END $$;
REVOKE ALL ON FUNCTION lajur._sumber_invoice_uang70(uuid,uuid,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._saldo_barang_uang70(t uuid,po uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE history jsonb;adv numeric;allocated numeric;gross numeric:=0;paid numeric:=0;open numeric:=0;
 n integer:=0;payment_count bigint:=0;payment_history jsonb:='[]';item record;facts jsonb;
BEGIN
 IF lajur._tujuan_dokumen_pengadaan67(t,po)<>'stok'THEN RAISE NO_DATA_FOUND;END IF;
 SELECT coalesce(jsonb_agg(to_jsonb(e)ORDER BY e.id),'[]')INTO history
 FROM lajur.peristiwa_pembelian_aset65 e WHERE(e.perusahaan_id,e.dokumen_id)=(t,po);
 SELECT coalesce(sum(e.jumlah::numeric)FILTER(WHERE e.jenis='dp'),0),coalesce(sum(e.jumlah::numeric)FILTER(WHERE e.jenis='alokasi'),0)
 INTO adv,allocated FROM lajur.peristiwa_pembelian_aset65 e WHERE(e.perusahaan_id,e.dokumen_id)=(t,po)AND NOT EXISTS(
  SELECT FROM lajur.peristiwa_pembelian_aset65 b WHERE(b.perusahaan_id,b.asal_id)=(e.perusahaan_id,e.id));
 FOR item IN SELECT h.id FROM lajur.dokumen_penyelesaian69 h
  JOIN lajur.penerimaan_barang68 r ON(r.perusahaan_id,r.id)=(h.perusahaan_id,h.penerimaan_id)
  JOIN LATERAL(SELECT z.status FROM lajur.versi_penyelesaian69 z WHERE(z.perusahaan_id,z.dokumen_id)=(h.perusahaan_id,h.id)ORDER BY z.revisi DESC LIMIT 1)v ON v.status='aktif'
  WHERE(h.perusahaan_id,h.jenis,r.pesanan_id)=(t,'invoice',po)ORDER BY h.id LOOP
  facts:=lajur._sumber_invoice_uang70(t,item.id);n:=n+1;
  SELECT payment_count+count(*) INTO payment_count FROM lajur.pembayaran_pembelian WHERE(perusahaan_id,tagihan_id)=(t,item.id);
  payment_history:=payment_history||jsonb_build_array(jsonb_build_array(item.id,facts->>'payment_history'));
  gross:=gross+(facts->>'gross_minor')::numeric;paid:=paid+(facts->>'paid_minor')::numeric;open:=open+(facts->>'remaining_minor')::numeric;
 END LOOP;
 IF adv-allocated<0 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo DP pesanan tidak dapat direkonsiliasi';END IF;
 RETURN jsonb_build_object('dp',adv-allocated,'gross',gross,'aset',0,'utang',open,'kas_keluar',adv+paid,'akui_aktif',n,
  'bayar',paid,'alokasi',allocated,'net_due',gross-allocated,'pemakaian_aktif',jsonb_array_length(history),
  'histori',encode(sha256(convert_to(history::text,'UTF8')),'hex'),'histori_bayar',payment_count,
  'histori_pembayaran',encode(sha256(convert_to(payment_history::text,'UTF8')),'hex'),'lingkup_pengadaan','dokumen_barang');
END $$;
REVOKE ALL ON FUNCTION lajur._saldo_barang_uang70(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Shared primitive policy for preview planning and the actual shared65 adapter.
-- No posting, mutation, client actor or client ledger balance enters this function.
CREATE FUNCTION lajur._batas_alokasi_uang70(jumlah numeric,sisa_dp numeric,sisa_tagihan numeric)
RETURNS bigint LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$BEGIN
 IF jumlah IS NULL OR jumlah<>trunc(jumlah)OR jumlah NOT BETWEEN 1 AND 100000000000000
 OR sisa_dp IS NULL OR sisa_dp<0 OR sisa_tagihan IS NULL OR sisa_tagihan<0 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Jumlah alokasi atau saldo sumber tidak sah';END IF;
 IF jumlah>sisa_dp THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah melebihi sisa DP sumber';END IF;
 IF jumlah>sisa_tagihan THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah melebihi sisa tagihan tujuan';END IF;
 RETURN jumlah::bigint;
END $$;
REVOKE ALL ON FUNCTION lajur._batas_alokasi_uang70(numeric,numeric,numeric)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
