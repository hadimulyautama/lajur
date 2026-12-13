-- PRIVATE live manual-action authority; never a monthly approval or creator link.
-- This checks current company/admin/readiness/explicit plan. It is not a tax or
-- legal-opinion engine. No new role, grant, settings or implicit auto-activation.
CREATE FUNCTION lajur._otorisasi_rencana_penyesuaian_aset(p_asset uuid,p_packet jsonb,p_kind text,p_reference text)RETURNS boolean
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;item lajur.aset_register%ROWTYPE;profile lajur.profil_akun_aset62%ROWTYPE;
 c jsonb;b jsonb;s jsonb;period_value jsonb;start_day date;BEGIN
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 IF NOT EXISTS(SELECT FROM lajur.keanggotaan m WHERE(m.perusahaan_id,m.pengguna_id,m.peran,m.aktif)=(t,a,'admin',true))THEN RETURN false;END IF;
 IF p_reference IS NULL OR length(btrim(p_reference))NOT BETWEEN 1 AND 240 OR p_reference~'[[:cntrl:]]'
 OR p_kind IS NULL OR p_kind NOT IN('renovasi','ganti_komponen','pisah_komponen','mulai_komponen')
 OR jsonb_typeof(p_packet)IS DISTINCT FROM'object'OR p_packet-ARRAY['component','source','before','period']::text[]<>'{}'THEN RETURN false;END IF;
 c:=p_packet->'component';b:=p_packet->'before';s:=p_packet->'source';period_value:=p_packet->'period';
 IF jsonb_typeof(c)IS DISTINCT FROM'object'OR jsonb_typeof(b)IS DISTINCT FROM'object'
 OR(b->>'company',b->>'asset',b->>'mode',b->>'method',b->>'prorata')IS DISTINCT FROM(t::text,p_asset::text,'dengan','garis_lurus','bulan_penuh')
 OR b->'verified'IS DISTINCT FROM'true'::jsonb OR b->'disposed'IS DISTINCT FROM'false'::jsonb
 OR c->'plan_id'IS DISTINCT FROM'null'::jsonb OR c->>'start'IS NULL OR c->'stop'IS DISTINCT FROM'null'::jsonb THEN RETURN false;END IF;
 SELECT *INTO item FROM lajur.aset_register x WHERE(x.perusahaan_id,x.id)=(t,p_asset);
 IF item.id IS NULL OR item.mode<>'dengan'OR item.tanggal_siap IS NULL OR b->>'ready'IS DISTINCT FROM item.tanggal_siap::text THEN RETURN false;END IF;
 start_day:=lajur._tanggal_penyesuaian_aset(c->>'start');
 IF start_day<item.tanggal_siap OR EXISTS(SELECT FROM lajur.retur_aset_efektif74 r WHERE(r.perusahaan_id,r.aset_id)=(t,p_asset))THEN RETURN false;END IF;
 -- Same explicit straight-line/full-month policy as canonical source; no guessed
 -- useful life/residual, and no history scan once per component.
 PERFORM lajur._komponen_penyesuaian_valid(c,'dengan',lajur._tanggal_penyesuaian_aset(b->>'effective'),(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date,true);
 SELECT *INTO profile FROM lajur.profil_akun_aset62 x WHERE(x.perusahaan_id,x.aset_id)=(t,p_asset)ORDER BY x.revisi DESC LIMIT 1;
 IF profile.aset_id IS NULL OR(b->>'asset_account',b->>'accumulated_account',b->>'expense_account')
 IS DISTINCT FROM(profile.akun_aset,profile.akun_akumulasi,profile.akun_beban)THEN RETURN false;END IF;
 IF jsonb_typeof(period_value)IS DISTINCT FROM'object'OR NOT EXISTS(SELECT FROM lajur.periode p
 WHERE(p.perusahaan_id,p.id)=(t,(period_value->>'id')::uuid)AND p.terbuka AND to_jsonb(p)=period_value)THEN RETURN false;END IF;
 IF s IS NOT NULL AND s<>'null'::jsonb THEN
  PERFORM lajur._identitas_sumber_penyesuaian_valid(s,t,p_asset,(s->>'journal')::uuid,(s->>'line')::integer);
  IF lajur._validasi_sumber_penyesuaian_aset(p_asset,jsonb_build_array(s))IS DISTINCT FROM true THEN RETURN false;END IF;
 END IF;
 RETURN true;
END $$;

CREATE FUNCTION lajur._otorisasi_henti_penyesuaian_aset(p_asset uuid,p_component uuid,p_day date,p_reason text,p_reference text)RETURNS boolean
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;revision_id uuid;p lajur.rencana_komponen_aset_kandidat%ROWTYPE;last_day date;BEGIN
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 IF NOT EXISTS(SELECT FROM lajur.keanggotaan m WHERE(m.perusahaan_id,m.pengguna_id,m.peran,m.aktif)=(t,a,'admin',true))THEN RETURN false;END IF;
 IF p_asset IS NULL OR p_component IS NULL OR p_day IS NULL OR NOT isfinite(p_day)
 OR p_day>(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date OR p_reason IS NULL OR p_reference IS NULL
 OR length(btrim(p_reason))NOT BETWEEN 1 AND 1000 OR length(btrim(p_reference))NOT BETWEEN 1 AND 240
 OR p_reason~'[[:cntrl:]]'OR p_reference~'[[:cntrl:]]'THEN RETURN false;END IF;
 SELECT r.id INTO revision_id FROM lajur.revisi_penyesuaian_aset_kandidat r WHERE(r.perusahaan_id,r.aset_id)=(t,p_asset)ORDER BY r.versi DESC LIMIT 1;
 SELECT plan.*INTO p FROM lajur.ruang_revisi_aset_kandidat l JOIN lajur.rencana_komponen_aset_kandidat plan
 ON(plan.perusahaan_id,plan.aset_id,plan.komponen_id,plan.id)=(l.perusahaan_id,l.aset_id,l.komponen_id,l.rencana_id)
 WHERE(l.perusahaan_id,l.aset_id,l.revisi_id,l.komponen_id)=(t,p_asset,revision_id,p_component)AND l.dihentikan IS NULL;
 IF EXISTS(SELECT FROM lajur.retur_aset_efektif74 r WHERE(r.perusahaan_id,r.aset_id)=(t,p_asset))THEN RETURN false;END IF;
 IF p.id IS NULL OR p.mode<>'dengan'OR p.mulai IS NULL OR p_day<=p.mulai THEN RETURN false;END IF;
 SELECT max(e.tanggal)INTO last_day FROM lajur.pelaksanaan_komponen_aset_kandidat e
 WHERE(e.perusahaan_id,e.aset_id,e.komponen_id)=(t,p_asset,p_component);
 IF last_day IS NOT NULL AND p_day<=last_day THEN RETURN false;END IF;
 IF(SELECT count(*)=1 AND bool_and(x.terbuka)FROM lajur.periode x WHERE x.perusahaan_id=t AND x.awal<=p_day AND x.akhir>=p_day)IS DISTINCT FROM true THEN RETURN false;END IF;
 RETURN true;
END $$;
REVOKE ALL ON FUNCTION lajur._otorisasi_rencana_penyesuaian_aset(uuid,jsonb,text,text),
lajur._otorisasi_henti_penyesuaian_aset(uuid,uuid,date,text,text)
FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
