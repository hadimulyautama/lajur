-- All public reads fail closed if the coordinated shared bridge is not adopted.
-- The bridge returns the original, canonical, tenant-scoped book binding. It
-- must NOT already add this module's adjustments (which would double-count).

CREATE FUNCTION lajur._snapshot_penyesuaian_aset(p_asset uuid)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;b jsonb;r lajur.revisi_penyesuaian_aset_kandidat%ROWTYPE;
 first_binding jsonb;parts jsonb;proofs jsonb;last_day date;pending date;cost numeric;accum numeric;n integer;
BEGIN
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63(NULL)k;
 b:=lajur._asal_buku_penyesuaian_aset(p_asset);
 IF b IS NULL OR jsonb_typeof(b)IS DISTINCT FROM'object'OR pg_column_size(b)>65536
 OR(b->>'company',b->>'asset')IS DISTINCT FROM(t::text,p_asset::text)
 OR b->'verified'IS DISTINCT FROM'true'::jsonb OR jsonb_typeof(b->'binding')IS DISTINCT FROM'object'
 OR jsonb_typeof(b->'components')IS DISTINCT FROM'array'OR jsonb_array_length(b->'components')<>1 THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Binding buku kanonis asal tidak sah';END IF;
 PERFORM lajur._asal_penyesuaian_valid(b,p_asset,t);
 IF(SELECT count(*)FROM(SELECT 1 FROM lajur.pelaksanaan_komponen_aset_kandidat e WHERE(e.perusahaan_id,e.aset_id)=(t,p_asset)LIMIT 60001)x)>60000 THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Histori komponen memerlukan pembuktian berhalaman; tidak dipotong diam-diam';END IF;
 SELECT * INTO r FROM lajur.revisi_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset)ORDER BY x.versi DESC LIMIT 1;
 IF r.id IS NULL THEN
  RETURN b||jsonb_build_object('version',0,'ledger_proof',encode(sha256(convert_to(b::text,'UTF8')),'hex'));
 END IF;
 SELECT x.binding_awal INTO STRICT first_binding FROM lajur.revisi_penyesuaian_aset_kandidat x
 WHERE(x.perusahaan_id,x.aset_id,x.versi)=(t,p_asset,1);
 IF first_binding IS DISTINCT FROM b->'binding' OR
 (r.sesudah->>'mode',r.sesudah->>'asset_account',r.sesudah->>'accumulated_account',r.sesudah->>'expense_account')
 IS DISTINCT FROM(b->>'mode',b->>'asset_account',b->>'accumulated_account',b->>'expense_account')THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Buku, akun atau histori asal berubah setelah revisi; nilai buku ditahan';END IF;
 IF EXISTS(SELECT FROM lajur.nomor_jurnal37 inv JOIN(
  SELECT x.jurnal_id FROM lajur.revisi_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset)AND x.jurnal_id IS NOT NULL
  UNION ALL SELECT x.jurnal_id FROM lajur.pelaksanaan_komponen_aset_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset)AND x.jurnal_id IS NOT NULL
 )posted ON posted.jurnal_id=inv.asal_jurnal WHERE inv.perusahaan_id=t)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Ada pembalik setelah revisi; koreksi berjejak diperlukan sebelum nilai buku diteruskan';END IF;
 -- Bound every source-proof call to <=50 rows; no company-wide/global batch.
 FOR proofs IN
  SELECT jsonb_agg(x.bukti ORDER BY x.revisi_id)FROM(
   SELECT c.revisi_id,c.bukti,((row_number()OVER(ORDER BY c.revisi_id)-1)/50)::integer batch
   FROM lajur.klaim_sumber_penyesuaian_aset_kandidat c WHERE(c.perusahaan_id,c.aset_id)=(t,p_asset))x GROUP BY x.batch
 LOOP
  IF pg_column_size(proofs)>1048576 OR lajur._validasi_sumber_penyesuaian_aset(p_asset,proofs)IS DISTINCT FROM true THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber kapitalisasi berubah, dibatalkan atau tidak lagi cocok';END IF;
 END LOOP;
 IF EXISTS(SELECT FROM lajur.revisi_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset)
 AND x.jurnal_id IS NOT NULL AND NOT lajur._bukti_jurnal_penyesuaian_aset(t,x.id,x.permintaan_id,x.pengguna_id,x.efektif,x.baris,'AT'))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal penyesuaian dan sumber kanonis tidak cocok';END IF;
 IF EXISTS(SELECT FROM lajur.pelaksanaan_komponen_aset_kandidat e JOIN lajur.rencana_komponen_aset_kandidat p
 ON(p.perusahaan_id,p.id)=(e.perusahaan_id,e.rencana_id)
 WHERE(e.perusahaan_id,e.aset_id)=(t,p_asset)AND(
 p.mulai IS NULL OR e.ordinal>p.umur OR e.tanggal<>lajur.tanggal_susut63(p.mulai,e.ordinal)
 OR NOT EXISTS(SELECT FROM lajur.ruang_revisi_aset_kandidat active
 WHERE(active.perusahaan_id,active.aset_id,active.komponen_id,active.rencana_id)=(t,p_asset,e.komponen_id,e.rencana_id)
 AND active.revisi_id=(SELECT rr.id FROM lajur.revisi_penyesuaian_aset_kandidat rr
 WHERE(rr.perusahaan_id,rr.aset_id)=(t,p_asset)AND rr.efektif<=e.tanggal ORDER BY rr.versi DESC LIMIT 1)
 AND(active.dihentikan IS NULL OR e.tanggal<active.dihentikan))
 OR e.jumlah<>round((p.biaya-p.akumulasi_awal-p.residu)::numeric*e.ordinal/p.umur)
             -round((p.biaya-p.akumulasi_awal-p.residu)::numeric*(e.ordinal-1)/p.umur)
 OR(e.jumlah>0 AND e.baris IS DISTINCT FROM jsonb_build_array(jsonb_build_object('akun',p.akun_beban,'debit',e.jumlah,'kredit',0),jsonb_build_object('akun',p.akun_akumulasi,'debit',0,'kredit',e.jumlah)))
 OR(e.jumlah>0 AND NOT lajur._bukti_jurnal_penyesuaian_aset(t,e.id,e.permintaan_id,e.pengguna_id,e.tanggal,e.baris,'SUSUT'))))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Entri komponen tidak cocok dengan rencana dan jurnal';END IF;
 IF EXISTS(SELECT FROM lajur.rencana_komponen_aset_kandidat p JOIN lajur.pelaksanaan_komponen_aset_kandidat e
 ON(e.perusahaan_id,e.rencana_id)=(p.perusahaan_id,p.id)
 WHERE(p.perusahaan_id,p.aset_id)=(t,p_asset)GROUP BY p.id HAVING count(*)<>max(e.ordinal))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Urutan komponen melompati periode';END IF;
 SELECT count(*)INTO n FROM lajur.ruang_revisi_aset_kandidat l WHERE(l.perusahaan_id,l.revisi_id)=(t,r.id);
 IF n NOT BETWEEN 1 AND 50 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi revisi belum lengkap';END IF;
 WITH active AS(
  SELECT p.*,c.nama,c.pendahulu,l.dihentikan,coalesce(e.jumlah,0)jumlah,coalesce(e.ke,0)ke,e.last_day
  FROM lajur.ruang_revisi_aset_kandidat l JOIN lajur.rencana_komponen_aset_kandidat p
  ON(p.perusahaan_id,p.aset_id,p.komponen_id,p.id)=(l.perusahaan_id,l.aset_id,l.komponen_id,l.rencana_id)
  JOIN lajur.komponen_penyesuaian_aset_kandidat c ON(c.perusahaan_id,c.aset_id,c.id)=(p.perusahaan_id,p.aset_id,p.komponen_id)
  LEFT JOIN LATERAL(SELECT sum(e.jumlah)jumlah,max(e.ordinal)ke,max(e.tanggal)last_day
   FROM lajur.pelaksanaan_komponen_aset_kandidat e WHERE(e.perusahaan_id,e.rencana_id)=(p.perusahaan_id,p.id))e ON true
  WHERE(l.perusahaan_id,l.revisi_id)=(t,r.id)
 ),dated AS(SELECT x.*,CASE WHEN x.mulai IS NOT NULL AND x.ke<x.umur THEN lajur.tanggal_susut63(x.mulai,x.ke+1)END due FROM active x)
 SELECT jsonb_agg(jsonb_build_object('id',x.komponen_id,'name',x.nama,'cost',x.biaya,'accumulated',x.akumulasi_awal+x.jumlah,
 'residual',x.residu,'months',x.umur,'start',x.mulai,'stop',x.dihentikan,'predecessor',x.pendahulu,
 'opening_accumulated',x.akumulasi_awal,'posted_months',x.ke,'plan_id',x.id)ORDER BY x.komponen_id),
 sum(x.biaya),sum(x.akumulasi_awal+x.jumlah),
 min(x.due)FILTER(WHERE x.due IS NOT NULL AND(x.dihentikan IS NULL OR x.due<x.dihentikan))
 INTO parts,cost,accum,pending FROM dated x;
 SELECT max(e.tanggal)INTO last_day FROM lajur.pelaksanaan_komponen_aset_kandidat e WHERE(e.perusahaan_id,e.aset_id)=(t,p_asset);
 IF cost NOT BETWEEN 0 AND 100000000000000 OR accum NOT BETWEEN 0 AND cost THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Nilai buku komponen di luar batas';END IF;
 b:=b||jsonb_build_object('version',r.versi,'revision_id',r.id,'effective',r.efektif,'components',parts,
 'cost',cost,'accumulated',accum,'last_posted',greatest(last_day,(b->>'last_posted')::date),'pending_old',pending);
 RETURN b||jsonb_build_object('ledger_proof',encode(sha256(convert_to(b::text,'UTF8')),'hex'));
END $$;

CREATE FUNCTION lajur.snapshot_penyesuaian_aset(p_asset uuid)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;b jsonb;BEGIN
 PERFORM lajur._batas_baca_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 b:=lajur._snapshot_penyesuaian_aset(p_asset);
 RETURN b||jsonb_build_object('book_value',(b->>'cost')::bigint-(b->>'accumulated')::bigint,'book_verified',true);
END $$;

CREATE FUNCTION lajur._sumber_tersedia_penyesuaian_aset(p_asset uuid,p_journal uuid,p_line integer)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;s jsonb;used numeric;ceiling numeric;BEGIN
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 s:=lajur._sumber_buku_penyesuaian_aset(p_asset,p_journal,p_line);
 IF s IS NULL OR jsonb_typeof(s)IS DISTINCT FROM'object'OR pg_column_size(s)>16384
 OR(s->>'company',s->>'journal',s->>'line')IS DISTINCT FROM(t::text,p_journal::text,p_line::text)
 OR jsonb_typeof(s->'line')IS DISTINCT FROM'number'
 OR jsonb_typeof(s->'account')IS DISTINCT FROM'string'OR jsonb_typeof(s->'policy_reference')IS DISTINCT FROM'string'OR jsonb_typeof(s->'proof')IS DISTINCT FROM'string'
 OR s->'approved'IS DISTINCT FROM'true'::jsonb
 OR(s->>'kind'IN('kapitalisasi_sumber','reklas_dari_pengerjaan'))IS DISTINCT FROM true
 OR coalesce(length(btrim(s->>'policy_reference')),0)=0 OR coalesce(length(s->>'proof'),0)=0
 OR jsonb_typeof(s->'ceiling_minor')IS DISTINCT FROM'number'OR(s->>'ceiling_minor')!~'^[0-9]{1,15}$'THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber, biaya atau pajaknya belum terverifikasi';END IF;
 PERFORM lajur._identitas_sumber_penyesuaian_valid(s,t,p_asset,p_journal,p_line);
 ceiling:=(s->>'ceiling_minor')::numeric;
 SELECT coalesce(sum(c.jumlah),0)INTO used FROM lajur.klaim_sumber_penyesuaian_aset_kandidat c
 WHERE(c.perusahaan_id,c.jurnal_sumber,c.baris_sumber)=(t,p_journal,p_line);
 IF ceiling NOT BETWEEN 0 AND 100000000000000 OR used>ceiling THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Klaim sumber dan nilai kanonis tidak cocok';END IF;
 RETURN s||jsonb_build_object('available',ceiling-used);
END $$;

CREATE FUNCTION lajur.pilihan_sumber_penyesuaian_aset(p_asset uuid)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;b jsonb;options jsonb;BEGIN
 PERFORM lajur._batas_baca_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 b:=lajur._snapshot_penyesuaian_aset(p_asset);
 options:=lajur._pilihan_buku_penyesuaian_aset(p_asset);
 IF options IS NULL OR jsonb_typeof(options)IS DISTINCT FROM'object'OR pg_column_size(options)>65536
 OR jsonb_typeof(options->'sources')IS DISTINCT FROM'array'OR jsonb_array_length(options->'sources')>100
 OR jsonb_typeof(options->'loss_accounts')IS DISTINCT FROM'array'OR jsonb_array_length(options->'loss_accounts')>100 THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pilihan sumber tidak tersedia lengkap';END IF;
 -- Options are hints, not source authority. Preview/store always reread the
 -- canonical source with live tenant context and subtract current claims.
 RETURN options;
END $$;
DO $$DECLARE p regprocedure;BEGIN
 FOR p IN SELECT x.oid::regprocedure FROM pg_proc x JOIN pg_namespace n ON n.oid=x.pronamespace
 WHERE n.nspname='lajur'AND x.proname IN('_snapshot_penyesuaian_aset','snapshot_penyesuaian_aset',
 '_sumber_tersedia_penyesuaian_aset','pilihan_sumber_penyesuaian_aset')LOOP
 EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',p);
 END LOOP;
END $$;
