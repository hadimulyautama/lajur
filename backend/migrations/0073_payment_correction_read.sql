-- Same typed supplier-money detail/impact/recovery shape; never a fake bulk ID.
SET LOCAL ROLE lajur_pilot_owner;
CREATE FUNCTION lajur._detail_pembayaran73(t uuid,doc uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE state jsonb;leaf lajur.pembayaran_pembelian%ROWTYPE;input jsonb;src jsonb;summary jsonb;cash jsonb;
 actions jsonb:='{}';probe jsonb;ignored jsonb;action text;allowed boolean;reason text;number text;a uuid;root uuid;BEGIN
 SELECT pengguna_id INTO STRICT a FROM lajur.konteks();state:=lajur._akar_pembayaran73(t,doc);root:=(state->'root'->>'id')::uuid;
 SELECT *INTO STRICT leaf FROM lajur.pembayaran_pembelian p WHERE(p.perusahaan_id,p.id)=(t,coalesce((state->'leaf'->>'id')::uuid,(state->'last'->>'asal_id')::uuid,root));
 input:=lajur._input_pembayaran73(t,leaf.id);src:=input->'allocations'->0->'source';
 SELECT n.nomor INTO STRICT number FROM lajur.nomor_jurnal37 n WHERE(n.perusahaan_id,n.jurnal_id)=(t,(state->'root'->>'jurnal_id')::uuid);
 cash:=jsonb_build_object('value',leaf.akun_kas,'label',leaf.snapshot->'akun_kas'->>'nama');
 summary:=jsonb_build_object('document_id',root,'event_id',coalesce(state->'last'->>'id',root::text),'revision',(state->>'revision')::integer,'number',number,'kind','single_payment',
 'date',leaf.tanggal,'status',CASE WHEN(state->>'active')::boolean THEN'active'ELSE'deleted'END,'supplier',jsonb_build_object('value',input->>'supplier_id','label',leaf.snapshot->'pemasok'->>'nama'),
 'amount_minor',leaf.jumlah::text,'reference',leaf.referensi,'detail_path','/pembelian/penyelesaian/uangsupplier/dokumen/'||root::text);
 FOREACH action IN ARRAY ARRAY['update','delete']LOOP
  allowed:=false;reason:='Pembayaran sudah dihapus; riwayat tetap tersedia.';
  IF(state->>'active')::boolean THEN
   BEGIN
    probe:=jsonb_build_object('company_id',t,'request_id',gen_random_uuid(),'event_id',gen_random_uuid(),'document_id',root,'revision',(state->>'revision')::integer,
     'kind','single_payment','action',action,'reason','Pemeriksaan tindakan','fingerprint',NULL,'input',CASE WHEN action='delete'THEN'null'::jsonb ELSE input END);
    ignored:=lajur._rencana_koreksi73(t,a,probe);allowed:=true;reason:=NULL;
   EXCEPTION WHEN SQLSTATE'P0002'OR SQLSTATE'P0003'OR SQLSTATE'22023'THEN GET STACKED DIAGNOSTICS reason=MESSAGE_TEXT;
   END;
  END IF;
  actions:=actions||jsonb_build_object(action,jsonb_build_object('allowed',allowed,'reason',reason));
 END LOOP;
 RETURN jsonb_build_object('summary',summary,'input',input,'actions',actions,'cash_account',cash,
 'sources',jsonb_build_array(jsonb_build_object('number',leaf.snapshot->>'nomor','amount_minor',leaf.jumlah::text,
 'source_path',CASE src->>'scope'WHEN'direct_goods'THEN'/pembelian/tagihan/'WHEN'receipt_invoice'THEN'/pembelian/penyelesaian/dokumen/'ELSE'/pembelian-aset/dokumen/'END||(src->>'document_id'))));
END $$;

CREATE FUNCTION lajur._baca_koreksi73(p_kind text,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE t uuid;a uuid;o oid;doc uuid;page_no integer;size_no integer;rows jsonb;n bigint;state jsonb;root uuid;known jsonb;BEGIN
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,o FROM lajur._konteks_pemesanan44();
 IF p_kind IS NULL OR p_kind NOT IN('detail','history','request')OR jsonb_typeof(p)IS DISTINCT FROM'object'
 OR NOT(p?&ARRAY['company_id','id','supplier_id','document_kind','q','page','per_page'])
 OR p-ARRAY['company_id','id','supplier_id','document_kind','q','page','per_page']::text[]<>'{}'::jsonb
 OR p->>'company_id'IS DISTINCT FROM t::text OR jsonb_typeof(p->'company_id')IS DISTINCT FROM'string'
 OR jsonb_typeof(p->'id')IS DISTINCT FROM'string'OR p->'supplier_id'IS DISTINCT FROM'null'::jsonb OR p->'document_kind'IS DISTINCT FROM'null'::jsonb
 OR p->'q'IS DISTINCT FROM'""'::jsonb OR jsonb_typeof(p->'page')IS DISTINCT FROM'number'OR p->>'page'!~'^[1-9][0-9]{0,5}$'OR(p->>'page')::integer>100000
 OR jsonb_typeof(p->'per_page')IS DISTINCT FROM'number'OR p->>'per_page'NOT IN('10','20','50','100')THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Filter pembayaran tunggal tidak sesuai';END IF;
 doc:=lajur._id_penerimaan68(p->>'id');page_no:=(p->>'page')::integer;size_no:=(p->>'per_page')::integer;
 IF p_kind IN('detail','request')AND(page_no<>1 OR size_no<>20)THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Detail tunggal tidak memakai halaman tambahan';END IF;
 IF p_kind='request'THEN known:=lajur._status_koreksi73(t,a,o,doc);IF known IS NULL THEN RAISE NO_DATA_FOUND;END IF;RETURN known;END IF;
 IF p_kind='detail'THEN RETURN lajur._detail_pembayaran73(t,doc);END IF;
 state:=lajur._akar_pembayaran73(t,doc);root:=(state->'root'->>'id')::uuid;
 SELECT count(*)+1 INTO n FROM lajur.koreksi_pembayaran73 c WHERE(c.perusahaan_id,c.akar_id)=(t,root);
 WITH entries AS(
  SELECT root event_id,1 revision,'create'::text action,p.pengguna_id actor_id,p.waktu recorded,p.referensi reason,ARRAY[p.jurnal_id]journals
  FROM lajur.pembayaran_pembelian p WHERE(p.perusahaan_id,p.id)=(t,root)
  UNION ALL
  SELECT c.id,c.revisi,c.aksi,c.pengguna_id,c.waktu,c.payload->>'reason',array_remove(ARRAY[c.pembalik_id,c.pengganti_id],NULL)
  FROM lajur.koreksi_pembayaran73 c WHERE(c.perusahaan_id,c.akar_id)=(t,root)
 ), selected AS(SELECT *FROM entries ORDER BY revision DESC LIMIT size_no OFFSET(page_no::bigint-1)*size_no)
 SELECT coalesce(jsonb_agg(jsonb_build_object('event_id',s.event_id,'revision',s.revision,'action',s.action,'actor_id',s.actor_id,'actor_label',u.email,
 'recorded_at',to_char(s.recorded AT TIME ZONE'UTC','YYYY-MM-DD"T"HH24:MI:SS.US"Z"'),'reason',s.reason,'journal_ids',to_jsonb(s.journals),'stock_document_ids','[]'::jsonb)ORDER BY s.revision DESC),'[]')INTO rows
 FROM selected s JOIN lajur.pengguna u ON u.id=s.actor_id;
 RETURN jsonb_build_object('items',rows,'pagination',jsonb_build_object('page',page_no,'per_page',size_no,'total',n,'more',page_no::bigint*size_no<n));
END $$;

CREATE FUNCTION lajur._batalkan_koreksi73(p_raw jsonb)RETURNS jsonb
LANGUAGE plpgsql VOLATILE SET search_path=pg_catalog AS $$
DECLARE p jsonb:=lajur._perintah_koreksi73(p_raw);t uuid;a uuid;o oid;key uuid:=(p->>'request_id')::uuid;known jsonb;payload jsonb;BEGIN
 IF current_setting('transaction_isolation')<>'read committed'OR current_setting('transaction_read_only')<>'off'THEN RAISE EXCEPTION USING ERRCODE='25001',MESSAGE='Pemulihan memerlukan transaksi baru';END IF;
 SELECT perusahaan_id,pengguna_id,prinsipal_oid INTO STRICT t,a,o FROM lajur._konteks_pemesanan44();
 IF p->>'company_id'IS DISTINCT FROM t::text THEN RAISE NO_DATA_FOUND;END IF;
 IF jsonb_typeof(p->'fingerprint')IS DISTINCT FROM'string'OR p->>'fingerprint'!~'^[0-9a-f]{64}$'THEN RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Pertahankan isian dan dampak permintaan asli';END IF;
 PERFORM pg_advisory_xact_lock_shared(714602983771::bigint);
 PERFORM lajur._kunci_request_aset62(t,ARRAY[key]);PERFORM lajur.kunci_request_stok26(t,ARRAY[key]);
 known:=lajur._status_koreksi73(t,a,o,key,p);IF known IS NOT NULL THEN RETURN known;END IF;
 PERFORM lajur.validasi_request_stok26(t,ARRAY[key]);PERFORM lajur.cek_identitas_stok26(t,ARRAY[(p->>'event_id')::uuid],true);
 payload:=jsonb_build_object('purpose','cancel_unconfirmed_single_payment73','original_command',p,'principal',session_user::text,'principal_oid',o);
 IF NOT lajur.klaim_request_aset_kandidat(key,'supplier_money71_cancel',payload,(p->>'event_id')::uuid)THEN RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Permintaan sudah digunakan';END IF;
 RETURN jsonb_build_object('state','cancelled','request_id',key);
END $$;
REVOKE ALL ON FUNCTION lajur._detail_pembayaran73(uuid,uuid),lajur._baca_koreksi73(text,jsonb),lajur._batalkan_koreksi73(jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- Enrich only the already-paged payment rows; no extra HTTP or per-row SQL
-- round trip in Python/React. Historical versions remain distinguishable.
CREATE FUNCTION lajur._riwayat_koreksi73(t uuid,receipt uuid,p jsonb)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE state jsonb;root uuid;leaf uuid;change lajur.koreksi_pembayaran73%ROWTYPE;input jsonb;probe jsonb;ignored jsonb;a uuid;
 allowed boolean:=false;reason text;status text;single jsonb;BEGIN
 IF p->>'kind'<>'payment'OR p->'parent'IS DISTINCT FROM'null'::jsonb THEN RETURN p||jsonb_build_object('single',NULL);END IF;
 SELECT pengguna_id INTO STRICT a FROM lajur.konteks();
 state:=lajur._akar_pembayaran73(t,receipt);root:=(state->'root'->>'id')::uuid;leaf:=(state->'leaf'->>'id')::uuid;
 SELECT *INTO change FROM lajur.koreksi_pembayaran73 c WHERE(c.perusahaan_id,c.asal_id)=(t,receipt);
 status:=CASE WHEN change.aksi='update'THEN'corrected'WHEN receipt IS DISTINCT FROM leaf OR NOT(state->>'active')::boolean THEN'deleted'ELSE'active'END;
 reason:=CASE status WHEN'corrected'THEN'Pembayaran ini telah dikoreksi. Buka riwayat dan versi aktif.'WHEN'deleted'THEN'Pembayaran sudah dihapus berjejak.'ELSE NULL END;
 IF status='active'THEN
  BEGIN
   input:=lajur._input_pembayaran73(t,leaf);
   probe:=jsonb_build_object('company_id',t,'request_id',gen_random_uuid(),'event_id',gen_random_uuid(),'document_id',root,'revision',(state->>'revision')::integer,
    'kind','single_payment','action','update','reason','Pemeriksaan tindakan','fingerprint',NULL,'input',input);
   ignored:=lajur._rencana_koreksi73(t,a,probe);allowed:=true;
  EXCEPTION WHEN SQLSTATE'P0002'OR SQLSTATE'P0003'OR SQLSTATE'22023'THEN GET STACKED DIAGNOSTICS reason=MESSAGE_TEXT;
  END;
 END IF;
 single:=jsonb_build_object('document_id',root,'revision',(state->>'revision')::integer,'detail_path','/pembelian/penyelesaian/uangsupplier/dokumen/'||root::text,
 'status',status,'can_update',allowed,'can_delete',allowed,'hold_reason',reason);
 RETURN p||jsonb_build_object('single',single,'can_delete',allowed,'hold_reason',reason);
END $$;
REVOKE ALL ON FUNCTION lajur._riwayat_koreksi73(uuid,uuid,jsonb)FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;
