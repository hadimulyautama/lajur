-- Private source-owned expected-event facts for the integrator's source37
-- successor. This reader does NOT claim/register a tag, allocate a number or
-- override the legacy resolver. Legacy MUST first resolve LAMA; otherwise stop.
CREATE FUNCTION lajur._peristiwa_jurnal_penyesuaian(t uuid,p_journal uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE r lajur.revisi_penyesuaian_aset_kandidat%ROWTYPE;e lajur.pelaksanaan_komponen_aset_kandidat%ROWTYPE;
 p lajur.rencana_komponen_aset_kandidat%ROWTYPE;root_id uuid;v integer;expected bigint;n integer;BEGIN
 PERFORM lajur._konteks_hook_penyesuaian(t,NULL);
 IF p_journal IS NULL THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas jurnal sumber kosong';END IF;
 SELECT count(*)INTO n FROM(
  SELECT x.id FROM lajur.revisi_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.jurnal_id)=(t,p_journal)
  UNION ALL SELECT x.id FROM lajur.pelaksanaan_komponen_aset_kandidat x WHERE(x.perusahaan_id,x.jurnal_id)=(t,p_journal))q;
 IF n=0 THEN RETURN NULL;END IF;
 IF n<>1 THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas peristiwa jurnal penyesuaian ambigu';END IF;
 SELECT * INTO r FROM lajur.revisi_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.jurnal_id)=(t,p_journal);
 IF r.id IS NOT NULL THEN
  IF r.id<>p_journal OR r.jenis NOT IN('renovasi','ganti_komponen')OR jsonb_array_length(r.baris)=0
  OR(SELECT sum((z->>'debit')::numeric)<>sum((z->>'kredit')::numeric)FROM jsonb_array_elements(r.baris)z)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kejadian jurnal revisi tidak seimbang atau salah jenis';END IF;
  -- A capitalized Purchasing source has no duplicate acquisition journal here.
  IF r.jenis='renovasi'AND NOT EXISTS(SELECT FROM lajur.klaim_sumber_penyesuaian_aset_kandidat c
   WHERE(c.perusahaan_id,c.revisi_id,c.jenis)=(t,r.id,'reklas_dari_pengerjaan'))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kapitalisasi sumber tidak boleh dibukukan dua kali';END IF;
  RETURN jsonb_build_object('contract','asset-adjustment-event/v1-private','module','aset_penyesuaian','company',t,
   'kind',r.jenis,'event_id',r.id,'journal_id',r.jurnal_id,'parent',r.aset_id,'version',r.versi,'request_id',r.permintaan_id,
   'actor_id',r.pengguna_id,'book_date',r.efektif,'lines',r.baris,'source_claim',
   (SELECT c.bukti FROM lajur.klaim_sumber_penyesuaian_aset_kandidat c WHERE(c.perusahaan_id,c.revisi_id)=(t,r.id)));
 END IF;
 SELECT * INTO STRICT e FROM lajur.pelaksanaan_komponen_aset_kandidat x WHERE(x.perusahaan_id,x.jurnal_id)=(t,p_journal);
 SELECT * INTO STRICT p FROM lajur.rencana_komponen_aset_kandidat x WHERE(x.perusahaan_id,x.aset_id,x.komponen_id,x.id)=(t,e.aset_id,e.komponen_id,e.rencana_id);
 SELECT c.akar,b.versi INTO STRICT root_id,v FROM lajur.komponen_penyesuaian_aset_kandidat c JOIN lajur.revisi_penyesuaian_aset_kandidat b
 ON(b.perusahaan_id,b.aset_id,b.id)=(p.perusahaan_id,p.aset_id,p.revisi_id)
 WHERE(c.perusahaan_id,c.aset_id,c.id)=(t,p.aset_id,p.komponen_id);
 IF p.mode<>'dengan'OR p.mulai IS NULL OR p.pelaku_aktivasi IS NULL OR e.ordinal>p.umur OR e.id<>p_journal
 OR e.tanggal<>lajur.tanggal_susut63(p.mulai,e.ordinal)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Kejadian susut belum diaktifkan atau tidak cocok rencana';END IF;
 expected:=round((p.biaya-p.akumulasi_awal-p.residu)::numeric*e.ordinal/p.umur)
          -round((p.biaya-p.akumulasi_awal-p.residu)::numeric*(e.ordinal-1)/p.umur);
 IF expected<=0 OR e.jumlah<>expected OR e.baris IS DISTINCT FROM jsonb_build_array(
  jsonb_build_object('akun',p.akun_beban,'debit',expected,'kredit',0),jsonb_build_object('akun',p.akun_akumulasi,'debit',0,'kredit',expected))
 OR NOT EXISTS(SELECT FROM lajur.receipt_komponen_penyesuaian_aset rv WHERE(rv.perusahaan_id,rv.version_id,rv.ordinal)=(t,p.id,e.ordinal)AND rv.formula_valid)THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Alokasi jurnal susut tidak cocok komponen/periode';END IF;
 RETURN jsonb_build_object('contract','asset-adjustment-event/v1-private','module','aset_penyesuaian','company',t,
 'kind','penyusutan','event_id',e.id,'journal_id',e.jurnal_id,'parent',e.aset_id,'component',e.komponen_id,'document_id',root_id,
 'version_id',p.id,'version',v,'ordinal',e.ordinal,'expected_minor',expected::text,'request_id',e.permintaan_id,
 'actor_id',e.pengguna_id,'book_date',e.tanggal,'lines',e.baris);
END $$;
REVOKE ALL ON FUNCTION lajur._peristiwa_jurnal_penyesuaian(uuid,uuid)
FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
