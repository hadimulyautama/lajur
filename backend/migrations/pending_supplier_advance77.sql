-- PRIVATE unregistered77 supplier advance candidate. Fixture/review only.
-- Requires exact baseline76, reviewed G1 defaults and policy241 in same factory.
-- No PO, invoice, account seed, host, registry activation or second ledger writer.
SET LOCAL ROLE lajur_pilot_owner;
CREATE TABLE lajur.transaksi_dp_pemasok77(
 perusahaan_id uuid NOT NULL REFERENCES lajur.perusahaan(id),dp_id uuid NOT NULL,id uuid NOT NULL,
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL,prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 jenis text NOT NULL CHECK(jenis IN('dp','alokasi','balik')),asal_id uuid,
 pemasok_id uuid NOT NULL,tagihan26_id uuid,tagihan26_versi integer,
 tanggal date NOT NULL,jumlah bigint NOT NULL CHECK(jumlah BETWEEN 1 AND 100000000000000),
 akun_dp text NOT NULL,akun_lawan text NOT NULL,default_revisi integer,
 bisnis text NOT NULL CHECK(length(bisnis)BETWEEN 1 AND 240 AND bisnis=btrim(bisnis)),
 jurnal_id uuid NOT NULL,payload jsonb NOT NULL,snapshot jsonb NOT NULL,
 waktu timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(perusahaan_id,dp_id,id),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,permintaan_id),
 UNIQUE(perusahaan_id,asal_id),UNIQUE(perusahaan_id,jenis,bisnis),UNIQUE(perusahaan_id,jurnal_id),
 FOREIGN KEY(pengguna_id,perusahaan_id)REFERENCES lajur.keanggotaan(pengguna_id,perusahaan_id),
 FOREIGN KEY(perusahaan_id,dp_id)REFERENCES lajur.transaksi_dp_pemasok77(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.transaksi_dp_pemasok77(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pemasok_id)REFERENCES lajur.kontak(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,tagihan26_id)REFERENCES lajur.pembelian_barang_stok(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,akun_dp)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(perusahaan_id,akun_lawan)REFERENCES lajur.rekening(perusahaan_id,kode),
 FOREIGN KEY(jurnal_id,perusahaan_id)REFERENCES lajur.jurnal(id,perusahaan_id),
 CHECK(id=jurnal_id AND id<>permintaan_id AND akun_dp<>akun_lawan),
 CHECK((jenis='dp')=(dp_id=id)),CHECK((jenis='balik')=(asal_id IS NOT NULL)),
 CHECK((tagihan26_id IS NULL)=(tagihan26_versi IS NULL)),
 CHECK((jenis='dp'AND tagihan26_id IS NULL AND default_revisi IS NOT NULL AND default_revisi>0)
 OR(jenis='alokasi'AND tagihan26_id IS NOT NULL AND tagihan26_versi>0 AND default_revisi IS NULL)
 OR(jenis='balik'AND default_revisi IS NULL)),
 CHECK(jsonb_typeof(payload)='object'AND jsonb_typeof(snapshot)='object'));
ALTER TABLE lajur.transaksi_dp_pemasok77 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.transaksi_dp_pemasok77 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant ON lajur.transaksi_dp_pemasok77
 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
 WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
REVOKE ALL ON lajur.transaksi_dp_pemasok77 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.transaksi_dp_pemasok77
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();

CREATE FUNCTION lajur._alokasi_dp_pemasok77(t uuid,invoice uuid,cutoff date DEFAULT NULL)
RETURNS TABLE(jumlah bigint,histori text,jumlah_histori bigint)LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE n numeric;BEGIN
 SELECT coalesce(sum(e.jumlah::numeric)FILTER(WHERE NOT EXISTS(
  SELECT FROM lajur.transaksi_dp_pemasok77 b WHERE(b.perusahaan_id,b.asal_id)=(t,e.id)
   AND(cutoff IS NULL OR b.tanggal<=cutoff))),0),
 encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(e.id,e.dp_id,e.jumlah,e.tanggal,
  (SELECT jsonb_agg(jsonb_build_array(b.id,b.tanggal)ORDER BY b.id)FROM lajur.transaksi_dp_pemasok77 b
   WHERE(b.perusahaan_id,b.asal_id)=(t,e.id)AND(cutoff IS NULL OR b.tanggal<=cutoff)))ORDER BY e.id),'[]')::text,'UTF8')),'hex'),count(*)
 INTO n,histori,jumlah_histori FROM lajur.transaksi_dp_pemasok77 e
 WHERE(e.perusahaan_id,e.tagihan26_id,e.jenis)=(t,invoice,'alokasi')
 AND(cutoff IS NULL OR e.tanggal<=cutoff);
 IF n<0 OR n>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Alokasi DP pemasok tidak dapat direkonsiliasi';END IF;
 jumlah:=n::bigint;RETURN NEXT;
END $$;
REVOKE ALL ON FUNCTION lajur._alokasi_dp_pemasok77(uuid,uuid,date)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._saldo_dp_pemasok77(t uuid,root uuid,cutoff date DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE h lajur.transaksi_dp_pemasok77%ROWTYPE;used numeric;history text;reversed boolean;BEGIN
 SELECT *INTO STRICT h FROM lajur.transaksi_dp_pemasok77 WHERE(perusahaan_id,id,jenis)=(t,root,'dp')
 AND(cutoff IS NULL OR tanggal<=cutoff);
 SELECT EXISTS(SELECT FROM lajur.transaksi_dp_pemasok77 b WHERE(b.perusahaan_id,b.asal_id)=(t,h.id)
 AND(cutoff IS NULL OR b.tanggal<=cutoff))INTO reversed;
 SELECT coalesce(sum(e.jumlah::numeric)FILTER(WHERE e.jenis='alokasi'AND NOT EXISTS(
  SELECT FROM lajur.transaksi_dp_pemasok77 b WHERE(b.perusahaan_id,b.asal_id)=(t,e.id)
  AND(cutoff IS NULL OR b.tanggal<=cutoff))),0),
 encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(e.id,e.jenis,e.asal_id,e.jumlah,e.tagihan26_id,e.tanggal)
 ORDER BY e.id),'[]')::text,'UTF8')),'hex')
 INTO used,history FROM lajur.transaksi_dp_pemasok77 e WHERE(e.perusahaan_id,e.dp_id)=(t,root)
 AND(cutoff IS NULL OR e.tanggal<=cutoff);
 IF used<0 OR used>h.jumlah OR(reversed AND used<>0)THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Saldo DP pemasok tidak dapat direkonsiliasi';END IF;
 RETURN jsonb_build_object('source_kind','paid_supplier_advance77','company_id',t,'source_id',h.id,
 'supplier_id',h.pemasok_id,'date',h.tanggal,'paid_minor',h.jumlah,'allocated_minor',used::bigint,
 'remaining_minor',CASE WHEN reversed THEN 0 ELSE h.jumlah-used::bigint END,'reversed',reversed,
 'advance_account',h.akun_dp,'cash_account',h.akun_lawan,'journal_id',h.jurnal_id,'history',history);
END $$;
REVOKE ALL ON FUNCTION lajur._saldo_dp_pemasok77(uuid,uuid,date)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._snapshot_dp_pemasok77(p_id uuid,p_aksi text,p_data jsonb,p_asal uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;h lajur.transaksi_dp_pemasok77%ROWTYPE;src lajur.transaksi_dp_pemasok77%ROWTYPE;
 invoice lajur.pembelian_barang_stok%ROWTYPE;ap record;paid record;pool jsonb;profile jsonb;periods jsonb;
 keys text[];field text;day date;n bigint;root uuid;supplier uuid;dp text;opposite text;debit text;credit text;policy jsonb;allocated bigint;paid_amount bigint;
BEGIN
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur._konteks_pemesanan44();
 IF p_id IS NULL OR p_aksi IS NULL OR p_aksi NOT IN('dp','alokasi','balik')OR jsonb_typeof(p_data)IS DISTINCT FROM'object'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Permintaan DP pemasok tidak sah';END IF;
 keys:=CASE p_aksi WHEN'dp'THEN ARRAY['pemasok','tanggal','jumlah','akun_kas','bukti','default_revision']
 WHEN'alokasi'THEN ARRAY['dp_sumber','tagihan26','tagihan_versi','tanggal','jumlah','bukti']ELSE ARRAY['bukti']END;
 IF(SELECT array_agg(x ORDER BY x)FROM jsonb_object_keys(p_data)x)IS DISTINCT FROM(SELECT array_agg(x ORDER BY x)FROM unnest(keys)x)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kolom DP pemasok tidak sesuai';END IF;
 FOREACH field IN ARRAY keys LOOP
  IF field NOT IN('default_revision','tagihan_versi')AND(jsonb_typeof(p_data->field)IS DISTINCT FROM'string'OR length(p_data->>field)>240 OR(p_data->>field)~'[[:cntrl:]]')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isian DP pemasok harus berupa teks yang sah';END IF;
 END LOOP;
 IF btrim(p_data->>'bukti')=''THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bukti pembayaran atau alokasi wajib';END IF;
 IF p_aksi='balik'THEN
  SELECT *INTO STRICT src FROM lajur.transaksi_dp_pemasok77 WHERE(perusahaan_id,id)=(t,p_asal);
  IF src.jenis='balik'OR EXISTS(SELECT FROM lajur.transaksi_dp_pemasok77 b WHERE(b.perusahaan_id,b.asal_id)=(t,src.id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber bukan DP atau alokasi aktif';END IF;
  root:=src.dp_id;pool:=lajur._saldo_dp_pemasok77(t,root);
  IF src.jenis='dp'AND(pool->>'allocated_minor')::bigint<>0 THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='DP masih teralokasi; balikkan alokasi dahulu';END IF;
  day:=src.tanggal;n:=src.jumlah;supplier:=src.pemasok_id;dp:=src.akun_dp;opposite:=src.akun_lawan;
  debit:=src.snapshot->>'kredit';credit:=src.snapshot->>'debit';
 ELSE
  IF p_asal IS NOT NULL OR p_data->>'tanggal'!~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
  OR p_data->>'jumlah'!~'^[1-9][0-9]{0,14}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal dan nilai minor eksplisit wajib';END IF;
  day:=(p_data->>'tanggal')::date;n:=(p_data->>'jumlah')::bigint;
  IF p_aksi='dp'THEN
   IF jsonb_typeof(p_data->'default_revision')IS DISTINCT FROM'number'OR p_data->>'default_revision'!~'^[1-9][0-9]{0,9}$'THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Revisi default pembelian wajib';END IF;
   policy:=lajur.baca_kebijakan_pembelian77();
   IF(policy->>'order_required')::boolean THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Perusahaan mewajibkan Pemesanan; DP baru tanpa PO ditolak';END IF;
   profile:=lajur.akun_pembelian_default77();
   IF(profile->>'revision')::integer<>(p_data->>'default_revision')::integer THEN
    RAISE EXCEPTION USING ERRCODE='40001',MESSAGE='Default akun berubah sejak pratinjau';END IF;
   root:=p_id;supplier:=(p_data->>'pemasok')::uuid;dp:=profile->>'advance_account';opposite:=p_data->>'akun_kas';
   IF NOT lajur.akun_biaya_terutang_sesuai(t,opposite,'kas')THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kas atau bank aktif yang sah wajib';END IF;
   debit:=dp;credit:=opposite;
  ELSE
   IF jsonb_typeof(p_data->'tagihan_versi')IS DISTINCT FROM'number'OR p_data->>'tagihan_versi'!~'^[1-9][0-9]{0,9}$'THEN
    RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Versi tagihan26 wajib';END IF;
   root:=(p_data->>'dp_sumber')::uuid;
   SELECT *INTO STRICT h FROM lajur.transaksi_dp_pemasok77 WHERE(perusahaan_id,id,jenis)=(t,root,'dp');
   pool:=lajur._saldo_dp_pemasok77(t,root);
   SELECT *INTO STRICT invoice FROM lajur.pembelian_barang_stok WHERE(perusahaan_id,id,jenis)=(t,(p_data->>'tagihan26')::uuid,'masuk');
   SELECT *INTO STRICT ap FROM lajur._sumber_tagihan_pembelian65(t,invoice.id);
   SELECT *INTO STRICT paid FROM lajur._saldo_pembayaran_pembelian65(t,invoice.id);
   IF invoice.versi<>(p_data->>'tagihan_versi')::integer OR invoice.pemasok_id<>h.pemasok_id
   OR(pool->>'reversed')::boolean OR day<h.tanggal OR day<invoice.tanggal THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber DP, pemasok, tanggal atau versi tagihan berubah';END IF;
   IF n>(pool->>'remaining_minor')::bigint OR n>ap.total-ap.alokasi_dp-paid.dibayar THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi melebihi saldo DP atau utang';END IF;
   allocated:=ap.alokasi_dp;paid_amount:=paid.dibayar;
   supplier:=h.pemasok_id;dp:=h.akun_dp;opposite:=ap.akun_utang;debit:=opposite;credit:=dp;
   PERFORM lajur._validasi_dp_pembelian77(t,dp);
   IF NOT lajur.akun_biaya_terutang_sesuai(t,opposite,'utang')THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akun utang sumber tidak sah';END IF;
  END IF;
 END IF;
 IF day IS NULL OR NOT isfinite(day)OR day>(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date
 OR n NOT BETWEEN 1 AND 100000000000000 OR dp IS NULL OR opposite IS NULL OR dp=opposite THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal, nilai atau akun sumber tidak sah';END IF;
 IF NOT EXISTS(SELECT FROM lajur.kontak WHERE(perusahaan_id,id)=(t,supplier)AND aktif AND'pemasok'=ANY(tipe))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok aktif yang sah wajib';END IF;
 periods:=lajur._periode_penerimaan68(t,day);
 RETURN jsonb_build_object('source_kind','supplier_advance77','company_id',t,'actor_id',a,'event',p_id,'action',p_aksi,
  'dp_id',root,'supplier_id',supplier,'date',day,'amount_minor',n,'advance_account',dp,'opposite_account',opposite,
  'debit',debit,'kredit',credit,'input',p_data,'source_id',p_asal,'profile',profile,'policy',policy,'periods',periods,
  'source_advance',CASE WHEN h.id IS NOT NULL THEN to_jsonb(h)END,'source_inverse',CASE WHEN src.id IS NOT NULL THEN to_jsonb(src)END,
  'pool',pool,'invoice',CASE WHEN invoice.id IS NOT NULL THEN to_jsonb(invoice)END,
  'invoice_allocated_minor',allocated,'invoice_paid_minor',paid_amount);
END $$;
REVOKE ALL ON FUNCTION lajur._snapshot_dp_pemasok77(uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.pratinjau_dp_pemasok77(p_id uuid,p_aksi text,p_data jsonb,p_asal uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN RETURN lajur._snapshot_dp_pemasok77(p_id,p_aksi,p_data,p_asal);END $$;
REVOKE ALL ON FUNCTION lajur.pratinjau_dp_pemasok77(uuid,text,jsonb,uuid)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.pratinjau_dp_pemasok77(uuid,text,jsonb,uuid)TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.simpan_dp_pemasok77(p_id uuid,p_key uuid,p_aksi text,p_data jsonb,p_asal uuid,p_fp text)
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;oid_actor oid;payload jsonb;known lajur.transaksi_dp_pemasok77%ROWTYPE;
 src lajur.transaksi_dp_pemasok77%ROWTYPE;snap jsonb;fresh boolean;root uuid;invoice uuid;account_code text;business text;
BEGIN
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 PERFORM lajur._kontrak_aset62();
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,oid_actor FROM lajur._konteks_pemesanan44();
 IF p_id IS NULL OR p_key IS NULL OR p_id=p_key OR p_fp IS NULL OR p_fp!~'^[0-9a-f]{64}$'
 OR p_aksi IS NULL OR p_aksi NOT IN('dp','alokasi','balik')OR jsonb_typeof(p_data)IS DISTINCT FROM'object'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, tindakan dan pratinjau DP pemasok wajib';END IF;
 payload:=jsonb_build_object('event',p_id,'action',p_aksi,'input',p_data,'source_id',p_asal,'fingerprint',p_fp,'contract','supplier_advance77');
 fresh:=lajur._mulai_request_keuangan_aset62(p_key,'nonstok',payload,p_id);
 SELECT *INTO known FROM lajur.transaksi_dp_pemasok77 WHERE(perusahaan_id,permintaan_id)=(t,p_key);
 IF FOUND THEN
  IF fresh OR(known.id,known.pengguna_id,known.prinsipal,known.prinsipal_oid,known.payload)IS DISTINCT FROM(p_id,a,session_user::name,oid_actor,payload)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request DP pemasok dipakai isian atau pelaku berbeda';END IF;
  RETURN known.id;
 END IF;
 IF NOT fresh THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Request dipakai sumber kanonis lain';END IF;
 PERFORM lajur.kunci_request_stok26(t,ARRAY[p_key]);
 PERFORM lajur.validasi_request_stok26(t,ARRAY[p_key]);
 business:=btrim(p_data->>'bukti');
 PERFORM pg_advisory_xact_lock(hashtextextended('pengadaan65/business/'||t::text||'/'||p_aksi||'/'||business,0));
 IF p_aksi='balik'THEN
  SELECT *INTO STRICT src FROM lajur.transaksi_dp_pemasok77 WHERE(perusahaan_id,id)=(t,p_asal);
  root:=src.dp_id;invoice:=src.tagihan26_id;
 ELSIF p_aksi='alokasi'THEN root:=(p_data->>'dp_sumber')::uuid;invoice:=(p_data->>'tagihan26')::uuid;
 ELSE root:=p_id;END IF;
 -- Existing stock-document locks are ordered over the complete real source set.
 PERFORM lajur.kunci_dokumen_stok26(t,ARRAY[p_id],array_remove(ARRAY[root,invoice],NULL));
 IF EXISTS(SELECT FROM lajur.draf WHERE id=p_id)OR EXISTS(SELECT FROM lajur.jurnal WHERE id=p_id)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas jurnal DP pemasok sudah digunakan';END IF;
 IF p_aksi='dp'THEN
  PERFORM lajur._kunci_kebijakan_pembelian77(t,false);
  PERFORM lajur.kunci_akun_pembelian_default77((p_data->>'default_revision')::integer);
 END IF;
 PERFORM 1 FROM lajur.rekening WHERE perusahaan_id=t ORDER BY kode FOR SHARE;
 PERFORM 1 FROM lajur.periode WHERE perusahaan_id=t ORDER BY id FOR SHARE;
 IF p_aksi='dp'THEN PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(p_data->>'pemasok')::uuid)FOR SHARE;
 ELSE PERFORM 1 FROM lajur.kontak WHERE(perusahaan_id,id)=(t,(SELECT pemasok_id FROM lajur.transaksi_dp_pemasok77 WHERE(perusahaan_id,id)=(t,root)))FOR SHARE;END IF;
 snap:=lajur._snapshot_dp_pemasok77(p_id,p_aksi,p_data,p_asal);
 IF encode(sha256(convert_to(snap::text,'UTF8')),'hex')<>p_fp THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber, saldo, default atau periode berubah; periksa dampak terbaru';END IF;
 IF EXISTS(SELECT FROM lajur.transaksi_dp_pemasok77 WHERE(perusahaan_id,jenis,bisnis)=(t,p_aksi,business))
 OR EXISTS(SELECT FROM lajur.peristiwa_pembelian_aset65 WHERE(perusahaan_id,jenis,bisnis)=(t,p_aksi,business))
 OR EXISTS(SELECT FROM lajur.event_nonstok_kandidat WHERE(perusahaan_id,jenis,bisnis)=(t,p_aksi,business))THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti bisnis dipakai sumber pengadaan lain';END IF;
 IF p_aksi='balik'THEN
  PERFORM lajur.balik_jurnal_berjejak(src.jurnal_id,p_id,p_key,src.tanggal,'Pembalik DP pemasok · '||business);
 ELSE
  INSERT INTO lajur.draf(id,perusahaan_id,dibuat_oleh,keterangan,baris)VALUES(p_id,t,a,'DP pemasok · '||p_aksi||' · '||business,
   jsonb_build_array(jsonb_build_object('akun',snap->>'debit','debit',(snap->>'amount_minor')::bigint,'kredit',0),
   jsonb_build_object('akun',snap->>'kredit','debit',0,'kredit',(snap->>'amount_minor')::bigint)));
  PERFORM lajur.posting_draf(p_id,1,(snap->>'date')::date,p_key);
 END IF;
 INSERT INTO lajur.transaksi_dp_pemasok77(perusahaan_id,dp_id,id,permintaan_id,pengguna_id,prinsipal,prinsipal_oid,jenis,asal_id,pemasok_id,
  tagihan26_id,tagihan26_versi,tanggal,jumlah,akun_dp,akun_lawan,default_revisi,bisnis,jurnal_id,payload,snapshot)
 VALUES(t,root,p_id,p_key,a,session_user::name,oid_actor,p_aksi,p_asal,(snap->>'supplier_id')::uuid,
  CASE WHEN p_aksi='balik'THEN src.tagihan26_id ELSE invoice END,
  CASE WHEN p_aksi='balik'THEN src.tagihan26_versi WHEN p_aksi='alokasi'THEN(p_data->>'tagihan_versi')::integer END,
  (snap->>'date')::date,(snap->>'amount_minor')::bigint,snap->>'advance_account',snap->>'opposite_account',
  CASE WHEN p_aksi='dp'THEN(p_data->>'default_revision')::integer END,business,p_id,payload,snap);
 PERFORM lajur._selesai_request_keuangan_aset62(p_key,'nonstok',payload,p_id);
 RETURN p_id;
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_dp_pemasok77(uuid,uuid,text,jsonb,uuid,text)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.simpan_dp_pemasok77(uuid,uuid,text,jsonb,uuid,text)TO lajur_pilot_a,lajur_pilot_b;

CREATE FUNCTION lajur.baca_dp_pemasok77(p_id uuid,p_cutoff date DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;BEGIN
 SELECT perusahaan_id INTO STRICT t FROM lajur._konteks_pemesanan44();
 RETURN lajur._saldo_dp_pemasok77(t,p_id,p_cutoff);
END $$;
REVOKE ALL ON FUNCTION lajur.baca_dp_pemasok77(uuid,date)FROM PUBLIC,lajur_pilot_identity,lajur_automation_executor;
GRANT EXECUTE ON FUNCTION lajur.baca_dp_pemasok77(uuid,date)TO lajur_pilot_a,lajur_pilot_b;
