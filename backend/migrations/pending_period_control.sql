-- Private component, not registered/installed by startup75 or any release path.
-- Final successor/seal is assigned by the sole integrator after combined DDL.
-- _snapshot_kontrol_periode is generated from the ONE canonical preview SQL.
ALTER TABLE lajur.periode ADD CONSTRAINT periode_id_perusahaan_unik UNIQUE(id,perusahaan_id);
CREATE TABLE lajur.peristiwa_periode_buku(
 id uuid PRIMARY KEY,perusahaan_id uuid NOT NULL,periode_id uuid NOT NULL,
 revisi integer NOT NULL CHECK(revisi>=0),sebelumnya uuid,
 aksi text NOT NULL CHECK(aksi IN('baseline','close','reopen')),
 sebelum_terbuka boolean NOT NULL,sesudah_terbuka boolean NOT NULL,
 awal date NOT NULL,akhir date NOT NULL CHECK(awal<=akhir),
 permintaan_id uuid,payload jsonb NOT NULL,pengguna_id uuid NOT NULL REFERENCES lajur.pengguna(id),
 prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,alasan text NOT NULL CHECK(length(alasan)BETWEEN 1 AND 1000),
 tutup_asal_id uuid,tutup_aktif_id uuid,basis_sha256 text NOT NULL CHECK(basis_sha256~'^[0-9a-f]{64}$'),
 dievaluasi_pada timestamptz NOT NULL,dicatat_pada timestamptz NOT NULL DEFAULT clock_timestamp(),
 jurnal_id uuid CHECK(jurnal_id IS NULL),
 UNIQUE(id,perusahaan_id,periode_id),UNIQUE(perusahaan_id,periode_id,revisi),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(periode_id,perusahaan_id)REFERENCES lajur.periode(id,perusahaan_id),
 FOREIGN KEY(sebelumnya,perusahaan_id,periode_id)REFERENCES lajur.peristiwa_periode_buku(id,perusahaan_id,periode_id),
 FOREIGN KEY(tutup_asal_id,perusahaan_id,periode_id)REFERENCES lajur.peristiwa_periode_buku(id,perusahaan_id,periode_id),
 FOREIGN KEY(tutup_aktif_id,perusahaan_id,periode_id)REFERENCES lajur.peristiwa_periode_buku(id,perusahaan_id,periode_id),
 CHECK((aksi='baseline'AND revisi=0 AND sebelumnya IS NULL AND permintaan_id IS NULL AND sebelum_terbuka=sesudah_terbuka)
  OR(aksi='close'AND revisi>0 AND sebelumnya IS NOT NULL AND permintaan_id IS NOT NULL AND sebelum_terbuka AND NOT sesudah_terbuka AND tutup_asal_id IS NULL AND tutup_aktif_id=id)
  OR(aksi='reopen'AND revisi>0 AND sebelumnya IS NOT NULL AND permintaan_id IS NOT NULL AND NOT sebelum_terbuka AND sesudah_terbuka AND tutup_asal_id IS NOT NULL AND tutup_aktif_id IS NULL))
);
REVOKE ALL ON lajur.peristiwa_periode_buku FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
ALTER TABLE lajur.peristiwa_periode_buku ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.peristiwa_periode_buku FORCE ROW LEVEL SECURITY;
CREATE POLICY peristiwa_periode_scope ON lajur.peristiwa_periode_buku
 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()))
 WITH CHECK(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.peristiwa_periode_buku
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();

CREATE FUNCTION lajur._baseline_periode_buku(t uuid,p lajur.periode)RETURNS uuid
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT md5(jsonb_build_array('lajur/period-control/baseline/v1',t,(p).id,(p).awal,(p).akhir,(p).terbuka)::text)::uuid
$$;
REVOKE ALL ON FUNCTION lajur._baseline_periode_buku(uuid,lajur.periode)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._status_periode_buku(t uuid,p_id uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p lajur.periode%ROWTYPE;e lajur.peristiwa_periode_buku%ROWTYPE;tenant uuid;
BEGIN
 BEGIN
 SELECT perusahaan_id INTO STRICT tenant FROM lajur.konteks();
 EXCEPTION WHEN NO_DATA_FOUND OR TOO_MANY_ROWS THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Periode tidak tersedia';
 END;
 IF tenant IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Periode tidak tersedia';END IF;
 SELECT *INTO p FROM lajur.periode WHERE(perusahaan_id,id)=(t,p_id);
 IF p.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Periode tidak tersedia';END IF;
 SELECT *INTO e FROM lajur.peristiwa_periode_buku WHERE(perusahaan_id,periode_id)=(t,p_id)ORDER BY revisi DESC LIMIT 1;
 IF e.id IS NOT NULL AND(e.awal,e.akhir,e.sesudah_terbuka)IS DISTINCT FROM(p.awal,p.akhir,p.terbuka)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Status periode tidak cocok dengan riwayat';END IF;
 RETURN jsonb_build_object('period_id',p.id,'company_id',t,'start',p.awal,'end',p.akhir,'open',p.terbuka,
  'revision',coalesce(e.revisi,0),'closed_event_id',CASE WHEN e.id IS NOT NULL THEN e.tutup_aktif_id WHEN NOT p.terbuka THEN lajur._baseline_periode_buku(t,p)END,
  'legacy_observation',e.id IS NULL,'timezone','Asia/Jakarta');
END $$;
REVOKE ALL ON FUNCTION lajur._status_periode_buku(uuid,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur._readiness_kontrol_periode(t uuid,p_id uuid,p_today date)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE state jsonb;snapshot jsonb;bad bigint;
BEGIN
 state:=lajur._status_periode_buku(t,p_id);
 snapshot:=lajur._snapshot_kontrol_periode(t,(state->>'start')::date,(state->>'end')::date,p_today);
 -- Independent integrity predicate also covers a journal with no lines.
 SELECT count(*)INTO bad FROM(SELECT j.id FROM lajur.jurnal j
  LEFT JOIN lajur.baris_jurnal b ON(b.perusahaan_id,b.jurnal_id)=(j.perusahaan_id,j.id)
  WHERE j.perusahaan_id=t AND j.tanggal<=least((state->>'end')::date,p_today)GROUP BY j.id
  HAVING count(b.jurnal_id)<2 OR sum(b.debit)IS NULL OR sum(b.debit)<=0 OR sum(b.debit)<>sum(b.kredit))invalid;
 RETURN jsonb_set(snapshot,'{invalid_journal_count}',to_jsonb(greatest(bad,coalesce((snapshot->>'invalid_journal_count')::bigint,0))));
END $$;
REVOKE ALL ON FUNCTION lajur._readiness_kontrol_periode(uuid,uuid,date)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.baca_kontrol_periode_buku(p_kind text,p_filter jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;period_id uuid;page integer;size integer;total bigint;rows jsonb;
BEGIN
 BEGIN
 SELECT perusahaan_id,pengguna_id INTO STRICT t,a FROM lajur.konteks();
 EXCEPTION WHEN NO_DATA_FOUND OR TOO_MANY_ROWS THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Periode tidak tersedia';
 END;
 IF p_kind IS NULL OR p_kind NOT IN('state','history','list','preview')OR jsonb_typeof(p_filter)IS DISTINCT FROM'object'
 OR p_filter-ARRAY['period_id','page','per_page']::text[]<>'{}'THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter periode tidak sah';END IF;
 IF p_kind IN('state','preview')THEN
  IF NOT(p_filter?'period_id')OR p_filter-ARRAY['period_id']::text[]<>'{}'THEN
   RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih periode';END IF;
  IF p_kind='preview'THEN
   RETURN jsonb_build_object('current',lajur._status_periode_buku(t,(p_filter->>'period_id')::uuid),'snapshot',lajur._readiness_kontrol_periode(t,(p_filter->>'period_id')::uuid,(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date));
  END IF;
  RETURN lajur._status_periode_buku(t,(p_filter->>'period_id')::uuid);
 END IF;
 IF coalesce(p_filter->>'page','1')!~'^[1-9][0-9]{0,5}$'OR coalesce(p_filter->>'per_page','20')NOT IN('10','20','50','100')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pilih halaman dan jumlah10,20,50 atau100';END IF;
 page:=coalesce(p_filter->>'page','1')::integer;size:=coalesce(p_filter->>'per_page','20')::integer;
 IF p_kind='history'THEN
  period_id:=(p_filter->>'period_id')::uuid;PERFORM lajur._status_periode_buku(t,period_id);
  SELECT count(*)INTO total FROM lajur.peristiwa_periode_buku WHERE(perusahaan_id,periode_id)=(t,period_id);
  SELECT coalesce(jsonb_agg(to_jsonb(x)ORDER BY revisi DESC),'[]')INTO rows FROM(
   SELECT id,periode_id,revisi,aksi,sebelumnya,sebelum_terbuka,sesudah_terbuka,awal,akhir,pengguna_id,
    alasan,tutup_asal_id,tutup_aktif_id,basis_sha256,dievaluasi_pada,dicatat_pada,jurnal_id
   FROM lajur.peristiwa_periode_buku WHERE(perusahaan_id,periode_id)=(t,period_id)
   ORDER BY revisi DESC LIMIT size OFFSET(page-1)::bigint*size)x;
 ELSE
  IF p_filter?'period_id'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter daftar periode tidak sah';END IF;
  SELECT count(*)INTO total FROM lajur.periode WHERE perusahaan_id=t;
  SELECT coalesce(jsonb_agg(lajur._status_periode_buku(t,x.id)ORDER BY akhir DESC,id),'[]')INTO rows
   FROM(SELECT id,akhir FROM lajur.periode WHERE perusahaan_id=t ORDER BY akhir DESC,id LIMIT size OFFSET(page-1)::bigint*size)x;
 END IF;
 RETURN jsonb_build_object('page',page,'per_page',size,'total',total,'rows',rows);
END $$;
REVOKE ALL ON FUNCTION lajur.baca_kontrol_periode_buku(text,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

CREATE FUNCTION lajur.simpan_kontrol_periode_buku(p jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_oid oid;r lajur.periode%ROWTYPE;e lajur.peristiwa_periode_buku%ROWTYPE;
 old_receipt lajur.peristiwa_periode_buku%ROWTYPE;event lajur.peristiwa_periode_buku%ROWTYPE;
 period_id uuid;key uuid;act text;reason text;expected integer;fresh_time timestamptz;today date;
 state jsonb;snapshot jsonb;baseline_id uuid;event_id uuid;fingerprint text;
BEGIN
 IF current_setting('transaction_isolation')<>'read committed'OR current_setting('transaction_read_only')<>'off'THEN
  RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Kontrol periode memerlukan READ COMMITTED baru';END IF;
 -- Refuse a shared-to-exclusive upgrade or a request that already owns other locks.
 IF EXISTS(SELECT FROM pg_locks WHERE pid=pg_backend_pid()AND locktype='advisory'AND granted)THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Kontrol periode memerlukan permintaan baru sebelum kunci lain';END IF;
 PERFORM pg_advisory_xact_lock(714602983771::bigint);
 -- VOLATILE / READ COMMITTED: these reads occur after waiting for authority.
 BEGIN
 SELECT k.perusahaan_id,k.pengguna_id,pr.oid INTO STRICT t,a,role_oid FROM lajur.konteks()k JOIN pg_roles pr ON pr.rolname=session_user;
 EXCEPTION WHEN NO_DATA_FOUND OR TOO_MANY_ROWS THEN
  RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Periode tidak tersedia';
 END;
 fresh_time:=clock_timestamp();today:=(fresh_time AT TIME ZONE'Asia/Jakarta')::date;
 IF jsonb_typeof(p)IS DISTINCT FROM'object'OR NOT(p?&ARRAY['company_id','period_id','request_id','action','expected_revision','reason'])
 OR p-ARRAY['company_id','period_id','request_id','action','expected_revision','reason','closed_event_id']::text[]<>'{}'
 OR jsonb_typeof(p->'expected_revision')IS DISTINCT FROM'number'OR(p->>'expected_revision')!~'^(0|[1-9][0-9]{0,9})$'
 OR(p->>'expected_revision')::bigint>2147483646 OR jsonb_typeof(p->'reason')IS DISTINCT FROM'string'
 OR length(p->>'reason')NOT BETWEEN 1 AND 1000 OR(p->>'reason')IS DISTINCT FROM btrim(p->>'reason')
 OR regexp_replace(p->>'reason',E'[\n\r\t]','','g')~'[[:cntrl:]]'
 OR jsonb_typeof(p->'action')IS DISTINCT FROM'string'OR(p->>'action')NOT IN('close','reopen')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Permintaan dan alasan kontrol periode tidak sah';END IF;
 IF(p->>'company_id')::uuid IS DISTINCT FROM t THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Periode tidak tersedia';END IF;
 period_id:=(p->>'period_id')::uuid;key:=(p->>'request_id')::uuid;act:=p->>'action';reason:=p->>'reason';expected:=(p->>'expected_revision')::integer;
 IF period_id IS NULL OR key IS NULL OR key='00000000-0000-0000-0000-000000000000'::uuid THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas kontrol periode tidak sah';END IF;
 SELECT *INTO r FROM lajur.periode WHERE(perusahaan_id,id)=(t,period_id)FOR UPDATE;
 IF r.id IS NULL THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Periode tidak tersedia';END IF;
 state:=lajur._status_periode_buku(t,period_id);
 SELECT *INTO old_receipt FROM lajur.peristiwa_periode_buku WHERE(perusahaan_id,permintaan_id)=(t,key);
 IF old_receipt.id IS NOT NULL THEN
  IF(old_receipt.pengguna_id,old_receipt.payload)IS DISTINCT FROM(a,p)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan kontrol periode sudah digunakan';END IF;
  RETURN jsonb_build_object('receipt',to_jsonb(old_receipt),'current',state,'replayed',true);
 END IF;
 IF(state->>'revision')::integer<>expected THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Revisi periode berubah';END IF;
 IF NOT isfinite(r.awal)OR NOT isfinite(r.akhir)OR r.awal>r.akhir OR EXISTS(
  SELECT FROM lajur.periode x WHERE x.perusahaan_id=t AND x.id<>r.id AND x.awal<=r.akhir AND x.akhir>=r.awal)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Rentang periode tidak tunggal';END IF;
 IF act='close'THEN
  IF NOT r.terbuka OR r.akhir>=today OR p->>'closed_event_id'IS NOT NULL THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilih periode terbuka yang telah berakhir';END IF;
  snapshot:=lajur._readiness_kontrol_periode(t,period_id,today);
  IF snapshot IS NULL OR jsonb_typeof(snapshot)IS DISTINCT FROM'object'OR(snapshot->>'company_id')::uuid IS DISTINCT FROM t OR(snapshot->>'from')::date IS DISTINCT FROM r.awal
   OR(snapshot->>'to')::date IS DISTINCT FROM r.akhir OR(snapshot->>'cutoff')::date IS DISTINCT FROM r.akhir
   OR coalesce((snapshot->>'total_outstanding')::bigint,-1)<>0 OR coalesce((snapshot->>'inactive_plan_count')::bigint,-1)<>0
   OR coalesce((snapshot->>'invalid_journal_count')::bigint,-1)<>0 OR coalesce((snapshot->>'opening_minor')::numeric,-1)<>0
   OR coalesce((snapshot->>'ending_minor')::numeric,-1)<>0 OR(snapshot->>'debit_minor')::numeric IS DISTINCT FROM(snapshot->>'credit_minor')::numeric OR snapshot->>'debit_minor'IS NULL THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode belum siap; periksa rekonsiliasi dan kewajiban otomatis';END IF;
  fingerprint:=snapshot->>'snapshot_fingerprint';
 ELSE
  IF r.terbuka OR p->>'closed_event_id'IS NULL OR(p->>'closed_event_id')::uuid IS DISTINCT FROM(state->>'closed_event_id')::uuid THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber penguncian periode berubah';END IF;
  IF EXISTS(SELECT FROM lajur.periode x WHERE x.perusahaan_id=t AND NOT x.terbuka AND x.awal>r.akhir)THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Buka kembali periode terkunci paling akhir lebih dahulu';END IF;
  fingerprint:=encode(sha256(convert_to(jsonb_build_array('reopen',state,p->>'closed_event_id')::text,'UTF8')),'hex');
 END IF;
 -- Observe legacy state honestly; the present actor did not necessarily close it.
 SELECT *INTO e FROM lajur.peristiwa_periode_buku WHERE(perusahaan_id,periode_id)=(t,period_id)ORDER BY revisi DESC LIMIT 1;
 IF e.id IS NULL THEN
  baseline_id:=lajur._baseline_periode_buku(t,r);
  INSERT INTO lajur.peristiwa_periode_buku(id,perusahaan_id,periode_id,revisi,aksi,sebelum_terbuka,sesudah_terbuka,awal,akhir,payload,pengguna_id,prinsipal,prinsipal_oid,alasan,tutup_aktif_id,basis_sha256,dievaluasi_pada)
   VALUES(baseline_id,t,period_id,0,'baseline',r.terbuka,r.terbuka,r.awal,r.akhir,jsonb_build_object('kind','legacy_state_observation'),a,session_user,role_oid,
    'Status lama diamati saat kontrol berjejak pertama; pelaku dan waktu perubahan sebelumnya belum diketahui.',CASE WHEN NOT r.terbuka THEN baseline_id END,
    encode(sha256(convert_to(state::text,'UTF8')),'hex'),fresh_time)RETURNING*INTO e;
 END IF;
 event_id:=gen_random_uuid();
 INSERT INTO lajur.peristiwa_periode_buku(id,perusahaan_id,periode_id,revisi,sebelumnya,aksi,sebelum_terbuka,sesudah_terbuka,awal,akhir,permintaan_id,payload,pengguna_id,prinsipal,prinsipal_oid,alasan,tutup_asal_id,tutup_aktif_id,basis_sha256,dievaluasi_pada)
  VALUES(event_id,t,period_id,expected+1,e.id,act,r.terbuka,act='reopen',r.awal,r.akhir,key,p,a,session_user,role_oid,reason,
   CASE WHEN act='reopen'THEN(state->>'closed_event_id')::uuid END,CASE WHEN act='close'THEN event_id END,fingerprint,fresh_time)RETURNING*INTO event;
 UPDATE lajur.periode SET terbuka=act='reopen'WHERE(perusahaan_id,id)=(t,period_id);
 state:=lajur._status_periode_buku(t,period_id);
 RETURN jsonb_build_object('receipt',to_jsonb(event),'current',state,'replayed',false);
END $$;
REVOKE ALL ON FUNCTION lajur.simpan_kontrol_periode_buku(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
-- The final reviewed migration grants ONLY these public facades to existing staff.
-- No DML rights, private helper grants, worker authority or role creation.
