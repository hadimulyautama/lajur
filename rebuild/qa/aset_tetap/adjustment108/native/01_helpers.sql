-- No shared-hook implementation here. Absence/drift MUST remain fail-closed.
CREATE FUNCTION lajur.kontrak_penyesuaian_aset()RETURNS text
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE proof text;BEGIN
 IF to_regclass('lajur.jadwal_komponen_penyesuaian_aset')IS NULL OR to_regclass('lajur.receipt_komponen_penyesuaian_aset')IS NULL OR to_regclass('lajur.batas_jadwal_asal_penyesuaian_aset')IS NULL THEN RETURN NULL;END IF;
 IF EXISTS(SELECT FROM unnest(ARRAY['lajur._kontrak_shared_penyesuaian_aset()','lajur._asal_buku_penyesuaian_aset(uuid)','lajur._sumber_buku_penyesuaian_aset(uuid,uuid,integer)','lajur._pilihan_buku_penyesuaian_aset(uuid)','lajur._validasi_sumber_penyesuaian_aset(uuid,jsonb)','lajur._kunci_shared_penyesuaian_aset(uuid,uuid,jsonb,text)','lajur._posting_shared_penyesuaian_aset(uuid,uuid,uuid,date,jsonb,jsonb,text)','lajur._selesai_shared_penyesuaian_aset(uuid,uuid,jsonb,jsonb,text)','lajur._otorisasi_rencana_penyesuaian_aset(uuid,jsonb,text,text)','lajur._otorisasi_henti_penyesuaian_aset(uuid,uuid,date,text,text)','lajur.nilai_buku_penyesuaian_aset(uuid[])','lajur.snapshot_penyesuaian_aset(uuid)','lajur.pilihan_sumber_penyesuaian_aset(uuid)','lajur.pratinjau_penyesuaian_aset(uuid,jsonb)','lajur.simpan_penyesuaian_aset(uuid,uuid,jsonb,text)','lajur.status_penyesuaian_aset(uuid,uuid)','lajur._jalankan_susut_penyesuaian(uuid,uuid,integer,integer,uuid)','lajur._aset_susut_lama_berlaku(uuid,uuid,date)','lajur._kewajiban_susut_penyesuaian(uuid,date,date,date)'])signature WHERE to_regprocedure(signature)IS NULL)THEN RETURN NULL;END IF;
 -- The owner's hook MUST verify adopted catalogue/source37/worker/period proof
 -- including this module's exact code/ACL, not return an unconditional token.
 proof:=lajur._kontrak_shared_penyesuaian_aset();
 IF proof IS DISTINCT FROM'asset-adjustment/prospective-components/v1'THEN RETURN NULL;END IF;
 RETURN proof;
END $$;
CREATE FUNCTION lajur._jaga_penyesuaian_aset()RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$BEGIN
 IF lajur.kontrak_penyesuaian_aset()IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',
 MESSAGE='Adapter penyesuaian, fence worker, periode dan bukti katalog belum disahkan';END IF;
END $$;
CREATE FUNCTION lajur._uang_penyesuaian_aset(p text)RETURNS bigint
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE n numeric;BEGIN
 IF p IS NULL OR p!~'^(0|[1-9][0-9]{0,12})([.,][0-9]{1,2})?$'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Isi Rupiah tanpa pemisah ribuan, paling banyak dua desimal';END IF;
 n:=replace(p,',','.')::numeric*100;
 IF n>100000000000000 THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Nominal melebihi batas';END IF;
 RETURN n::bigint;
END $$;
CREATE FUNCTION lajur._angka_penyesuaian_aset(p text,lo integer,hi integer)RETURNS integer
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE n bigint;BEGIN
 IF p IS NULL OR p!~'^(0|[1-9][0-9]{0,8})$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bilangan bulat tidak sah';END IF;
 n:=p::bigint;IF n<lo OR n>hi THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Bilangan di luar batas';END IF;RETURN n::integer;
END $$;
CREATE FUNCTION lajur._tanggal_penyesuaian_aset(p text,optional boolean DEFAULT false)RETURNS date
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE d date;BEGIN
 IF optional AND p=''THEN RETURN NULL;END IF;
 IF p~'^[0-9]{4}-[0-9]{2}-[0-9]{2}$'THEN d:=p::date;
 ELSIF p~'^[0-9]{2}-[0-9]{2}-[0-9]{4}$'THEN d:=(substr(p,7,4)||'-'||substr(p,4,2)||'-'||substr(p,1,2))::date;
 ELSE RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal eksplisit tidak sah';END IF;
 IF NOT isfinite(d)OR extract(year FROM d)NOT BETWEEN 1 AND 9999 THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal di luar batas';END IF;RETURN d;
END $$;
CREATE FUNCTION lajur._uuid_penyesuaian_aset(p text)RETURNS uuid
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE u uuid;BEGIN
 u:=p::uuid;IF p IS NULL OR p<>u::text THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas tidak sah';END IF;RETURN u;
END $$;
CREATE FUNCTION lajur._bukti_jurnal_penyesuaian_aset(t uuid,e uuid,k uuid,a uuid,d date,lines jsonb,machine text)RETURNS boolean
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT FROM lajur.jurnal j JOIN lajur.audit_posting ap ON(ap.perusahaan_id,ap.jurnal_id)=(j.perusahaan_id,j.id)
 JOIN lajur.nomor_jurnal37 n ON(n.perusahaan_id,n.jurnal_id)=(j.perusahaan_id,j.id)
 WHERE(j.perusahaan_id,j.id,j.permintaan_id,j.diposting_oleh,j.draf_id,j.revisi_draf,j.tanggal,ap.pengguna_id)=(t,e,k,a,e,1,d,a)
 AND(n.mesin,n.peristiwa_id,n.kaki)=(machine,e,'catat')AND n.asal_jurnal IS NULL
 AND n.tahun=extract(year FROM d)::integer AND n.urutan>0
 AND n.nomor='LJ-'||n.mesin||'-'||n.tahun::text||'-'||lpad(n.urutan::text,greatest(6,length(n.urutan::text)),'0')
 AND(SELECT jsonb_agg(jsonb_build_object('akun',b.akun,'debit',b.debit,'kredit',b.kredit)ORDER BY b.urutan)
 FROM lajur.baris_jurnal b WHERE(b.perusahaan_id,b.jurnal_id)=(t,e))=lines)
$$;
CREATE FUNCTION lajur._receipt_penyesuaian_aset(t uuid,a uuid,p_asset uuid,p_key uuid,p_payload jsonb,p_asal text)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE r lajur.receipt_penyesuaian_aset_kandidat%ROWTYPE;BEGIN
 SELECT * INTO r FROM lajur.receipt_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.permintaan_id)=(t,p_key);
 IF r.permintaan_id IS NULL THEN RETURN NULL;END IF;
 IF(r.aset_id,r.pengguna_id,r.prinsipal,r.prinsipal_oid,r.payload,r.asal)
 IS DISTINCT FROM(p_asset,a,session_user::name,lajur.oid_aktor41(),p_payload,p_asal)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan dengan aktor, perusahaan atau isi berbeda';END IF;
 RETURN r.hasil;
END $$;
DO $$DECLARE p regprocedure;BEGIN
 FOR p IN SELECT x.oid::regprocedure FROM pg_proc x JOIN pg_namespace n ON n.oid=x.pronamespace
 WHERE n.nspname='lajur'AND x.proname IN('kontrak_penyesuaian_aset','_jaga_penyesuaian_aset','_uang_penyesuaian_aset',
 '_angka_penyesuaian_aset','_tanggal_penyesuaian_aset','_uuid_penyesuaian_aset','_bukti_jurnal_penyesuaian_aset',
 '_receipt_penyesuaian_aset','_posting_susut_komponen_kandidat')LOOP
 EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',p);
 END LOOP;
END $$;

CREATE FUNCTION lajur._asal_penyesuaian_valid(b jsonb,p_asset uuid,t uuid)RETURNS void
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE k text;c jsonb;mode_value text;BEGIN
 IF(b->>'company',b->>'asset')IS DISTINCT FROM(t::text,p_asset::text)
 OR(b->>'mode'IN('dengan','tanpa'))IS DISTINCT FROM true
 OR b->'verified'IS DISTINCT FROM'true'::jsonb OR b->'disposed'IS DISTINCT FROM'false'::jsonb THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Aset asal tidak tersedia untuk penyesuaian';END IF;
 mode_value:=b->>'mode';c:=b->'components'->0;
 IF c->>'id'IS DISTINCT FROM p_asset::text OR c->'plan_id'IS DISTINCT FROM'null'::jsonb THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Binding asal harus satu induk; identitas rencana lama tetap di binding histori';END IF;
 PERFORM lajur._komponen_penyesuaian_valid(c,mode_value,(b->>'effective')::date,(b->>'effective')::date,false);
 FOREACH k IN ARRAY ARRAY['cost','accumulated']LOOP
  IF jsonb_typeof(b->k)IS DISTINCT FROM'number'OR b->k IS DISTINCT FROM c->k THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Saldo asal dan komponen induk tidak cocok';END IF;
 END LOOP;
 FOREACH k IN ARRAY ARRAY['asset_account','advance_account','payable_account']LOOP
  IF jsonb_typeof(b->k)IS DISTINCT FROM'string'OR length(btrim(b->>k))NOT BETWEEN 1 AND 80 THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan akun asal belum lengkap';END IF;
 END LOOP;
 IF mode_value='dengan'OR b->'accumulated_account'<>'null'::jsonb OR b->'expense_account'<>'null'::jsonb THEN
  FOREACH k IN ARRAY ARRAY['accumulated_account','expense_account']LOOP
   IF jsonb_typeof(b->k)IS DISTINCT FROM'string'OR length(btrim(b->>k))NOT BETWEEN 1 AND 80 THEN
    RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan akumulasi dan beban tidak lengkap';END IF;
  END LOOP;
 ELSIF b->'accumulated_account'IS DISTINCT FROM'null'::jsonb OR b->'expense_account'IS DISTINCT FROM'null'::jsonb THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemetaan akun harus eksplisit atau kosong berpasangan';END IF;
 IF(b->>'accumulated')::bigint>0 AND b->'accumulated_account'='null'::jsonb THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Akumulasi historis memerlukan akun yang terbukti';END IF;
 PERFORM lajur._tanggal_penyesuaian_aset(b->>'effective');
 FOREACH k IN ARRAY ARRAY['ready','last_posted','pending_old']LOOP
  IF b->k IS DISTINCT FROM'null'::jsonb THEN PERFORM lajur._tanggal_penyesuaian_aset(b->>k);END IF;
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur._asal_penyesuaian_valid(jsonb,uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Public reads use one fixed request snapshot. Internal validation reads are
-- VOLATILE SELECT-only so a writer rechecks after waiting/own writes.
CREATE FUNCTION lajur._batas_baca_penyesuaian_aset()RETURNS void
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$BEGIN
 IF current_setting('transaction_isolation')NOT IN('repeatable read','serializable')
 OR current_setting('transaction_read_only')<>'on'THEN
 RAISE EXCEPTION USING ERRCODE='25006',MESSAGE='Pembaca penyesuaian memerlukan snapshot transaksi baca-saja';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._batas_baca_penyesuaian_aset()FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Proposed typed source boundary for joint owner mapping. Never infer source
-- from a memo, account code, generic Manual Journal or a shadow register asset.
CREATE FUNCTION lajur._identitas_sumber_penyesuaian_valid(s jsonb,t uuid,p_parent uuid,p_journal uuid,p_line integer)RETURNS void
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$
DECLARE q jsonb;k text;u uuid;n integer;BEGIN
 q:=s->'source_identity';
 IF(s->>'kind'IN('kapitalisasi_sumber','reklas_dari_pengerjaan'))IS DISTINCT FROM true THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jenis sumber tidak sah';END IF;
 IF jsonb_typeof(q)IS DISTINCT FROM'object'OR pg_column_size(q)>8192
 OR(q->>'company_id',q->>'parent_id',q->>'journal_id',q->>'line')IS DISTINCT FROM(t::text,p_parent::text,p_journal::text,p_line::text)
 OR jsonb_typeof(q->'line')IS DISTINCT FROM'number'
 OR jsonb_typeof(q->'source_module')IS DISTINCT FROM'string'OR length(btrim(q->>'source_module'))NOT BETWEEN 1 AND 80
 OR q->>'scope'IS DISTINCT FROM(CASE s->>'kind'WHEN'kapitalisasi_sumber'THEN'asset_capitalization'WHEN'reklas_dari_pengerjaan'THEN'approved_capital_reclass'END)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi sumber ke aset induk belum bertipe atau belum sah';END IF;
 FOREACH k IN ARRAY ARRAY['document_id','event_id','unit_id','allocation_id']LOOP
  IF jsonb_typeof(q->k)IS DISTINCT FROM'string'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas dokumen/unit/alokasi sumber wajib';END IF;
  u:=lajur._uuid_penyesuaian_aset(q->>k);
 END LOOP;
 IF jsonb_typeof(q->'revision')IS DISTINCT FROM'number'THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi sumber wajib';END IF;
 n:=lajur._angka_penyesuaian_aset(q->>'revision',1,999999999);
 FOREACH k IN ARRAY ARRAY['source_fingerprint','tax_fingerprint']LOOP
  IF jsonb_typeof(q->k)IS DISTINCT FROM'string'OR(q->>k)!~'^[0-9a-f]{64}$'THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Bukti versi sumber/pajak belum terkunci';END IF;
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur._identitas_sumber_penyesuaian_valid(jsonb,uuid,uuid,uuid,integer)
FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
