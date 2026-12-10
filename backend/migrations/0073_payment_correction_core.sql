-- Candidate only: receipt27 correction adapter. No installer, grant or activation.
-- All journals and payment legs are still written by the canonical27 engine.
SET LOCAL ROLE lajur_pilot_owner;
CREATE TABLE lajur.koreksi_pembayaran73(
 perusahaan_id uuid NOT NULL,akar_id uuid NOT NULL,revisi integer NOT NULL CHECK(revisi BETWEEN 2 AND 1000000),
 id uuid NOT NULL,asal_id uuid NOT NULL,pembalik_id uuid NOT NULL,pengganti_id uuid,
 permintaan_id uuid NOT NULL,pengguna_id uuid NOT NULL,prinsipal name NOT NULL,prinsipal_oid oid NOT NULL,
 aksi text NOT NULL CHECK(aksi IN('update','delete')),payload jsonb NOT NULL,snapshot jsonb NOT NULL,
 waktu timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(perusahaan_id,akar_id,revisi),UNIQUE(perusahaan_id,id),UNIQUE(perusahaan_id,asal_id),
 UNIQUE(perusahaan_id,pembalik_id),UNIQUE(perusahaan_id,pengganti_id),UNIQUE(perusahaan_id,permintaan_id),
 FOREIGN KEY(perusahaan_id,akar_id)REFERENCES lajur.pembayaran_pembelian(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,asal_id)REFERENCES lajur.pembayaran_pembelian(perusahaan_id,id),
 FOREIGN KEY(perusahaan_id,pembalik_id)REFERENCES lajur.pembayaran_pembelian(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(perusahaan_id,pengganti_id)REFERENCES lajur.pembayaran_pembelian(perusahaan_id,id)DEFERRABLE INITIALLY DEFERRED,
 FOREIGN KEY(pengguna_id)REFERENCES lajur.pengguna(id),
 CHECK((aksi='update')=(pengganti_id IS NOT NULL)),CHECK(jsonb_typeof(payload)='object'AND jsonb_typeof(snapshot)='object')
);
ALTER TABLE lajur.koreksi_pembayaran73 ENABLE ROW LEVEL SECURITY;
ALTER TABLE lajur.koreksi_pembayaran73 FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant ON lajur.koreksi_pembayaran73 USING(perusahaan_id=(SELECT perusahaan_id FROM lajur.konteks()));
CREATE TRIGGER bukti_tetap BEFORE UPDATE OR DELETE OR TRUNCATE ON lajur.koreksi_pembayaran73
 FOR EACH STATEMENT EXECUTE FUNCTION lajur.larang_ubah_buku();
REVOKE ALL ON lajur.koreksi_pembayaran73 FROM PUBLIC,lajur_pilot_a,lajur_pilot_b,lajur_pilot_identity,lajur_automation_executor;

-- This is a proof basis ONLY for the reverse leg of this exact correction.
-- Ordinary readers (excluded=NULL) and replacement legs use every actual fact.
CREATE FUNCTION lajur._saldo_bukti_koreksi73(t uuid,invoice uuid,excluded uuid)
RETURNS TABLE(dibayar numeric,histori text,jumlah_histori bigint)
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE proof lajur.koreksi_pembayaran73%ROWTYPE;
BEGIN
 SELECT *INTO proof FROM lajur.koreksi_pembayaran73 c WHERE(c.perusahaan_id,c.pembalik_id)=(t,excluded);
 IF NOT FOUND OR proof.pengganti_id IS NULL THEN
  RETURN QUERY SELECT * FROM lajur._saldo_pembayaran_pembelian65(t,invoice,excluded);RETURN;
 END IF;
 IF NOT EXISTS(SELECT FROM lajur.pembayaran_pembelian s WHERE(s.perusahaan_id,s.id,s.tagihan_id,s.jenis)=(t,proof.asal_id,invoice,'bayar'))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Sumber proof koreksi pembayaran tidak sesuai';END IF;
 RETURN QUERY SELECT coalesce(sum(CASE p.jenis WHEN'bayar'THEN p.jumlah::numeric ELSE-p.jumlah::numeric END),0),
 encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(p.id,p.jenis,p.asal_id,p.tanggal,p.akun_kas,p.jumlah,p.jurnal_id)ORDER BY p.tanggal,p.id),'[]')::text,'UTF8')),'hex'),count(*)
 FROM lajur._pembayaran_pembelian71()p WHERE(p.perusahaan_id,p.tagihan_id)=(t,invoice)
 AND p.id IS DISTINCT FROM excluded AND p.id IS DISTINCT FROM proof.pengganti_id;
END $$;
REVOKE ALL ON FUNCTION lajur._saldo_bukti_koreksi73(uuid,uuid,uuid)FROM PUBLIC;

CREATE FUNCTION lajur._akar_pembayaran73(t uuid,doc uuid,p_proof uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE root lajur.pembayaran_pembelian%ROWTYPE;v lajur.koreksi_pembayaran73%ROWTYPE;leaf lajur.pembayaran_pembelian%ROWTYPE;root_id uuid;
BEGIN
 SELECT c.akar_id INTO root_id FROM lajur.koreksi_pembayaran73 c WHERE c.perusahaan_id=t AND c.pengganti_id=doc;
 root_id:=coalesce(root_id,doc);
 SELECT *INTO STRICT root FROM lajur.pembayaran_pembelian p WHERE(p.perusahaan_id,p.id,p.jenis)=(t,root_id,'bayar');
 IF EXISTS(SELECT FROM lajur.koreksi_pembayaran73 c WHERE(c.perusahaan_id,c.pengganti_id)=(t,root_id))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Akar koreksi pembayaran tidak sah';END IF;
 SELECT *INTO v FROM lajur.koreksi_pembayaran73 c WHERE(c.perusahaan_id,c.akar_id)=(t,root_id)AND c.id IS DISTINCT FROM p_proof ORDER BY revisi DESC LIMIT 1;
 SELECT *INTO leaf FROM lajur.pembayaran_pembelian p WHERE(p.perusahaan_id,p.id)=(t,CASE WHEN v.id IS NULL THEN root_id ELSE v.pengganti_id END);
 RETURN jsonb_build_object('root',to_jsonb(root),'last',to_jsonb(v),'leaf',to_jsonb(leaf),
 'revision',coalesce(v.revisi,1),'active',leaf.id IS NOT NULL AND NOT EXISTS(SELECT FROM lajur.pembayaran_pembelian b WHERE(b.perusahaan_id,b.asal_id)=(t,leaf.id)AND b.id IS DISTINCT FROM(SELECT c.pembalik_id FROM lajur.koreksi_pembayaran73 c WHERE(c.perusahaan_id,c.id)=(t,p_proof))));
END $$;
REVOKE ALL ON FUNCTION lajur._akar_pembayaran73(uuid,uuid,uuid)FROM PUBLIC;

CREATE FUNCTION lajur._perintah_koreksi73(p jsonb)RETURNS jsonb
LANGUAGE plpgsql IMMUTABLE SET search_path=pg_catalog AS $$DECLARE checked jsonb;BEGIN
 IF p->>'kind'IS DISTINCT FROM'single_payment'OR p->>'action'NOT IN('update','delete')
 OR coalesce((p->>'revision')::integer,0)<1 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi hanya untuk pembayaran tunggal yang tersimpan';END IF;
 checked:=lajur._perintah_supplier_money71(CASE WHEN p->>'action'='delete'THEN jsonb_set(p,'{kind}','"batch_payment"'::jsonb)ELSE jsonb_set(jsonb_set(p,'{kind}','"batch_payment"'::jsonb),'{input,reference}',CASE WHEN p->>'action'='update'AND p->'input'->>'reference'=''THEN '"Pemeriksaan referensi kosong"'::jsonb ELSE coalesce(p->'input'->'reference','null'::jsonb)END)END);
 IF p->>'action'='update'AND jsonb_array_length(p->'input'->'allocations')<>1 THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Koreksi tetap pada satu tagihan asal';END IF;
 RETURN p;
END $$;
REVOKE ALL ON FUNCTION lajur._perintah_koreksi73(jsonb)FROM PUBLIC;

CREATE FUNCTION lajur._input_pembayaran73(t uuid,leaf uuid)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$DECLARE p lajur.pembayaran_pembelian%ROWTYPE;s record;BEGIN
 SELECT *INTO STRICT p FROM lajur.pembayaran_pembelian x WHERE(x.perusahaan_id,x.id,x.jenis)=(t,leaf,'bayar');
 SELECT *INTO STRICT s FROM(
  SELECT 'direct_goods'::text scope,x.pemasok_id supplier_id,x.id document_id,x.id version_id,x.versi revision
   FROM lajur.tagihan_pembelian65 r JOIN lajur.pembelian_barang_stok x ON(x.perusahaan_id,x.id)=(r.perusahaan_id,r.id)WHERE(r.perusahaan_id,r.id,r.jenis)=(t,p.tagihan_id,'stok')
  UNION ALL
  SELECT 'receipt_invoice',d.pemasok_id,d.id,v.id,v.revisi
   FROM lajur.tagihan_pembelian65 r JOIN lajur.dokumen_penyelesaian69 d ON(d.perusahaan_id,d.id)=(r.perusahaan_id,r.id)
   JOIN LATERAL(SELECT x.id,x.revisi FROM lajur.versi_penyelesaian69 x WHERE(x.perusahaan_id,x.dokumen_id)=(d.perusahaan_id,d.id)ORDER BY x.revisi DESC LIMIT 1)v ON true
   WHERE(r.perusahaan_id,r.id,r.jenis)=(t,p.tagihan_id,'penerimaan')
  UNION ALL
  SELECT 'asset_purchase',v.pemasok_id,r.id,v.id,v.revisi
   FROM lajur.tagihan_pembelian65 r JOIN LATERAL(SELECT x.* FROM lajur.versi_dokumen_pembelian65 x WHERE(x.perusahaan_id,x.dokumen_id)=(r.perusahaan_id,r.id)ORDER BY x.revisi DESC LIMIT 1)v ON true
   WHERE(r.perusahaan_id,r.id,r.jenis)=(t,p.tagihan_id,'aset')
 )x;
 RETURN jsonb_build_object('supplier_id',s.supplier_id,'date',p.tanggal,'amount_minor',p.jumlah::text,'cash_account',p.akun_kas,'reference',p.referensi,
 'allocations',jsonb_build_array(jsonb_build_object('source',jsonb_build_object('scope',s.scope,'document_id',s.document_id,'version_id',s.version_id,'revision',s.revision),'amount_minor',p.jumlah::text)));
END $$;
REVOKE ALL ON FUNCTION lajur._input_pembayaran73(uuid,uuid)FROM PUBLIC;

CREATE FUNCTION lajur._bank_aktif_pembayaran73(t uuid,journal uuid)RETURNS boolean
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
 SELECT EXISTS(SELECT FROM lajur.kas_bank_alokasi x WHERE(x.perusahaan_id,x.jurnal_id)=(t,journal)
 AND NOT EXISTS(SELECT FROM lajur.kas_bank_peristiwa e WHERE(e.perusahaan_id,e.cocok_id,e.aksi)=(x.perusahaan_id,x.cocok_id,'batal')))
$$;
REVOKE ALL ON FUNCTION lajur._bank_aktif_pembayaran73(uuid,uuid)FROM PUBLIC;

-- Rebuild only the historical basis of this command during deferred proof.
-- No ordinary reporting/cash/AP read uses this projection.
CREATE FUNCTION lajur._invoice_bukti_koreksi73(t uuid,source jsonb,p_proof uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE facts jsonb;proof lajur.koreksi_pembayaran73%ROWTYPE;paid numeric;hist text;BEGIN
 facts:=lajur._sumber_invoice_supplier71(t,source);
 IF p_proof IS NULL THEN RETURN facts;END IF;
 SELECT *INTO STRICT proof FROM lajur.koreksi_pembayaran73 c WHERE(c.perusahaan_id,c.id)=(t,p_proof);
 IF NOT EXISTS(SELECT FROM lajur.pembayaran_pembelian s WHERE(s.perusahaan_id,s.id,s.tagihan_id)=(t,proof.asal_id,(source->>'document_id')::uuid))THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Tagihan proof koreksi tidak sesuai';END IF;
 SELECT coalesce(sum(CASE x.jenis WHEN'bayar'THEN x.jumlah::numeric ELSE-x.jumlah::numeric END),0),
 encode(sha256(convert_to(coalesce(jsonb_agg(jsonb_build_array(x.id,x.jenis,x.asal_id,x.tanggal,x.akun_kas,x.jumlah,x.jurnal_id)ORDER BY x.tanggal,x.id),'[]')::text,'UTF8')),'hex')
 INTO paid,hist FROM lajur._pembayaran_pembelian71()x WHERE(x.perusahaan_id,x.tagihan_id)=(t,(source->>'document_id')::uuid)
 AND x.id IS DISTINCT FROM proof.pembalik_id AND x.id IS DISTINCT FROM proof.pengganti_id;
 RETURN facts||jsonb_build_object('paid_minor',paid::bigint::text,'remaining_minor',((facts->>'gross_minor')::numeric-(facts->>'allocated_minor')::numeric-paid)::bigint::text,'payment_history',hist);
END $$;
REVOKE ALL ON FUNCTION lajur._invoice_bukti_koreksi73(uuid,jsonb,uuid)FROM PUBLIC;

CREATE FUNCTION lajur._rencana_koreksi73(t uuid,a uuid,p_raw jsonb,p_proof uuid DEFAULT NULL)RETURNS jsonb
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE p jsonb:=lajur._perintah_koreksi73(p_raw);state jsonb;leaf lajur.pembayaran_pembelian%ROWTYPE;old_input jsonb;input jsonb;src jsonb;facts jsonb;periods jsonb;cash jsonb;
 inverse jsonb;posting jsonb:='[]';effects jsonb;qty bigint;newqty bigint;after_remaining numeric;number text;proof lajur.koreksi_pembayaran73%ROWTYPE;
 ctx record;BEGIN
 SELECT *INTO STRICT ctx FROM lajur._konteks_pemesanan44();
 IF(ctx.perusahaan_id,ctx.pengguna_id)IS DISTINCT FROM(t,a)OR p->>'company_id'IS DISTINCT FROM t::text THEN RAISE NO_DATA_FOUND;END IF;
 IF p_proof IS NOT NULL THEN
  SELECT *INTO STRICT proof FROM lajur.koreksi_pembayaran73 c WHERE(c.perusahaan_id,c.id)=(t,p_proof);
  IF proof.payload IS DISTINCT FROM p THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Payload proof tidak sesuai';END IF;
 END IF;
 state:=lajur._akar_pembayaran73(t,(p->>'document_id')::uuid,p_proof);
 IF(state->>'revision')::integer<>(p->>'revision')::integer OR NOT(state->>'active')::boolean
 OR state->'root'->>'id'IS DISTINCT FROM p->>'document_id'THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran berubah atau sudah dihapus; buka versi aktif';END IF;
 SELECT *INTO STRICT leaf FROM lajur.pembayaran_pembelian x WHERE(x.perusahaan_id,x.id)=(t,(state->'leaf'->>'id')::uuid);
 IF lajur._bank_aktif_pembayaran73(t,leaf.jurnal_id)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran sudah dicocokkan di Kas & Bank. Batalkan pencocokan terkait sebelum mengoreksi';END IF;
 old_input:=lajur._input_pembayaran73(t,leaf.id);src:=old_input->'allocations'->0->'source';
 facts:=lajur._invoice_bukti_koreksi73(t,src,p_proof);periods:=lajur._periode_penerimaan68(t,leaf.tanggal);
 -- The inverse leg uses the original accounts, exactly as core27 does.
 -- Validate them for update AND delete so preview/actions cannot promise a
 -- command the canonical writer would reject after an account is archived.
 PERFORM lajur._rekening_pembayaran27(t,leaf.akun_kas,'kas');
 PERFORM lajur._rekening_pembayaran27(t,leaf.akun_utang,'utang');
 input:=CASE WHEN p->>'action'='delete'THEN old_input ELSE p->'input'END;
 IF(input->>'supplier_id',input->>'date',input->'allocations'->0->'source')IS DISTINCT FROM(old_input->>'supplier_id',old_input->>'date',src)THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pemasok, tagihan, versi dan tanggal pembayaran asal harus tetap';END IF;
 IF leaf.tanggal>(CURRENT_TIMESTAMP AT TIME ZONE'Asia/Jakarta')::date THEN
  RAISE EXCEPTION USING ERRCODE='22023',MESSAGE='Tanggal tidak boleh di masa depan';END IF;
 qty:=leaf.jumlah;newqty:=CASE WHEN p->>'action'='delete'THEN 0 ELSE(input->>'amount_minor')::bigint END;
 after_remaining:=(facts->>'remaining_minor')::numeric+qty-newqty;
 IF after_remaining<0 OR after_remaining>(facts->>'gross_minor')::numeric-(facts->>'allocated_minor')::numeric THEN
  RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Jumlah melebihi kapasitas tagihan setelah pembayaran asal dikeluarkan';END IF;
 IF p->>'action'<>'delete'THEN
  cash:=lajur._rekening_pembayaran27(t,input->>'cash_account','kas');
  posting:=jsonb_build_array(jsonb_build_object('account',leaf.akun_utang,'label',(SELECT nama FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,leaf.akun_utang)),'debit_minor',newqty::text,'credit_minor','0'),
  jsonb_build_object('account',input->>'cash_account','label',cash->>'nama','debit_minor','0','credit_minor',newqty::text));
 END IF;
 SELECT jsonb_agg(jsonb_build_object('account',b.akun,'label',r.nama,'debit_minor',b.kredit::text,'credit_minor',b.debit::text)ORDER BY b.urutan)INTO inverse
 FROM lajur.baris_jurnal b JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(b.perusahaan_id,b.akun)WHERE(b.perusahaan_id,b.jurnal_id)=(t,leaf.jurnal_id);
 IF jsonb_array_length(inverse)<>2 THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Jurnal pembayaran asal tidak lengkap';END IF;
 SELECT coalesce(jsonb_agg(jsonb_build_object('account',jsonb_build_object('value',z.account,'label',r.nama),'change_minor',z.delta::bigint::text)ORDER BY z.account),'[]')INTO effects
 FROM(SELECT account,sum(delta)delta FROM(SELECT leaf.akun_kas account,qty::numeric delta UNION ALL SELECT input->>'cash_account',-newqty::numeric WHERE newqty>0)x GROUP BY account HAVING sum(delta)<>0)z
 JOIN lajur.rekening r ON(r.perusahaan_id,r.kode)=(t,z.account);
 SELECT n.nomor INTO number FROM lajur.nomor_jurnal37 n WHERE(n.perusahaan_id,n.jurnal_id)=(t,(state->'root'->>'jurnal_id')::uuid);
 IF number IS NULL THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Nomor pembayaran asal belum tersedia';END IF;
 RETURN jsonb_build_object('state',state,'input',input,'invoice',facts,'period',periods,'number',number,
 'actor',a,'principal',session_user::text,'principal_oid',ctx.prinsipal_oid,'command',p-'fingerprint',
 'preview',jsonb_build_object('kind','single_payment','action',p->>'action','date',leaf.tanggal,'supplier',jsonb_build_object('value',facts->>'supplier_id','label',facts->>'supplier_label'),
 'amount_minor',CASE WHEN newqty=0 THEN qty ELSE newqty END::text,'cash_change_minor',(qty-newqty)::text,'cash_effects',effects,'advance_effects','[]'::jsonb,
 'invoice_effects',jsonb_build_array(jsonb_build_object('source',src,'number',facts->>'number','account',jsonb_build_object('value',leaf.akun_utang,'label',(SELECT nama FROM lajur.rekening WHERE(perusahaan_id,kode)=(t,leaf.akun_utang))),
 'before_minor',facts->>'remaining_minor','after_minor',after_remaining::bigint::text,'applied_before_minor',qty::text,'applied_after_minor',newqty::text)),
 'journal',posting,'reversal_journal',inverse,'message','Koreksi hanya pembayaran ini; DP, stok, pajak dan pembayaran lain tetap. Jurnal asal tetap tercatat.'));
END $$;
REVOKE ALL ON FUNCTION lajur._rencana_koreksi73(uuid,uuid,jsonb,uuid)FROM PUBLIC;

-- Only the two child keys of a genuine correction inserted by this transaction
-- may re-enter core27 after the outer adapter has acquired every request lock.
-- No session flag/GUC is a capability; application roles cannot INSERT audit.
CREATE FUNCTION lajur._prelocked_koreksi73(t uuid,keys uuid[])RETURNS boolean
LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE c lajur.koreksi_pembayaran73%ROWTYPE;key uuid;h integer;x xid8;BEGIN
 IF cardinality(keys)<>1 OR keys[1]IS NULL THEN RETURN false;END IF;
 x:=pg_current_xact_id_if_assigned();IF x IS NULL THEN RETURN false;END IF;
 SELECT *INTO c FROM lajur.koreksi_pembayaran73 q
 WHERE q.perusahaan_id=t AND q.xmin::text::numeric=mod(x::text::numeric,4294967296)
 AND(keys[1]=lajur._kunci_anak_pembelian65(q.permintaan_id,q.id,'inverse73')OR(q.aksi='update'AND keys[1]=lajur._kunci_anak_pembelian65(q.permintaan_id,q.id,'posting73')));
 IF NOT FOUND THEN RETURN false;END IF;
 IF NOT EXISTS(SELECT FROM lajur._konteks_pemesanan44()k WHERE(k.perusahaan_id,k.pengguna_id,k.prinsipal_oid)=(c.perusahaan_id,c.pengguna_id,c.prinsipal_oid))
 OR c.prinsipal IS DISTINCT FROM session_user::name OR c.waktu IS DISTINCT FROM CURRENT_TIMESTAMP THEN
  RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Konteks kunci koreksi tidak sesuai';END IF;
 FOREACH key IN ARRAY ARRAY[c.permintaan_id,lajur._kunci_anak_pembelian65(c.permintaan_id,c.id,'inverse73'),lajur._kunci_anak_pembelian65(c.permintaan_id,c.id,'posting73')]LOOP
  h:=hashtext(t::text||'/'||key::text);
  IF NOT EXISTS(SELECT FROM pg_locks l WHERE l.pid=pg_backend_pid()AND l.locktype='advisory'AND l.granted AND l.objsubid=2
   AND l.classid=7146071 AND l.objid=((h::bigint+4294967296)%4294967296)::oid AND l.mode='ExclusiveLock')THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Seluruh kunci koreksi wajib mendahului dokumen';END IF;
 END LOOP;
 RETURN true;
END $$;
REVOKE ALL ON FUNCTION lajur._prelocked_koreksi73(uuid,uuid[])FROM PUBLIC;

-- A preheld nonce is not permission to write any payment. Bind every core27
-- argument to the one trusted audit leg before its normal idempotency lookup.
CREATE FUNCTION lajur._validasi_kaki_koreksi73(t uuid,p_id uuid,invoice uuid,key uuid,p_day date,p_cash text,p_amount bigint,p_ref text,p_source uuid)
RETURNS void LANGUAGE plpgsql STABLE SET search_path=pg_catalog AS $$
DECLARE c lajur.koreksi_pembayaran73%ROWTYPE;s lajur.pembayaran_pembelian%ROWTYPE;inverse boolean;x xid8;BEGIN
 x:=pg_current_xact_id_if_assigned();
 SELECT *INTO c FROM lajur.koreksi_pembayaran73 q WHERE q.perusahaan_id=t AND q.xmin::text::numeric=mod(x::text::numeric,4294967296)
 AND key IN(lajur._kunci_anak_pembelian65(q.permintaan_id,q.id,'inverse73'),lajur._kunci_anak_pembelian65(q.permintaan_id,q.id,'posting73'));
 IF NOT FOUND THEN
  IF p_source IS NOT NULL AND EXISTS(SELECT FROM lajur.koreksi_pembayaran73 q WHERE q.perusahaan_id=t AND p_source IN(q.akar_id,q.asal_id,q.pengganti_id))THEN
   RAISE EXCEPTION USING ERRCODE='P0003',MESSAGE='Pembayaran ini mempunyai riwayat koreksi. Gunakan aksi Hapus pada detail pembayaran aktif';END IF;
  RETURN;
 END IF;
 SELECT *INTO STRICT s FROM lajur.pembayaran_pembelian q WHERE(q.perusahaan_id,q.id)=(t,c.asal_id);
 inverse:=key=lajur._kunci_anak_pembelian65(c.permintaan_id,c.id,'inverse73');
 IF inverse THEN
  IF(p_id,invoice,p_day,p_cash,p_amount,p_ref,p_source)IS DISTINCT FROM(c.pembalik_id,s.tagihan_id,NULL::date,NULL::text,NULL::bigint,c.payload->>'reason',c.asal_id)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kunci pembalik koreksi tidak boleh dipakai untuk pembayaran lain';END IF;
 ELSE
  IF c.aksi<>'update'OR(p_id,invoice,p_day,p_cash,p_amount,p_ref,p_source)
  IS DISTINCT FROM(c.pengganti_id,s.tagihan_id,s.tanggal,c.payload->'input'->>'cash_account',(c.payload->'input'->>'amount_minor')::bigint,c.payload->'input'->>'reference',NULL::uuid)THEN
   RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kunci pengganti koreksi tidak boleh dipakai untuk pembayaran lain';END IF;
 END IF;
 IF NOT lajur._prelocked_koreksi73(t,ARRAY[key])THEN RAISE EXCEPTION USING ERRCODE='23514',MESSAGE='Kaki koreksi belum mempunyai seluruh kunci';END IF;
END $$;
REVOKE ALL ON FUNCTION lajur._validasi_kaki_koreksi73(uuid,uuid,uuid,uuid,date,text,bigint,text,uuid)FROM PUBLIC;
