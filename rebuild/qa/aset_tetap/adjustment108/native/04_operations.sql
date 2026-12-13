CREATE FUNCTION lajur.pratinjau_penyesuaian_aset(p_asset uuid,p_data jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE q jsonb;c jsonb;items jsonb:='[]'::jsonb;lines jsonb;label_value text;BEGIN
 PERFORM lajur._batas_baca_penyesuaian_aset();
 q:=lajur._hitung_penyesuaian_aset(p_asset,p_data);
 FOR c IN SELECT x FROM jsonb_array_elements(q->'components')x LOOP
  label_value:=CASE WHEN q->'after_state'->>'mode'='tanpa'THEN'Tanpa Penyusutan'
   WHEN c->'stop'<>'null'::jsonb THEN'Dihentikan permanen'
   WHEN c->'start'='null'::jsonb THEN'Belum Dimulai'
   ELSE'Mulai manual '||to_char((c->>'start')::date,'DD-MM-YYYY')||'; pembukuan pertama '||to_char(lajur.tanggal_susut63((c->>'start')::date,1),'DD-MM-YYYY')END;
  items:=items||jsonb_build_array(jsonb_build_object('id',c->'id','name',c->'name','book',(c->>'cost')::bigint-(c->>'accumulated')::bigint,'depreciation_label',label_value));
 END LOOP;
 SELECT coalesce(jsonb_agg(jsonb_build_object('account',x->>'akun','debit',x->'debit','credit',x->'kredit')ORDER BY n),'[]'::jsonb)
 INTO lines FROM jsonb_array_elements(q->'lines')WITH ORDINALITY t(x,n);
 RETURN jsonb_build_object('fingerprint',encode(sha256(convert_to(q::text,'UTF8')),'hex'),
 'book_after',(q->'after_state'->>'cost')::bigint-(q->'after_state'->>'accumulated')::bigint,
 'components',items,'lines',lines,
 'source_note',CASE WHEN q->'source'->>'kind'='kapitalisasi_sumber'THEN'Menggunakan jurnal kapitalisasi sumber asli; tidak membuat perolehan atau pembayaran kedua.'ELSE''END);
END $$;

CREATE FUNCTION lajur.simpan_penyesuaian_aset(p_asset uuid,p_key uuid,p_data jsonb,p_expected text)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;role_id oid;envelope jsonb;known jsonb;q jsonb;b jsonb;c jsonb;original jsonb;
 event_id uuid;previous_id uuid;plan_id uuid;journal uuid;version_value integer;ef date;result jsonb;src jsonb;
BEGIN
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id,k.prinsipal_oid INTO STRICT t,a,role_id FROM lajur._konteks_susut63('manusia')k;
 IF p_asset IS NULL OR p_key IS NULL OR p_key=p_asset OR p_expected IS NULL OR p_expected!~'^[0-9a-f]{64}$'
 OR current_setting('transaction_isolation')<>'read committed'THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas, fingerprint atau batas transaksi tidak sah';END IF;
 PERFORM lajur._payload_penyesuaian_valid(p_data);
 envelope:=jsonb_build_object('aksi','revisi','aset',p_asset,'data',p_data,'fingerprint',p_expected);
 -- Owner hook reserves the canonical GLOBAL request namespace and locks the
 -- original acquisition/parent/source/period in the agreed full lock graph.
 -- No GUC, local-only advisory lock or second nonce registry substitutes it.
 PERFORM lajur._kunci_shared_penyesuaian_aset(p_asset,p_key,envelope,'manusia');
 PERFORM 1 FROM lajur._konteks_susut63('manusia')k WHERE(k.perusahaan_id,k.pengguna_id,k.prinsipal_oid)=(t,a,role_id);
 IF NOT FOUND THEN RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Konteks pelaku berubah saat menunggu kunci';END IF;
 known:=lajur._receipt_penyesuaian_aset(t,a,p_asset,p_key,envelope,'manusia');
 IF known IS NOT NULL THEN RETURN known;END IF;
 q:=lajur._hitung_penyesuaian_aset(p_asset,p_data);
 IF encode(sha256(convert_to(q::text,'UTF8')),'hex')IS DISTINCT FROM p_expected THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Sumber, periode atau nilai berubah; tinjau ulang';END IF;
 b:=q->'before_state';event_id:=(q->>'event')::uuid;version_value:=(q->>'version')::integer;ef:=(q->>'effective')::date;
 IF p_key=event_id OR EXISTS(SELECT FROM jsonb_array_elements(q->'components')x WHERE x->>'id'=p_key::text OR x->>'plan_id'=p_key::text)THEN
 RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Identitas permintaan bertabrakan';END IF;
 SELECT r.id INTO previous_id FROM lajur.revisi_penyesuaian_aset_kandidat r WHERE(r.perusahaan_id,r.aset_id,r.versi)=(t,p_asset,version_value-1);
 journal:=CASE WHEN jsonb_array_length(q->'lines')>0 THEN event_id END;
 INSERT INTO lajur.revisi_penyesuaian_aset_kandidat(perusahaan_id,aset_id,id,versi,sebelumnya,permintaan_id,pengguna_id,jenis,efektif,
 payload,sebelum,sesudah,binding_awal,fingerprint,jurnal_id,baris)
 VALUES(t,p_asset,event_id,version_value,previous_id,p_key,a,q->>'kind',ef,p_data,b,q->'after_state',b->'binding',p_expected,journal,q->'lines');
 IF version_value=1 THEN
  original:=b->'components'->0;
  INSERT INTO lajur.komponen_penyesuaian_aset_kandidat(perusahaan_id,aset_id,id,nama,pendahulu,lahir_revisi)
  VALUES(t,p_asset,p_asset,original->>'name',NULL,event_id);
 END IF;
 FOR c IN SELECT x FROM jsonb_array_elements(q->'components')x LOOP
  -- Existing component names/identities are immutable. Only new scopes insert.
  IF NOT EXISTS(SELECT FROM lajur.komponen_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.aset_id,x.id)=(t,p_asset,(c->>'id')::uuid))THEN
   INSERT INTO lajur.komponen_penyesuaian_aset_kandidat(perusahaan_id,aset_id,id,nama,pendahulu,lahir_revisi)
   VALUES(t,p_asset,(c->>'id')::uuid,c->>'name',(c->>'predecessor')::uuid,event_id);
  END IF;
  plan_id:=(c->>'plan_id')::uuid;
  IF NOT EXISTS(SELECT FROM lajur.rencana_komponen_aset_kandidat p WHERE(p.perusahaan_id,p.aset_id,p.komponen_id,p.id)=(t,p_asset,(c->>'id')::uuid,plan_id))THEN
   INSERT INTO lajur.rencana_komponen_aset_kandidat(perusahaan_id,aset_id,komponen_id,id,revisi_id,biaya,akumulasi_awal,mode,residu,umur,
    mulai,metode,prorata,pelaku_aktivasi,akun_beban,akun_akumulasi)
   VALUES(t,p_asset,(c->>'id')::uuid,plan_id,event_id,(c->>'cost')::bigint,(c->>'accumulated')::bigint,b->>'mode',
    (c->>'residual')::bigint,(c->>'months')::integer,(c->>'start')::date,
    CASE WHEN b->>'mode'='dengan'THEN'garis_lurus'END,CASE WHEN b->>'mode'='dengan'THEN'bulan_penuh'END,
    CASE WHEN c->'start'<>'null'::jsonb THEN a END,b->>'expense_account',b->>'accumulated_account');
  END IF;
  INSERT INTO lajur.ruang_revisi_aset_kandidat(perusahaan_id,aset_id,revisi_id,komponen_id,rencana_id,dihentikan)
  VALUES(t,p_asset,event_id,(c->>'id')::uuid,plan_id,(c->>'stop')::date);
 END LOOP;
 -- Root is a separate dispatcher identity, never an actual register asset.
 IF EXISTS(SELECT FROM lajur.komponen_penyesuaian_aset_kandidat c JOIN lajur.aset_register ar
 ON(ar.perusahaan_id,ar.id)=(c.perusahaan_id,c.akar)WHERE(c.perusahaan_id,c.aset_id)=(t,p_asset))THEN
 RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Identitas root komponen bertabrakan dengan register';END IF;
 IF q->'source'<>'null'::jsonb THEN
  src:=q->'source';
  INSERT INTO lajur.klaim_sumber_penyesuaian_aset_kandidat(perusahaan_id,aset_id,revisi_id,jurnal_sumber,baris_sumber,jumlah,jenis,bukti)
  VALUES(t,p_asset,event_id,(src->>'journal')::uuid,(src->>'line')::integer,(q->>'amount')::bigint,src->>'kind',
   (src-'available')||jsonb_build_object('claim_minor',q->'amount','claim_asset',p_asset,'claim_revision',event_id));
 END IF;
 IF journal IS NOT NULL THEN
  IF lajur._posting_shared_penyesuaian_aset(p_asset,event_id,p_key,ef,q->'lines',q,'AT')IS DISTINCT FROM journal
  OR NOT lajur._bukti_jurnal_penyesuaian_aset(t,event_id,p_key,a,ef,q->'lines','AT')THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Posting kanonis atau sumber nomor penyesuaian tidak cocok';END IF;
 END IF;
 result:=jsonb_build_object('id',event_id,'versi',version_value,'jurnal',journal,'aset',p_asset);
 INSERT INTO lajur.receipt_penyesuaian_aset_kandidat(perusahaan_id,permintaan_id,aset_id,pengguna_id,prinsipal,prinsipal_oid,asal,payload,hasil_id,revisi_id,pelaksanaan_id,jenis,hasil)
 VALUES(t,p_key,p_asset,a,session_user,role_id,'manusia',envelope,event_id,event_id,NULL,'revisi',result);
 PERFORM lajur._selesai_shared_penyesuaian_aset(p_asset,p_key,envelope,result,'manusia');
 -- Re-read public proof after all rows/journal/source claims exist. Failure
 -- rolls back the revision, source claim, plan, fence, GL and receipt together.
 PERFORM lajur._snapshot_penyesuaian_aset(p_asset);
 RETURN result;
END $$;

CREATE FUNCTION lajur.status_penyesuaian_aset(p_asset uuid,p_key uuid)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;r lajur.receipt_penyesuaian_aset_kandidat%ROWTYPE;BEGIN
 PERFORM lajur._jaga_penyesuaian_aset();
 SELECT k.perusahaan_id,k.pengguna_id INTO STRICT t,a FROM lajur._konteks_susut63('manusia')k;
 IF NOT EXISTS(SELECT FROM lajur.aset_register x WHERE(x.perusahaan_id,x.id)=(t,p_asset))THEN RAISE NO_DATA_FOUND;END IF;
 SELECT * INTO r FROM lajur.receipt_penyesuaian_aset_kandidat x WHERE(x.perusahaan_id,x.aset_id,x.permintaan_id,x.asal)=(t,p_asset,p_key,'manusia');
 IF r.permintaan_id IS NULL THEN RETURN NULL;END IF;
 IF(r.pengguna_id,r.prinsipal,r.prinsipal_oid)IS DISTINCT FROM(a,session_user::name,lajur.oid_aktor41())THEN
 RAISE EXCEPTION USING ERRCODE='42501',MESSAGE='Hasil permintaan tidak tersedia untuk pelaku ini';END IF;
 RETURN r.hasil;
END $$;
DO $$DECLARE p regprocedure;BEGIN
 FOR p IN SELECT x.oid::regprocedure FROM pg_proc x JOIN pg_namespace n ON n.oid=x.pronamespace
 WHERE n.nspname='lajur'AND x.proname IN('pratinjau_penyesuaian_aset','simpan_penyesuaian_aset','status_penyesuaian_aset')LOOP
 EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor',p);END LOOP;
END $$;
