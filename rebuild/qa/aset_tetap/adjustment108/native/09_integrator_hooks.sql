-- Contract from Tim Satu private #110 6bdfb045. SOURCE ONLY, not PG verified.
-- Only aset62 dispatches publicly. No direct grants, queue or fifth worker.
-- These readers deliberately do not call the proposed UI/full-writer seal: the
-- integrator must be able to inspect obligations before sealing adoption.
-- They still require a genuine live canonical context and explicit same tenant.
CREATE FUNCTION lajur._konteks_hook_penyesuaian(t uuid,p_asal text DEFAULT NULL)RETURNS void
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE actual uuid;BEGIN
 SELECT k.perusahaan_id INTO STRICT actual FROM lajur._konteks_susut63(p_asal)k;
 IF t IS NULL OR actual IS DISTINCT FROM t THEN
 RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Perusahaan hook penyesuaian tidak sesuai konteks aktif';END IF;
END $$;

CREATE FUNCTION lajur._aset_susut_lama_berlaku(t uuid,p_akar uuid,p_hari date)RETURNS boolean
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE r lajur.revisi_penyesuaian_aset_kandidat%ROWTYPE;cutoff date;n integer;BEGIN
 PERFORM lajur._konteks_hook_penyesuaian(t,NULL);
 IF p_akar IS NULL OR p_hari IS NULL OR NOT isfinite(p_hari)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau tanggal fence tidak sah';END IF;
 IF EXISTS(SELECT FROM lajur.komponen_penyesuaian_aset_kandidat c WHERE(c.perusahaan_id,c.akar)=(t,p_akar))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Fence lama memerlukan aset register, bukan root komponen';END IF;
 SELECT * INTO r FROM lajur.revisi_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.aset_id,x.versi)=(t,p_akar,1);
 IF r.id IS NULL THEN RETURN true;END IF;
 -- The first twentieth on/after the explicit event date defines takeover MONTH.
 -- 20 December -> December; 21 December -> January. Prior legacy debt remains.
 cutoff:=date_trunc('month',r.efektif)::date;
 IF extract(day FROM r.efektif)>20 THEN cutoff:=(cutoff+interval '1 month')::date;END IF;
 SELECT count(*) INTO n FROM lajur.ruang_revisi_aset_kandidat l
 JOIN lajur.rencana_komponen_aset_kandidat p ON(p.perusahaan_id,p.aset_id,p.komponen_id,p.id)=(l.perusahaan_id,l.aset_id,l.komponen_id,l.rencana_id)
 JOIN lajur.komponen_penyesuaian_aset_kandidat c ON(c.perusahaan_id,c.aset_id,c.id)=(p.perusahaan_id,p.aset_id,p.komponen_id)
 WHERE(l.perusahaan_id,l.aset_id,l.revisi_id)=(t,p_akar,r.id)AND p.revisi_id=r.id
 AND NOT EXISTS(SELECT FROM lajur.aset_register ar WHERE(ar.perusahaan_id,ar.id)=(t,c.akar));
 IF n NOT BETWEEN 1 AND 50 OR n<>(SELECT count(*)FROM lajur.ruang_revisi_aset_kandidat l WHERE(l.perusahaan_id,l.aset_id,l.revisi_id)=(t,p_akar,r.id))
 OR n IS DISTINCT FROM jsonb_array_length(r.sesudah->'components')THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Fence tanpa rencana pengganti lengkap; kewajiban tidak disembunyikan';END IF;
 IF EXISTS(SELECT FROM lajur.ruang_revisi_aset_kandidat l JOIN lajur.rencana_komponen_aset_kandidat p
 ON(p.perusahaan_id,p.aset_id,p.komponen_id,p.id)=(l.perusahaan_id,l.aset_id,l.komponen_id,l.rencana_id)
 WHERE(l.perusahaan_id,l.aset_id,l.revisi_id)=(t,p_akar,r.id)AND p.mode='dengan'AND p.mulai IS NOT NULL
 AND lajur.tanggal_susut63(p.mulai,1)<cutoff)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Rencana pengganti mendahului bulan pengambilalihan';END IF;
 RETURN date_trunc('month',p_hari)::date<cutoff;
END $$;

-- Evidence for completion is source-owned, not a worker heartbeat or queue.
-- Missing source adapter keeps completion invalid; no fabricated Finance proof.
CREATE FUNCTION lajur._sumber_induk_penyesuaian_valid(t uuid,p_parent uuid)RETURNS boolean
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE b jsonb;binding_value jsonb;batch jsonb;BEGIN
 PERFORM lajur._konteks_hook_penyesuaian(t,NULL);
 SELECT r.binding_awal INTO binding_value FROM lajur.revisi_penyesuaian_aset_kandidat r
 WHERE(r.perusahaan_id,r.aset_id,r.versi)=(t,p_parent,1);
 IF binding_value IS NULL THEN RETURN false;END IF;
 b:=lajur._asal_buku_penyesuaian_aset(p_parent);
 IF(b->>'company',b->>'asset')IS DISTINCT FROM(t::text,p_parent::text)
 OR b->'verified'IS DISTINCT FROM'true'::jsonb OR b->'binding'IS DISTINCT FROM binding_value THEN RETURN false;END IF;
 IF EXISTS(SELECT FROM lajur.revisi_penyesuaian_aset_kandidat r JOIN lajur.nomor_jurnal37 inv
 ON(inv.perusahaan_id,inv.asal_jurnal)=(r.perusahaan_id,r.jurnal_id)
 WHERE(r.perusahaan_id,r.aset_id)=(t,p_parent))THEN RETURN false;END IF;
 IF EXISTS(SELECT FROM lajur.revisi_penyesuaian_aset_kandidat r WHERE(r.perusahaan_id,r.aset_id)=(t,p_parent)
 AND r.jurnal_id IS NOT NULL AND NOT lajur._bukti_jurnal_penyesuaian_aset(t,r.id,r.permintaan_id,r.pengguna_id,r.efektif,r.baris,'AT'))THEN RETURN false;END IF;
 IF EXISTS(SELECT FROM lajur.klaim_sumber_penyesuaian_aset_kandidat c WHERE(c.perusahaan_id,c.aset_id)=(t,p_parent))THEN
  IF to_regprocedure('lajur._validasi_sumber_penyesuaian_aset(uuid,jsonb)')IS NULL THEN RETURN false;END IF;
  FOR batch IN SELECT jsonb_agg(x.bukti ORDER BY x.revisi_id)FROM(
   SELECT c.revisi_id,c.bukti,((row_number()OVER(ORDER BY c.revisi_id)-1)/50)::integer batch
   FROM lajur.klaim_sumber_penyesuaian_aset_kandidat c WHERE(c.perusahaan_id,c.aset_id)=(t,p_parent))x GROUP BY x.batch
  LOOP
   IF pg_column_size(batch)>1048576 OR lajur._validasi_sumber_penyesuaian_aset(p_parent,batch)IS DISTINCT FROM true THEN RETURN false;END IF;
  END LOOP;
 END IF;
 RETURN true;
END $$;

CREATE FUNCTION lajur._jalankan_susut_penyesuaian(t uuid,p_akar uuid,p_versi integer,p_ordinal integer,p_key uuid)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE c lajur.komponen_penyesuaian_aset_kandidat%ROWTYPE;plan_id uuid;result jsonb;BEGIN
 PERFORM lajur._konteks_hook_penyesuaian(t,'sistem');
 IF p_akar IS NULL OR p_versi IS NULL OR p_versi NOT BETWEEN 1 AND 1000 OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 1200 OR p_key IS NULL THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas dispatch penyesuaian tidak sah';END IF;
 SELECT * INTO c FROM lajur.komponen_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.akar)=(t,p_akar);
 IF c.id IS NULL THEN RETURN NULL;END IF;
 IF EXISTS(SELECT FROM lajur.aset_register ar WHERE(ar.perusahaan_id,ar.id)=(t,p_akar))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Root penyesuaian bertabrakan dengan register';END IF;
 SELECT p.id INTO plan_id FROM lajur.rencana_komponen_aset_kandidat p JOIN lajur.revisi_penyesuaian_aset_kandidat r
 ON(r.perusahaan_id,r.aset_id,r.id)=(p.perusahaan_id,p.aset_id,p.revisi_id)
 WHERE(p.perusahaan_id,p.aset_id,p.komponen_id,r.versi)=(t,c.aset_id,c.id,p_versi);
 IF plan_id IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Versi root terkelola tidak ditemukan; bukan sukses nol';END IF;
 -- The internal writer retains full adoption/authority/lock/source37 guard.
 -- It rechecks current plan after the canonical shared lock and rolls back on
 -- errors. Superseded is not completion of a different/new plan occurrence.
 result:=lajur._posting_susut_komponen_kandidat(c.aset_id,c.id,plan_id,p_ordinal,p_key);
 IF result IS NULL THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Root terkelola wajib mempunyai hasil bertipe';END IF;
 RETURN result||jsonb_build_object('company',t,'parent',c.aset_id,'component',c.id,'document_id',c.akar,'version_id',plan_id,'version',p_versi,'ordinal',p_ordinal);
END $$;

CREATE FUNCTION lajur._kewajiban_susut_penyesuaian(t uuid,p_start date,p_end date,p_today date)
RETURNS TABLE(company_id uuid,parent_id uuid,component_id uuid,document_id uuid,version_id uuid,version integer,ordinal integer,book_date date,label text,last_kind text,reason text,journal_id uuid,journal_valid boolean,amount_minor text,expected_minor text,attempted_at timestamptz)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE parent uuid;item record;source_ok boolean;last_parent uuid;expected numeric;valid boolean;reversed boolean;total bigint;BEGIN
 PERFORM lajur._konteks_hook_penyesuaian(t,NULL);
 IF p_start IS NULL OR p_end IS NULL OR p_today IS NULL OR NOT isfinite(p_start)OR NOT isfinite(p_end)OR NOT isfinite(p_today)
 OR p_start>p_end OR p_end-p_start>36600 OR p_today>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Rentang kewajiban tidak sah';END IF;
 -- Bound BEFORE expansion. Never truncate obligations or silently mark ready.
 SELECT coalesce(sum(q.months),0)INTO total FROM(
 SELECT s.months FROM lajur.jadwal_komponen_penyesuaian_aset s
 WHERE s.perusahaan_id=t AND s.mulai<=least(p_end,p_today)AND(s.selesai IS NULL OR s.selesai>=p_start)LIMIT 50001)q;
 IF total>50000 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Rentang komponen memerlukan pembuktian terpartisi, bukan pemotongan';END IF;
 FOR parent IN SELECT DISTINCT s.parent_id FROM lajur.jadwal_komponen_penyesuaian_aset s
 WHERE s.perusahaan_id=t AND s.mulai<=least(p_end,p_today)AND(s.selesai IS NULL OR s.selesai>=p_start)LOOP
  PERFORM lajur._aset_susut_lama_berlaku(t,parent,p_today);
 END LOOP;
 FOR item IN
  SELECT s.*,g.ke,p.biaya,p.akumulasi_awal,p.residu,p.umur,p.akun_beban,p.akun_akumulasi,
   e.id entry_id,e.permintaan_id,e.pengguna_id,e.jumlah,e.jurnal_id,e.baris,e.waktu,
   coalesce(rv.formula_valid,false)formula_valid,(s.mulai+make_interval(months=>g.ke-1))::date due_day
  FROM lajur.jadwal_komponen_penyesuaian_aset s
  JOIN lajur.rencana_komponen_aset_kandidat p ON(p.perusahaan_id,p.id)=(s.perusahaan_id,s.version_id)
  CROSS JOIN LATERAL generate_series(1,s.months)g(ke)
  LEFT JOIN lajur.pelaksanaan_komponen_aset_kandidat e ON(e.perusahaan_id,e.rencana_id,e.ordinal)=(t,s.version_id,g.ke)
  LEFT JOIN lajur.receipt_komponen_penyesuaian_aset rv ON(rv.perusahaan_id,rv.version_id,rv.ordinal)=(t,s.version_id,g.ke)
  WHERE s.perusahaan_id=t AND(s.mulai+make_interval(months=>g.ke-1))::date BETWEEN p_start AND least(p_end,p_today)
  AND(s.selesai IS NULL OR(s.mulai+make_interval(months=>g.ke-1))::date<=s.selesai)
  ORDER BY s.parent_id,s.document_id,s.version_id,g.ke
 LOOP
  IF last_parent IS DISTINCT FROM item.parent_id THEN
   source_ok:=lajur._sumber_induk_penyesuaian_valid(t,item.parent_id);last_parent:=item.parent_id;
  END IF;
  expected:=round((item.biaya-item.akumulasi_awal-item.residu)::numeric*item.ke/item.umur)
            -round((item.biaya-item.akumulasi_awal-item.residu)::numeric*(item.ke-1)/item.umur);
  reversed:=EXISTS(SELECT FROM lajur.nomor_jurnal37 inv WHERE(inv.perusahaan_id,inv.asal_jurnal)=(t,item.jurnal_id));
  valid:=false;
  IF item.entry_id IS NOT NULL AND item.formula_valid AND source_ok AND NOT reversed AND item.jumlah=expected THEN
   IF expected=0 THEN valid:=item.jurnal_id IS NULL AND item.baris='[]'::jsonb;
   ELSE
    valid:=item.jurnal_id=item.entry_id AND item.akun_beban<>item.akun_akumulasi
     AND item.baris=jsonb_build_array(jsonb_build_object('akun',item.akun_beban,'debit',item.jumlah,'kredit',0),jsonb_build_object('akun',item.akun_akumulasi,'debit',0,'kredit',item.jumlah))
     AND lajur._bukti_jurnal_penyesuaian_aset(t,item.entry_id,item.permintaan_id,item.pengguna_id,item.due_day,item.baris,'SUSUT');
   END IF;
  END IF;
  company_id:=t;parent_id:=item.parent_id;component_id:=item.komponen_id;document_id:=item.document_id;version_id:=item.version_id;
  version:=item.version;ordinal:=item.ke;book_date:=item.due_day;label:=item.label;journal_id:=item.jurnal_id;journal_valid:=coalesce(valid,false);
  amount_minor:=item.jumlah::text;expected_minor:=expected::bigint::text;attempted_at:=item.waktu;
  last_kind:=CASE WHEN item.entry_id IS NULL THEN NULL WHEN valid THEN CASE WHEN expected=0 THEN'nol'ELSE'berhasil'END ELSE'gagal'END;
  reason:=CASE WHEN reversed THEN'Jurnal mempunyai pembalik; penyelesaian tidak berlaku'
   WHEN NOT source_ok THEN'Bukti sumber/kapitalisasi perlu ditinjau'
   WHEN item.entry_id IS NOT NULL AND NOT valid THEN'Entri tidak membuktikan alokasi dan jurnal kanonis periode ini'END;
  RETURN NEXT;
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION lajur._konteks_hook_penyesuaian(uuid,text),lajur._aset_susut_lama_berlaku(uuid,uuid,date),
lajur._sumber_induk_penyesuaian_valid(uuid,uuid),lajur._jalankan_susut_penyesuaian(uuid,uuid,integer,integer,uuid),
lajur._kewajiban_susut_penyesuaian(uuid,date,date,date)
FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
