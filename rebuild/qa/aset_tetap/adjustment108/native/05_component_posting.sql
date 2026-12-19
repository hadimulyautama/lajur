-- New component scheduler endpoints only. No existing runner file is edited.
-- The integrator owns dispatch and the shared final-writer/source37 hooks.
CREATE FUNCTION lajur._posting_susut_komponen_kandidat(p_asset uuid,p_component uuid,p_plan uuid,p_ordinal integer,p_key uuid)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;envelope jsonb;known jsonb;b jsonb;result jsonb;lines jsonb:='[]'::jsonb;
 p lajur.rencana_komponen_aset_kandidat%ROWTYPE;l lajur.ruang_revisi_aset_kandidat%ROWTYPE;e lajur.pelaksanaan_komponen_aset_kandidat%ROWTYPE;
 revision_id uuid;event_id uuid;journal uuid;due_day date;today_value date:=(clock_timestamp()AT TIME ZONE'Asia/Jakarta')::date;
 n integer;rows_count integer;prior numeric;basis numeric;amount bigint;
BEGIN
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_susut63('sistem')k;
 IF p_asset IS NULL OR p_component IS NULL OR p_plan IS NULL OR p_key IS NULL OR p_ordinal IS NULL OR p_ordinal NOT BETWEEN 1 AND 1200
 OR p_key IN(p_asset,p_component,p_plan)OR current_setting('transaction_isolation')<>'read committed'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas atau batas transaksi komponen tidak sah';END IF;
 envelope:=jsonb_build_object('aksi','penyusutan','aset',p_asset,'komponen',p_component,'rencana',p_plan,'ordinal',p_ordinal);
 PERFORM lajur._kunci_shared_penyesuaian_aset(p_asset,p_key,envelope,'sistem');
 PERFORM 1 FROM lajur._konteks_susut63('sistem')k WHERE(k.perusahaan_id,k.pengguna_id,k.prinsipal_oid)=(t,a,role_id);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Konteks pelaku berubah saat menunggu kunci';END IF;
 known:=lajur._receipt_penyesuaian_aset(t,a,p_asset,p_key,envelope,'sistem');
 IF known IS NOT NULL THEN
  PERFORM lajur._snapshot_penyesuaian_aset(p_asset);
  RETURN known;END IF;
 SELECT * INTO p FROM lajur.rencana_komponen_aset_kandidat x
 WHERE(x.perusahaan_id,x.aset_id,x.komponen_id,x.id)=(t,p_asset,p_component,p_plan);
 IF p.id IS NULL THEN RAISE NO_DATA_FOUND;END IF;
 -- An already committed period may be read back even after the plan was
 -- superseded. It creates no second journal and still requires live authority.
 SELECT * INTO e FROM lajur.pelaksanaan_komponen_aset_kandidat x WHERE(x.perusahaan_id,x.rencana_id,x.ordinal)=(t,p_plan,p_ordinal);
 IF e.id IS NOT NULL THEN
  PERFORM lajur._snapshot_penyesuaian_aset(p_asset);
  IF e.jumlah>0 AND NOT lajur._bukti_jurnal_penyesuaian_aset(t,e.id,e.permintaan_id,e.pengguna_id,e.tanggal,e.baris,'SUSUT')THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal periode yang sudah dibukukan tidak cocok';END IF;
  result:=jsonb_build_object('jenis','sudah','id',e.id,'jurnal',e.jurnal_id,'ordinal',e.ordinal,'jumlah',e.jumlah,'tanggal',e.tanggal);
  INSERT INTO lajur.receipt_penyesuaian_aset_kandidat(perusahaan_id,permintaan_id,aset_id,pengguna_id,prinsipal,prinsipal_oid,asal,payload,hasil_id,revisi_id,pelaksanaan_id,jenis,hasil)
  VALUES(t,p_key,p_asset,a,session_user,role_id,'sistem',envelope,e.id,NULL,e.id,'penyusutan',result);
  PERFORM lajur._selesai_shared_penyesuaian_aset(p_asset,p_key,envelope,result,'sistem');
  RETURN result;
 END IF;
 SELECT r.id INTO revision_id FROM lajur.revisi_penyesuaian_aset_kandidat r WHERE(r.perusahaan_id,r.aset_id)=(t,p_asset)ORDER BY r.versi DESC LIMIT 1;
 SELECT * INTO l FROM lajur.ruang_revisi_aset_kandidat x WHERE(x.perusahaan_id,x.revisi_id,x.komponen_id,x.rencana_id)=(t,revision_id,p_component,p_plan);
 IF l.rencana_id IS NULL THEN RETURN jsonb_build_object('jenis','jadwal_diganti','jurnal',NULL);END IF;
 IF p.mode<>'dengan'OR p.mulai IS NULL THEN RETURN jsonb_build_object('jenis','belum_dimulai','jurnal',NULL);END IF;
 SELECT coalesce(max(x.ordinal),0),count(*),coalesce(sum(x.jumlah),0)INTO n,rows_count,prior
 FROM lajur.pelaksanaan_komponen_aset_kandidat x WHERE(x.perusahaan_id,x.rencana_id)=(t,p_plan);
 basis:=p.biaya-p.akumulasi_awal-p.residu;
 IF rows_count<>n OR prior<>round(basis*n/p.umur)OR p_ordinal<>n+1 THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Urutan atau akumulasi komponen berubah; periode tidak dilompati';END IF;
 IF p_ordinal>p.umur THEN RETURN jsonb_build_object('jenis','selesai','jurnal',NULL);END IF;
 due_day:=lajur.tanggal_susut63(p.mulai,p_ordinal);
 IF l.dihentikan IS NOT NULL AND due_day>=l.dihentikan THEN RETURN jsonb_build_object('jenis','dihentikan','jurnal',NULL);END IF;
 IF due_day>today_value THEN RETURN jsonb_build_object('jenis','belum_jatuh_tempo','tanggal',due_day,'jurnal',NULL);END IF;
 IF(SELECT count(*)=1 AND bool_and(x.terbuka)FROM lajur.periode x WHERE x.perusahaan_id=t AND x.awal<=due_day AND x.akhir>=due_day)IS DISTINCT FROM true THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Periode komponen tertutup; tanggal20 tidak digeser';END IF;
 b:=lajur._snapshot_penyesuaian_aset(p_asset);
 amount:=round(basis*p_ordinal/p.umur)-prior;
 IF amount<0 OR amount>basis THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sisa tersusut tidak sah';END IF;
 event_id:=md5('asset-adjustment/depreciation/'||t::text||'/'||p_plan::text||'/'||p_ordinal::text)::uuid;
 IF p_key=event_id THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Request tidak boleh sama dengan kejadian buku';END IF;
 IF amount>0 THEN
  lines:=jsonb_build_array(jsonb_build_object('akun',p.akun_beban,'debit',amount,'kredit',0),
   jsonb_build_object('akun',p.akun_akumulasi,'debit',0,'kredit',amount));journal:=event_id;
 END IF;
 INSERT INTO lajur.pelaksanaan_komponen_aset_kandidat(perusahaan_id,aset_id,komponen_id,rencana_id,id,permintaan_id,pengguna_id,ordinal,tanggal,jumlah,jurnal_id,payload,baris)
 VALUES(t,p_asset,p_component,p_plan,event_id,p_key,a,p_ordinal,due_day,amount,journal,envelope,lines);
 IF journal IS NOT NULL THEN
  IF lajur._posting_shared_penyesuaian_aset(p_asset,event_id,p_key,due_day,lines,
   jsonb_build_object('plan',to_jsonb(p),'book_proof',b->>'ledger_proof','ordinal',p_ordinal,'kind','penyusutan'),'SUSUT')IS DISTINCT FROM journal
   OR NOT lajur._bukti_jurnal_penyesuaian_aset(t,event_id,p_key,a,due_day,lines,'SUSUT')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jurnal kanonis penyusutan komponen tidak cocok';END IF;
 END IF;
 result:=jsonb_build_object('jenis',CASE WHEN amount>0 THEN'berhasil'ELSE'nol'END,'id',event_id,'jurnal',journal,'ordinal',p_ordinal,'jumlah',amount,'tanggal',due_day);
 INSERT INTO lajur.receipt_penyesuaian_aset_kandidat(perusahaan_id,permintaan_id,aset_id,pengguna_id,prinsipal,prinsipal_oid,asal,payload,hasil_id,revisi_id,pelaksanaan_id,jenis,hasil)
 VALUES(t,p_key,p_asset,a,session_user,role_id,'sistem',envelope,event_id,NULL,event_id,'penyusutan',result);
 PERFORM lajur._selesai_shared_penyesuaian_aset(p_asset,p_key,envelope,result,'sistem');
 PERFORM lajur._snapshot_penyesuaian_aset(p_asset);
 RETURN result;
END $$;

REVOKE ALL ON FUNCTION lajur._posting_susut_komponen_kandidat(uuid,uuid,uuid,integer,uuid)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
